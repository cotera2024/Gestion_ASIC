import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase

sys.path.insert(0, str(Path(settings.BASE_DIR) / "core_config" / "scripts"))
import diagnostics as d  # noqa: E402
import leer_config  # noqa: E402
import salida_rotativa  # noqa: E402
import setup_first_run  # noqa: E402


class TarjetaGraficaTests(SimpleTestCase):
    def test_lo_que_dibuja_el_procesador_no_cuenta_como_tarjeta(self):
        for nombre in ["llvmpipe (LLVM 15.0.7, 256 bits)", "Microsoft Basic Display Adapter", "VMware SVGA 3D",
                       "VirtualBox Graphics Adapter", "Microsoft Remote Display Adapter", "virtio_gpu", "ASPEED Graphics Family"]:
            self.assertEqual(d._clasificar_gpu(nombre)["tipo"], "software", nombre)

    def test_tarjetas_reales(self):
        for nombre in ["Mesa Intel(R) HD Graphics 4000 (IVB GT2)", "NVIDIA GeForce GTX 1050", "AMD Radeon RX 580", "Intel(R) UHD Graphics 620"]:
            self.assertEqual(d._clasificar_gpu(nombre)["tipo"], "real", nombre)

    def test_sin_datos_no_se_inventa_memoria(self):
        self.assertEqual(d._clasificar_gpu(""), {"tipo": "desconocida", "nombre": "", "vram_mb": 0})

    def _windows(self, respuesta):
        with mock.patch.object(d, "_powershell", return_value=respuesta):
            return d._gpu_windows()

    def test_windows_portatil_con_dos_graficas_toma_la_mejor(self):
        gpu = self._windows(json.dumps([
            {"Name": "Intel(R) UHD Graphics 620", "AdapterRAM": 1073741824},
            {"Name": "NVIDIA GeForce MX150", "AdapterRAM": 2147483648},
        ]))
        self.assertEqual((gpu["nombre"], gpu["vram_mb"]), ("NVIDIA GeForce MX150", 2048))

    def test_windows_adaptador_generico_no_tapa_la_tarjeta(self):
        gpu = self._windows(json.dumps([{"Name": "Microsoft Basic Display Adapter", "AdapterRAM": 0}, {"Name": "AMD Radeon HD 7570", "AdapterRAM": 1073741824}]))
        self.assertEqual(gpu["nombre"], "AMD Radeon HD 7570")

    def test_windows_memoria_negativa_o_vacia(self):
        self.assertEqual(self._windows(json.dumps({"Name": "NVIDIA GeForce RTX 3060", "AdapterRAM": -1048576}))["vram_mb"], 0)
        self.assertEqual(self._windows(json.dumps({"Name": "Intel HD", "AdapterRAM": None}))["tipo"], "real")

    def test_windows_solo_generico_y_sin_respuesta(self):
        self.assertEqual(self._windows(json.dumps({"Name": "Microsoft Basic Display Adapter", "AdapterRAM": 0}))["tipo"], "software")
        self.assertEqual(self._windows("")["tipo"], "desconocida")

    def test_linux_con_glxinfo(self):
        salida = "OpenGL renderer string: llvmpipe (LLVM 12)\nVideo memory: 512MB\n"
        with mock.patch.object(d.shutil, "which", side_effect=lambda h: "/x" if h == "glxinfo" else None), mock.patch.object(d, "_salida", return_value=salida):
            self.assertEqual(d._gpu_linux()["tipo"], "software")

    def test_linux_sin_herramientas_ni_drm(self):
        with mock.patch.object(d.shutil, "which", return_value=None), mock.patch.object(d.Path, "glob", return_value=[]):
            self.assertEqual(d._gpu_linux()["tipo"], "desconocida")

    def test_linux_lspci(self):
        salida = "00:02.0 VGA compatible controller: Intel Corporation HD Graphics 4000\n"
        with mock.patch.object(d.shutil, "which", side_effect=lambda h: "/x" if h == "lspci" else None), mock.patch.object(d, "_salida", return_value=salida):
            self.assertEqual(d._gpu_linux()["tipo"], "real")


