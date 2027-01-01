import json
import os
import shutil
import tempfile
import threading
import time
from datetime import date
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from hospital.nucleo.cifrado import encrypt_value
from hospital.models import (
    CategoriaDocumento,
    ClientSettings,
    Documento,
    Noticia,
    PerfilSeguridadUsuario,
    RegistroSeguridad,
    Trabajador,
)

CACHE_PRUEBAS = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "pruebas-sistema"}}
MOVIL = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile/15E148"


@override_settings(CACHES=CACHE_PRUEBAS)
class Base(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(raise_request_exception=False)
        self.admin = User.objects.create_user("jefe", email="jefe@correo.com", password="Clave#Segura1")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])

    def trabajador(self, cedula="44444444"):
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5)
        t.nombres, t.apellidos, t.cedula = "Luz", "Sol", cedula
        t.save()
        return t


class MediaProtegidaTests(Base):
    def setUp(self):
        super().setUp()
        self.raiz = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.raiz, True)
        for carpeta, nombre, texto in [("identidad", "c.txt", "CEDULA"), ("logos", "l.txt", "LOGO")]:
            os.makedirs(os.path.join(self.raiz, carpeta))
            with open(os.path.join(self.raiz, carpeta, nombre), "w") as f:
                f.write(texto)
        ajuste = override_settings(MEDIA_ROOT=self.raiz)
        ajuste.enable()
        self.addCleanup(ajuste.disable)

    def contenido(self, resp):
        return b"".join(resp.streaming_content) if resp.streaming else resp.content

    def test_rutas_trampa_no_entregan_archivos_privados(self):
        for ruta in ["logos/../identidad/c.txt", "public/../identidad/c.txt", "logos/./../identidad/c.txt",
                     "logos/%2e%2e/identidad/c.txt", "logos/..%2fidentidad/c.txt", "logos/..\\identidad/c.txt",
                     "logos//../identidad/c.txt", "./identidad/c.txt", "imagenes_noticias/../../identidad/c.txt"]:
            resp = self.client.get(f"/media/{ruta}")
            self.assertNotEqual(resp.status_code, 200, ruta)
            self.assertNotIn(b"CEDULA", self.contenido(resp), ruta)

    def test_privado_exige_sesion_y_publico_no(self):
        self.assertEqual(self.client.get("/media/identidad/c.txt").status_code, 302)
        self.assertEqual(self.client.get("/media/logos/l.txt").status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/media/identidad/c.txt").status_code, 200)

    def test_admin_tampoco_sale_de_la_carpeta_media(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/media/identidad/../../secreto.txt").status_code, 404)


class ConstanciasPublicasTests(Base):
    def setUp(self):
        super().setUp()
        config = mock.patch("hospital.views.constancias.publico.obtener_config_o_error", return_value=(mock.Mock(), None))
        config.start()
        self.addCleanup(config.stop)
        self.t = self.trabajador()

    def buscar(self, cedula="44444444", ruta="/publico/constancia-trabajo/", **extra):
        return self.client.get(ruta, {"cedula": cedula}, **extra)

    def test_bloquea_tras_cinco_fallos_por_cedula(self):
        for _ in range(5):
            self.assertIsNone(self.buscar(cedula="99999999").context_data["trabajador"])
        resp = self.buscar(cedula="99999999")
        self.assertIsNone(resp.context_data["trabajador"])
        self.assertTrue(resp.context_data["bloqueo_intentos"])
        self.assertIsNone(self.client.session.get("publico_autorizado_trabajador_id"))

    def test_cedula_valida_autoriza_descarga(self):
        self.assertEqual(self.buscar().context_data["trabajador"].id, self.t.id)
        self.assertEqual(self.client.session.get("publico_autorizado_trabajador_id"), self.t.id)

    def test_bloquea_por_ip_al_probar_muchas_cedulas(self):
        for i in range(20):
            self.buscar(cedula=str(10000000 + i))
        self.assertTrue(self.buscar().context_data["bloqueo_intentos"])

    def test_cambiar_x_forwarded_for_no_evade_el_bloqueo(self):
        for i in range(20):
            self.buscar(cedula=str(10000000 + i), HTTP_X_FORWARDED_FOR=f"10.0.0.{i}")
        self.assertTrue(self.buscar().context_data["bloqueo_intentos"])

    def test_mensaje_visible_en_pc_y_movil_de_las_tres_pantallas(self):
        for _ in range(5):
            self.buscar(cedula="99999999")
        for ruta in ["/publico/constancia-trabajo/", "/publico/aceptacion/", "/publico/ubicacion/"]:
            for agente in ["Mozilla/5.0 (X11; Linux x86_64)", MOVIL]:
                resp = self.buscar(cedula="99999999", ruta=ruta, HTTP_USER_AGENT=agente)
                self.assertContains(resp, "Demasiados intentos", msg_prefix=f"{ruta} {agente}")


class CorreoRecuperacionTests(Base):
    def test_responde_sin_esperar_al_servidor_de_correo(self):
        ClientSettings.objects.create(user=self.admin, smtp_email="s@x.co", smtp_password_encrypted=encrypt_value("p"), endpoint="x")
        liberar, enviado = threading.Event(), threading.Event()

        class SmtpLento:
            def __init__(self, *a, **k):
                liberar.wait(5)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def login(self, *a):
                pass

            def sendmail(self, *a):
                enviado.set()

        with mock.patch("smtplib.SMTP_SSL", SmtpLento):
            inicio = time.monotonic()
            resp = self.client.post("/password_reset_by_username/", {"username": "jefe"})
            self.assertLess(time.monotonic() - inicio, 3)
            self.assertEqual(resp.status_code, 302)
            self.assertFalse(enviado.is_set())
            liberar.set()
            self.assertTrue(enviado.wait(5))


class CerrarSesionTests(Base):
    def test_get_y_post_cierran_sesion(self):
        for metodo in (self.client.get, self.client.post):
            self.client.force_login(self.admin)
            self.assertEqual(metodo("/logout/").status_code, 302)
            self.assertNotIn("_auth_user_id", self.client.session)


class ParidadMovilTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)
        self.t = self.trabajador()

    def test_busqueda_movil_por_cedula_y_nombre(self):
        for ruta in ["/buscar-planilla/", "/constancia-aceptacion/"]:
            for q in ["44444444", "Luz"]:
                resp = self.client.get(ruta, {"q": q}, HTTP_USER_AGENT=MOVIL)
                self.assertEqual(len(resp.context_data["trabajadores"]), 1, f"{ruta} {q}")
            self.assertEqual(len(self.client.get(ruta, {"q": "NoExiste"}, HTTP_USER_AGENT=MOVIL).context_data["trabajadores"]), 0)

    def test_busqueda_pc_sigue_igual(self):
        resp = self.client.get("/buscar-planilla/", {"cedula_codigo": "44444444"})
        self.assertEqual(len(resp.context_data["trabajadores"]), 1)

    def test_enlace_de_recuperacion_vencido_en_movil(self):
        anonimo = Client(raise_request_exception=False)
        resp = anonimo.get("/reset/x/x/", HTTP_USER_AGENT=MOVIL)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Enlace Expirado")

    def test_excel_de_suspendidos_en_movil(self):
        resp = self.client.get("/suspendidos/", HTTP_USER_AGENT=MOVIL)
        self.assertContains(resp, "/exportar")

    def test_editar_desde_expediente_en_movil(self):
        resp = self.client.get(f"/expedientes/trabajador/{self.t.id}/", HTTP_USER_AGENT=MOVIL)
        self.assertContains(resp, reverse("editar_trabajador", kwargs={"id": self.t.id}))

    def test_registro_movil_avisa_si_faltan_catalogos(self):
        resp = self.client.get(reverse("registrar_trabajador"), HTTP_USER_AGENT=MOVIL)
        self.assertContains(resp, "modalDatosFaltantes")

    def test_monitor_movil_permite_elegir_rango(self):
        resp = self.client.get(reverse("monitor_seguridad"), HTTP_USER_AGENT=MOVIL)
        self.assertContains(resp, 'name="rango"')


@override_settings(CACHES=CACHE_PRUEBAS)
class CierreParaProduccionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("adm_cierre", password="x")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])

    def test_html_lleva_politica_de_contenido_y_sin_origenes_abiertos(self):
        politica = self.client.get("/adminlogin/")["Content-Security-Policy"]
        self.assertIn("default-src 'self'", politica)
        self.assertIn("object-src 'none'", politica)
        self.assertIn("connect-src 'self'", politica)
        self.assertNotIn("*;", politica)
        self.assertNotIn(" https:;", politica)

    def test_cookies_seguras_solo_por_https(self):
        self.assertTrue(self.client.get("/adminlogin/", secure=True).cookies["csrftoken"]["secure"])
        self.assertFalse(self.client.get("/adminlogin/").cookies["csrftoken"]["secure"])

    def test_llave_de_rescate_se_bloquea_tras_cinco_fallos(self):
        ruta = "/recuperar-llave/"
        for i in range(5):
            archivo = SimpleUploadedFile("k.key", b"ASIC-AAAA-BBBB-%04X" % i)
            self.assertEqual(self.client.post(ruta, {"username": "adm_cierre", "archivo_key": archivo}).status_code, 200)
        self.assertRedirects(self.client.get(ruta), "/acceso/", fetch_redirect_response=False)
        self.assertTrue(RegistroSeguridad.objects.filter(accion="BLOQUEO_RECUPERACION_LLAVE").exists())

    def test_la_llave_correcta_limpia_los_fallos(self):
        import hashlib
        PerfilSeguridadUsuario.objects.update_or_create(
            user=self.admin, defaults={"recovery_key_hash": hashlib.sha256(b"ASIC-AAAA-BBBB-CCCC").hexdigest()},
        )
        self.client.post("/recuperar-llave/", {"username": "adm_cierre", "archivo_key": SimpleUploadedFile("k.key", b"ASIC-0000-0000-0000")})
        respuesta = self.client.post("/recuperar-llave/", {"username": "adm_cierre", "archivo_key": SimpleUploadedFile("k.key", b"ASIC-AAAA-BBBB-CCCC")})
        self.assertRedirects(respuesta, "/establecer-clave/", fetch_redirect_response=False)
        self.assertEqual(cache.get("sec_fails_llave_127.0.0.1", 0), 0)

    def test_progreso_avisa_cuando_falla_y_acepta_sin_porcentaje(self):
        from hospital.servicios.respaldos.progreso import get_progress_file, update_progress_local
        def estado():
            with open(get_progress_file(9876), encoding="utf-8") as f:
                return json.load(f)["status"]
        self.addCleanup(lambda: os.path.exists(get_progress_file(9876)) and os.remove(get_progress_file(9876)))
        update_progress_local(9876, "Error: Contraseña errónea", 0)
        self.assertEqual(estado(), "error")
        update_progress_local(9876, "Trabajando", None)
        self.assertEqual(estado(), "running")
        update_progress_local(9876, "Listo", 100)
        self.assertEqual(estado(), "finished")

    def test_errores_del_zip_se_explican(self):
        from hospital.servicios.respaldos.progreso import explicar_error_de_restauracion as explicar
        self.assertIn("dañado", explicar(Exception("Bad HMAC check for file 'secure_data.zip'")))
        self.assertIn("dañado", explicar(Exception("File is not a zip file")))
        self.assertEqual(explicar(Exception("Contraseña errónea")), "Contraseña errónea")

    def test_eliminar_noticia_solo_borra_por_post(self):
        noticia = Noticia.objects.create(titulo="Prueba", contenido="Contenido de prueba")
        self.client.force_login(self.admin)
        ruta = f"/noticias/eliminar/{noticia.id}/"
        self.assertRedirects(self.client.get(ruta), "/noticias/admin/", fetch_redirect_response=False)
        self.assertTrue(Noticia.objects.filter(id=noticia.id).exists())
        self.client.post(ruta)
        self.assertFalse(Noticia.objects.filter(id=noticia.id).exists())

    def test_noticia_inactiva_oculta_para_publico(self):
        noticia = Noticia.objects.create(titulo="Borrador", contenido="Contenido reservado", activo=False)
        self.assertEqual(self.client.get(f"/noticias/{noticia.id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/noticias/{noticia.id}/reaccion/", {"tipo": "like"}).status_code, 404)
        self.assertEqual(self.client.get(f"/noticias/{noticia.id}/reaccion/detalles/").status_code, 404)
        self.assertEqual(self.client.get(f"/noticias/{noticia.id}/descargar/todo/").status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/noticias/{noticia.id}/").status_code, 200)

    def test_respuesta_no_cruza_a_comentario_de_otra_noticia(self):
        from hospital.models import Comentario, Respuesta
        n1 = Noticia.objects.create(titulo="Noticia 1", contenido="Contenido de la primera noticia", activo=True)
        n2 = Noticia.objects.create(titulo="Noticia 2", contenido="Contenido de la segunda noticia", activo=True)
        comentario_n2 = Comentario.objects.create(noticia=n2, nombre="Carlos", contenido="Comentario original")
        resp = self.client.post(
            f"/noticias/{n1.id}/",
            {"comentario_id": str(comentario_n2.id), "nombre": "Eva", "contenido": "Intento cruzado"},
        )
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(Respuesta.objects.filter(comentario=comentario_n2).exists())

    def test_reaccion_no_invalida_cache_ia_y_acepta_avif(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from hospital.cache.claves import CACHE_IA_VERSION_KEY
        from hospital.cache.versiones import obtener_version_cache
        from hospital.forms.noticias import ComentarioForm
        from hospital.models import Comentario
        from hospital.servicios.noticias.portal import obtener_noticias_paginadas_cache

        noticia = Noticia.objects.create(titulo="Activa", contenido="Contenido visible para todos", activo=True)
        ver_ia_antes = obtener_version_cache(CACHE_IA_VERSION_KEY)
        resp = self.client.post(f"/noticias/{noticia.id}/reaccion/", {"tipo": "like"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(obtener_version_cache(CACHE_IA_VERSION_KEY), ver_ia_antes)

        feed = obtener_noticias_paginadas_cache(page=1)
        self.assertEqual(feed["noticias"][0]["total_reacciones"], 1)

        avif_fake = SimpleUploadedFile("foto.avif", b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avifmif1", content_type="image/avif")
        form = ComentarioForm(data={"nombre": "Ana", "contenido": "Excelente nota"}, files={"archivo": avif_fake})
        self.assertTrue(form.is_valid(), form.errors)
        c = Comentario(noticia=noticia, nombre="Ana", contenido="Hola", archivo="comentarios_archivos/foto.avif")
        self.assertTrue(c.es_imagen)

    def test_expedientes_supervisor_no_crea_y_edicion_es_atomica_y_sin_n1(self):
        import io
        import zipfile
        from datetime import date
        from hospital.models import Expediente, Trabajador
        from hospital.servicios.expedientes.integridad import auditar_integridad_masiva

        t = Trabajador(sexo="M", fecha_nacimiento=date(1985, 5, 5), fecha_ingreso=date(2015, 1, 1), estatus="activo")
        t.nombres, t.apellidos, t.cedula = "Luis", "Mendoza", "19876543"
        t.save()

        sup = User.objects.create_user("sup_exp", password="x")
        sup.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        self.client.force_login(sup)
        self.assertRedirects(
            self.client.get(f"/trabajador/{t.id}/plus_expediente/"),
            "/no-autorizado/",
            fetch_redirect_response=False,
        )

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/trabajador/{t.id}/plus_expediente/").status_code, 200)
        exp = Expediente.objects.create(trabajador=t, categoria="residencia", anotacion="Original")
        exe_malo = SimpleUploadedFile("virus.exe", b"MZ\x90\x00fake", content_type="application/octet-stream")
        self.client.post(
            f"/expediente/editar/{exp.id}/",
            {"anotacion": "Modificada", f"edit_exp_{exp.id}-archivos_nuevos": exe_malo},
        )
        exp.refresh_from_db()
        self.assertEqual(exp.anotacion, "Original")

        exp.anotacion = "=HYPERLINK(\"http://evil\")"
        exp.save(update_fields=["anotacion"])
        r_csv = self.client.get(f"/expedientes/trabajador/{t.id}/exportar/csv/")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("'=HYPERLINK", r_csv.content.decode("utf-8-sig"))

        r_zip = self.client.get(f"/expedientes/trabajador/{t.id}/exportar/zip/")
        self.assertEqual(r_zip.status_code, 200)
        zip_bytes = b"".join(r_zip.streaming_content)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            self.assertIn("INFORMACION_TRABAJADOR.txt", zf.namelist())
            self.assertIn("MATRIZ_EXPEDIENTES.csv", zf.namelist())

        Expediente.objects.create(trabajador=t, categoria="datos_bancarios")
        Expediente.objects.create(trabajador=t, categoria="info_academica")
        with self.assertNumQueries(5):
            auditar_integridad_masiva()

    def test_planillas_permisos_aislamiento_papelera_excel_y_cache(self):
        import json
        from hospital.cache.claves import CACHE_NOTICIAS_VERSION_KEY
        from hospital.cache.versiones import obtener_version_cache
        from hospital.models import PlanillaDinamica, RespuestaPlanilla

        campos = [{"type": "text", "name": "obs", "label": "Observación"}]
        p1 = PlanillaDinamica.objects.create(nombre='Planilla "Prueba"\r\n1', campos=campos)
        p2 = PlanillaDinamica.objects.create(nombre="Planilla Dos", campos=campos)
        p_trash = PlanillaDinamica.objects.create(nombre="En Papelera", campos=campos, en_papelera=True)
        r2 = RespuestaPlanilla.objects.create(planilla=p2, datos={"obs": "=SUM(A1:A2)"})

        sup = User.objects.create_user("sup_plan", password="x")
        sup.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        self.client.force_login(sup)
        r_forb = self.client.post(
            "/planillas/completas/",
            {"accion": "guardar", "planilla_id": str(p1.id), "datos": json.dumps({"obs": "Hack"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_forb.status_code, 403)
        r_read = self.client.post(
            "/planillas/completas/",
            {"accion": "obtener_respuestas", "planilla_id": str(p2.id)},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_read.status_code, 200)

        self.client.force_login(self.admin)
        r_cross = self.client.post(
            "/planillas/completas/",
            {"accion": "editar_respuesta", "planilla_id": str(p1.id), "respuesta_id": str(r2.id), "datos": json.dumps({"obs": "X"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_cross.status_code, 404)

        self.assertEqual(self.client.get(f"/planillas/usar/?planilla={p_trash.id}").status_code, 404)
        self.assertNotIn("En Papelera", self.client.get("/planillas/").content.decode("utf-8"))

        r_no_col = self.client.post(f"/planillas/descargar/{p1.id}/", {"mis_columnas": ["inexistente"]})
        self.assertEqual(r_no_col.status_code, 400)
        r_xls = self.client.post(f"/planillas/descargar/{p1.id}/", {"ids_filas": ["abc", str(r2.id)], "mis_columnas": ["obs"]})
        self.assertEqual(r_xls.status_code, 200)
        self.assertNotIn("\r", r_xls["Content-Disposition"])
        self.assertNotIn("\n", r_xls["Content-Disposition"])

        ver_not_antes = obtener_version_cache(CACHE_NOTICIAS_VERSION_KEY)
        with self.captureOnCommitCallbacks(execute=True):
            p2.nombre = "Planilla Dos Editada"
            p2.save()
        self.assertEqual(obtener_version_cache(CACHE_NOTICIAS_VERSION_KEY), ver_not_antes)

    def test_auditoria_solo_se_exporta_en_excel(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/monitor-seguridad/exportar-pdf/").status_code, 404)
        pagina = self.client.get("/monitor-seguridad/").content.decode()
        self.assertNotIn("Informe PDF", pagina)
        self.assertIn("Exportar Excel", pagina)
        self.assertEqual(self.client.get("/monitor-seguridad/exportar-excel/").status_code, 200)

    def test_constructor_de_planillas_solo_en_computadora(self):
        self.client.force_login(self.admin)
        telefono = {"HTTP_USER_AGENT": MOVIL}
        self.assertRedirects(self.client.get("/planilla/crear/", **telefono), "/planillas/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/planilla/crear/").status_code, 200)

    def test_ruta_huerfana_eliminada(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin-dashboard-cards/").status_code, 404)

    def test_respaldo_exige_contrasena_de_ocho(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post("/backup-restore/", {"backup": "true", "password": "corta77"})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("8", respuesta.json()["message"])

    def test_pantalla_mantenimiento_desktop_y_movil(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/respaldos/simular-mantenimiento/").status_code, 404)

        try:
            cache.set("system_backup_lock", "true", timeout=60)

            r_bloqueado = self.client.get("/admin-dashboard/")
            self.assertEqual(r_bloqueado.status_code, 503)
            self.assertContains(r_bloqueado, "Sistema en Mantenimiento", status_code=503)
            self.assertContains(r_bloqueado, "btnAbrirJuego", status_code=503)

            r_movil = self.client.get("/admin-dashboard/", HTTP_USER_AGENT=MOVIL)
            self.assertEqual(r_movil.status_code, 503)
            self.assertContains(r_movil, "Sistema en Resguardo", status_code=503)
            self.assertContains(r_movil, "canvasTouchArea", status_code=503)
        finally:
            cache.delete("system_backup_lock")

        self.assertEqual(self.client.get("/admin-dashboard/").status_code, 200)

    def test_importar_documento_externo(self):
        self.client.force_login(self.admin)
        r_get = self.client.get("/documento/importar/")
        self.assertEqual(r_get.status_code, 405)

        r_vacio = self.client.post("/documento/importar/", follow=True)
        self.assertRedirects(r_vacio, "/biblioteca/")

        cat = CategoriaDocumento.objects.create(nombre="Informes Generales")
        pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
        pdf_file = SimpleUploadedFile("informe_guardia_nocturna.pdf", pdf_bytes, content_type="application/pdf")

        r_post = self.client.post(
            "/documento/importar/",
            {
                "archivo_adjunto": pdf_file,
                "titulo": "Informe Guardia Nocturna",
                "categoria": cat.id,
            },
            follow=True,
        )
        self.assertRedirects(r_post, "/biblioteca/")

        doc = Documento.objects.filter(titulo="Informe Guardia Nocturna").first()
        self.assertIsNotNone(doc)
        self.assertEqual(doc.categoria, cat)
        self.assertTrue(bool(doc.archivo_adjunto))
        self.assertIn("informe_guardia_nocturna", doc.archivo_adjunto.name)

        pdf_file2 = SimpleUploadedFile("protocolo_emergencias.pdf", pdf_bytes, content_type="application/pdf")
        r_ajax = self.client.post(
            "/documento/importar/",
            {"archivo_adjunto": pdf_file2},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_ajax.status_code, 200)
        self.assertEqual(r_ajax.json()["status"], "ok")


class MotorRespaldosIntegridadYProgresoTests(Base):
    def test_bunker_hibrido_verifica_hash_antes_de_extraer_y_rechaza_clave_invalida(self):
        from hospital.servicios.respaldos.bunker import (
            crear_bunker_hibrido,
            motor_restauracion_bunker,
            pyzipper,
        )
        from hospital.servicios.respaldos.cifrado import calculate_sha256, get_master_key

        with tempfile.TemporaryDirectory() as tmp:
            sql_path = os.path.join(tmp, "backup.sql")
            man_path = os.path.join(tmp, "manifest.json")
            media_dir = os.path.join(tmp, "media_src")
            os.makedirs(media_dir, exist_ok=True)
            with open(sql_path, "w", encoding="utf-8") as f:
                f.write("SELECT 1;\n")
            with open(man_path, "w", encoding="utf-8") as f:
                json.dump({"sql_sha": calculate_sha256(sql_path), "db_engine": "sqlite"}, f)
            with open(os.path.join(media_dir, "foto.avif"), "wb") as f:
                f.write(b"\x00\x00\x00\x1cftypavif")

            bunker_zip = crear_bunker_hibrido(tmp, sql_path, man_path, media_dir, custom_pwd="ClaveHibrida#2026")
            from hospital.servicios.respaldos.bunker import verificar_integridad_bunker

            pasos = []
            crear_bunker_hibrido(
                tmp, sql_path, man_path, media_dir, custom_pwd="ClaveHibrida#2026",
                progress_callback=lambda pct, msg: pasos.append((pct, msg)),
            )
            self.assertTrue(any("Verificando integridad" in m for _, m in pasos))
            self.assertTrue(any("Integridad verificada" in m for _, m in pasos))
            res_verif = verificar_integridad_bunker(bunker_zip, custom_pwd="ClaveHibrida#2026")
            self.assertTrue(res_verif["ok"])
            self.assertTrue(res_verif["inner_hash_ok"])
            self.assertTrue(res_verif["sql_sha_ok"])
            self.assertEqual(res_verif["archivos_media"], 1)

            out_sin = os.path.join(tmp, "out_sin")
            os.makedirs(out_sin)
            with self.assertRaisesRegex(Exception, "requiere contraseña"):
                motor_restauracion_bunker(bunker_zip, out_sin, custom_pwd=None)

            out_mal = os.path.join(tmp, "out_mal")
            os.makedirs(out_mal)
            with self.assertRaisesRegex(Exception, "Contraseña errónea"):
                motor_restauracion_bunker(bunker_zip, out_mal, custom_pwd="Incorrecta999")

            out_ok = os.path.join(tmp, "out_ok")
            os.makedirs(out_ok)
            self.assertTrue(motor_restauracion_bunker(bunker_zip, out_ok, custom_pwd="ClaveHibrida#2026"))
            self.assertTrue(os.path.exists(os.path.join(out_ok, "backup.sql")))
            self.assertTrue(os.path.exists(os.path.join(out_ok, "media", "foto.avif")))

            tampered_zip = os.path.join(tmp, "tampered.zip")
            with pyzipper.AESZipFile(bunker_zip, "r") as z_src:
                z_src.setpassword(get_master_key())
                vigilante = json.loads(z_src.read("vigilante.json").decode("utf-8"))
                secure_bytes = z_src.read("secure_data.zip")
            vigilante["inner_hash"] = "0" * 64
            with pyzipper.AESZipFile(tampered_zip, "w", compression=pyzipper.ZIP_STORED, encryption=pyzipper.WZ_AES) as z_dst:
                z_dst.setpassword(get_master_key())
                z_dst.writestr("vigilante.json", json.dumps(vigilante))
                z_dst.writestr("secure_data.zip", secure_bytes)

            out_tampered = os.path.join(tmp, "out_tampered")
            os.makedirs(out_tampered)
            with self.assertRaisesRegex(Exception, "hash del contenido no coincide"):
                motor_restauracion_bunker(tampered_zip, out_tampered, custom_pwd="ClaveHibrida#2026")
            self.assertFalse(os.path.exists(os.path.join(out_tampered, "backup.sql")))

    def test_restaurar_base_datos_rechaza_sql_sha_alterado(self):
        from hospital.servicios.respaldos.base_datos import restaurar_base_datos

        with tempfile.TemporaryDirectory() as tmp:
            sql_path = os.path.join(tmp, "backup.sql")
            with open(sql_path, "w", encoding="utf-8") as f:
                f.write("CREATE TABLE prueba (id INTEGER);\n")
            with self.assertRaisesRegex(Exception, "firma de integridad del archivo SQL no coincide"):
                restaurar_base_datos(sql_path, tmp, man_info={"sql_sha": "f" * 64, "db_engine": "sqlite"})

    def test_progreso_local_y_restore_background_task_reportan_error_y_clave_hibrida(self):
        from hospital.servicios.respaldos.bunker import crear_bunker_hibrido
        from hospital.servicios.respaldos.cifrado import calculate_sha256
        from hospital.servicios.respaldos.progreso import (
            generar_token_progreso,
            get_progress_file,
            update_progress_local,
        )
        from hospital.servicios.respaldos.tareas_nube import restore_background_task

        uid = 999881
        prog_file = get_progress_file(uid)
        self.addCleanup(lambda: os.path.exists(prog_file) and os.remove(prog_file))

        update_progress_local(uid, "Este respaldo requiere contraseña.", 0, status="error", is_hybrid_request=True)

        # Sin sesión ni token firmado debe rechazar la consulta, aunque pasen user_id por GET
        self.assertEqual(self.client.get(f"/get_progress/?user_id={uid}").status_code, 403)
        self.assertEqual(self.client.get("/get_progress/?token=firma-invalida").status_code, 403)

        # Con el token HMAC temporal sigue respondiendo aunque django_session se reinicie durante un restore
        token = generar_token_progreso(uid)
        resp_token = self.client.get(f"/get_progress/?token={token}")
        self.assertEqual(resp_token.status_code, 200)
        data = resp_token.json()
        self.assertEqual(data["status"], "error")
        self.assertTrue(data["is_hybrid_request"])

        # Si el token venció o es inválido pero el ADMIN sigue con sesión activa, debe responder 200
        self.client.force_login(self.admin)
        resp_admin_token_vencido = self.client.get("/get_progress/?token=token-vencido-o-invalido")
        self.assertEqual(resp_admin_token_vencido.status_code, 200)
        self.client.logout()

        with tempfile.TemporaryDirectory() as tmp:
            sql_path = os.path.join(tmp, "backup.sql")
            man_path = os.path.join(tmp, "manifest.json")
            with open(sql_path, "w", encoding="utf-8") as f:
                f.write("SELECT 1;\n")
            with open(man_path, "w", encoding="utf-8") as f:
                json.dump({"sql_sha": calculate_sha256(sql_path)}, f)
            bunker_zip = crear_bunker_hibrido(tmp, sql_path, man_path, None, custom_pwd="ClaveSecreta#2026")

            copia1 = os.path.join(tmp, "copia1.zip")
            copia2 = os.path.join(tmp, "copia2.zip")
            shutil.copy2(bunker_zip, copia1)
            shutil.copy2(bunker_zip, copia2)

            cache.set("system_backup_lock", "true", timeout=600)
            restore_background_task(uid, copia1, custom_pwd=None)
            self.assertIsNone(cache.get("system_backup_lock"))
            data1 = self.client.get(f"/get_progress/?token={token}").json()
            self.assertEqual(data1["status"], "error")
            self.assertTrue(data1["is_hybrid_request"])

            cache.set("system_backup_lock", "true", timeout=600)
            restore_background_task(uid, copia2, custom_pwd="ClaveIncorrecta")
            self.assertIsNone(cache.get("system_backup_lock"))
            data2 = self.client.get(f"/get_progress/?token={token}").json()
            self.assertEqual(data2["status"], "error")
            self.assertFalse(data2["is_hybrid_request"])
            self.assertIn("Contraseña errónea", data2["message"])

    def test_restore_worker_cloud_mantiene_progreso_tras_cache_clear(self):
        from hospital.servicios.respaldos.tareas_nube import restore_worker_cloud

        tid = "cloud-restore-test-1"
        estado_durante_precarga = {}

        class FakeDriveFile:
            def GetContentFile(self, path):
                with open(path, "wb") as f:
                    f.write(b"fake")

        class FakeDrive:
            def CreateFile(self, params):
                return FakeDriveFile()

        def fake_motor(zpath, ext, custom_pwd=None, progress_callback=None):
            with open(os.path.join(ext, "backup.sql"), "w", encoding="utf-8") as f:
                f.write("SELECT 1;")
            with open(os.path.join(ext, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump({}, f)
            return True

        def fake_precarga():
            estado_durante_precarga["lock"] = cache.get("system_backup_lock")
            estado_durante_precarga["progreso"] = cache.get(f"task_progress_{tid}")

        with mock.patch("hospital.servicios.respaldos.tareas_nube.motor_restauracion_bunker", side_effect=fake_motor), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.restaurar_base_datos"), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.precargar_cache_trabajadores", side_effect=fake_precarga), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.precargar_cache_planillas"), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.precargar_cache_noticias"), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.precargar_cache_comentarios"), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.obtener_data_reporte_masivo"), \
             mock.patch("hospital.servicios.respaldos.tareas_nube.obtener_data_grafica"):
            restore_worker_cloud(tid, FakeDrive(), "file-123", "db_test", tempfile.gettempdir())

        self.assertEqual(estado_durante_precarga.get("lock"), "true")
        self.assertIsNotNone(estado_durante_precarga.get("progreso"))
        self.assertEqual(estado_durante_precarga["progreso"]["percent"], 94)

        estado_final = cache.get(f"task_progress_{tid}")
        self.assertEqual(estado_final["status"], "finished")
        self.assertEqual(estado_final["percent"], 100)
        self.assertIsNone(cache.get("system_backup_lock"))

        tid_err = "cloud-restore-test-err"
        with mock.patch(
            "hospital.servicios.respaldos.tareas_nube.motor_restauracion_bunker",
            side_effect=Exception("Contraseña errónea"),
        ):
            restore_worker_cloud(tid_err, FakeDrive(), "file-123", "db_test", tempfile.gettempdir())
        err_state = cache.get(f"task_progress_{tid_err}")
        self.assertEqual(err_state["status"], "error")
        self.assertIn("Contraseña errónea", err_state["error"])
        self.assertIsNone(cache.get("system_backup_lock"))

    def test_drive_config_valida_solo_lectura_y_limpieza_boveda(self):
        from hospital.servicios.respaldos import drive as drive_srv

        with tempfile.TemporaryDirectory() as vault_dir:
            with mock.patch.object(drive_srv, "_drive_auth_dir", return_value=vault_dir):
                secrets_path = os.path.join(vault_dir, "client_secrets.json")
                creds_path = os.path.join(vault_dir, "credentials.json")

                with open(secrets_path, "w", encoding="utf-8") as f:
                    json.dump({"installed": {"client_id": "abc"}}, f)
                self.assertTrue(drive_srv._encrypt_vault(preservar_archivos=False))
                self.assertFalse(os.path.exists(secrets_path))
                self.assertFalse(drive_srv.drive_config_valida(solo_lectura=True))

                self.assertTrue(drive_srv._decrypt_vault())
                with open(creds_path, "w", encoding="utf-8") as f:
                    json.dump({"access_token": "tok"}, f)
                self.assertTrue(drive_srv._encrypt_vault(preservar_archivos=False))
                self.assertTrue(drive_srv.drive_config_valida(solo_lectura=True))

                fake_gauth = mock.MagicMock()
                fake_gauth.settings = {}
                fake_gauth.credentials = object()
                fake_gauth.access_token_expired = False
                with mock.patch.object(drive_srv, "GoogleAuth", return_value=fake_gauth):
                    self.assertTrue(drive_srv.drive_config_valida(solo_lectura=False))
                self.assertFalse(os.path.exists(secrets_path))
                self.assertFalse(os.path.exists(creds_path))

    def test_respaldos_automaticos_movil_bloqueado_solo_pc_servidor(self):
        self.client.force_login(self.admin)
        resp_movil = self.client.get(reverse("monitor_respaldos"), HTTP_USER_AGENT=MOVIL)
        self.assertEqual(resp_movil.status_code, 403)
        html_movil = resp_movil.content.decode("utf-8")
        self.assertIn("Solo disponible en PC Servidor", html_movil)

        resp_ajax = self.client.get(
            reverse("monitor_respaldos"),
            HTTP_USER_AGENT=MOVIL,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp_ajax.status_code, 403)
        self.assertFalse(resp_ajax.json().get("ok"))

        resp_pc = self.client.get(reverse("monitor_respaldos"))
        self.assertEqual(resp_pc.status_code, 200)


class MonitoresBitacoraYNotificacionesTests(Base):
    def test_monitor_seguridad_lista_y_desbloquea_ip_y_supervisor(self):
        from hospital.servicios.seguridad.consultas import _obtener_ips_bloqueadas

        RegistroSeguridad.objects.create(
            usuario_str="admin",
            ip_address="10.0.0.55",
            modulo="auth",
            severidad="CRITICAL",
            accion="FUERZA_BRUTA_ADMIN",
            descripcion="Bloqueo admin de prueba",
        )
        RegistroSeguridad.objects.create(
            usuario_str="sup_prueba",
            ip_address="10.0.0.88",
            modulo="auth",
            severidad="CRITICAL",
            accion="FUERZA_BRUTA_SUPERVISOR",
            descripcion="Bloqueo supervisor de prueba",
        )
        exp = time.time() + 600
        cache.set("sec_blocked_10.0.0.55", exp, timeout=600)
        cache.set("sec_blocked_user_sup_prueba", exp, timeout=600)

        bloqueados = _obtener_ips_bloqueadas()
        tipos = {(b["tipo"], b["ip"], b["usuario"]) for b in bloqueados}
        self.assertIn(("ip", "10.0.0.55", ""), tipos)
        self.assertIn(("usuario", "", "sup_prueba"), tipos)

        self.client.force_login(self.admin)
        r_pc = self.client.get(reverse("monitor_seguridad"))
        self.assertEqual(r_pc.status_code, 200)
        self.assertEqual(r_pc.context["fuerza_bruta_semana"], 2)
        html_pc = r_pc.content.decode("utf-8")
        self.assertIn("10.0.0.55", html_pc)
        self.assertIn("Usuario: sup_prueba", html_pc)

        r_mob = self.client.get(reverse("monitor_seguridad"), HTTP_USER_AGENT=MOVIL)
        self.assertEqual(r_mob.status_code, 200)
        self.assertIn("Usuario: sup_prueba", r_mob.content.decode("utf-8"))

        r_u = self.client.post(reverse("desbloquear_ip_ajax"), {"usuario": "sup_prueba"})
        self.assertEqual(r_u.status_code, 200)
        self.assertEqual(r_u.json()["status"], "ok")
        self.assertIsNone(cache.get("sec_blocked_user_sup_prueba"))

        r_ip = self.client.post(reverse("desbloquear_ip_ajax"), {"ip": "10.0.0.55"})
        self.assertEqual(r_ip.status_code, 200)
        self.assertEqual(r_ip.json()["status"], "ok")
        self.assertIsNone(cache.get("sec_blocked_10.0.0.55"))

    def test_auditoria_middleware_detecta_doble_encoding_y_aplica_throttle(self):
        self.client.get("/?q=%252e%252e%252fetc/passwd")
        self.client.get("/?q=%252e%252e%252fetc/passwd")
        total = RegistroSeguridad.objects.filter(accion="PATRON_MALICIOSO_DETECTADO").count()
        self.assertEqual(total, 1)

    def test_system_stats_normaliza_cpu_y_devuelve_disk_text(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("system_stats"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(data["cpu"], 0.0)
        self.assertLessEqual(data["cpu"], 100.0)
        self.assertIn("Almacenamiento ASIC", data["disk_text"])

    def test_notificaciones_borrar_todas_preserva_seguridad_y_pinta_nivel_error(self):
        from hospital.models import Notificacion

        Notificacion.objects.create(
            titulo="Bloqueo Crítico: 3 Intentos Fallidos (admin)",
            mensaje="Bloqueo de prueba",
            tipo="seguridad",
            leido=False,
        )
        Notificacion.objects.create(
            titulo="Reposos Activos",
            mensaje="1 trabajador en reposo.",
            tipo="reposo",
            leido=False,
        )

        self.client.force_login(self.admin)
        r_pc = self.client.get(reverse("notificaciones"))
        self.assertEqual(r_pc.status_code, 200)
        html_pc = r_pc.content.decode("utf-8")
        self.assertIn("icon-error", html_pc)
        self.assertIn('data-tipo="seguridad"', html_pc)

        r_mob = self.client.get(reverse("notificaciones"), HTTP_USER_AGENT=MOVIL)
        self.assertEqual(r_mob.status_code, 200)
        html_mob = r_mob.content.decode("utf-8")
        self.assertIn("bg-error", html_mob)
        self.assertIn('data-tipo="seguridad"', html_mob)

        r_cfg = self.client.get(reverse("configurar_notificaciones"), HTTP_USER_AGENT=MOVIL)
        self.assertEqual(r_cfg.status_code, 200)
        self.assertIn(f'href="{reverse("notificaciones")}"', r_cfg.content.decode("utf-8"))

        r_del = self.client.post(reverse("borrar_todas_notificaciones"))
        self.assertEqual(r_del.status_code, 200)
        payload = r_del.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["eliminadas"], 1)
        self.assertEqual(payload["preservadas_seguridad"], 1)
        self.assertEqual(payload["restantes_sin_leer"], 1)
        self.assertEqual(Notificacion.objects.count(), 1)

    def test_alerta_reposo_prolongado_respeta_frecuencia(self):
        from datetime import timedelta
        from django.utils import timezone
        from hospital.models import ConfiguracionNotificaciones, Notificacion
        from hospital.servicios.notificaciones.alertas import generar_notificaciones

        ConfiguracionNotificaciones.objects.create(
            id=1,
            jubilacion_activado=False,
            reposo_activado=True,
            reposo_cada_dias=7,
            suspendidos_activado=False,
            cumpleanos_activado=False,
            backup_notificaciones_activado=False,
        )
        t = self.trabajador("55551234")
        t.estatus = "reposo"
        t.fecha_egreso = timezone.localdate() - timedelta(days=40)
        t.save()

        self.assertTrue(generar_notificaciones(forzar=True))
        qs_prol = Notificacion.objects.filter(tipo="reposo", titulo__icontains="+30")
        self.assertEqual(qs_prol.count(), 1)

        qs_prol.update(leido=True)
        generar_notificaciones(forzar=True)
        self.assertEqual(Notificacion.objects.filter(tipo="reposo", titulo__icontains="+30").count(), 1)


class CorreoInstitucionalYSMTPTests(Base):
    def _crear_smtp_cfg(self):
        return ClientSettings.objects.create(
            user=self.admin,
            smtp_email="sistema@ejemplo.com",
            smtp_password_encrypted=encrypt_value("clave-app-1234"),
        )

    def test_envio_correo_aborta_si_documento_precargado_en_papelera_o_falla(self):
        self._crear_smtp_cfg()
        self.client.force_login(self.admin)

        doc_borrado = Documento.objects.create(
            titulo="Circular Eliminada",
            contenido="<p>Contenido</p>",
            en_papelera=True,
        )
        doc_activo = Documento.objects.create(
            titulo="Circular Vigente",
            contenido="<p>Contenido</p>",
            en_papelera=False,
        )

        with mock.patch("smtplib.SMTP_SSL") as smtp:
            r1 = self.client.post(reverse("gmail_trabajador"), {
                "destinatario": "destino@ejemplo.com",
                "asunto": "Prueba",
                "mensaje": "Cuerpo",
                "documento_id_adjunto": str(doc_borrado.id),
            })
            self.assertEqual(r1.status_code, 200)
            self.assertFalse(smtp.called)

            r2 = self.client.post(reverse("gmail_trabajador"), {
                "destinatario": "destino@ejemplo.com",
                "asunto": "Prueba",
                "mensaje": "Cuerpo",
                "documento_id_adjunto": "no-es-numero",
            })
            self.assertEqual(r2.status_code, 200)
            self.assertFalse(smtp.called)

            with mock.patch(
                "hospital.views.biblioteca.documentos._generar_pdf_bytes_desde_html",
                side_effect=RuntimeError("fallo pdf"),
            ):
                r3 = self.client.post(reverse("gmail_trabajador"), {
                    "destinatario": "destino@ejemplo.com",
                    "asunto": "Prueba",
                    "mensaje": "Cuerpo",
                    "documento_id_adjunto": str(doc_activo.id),
                })
            self.assertEqual(r3.status_code, 200)
            self.assertFalse(smtp.called)

    def test_envio_correo_adjunto_unicode_y_vistas_pc_movil(self):
        self._crear_smtp_cfg()
        self.client.force_login(self.admin)

        r_pc = self.client.get(reverse("gmail_trabajador"))
        self.assertEqual(r_pc.status_code, 200)
        html_pc = r_pc.content.decode("utf-8")
        self.assertIn('id="wrapTrabajadorDep"', html_pc)
        self.assertIn("AVIF", html_pc)
        self.assertIn('accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.jpg,.jpeg,.png,.webp,.avif"', html_pc)

        r_mob = self.client.get(reverse("gmail_trabajador"), HTTP_USER_AGENT=MOVIL)
        self.assertEqual(r_mob.status_code, 200)
        html_mob = r_mob.content.decode("utf-8")
        self.assertIn(f'href="{reverse("listar_trabajadores")}"', html_mob)
        self.assertIn('accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.jpg,.jpeg,.png,.webp,.avif"', html_mob)

        adj = SimpleUploadedFile("Comunicado_Médico.txt", b"Texto oficial de prueba", content_type="text/plain")
        with mock.patch("smtplib.SMTP_SSL") as smtp:
            r_post = self.client.post(reverse("gmail_trabajador"), {
                "destinatario": "medico@ejemplo.com",
                "asunto": "Comunicado Oficial",
                "mensaje": "Adjunto información.",
                "archivo": adj,
            })
            self.assertEqual(r_post.status_code, 302)
            self.assertTrue(smtp.called)
            raw_msg = smtp.return_value.__enter__.return_value.sendmail.call_args[0][2]
            self.assertIn("utf-8", raw_msg.lower())
        self.assertTrue(RegistroSeguridad.objects.filter(accion="CORREO_ENVIADO").exists())

    def test_correo_trabajador_valida_email_y_usa_utf8(self):
        from hospital.models import Notificacion
        from hospital.servicios.correo.trabajador import enviar_correo_registro

        self._crear_smtp_cfg()
        t_malo = self.trabajador("77770001")
        t_malo.correo = "-"
        t_malo.save()

        with override_settings(ASIC_ONLINE=True), mock.patch("smtplib.SMTP_SSL") as smtp:
            self.assertFalse(enviar_correo_registro(t_malo))
            self.assertFalse(smtp.called)
            self.assertEqual(Notificacion.objects.filter(tipo="seguridad").count(), 0)

        t_ok = self.trabajador("77770002")
        t_ok.correo = "maria@ejemplo.com"
        t_ok.save()
        with override_settings(ASIC_ONLINE=True), mock.patch("smtplib.SMTP_SSL") as smtp:
            self.assertTrue(enviar_correo_registro(t_ok))
            self.assertTrue(smtp.called)
            raw_msg = smtp.return_value.__enter__.return_value.sendmail.call_args[0][2]
            self.assertIn('charset="utf-8"', raw_msg.lower())

    def test_registrar_falla_smtp_cooldown_categoria_y_respeta_config(self):
        from hospital.models import ConfiguracionNotificaciones, Notificacion
        from hospital.servicios.correo.conexion import registrar_falla_smtp

        registrar_falla_smtp("uno@ejemplo.com", "Envío Directo a uno@ejemplo.com", RuntimeError("timeout"))
        registrar_falla_smtp("dos@ejemplo.com", "Envío Directo a dos@ejemplo.com", RuntimeError("timeout"))
        self.assertEqual(Notificacion.objects.filter(tipo="seguridad").count(), 1)

        cache.clear()
        ConfiguracionNotificaciones.objects.create(id=1, seguridad_notificaciones_activado=False)
        registrar_falla_smtp("tres@ejemplo.com", "Envío Directo", RuntimeError("timeout"))
        self.assertEqual(Notificacion.objects.filter(tipo="seguridad").count(), 1)

    def test_asistente_correo_respeta_offline_y_sanitiza_error(self):
        from hospital.servicios.asistente.acciones.correo import _enviar_correo as enviar_ia

        self._crear_smtp_cfg()
        staged = {
            "datos_recolectados": {
                "destinatario_correo": "destino@ejemplo.com",
                "destinatario_nombre": "Ana",
                "asunto": "Aviso",
                "mensaje": "Hola",
            }
        }
        req = mock.MagicMock()
        req.session = {}

        with override_settings(ASIC_ONLINE=False), mock.patch("smtplib.SMTP_SSL") as smtp:
            html_off = enviar_ia("127.0.0.1", req, staged, self.admin)
            self.assertIn("sin conexión", html_off.lower())
            self.assertFalse(smtp.called)

        with override_settings(ASIC_ONLINE=True), mock.patch(
            "smtplib.SMTP_SSL", side_effect=RuntimeError("secreto_interno_smtp_999")
        ):
            html_err = enviar_ia("127.0.0.1", req, staged, self.admin)
            self.assertNotIn("secreto_interno_smtp_999", html_err)
            self.assertIn("No se pudo enviar el correo", html_err)

    def test_bunker_hibrido_usa_salt_aleatorio_y_mantiene_compatibilidad(self):
        import pyzipper
        from hospital.servicios.respaldos.bunker import (
            crear_bunker_hibrido,
            motor_restauracion_bunker,
            verificar_integridad_bunker,
        )
        from hospital.servicios.respaldos.cifrado import calculate_sha256, get_hybrid_key, get_master_key

        clave = "ClaveRespaldo#2026"
        k_legacy = get_hybrid_key(clave)
        self.assertEqual(k_legacy, get_hybrid_key(clave, salt=None))
        k1 = get_hybrid_key(clave, salt=b"0123456789abcdef")
        k2 = get_hybrid_key(clave, salt=b"fedcba9876543210")
        self.assertNotEqual(k1, k2)
        self.assertNotEqual(k1, k_legacy)

        with tempfile.TemporaryDirectory() as tmp:
            sql_path = os.path.join(tmp, "backup.sql")
            man_path = os.path.join(tmp, "manifest.json")
            with open(sql_path, "w", encoding="utf-8") as f:
                f.write("SELECT 1;\n")
            with open(man_path, "w", encoding="utf-8") as f:
                json.dump({"sql_sha": calculate_sha256(sql_path)}, f)

            d1, d2 = os.path.join(tmp, "b1"), os.path.join(tmp, "b2")
            os.makedirs(d1)
            os.makedirs(d2)
            z1 = crear_bunker_hibrido(d1, sql_path, man_path, None, custom_pwd=clave)
            z2 = crear_bunker_hibrido(d2, sql_path, man_path, None, custom_pwd=clave)

            salts = []
            for zpath in (z1, z2):
                with pyzipper.AESZipFile(zpath, "r") as zf:
                    zf.setpassword(get_master_key())
                    vig = json.loads(zf.read("vigilante.json").decode("utf-8"))
                    salts.append(vig["kdf_salt"])
                self.assertTrue(verificar_integridad_bunker(zpath, custom_pwd=clave)["ok"])
                dest = os.path.join(tmp, os.path.basename(os.path.dirname(zpath)) + "_out")
                os.makedirs(dest)
                self.assertTrue(motor_restauracion_bunker(zpath, dest, custom_pwd=clave))

            self.assertNotEqual(salts[0], salts[1])
            self.assertEqual(len(bytes.fromhex(salts[0])), 16)

    def test_detectar_modelos_ia_codigos_http_semanticos(self):
        from unittest.mock import patch
        import requests
        from django.contrib.auth.models import Group, User
        from django.urls import reverse

        admin = User.objects.create_user(username="admin_modelos_http", password="ClaveSegura#2026")
        grupo_admin, _ = Group.objects.get_or_create(name="ADMIN")
        admin.groups.add(grupo_admin)
        self.client.force_login(admin)

        url = reverse("detectar_modelos_ia")

        # Falta API key en proveedor remoto -> 400 Bad Request
        resp_400 = self.client.post(url, {"endpoint": "https://api.openai.com/v1/chat/completions", "api_key": ""})
        self.assertEqual(resp_400.status_code, 400)
        self.assertFalse(resp_400.json()["ok"])

        # Falla de red al consultar proveedor externo -> 502 Bad Gateway
        with patch("requests.get", side_effect=requests.RequestException("sin red")):
            resp_502 = self.client.post(url, {"endpoint": "https://api.openai.com/v1/chat/completions", "api_key": "sk-prueba"})
        self.assertEqual(resp_502.status_code, 502)
        self.assertFalse(resp_502.json()["ok"])

    def test_tarjeta_noticia_escapa_json_embebido_sin_safe(self):
        from django.template.loader import render_to_string
        from types import SimpleNamespace

        noticia_falsa = SimpleNamespace(
            id=777,
            titulo="Aviso",
            contenido="Cuerpo",
            fecha_publicacion=None,
            planilla_asociada=SimpleNamespace(nombre="Encuesta"),
            json_campos='[{"label":"</script><script>alert(1)</script>"}]',
            archivos=SimpleNamespace(count=0),
            reacciones_resumen=[],
            comentarios_count=0,
            total_reacciones=0,
            user_reaction=None,
            imagenes=SimpleNamespace(all=lambda: []),
        )
        for plantilla in ("pc/noticias/tarjeta_noticia.html", "mobile/noticias/tarjeta_noticia.html"):
            html = render_to_string(plantilla, {"noticias": [noticia_falsa]})
            self.assertIn('id="form-data-777"', html)
            self.assertNotIn("</script><script>alert(1)", html)
            self.assertIn("\\u003C/script\\u003E", html)

    def test_endpoint_health_verifica_bd_y_cache_sin_fugas(self):
        from unittest.mock import patch
        from django.db import DatabaseError
        from django.urls import reverse

        url = reverse("estado_salud")
        resp_ok = self.client.get(url)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(resp_ok.json(), {"estado": "ok", "bd": "ok", "cache": "ok"})
        cache_control = resp_ok.headers.get("Cache-Control", "")
        self.assertIn("no-cache", cache_control)
        self.assertIn("no-store", cache_control)

        with patch("hospital.views.publico.salud.connection.cursor", side_effect=DatabaseError("detalle-interno-bd")):
            with self.assertLogs("hospital.views.publico.salud", level="ERROR"):
                resp_err = self.client.get(url)
        self.assertEqual(resp_err.status_code, 503)
        self.assertEqual(resp_err.json()["estado"], "degradado")
        self.assertEqual(resp_err.json()["bd"], "error")
        self.assertNotIn("detalle-interno-bd", resp_err.content.decode("utf-8"))

        import sqlite3

        with patch(
            "hospital.views.publico.salud.cache.set",
            side_effect=sqlite3.OperationalError("database is locked"),
        ):
            with self.assertLogs("hospital.views.publico.salud", level="ERROR"):
                resp_cache = self.client.get(url)
        self.assertEqual(resp_cache.status_code, 503)
        self.assertEqual(resp_cache.json()["estado"], "degradado")
        self.assertEqual(resp_cache.json()["cache"], "error")
        self.assertNotIn("database is locked", resp_cache.content.decode("utf-8"))

    def test_carpetas_biblioteca_usan_dataset_nombre_en_onclick(self):
        from django.contrib.auth.models import User
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        from types import SimpleNamespace

        usuario = User.objects.create_user(username="lector_carpetas_xss", password="ClaveSegura123!")
        req = RequestFactory().get("/")
        req.user = usuario

        carpeta_falsa = SimpleNamespace(
            id=42,
            nombre="Docs d'guardia');alert(1);//",
            icono="fa-folder",
            en_papelera=False,
            is_deleted=False,
        )
        plantillas = (
            "mobile/biblioteca/biblioteca.html",
            "mobile/planillas/biblioteca_planillas.html",
            "pc/planillas/biblioteca_planillas.html",
        )
        for plantilla in plantillas:
            html = render_to_string(
                plantilla,
                {"carpetas": [carpeta_falsa], "documentos": [], "planillas": []},
                request=req,
            )
            self.assertIn("verContenidoCarpeta('42', this.dataset.nombre)", html)
            self.assertNotIn("verContenidoCarpeta('42', 'Docs", html)

    def test_plantillas_no_interpolan_texto_sin_escapejs_en_eventos_js(self):
        import re
        from pathlib import Path
        from django.conf import settings

        patron_evento = re.compile(
            r'\bon(?:click|change|submit|keydown|keyup|input|focus|blur|mouseover|dblclick)\s*=\s*(?:"[^"]*\{\{[^"]*"|\'[^\']*\{\{[^\']*\')',
            re.IGNORECASE,
        )
        patron_var = re.compile(r'\{\{\s*([^}]+?)\s*\}\}')
        sufijos_seguros = (".id", ".pk", ".auto_id")
        exactos_seguros = {"forloop.counter", "forloop.counter0"}

        raiz_plantillas = Path(settings.BASE_DIR) / "templates"
        hallazgos = []
        for archivo in sorted(raiz_plantillas.rglob("*.html")):
            for num, linea in enumerate(archivo.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for match in patron_evento.finditer(linea):
                    for var in (v.strip() for v in patron_var.findall(match.group(0))):
                        if "|escapejs" in var or var in exactos_seguros or var.endswith(sufijos_seguros):
                            continue
                        hallazgos.append(f"{archivo.relative_to(raiz_plantillas)}:{num} -> {var}")

        self.assertEqual(hallazgos, [])
