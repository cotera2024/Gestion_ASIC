from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.contrib.staticfiles.storage import staticfiles_storage

from hospital.cache.claves import CACHE_PLANTEL_VERSION_KEY, CACHE_PREFIX
from hospital.cache.versiones import obtener_version_cache
from hospital.models import ConfiguracionPlantel, Notificacion
from hospital.servicios.configuracion import plantel_de_pantalla
from hospital.servicios.notificaciones.resumen import resumen_de_notificaciones


def _plantel(nombre="Plantel A"):
    return ConfiguracionPlantel.objects.create(
        nombre_plantel=nombre, direccion="d", municipio="m", parroquia="p", rif="J-1",
        director_nombre="n", director_cargo="c", director_cedula="V1", talento_nombre="n", talento_cargo="c", talento_cedula="V2",
    )


class DatosDePantallaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("adm", password="x")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client.force_login(self.admin)

    def test_notificaciones_no_consultan_dos_veces_y_una_nueva_se_ve_al_instante(self):
        self.assertEqual(resumen_de_notificaciones()[0], 0)
        with self.assertNumQueries(0):
            resumen_de_notificaciones()
        with self.captureOnCommitCallbacks(execute=True):
            Notificacion.objects.create(titulo="T", mensaje="M", tipo="backup")
        cantidad, recientes = resumen_de_notificaciones()
        self.assertEqual(cantidad, 1)
        self.assertEqual(recientes[0]["titulo"], "T")

    def test_marcar_todas_y_borrar_actualizan_la_campana(self):
        with self.captureOnCommitCallbacks(execute=True):
            n = Notificacion.objects.create(titulo="T", mensaje="M", tipo="backup")
        self.assertEqual(resumen_de_notificaciones()[0], 1)
        self.client.post("/notificaciones/marcar-todas/")
        self.assertEqual(resumen_de_notificaciones()[0], 0)
        with self.captureOnCommitCallbacks(execute=True):
            n.delete()
        self.assertEqual(resumen_de_notificaciones()[1], [])

    def test_el_plantel_se_renueva_al_guardar_y_su_contenido_va_cifrado(self):
        self.assertIsNone(plantel_de_pantalla())
        with self.captureOnCommitCallbacks(execute=True):
            p = _plantel()
        self.assertEqual(plantel_de_pantalla().nombre_plantel, "Plantel A")
        with self.assertNumQueries(0):
            plantel_de_pantalla()
        p.nombre_plantel = "Plantel B"
        with self.captureOnCommitCallbacks(execute=True):
            p.save()
        self.assertEqual(plantel_de_pantalla().nombre_plantel, "Plantel B")
        crudo = cache.get(f"{CACHE_PREFIX}_PLANTEL_v{obtener_version_cache(CACHE_PLANTEL_VERSION_KEY)}")
        self.assertIsInstance(crudo, bytes)
        self.assertTrue(crudo.startswith(b"ASICC2"))
        self.assertNotIn(b"Plantel B", crudo)

    def test_plantel_cacheado_conserva_campos_de_imagen_y_sueldo(self):
        from decimal import Decimal
        with self.captureOnCommitCallbacks(execute=True):
            p = _plantel("Plantel Con Logo")
            p.sueldo = Decimal("250.50")
            p.foto_plantel.name = "fondos/portada_test.avif"
            p.save()
        primero = plantel_de_pantalla()
        self.assertEqual(primero.nombre_plantel, "Plantel Con Logo")
        self.assertEqual(primero.sueldo, Decimal("250.50"))
        self.assertTrue(bool(primero.foto_plantel))
        self.assertIn("fondos/portada_test.avif", primero.foto_plantel.url)
        self.assertFalse(bool(primero.logo_izq))
        with self.assertNumQueries(0):
            segundo = plantel_de_pantalla()
        self.assertEqual(segundo.foto_plantel.url, primero.foto_plantel.url)
        self.assertEqual(segundo.sueldo, Decimal("250.50"))

    def test_un_usuario_comun_no_recibe_notificaciones(self):
        with self.captureOnCommitCallbacks(execute=True):
            Notificacion.objects.create(titulo="Secreta", mensaje="M", tipo="backup")
        comun = User.objects.create_user("com", password="x")
        self.client.force_login(comun)
        self.assertNotIn(b"Secreta", self.client.get("/aboutus/").content)

    def test_los_grupos_se_consultan_una_sola_vez_por_pantalla(self):
        self.client.get("/admin-dashboard/")
        with CaptureQueriesContext(connection) as consultas:
            self.client.get("/admin-dashboard/")
        grupos = [c for c in consultas if "auth_user_groups" in c["sql"]]
        self.assertEqual(len(grupos), 1)

    def test_las_direcciones_de_estaticos_llevan_version_y_las_carpetas_no(self):
        self.assertIn("?v=", staticfiles_storage.url("vendor/jquery/jquery-3.7.1.min.js"))
        self.assertNotIn("?v=", staticfiles_storage.url("vendor/formbuilder/lang/"))


