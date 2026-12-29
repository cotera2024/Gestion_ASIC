import json
import socket
import time
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from core_config.scripts.baliza_udp import ARCHIVO_PLANTEL, BalizaUDP, obtener_datos_plantel
from hospital.models import ConfiguracionPlantel


class TestsClienteMovilYBaliza(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(SERVER_NAME="127.0.0.1")

    def test_portal_descarga_app_desktop(self):
        url = reverse("descarga_app")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        contenido = response.content.decode("utf-8")
        self.assertIn("Conéctate al Sistema ASIC", contenido)
        self.assertIn("Wi-Fi", contenido)
        self.assertIn("Windows", contenido)
        self.assertIn(".deb", contenido)
        self.assertNotIn("tab-android", contenido)

    def test_portal_descarga_app_mobile(self):
        url = reverse("descarga_app")
        client_mobile = Client(SERVER_NAME="127.0.0.1", HTTP_USER_AGENT="Mozilla/5.0 (Linux; Android 10; SM-G975F)")
        response = client_mobile.get(url)
        self.assertEqual(response.status_code, 200)
        contenido = response.content.decode("utf-8")
        self.assertIn("descarga-mobile-container", contenido)
        self.assertIn("Descargar App ASIC", contenido)
        self.assertNotIn("Manual de Usuario", contenido)
        self.assertNotIn("formato=exe", contenido)

    def test_descargar_apk_binario_404_cuando_no_existe(self):
        url = reverse("descargar_apk_binario")
        carpeta = Path(settings.BASE_DIR) / "static" / "descargas"
        apk = carpeta / "SistemaASIC.apk"
        contenido_previo = apk.read_bytes() if apk.exists() else None
        if apk.exists():
            apk.unlink()

        try:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 404)
        finally:
            if contenido_previo is not None:
                apk.write_bytes(contenido_previo)

    def test_descargar_apk_binario_descarga_correcta(self):
        url = reverse("descargar_apk_binario")
        carpeta = Path(settings.BASE_DIR) / "static" / "descargas"
        carpeta.mkdir(parents=True, exist_ok=True)
        apk = carpeta / "SistemaASIC.apk"
        contenido_previo = apk.read_bytes() if apk.exists() else None
        apk.write_bytes(b"PK\x03\x04_SIMULATED_APK_DATA_")

        try:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/vnd.android.package-archive")
            self.assertIn('filename="SistemaASIC.apk"', response.get("Content-Disposition", ""))
            self.assertEqual(response.getvalue(), b"PK\x03\x04_SIMULATED_APK_DATA_")
        finally:
            if contenido_previo is not None:
                apk.write_bytes(contenido_previo)
            elif apk.exists():
                apk.unlink()

    def test_identidad_plantel_app_y_sincronizacion_con_baliza(self):
        with self.captureOnCommitCallbacks(execute=True):
            ConfiguracionPlantel.objects.create(
                nombre_plantel="ASIC Dr. José Gregorio Hernández",
                direccion="Av. Sucre, Catia",
                municipio="Libertador",
                parroquia="Sucre",
                estado="Distrito Capital",
                rif="G-20009988-1",
                director_nombre="Dr. Pérez",
                director_cargo="Director",
                director_cedula="V-10000000",
                talento_nombre="Lic. Gómez",
                talento_cargo="Jefe RRHH",
                talento_cedula="V-11000000",
            )

        response = self.client.get(reverse("identidad_plantel_app"))
        self.assertEqual(response.status_code, 200)
        datos = response.json()
        self.assertEqual(datos["sistema"], "ASIC")
        self.assertEqual(datos["nombre_plantel"], "ASIC Dr. José Gregorio Hernández")
        self.assertEqual(datos["rif"], "G-20009988-1")
        self.assertEqual(datos["estado"], "Distrito Capital")
        self.assertEqual(datos["municipio"], "Libertador")
        self.assertEqual(datos["parroquia"], "Sucre")
        self.assertEqual(datos["direccion"], "Av. Sucre, Catia")
        self.assertNotIn("director_cedula", datos)
        self.assertNotIn("talento_cedula", datos)

        self.assertTrue(ARCHIVO_PLANTEL.exists())
        datos_baliza = obtener_datos_plantel()
        self.assertEqual(datos_baliza["nombre_plantel"], "ASIC Dr. José Gregorio Hernández")
        self.assertEqual(datos_baliza["rif"], "G-20009988-1")

    def test_baliza_udp_responde_ping_con_datos_del_plantel(self):
        with self.captureOnCommitCallbacks(execute=True):
            ConfiguracionPlantel.objects.create(
                nombre_plantel="CDI Manuela Sáenz",
                direccion="Calle Real",
                municipio="Sucre",
                parroquia="Petare",
                estado="Miranda",
                rif="G-20001122-3",
                director_nombre="Dra. Ana",
                director_cargo="Directora",
                director_cedula="V-12000000",
                talento_nombre="Lic. Luis",
                talento_cargo="Jefe RRHH",
                talento_cedula="V-13000000",
            )

        puerto_test = 50599
        baliza = BalizaUDP(puerto=puerto_test)
        baliza.iniciar(en_segundo_plano=True)
        time.sleep(0.2)

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(2.0)
                sock.sendto(b"ASIC_DISCOVER_PING", ("127.0.0.1", puerto_test))
                data, _ = sock.recvfrom(4096)
                mensaje = data.decode("utf-8")
                self.assertTrue(
                    mensaje.startswith("ASIC_DISCOVER_PONG"),
                    f"Respuesta inesperada de la baliza: {mensaje}",
                )
                partes = mensaje.split("|", 3)
                self.assertEqual(len(partes), 4)
                self.assertEqual(partes[2], "CDI Manuela Sáenz")
                identidad = json.loads(partes[3])
                self.assertEqual(identidad["rif"], "G-20001122-3")
                self.assertEqual(identidad["municipio"], "Sucre")
                self.assertEqual(identidad["parroquia"], "Petare")
        finally:
            baliza.detener()

    def test_identidad_expone_version_apk_para_actualizacion_local(self):
        from django.conf import settings

        carpeta = Path(settings.BASE_DIR) / "static" / "descargas"
        carpeta.mkdir(parents=True, exist_ok=True)
        apk = carpeta / "SistemaASIC.apk"
        meta = carpeta / "apk_version.json"
        apk_backup = apk.read_bytes() if apk.exists() else None
        meta_backup = meta.read_bytes() if meta.exists() else None
        try:
            apk.write_bytes(b"PK\x03\x04" + b"0" * 1024)
            meta.write_text(
                json.dumps({"version_code": 7, "version_name": "1.7.0", "notas": "Mejoras Wi-Fi"}),
                encoding="utf-8",
            )
            resp = self.client.get(reverse("identidad_plantel_app"))
            self.assertEqual(resp.status_code, 200)
            datos = resp.json()
            self.assertTrue(datos["apk_disponible"])
            self.assertEqual(datos["apk_version_code"], 7)
            self.assertEqual(datos["apk_version_name"], "1.7.0")
            self.assertEqual(datos["apk_url"], "/app/descargar/")
        finally:
            if apk_backup is not None:
                apk.write_bytes(apk_backup)
            elif apk.exists():
                apk.unlink()
            if meta_backup is not None:
                meta.write_bytes(meta_backup)
            elif meta.exists():
                meta.unlink()
