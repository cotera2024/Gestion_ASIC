from datetime import date
import json
from unittest import mock

from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from asic_core import red_local
from hospital.nucleo.cifrado import decrypt_value
from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.servicios.personal.listados import generar_key_trabajadores, obtener_trabajadores_por_estatus
from hospital.models import Cargo, GradoInstruccion, Trabajador

CACHE_PRUEBAS = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "pruebas-red"}}
CLAVE = "Clave#Segura1"


@override_settings(CACHES=CACHE_PRUEBAS)
class Base(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("jefe", email="jefe@correo.com", password=CLAVE)
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.client = Client(raise_request_exception=False)
        self.client.force_login(self.admin)


class SoloPostTests(Base):
    def supervisor(self):
        u = User.objects.create_user("sup", password="x")
        u.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        return u

    def test_eliminar_supervisor(self):
        u = self.supervisor()
        url = reverse("eliminar_supervisor", kwargs={"user_id": u.id})
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(User.objects.filter(id=u.id).exists())
        self.client.post(url)
        self.assertFalse(User.objects.filter(id=u.id).exists())

    def test_reincorporar(self):
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5, estatus="egresado")
        t.nombres, t.apellidos, t.cedula = "Luz", "Sol", "44444444"
        t.save()
        url = reverse("reincorporar_trabajador", kwargs={"trabajador_id": t.id})
        self.assertEqual(self.client.get(url).status_code, 405)
        t.refresh_from_db()
        self.assertEqual(t.estatus, "egresado")
        with mock.patch("hospital.views.personal.estatus.enviar_correo_cambio_estatus_en_hilo"):
            self.client.post(url)
        t.refresh_from_db()
        self.assertEqual(t.estatus, "activo")

    def test_borrar_catalogo(self):
        g = GradoInstruccion.objects.create(nombre="Bachiller")
        c = Cargo.objects.create(nombre="Camarero")
        for modelo, obj in (("cargo", c), ("grado", g)):
            url = f"{reverse('admin_sistema')}?modelo={modelo}&accion=borrar&id={obj.id}"
            self.client.get(url)
            self.assertTrue(type(obj).objects.filter(pk=obj.pk).exists(), modelo)
            self.client.post(url)
            self.assertFalse(type(obj).objects.filter(pk=obj.pk).exists(), modelo)

    def test_reautorizar_drive_no_acepta_get(self):
        self.assertEqual(self.client.get(reverse("reautorizar_drive")).status_code, 405)

    def test_post_sin_token_csrf_se_rechaza(self):
        u = self.supervisor()
        c = Client(enforce_csrf_checks=True, raise_request_exception=False)
        c.force_login(self.admin)
        self.assertEqual(c.post(reverse("eliminar_supervisor", kwargs={"user_id": u.id})).status_code, 403)
        self.assertTrue(User.objects.filter(id=u.id).exists())

    def test_plantillas_incluyen_el_envio_por_post(self):
        from pathlib import Path
        from django.conf import settings
        for agente in ["Mozilla/5.0 (X11; Linux x86_64)", "Mozilla/5.0 (iPhone) Mobile/15E148"]:
            r = self.client.get(reverse("panel_supervisores"), HTTP_USER_AGENT=agente)
            self.assertContains(r, "base/base_admin_acciones.js")
        for plataforma in ["pc", "mobile"]:
            archivo = Path(settings.BASE_DIR) / "static" / "static_templates" / "js" / plataforma / "base" / "base_admin_acciones.js"
            self.assertIn("window.enviarPost", archivo.read_text(encoding="utf-8"))


class HostsDelEquipoTests(SimpleTestCase):
    def test_incluye_locales_y_adicionales_no_el_comodin(self):
        hosts = red_local.HostsDelEquipo(["hospital.example"])
        self.assertIn("127.0.0.1", list(hosts))
        self.assertIn("hospital.example", list(hosts))
        self.assertNotIn("*", list(hosts))

    def test_detecta_cambio_de_ip_con_el_sistema_encendido(self):
        with mock.patch.object(red_local, "_direcciones_del_equipo", return_value={"10.0.0.5"}):
            hosts = red_local.HostsDelEquipo()
            self.assertIn("10.0.0.5", list(hosts))
        with mock.patch.object(red_local, "_direcciones_del_equipo", return_value={"192.168.1.9"}):
            hosts._refrescado = -red_local.SEGUNDOS_REFRESCO * 2
            self.assertEqual(list(hosts), ["192.168.1.9"])


class HostFalsoTests(Base):
    def test_host_falso_no_genera_enlace(self):
        hosts = red_local.HostsDelEquipo()
        with override_settings(ALLOWED_HOSTS=hosts), mock.patch("smtplib.SMTP_SSL") as smtp:
            r = Client(raise_request_exception=False).post("/password_reset_by_username/", {"username": "jefe"}, HTTP_HOST="atacante.example")
        self.assertEqual(r.status_code, 400)
        smtp.assert_not_called()


class IpClienteTests(SimpleTestCase):
    def peticion(self, remota, xff=None):
        extra = {"HTTP_X_FORWARDED_FOR": xff} if xff else {}
        return RequestFactory().get("/", REMOTE_ADDR=remota, **extra)

    def test_ignora_cabecera_sin_proxy_declarado(self):
        self.assertEqual(red_local.ip_del_cliente(self.peticion("1.1.1.1", "9.9.9.9"), set()), "1.1.1.1")

    def test_con_proxy_declarado_no_acepta_lo_que_inyecta_el_cliente(self):
        p = self.peticion("10.0.0.1", "6.6.6.6, 2.2.2.2")
        self.assertEqual(red_local.ip_del_cliente(p, {"10.0.0.1"}), "2.2.2.2")

    def test_cabecera_invalida(self):
        self.assertEqual(red_local.ip_del_cliente(self.peticion("10.0.0.1", "basura"), {"10.0.0.1"}), "10.0.0.1")

    def test_todas_las_vistas_usan_la_misma_funcion(self):
        from hospital.servicios.seguridad import bitacora
        from hospital.views.acceso import contrasena
        from hospital.views.noticias import portal
        from hospital.views.publico import contacto
        p = self.peticion("1.1.1.1", "9.9.9.9")
        for f in (bitacora.obtener_ip_cliente, portal.obtener_ip_cliente, contacto.ip_del_cliente, contrasena.ip_del_cliente):
            self.assertEqual(f(p), "1.1.1.1")


