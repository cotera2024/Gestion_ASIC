import io
from datetime import date
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import Client, TransactionTestCase
from django.urls import reverse
from openpyxl import load_workbook

from hospital.forms.ajustes import ClientSettingsCorreoForm, ClientSettingsIAForm
from hospital.forms.biblioteca import CategoriaForm
from hospital.forms.expedientes.base import ExpedienteUnitarioForm
from hospital.forms.noticias import NoticiaForm
from hospital.models import Carpeta, CategoriaDocumento, PlanillaDinamica, Trabajador
from hospital.nucleo.reglas import entero_o_none
from hospital.servicios.respaldos import automaticos


class Base(TransactionTestCase):
    def setUp(self):
        cache.clear()
        admin = User.objects.create_superuser("adm", "a@b.co", "x")
        admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client = Client()
        self.client.force_login(admin)

    def trabajador(self, nacimiento=date(1950, 1, 1), estatus="activo"):
        t = Trabajador(sexo="F", fecha_nacimiento=nacimiento, fecha_ingreso=date(2010, 1, 1), edad=70, años_servicio=16, estatus=estatus)
        t.nombres, t.apellidos, t.cedula = "Ana", "Paz", "12345678"
        t.save()
        return t


class EstatusSoloPorPostTests(Base):
    def test_abrir_un_enlace_no_cambia_el_estatus(self):
        t = self.trabajador()
        for ruta in ("fallecer_trabajador", "jubilar_trabajador", "reincorporar_trabajador"):
            self.assertEqual(self.client.get(reverse(ruta, args=[t.id])).status_code, 405, ruta)
        t.refresh_from_db()
        self.assertEqual(t.estatus, "activo")

    @mock.patch("hospital.views.personal.estatus.enviar_correo_cambio_estatus_en_hilo")
    def test_por_post_sigue_funcionando(self, _correo):
        t = self.trabajador()
        self.client.post(reverse("jubilar_trabajador", args=[t.id]))
        t.refresh_from_db()
        self.assertEqual(t.estatus, "jubilado")
        self.client.post(reverse("reincorporar_trabajador", args=[t.id]))
        t.refresh_from_db()
        self.assertEqual(t.estatus, "activo")

    @mock.patch("hospital.views.personal.estatus.enviar_correo_cambio_estatus_en_hilo")
    def test_motivo_largo_se_rechaza(self, _correo):
        t = self.trabajador()
        for ruta in ("suspender_trabajador", "fallecer_trabajador"):
            self.client.post(reverse(ruta, args=[t.id]), {"motivo_egreso": "M" * 301})
            t.refresh_from_db()
            self.assertEqual(t.estatus, "activo", ruta)


class CarpetasTests(Base):
    def test_nombres_e_iconos_invalidos(self):
        for ruta, modelo in (("api_crear_carpeta", CategoriaDocumento), ("crear_carpeta_planillas", Carpeta)):
            for datos in ({"nombre": "N" * 101}, {"nombre": ""}, {"nombre": "x"}, {"nombre": "Bien", "icono": '"><script>'}):
                self.assertEqual(self.client.post(reverse(ruta), datos).json()["status"], "error", (ruta, datos))
            self.assertEqual(modelo.objects.count(), 0)

    def test_carpeta_valida(self):
        for ruta in ("api_crear_carpeta", "crear_carpeta_planillas"):
            respuesta = self.client.post(reverse(ruta), {"nombre": "  Médicos 2025 ", "icono": "fa-folder"}).json()
            self.assertEqual((respuesta["status"], respuesta["nombre"]), ("ok", "Médicos 2025"))


class ConfiguracionRespaldosTests(Base):
    def enviar(self, **datos):
        guardado = {}
        base = {"enabled": "on", "hora_ejecucion": "02:00", "frecuencia": "diario", "destino": "local", "retencion_maxima": "3"}
        with mock.patch("hospital.views.respaldos.automaticos.guardar_config_backup_auto", lambda c: guardado.update(c) or True), \
                mock.patch("hospital.views.respaldos.automaticos.obtener_config_backup_auto", lambda: {}), \
                mock.patch("hospital.views.respaldos.automaticos.check_internet_connection", lambda: False):
            self.client.post(reverse("guardar_configuracion_backup"), {**base, **datos})
        return guardado

    def test_datos_invalidos_no_se_guardan(self):
        for malo in ({"hora_ejecucion": "99:99"}, {"hora_ejecucion": "x"}, {"frecuencia": "<x>"}, {"destino": "../"}):
            self.assertEqual(self.enviar(**malo), {}, malo)

    def test_datos_validos_se_guardan(self):
        self.assertEqual(self.enviar(hora_ejecucion="23:59", frecuencia="semanal")["hora_ejecucion"], "23:59")

    def test_hora_vieja_invalida_no_deja_sin_respaldo(self):
        self.assertEqual(automaticos._leer_hora("99:99"), (2, 0))
        self.assertEqual(automaticos._leer_hora("14:30"), (14, 30))