class JsonListoTests(TestCase):
    def test_escapa_igual_que_json_script_y_conserva_acentos(self):
        import json
        from django.utils.html import json_script
        from hospital.templatetags.datos_json import json_listo
        dato = {"nombre": "José </script><b> & Ñ"}
        self.assertEqual(
            json_listo(json.dumps(dato, ensure_ascii=False), "x"),
            json_script(dato, "x").replace(json.dumps("José")[1:-1], "José").replace("\\u00d1", "Ñ"),
        )


class EtagYOrjsonTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("adm_etag", password="x")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client.force_login(self.admin)

    def _crear_trabajador(self, cedula, nombres="Ana", estatus="activo"):
        from datetime import date
        from hospital.models import Trabajador
        t = Trabajador(
            sexo="F",
            fecha_nacimiento=date(1990, 5, 10),
            fecha_ingreso=date(2018, 1, 15),
            edad=35,
            años_servicio=7,
            estatus=estatus,
        )
        t.nombres = nombres
        t.apellidos = "Prueba"
        t.cedula = cedula
        with self.captureOnCommitCallbacks(execute=True):
            t.save()
        return t

    def test_listado_completo_etag_304_caddy_weak_y_cambio_inmediato_al_editar(self):
        t_act = self._crear_trabajador("22000001", nombres="Ana Inicial", estatus="activo")
        self._crear_trabajador("22000002", nombres="Luis Jubilado", estatus="jubilado")

        r1 = self.client.get("/api/trabajadores/completo/activo/")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1["Cache-Control"], "private, no-cache")
        etag_act = r1["ETag"]
        self.assertIn(b"Ana Inicial", r1.content)

        r2 = self.client.get("/api/trabajadores/completo/activo/", HTTP_IF_NONE_MATCH=etag_act)
        self.assertEqual(r2.status_code, 304)
        self.assertEqual(r2.content, b"")

        r3 = self.client.get("/api/trabajadores/completo/activo/", HTTP_IF_NONE_MATCH=f"W/{etag_act}")
        self.assertEqual(r3.status_code, 304)

        r_jub1 = self.client.get("/api/trabajadores/completo/jubilado/")
        etag_jub = r_jub1["ETag"]

        t_act.nombres = "Ana Editada"
        with self.captureOnCommitCallbacks(execute=True):
            t_act.save()

        r4 = self.client.get("/api/trabajadores/completo/activo/", HTTP_IF_NONE_MATCH=etag_act)
        self.assertEqual(r4.status_code, 200)
        self.assertNotEqual(r4["ETag"], etag_act)
        self.assertIn(b"Ana Editada", r4.content)
        self.assertNotIn(b"Ana Inicial", r4.content)

        r_jub2 = self.client.get("/api/trabajadores/completo/jubilado/", HTTP_IF_NONE_MATCH=etag_jub)
        self.assertEqual(r_jub2.status_code, 304)

    def test_detalle_trabajador_y_reporte_scroll_invalidan_etag_al_editar(self):
        t = self._crear_trabajador("22000003", nombres="Carlos Uno", estatus="activo")

        r1 = self.client.get(f"/api/trabajadores/detalle/{t.id}/")
        self.assertEqual(r1.status_code, 200)
        etag_det = r1["ETag"]
        self.assertEqual(self.client.get(f"/api/trabajadores/detalle/{t.id}/", HTTP_IF_NONE_MATCH=etag_det).status_code, 304)

        rep1 = self.client.get("/api/reporte-scroll/?tipo=edades&page=1")
        self.assertEqual(rep1.status_code, 200)
        etag_rep = rep1["ETag"]
        self.assertEqual(self.client.get("/api/reporte-scroll/?tipo=edades&page=1", HTTP_IF_NONE_MATCH=etag_rep).status_code, 304)

        t.nombres = "Carlos Dos"
        with self.captureOnCommitCallbacks(execute=True):
            t.save()

        r2 = self.client.get(f"/api/trabajadores/detalle/{t.id}/", HTTP_IF_NONE_MATCH=etag_det)
        self.assertEqual(r2.status_code, 200)
        self.assertNotEqual(r2["ETag"], etag_det)
        self.assertIn(b"Carlos Dos", r2.content)

        rep2 = self.client.get("/api/reporte-scroll/?tipo=edades&page=1", HTTP_IF_NONE_MATCH=etag_rep)
        self.assertEqual(rep2.status_code, 200)
        self.assertNotEqual(rep2["ETag"], etag_rep)

    def test_planilla_campos_catalogos_y_plantel_etag_304_e_invalidacion(self):
        from hospital.models import Cargo, PlanillaDinamica
        from django.urls import reverse

        with self.captureOnCommitCallbacks(execute=True):
            pl = PlanillaDinamica.objects.create(nombre="Ficha", campos=[{"name": "c1", "label": "Uno", "type": "text"}])
        rp1 = self.client.get(f"/planillas/obtener_campos/{pl.id}/")
        self.assertEqual(rp1.status_code, 200)
        etag_pl = rp1["ETag"]
        self.assertEqual(self.client.get(f"/planillas/obtener_campos/{pl.id}/", HTTP_IF_NONE_MATCH=etag_pl).status_code, 304)

        pl.campos = [{"name": "c1", "label": "Uno", "type": "text"}, {"name": "c2", "label": "Dos", "type": "text"}]
        with self.captureOnCommitCallbacks(execute=True):
            pl.save()
        rp2 = self.client.get(f"/planillas/obtener_campos/{pl.id}/", HTTP_IF_NONE_MATCH=etag_pl)
        self.assertEqual(rp2.status_code, 200)
        self.assertIn(b"Dos", rp2.content)

        rc1 = self.client.get("/api/planillas/catalogos-asic/")
        self.assertEqual(rc1.status_code, 200)
        self.assertEqual(rc1["Cache-Control"], "public, no-cache")
        etag_cat = rc1["ETag"]
        self.assertEqual(self.client.get("/api/planillas/catalogos-asic/", HTTP_IF_NONE_MATCH=etag_cat).status_code, 304)

        with self.captureOnCommitCallbacks(execute=True):
            Cargo.objects.create(nombre="Cardiologo Nuevo")
        rc2 = self.client.get("/api/planillas/catalogos-asic/", HTTP_IF_NONE_MATCH=etag_cat)
        self.assertEqual(rc2.status_code, 200)
        self.assertIn(b"Cardiologo Nuevo", rc2.content)

        with self.captureOnCommitCallbacks(execute=True):
            p = _plantel("Plantel Inicial")
        url_id = reverse("identidad_plantel_app")
        ri1 = self.client.get(url_id)
        self.assertEqual(ri1.status_code, 200)
        etag_id = ri1["ETag"]
        self.assertEqual(self.client.get(url_id, HTTP_IF_NONE_MATCH=etag_id).status_code, 304)

        p.nombre_plantel = "Plantel Renovado"
        with self.captureOnCommitCallbacks(execute=True):
            p.save()
        ri2 = self.client.get(url_id, HTTP_IF_NONE_MATCH=etag_id)
        self.assertEqual(ri2.status_code, 200)
        self.assertIn(b"Plantel Renovado", ri2.content)

    def test_orjson_completo_y_sin_stdlib_json_en_codigo_produccion(self):
        from decimal import Decimal
        from pathlib import Path
        from django.conf import settings
        from hospital.nucleo.json_rapido import a_json, a_json_bytes, de_json

        muestra = {1: "uno", "monto": Decimal("12.50"), "texto": "José Ñ"}
        raw_bytes = a_json_bytes(muestra, ordenado=True)
        self.assertIsInstance(raw_bytes, bytes)
        parsed = de_json(raw_bytes)
        self.assertEqual(parsed["1"], "uno")
        self.assertEqual(parsed["monto"], 12.5)
        self.assertEqual(parsed["texto"], "José Ñ")
        self.assertIn("\n", a_json(muestra, indentado=True))

        raiz_hospital = Path(settings.BASE_DIR) / "hospital"
        for archivo in raiz_hospital.rglob("*.py"):
            if "tests" in archivo.parts or "migrations" in archivo.parts or "__pycache__" in archivo.parts:
                continue
            texto = archivo.read_text(encoding="utf-8")
            self.assertNotRegex(texto, r"(?m)^\s*import\s+json\b", f"Uso residual de stdlib json en {archivo}")

    def test_etag_catalogos_autocompletado_documento_reacciones_y_caddy_immutable(self):
        from hospital.models import Documento, GradoInstruccion, Noticia, Reaccion

        r_cat1 = self.client.get("/api/arbol-completo/")
        self.assertEqual(r_cat1.status_code, 200)
        etag_cat = r_cat1["ETag"]
        self.assertEqual(self.client.get("/api/arbol-completo/", HTTP_IF_NONE_MATCH=etag_cat).status_code, 304)

        with self.captureOnCommitCallbacks(execute=True):
            GradoInstruccion.objects.create(nombre="Postgrado Nuevo")
        r_cat2 = self.client.get("/api/arbol-completo/", HTTP_IF_NONE_MATCH=etag_cat)
        self.assertEqual(r_cat2.status_code, 200)
        self.assertIn(b"Postgrado Nuevo", r_cat2.content)

        t = self._crear_trabajador("22000099", nombres="Elena Inicial", estatus="activo")
        url_auto = "/api/planillas/trabajador-por-cedula/?cedula=22000099"
        r_a1 = self.client.get(url_auto)
        self.assertEqual(r_a1.status_code, 200)
        etag_a = r_a1["ETag"]
        self.assertEqual(self.client.get(url_auto, HTTP_IF_NONE_MATCH=etag_a).status_code, 304)

        t.nombres = "Elena Actualizada"
        with self.captureOnCommitCallbacks(execute=True):
            t.save()
        r_a2 = self.client.get(url_auto, HTTP_IF_NONE_MATCH=etag_a)
        self.assertEqual(r_a2.status_code, 200)
        self.assertIn(b"Elena Actualizada", r_a2.content)

        doc = Documento.objects.create(titulo="Oficio 1", contenido="<p>Original</p>", en_papelera=False)
        url_doc = f"/api/documento/{doc.id}/contenido/"
        r_d1 = self.client.get(url_doc)
        self.assertEqual(r_d1.status_code, 200)
        etag_d = r_d1["ETag"]
        self.assertEqual(self.client.get(url_doc, HTTP_IF_NONE_MATCH=etag_d).status_code, 304)

        doc.contenido = "<p>Modificado</p>"
        doc.save()
        r_d2 = self.client.get(url_doc, HTTP_IF_NONE_MATCH=etag_d)
        self.assertEqual(r_d2.status_code, 200)
        self.assertIn(b"Modificado", r_d2.content)

        with self.captureOnCommitCallbacks(execute=True):
            noti = Noticia.objects.create(titulo="Jornada", contenido="Texto", activo=True)
        url_r = f"/noticias/{noti.id}/reaccion/detalles/"
        r_n1 = self.client.get(url_r)
        self.assertEqual(r_n1.status_code, 200)
        etag_n = r_n1["ETag"]
        self.assertEqual(self.client.get(url_r, HTTP_IF_NONE_MATCH=etag_n).status_code, 304)

        with self.captureOnCommitCallbacks(execute=True):
            Reaccion.objects.create(noticia=noti, session_id="sess-etag-1", tipo="like")
        r_n2 = self.client.get(url_r, HTTP_IF_NONE_MATCH=etag_n)
        self.assertEqual(r_n2.status_code, 200)
        self.assertNotEqual(r_n2["ETag"], etag_n)

        import sys
        from pathlib import Path
        from django.conf import settings
        sys.path.insert(0, str(Path(settings.BASE_DIR) / "core_config" / "scripts"))
        import tempfile
        from unittest.mock import patch
        import motor
        with tempfile.TemporaryDirectory() as dir_tmp:
            raiz_tmp = Path(dir_tmp)
            (raiz_tmp / "staticfiles").mkdir()
            with patch.object(motor, "DJANGO_APP_DIR", raiz_tmp):
                caddy_txt = motor.generar_caddyfile(["192.168.1.50"])
        self.assertIn("/static/static_templates/*", caddy_txt)
        self.assertIn("immutable", caddy_txt)