class BloqueoLoginTests(Base):
    def login(self, ip, clave="mala", **extra):
        return Client(raise_request_exception=False).post("/adminlogin/", {"username": "jefe", "password": clave}, REMOTE_ADDR=ip, **extra)

    def test_atacante_no_deja_fuera_al_administrador(self):
        for i in range(40):
            self.login("10.0.0.66", HTTP_X_FORWARDED_FOR=f"10.1.1.{i}")
        self.assertEqual(self.login("10.0.0.5", CLAVE).status_code, 302)

    def test_atacante_queda_bloqueado_aunque_acierte(self):
        for _ in range(3):
            self.login("10.0.0.66")
        self.assertEqual(self.login("10.0.0.66", CLAVE).status_code, 200)

    def test_ataque_desde_muchas_ip_bloquea_la_cuenta(self):
        for i in range(15):
            self.login(f"10.0.1.{i}")
        self.assertEqual(self.login("10.0.0.5", CLAVE).status_code, 200)

    def test_admin_django_no_permite_probar_claves(self):
        self.admin.is_staff = True
        self.admin.save()
        c = Client(raise_request_exception=False)
        r = c.post("/admin/login/", {"username": "jefe", "password": CLAVE})
        self.assertIn("/acceso/", r.get("Location", ""))
        self.assertNotIn("_auth_user_id", c.session)


class ValidadoresClaveTests(TransactionTestCase):
    def test_rechaza_claves_debiles(self):
        for mala in ["12345678", "password", "corta1"]:
            with self.assertRaises(ValidationError):
                validate_password(mala)
        validate_password(CLAVE)


class BitacoraTests(Base):
    def setUp(self):
        super().setUp()
        self.g = GradoInstruccion.objects.create(nombre="Bachiller")
        self.c = Cargo.objects.create(nombre="Camarero")

    def contar(self):
        from hospital.models import RegistroSeguridad
        return RegistroSeguridad.objects.count()

    def test_navegar_no_registra(self):
        antes = self.contar()
        for ruta in ["/trabajadores/listar/", "/reporte/", "/biblioteca/", "/submenu/", "/buscar/"]:
            self.client.get(ruta)
        self.assertEqual(self.contar(), antes)

    def test_accion_real_registra_una_vez(self):
        from hospital.models import RegistroSeguridad
        url = f"{reverse('admin_sistema')}?modelo=cargo&accion=borrar&id={self.c.id}"
        self.client.post(url)
        self.assertLessEqual(RegistroSeguridad.objects.filter(accion__in=["ELIMINACION_REGISTRO", "OPERACION_SISTEMA"]).count(), 1)

    def test_exportar_registra(self):
        from hospital.models import RegistroSeguridad
        self.client.get("/exportar/activos/")
        self.assertTrue(RegistroSeguridad.objects.filter(accion="EXPORTACION_DATOS").exists())

    def test_formulario_rechazado_no_registra(self):
        antes = self.contar()
        self.client.post(reverse("crear_noticia"), {"titulo": "a", "contenido": "b"})
        self.assertEqual(self.contar(), antes)

    def test_monitor_sin_filtro_de_roles(self):
        for agente in ["Mozilla/5.0 (X11; Linux x86_64)", "Mozilla/5.0 (iPhone) Mobile/15E148"]:
            r = self.client.get("/monitor-seguridad/", HTTP_USER_AGENT=agente)
            self.assertEqual(r.status_code, 200)
            self.assertNotContains(r, "Solo Supervisores")
            self.assertNotContains(r, "rol=supervisor")


class RendimientoTests(Base):
    def consultas(self, ruta):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as q:
            self.client.get(ruta)
        return q.captured_queries

    def test_dashboard_sin_consultas_repetidas(self):
        self.assertLessEqual(len(self.consultas("/reporte/")), 30)
        self.assertLessEqual(len(self.consultas("/reporte/")), 11)

    def test_grupos_una_consulta_por_pagina_de_menu(self):
        repetidas = [q for q in self.consultas("/reporte/") if 'auth_group' in q["sql"]]
        self.assertLessEqual(len(repetidas), 3)

    def test_guardar_solo_rehace_el_estatus_afectado(self):
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5)
        t.nombres, t.apellidos, t.cedula = "Luz", "Sol", "44444444"
        t.save()
        clave_jubilado = generar_key_trabajadores("jubilado", "id")
        clave_activo = generar_key_trabajadores("activo", "id")
        t.direccion = "Otra"
        t.save()
        self.assertEqual(generar_key_trabajadores("jubilado", "id"), clave_jubilado)
        self.assertNotEqual(generar_key_trabajadores("activo", "id"), clave_activo)

    def test_confirmar_en_asistente_deja_al_buscador_al_dia(self):
        from django.contrib.sessions.backends.db import SessionStore
        from hospital.servicios.asistente import acciones
        from hospital.servicios.asistente.borradores import trabajador as borrador_trabajador
        from hospital.models import Funciones
        g = GradoInstruccion.objects.create(nombre="Bachiller")
        c = Cargo.objects.create(nombre="Camarero")
        c.grado.add(g)
        f = Funciones.objects.create(descripcion="Atender")
        f.cargo.add(c)
        staged = {"tipo_accion": "crear_trabajador", "opcionales_descartados": True, "estado": "recopilando", "datos_recolectados": {
            "nombres": "Ana", "apellidos": "Paz", "cedula": "12345678", "sexo": "F", "fecha_nacimiento": "1990-01-01",
            "fecha_ingreso": "2015-01-01", "cargo": "Camarero", "grado_str": "Bachiller", "estatus": "activo",
            "direccion": "Calle 1", "dependencia": "DRSG", "tipo_personal": "obrero", "ubicacion_fisica": "Sede"}}
        self.assertTrue(borrador_trabajador._validar_y_preparar_borrador_registro(staged, "")[0])
        req = RequestFactory().post("/consultas-ia/")
        req.user, req.session = self.admin, SessionStore()
        acciones._ejecutar_accion_confirmada(req, staged)
        self.assertEqual(Trabajador.objects.count(), 1)
        self.assertIn("12345678", obtener_data_buscador_universal()["trabajadores_json"])


class ListasMovilesTests(Base):
    def test_scripts_despues_de_jquery(self):
        for ruta in ["/suspendidos/", "/trabajadores/jubilados/", "/trabajadores/fallecidos/", "/trabajadores/incapacitados/", "/trabajadores/reposos/"]:
            html = self.client.get(ruta, HTTP_USER_AGENT="Mozilla/5.0 (iPhone) Mobile/15E148").content.decode()
            self.assertLess(html.index("jquery-3.7.1.min.js"), html.index("detalle_trabajador.js"), ruta)