class SistemaOperativoTests(SimpleTestCase):
    def _windows(self, version):
        with mock.patch.object(d.platform, "system", return_value="Windows"), mock.patch.object(d.platform, "version", return_value=version), mock.patch.object(d.platform, "release", return_value="10"):
            return d.get_os_info()["name"]

    def test_compilacion_distingue_windows_11(self):
        self.assertEqual(self._windows("10.0.19045"), "Windows 10")
        for version in ["10.0.22000", "10.0.22631", "10.0.26100", "10.0.26200"]:
            self.assertEqual(self._windows(version), "Windows 11", version)

    def test_una_herramienta_colgada_no_detiene_el_arranque(self):
        with mock.patch.object(d.subprocess, "run", side_effect=d.subprocess.TimeoutExpired("x", 1)):
            self.assertEqual(d._salida(["x"]), "")

    def test_sin_internet_solo_si_todos_los_destinos_fallan(self):
        with mock.patch.object(d.socket, "create_connection", side_effect=[OSError(), mock.Mock()]):
            self.assertTrue(d.hay_internet())
        with mock.patch.object(d.socket, "create_connection", side_effect=OSError()):
            self.assertFalse(d.hay_internet())


class RecomendacionTests(SimpleTestCase):
    def modo(self, **datos):
        equipo = {"ram": 8.0, "cores": 4, "ghz": 2.5, "gpu": "real", "disco": "ssd", "internet": True, **datos}
        return d.recomendar_modo(equipo)

    def test_casos(self):
        casos = [
            ("PC débil de 2 GB", dict(ram=1.9, cores=2), "lite"),
            ("4 GB y 2 núcleos", dict(ram=3.8, cores=2), "lite"),
            ("procesador lento", dict(ghz=1.3), "lite"),
            ("4 GB sin aceleración", dict(ram=3.8, gpu="software"), "lite"),
            ("4 GB reales se muestran como 3,7", dict(ram=3.7), "completo"),
            ("16 GB en máquina virtual", dict(ram=16.0, gpu="software"), "completo"),
            ("fuerte sin internet", dict(internet=False), "offline"),
            ("disco mecánico con poca RAM", dict(ram=3.8, disco="hdd"), "offline"),
            ("disco mecánico con RAM de sobra", dict(ram=16.0, disco="hdd"), "completo"),
            ("3 núcleos", dict(cores=3), "offline"),
            ("nada medible", dict(ram=0, cores=0), "offline"),
        ]
        for nombre, datos, esperado in casos:
            self.assertEqual(self.modo(**datos)["modo"], esperado, nombre)

    def test_dice_lo_que_no_pudo_comprobar(self):
        dudas = " ".join(self.modo(gpu="desconocida", disco="desconocido", internet=None)["dudas"])
        for palabra in ["tarjeta gráfica", "disco", "internet"]:
            self.assertIn(palabra, dudas)

    def test_siempre_explica_por_que(self):
        self.assertTrue(self.modo(ram=1.9)["razones"])
        self.assertTrue(self.modo()["razones"])


class AjustesPorModoTests(SimpleTestCase):
    REAL = {"tipo": "real", "nombre": "x", "vram_mb": 1024}
    SISTEMA = {"name": "L", "version": "1"}

    def test_el_modo_optimo_gasta_lo_minimo(self):
        a = d.compute_settings(16, 8, 100, self.REAL, self.SISTEMA, "lite")
        self.assertEqual((a["WAITRESS_THREADS"], a["CACHE_SHARDS"], a["SQLITE_CACHE_SIZE_KB"]), (2, 2, -8192))
        self.assertLessEqual(a["CACHE_SIZE_LIMIT_MB"], 256)

    def test_un_usuario_no_pide_tantos_hilos_como_la_red(self):
        self.assertLessEqual(d.compute_settings(16, 8, 100, self.REAL, self.SISTEMA, "offline")["WAITRESS_THREADS"], 4)
        self.assertEqual(d.compute_settings(16, 8, 100, self.REAL, self.SISTEMA, "completo")["WAITRESS_THREADS"], 16)

    def test_efectos_solo_con_tarjeta_comprobada(self):
        self.assertTrue(d.compute_settings(8, 4, 100, self.REAL, self.SISTEMA)["GPU_ENABLED"])
        for gpu in [{"tipo": "software", "nombre": "x", "vram_mb": 0}, {"tipo": "desconocida", "nombre": "", "vram_mb": 0}, {"tipo": "real", "nombre": "x", "vram_mb": 64}]:
            self.assertFalse(d.compute_settings(8, 4, 100, gpu, self.SISTEMA)["GPU_ENABLED"], gpu)

    def test_sin_medidas_no_falla(self):
        self.assertTrue(d.compute_settings(0, 0, 0, self.REAL, self.SISTEMA)["WAITRESS_THREADS"] >= 2)

    def test_no_repite_el_analisis_si_nada_cambio(self):
        with tempfile.TemporaryDirectory() as carpeta, mock.patch.object(d, "_ruta_analisis", return_value=Path(carpeta) / "a.env"), mock.patch.object(d, "detectar_gpu", return_value=self.REAL) as gpu, mock.patch.object(d, "_modo_actual", return_value="lite"):
            d.run()
            d.run()
            self.assertEqual(gpu.call_count, 1)
            d.run(forzar=True)
            self.assertEqual(gpu.call_count, 2)


