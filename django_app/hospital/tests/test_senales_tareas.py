import json
import os
import shutil
import tempfile
from datetime import date, datetime, timedelta
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.db import transaction
from django.db import connection
from django.test import Client, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from hospital.cache.claves import CACHE_IA_VERSION_KEY, CACHE_TRABAJADORES_VERSION_KEY
from hospital.cache.versiones import obtener_version_cache
from hospital.servicios.expedientes.integridad import auditar_integridad_masiva, auditar_integridad_trabajador
from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.servicios.personal.listados import _filas_listado, obtener_trabajadores_por_estatus
from hospital.tareas import mantenimiento, programador
from hospital.models import (
    ArchivoAdicional, ArchivoNoticia, Cargo, Comentario, Expediente, GradoInstruccion, InfoAcademica,
    Noticia, Notificacion, Residencia, Respuesta, Trabajador,
)
from hospital.servicios.respaldos import automaticos


def crear_trabajador(cedula="12000001", **campos):
    t = Trabajador(sexo="F", fecha_nacimiento=date(1980, 1, 1), fecha_ingreso=date(2010, 1, 1),
                   edad=46, años_servicio=16, estatus="activo", **campos)
    t.nombres, t.apellidos, t.cedula = "Ana", "Prueba", cedula
    t.save()
    return t