class ModoOptimoTests(Base):
    MOVIL = "Mozilla/5.0 (iPhone) Mobile/15E148"

    def test_instalador_no_borra_recursos_de_la_interfaz(self):
        from pathlib import Path
        from django.conf import settings
        fuente = (Path(settings.BASE_DIR) / "core_config" / "scripts" / "setup_first_run.py").read_text(encoding="utf-8")
        for texto in ["optimizar_recursos", "custom_dir", "sounds_dir", "backgrounds_dir", "drive_auth_dir"]:
            self.assertNotIn(texto, fuente)

    def modo_optimo(self):
        return override_settings(ASIC_ONLINE=False, ASIC_MULTIUSER=False, ASIC_OPTIMIZED=True)

    def test_modo_optimo_apaga_sonido(self):
        with self.modo_optimo():
            self.assertContains(self.client.get("/reporte/"), "ASIC_SIN_SONIDO")

    def test_modo_completo_conserva_sonido(self):
        with override_settings(ASIC_ONLINE=True, ASIC_MULTIUSER=True, ASIC_OPTIMIZED=False, ASIC_GPU_SUPPORT=True):
            self.assertNotContains(self.client.get("/reporte/"), "ASIC_SIN_SONIDO")

    def test_modo_optimo_no_sirve_plantillas_moviles(self):
        with self.modo_optimo():
            r = self.client.get("/reporte/", HTTP_USER_AGENT=self.MOVIL)
        self.assertEqual(r.template_name, "pc/reportes/reportes.html")

    def test_modo_completo_si_sirve_plantillas_moviles(self):
        with override_settings(ASIC_ONLINE=True, ASIC_MULTIUSER=True):
            r = self.client.get("/reporte/", HTTP_USER_AGENT=self.MOVIL)
        self.assertIn("mobile/reportes/reportes.html", r.template_name)


class InstalacionTests(TransactionTestCase):
    def setUp(self):
        cache.clear()

    def test_primer_administrador_solo_desde_el_equipo(self):
        ajuste = override_settings(CACHES=CACHE_PRUEBAS)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        desde_red = Client(raise_request_exception=False).get("/adminsignup/", REMOTE_ADDR="192.168.1.50")
        self.assertEqual(desde_red.status_code, 302)
        local = Client(raise_request_exception=False).get("/adminsignup/", REMOTE_ADDR="127.0.0.1")
        self.assertEqual(local.status_code, 200)

    def test_cabecera_falsa_no_simula_el_equipo_local(self):
        ajuste = override_settings(CACHES=CACHE_PRUEBAS)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        r = Client(raise_request_exception=False).get("/adminsignup/", REMOTE_ADDR="192.168.1.50", HTTP_X_FORWARDED_FOR="127.0.0.1")
        self.assertEqual(r.status_code, 302)

    def test_modo_de_base_de_datos_igual_para_sh_y_bat(self):
        import importlib.util
        from pathlib import Path
        from django.conf import settings
        ruta = Path(settings.BASE_DIR) / "core_config" / "scripts" / "leer_config.py"
        spec = importlib.util.spec_from_file_location("leer_config", ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        self.assertEqual(modulo.modo_base_datos({"modo_db": "sqlite", "optimizacion": "disabled", "multiusuarios": "disabled"}), "sqlite")
        self.assertEqual(modulo.modo_base_datos({"modo_db": "mariadb"}), "mariadb")
        self.assertEqual(modulo.modo_base_datos({"optimizacion": "enabled", "multiusuarios": "disabled"}), "sqlite")
        self.assertEqual(modulo.modo_base_datos({}), "mariadb")

    def test_scripts_de_arranque_portables(self):
        from pathlib import Path
        from django.conf import settings
        import re
        raiz = Path(settings.BASE_DIR).parent
        ruta_sh, ruta_bat = raiz / "HOSPITAL_OFFLINE.sh", raiz / "HOSPITAL_OFFLINE.bat"
        self.assertTrue(ruta_sh.exists() or ruta_bat.exists())
        if ruta_sh.exists():
            sh = ruta_sh.read_text(encoding="utf-8")
            for prohibido in ["pyenv activate", "pyenv init", "pkill", "rm -rf"]:
                self.assertNotIn(prohibido, sh)
        if not ruta_bat.exists():
            return
        bat = ruta_bat.read_bytes()
        self.assertEqual(bat.count(b"\n"), bat.count(b"\r\n"))
        texto = bat.decode("utf-8")
        etiquetas = set(re.findall(r"^:(\w+)", texto, re.M))
        self.assertTrue(set(re.findall(r"goto :(\w+)", texto)) <= etiquetas)


class SinOcrTests(Base):
    def test_ruta_eliminada_y_expediente_funciona(self):
        self.assertEqual(self.client.post("/ajax/ocr-extractor/").status_code, 404)
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5)
        t.nombres, t.apellidos, t.cedula = "Luz", "Sol", "44444444"
        t.save()
        for agente in ["Mozilla/5.0 (X11; Linux x86_64)", "Mozilla/5.0 (iPhone) Mobile/15E148"]:
            r = self.client.get(f"/expedientes/trabajador/{t.id}/", HTTP_USER_AGENT=agente)
            self.assertEqual(r.status_code, 200)
            self.assertNotContains(r, "modalOCR")


class VozSoloNavegadorTests(Base):
    def test_servidor_no_procesa_audio(self):
        from pathlib import Path
        from django.conf import settings
        raiz = Path(settings.BASE_DIR) / "hospital"
        archivos = [raiz / "views" / "asistente" / "consultas.py", *(raiz / "servicios" / "asistente").rglob("*.py")]
        fuente = "".join(a.read_text(encoding="utf-8") for a in archivos)
        for texto in ["whisper", "edge_tts", "generar_voz", "transcribir_audio"]:
            self.assertNotIn(texto, fuente.lower())

    def test_plantilla_usa_api_del_navegador(self):
        from pathlib import Path
        from django.conf import settings
        with mock.patch("hospital.views.asistente.consultas.get_client_config", return_value={"api_key": "k", "endpoint": "https://x.test", "ia_model": "m"}):
            r = self.client.get("/consultas-ia/")
        self.assertContains(r, "asistente/consultas_ia")
        codigo = "".join(a.read_text(encoding="utf-8") for a in (Path(settings.BASE_DIR) / "static" / "static_templates" / "js" / "pc" / "asistente").glob("*.js"))
        self.assertIn("webkitSpeechRecognition", codigo)
        self.assertNotIn("MediaRecorder", codigo)
        self.assertNotIn("generar_voz", codigo)


