import json
import re
from datetime import date
from unittest import mock

import requests
from django.contrib.auth.models import Group, User
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.test import RequestFactory, TransactionTestCase, override_settings

from hospital.cache.cifrada import guardar_cifrado
from hospital.servicios.personal.listados import obtener_trabajadores_por_estatus
from hospital.signals import base as signals_base
from hospital.models import Cargo, Funciones, GradoInstruccion, Noticia, Trabajador
from hospital.servicios.asistente.validacion import validar_correo_destino
from hospital.servicios.asistente import acciones, control, proveedor_ia
from hospital.servicios.asistente.borradores import trabajador as borrador_trabajador
from hospital.views.asistente import consulta_ia, consultas

CACHE_PRUEBAS = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "pruebas-ia"}}
RESPUESTA_OK = ('[{"tipo":"conversacion","mensaje":"ok"}]', None)


@override_settings(CACHES=CACHE_PRUEBAS)
class BaseAsistente(TransactionTestCase):
    def setUp(self):
        cache.clear()
        config = mock.patch.object(consultas, "get_client_config", return_value={"api_key": "k", "endpoint": "https://x.test/v1", "ia_model": "m"})
        config.start()
        self.addCleanup(config.stop)
        self.grado = GradoInstruccion.objects.create(nombre="Bachiller")
        self.cargo = Cargo.objects.create(nombre="Camarero")
        self.cargo.grado.add(self.grado)
        self.funcion = Funciones.objects.create(descripcion="Atender")
        self.funcion.cargo.add(self.cargo)
        self.admin = User.objects.create_user("admin_ia", password="x")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])

    def peticion(self, datos=None, sesion=None, usuario=None):
        req = RequestFactory().post("/consultas-ia/", {**(datos or {}), "modo_async": "1"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        req.user = usuario or self.admin
        req.session = sesion if sesion is not None else SessionStore()
        return req

    def json(self, resp):
        if hasattr(resp, "render") and not resp.is_rendered:
            resp.render()
        return json.loads(resp.content)

    def datos(self, **extra):
        d = {
            "nombres": "Ana", "apellidos": "Paz", "cedula": "12345678", "sexo": "F",
            "fecha_nacimiento": "1990-01-01", "fecha_ingreso": "2015-01-01",
            "cargo": "Camarero", "grado_str": "Bachiller", "estatus": "activo",
            "direccion": "Calle 1", "dependencia": "DRSG", "tipo_personal": "obrero",
            "ubicacion_fisica": "Sede Principal",
        }
        d.update(extra)
        return d

    def borrador(self, **extra):
        return {"tipo_accion": "crear_trabajador", "datos_recolectados": self.datos(**extra), "opcionales_descartados": True, "estado": "recopilando"}

    def trabajador(self, cedula="44444444"):
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5,
                       cargo=self.cargo, grado_instruccion=self.grado, funciones=self.funcion, dependencia="DRSG")
        t.nombres, t.apellidos, t.cedula, t.direccion = "Luz", "Sol", cedula, "Calle 2"
        t.save()
        return t

    def listado(self):
        return [x["cedula"] for x in json.loads(obtener_trabajadores_por_estatus("activo", "id"))]


class AutorizacionTests(BaseAsistente):
    def _sesion_con_tarjeta(self):
        staged = self.borrador()
        ok, _, _ = borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")
        self.assertTrue(ok)
        sesion = SessionStore()
        sesion["ia_staged_action"] = staged
        return sesion, staged

    def test_frase_con_si_no_confirma(self):
        for frase in ["si el cargo fuera otro avisame", "bien, pero cambia el apellido a Rojas"]:
            sesion, _ = self._sesion_con_tarjeta()
            with mock.patch.object(consulta_ia, "ejecutar_llamada_ia", return_value=RESPUESTA_OK):
                consultas.ia_preguntas(self.peticion({"pregunta": frase}, sesion))
            self.assertEqual(Trabajador.objects.count(), 0, frase)

    def test_orden_explicita_si_confirma(self):
        sesion, _ = self._sesion_con_tarjeta()
        consultas.ia_preguntas(self.peticion({"pregunta": "Sí, confirma."}, sesion))
        self.assertEqual(Trabajador.objects.count(), 1)

    def test_respuestas_con_no_mantienen_el_borrador(self):
        for frase in ["no, esos no", "no tiene correo"]:
            sesion = SessionStore()
            sesion["ia_staged_action"] = self.borrador()
            with mock.patch.object(consulta_ia, "ejecutar_llamada_ia", return_value=RESPUESTA_OK):
                consultas.ia_preguntas(self.peticion({"pregunta": frase}, sesion))
            self.assertIn("ia_staged_action", sesion, frase)

    def test_cancelar_explicito_descarta(self):
        sesion, _ = self._sesion_con_tarjeta()
        consultas.ia_preguntas(self.peticion({"pregunta": "cancelar"}, sesion))
        self.assertNotIn("ia_staged_action", sesion)

    def test_borrador_sin_tarjeta_no_se_puede_confirmar(self):
        t = self.trabajador()
        sesion = SessionStore()
        sesion["ia_staged_action"] = {"tipo_accion": "editar_trabajador", "trabajador_id": t.id, "estado": "recopilando",
                                      "cambios": {"telefono": {"anterior": "", "nuevo": "abc"}}}
        resp = consultas.ia_preguntas(self.peticion({"accion": "confirmar_accion_ia"}, sesion))
        t.refresh_from_db()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(t.telefono, "")

    def test_token_de_un_solo_uso(self):
        sesion, staged = self._sesion_con_tarjeta()
        token = staged["token"]
        copia = json.loads(json.dumps(staged))
        self.assertEqual(consultas.ia_preguntas(self.peticion({"accion": "confirmar_accion_ia", "token": token}, sesion)).status_code, 200)
        sesion["ia_staged_action"] = copia
        repetida = self.json(consultas.ia_preguntas(self.peticion({"accion": "confirmar_accion_ia", "token": token}, sesion)))
        self.assertIn("ya se procesó", repetida["respuesta"])
        self.assertEqual(Trabajador.objects.count(), 1)

    def test_supervisor_no_autoriza(self):
        sup = User.objects.create_user("sup_ia", password="x")
        sup.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        self.assertFalse(control._verificar_permiso_escritura_ia(sup))
        self.assertTrue(control._verificar_permiso_escritura_ia(self.admin))


class ValidacionFormularioTests(BaseAsistente):
    def test_datos_invalidos_no_producen_tarjeta(self):
        casos = {
            "nombres": {"nombres": "Ana123<b>"},
            "cedula": {"cedula": "12345"},
            "correo": {"correo": "nocorreo"},
            "estatus": {"estatus": "vacaciones"},
            "fecha_nacimiento": {"fecha_nacimiento": "1900-01-01"},
            "fecha_ingreso": {"fecha_ingreso": "2100-01-01"},
            "telefono": {"telefono": "abc"},
            "codigo_carnet": {"codigo_carnet": "123"},
        }
        for campo, extra in casos.items():
            staged = self.borrador(**extra)
            ok, _, html = borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")
            self.assertFalse(ok, campo)
            self.assertNotIn("data-token", html or "", campo)

    def test_edad_mayor_a_100_regla_del_js(self):
        hace_105 = f"{date.today().year - 105}-01-01"
        ok, faltan, _ = borrador_trabajador._validar_y_preparar_borrador_registro(self.borrador(fecha_nacimiento=hace_105, fecha_ingreso="2000-01-01"), "")
        self.assertFalse(ok)
        self.assertIn("fecha_nacimiento", faltan)

    def test_exige_campos_obligatorios_del_formulario(self):
        staged = self.borrador()
        for campo in ["direccion", "dependencia", "tipo_personal", "ubicacion_fisica", "sexo"]:
            staged["datos_recolectados"].pop(campo)
        ok, faltan, _ = borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")
        self.assertFalse(ok)
        self.assertEqual(len(faltan), 5)

    def test_cedula_duplicada(self):
        self.trabajador("12345678")
        ok, faltan, _ = borrador_trabajador._validar_y_preparar_borrador_registro(self.borrador(), "")
        self.assertFalse(ok)
        self.assertIn("cedula", faltan)

    def test_preparar_borrador_no_escribe_en_catalogos(self):
        chofer = Cargo.objects.create(nombre="Chofer")
        chofer.grado.add(self.grado)
        funciones = Funciones.objects.count()
        cargos = Cargo.objects.count()
        borrador_trabajador._validar_y_preparar_borrador_registro(self.borrador(cargo="Chofer"), "")
        borrador_trabajador._validar_y_preparar_borrador_registro(self.borrador(cargo="Astronauta"), "")
        self.assertEqual(Funciones.objects.count(), funciones)
        self.assertEqual(Cargo.objects.count(), cargos)

    def test_registro_valido_aplica_reglas_de_la_vista_manual(self):
        staged = self.borrador()
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        t = Trabajador.objects.get()
        self.assertEqual(t.motivo_egreso, "Registrado en el sistema")
        self.assertEqual(t.fecha_egreso, date.today())
        t.full_clean()

    def test_revalida_al_confirmar(self):
        staged = self.borrador()
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        self.trabajador("12345678")
        html = acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        self.assertIn("ya está registrada", html)
        self.assertEqual(Trabajador.objects.count(), 1)

    def test_edicion_invalida_rechazada(self):
        t = self.trabajador()
        staged = {"tipo_accion": "editar_trabajador", "trabajador_id": t.id, "datos_recolectados": {"telefono": "abc"}}
        ok, _, html = borrador_trabajador._validar_y_preparar_borrador_edicion(staged, "")
        self.assertFalse(ok)
        self.assertNotIn("data-token", html)

    def test_edicion_valida_guarda(self):
        t = self.trabajador()
        staged = {"tipo_accion": "editar_trabajador", "trabajador_id": t.id, "datos_recolectados": {"correo": "luz@correo.com"}}
        ok, _, _ = borrador_trabajador._validar_y_preparar_borrador_edicion(staged, "")
        self.assertTrue(ok)
        acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        t.refresh_from_db()
        self.assertEqual(t.correo, "luz@correo.com")

    def test_supervisor_debe_cumplir_su_formulario(self):
        datos = {"first_name": "Pedro", "last_name": "Rojas", "username": "pedro.rojas", "password": "corta", "email": "p@correo.com"}
        html = acciones._ejecutar_accion_confirmada(self.peticion(), {"tipo_accion": "crear_supervisor", "datos_recolectados": datos})
        self.assertFalse(User.objects.filter(username="pedro.rojas").exists())
        self.assertIn("contraseña", html.lower())

    def test_noticia_debe_cumplir_su_formulario(self):
        acciones._ejecutar_accion_confirmada(self.peticion(), {"tipo_accion": "publicar_noticia", "datos_recolectados": {"titulo": "ab", "contenido": "corto"}})
        self.assertEqual(Noticia.objects.count(), 0)

    def test_cargo_exige_grado(self):
        staged = {"tipo_accion": "gestionar_catalogo", "entidad": "cargo", "operacion": "crear", "datos_catalogo": {"nombre": "Portero"}}
        acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        self.assertFalse(Cargo.objects.filter(nombre="Portero").exists())

    def test_correo_con_salto_de_linea_rechazado(self):
        self.assertFalse(validar_correo_destino("a@b.co\nBcc: x@y.co"))


class SinCallejonesTests(BaseAsistente):
    def confirmar(self, sesion, token):
        return self.json(consultas.ia_preguntas(self.peticion({"accion": "confirmar_accion_ia", "token": token}, sesion)))

    def test_tarjeta_vieja_da_tarjeta_nueva_sin_guardar(self):
        staged = self.borrador()
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        sesion = SessionStore()
        sesion["ia_staged_action"] = staged
        r = self.confirmar(sesion, "token-viejo")
        self.assertEqual(r["status"], "ok")
        self.assertEqual(Trabajador.objects.count(), 0)
        nuevo = re.search(r'data-token="([^"]+)"', r["respuesta"]).group(1)
        with mock.patch.object(acciones.trabajador, "enviar_correo_registro_en_hilo"):
            self.confirmar(sesion, nuevo)
        self.assertEqual(Trabajador.objects.count(), 1)

    def test_borrador_incompleto_dice_que_falta(self):
        staged = self.borrador()
        staged["datos_recolectados"].pop("direccion")
        sesion = SessionStore()
        sesion["ia_staged_action"] = staged
        r = self.confirmar(sesion, "x")
        self.assertEqual(r["status"], "ok")
        self.assertIn("dirección", r["respuesta"])
        self.assertEqual(Trabajador.objects.count(), 0)

    def test_sin_borrador_no_es_error(self):
        self.assertEqual(self.confirmar(SessionStore(), "x")["status"], "ok")

    def test_cancelar_tarjeta_vieja_siempre_funciona(self):
        sesion = SessionStore()
        sesion["ia_staged_action"] = {**self.borrador(), "token": "actual"}
        r = self.json(consultas.ia_preguntas(self.peticion({"accion": "cancelar_accion_ia", "token": "viejo"}, sesion)))
        self.assertEqual(r["status"], "ok")
        self.assertNotIn("ia_staged_action", sesion)

    def test_corregir_grado_incompatible(self):
        primaria = GradoInstruccion.objects.create(nombre="Primaria Completa")
        staged = self.borrador(grado_str="Primaria Completa")
        ok, _, html = borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")
        self.assertFalse(ok)
        self.assertIn("Primaria Completa", html)
        ok, _, _ = borrador_trabajador._validar_y_preparar_borrador_registro(staged, "ok entonces grado de isntruccion bachiller")
        self.assertTrue(ok)
        self.assertEqual(staged["datos_recolectados"]["grado_id"], self.grado.id)
        self.assertIsNotNone(primaria)


class FlujoCompletoTests(BaseAsistente):
    def test_tarjeta_mostrada_se_puede_confirmar_con_telefono(self):
        datos = self.datos(telefono="04242323232")
        respuesta_ia = json.dumps([{"tipo": "accion_borrador", "tipo_accion": "crear_trabajador", "datos": datos, "mensaje": "m"}])
        sesion = SessionStore()
        with mock.patch.object(consulta_ia, "ejecutar_llamada_ia", return_value=(respuesta_ia, None)), mock.patch.object(acciones.trabajador, "enviar_correo_registro_en_hilo"):
            html = self.json(consultas.ia_preguntas(self.peticion({"pregunta": "telefono 04242323232 correo no tiene"}, sesion)))["respuesta"]
            token = re.search(r'data-token="([^"]+)"', html).group(1)
            self.assertEqual(token, sesion["ia_staged_action"]["token"])
            resp = consultas.ia_preguntas(self.peticion({"accion": "confirmar_accion_ia", "token": token}, sesion))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Trabajador.objects.get().telefono, "0424-2323232")

    def test_editar_trabajador_con_telefono_guardado(self):
        t = self.trabajador()
        t.telefono = "0424-2323232"
        t.save()
        staged = {"tipo_accion": "editar_trabajador", "trabajador_id": t.id, "datos_recolectados": {"correo": "luz@correo.com"}}
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_edicion(staged, "")[0])