class Base(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.media = tempfile.mkdtemp()
        self.ajustes = override_settings(MEDIA_ROOT=self.media)
        self.ajustes.enable()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.addCleanup(self.ajustes.disable)
        self.admin = User.objects.create_superuser("adm", "a@b.co", "x")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client = Client(raise_request_exception=True)
        self.client.force_login(self.admin)


class ArchivosSoloSeBorranAlConfirmarTests(Base):
    def adjunto(self):
        exp = Expediente.objects.create(trabajador=crear_trabajador(), categoria="residencia")
        return ArchivoAdicional.objects.create(expediente=exp, archivo=ContentFile(b"datos", name="soporte.pdf"))

    def test_reemplazo_revertido_conserva_el_archivo(self):
        noticia = Noticia.objects.create(titulo="t", contenido="c")
        adjunto = ArchivoNoticia.objects.create(noticia=noticia, archivo=ContentFile(b"viejo", name="viejo.txt"))
        ruta = adjunto.archivo.path
        with self.assertRaises(ValueError), transaction.atomic():
            adjunto.archivo = ContentFile(b"nuevo", name="nuevo.txt")
            adjunto.save()
            raise ValueError
        self.assertTrue(os.path.exists(ruta))

    def test_reemplazo_confirmado_borra_el_archivo_viejo(self):
        noticia = Noticia.objects.create(titulo="t", contenido="c")
        adjunto = ArchivoNoticia.objects.create(noticia=noticia, archivo=ContentFile(b"viejo", name="viejo.txt"))
        ruta = adjunto.archivo.path
        adjunto.archivo = ContentFile(b"nuevo", name="nuevo.txt")
        adjunto.save()
        self.assertFalse(os.path.exists(ruta))
        self.assertTrue(os.path.exists(adjunto.archivo.path))

    def test_guardar_sin_cambiar_archivo_lo_conserva(self):
        adjunto = self.adjunto()
        adjunto.nombre_original = "otro"
        adjunto.save()
        self.assertTrue(os.path.exists(adjunto.archivo.path))

    def test_borrado_revertido_conserva_el_archivo(self):
        adjunto = self.adjunto()
        ruta = adjunto.archivo.path
        with self.assertRaises(ValueError), transaction.atomic():
            adjunto.expediente.delete()
            raise ValueError
        self.assertTrue(ArchivoAdicional.objects.filter(id=adjunto.id).exists())
        self.assertTrue(os.path.exists(ruta))

    def test_borrar_expediente_borra_sus_archivos(self):
        adjunto = self.adjunto()
        ruta = adjunto.archivo.path
        adjunto.expediente.delete()
        self.assertFalse(os.path.exists(ruta))

    def test_borrar_noticia_borra_su_multimedia(self):
        noticia = Noticia.objects.create(titulo="t", contenido="c")
        adjunto = ArchivoNoticia.objects.create(noticia=noticia, archivo=ContentFile(b"x", name="x.txt"))
        comentario = Comentario.objects.create(noticia=noticia, nombre="a", contenido="b", archivo=ContentFile(b"y", name="y.txt"))
        rutas = [adjunto.archivo.path, comentario.archivo.path]
        noticia.delete()
        self.assertEqual([os.path.exists(r) for r in rutas], [False, False])


class BorrarComentariosTests(Base):
    def con_respuesta(self):
        noticia = Noticia.objects.create(titulo="t", contenido="c")
        comentario = Comentario.objects.create(noticia=noticia, nombre="a", contenido="b")
        Respuesta.objects.create(comentario=comentario, nombre="c", contenido="d")
        return noticia, comentario

    def test_comentario_con_respuesta(self):
        _, comentario = self.con_respuesta()
        respuesta = self.client.post(reverse("eliminar_comentario", args=[comentario.id]))
        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(Comentario.objects.filter(id=comentario.id).exists())

    def test_noticia_con_respuestas(self):
        noticia, _ = self.con_respuesta()
        respuesta = self.client.post(reverse("eliminar_noticia", args=[noticia.id]))
        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(Noticia.objects.filter(id=noticia.id).exists())

    def test_borrar_respuesta_invalida_su_noticia(self):
        noticia, comentario = self.con_respuesta()
        with mock.patch("hospital.signals.noticias.invalidar_cache_comentarios") as invalidar:
            comentario.respuestas.first().delete()
        invalidar.assert_called_with(noticia.id)


class MantenimientoTests(Base):
    def setUp(self):
        super().setUp()
        cache.delete(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO)

    def falso_paso(self, llamadas, nombre, error=False):
        def paso(*a, **k):
            llamadas.append(nombre)
            if error:
                raise RuntimeError(nombre)
        return paso

    def correr_con_fallo(self):
        llamadas = []
        with mock.patch.object(mantenimiento, "actualizar_edad_masiva", self.falso_paso(llamadas, "edad", error=True)), \
                mock.patch.object(mantenimiento, "actualizar_años_servicio", self.falso_paso(llamadas, "antiguedad")), \
                mock.patch.object(mantenimiento, "auditar_integridad_masiva", self.falso_paso(llamadas, "auditoria")), \
                mock.patch.object(mantenimiento, "generar_notificaciones", self.falso_paso(llamadas, "notificaciones")), \
                mock.patch.object(mantenimiento, "limpiar_notificaciones_basura", self.falso_paso(llamadas, "limpieza")), \
                mock.patch.object(mantenimiento, "precargar_reportes_background", self.falso_paso(llamadas, "precarga")):
            mantenimiento.tarea_mantenimiento_pendiente()
        return llamadas

    def test_un_paso_que_falla_no_cancela_los_demas(self):
        self.assertEqual(self.correr_con_fallo(), ["edad", "antiguedad", "auditoria", "notificaciones", "limpieza", "precarga"])

    def test_tras_un_fallo_no_se_repite_enseguida_ni_queda_como_hecho(self):
        self.correr_con_fallo()
        self.assertIsNone(cache.get(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO))
        self.assertEqual(self.correr_con_fallo(), [])
        cache.delete(mantenimiento.CLAVE_REINTENTO)
        self.assertEqual(len(self.correr_con_fallo()), 6)

    def test_la_precarga_corre_despues_de_todo(self):
        crear_trabajador()
        Trabajador.objects.update(porcentaje_datos=99)
        cache.clear()
        obtener_trabajadores_por_estatus("activo", "id")
        mantenimiento.tarea_mantenimiento_pendiente()
        real = Trabajador.objects.get().porcentaje_datos
        self.assertNotEqual(real, 99)
        fila = json.loads(obtener_trabajadores_por_estatus("activo", "id"))[0]
        self.assertEqual(fila["porcentaje_datos"], real)

    def test_edad_se_actualiza_aunque_nazca_otro_dia(self):
        t = crear_trabajador()
        Trabajador.objects.filter(id=t.id).update(edad=5)
        mantenimiento.tarea_mantenimiento_pendiente()
        hoy = timezone.localdate()
        esperada = hoy.year - 1980 - ((hoy.month, hoy.day) < (1, 1))
        self.assertEqual(Trabajador.objects.get(id=t.id).edad, esperada)

    def test_no_corre_el_mismo_dia_dos_veces(self):
        with mock.patch.object(mantenimiento, "tarea_mantenimiento_diario") as tarea:
            cache.set(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO, timezone.localdate().isoformat(), timeout=None)
            mantenimiento.tarea_mantenimiento_pendiente()
        tarea.assert_not_called()

    def test_al_cambiar_de_dia_vuelve_a_correr(self):
        with mock.patch.object(mantenimiento, "tarea_mantenimiento_diario") as tarea:
            ayer = timezone.localdate() - timedelta(days=1)
            cache.set(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO, ayer.isoformat(), timeout=None)
            mantenimiento.tarea_mantenimiento_pendiente()
        tarea.assert_called_once()

    def test_espera_si_hay_un_respaldo_en_curso(self):
        cache.set("system_backup_lock", "true", timeout=60)
        with mock.patch.object(mantenimiento, "tarea_mantenimiento_diario") as tarea:
            mantenimiento.tarea_mantenimiento_pendiente()
        tarea.assert_not_called()

    def test_candado_de_una_caida_no_marca_el_dia_como_hecho(self):
        cache.add(mantenimiento.CANDADO_MANTENIMIENTO, "bloqueado", timeout=600)
        mantenimiento.tarea_mantenimiento_pendiente()
        self.assertIsNone(cache.get(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO))
        self.assertIsNone(cache.get(mantenimiento.CLAVE_REINTENTO))


class ProgramadorTests(Base):
    def test_arranca_de_una_y_vigila_sin_descartar_tareas_atrasadas(self):
        with mock.patch("hospital.tareas.programador.BackgroundScheduler") as clase:
            programador.start()
        self.assertEqual(clase.call_args.kwargs["job_defaults"]["misfire_grace_time"], None)
        trabajos = {c.kwargs["id"]: c for c in clase.return_value.add_job.call_args_list}
        self.assertEqual(sorted(trabajos), ["tareas_al_arrancar", "vigia_de_pendientes"])
        arranque = trabajos["tareas_al_arrancar"]
        self.assertEqual(arranque.args[:2], (programador.tarea_arranque, "date"))
        self.assertLess(arranque.kwargs["run_date"], datetime.now() + timedelta(seconds=10))
        self.assertEqual(trabajos["vigia_de_pendientes"].args[:2], (programador.tarea_vigia, "interval"))

    def test_arranque_hace_mantenimiento_y_luego_respaldo_sin_mirar_la_hora(self):
        orden = []
        with mock.patch.object(programador, "tarea_mantenimiento_pendiente", lambda: orden.append("mantenimiento")), \
                mock.patch.object(automaticos, "verificar_y_ejecutar_catchup_backup", lambda **k: orden.append(("respaldo", k))):
            programador.tarea_arranque()
        self.assertEqual(orden, ["mantenimiento", ("respaldo", {})])

    def test_vigia_respeta_la_hora_del_respaldo(self):
        with mock.patch.object(programador, "tarea_mantenimiento_pendiente"), \
                mock.patch.object(automaticos, "verificar_y_ejecutar_catchup_backup") as respaldo:
            programador.tarea_vigia()
        respaldo.assert_called_once_with(respetar_hora=True)


class RespaldoPendienteTests(Base):
    AHORA = datetime(2026, 11, 5, 10, 0)

    def correr(self, respetar_hora=True, ahora=None, **config):
        base = {"enabled": True, "frecuencia": "diario", "hora_ejecucion": "02:00", "ultimo_respaldo": "2026-11-04 02:00:00"}
        if not Trabajador.objects.exists():
            crear_trabajador()
        with mock.patch.object(automaticos, "obtener_config_backup_auto", return_value={**base, **config}), \
                mock.patch.object(automaticos, "crear_notificacion_backup"), \
                mock.patch.object(automaticos, "ejecutar_respaldo_automatico", return_value=(True, "")) as respaldo:
            automaticos.verificar_y_ejecutar_catchup_backup(respetar_hora=respetar_hora, ahora=ahora or self.AHORA)
        return respaldo

    def test_antes_de_la_hora_no_se_ejecuta(self):
        self.correr(ahora=datetime(2026, 11, 5, 1, 0)).assert_not_called()

    def test_al_llegar_la_hora_se_ejecuta_como_programado(self):
        respaldo = self.correr(ahora=datetime(2026, 11, 5, 2, 5))
        respaldo.assert_called_once_with(motivo="Programado recurrente")

    def test_muy_tarde_cuenta_como_recuperacion(self):
        respaldo = self.correr(ahora=datetime(2026, 11, 5, 9, 0))
        self.assertIn("Recuperación", respaldo.call_args.kwargs["motivo"])

    def test_ya_hecho_hoy_no_se_repite(self):
        self.correr(ultimo_respaldo="2026-11-05 02:00:00").assert_not_called()

    def test_respeta_la_frecuencia_semanal(self):
        self.correr(frecuencia="semanal").assert_not_called()
        self.correr(frecuencia="semanal", ultimo_respaldo="2026-10-29 02:00:00").assert_called_once()

    def test_un_respaldo_fallido_no_se_reintenta_cada_rato(self):
        self.assertEqual(self.correr().call_count, 1)
        self.assertEqual(self.correr().call_count, 0)

    def test_al_arrancar_no_espera_la_hora(self):
        self.correr(respetar_hora=False, ahora=datetime(2026, 11, 5, 1, 0)).assert_called_once()

    def test_no_interrumpe_otro_respaldo(self):
        cache.set("system_backup_lock", "true", timeout=60)
        self.correr().assert_not_called()

    def test_desactivado_no_se_ejecuta(self):
        self.correr(enabled=False).assert_not_called()


class AuditoriaTests(Base):
    def test_informacion_academica_cuenta_como_requisito(self):
        t = crear_trabajador(tipo_personal="empleado")
        exp = Expediente.objects.create(trabajador=t, categoria="info_academica")
        faltantes = auditar_integridad_trabajador(t)["campos_faltantes"]
        self.assertIn("Expediente: Información Académica (Título / Soporte)", faltantes)
        academica = InfoAcademica(expediente=exp)
        academica.titulo_obtenido = "Licenciada"
        academica.save()
        faltantes = auditar_integridad_trabajador(t)["campos_faltantes"]
        self.assertNotIn("Expediente: Información Académica (Título / Soporte)", faltantes)

    def test_masiva_no_consulta_por_cada_trabajador(self):
        for i in range(3):
            t = crear_trabajador(str(13000000 + i), tipo_personal="empleado")
            Expediente.objects.create(trabajador=t, categoria="info_academica")
        with CaptureQueriesContext(connection) as pocos:
            auditar_integridad_masiva()
        for i in range(3, 9):
            t = crear_trabajador(str(13000000 + i), tipo_personal="empleado")
            Expediente.objects.create(trabajador=t, categoria="info_academica")
        Trabajador.objects.update(porcentaje_datos=0)
        with CaptureQueriesContext(connection) as muchos:
            auditar_integridad_masiva()
        self.assertLessEqual(len(muchos) - len(pocos), 3)

    def test_masiva_invalida_listados_solo_si_algo_cambio(self):
        crear_trabajador()
        auditar_integridad_masiva()
        version = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
        self.assertEqual(auditar_integridad_masiva(), 0)
        self.assertEqual(obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY), version)