class MotorTests(SimpleTestCase):
    def cargar(self):
        import importlib.util
        import sys
        from pathlib import Path
        from django.conf import settings
        carpeta = Path(settings.BASE_DIR) / "core_config" / "scripts"
        sys.path.insert(0, str(carpeta))
        spec = importlib.util.spec_from_file_location("motor", carpeta / "motor.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo

    def test_caddyfile_solo_https_y_sin_tocar_el_sistema(self):
        texto = self.cargar().generar_caddyfile(["192.168.1.20", "10.0.0.5"], 8443, 8000, "/x y/datos")
        for esperado in ["https://192.168.1.20:8443, https://10.0.0.5:8443", "tls internal", "admin off", "skip_install_trust", "reverse_proxy 127.0.0.1:8000", "/x y/datos/almacen", "minimum_length 512"]:
            self.assertIn(esperado, texto)

    def test_ignora_vpn_y_prefiere_el_wifi(self):
        from types import SimpleNamespace as N
        import socket
        motor = self.cargar()
        ip = lambda d: N(family=socket.AF_INET, address=d, netmask="255.255.255.0")
        direcciones = {"tun0": [ip("10.2.0.2")], "wlan0": [ip("192.168.100.203")], "eth0": [ip("10.0.0.9")], "lo": [ip("127.0.0.1")], "docker0": [ip("172.17.0.1")], "Wi-Fi": [ip("192.168.1.5")], "vEthernet (WSL)": [ip("172.20.0.1")]}
        with mock.patch("psutil.net_if_addrs", return_value=direcciones), mock.patch("psutil.net_if_stats", return_value={}), mock.patch.object(motor, "_ip_de_salida", return_value="192.168.1.5"):
            self.assertEqual(motor.direcciones_red(), ["192.168.1.5", "192.168.100.203", "10.0.0.9"])

    def test_el_panel_solo_usa_metodos_que_existen_en_el_motor(self):
        import re
        from pathlib import Path
        from django.conf import settings
        motor = self.cargar()
        fuente = (Path(settings.BASE_DIR) / "core_config" / "scripts" / "panel.py").read_text(encoding="utf-8")
        for metodo in set(re.findall(r"motor\.(\w+)", fuente)):
            self.assertTrue(hasattr(motor.Motor, metodo), metodo)

    def test_tras_reinstalar_reutiliza_la_ip_que_ya_tiene(self):
        motor = self.cargar()
        m = motor.Motor()
        interfaces = [("wlan0", "192.168.1.20", "255.255.255.0"), ("wlan0", "192.168.1.240", "255.255.255.255")]
        guardado = {}
        with mock.patch.object(motor, "interfaces_red", return_value=interfaces), mock.patch.object(m, "_estado_guardado", return_value={}), \
                mock.patch.object(m, "_guardar_estado", side_effect=lambda **v: guardado.update(v)), mock.patch.object(motor.ip_fija, "aplicar") as aplicar:
            m.asegurar_ip_fija()
        aplicar.assert_not_called()
        self.assertEqual(guardado["ip_fija"], "192.168.1.240")

    def test_corte_breve_de_red_no_reinicia_caddy(self):
        motor = self.cargar()
        m = motor.Motor()
        m.ips_caddy = ["192.168.1.20"]
        with mock.patch.object(m, "centralizado_activo", return_value=True), mock.patch.object(motor, "direcciones_red", return_value=[]):
            self.assertFalse(m.red_cambio())

    def test_espera_a_que_vuelva_la_red(self):
        motor = self.cargar()
        with mock.patch.object(motor, "direcciones_red", side_effect=[[], [], ["192.168.1.20"]]), mock.patch.object(motor.time, "sleep"):
            self.assertEqual(motor.Motor()._esperar_red(), ["192.168.1.20"])

    def test_elegir_otra_ip_no_reinicia_antes_de_tenerla(self):
        motor = self.cargar()
        m = motor.Motor()
        llamadas = []
        with mock.patch.object(m, "ip_fija_activa", return_value="192.168.1.240"), \
                mock.patch.object(m, "_retirar_ip_fija", side_effect=lambda desactivar: llamadas.append("retirar")), \
                mock.patch.object(m, "asegurar_ip_fija", side_effect=lambda evitar=None: llamadas.append(("asegurar", evitar))), \
                mock.patch.object(m, "_reiniciar_si_centralizado", side_effect=lambda: llamadas.append("reiniciar")):
            m.cambiar_ip_fija()
        self.assertEqual(llamadas, ["retirar", ("asegurar", "192.168.1.240"), "reiniciar"])

    def test_servidor_no_se_expone_por_defecto(self):
        from pathlib import Path
        from django.conf import settings
        fuente = (Path(settings.BASE_DIR) / "core_config" / "scripts" / "servidor.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("ASIC_HOST", "127.0.0.1")', fuente)
        self.assertNotIn("0.0.0.0", fuente)


class IpFijaTests(SimpleTestCase):
    def setUp(self):
        import sys
        from pathlib import Path
        from django.conf import settings
        sys.path.insert(0, str(Path(settings.BASE_DIR) / "core_config" / "scripts"))
        import ip_fija
        self.ip_fija = ip_fija

    def test_candidatas_son_altas_y_de_la_misma_red(self):
        lista = list(self.ip_fija.candidatas("192.168.1.20", "255.255.255.0"))
        self.assertEqual(lista[0], "192.168.1.240")
        self.assertEqual(lista[-1], "192.168.1.250")

    def test_red_pequena_no_propone_direcciones_ajenas(self):
        self.assertEqual(list(self.ip_fija.candidatas("192.168.1.20", "255.255.255.240")), [])

    def test_no_se_incluye_a_si_misma(self):
        self.assertNotIn("10.0.0.245", list(self.ip_fija.candidatas("10.0.0.245", "255.255.0.0")))

    def test_salta_las_ocupadas(self):
        with mock.patch.object(self.ip_fija, "direccion_ocupada", side_effect=lambda ip: ip.endswith(".240")):
            self.assertEqual(self.ip_fija.elegir_libre("192.168.1.20", "255.255.255.0"), "192.168.1.241")

    def test_elegir_otra_no_repite_la_anterior(self):
        with mock.patch.object(self.ip_fija, "direccion_ocupada", return_value=False):
            self.assertEqual(self.ip_fija.elegir_libre("192.168.1.20", "255.255.255.0", evitar="192.168.1.240"), "192.168.1.241")

    def test_sin_poder_comprobar_se_considera_ocupada(self):
        with mock.patch.object(self.ip_fija, "_correr", side_effect=OSError):
            self.assertTrue(self.ip_fija.direccion_ocupada("192.168.1.240"))

    def test_si_no_aparece_la_direccion_no_se_da_por_aplicada(self):
        with mock.patch.object(self.ip_fija, "_nmcli_direcciones", return_value=self.ip_fija.CORRECTO), mock.patch.object(self.ip_fija, "ES_WINDOWS", False), mock.patch.object(self.ip_fija.time, "sleep"):
            self.assertEqual(self.ip_fija.aplicar("wlan0", "192.168.1.240", "255.255.255.0", lambda: []), self.ip_fija.FALLO)

    def test_linux_usa_32_para_que_no_sea_secundaria(self):
        with mock.patch.object(self.ip_fija, "ES_WINDOWS", False), mock.patch.object(self.ip_fija, "_nmcli_direcciones", return_value=self.ip_fija.CORRECTO) as nmcli:
            self.ip_fija.aplicar("wlan0", "192.168.1.240", "255.255.255.0", lambda: ["192.168.1.240"])
        nmcli.assert_called_once_with("wlan0", ["+ipv4.addresses", "192.168.1.240/32"])

    def test_si_no_aparece_se_quita_de_la_configuracion(self):
        with mock.patch.object(self.ip_fija, "_nmcli_direcciones", return_value=self.ip_fija.CORRECTO) as nmcli, mock.patch.object(self.ip_fija, "ES_WINDOWS", False), mock.patch.object(self.ip_fija.time, "sleep"):
            self.ip_fija.aplicar("wlan0", "192.168.1.240", "255.255.255.0", lambda: [])
        self.assertEqual(nmcli.call_args_list[-1].args[1], ["-ipv4.addresses", "192.168.1.240/32"])

    def test_nombre_de_interfaz_peligroso_no_llega_al_comando(self):
        with mock.patch.object(self.ip_fija, "ES_WINDOWS", True), mock.patch.object(self.ip_fija, "_correr") as correr:
            for nombre in ('Wi-Fi" & calc & "', "x'; Start-Process calc; '", "a|b"):
                self.assertEqual(self.ip_fija.aplicar(nombre, "192.168.1.240", "255.255.255.0", lambda: []), self.ip_fija.FALLO)
                self.assertEqual(self.ip_fija.quitar(nombre, "192.168.1.240", "255.255.255.0", "junto", lambda: []), self.ip_fija.FALLO)
            correr.assert_not_called()

    def test_windows_usa_rutas_completas_y_detiene_si_una_orden_falla(self):
        with mock.patch.dict("os.environ", {"SystemRoot": r"C:\Windows"}):
            orden = self.ip_fija._orden_elevada(self.ip_fija._netsh('set interface "Wi-Fi" dhcpstaticipcoexistence=enabled'), self.ip_fija._netsh('add address "Wi-Fi" 192.168.1.240 255.255.255.0'))
        self.assertIn("-Verb RunAs", orden)
        self.assertIn(" && ", orden)
        self.assertIn("netsh.exe", orden)
        self.assertIn("System32", orden)

    def test_permiso_negado_no_se_confunde_con_fallo(self):
        respuesta = mock.Mock(returncode=self.ip_fija.CANCELADO_POR_LA_PERSONA)
        with mock.patch.object(self.ip_fija, "_correr", return_value=respuesta):
            self.assertEqual(self.ip_fija._elevar("x"), self.ip_fija.DENEGADO)

    def test_plan_b_vuelve_a_automatica_si_se_pierde_el_router(self):
        with mock.patch.object(self.ip_fija, "ES_WINDOWS", True), mock.patch.object(self.ip_fija, "_elevar", return_value=self.ip_fija.CORRECTO), \
                mock.patch.object(self.ip_fija, "direccion_ocupada", return_value=False), mock.patch.object(self.ip_fija, "quitar") as quitar:
            resultado = self.ip_fija.aplicar_unica("Wi-Fi", "192.168.1.240", "255.255.255.0", "192.168.1.1", lambda: ["192.168.1.240"])
        self.assertEqual(resultado, self.ip_fija.FALLO)
        quitar.assert_called_once()

    def test_mac_en_ceros_no_cuenta_como_ocupada(self):
        self.assertIsNone(self.ip_fija.MAC.search("192.168.1.240 00-00-00-00-00-00 invalid"))
        self.assertIsNotNone(self.ip_fija.MAC.search("192.168.1.240 lladdr aa:bb:cc:00:11:22 REACHABLE"))


class ServiciosSeparadosTests(Base):
    def setUp(self):
        super().setUp()
        self.ajax = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}

    def _estado(self, accion):
        return self.client.get(f"/verificar/{accion}/", **self.ajax).json()

    def _guardar_correo(self):
        return self.client.post("/settings/", {"seccion": "correo", "smtp_email": "c@e.com", "smtp_password": "clave"})

    def _guardar_ia(self):
        return self.client.post("/settings/", {"seccion": "ia", "endpoint": "https://api.groq.com/openai/v1/chat/completions", "api_key": "k", "ia_model": "m"})

    def test_sin_configurar_avisa_sin_pantalla_aparte(self):
        for accion in ["ia_preguntas", "gmail_trabajador"]:
            estado = self._estado(accion)
            self.assertFalse(estado["completo"])
            self.assertIn("aún no está configurado", estado["mensaje"])
        for ruta in ["/gmail/", "/consultas-ia/", "/verificar/gmail_trabajador/"]:
            r = self.client.get(ruta)
            self.assertRedirects(r, "/panel/", fetch_redirect_response=False)

    def test_guardar_correo_no_habilita_la_ia(self):
        self._guardar_correo()
        self.assertTrue(self._estado("gmail_trabajador")["completo"])
        self.assertFalse(self._estado("ia_preguntas")["completo"])

    def test_guardar_ia_no_habilita_el_correo(self):
        self._guardar_ia()
        self.assertTrue(self._estado("ia_preguntas")["completo"])
        self.assertFalse(self._estado("gmail_trabajador")["completo"])

    def test_cada_seccion_conserva_la_otra(self):
        from hospital.models import ClientSettings
        from hospital.servicios.configuracion import get_client_config
        self._guardar_correo()
        self._guardar_ia()
        cfg = get_client_config()
        self.assertEqual((cfg["smtp_email"], cfg["smtp_password"], cfg["api_key"], cfg["ia_model"]), ("c@e.com", "clave", "k", "m"))
        self.assertEqual(ClientSettings.objects.count(), 1)

    def test_correo_nuevo_pide_contrasena(self):
        from hospital.models import ClientSettings
        r = self.client.post("/settings/", {"seccion": "correo", "smtp_email": "c@e.com"})
        self.assertContains(r, "Escribe la contraseña del correo.")
        self.assertFalse(ClientSettings.objects.exists())

    def test_ia_local_no_necesita_clave(self):
        self.client.post("/settings/", {"seccion": "ia", "endpoint": "http://localhost:11434/v1/chat/completions", "ia_model": "m"})
        self.assertTrue(self._estado("ia_preguntas")["completo"])


class PlantillasSinDatosFijosTests(SimpleTestCase):
    def test_sin_nombres_ni_lugares_de_un_centro(self):
        from pathlib import Path
        from django.conf import settings
        fijos = ["Rosmery", "Rebeca", "13.680.023", "16.496.749", "Valle de la Pascua", "Simón Bolívar", "Leonardo Infante", "G-20000000", "Valeria Herrera", "Carlos Blanco"]
        for plantilla in (Path(settings.BASE_DIR) / "templates").rglob("*.html"):
            texto = plantilla.read_text(encoding="utf-8")
            for fijo in fijos:
                self.assertNotIn(fijo, texto, plantilla.name)


class ModoSinConexionTests(Base):
    def test_cada_ruta_bloqueada_existe(self):
        from django.urls import get_resolver
        from hospital.middleware.servicios_en_linea import RUTAS_CON_CONEXION
        nombres = {n for n in get_resolver().reverse_dict if isinstance(n, str)}
        self.assertEqual(RUTAS_CON_CONEXION - nombres, set())

    @override_settings(ASIC_ONLINE=False)
    def test_sin_conexion_no_abren_aunque_se_escriba_la_direccion(self):
        for ruta in ["/doctorclick/", "/solicitudes/", "/publico/aceptacion/", "/hospital/noticias/", "/contactus/", "/gmail/", "/consultas-ia/", "/settings/", "/respaldos/", "/password_reset/"]:
            self.assertEqual(self.client.get(ruta).status_code, 302, ruta)

    @override_settings(ASIC_ONLINE=False)
    def test_sin_conexion_las_acciones_responden_sin_ejecutarse(self):
        self.assertEqual(self.client.post("/gmail/").status_code, 503)
        self.assertEqual(self.client.post("/consultas-ia/").status_code, 503)

    @override_settings(ASIC_ONLINE=False)
    def test_sin_conexion_sigue_lo_local(self):
        visitante = Client()
        for ruta in ["/", "/adminlogin/", "/adminclick/", "/aboutus/", "/recuperar-llave/", "/recuperar-preguntas/"]:
            self.assertEqual(visitante.get(ruta).status_code, 200, ruta)

    def test_con_conexion_no_se_bloquea(self):
        self.assertEqual(Client().get("/doctorclick/").status_code, 200)

    def test_telefono_sin_condicionales_del_modo_optimo(self):
        from pathlib import Path
        from django.conf import settings
        for plantilla in (Path(settings.BASE_DIR) / "templates" / "mobile").rglob("*.html"):
            texto = plantilla.read_text(encoding="utf-8")
            self.assertNotIn("system_config.graficos", texto, plantilla)
            self.assertNotIn("system_config.optimizacion", texto, plantilla)

    def test_hoja_del_modo_optimo_gana_a_otros_important(self):
        from pathlib import Path
        from django.conf import settings
        hoja = (Path(settings.BASE_DIR) / "static" / "static_templates" / "tools" / "optimizador" / "optimizador.css").read_text(encoding="utf-8")
        self.assertIn("@layer modo_optimo", hoja)


class PlantillasMovilesTests(SimpleTestCase):
    def _plantilla(self, ruta):
        from pathlib import Path
        from django.conf import settings
        return (Path(settings.BASE_DIR) / "templates" / ruta).read_text(encoding="utf-8")

    def _script(self, ruta):
        from pathlib import Path
        from django.conf import settings
        return (Path(settings.BASE_DIR) / "static" / "static_templates" / ruta).read_text(encoding="utf-8")

    def test_el_telefono_permite_acercar_la_pantalla(self):
        for base in ["mobile/base/base_admin.html", "mobile/base/base_publica.html"]:
            self.assertNotIn("user-scalable=no", self._plantilla(base))

    def test_crear_supervisor_pide_lo_que_exige_el_servidor(self):
        self.assertIn("form.confirm_password", self._plantilla("mobile/ajustes/crear_supervisor.html"))

    def test_contrasena_de_9_caracteres_en_pantalla_y_servidor(self):
        for ruta in ["js/pc/acceso/registro_administrador.js", "js/pc/acceso/cambiar_contrasena.js",
                     "js/mobile/acceso/cambiar_contrasena.js", "js/pc/ajustes/panel_supervisores.js",
                     "js/mobile/ajustes/panel_supervisores.js", "js/mobile/acceso/registro_administrador.js",
                     "js/pc/acceso/establecer_contrasena.js", "js/mobile/acceso/establecer_contrasena.js"]:
            self.assertIn(".length >= 9", self._script(ruta), ruta)

    def test_busquedas_moviles_muestran_resultados_y_generan_pdf(self):
        script = self._script("js/mobile/constancias/buscar_constancias.js")
        self.assertIn(".lazy-item.d-none", script)
        self.assertIn(".js-generar-pdf", script)

    def test_datos_de_la_planilla_antes_del_script_que_los_lee(self):
        t = self._plantilla("pc/planillas/editor_planilla.html")
        self.assertLess(t.index('json_script:"campos-existentes-data"'), t.index("document.getElementById(\"campos-ex"))


class CacheListadoTests(Base):
    def _trabajador(self, cedula):
        from datetime import date
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5, estatus="activo")
        t.nombres, t.apellidos, t.cedula = "Ana", "Paz", cedula
        t.save()
        return t

    def _lista(self, estatus="activo"):
        return json.loads(obtener_trabajadores_por_estatus(estatus, "id"))

    def test_guardar_corrige_solo_ese_registro(self):
        a, b = self._trabajador("11111111"), self._trabajador("22222222")
        self.assertEqual(len(self._lista()), 2)
        with mock.patch("hospital.servicios.personal.listados.decrypt_value", wraps=decrypt_value) as descifrar:
            a.nombres = "Editada"
            a.save()
        self.assertLess(descifrar.call_count, 30)
        lista = self._lista()
        self.assertEqual([t["id"] for t in lista], [a.id, b.id])
        self.assertEqual(lista[0]["nombres"], "Editada")

    def test_cambiar_estatus_lo_mueve_de_lista(self):
        a, b = self._trabajador("11111111"), self._trabajador("22222222")
        self.assertEqual(len(self._lista()), 2)
        self.assertEqual(self._lista("jubilado"), [])
        a.estatus = "jubilado"
        a.save()
        self.assertEqual([t["id"] for t in self._lista()], [b.id])
        self.assertEqual([t["id"] for t in self._lista("jubilado")], [a.id])

    def test_cache_desfasada_se_reconstruye(self):
        a, b = self._trabajador("11111111"), self._trabajador("22222222")
        self.assertEqual(len(self._lista()), 2)
        Trabajador.objects.filter(pk=b.pk)._raw_delete("default")
        a.nombres = "Editada"
        a.save()
        self.assertEqual([t["id"] for t in self._lista()], [a.id])