class CorreosTests(BaseAsistente):
    def test_registro_envia_aviso(self):
        staged = self.borrador()
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        with mock.patch.object(acciones.trabajador, "enviar_correo_registro_en_hilo") as correo:
            acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        correo.assert_called_once_with(Trabajador.objects.get())

    def test_registro_rechazado_no_envia_aviso(self):
        with mock.patch.object(acciones.trabajador, "enviar_correo_registro_en_hilo") as correo:
            acciones._ejecutar_accion_confirmada(self.peticion(), self.borrador(cedula="123"))
        correo.assert_not_called()

    def test_cambio_de_estatus_envia_aviso(self):
        t = self.trabajador()
        staged = {"tipo_accion": "cambiar_estatus", "trabajador_id": t.id, "datos_recolectados": {"trabajador_id": t.id, "nuevo_estatus": "reposo", "motivo": "Indicacion medica"}}
        with mock.patch.object(acciones.estatus, "enviar_correo_cambio_estatus_en_hilo") as correo:
            acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        correo.assert_called_once()
        self.assertEqual(correo.call_args.args[1:], ("activo", "reposo"))

    def test_edicion_sin_cambio_de_estatus_no_envia_aviso(self):
        t = self.trabajador()
        staged = {"tipo_accion": "editar_trabajador", "trabajador_id": t.id, "cambios": {"correo": {"anterior": "-", "nuevo": "luz@correo.com"}}}
        with mock.patch.object(acciones.estatus, "enviar_correo_cambio_estatus_en_hilo") as correo:
            acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        correo.assert_not_called()