class CambiosSinReconstruirTodoTests(Base):
    def contar_filas(self):
        real = _filas_listado
        conteo = []

        def contando(filas):
            resultado = real(filas)
            conteo.append(len(resultado))
            return resultado
        return mock.patch("hospital.servicios.personal.listados._filas_listado", contando), conteo

    def preparar(self):
        self.cargo = Cargo.objects.create(nombre="Enfermera")
        self.t = crear_trabajador(cargo=self.cargo)
        crear_trabajador("12000002")
        obtener_trabajadores_por_estatus("activo", "id")
        obtener_data_buscador_universal(True)

    def fila(self):
        return next(x for x in json.loads(obtener_trabajadores_por_estatus("activo", "id")) if x["id"] == self.t.id)

    def test_guardar_expediente_solo_procesa_a_ese_trabajador(self):
        self.preparar()
        parche, conteo = self.contar_filas()
        with parche:
            Expediente.objects.create(trabajador=self.t, categoria="residencia")
        self.assertEqual(conteo, [1])

    def test_el_porcentaje_de_datos_se_actualiza_al_guardar_expediente(self):
        self.preparar()
        antes = self.fila()["porcentaje_datos"]
        exp = Expediente.objects.create(trabajador=self.t, categoria="residencia")
        Residencia.objects.create(expediente=exp, municipio="Libertador", estado="Mérida")
        self.assertGreater(self.fila()["porcentaje_datos"], antes)

    def test_varios_cambios_en_una_operacion_auditan_una_vez(self):
        self.preparar()
        with mock.patch("hospital.signals.expedientes.auditar_integridad_trabajador") as auditar, transaction.atomic():
            exp = Expediente.objects.create(trabajador=self.t, categoria="residencia")
            Residencia.objects.create(expediente=exp, municipio="Libertador", estado="Mérida")
            ArchivoAdicional.objects.create(expediente=exp, archivo=ContentFile(b"x", name="x.pdf"))
        self.assertEqual(auditar.call_count, 1)

    def test_borrar_trabajador_con_expediente_no_registra_errores(self):
        self.preparar()
        Expediente.objects.create(trabajador=self.t, categoria="residencia")
        with self.assertNoLogs("hospital.signals", level="ERROR"), self.assertNoLogs("django.db.backends.base", level="ERROR"):
            self.t.delete()
        self.assertEqual(len(json.loads(obtener_trabajadores_por_estatus("activo", "id"))), 1)

    def test_guardar_cargo_no_descifra_a_nadie_y_el_listado_lo_refleja(self):
        self.preparar()
        parche, conteo = self.contar_filas()
        with parche:
            self.cargo.nombre = "Enfermera Jefe"
            self.cargo.save()
        self.assertEqual(conteo, [])
        self.assertEqual(self.fila()["cargo_nombre"], "Enfermera Jefe")

    def test_cargo_nuevo_no_invalida_listados_pero_si_al_asistente(self):
        self.preparar()
        listados = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
        ia = obtener_version_cache(CACHE_IA_VERSION_KEY)
        Cargo.objects.create(nombre="Nuevo")
        self.assertEqual(obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY), listados)
        self.assertGreater(obtener_version_cache(CACHE_IA_VERSION_KEY), ia)

    def test_borrar_cargo_lo_quita_del_listado(self):
        self.preparar()
        self.cargo.delete()
        self.assertEqual(self.fila()["cargo_nombre"], "-")

    def test_cambiar_grado_de_un_cargo_en_uso_se_refleja(self):
        self.preparar()
        self.cargo.grado.add(GradoInstruccion.objects.create(nombre="Licenciatura"))
        self.assertEqual(self.fila()["cargo_grado_nombre"], "Licenciatura")