class MantenimientoAlArrancarTests(Base):
    def test_no_se_repite_el_mismo_dia(self):
        from hospital.tareas import mantenimiento, programador
        with mock.patch.object(mantenimiento, "tarea_mantenimiento_diario") as tarea:
            cache.delete(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO)
            mantenimiento.tarea_mantenimiento_pendiente()
            self.assertEqual(tarea.call_count, 1)
            from datetime import date
            cache.set(mantenimiento.CLAVE_ULTIMO_MANTENIMIENTO, date.today().isoformat(), timeout=None)
            mantenimiento.tarea_mantenimiento_pendiente()
            self.assertEqual(tarea.call_count, 1)


class EstaticosVersionadosTests(SimpleTestCase):
    def test_archivo_lleva_version_y_carpeta_no(self):
        from django.templatetags.static import static
        self.assertRegex(static("vendor/jquery/jquery-3.7.1.min.js"), r"\?v=\d+$")
        self.assertEqual(static("vendor/formbuilder/"), "/static/vendor/formbuilder/")

    def test_plantillas_no_fuerzan_descargas(self):
        from pathlib import Path
        from django.conf import settings
        for plantilla in (Path(settings.BASE_DIR) / "templates").rglob("*.html"):
            self.assertNotIn("?v={% now", plantilla.read_text(encoding="utf-8"), plantilla)