class CacheListadoTests(BaseAsistente):
    def test_lectura_en_curso_no_tapa_el_dato_nuevo(self):
        self.trabajador("11111111")
        cache.clear()
        guardar_real = guardar_cifrado
        estado = {"hecho": False}

        def guardar_con_carrera(clave, *a, **k):
            if "_activo_id" in clave and not estado["hecho"]:
                estado["hecho"] = True
                self.trabajador("22222222")
            return guardar_real(clave, *a, **k)

        with mock.patch("hospital.servicios.personal.listados.guardar_cifrado", guardar_con_carrera):
            obtener_trabajadores_por_estatus("activo", "id")
        self.assertTrue(estado["hecho"])
        self.assertIn("22222222", self.listado())

    def test_fallo_de_cache_no_se_presenta_como_fallo_de_guardado(self):
        staged = self.borrador()
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        with mock.patch.object(signals_base, "actualizar_trabajador_en_listados", side_effect=OSError("database is locked")):
            html = acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        self.assertEqual(Trabajador.objects.count(), 1)
        self.assertNotIn("Error al registrar", html)

    def test_registro_aparece_en_listado(self):
        self.listado()
        staged = self.borrador()
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        acciones._ejecutar_accion_confirmada(self.peticion(), staged)
        self.assertIn("12345678", self.listado())

    def test_tarjeta_no_se_reutiliza_desde_cache(self):
        llamadas = []
        datos = self.datos(correo="a@b.co", telefono="04141234567")

        def falsa(**k):
            llamadas.append(1)
            return json.dumps([{"tipo": "accion_borrador", "tipo_accion": "crear_trabajador", "datos": datos, "mensaje": "m"}]), None

        with mock.patch.object(consulta_ia, "ejecutar_llamada_ia", side_effect=falsa):
            for _ in range(2):
                sesion = SessionStore()
                consultas.ia_preguntas(self.peticion({"pregunta": "anota a Ana Paz en el sistema"}, sesion))
                self.assertIn("ia_staged_action", sesion)
        self.assertEqual(len(llamadas), 2)