class DatosMalosNoDanErrorTests(Base):
    def test_sueldo_no_numerico(self):
        for valor in ("NaN", "Infinity", "-Infinity"):
            r = self.client.post(reverse("asignar_sueldo_masivo"), {"cargo_ids": ["1"], "sueldo": valor})
            self.assertEqual(r.status_code, 400, valor)

    def test_registro_con_grado_y_cargo_invalidos(self):
        r = self.client.post(reverse("registrar_trabajador"), {"grado_instruccion": "abc", "cargo": "[1"})
        self.assertEqual(r.status_code, 200)

    def test_planilla_inexistente_o_invalida(self):
        PlanillaDinamica.objects.create(nombre="p", campos=[])
        self.assertEqual(self.client.get(reverse("usar_planilla"), {"planilla": "abc"}).status_code, 404)

    def test_exportar_con_datos_invalidos(self):
        for ids, columnas in (("-1", "-1"), ("99999999999999999999", "x"), ("{}", "{}")):
            r = self.client.post(reverse("exportar_fichas_excel"), {"selected_ids": ids, "selected_columns": columnas})
            self.assertLess(r.status_code, 500, ids)

    def test_exportar_fichas_validas(self):
        t = self.trabajador()
        r = self.client.post(reverse("exportar_fichas_excel"), {"selected_ids": str(t.id), "selected_columns": "cedula,no_existe,estatus"})
        self.assertEqual(r.status_code, 200)
        libro = load_workbook(io.BytesIO(r.content))
        encabezados = [c.value for fila in libro.active.iter_rows() for c in fila if c.value in ("Cédula", "Estatus", "no_existe")]
        self.assertEqual(encabezados, ["Cédula", "Estatus"])

    def test_subir_imagen_sin_archivo(self):
        self.assertEqual(self.client.post(reverse("upload_image")).status_code, 400)

    def test_entero_o_none(self):
        self.assertEqual([entero_o_none(v) for v in ("5", " 7 ", "-1", "abc", "", None, "٣", "9" * 30)], [5, 7, None, None, None, None, None, None])


class TopesDeTextoTests(TransactionTestCase):
    def test_formularios_rechazan_textos_sin_limite(self):
        for form, campo, largo in (
            (CategoriaForm, "descripcion", 501), (ExpedienteUnitarioForm, "anotacion", 1001),
            (NoticiaForm, "contenido", 200_001), (ClientSettingsIAForm, "api_key", 513),
            (ClientSettingsCorreoForm, "receiving_users", 1001),
        ):
            f = form(data={campo: "x" * largo})
            f.is_valid()
            self.assertIn(campo, f.errors, form.__name__)

    def test_correos_de_aviso_se_validan(self):
        f = ClientSettingsCorreoForm(data={"smtp_email": "a@b.co", "receiving_users": "a@b.co, malo"})
        self.assertIn("receiving_users", f.errors)
        f = ClientSettingsCorreoForm(data={"smtp_email": "a@b.co", "receiving_users": "a@b.co, c@d.co"})
        self.assertTrue(f.is_valid(), f.errors)


class CamposCifradosTests(TransactionTestCase):
    def test_se_aceptan_como_argumento_y_se_guardan_cifrados(self):
        t = Trabajador(nombres="Ana", apellidos="Paz", cedula="12345678")
        self.assertEqual(t.nombres, "Ana")
        self.assertNotIn("Ana", t._nombres_encrypted)

    def test_fecha_invalida_vuelve_vacia(self):
        from hospital.models import DocumentoIdentidad
        d = DocumentoIdentidad(fecha_vencimiento="no-es-fecha")
        self.assertIsNone(d.fecha_vencimiento)
        d.fecha_vencimiento = date(2030, 1, 2)
        self.assertEqual(d.fecha_vencimiento, date(2030, 1, 2))

    def test_el_nombre_del_registro_no_muestra_datos_personales(self):
        from hospital.models import DatosBancarios
        self.assertNotIn("12345", str(DatosBancarios(pk=7, numero_cuenta="12345678901234567890")))