class RutasPorModuloTests(Base):
    def test_cada_ruta_tiene_nombre_unico_y_ficha(self):
        from django.urls import get_resolver
        from django.urls.resolvers import URLResolver
        from hospital.middleware.catalogo_pantallas import CATALOGO_PANTALLAS
        nombres = []

        def recorrer(patrones):
            for p in patrones:
                if isinstance(p, URLResolver):
                    if str(p.pattern) not in ("admin/", "tinymce/"):
                        recorrer(p.url_patterns)
                elif p.name:
                    nombres.append(p.name)

        recorrer(get_resolver().url_patterns)
        self.assertEqual(len(nombres), len(set(nombres)))
        self.assertEqual(sorted(set(nombres) - set(CATALOGO_PANTALLAS)), [])
        self.assertEqual(sorted(set(CATALOGO_PANTALLAS) - set(nombres)), [])

    def test_todo_nombre_de_ruta_usado_existe(self):
        import re
        from pathlib import Path
        from django.conf import settings
        from django.urls import get_resolver
        existentes = {n for n in get_resolver().reverse_dict if isinstance(n, str)}
        raiz = Path(settings.BASE_DIR)
        for plantilla in (raiz / "templates").rglob("*.html"):
            for nombre in re.findall(r"""{%\s*url\s+['"]([\w-]+)['"]""", plantilla.read_text(encoding="utf-8")):
                self.assertIn(nombre, existentes, plantilla)
        for modulo in (raiz / "hospital" / "views").glob("*.py"):
            for nombre in re.findall(r"""(?:reverse|reverse_lazy|redirect)\(\s*['"]([\w-]+)['"]""", modulo.read_text(encoding="utf-8")):
                self.assertIn(nombre, existentes, modulo)

    def test_cada_modulo_tiene_su_carpeta_de_plantillas(self):
        from pathlib import Path
        from django.conf import settings
        modulos = {p.stem for p in (Path(settings.BASE_DIR) / "hospital" / "urls").glob("*.py")} - {"__init__"}
        carpetas = {p.name for p in (Path(settings.BASE_DIR) / "templates" / "pc").iterdir() if p.is_dir()}
        self.assertEqual(modulos - carpetas, set())

    def test_direcciones_con_sesion_protegidas(self):
        visitante = Client()
        for ruta in ["/gmail/", "/supremo/", "/trabajadores/listar/", "/api/nominatim-proxy/?q=x", "/tinymce/upload/"]:
            self.assertEqual(visitante.get(ruta).status_code, 302, ruta)

    def test_subir_imagen_exige_token(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.admin)
        self.assertEqual(cliente.post("/tinymce/upload/").status_code, 403)

    def test_direccion_anterior_de_editar_sigue_funcionando(self):
        self.assertEqual(reverse("editar_trabajador", args=[1]), "/trabajadores/registrar/1/")
        self.assertEqual(reverse("editar_trabajador_ruta_anterior", args=[1]), "/trabajadores/editar/1/")