class SeguridadTests(BaseAsistente):
    def test_password_no_llega_al_proveedor_ni_queda_en_claro(self):
        sesion = SessionStore()
        staged = {"tipo_accion": "crear_supervisor", "estado": "recopilando", "datos_recolectados": {"username": "pepe", "password": "Secreta#1234", "_claves_cifradas": False}}
        sesion["ia_staged_action"] = staged
        with mock.patch.object(consulta_ia, "ejecutar_llamada_ia", return_value=RESPUESTA_OK) as llm:
            consultas.ia_preguntas(self.peticion({"pregunta": "cuantos trabajadores hay"}, sesion))
        llm.assert_not_called()
        self.assertNotIn("Secreta#1234", json.dumps(sesion["ia_staged_action"]))

    def test_html_activo_de_la_ia_se_elimina(self):
        malicioso = '<img src=x onerror=alert(1)> <script>alert(2)</script> [x](javascript:alert(3))'
        with mock.patch.object(consulta_ia, "ejecutar_llamada_ia", return_value=(malicioso, None)):
            r = self.json(consultas.ia_preguntas(self.peticion({"pregunta": "cuentame algo interesante"})))["respuesta"]
        for prohibido in ["onerror", "<script>alert", "javascript:"]:
            self.assertNotIn(prohibido, r)

    def test_key_de_gemini_no_va_en_url_ni_en_errores(self):
        ok = mock.Mock(status_code=200)
        ok.json.return_value = {"candidates": [{"content": {"parts": [{"text": "x"}]}}]}
        url = "https://generativelanguage.googleapis.com/v1/models/x:generateContent"
        with mock.patch.object(requests, "post", return_value=ok) as post:
            proveedor_ia.ejecutar_llamada_ia(url, "p", api_key="SECRETA")
        self.assertNotIn("SECRETA", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "SECRETA")
        error = requests.exceptions.ConnectionError("Max retries exceeded with url: /x?key=SECRETA")
        with mock.patch.object(requests, "post", side_effect=error), mock.patch.object(proveedor_ia.time, "sleep"):
            _, msg = proveedor_ia.ejecutar_llamada_ia(url, "p", api_key="SECRETA")
        self.assertNotIn("SECRETA", msg)