class CorreoUnicoTests(Base):
    def test_asistente_y_pantallas_usan_la_misma_funcion(self):
        from hospital.servicios.correo import trabajador as correo_trabajador
        from hospital.servicios.asistente.acciones import estatus, trabajador
        self.assertIs(estatus.enviar_correo_cambio_estatus_en_hilo, correo_trabajador.enviar_correo_cambio_estatus_en_hilo)
        self.assertIs(trabajador.enviar_correo_registro_en_hilo, correo_trabajador.enviar_correo_registro_en_hilo)

    @override_settings(ASIC_ONLINE=True)
    def test_un_envio_fallido_avisa_en_notificaciones(self):
        from hospital.servicios.correo import trabajador as correo_trabajador
        t = crear_trabajador()
        t.correo = "ana@b.co"
        with mock.patch.object(correo_trabajador, "get_smtp_config", return_value=("x@b.co", "clave")), \
                mock.patch("smtplib.SMTP_SSL", side_effect=OSError("sin red")):
            self.assertFalse(correo_trabajador.enviar_correo_registro(t))
        self.assertTrue(Notificacion.objects.filter(tipo="seguridad", titulo__icontains="Correo").exists())


class ArranqueDeTareasTests(Base):
    def test_solo_el_servidor_arranca_las_tareas(self):
        from hospital.apps import es_el_servidor
        with mock.patch("sys.argv", ["system_healthcheck.py"]), mock.patch.dict(os.environ, clear=False):
            os.environ.pop("ASIC_SERVIDOR", None)
            self.assertFalse(es_el_servidor())
            os.environ["ASIC_SERVIDOR"] = "1"
            self.addCleanup(os.environ.pop, "ASIC_SERVIDOR", None)
            self.assertTrue(es_el_servidor())

    def test_runserver_solo_en_el_proceso_que_atiende(self):
        from hospital.apps import es_el_servidor
        with mock.patch("sys.argv", ["manage.py", "runserver"]), mock.patch.dict(os.environ, {"RUN_MAIN": "false"}):
            self.assertFalse(es_el_servidor())
        with mock.patch("sys.argv", ["manage.py", "runserver"]), mock.patch.dict(os.environ, {"RUN_MAIN": "true"}):
            self.assertTrue(es_el_servidor())