class NombresSinDefinirTests(Base):
    def test_sueldo_invalido_responde_sin_caerse(self):
        cargo = Cargo.objects.create(nombre="Enfermera")
        r = self.client.post("/asignar-sueldo-masivo/", {"cargo_ids[]": [cargo.id], "sueldo": "abc"})
        self.assertEqual(r.status_code, 400)

    def test_preguntas_se_bloquean_al_tercer_fallo(self):
        import hashlib
        from hospital.models import PerfilSeguridadUsuario
        clave = hashlib.sha256(b"si").hexdigest()
        PerfilSeguridadUsuario.objects.create(user=self.admin, pregunta_1="a", respuesta_1_hash=clave, pregunta_2="b", respuesta_2_hash=clave)
        visitante = Client()
        ruta = f"/recuperar-preguntas/?username={self.admin.username}"
        for _ in range(3):
            r = visitante.post(ruta, {"responder": "1", "respuesta_1": "no", "respuesta_2": "no"})
            self.assertLess(r.status_code, 500)
        r = visitante.post(ruta, {"responder": "1", "respuesta_1": "si", "respuesta_2": "si"})
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("recovery_authorized_user_id", visitante.session)

    def test_preguntas_correctas_permiten_recuperar(self):
        import hashlib
        from hospital.models import PerfilSeguridadUsuario
        clave = hashlib.sha256(b"si").hexdigest()
        PerfilSeguridadUsuario.objects.create(user=self.admin, pregunta_1="a", respuesta_1_hash=clave, pregunta_2="b", respuesta_2_hash=clave)
        visitante = Client()
        ruta = f"/recuperar-preguntas/?username={self.admin.username}"
        self.assertEqual(visitante.get(ruta).status_code, 200)
        r = visitante.post(ruta, {"responder": "1", "respuesta_1": "si", "respuesta_2": "si"})
        self.assertEqual(r.url, "/establecer-clave/")

    def test_todas_las_categorias_de_expediente_se_exportan(self):
        from datetime import date
        from hospital.models import Expediente
        from hospital.servicios.expedientes.datos import _extraer_datos_unificados
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5, estatus="activo")
        t.nombres, t.apellidos, t.cedula = "Ana", "Paz", "12345678"
        t.save()
        for categoria, _ in Expediente.CATEGORIAS_CHOICES:
            e = Expediente.objects.create(trabajador=t, categoria=categoria)
            self.assertTrue(_extraer_datos_unificados(e, t), categoria)