class GuardadoSeguroTests(SimpleTestCase):
    def test_si_falla_al_escribir_el_archivo_sigue_intacto(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "c.json"
            ruta.write_text('{"modo": "bueno"}', encoding="utf-8")
            with mock.patch.object(leer_config.os, "replace", side_effect=OSError("apagón")), self.assertRaises(OSError):
                leer_config.escribir_atomico(ruta, '{"modo": "nuevo"}')
            self.assertEqual(ruta.read_text(encoding="utf-8"), '{"modo": "bueno"}')
            self.assertEqual([p.name for p in Path(carpeta).iterdir()], ["c.json"])

    def test_escribe_y_reintenta_si_windows_tiene_el_archivo_abierto(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "c.json"
            real = leer_config.os.replace
            intentos = [PermissionError(), None]

            def reemplazo(a, b):
                fallo = intentos.pop(0)
                if fallo:
                    raise fallo
                real(a, b)

            with mock.patch.object(leer_config.os, "replace", side_effect=reemplazo), mock.patch.object(leer_config.time, "sleep"):
                leer_config.guardar_config({"a": 1}, ruta)
            self.assertEqual(json.loads(ruta.read_text(encoding="utf-8")), {"a": 1})


class RequisitosInstalacionTests(SimpleTestCase):
    def test_avisa_si_no_hay_espacio(self):
        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch.object(setup_first_run, "BASE_PROJECT", Path(carpeta)), mock.patch.object(setup_first_run, "DJANGO_APP_DIR", Path(carpeta)), mock.patch.object(setup_first_run, "DATA_BASE_DIR", Path(carpeta) / "db"), mock.patch.object(setup_first_run.shutil, "disk_usage", return_value=mock.Mock(free=1024)):
                with self.assertRaisesRegex(RuntimeError, "espacio"):
                    setup_first_run.verificar_requisitos("sqlite")

    def test_avisa_si_no_se_puede_escribir(self):
        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch.object(setup_first_run, "BASE_PROJECT", Path(carpeta)), mock.patch.object(setup_first_run, "DJANGO_APP_DIR", Path(carpeta)), mock.patch.object(setup_first_run, "DATA_BASE_DIR", Path(carpeta) / "db"), mock.patch.object(setup_first_run.tempfile, "NamedTemporaryFile", side_effect=PermissionError()):
                with self.assertRaisesRegex(RuntimeError, "permiso"):
                    setup_first_run.verificar_requisitos("sqlite")

    def test_pasa_en_una_carpeta_normal(self):
        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch.object(setup_first_run, "BASE_PROJECT", Path(carpeta)), mock.patch.object(setup_first_run, "DJANGO_APP_DIR", Path(carpeta)), mock.patch.object(setup_first_run, "DATA_BASE_DIR", Path(carpeta) / "db"):
                setup_first_run.verificar_requisitos("sqlite")
            self.assertEqual(list((Path(carpeta) / "db").iterdir()), [])


class LogDelServidorTests(SimpleTestCase):
    def test_no_crece_sin_limite(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "servidor.log"
            salida = salida_rotativa.SalidaRotativa(ruta)
            salida.MAXIMO = 100
            for _ in range(30):
                salida.write("x" * 40 + "\n")
            salida.archivo.close()
            nombres = sorted(p.name for p in Path(carpeta).iterdir())
            self.assertEqual(nombres, ["servidor.log", "servidor.log.1", "servidor.log.2", "servidor.log.3"])
            self.assertLess(ruta.stat().st_size, 200)
