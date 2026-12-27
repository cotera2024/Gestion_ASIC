import io
from datetime import date

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from openpyxl import load_workbook

from hospital.models import RegistroSeguridad, Trabajador


def _trabajador(apellido, cedula, estatus="activo", **campos):
    t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 2), fecha_ingreso=date(2015, 3, 4), estatus=estatus, **campos)
    t.nombres, t.apellidos, t.cedula = "Ana", apellido, cedula
    return t


class ExportarExcelTests(TestCase):
    def setUp(self):
        cache.clear()
        admin = User.objects.create_superuser("a", "a@b.c", "x")
        admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client.force_login(admin)

    def _filas(self, url):
        hoja = load_workbook(io.BytesIO(self.client.get(url).content)).active
        return [[celda.value for celda in fila] for fila in hoja.iter_rows()], hoja

    def test_los_datos_que_faltan_quedan_vacios_y_las_fechas_con_formato(self):
        _trabajador("Perez", "11111111").save()
        filas, hoja = self._filas("/exportar/activos/")
        self.assertEqual(filas[1][1:6], ["Ana", "Perez", "11111111", "F", "02/01/1990"])
        self.assertEqual(filas[1][8], None)
        self.assertEqual(filas[1][11], "04/03/2015")
        self.assertEqual(hoja["B2"].border.left.style, "thin")
        self.assertEqual(hoja["W2"].alignment.horizontal, "center")

    def test_planilla_general_incluye_todos_y_solo_muestra_motivo_si_no_esta_activo(self):
        _trabajador("Activa", "11111111").save()
        jubilada = _trabajador("Jubilada", "22222222", estatus="jubilado", fecha_egreso=date(2020, 5, 6))
        jubilada.motivo_egreso = "Tiempo cumplido"
        jubilada.save()
        filas, _ = self._filas("/exportar-trabajadores-excel/")
        self.assertEqual([f[2] for f in filas[1:]], ["Activa", "Jubilada"])
        self.assertEqual(filas[1][-2:], [None, None])
        self.assertEqual(filas[2][-2:], ["06/05/2020", "Tiempo cumplido"])

    def test_un_cambio_aparece_en_la_siguiente_exportacion(self):
        t = _trabajador("Perez", "11111111")
        t.save()
        self._filas("/exportar/activos/")
        t.apellidos = "Blanco"
        with self.captureOnCommitCallbacks(execute=True):
            t.save()
        filas, _ = self._filas("/exportar/activos/")
        self.assertEqual(filas[1][2], "Blanco")

    def test_neutraliza_formulas_excel_y_exige_columnas_en_fichas(self):
        t = _trabajador("Perez", "11111111")
        t.direccion = "=SUM(A1:A2)"
        t.save()
        filas, _ = self._filas("/exportar/activos/")
        self.assertIn("'=SUM(A1:A2)", filas[1])

        resp_vacio = self.client.post("/exportar_fichas_excel/", {"selected_ids": str(t.id), "selected_columns": ""})
        self.assertEqual(resp_vacio.status_code, 400)

        resp_ok = self.client.post(
            "/exportar_fichas_excel/",
            {"selected_ids": str(t.id), "selected_columns": "nombres_apellidos,direccion"},
        )
        self.assertEqual(resp_ok.status_code, 200)
        hoja = load_workbook(io.BytesIO(resp_ok.content)).active
        self.assertEqual(hoja["B4"].value, "'=SUM(A1:A2)")

    def test_buscador_movil_usa_payload_ligero_cacheado_y_supervisor_ve_egresados(self):
        import json
        from hospital.cache.claves import CACHE_KEY_BUSCADOR_MOVIL
        from hospital.cache.cifrada import leer_cifrado

        t = _trabajador("Gomez", "33333333")
        t.direccion = "Calle Privada 123"
        t.save()

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"
        r_movil = self.client.get("/buscar/", HTTP_USER_AGENT=ua_movil)
        self.assertEqual(r_movil.status_code, 200)
        datos_movil = json.loads(r_movil.context["trabajadores_json"])
        self.assertEqual(len(datos_movil), 1)
        self.assertNotIn("direccion", datos_movil[0])
        self.assertIsNotNone(leer_cifrado(CACHE_KEY_BUSCADOR_MOVIL))

        r_pc = self.client.get("/buscar/")
        datos_pc = json.loads(r_pc.context["trabajadores_json"])
        self.assertEqual(datos_pc[0]["direccion"], "Calle Privada 123")

        supervisor = User.objects.create_user("sup_egr", password="x")
        supervisor.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        self.client.force_login(supervisor)
        self.assertEqual(self.client.get("/egresados/").status_code, 200)

    def test_editar_trabajador_a_egresado_exige_motivo(self):
        from hospital.models import Cargo, Funciones, GradoInstruccion

        g = GradoInstruccion.objects.create(nombre="TSU")
        c = Cargo.objects.create(nombre="Enfermero", sueldo=100)
        c.grado.add(g)
        f = Funciones.objects.create(descripcion="Atención clínica")
        f.cargo.add(c)

        t = _trabajador("Rivas", "44444444", grado_instruccion=g, cargo=c, funciones=f)
        t.direccion = "Av. Principal"
        t.telefono = "04141234567"
        t.correo = "rivas@ejemplo.com"
        t.dependencia = "DRSG"
        t.tipo_personal = "fijo"
        t.ubicacion_fisica = "CDI Central"
        t.save()

        resp = self.client.post(
            f"/trabajadores/editar/{t.id}/",
            {
                "nombres": "Ana",
                "apellidos": "Rivas",
                "cedula": "44444444",
                "sexo": "F",
                "fecha_nacimiento": "1990-01-02",
                "fecha_ingreso": "2015-03-04",
                "grado_instruccion": g.id,
                "cargo": c.id,
                "funciones": f.id,
                "dependencia": "DRSG",
                "tipo_personal": "fijo",
                "ubicacion_fisica": "CDI Central",
                "direccion": "Av. Principal",
                "telefono": "04141234567",
                "correo": "rivas@ejemplo.com",
                "estatus": "egresado",
                "motivo_egreso": "",
            },
        )
        self.assertEqual(resp.status_code, 200)
        t.refresh_from_db()
        self.assertEqual(t.estatus, "activo")

    def test_api_verificar_campo_datalist_y_anio_bisiesto(self):
        from unittest import mock
        from hospital.forms.personal import TrabajadorForm

        t = _trabajador("Salazar", "55555555", codigo="COD-901", ubicacion_fisica="Emergencia", centro_votacion="Liceo Central")
        t.save()

        r_dup = self.client.get("/api/trabajadores/verificar-campo/?cedula=55555555")
        self.assertEqual(r_dup.status_code, 200)
        self.assertTrue(r_dup.json()["duplicado"])
        self.assertIn("Salazar", r_dup.json()["nombre"])

        r_exc = self.client.get(f"/api/trabajadores/verificar-campo/?cedula=55555555&excluir_id={t.id}")
        self.assertFalse(r_exc.json()["duplicado"])

        r_cod = self.client.get("/api/trabajadores/verificar-campo/?codigo=COD-901")
        self.assertTrue(r_cod.json()["duplicado"])
        r_con = self.client.get("/api/trabajadores/verificar-campo/?codigo=CONTRATADO")
        self.assertFalse(r_con.json()["duplicado"])

        r_form = self.client.get("/trabajadores/registrar/")
        self.assertEqual(r_form.status_code, 200)
        html = r_form.content.decode("utf-8")
        self.assertIn('id="lista_ubicaciones"', html)
        self.assertIn("Emergencia", html)
        self.assertIn("Liceo Central", html)

        class FechaBisiesta(date):
            @classmethod
            def today(cls):
                return cls(2028, 2, 29)

        with mock.patch("hospital.forms.personal.date", FechaBisiesta):
            form = TrabajadorForm()
            self.assertEqual(form.fields["fecha_nacimiento"].widget.attrs["max"], "2010-02-28")


class RolEnBitacoraTests(TestCase):
    def test_el_rol_se_resuelve_sin_consultar_por_cada_fila(self):
        admin = User.objects.create_user("adm", password="x")
        admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        supervisor = User.objects.create_user("sup", password="x")
        supervisor.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        comun = User.objects.create_user("com", password="x")
        for usuario in (admin, supervisor, comun, None):
            RegistroSeguridad.objects.create(usuario=usuario, ip_address="1.1.1.1", accion="X", descripcion="d")
        registros = RegistroSeguridad.objects.select_related("usuario").prefetch_related("usuario__groups")
        with self.assertNumQueries(2):
            roles = {r.usuario.username if r.usuario else None: r.rol_usuario for r in registros}
        self.assertEqual(roles, {"adm": "Administrador", "sup": "Supervisor", "com": "Usuario", None: "Sistema / Externo"})