class ArquitecturaTests(SimpleTestCase):
    def test_los_servicios_no_dependen_de_las_vistas(self):
        import re
        from pathlib import Path
        from django.conf import settings
        for archivo in (Path(settings.BASE_DIR) / "hospital" / "servicios").rglob("*.py"):
            self.assertIsNone(re.search(r"^\s*(from|import) hospital\.views", archivo.read_text(encoding="utf-8"), re.M), archivo)

    def test_las_vistas_estan_agrupadas_por_modulo(self):
        from pathlib import Path
        from django.conf import settings
        raiz = Path(settings.BASE_DIR) / "hospital" / "views"
        sueltos = {a.name for a in raiz.glob("*.py")} - {"__init__.py", "archivos_protegidos.py"}
        self.assertEqual(sueltos, set())
        modulos = {p.stem for p in (Path(settings.BASE_DIR) / "hospital" / "urls").glob("*.py")} - {"__init__"}
        carpetas = {p.name for p in raiz.iterdir() if p.is_dir() and p.name != "__pycache__"}
        self.assertEqual(modulos, carpetas)


class RedRecuperacionTests(SimpleTestCase):
    def setUp(self):
        import sys
        from pathlib import Path
        from django.conf import settings
        sys.path.insert(0, str(Path(settings.BASE_DIR) / "core_config" / "scripts"))
        import ip_fija
        import motor
        self.ip_fija = ip_fija
        self.motor = motor

    def _linea_de_cmd(self, *ordenes):
        with mock.patch.dict("os.environ", {"SystemRoot": r"C:\\Windows"}):
            completo = self.ip_fija._orden_elevada(*ordenes)
        return completo.split("-ArgumentList '")[1].split("'; exit")[0].replace("''", "'")

    def test_cmd_conserva_las_comillas_de_cada_orden(self):
        with mock.patch.dict("os.environ", {"SystemRoot": r"C:\\Windows"}):
            primera = self.ip_fija._netsh('set interface "Wi-Fi" dhcpstaticipcoexistence=enabled')
            segunda = self.ip_fija._netsh('add address "Wi-Fi" 192.168.1.240 255.255.255.0')
        linea = self._linea_de_cmd(primera, segunda)
        self.assertTrue(linea.startswith('/c "'))
        cuerpo = linea[len("/c "):]
        tras_cmd = cuerpo[1:cuerpo.rindex('"')] + cuerpo[cuerpo.rindex('"') + 1:]
        self.assertEqual(tras_cmd, f"{primera} && {segunda}")

    def test_firewall_windows_solo_red_local_y_verifica(self):
        with mock.patch.object(self.ip_fija, "ES_WINDOWS", True), mock.patch.object(self.ip_fija, "_elevar", return_value="correcto") as elevar:
            with mock.patch.object(self.ip_fija, "firewall_requiere_regla", return_value=False):
                self.assertEqual(self.ip_fija.abrir_firewall(8443), "correcto")
            orden = elevar.call_args[0][0]
            self.assertIn("localport=8443", orden)
            self.assertIn("remoteip=localsubnet", orden)
            with mock.patch.object(self.ip_fija, "firewall_requiere_regla", return_value=True):
                self.assertEqual(self.ip_fija.abrir_firewall(8443), "fallo")

    def test_firewall_linux_permiso_negado(self):
        with mock.patch.object(self.ip_fija, "ES_WINDOWS", False), mock.patch.object(self.ip_fija, "_correr", return_value=mock.Mock(returncode=126)):
            self.assertEqual(self.ip_fija.abrir_firewall(8443), "denegado")

    def test_firewall_negado_no_se_vuelve_a_pedir(self):
        m = self.motor.Motor()
        with mock.patch.object(m, "_estado_guardado", return_value={"firewall_negado": True}), mock.patch.object(self.ip_fija, "abrir_firewall") as abrir:
            m.asegurar_firewall()
        abrir.assert_not_called()

    def test_prefiere_la_red_de_salida_y_evita_el_hotspot(self):
        import socket
        Dir = lambda ip: mock.Mock(family=socket.AF_INET, address=ip, netmask="255.255.255.0")
        direcciones = {"Ethernet": [Dir("10.0.0.20")], "Hotspot": [Dir("192.168.137.1")], "WiFi": [Dir("192.168.1.9")]}
        import psutil
        with mock.patch.object(psutil, "net_if_addrs", return_value=direcciones), mock.patch.object(psutil, "net_if_stats", return_value={}):
            with mock.patch.object(self.motor, "_ip_de_salida", return_value="10.0.0.20"):
                self.assertEqual(self.motor.interfaces_red()[0][0], "Ethernet")
            with mock.patch.object(self.motor, "_ip_de_salida", return_value=None):
                self.assertEqual(self.motor.interfaces_red()[0][0], "WiFi")

    def test_caddy_caido_solo_si_murio_y_hay_red(self):
        m = self.motor.Motor()
        m.caddy = mock.Mock(poll=lambda: 1)
        with mock.patch.object(m, "encendido", return_value=True), mock.patch.object(self.motor, "direcciones_red", return_value=["192.168.1.9"]):
            self.assertTrue(m.caddy_caido())
        with mock.patch.object(m, "encendido", return_value=True), mock.patch.object(self.motor, "direcciones_red", return_value=[]):
            self.assertFalse(m.caddy_caido())

    def test_otra_copia_de_la_base_detiene_el_arranque(self):
        m = self.motor.Motor()
        with mock.patch.object(self.motor.motor_bd, "base_de_otra_copia", return_value=True), mock.patch.object(self.motor.motor_bd, "admin_db") as admin:
            with self.assertRaises(self.motor.ErrorMotor):
                m._iniciar_mariadb()
        admin.assert_not_called()

    def test_motivo_sin_ip_fija_se_explica(self):
        m = self.motor.Motor()
        with mock.patch.object(m, "ip_fija_activa", return_value=None), mock.patch.object(m, "_estado_guardado", return_value={"ip_fija_motivo": "denegado"}):
            self.assertIn("permiso", m.motivo_sin_ip_fija())


class AcercaDelSistemaTests(TestCase):
    def test_solo_anuncia_lo_que_tiene_cada_modo(self):
        with override_settings(ASIC_ONLINE=False, ASIC_MULTIUSER=False, ASIC_OPTIMIZED=True):
            optimo = self.client.get("/aboutus/").content.decode()
        self.assertIn("Modo optimizado", optimo)
        for ausente in ("inteligencia artificial", "Google Drive", "Noticias", "Varios equipos"):
            self.assertNotIn(ausente, optimo)
        with override_settings(ASIC_ONLINE=True, ASIC_MULTIUSER=True, ASIC_OPTIMIZED=False):
            completo = self.client.get("/aboutus/").content.decode()
        for presente in ("inteligencia artificial", "Google Drive", "Noticias", "Varios equipos"):
            self.assertIn(presente, completo)
        self.assertNotIn("Modo optimizado", completo)
        self.assertEqual(completo.count("<h4>Computadora y teléfono</h4>"), 1)