class CapasTests(TransactionTestCase):
    def test_nucleo_y_cache_no_importan_modelos(self):
        import ast
        from pathlib import Path
        hospital = Path(__file__).resolve().parent.parent
        for archivo in [*(hospital / "nucleo").glob("*.py"), *(hospital / "cache").glob("*.py")]:
            for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf8"))):
                if isinstance(nodo, ast.ImportFrom):
                    self.assertFalse((nodo.module or "").startswith(("hospital.models", "hospital.servicios", "hospital.views")), archivo.name)


class AccesoMasivoAExpedientesTests(Base):
    def alertas(self):
        return Notificacion.objects.filter(tipo="seguridad", titulo__icontains="Acceso Masivo").count()

    def test_avisa_una_vez_al_pasar_de_quince_expedientes(self):
        trabajadores = [crear_trabajador(str(14000000 + i)) for i in range(16)]
        for t in trabajadores[:14]:
            self.assertEqual(self.client.get(f"/expedientes/trabajador/{t.id}/").status_code, 200)
        self.assertEqual(self.alertas(), 0)
        for t in trabajadores[14:]:
            self.client.get(f"/expedientes/trabajador/{t.id}/")
        self.assertEqual(self.alertas(), 1)

    def test_exportar_tambien_cuenta(self):
        t = crear_trabajador()
        for _ in range(15):
            self.client.get(f"/expedientes/trabajador/{t.id}/exportar/csv/")
        self.assertEqual(self.alertas(), 1)
