import io
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import ProgrammingError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from hospital.forms.ajustes import ConfiguracionPlantelForm
from hospital.models import ConfiguracionPlantel, PreferenciasUsuario
from hospital.servicios.configuracion import obtener_config_o_error
from hospital.servicios.personalizacion import APARIENCIA_POR_DEFECTO, apariencia_de

MOVIL = {"HTTP_USER_AGENT": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
MEDIA = tempfile.mkdtemp()


def _imagen(nombre="fondo.png", formato="PNG", tam=(40, 30), exif=None):
    salida = io.BytesIO()
    opciones = {"exif": exif} if exif else {}
    Image.new("RGB", tam, (10, 120, 200)).save(salida, formato, **opciones)
    return SimpleUploadedFile(nombre, salida.getvalue())


def _plantel():
    return ConfiguracionPlantel.objects.create(
        nombre_plantel="P", direccion="d", municipio="m", parroquia="p", rif="J-1",
        director_nombre="n", director_cargo="c", director_cedula="V1", talento_nombre="n", talento_cargo="c", talento_cedula="V2",
    )


VALIDO = {"modo": "oscuro", "paleta": "oceano", "distribucion": "iconos_derecha", "distribucion_movil": "tarjetas", "sonido": "on"}


@override_settings(MEDIA_ROOT=MEDIA)
class BasePersonalizacion(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("adm", password="x")
        self.admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        self.supervisor = User.objects.create_user("sup", password="x")
        self.supervisor.groups.add(Group.objects.get_or_create(name="Supervisor")[0])
        self.comun = User.objects.create_user("com", password="x")

    def guardar(self, datos):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("guardar_preferencias"), datos)


class PermisosTests(BasePersonalizacion):
    def test_sin_sesion_y_usuario_comun_no_entran(self):
        for nombre, args in (("personalizacion", []), ("guardar_preferencias", []), ("cambiar_fondo", ["pc"]), ("cambiar_portada", [])):
            self.assertEqual(self.client.post(reverse(nombre, args=args)).status_code, 302)
        self.client.force_login(self.comun)
        self.assertRedirects(self.client.get(reverse("personalizacion")), reverse("no_autorizado"), fetch_redirect_response=False)
        self.assertEqual(self.guardar(VALIDO).status_code, 302)
        self.assertFalse(PreferenciasUsuario.objects.exists())

    def test_admin_y_supervisor_entran_en_pc_y_telefono(self):
        for usuario in (self.admin, self.supervisor):
            self.client.force_login(usuario)
            for extra in ({}, MOVIL):
                self.assertEqual(self.client.get(reverse("personalizacion"), **extra).status_code, 200)

    def test_guardar_no_acepta_get(self):
        self.client.force_login(self.admin)
        for nombre, args in (("guardar_preferencias", []), ("cambiar_fondo", ["pc"]), ("cambiar_portada", [])):
            self.assertEqual(self.client.get(reverse(nombre, args=args)).status_code, 405)

    def test_supervisor_no_cambia_ni_ve_la_portada(self):
        plantel = _plantel()
        self.client.force_login(self.supervisor)
        self.assertNotContains(self.client.get(reverse("personalizacion")), "portada pública")
        self.client.post(reverse("cambiar_portada"), {"imagen": _imagen()})
        plantel.refresh_from_db()
        self.assertFalse(plantel.foto_plantel)

    def test_cada_usuario_tiene_lo_suyo(self):
        self.client.force_login(self.admin)
        self.guardar(VALIDO)
        self.assertEqual(apariencia_de(self.admin)["paleta"], "oceano")
        self.assertEqual(apariencia_de(self.supervisor)["paleta"], "clasico")


class ValidacionTests(BasePersonalizacion):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_valores_inventados_se_rechazan_sin_guardar(self):
        for campo, valor in (("modo", "x"), ("paleta", "<script>"), ("distribucion", "'; DROP"), ("distribucion_movil", "iconos_derecha"), ("modo", "")):
            respuesta = self.guardar({**VALIDO, campo: valor})
            self.assertEqual(respuesta.status_code, 400, (campo, valor))
            self.assertFalse(respuesta.json()["ok"])
        self.assertEqual(apariencia_de(self.admin)["modo"], "claro")

    def test_valido_se_aplica_al_instante(self):
        self.client.get("/admin-dashboard/")
        self.assertEqual(self.guardar(VALIDO).json(), {"ok": True})
        pagina = self.client.get("/admin-dashboard/").content.decode()
        self.assertIn('data-paleta="oceano"', pagina)
        self.assertIn('data-oscuro="1"', pagina)
        self.assertIn('data-distribucion="iconos_derecha"', pagina)
        self.assertIn("apariencia.css", pagina)

    def test_quien_no_cambia_nada_no_recibe_css_extra(self):
        pagina = self.client.get("/admin-dashboard/").content.decode()
        self.assertNotIn("apariencia.css", pagina)
        self.assertNotIn("distribuciones.css", pagina)

    def test_sonido_apagado_se_respeta(self):
        self.guardar({k: v for k, v in VALIDO.items() if k != "sonido"})
        self.assertContains(self.client.get("/admin-dashboard/"), "ASIC_SIN_SONIDO = true")
        self.assertContains(self.client.get("/admin-dashboard/", **MOVIL), "ASIC_SIN_SONIDO = true")

    def _subir(self, archivo, **datos):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_fondo", args=["pc"]), {"imagen": archivo, **datos} if archivo else datos)
        return PreferenciasUsuario.objects.get(user=self.admin)

    def test_archivos_malos_se_rechazan(self):
        malos = [
            SimpleUploadedFile("a.txt", b"hola"),
            SimpleUploadedFile("a.svg", b"<svg onload=alert(1)>"),
            SimpleUploadedFile("a.png", b"no soy imagen"),
            SimpleUploadedFile("a.jpg", b"<html><script>x</script>"),
            SimpleUploadedFile("a.png", b"MZ\x90ejecutable"),
            SimpleUploadedFile("a.avif", b"falso"),
            SimpleUploadedFile("a.exe", b"MZ"),
            SimpleUploadedFile("vacia.png", b""),
        ]
        for archivo in malos:
            self.assertFalse(self._subir(archivo).fondo, archivo.name)

    def test_imagen_demasiado_grande_se_rechaza(self):
        self.assertFalse(self._subir(SimpleUploadedFile("g.png", b"x" * (8 * 1024 * 1024 + 1))).fondo)
        with mock.patch("hospital.servicios.personalizacion.PIXELES_MAXIMOS_FONDO", 100):
            self.assertFalse(self._subir(_imagen(tam=(200, 200))).fondo)

    def test_sin_imagen_ni_restaurar_o_con_las_dos_se_rechaza(self):
        self.assertFalse(self._subir(None).fondo)
        self.assertFalse(self._subir(_imagen(), restaurar="on").fondo)

    def test_imagen_se_reescribe_sin_nombre_ni_datos_ocultos(self):
        from PIL import features as pil_features
        exif = Image.Exif()
        exif[0x010F] = "SecretoGPS"
        fondo = self._subir(_imagen("../../evil.jpg", "JPEG", (3000, 1500), exif.tobytes())).fondo
        ext_esperada = "avif" if pil_features.check("avif") else "webp"
        fmt_esperado = "AVIF" if pil_features.check("avif") else "WEBP"
        self.assertRegex(fondo.name, rf"^fondos_usuario/[0-9a-f]{{32}}\.{ext_esperada}$")
        with default_storage.open(fondo.name) as f:
            contenido = f.read()
        self.assertNotIn(b"SecretoGPS", contenido)
        with Image.open(io.BytesIO(contenido)) as guardada:
            self.assertEqual(guardada.format, fmt_esperado)
            self.assertEqual(guardada.width, 1920)

    def test_restaurar_vuelve_a_la_predeterminada_y_borra_el_archivo(self):
        nombre = self._subir(_imagen()).fondo.name
        self.assertTrue(default_storage.exists(nombre))
        self.assertIn(nombre.split("/")[-1], self.client.get("/admin-dashboard/").content.decode())
        self.assertFalse(self._subir(None, restaurar="on").fondo)
        self.assertFalse(default_storage.exists(nombre))
        self.assertNotIn("fondos_usuario", self.client.get("/admin-dashboard/").content.decode())

    def test_otra_imagen_borra_la_anterior(self):
        vieja = self._subir(_imagen()).fondo.name
        nueva = self._subir(_imagen("b.png")).fondo.name
        self.assertNotEqual(vieja, nueva)
        self.assertFalse(default_storage.exists(vieja))

    def test_dispositivo_invalido_no_falla(self):
        self.assertEqual(self.client.post(reverse("cambiar_fondo", args=["tostadora"])).status_code, 400)

    def test_fondo_de_telefono_y_de_pc_son_independientes(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_fondo", args=["movil"]), {"imagen": _imagen()})
        apariencia = apariencia_de(self.admin)
        self.assertTrue(apariencia["fondo_movil_url"])
        self.assertEqual(apariencia["fondo_url"], "")
        self.assertIn(apariencia["fondo_movil_url"], self.client.get("/admin-dashboard/", **MOVIL).content.decode())


class PortadaTests(BasePersonalizacion):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_admin_cambia_y_restaura_y_el_publico_la_ve(self):
        plantel = _plantel()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_portada"), {"imagen": _imagen()})
        plantel.refresh_from_db()
        self.assertTrue(plantel.foto_plantel)
        nombre = plantel.foto_plantel.name
        self.client.logout()
        self.assertContains(self.client.get("/"), plantel.foto_plantel.url)
        self.assertEqual(self.client.get(plantel.foto_plantel.url).status_code, 200)
        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_portada"), {"restaurar": "on"})
        plantel.refresh_from_db()
        self.assertFalse(plantel.foto_plantel)
        self.assertFalse(default_storage.exists(nombre))

    def test_sin_plantel_se_puede_cambiar_la_portada(self):
        self.assertContains(self.client.get(reverse("personalizacion")), reverse("cambiar_portada"))
        with self.captureOnCommitCallbacks(execute=True):
            respuesta = self.client.post(reverse("cambiar_portada"), {"imagen": _imagen()})
        self.assertEqual(respuesta.status_code, 302)
        plantel = ConfiguracionPlantel.objects.get()
        self.assertTrue(plantel.foto_plantel)
        self.client.logout()
        self.assertContains(self.client.get("/"), plantel.foto_plantel.url)

    def test_sin_plantel_un_archivo_malo_o_restaurar_no_crean_la_fila(self):
        self.client.post(reverse("cambiar_portada"), {"imagen": SimpleUploadedFile("x.png", b"nada")})
        self.client.post(reverse("cambiar_portada"), {"restaurar": "on"})
        self.assertFalse(ConfiguracionPlantel.objects.exists())

    def test_la_fila_de_la_portada_no_autoriza_constancias(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_portada"), {"imagen": _imagen()})
        config, error = obtener_config_o_error(None)
        self.assertIsNone(config)
        self.assertIsNotNone(error)

    def test_llenar_los_datos_conserva_la_portada(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_portada"), {"imagen": _imagen()})
        ConfiguracionPlantel.objects.update(rif="J-1")
        config, error = obtener_config_o_error(None)
        self.assertTrue(config.foto_plantel)
        self.assertIsNone(error)

    def test_la_foto_ya_no_esta_en_datos_del_plantel(self):
        self.assertNotIn("foto_plantel", ConfiguracionPlantelForm().fields)
        plantel = _plantel()
        plantel.foto_plantel = "fondos/x.webp"
        plantel.save()
        pagina = self.client.get(reverse("configuracion_plantel"))
        self.assertNotContains(pagina, "Foto de Fachada")


class DistribucionTests(BasePersonalizacion):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_tarjetas_muestra_accesos_y_salir_solo_fuera_del_panel(self):
        self.guardar({**VALIDO, "distribucion": "tarjetas"})
        panel = self.client.get("/admin-dashboard/").content.decode()
        self.assertIn("accesos-rejilla", panel)
        self.assertNotIn("boton-salir-panel", panel)
        self.assertContains(self.client.get(reverse("supremo")), "boton-salir-panel")

    def test_tarjetas_en_telefono(self):
        self.guardar(VALIDO)
        self.assertContains(self.client.get("/admin-dashboard/", **MOVIL), "accesos-rejilla")
        self.assertContains(self.client.get(reverse("supremo"), **MOVIL), "boton-salir-panel")

    def test_supervisor_no_recibe_accesos_de_admin(self):
        self.client.force_login(self.supervisor)
        self.guardar({**VALIDO, "distribucion": "tarjetas"})
        panel = self.client.get("/admin-dashboard/").content.decode()
        self.assertNotIn(reverse("supremo"), panel)
        self.assertIn(reverse("personalizacion"), panel)

    def test_modo_optimo_anula_fondo_sonido_y_animaciones(self):
        self.guardar(VALIDO)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_fondo", args=["pc"]), {"imagen": _imagen()})
        with override_settings(ASIC_OPTIMIZED=True):
            apariencia = apariencia_de(self.admin)
        self.assertEqual(apariencia["fondo_url"], "")
        self.assertTrue(apariencia["reducir_animaciones"])
        self.assertFalse(apariencia["sonido"])
        self.assertEqual(apariencia["paleta"], "oceano")

    def test_sin_la_tabla_nueva_el_sistema_sigue_con_lo_clasico(self):
        with mock.patch("hospital.servicios.personalizacion.PreferenciasUsuario.objects.filter", side_effect=RuntimeError("no existe la tabla")):
            cache.clear()
            apariencia = apariencia_de(self.admin)
            self.assertEqual(apariencia["paleta"], APARIENCIA_POR_DEFECTO["paleta"])
            self.assertEqual(self.client.get("/admin-dashboard/").status_code, 200)

    def test_la_pantalla_sin_la_tabla_avisa_en_vez_de_fallar(self):
        faltante = mock.patch("hospital.views.ajustes.personalizacion._preferencias_de", side_effect=ProgrammingError("no existe"))
        with faltante, self.assertLogs("hospital.views.ajustes.personalizacion", "ERROR"):
            self.assertRedirects(self.client.get(reverse("personalizacion")), reverse("admin-dashboard"), fetch_redirect_response=False)
            respuesta = self.client.post(reverse("guardar_preferencias"), VALIDO)
            self.assertEqual(respuesta.status_code, 503)
            self.assertFalse(respuesta.json()["ok"])
            self.assertEqual(self.client.post(reverse("cambiar_fondo", args=["pc"]), {"restaurar": "1"}).status_code, 302)


class PantallasIndependientesTests(BasePersonalizacion):

    COMPLETAS = (
        "trabajadores_fullscreen", "trabajadores_egresados_fullscreen", "trabajadores_reposos_fullscreen",
        "fallecido_fullscreen", "jubilado_fullscreen", "incapacitados_fullscreen", "suspendidos_fullscreen",
    )

    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_pantallas_completas_con_tema_y_salir(self):
        self.guardar({**VALIDO, "distribucion": "tarjetas", "modo": "oscuro"})
        for nombre in self.COMPLETAS:
            with self.subTest(nombre):
                pagina = self.client.get(reverse(nombre)).content.decode()
                self.assertIn('data-paleta="oceano"', pagina)
                self.assertIn('data-oscuro="1"', pagina)
                self.assertIn("comun/apariencia.css", pagina)
                self.assertIn("boton-salir-panel", pagina)

    def test_noticias_con_tema_y_una_sola_salida(self):
        self.guardar({**VALIDO, "distribucion": "tarjetas"})
        pagina = self.client.get(reverse("ver_noticias")).content.decode()
        self.assertIn('data-paleta="oceano"', pagina)
        self.assertIn("btn-exit-modern", pagina)
        self.assertNotIn("boton-salir-panel", pagina)

    def test_salir_sigue_la_distribucion_del_dispositivo_que_abre(self):
        self.guardar({**VALIDO, "distribucion": "clasica", "distribucion_movil": "tarjetas"})
        url = reverse("trabajadores_fullscreen")
        self.assertNotContains(self.client.get(url), "boton-salir-panel")
        self.assertContains(self.client.get(url, **MOVIL), "boton-salir-panel")
        self.client.cookies["is_mobile_device"] = "1"
        self.assertContains(self.client.get(url), "boton-salir-panel")

    def test_lo_clasico_no_carga_nada_extra(self):
        pagina = self.client.get(reverse("trabajadores_fullscreen")).content.decode()
        self.assertNotIn("comun/apariencia.css", pagina)
        self.assertNotIn("boton-salir-panel", pagina)

    def test_sin_sesion_la_noticia_se_ve_clasica(self):
        self.client.logout()
        respuesta = self.client.get(reverse("ver_noticias"))
        if respuesta.status_code == 200:
            self.assertNotContains(respuesta, "comun/apariencia.css")


class PersonalizacionAvanzadaPorUsuarioTests(BasePersonalizacion):

    def test_paletas_extra_esquinas_escala_y_alto_contraste_en_todo_el_panel(self):
        self.client.force_login(self.admin)
        for paleta in ("vinotinto", "indigo", "petroleo"):
            resp = self.guardar({
                **VALIDO,
                "paleta": paleta,
                "esquinas": "suave",
                "escala_texto": "grande",
                "alto_contraste": "on",
                "pantalla_inicio": "notificaciones",
            })
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(resp.json()["ok"])

        for url in (reverse("admin-dashboard"), reverse("listar_trabajadores")):
            for extra in ({}, MOVIL):
                pagina = self.client.get(url, **extra).content.decode()
                self.assertIn('data-paleta="petroleo"', pagina)
                self.assertIn('data-esquinas="suave"', pagina)
                self.assertIn('data-escala="grande"', pagina)
                self.assertIn('data-contraste="alto"', pagina)
                self.assertIn("comun/apariencia.css", pagina)

    def test_aislamiento_admin_vs_supervisor_fondos_portada_y_pantalla_inicio(self):
        self.client.force_login(self.admin)
        self.guardar({
            **VALIDO,
            "paleta": "vinotinto",
            "esquinas": "suave",
            "escala_texto": "grande",
            "alto_contraste": "on",
            "pantalla_inicio": "notificaciones",
        })
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_fondo", args=["pc"]), {"imagen": _imagen("admin_bg.png")})
            self.client.post(reverse("cambiar_portada"), {"imagen": _imagen("portada_home.png")})

        self.assertRedirects(self.client.get(reverse("afterlogin")), reverse("notificaciones"), fetch_redirect_response=False)

        self.client.force_login(self.supervisor)
        resp_bloqueada = self.guardar({**VALIDO, "pantalla_inicio": "notificaciones"})
        self.assertEqual(resp_bloqueada.status_code, 400)
        self.assertFalse(resp_bloqueada.json()["ok"])

        resp_sup = self.guardar({
            **VALIDO,
            "paleta": "indigo",
            "esquinas": "sobrio",
            "escala_texto": "pequeno",
            "pantalla_inicio": "listar_trabajadores",
        })
        self.assertEqual(resp_sup.status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_fondo", args=["pc"]), {"imagen": _imagen("sup_bg.png")})

        self.assertNotContains(self.client.get(reverse("personalizacion")), reverse("cambiar_portada"))
        self.assertRedirects(
            self.client.post(reverse("cambiar_portada"), {"imagen": _imagen("hack.png")}),
            reverse("no_autorizado"),
            fetch_redirect_response=False,
        )

        self.assertRedirects(self.client.get(reverse("afterlogin")), reverse("listar_trabajadores"), fetch_redirect_response=False)
        html_sup = self.client.get(reverse("listar_trabajadores")).content.decode()
        self.assertIn('data-paleta="indigo"', html_sup)
        self.assertIn('data-esquinas="sobrio"', html_sup)
        self.assertIn('data-escala="pequeno"', html_sup)
        self.assertIn('data-contraste="normal"', html_sup)

        self.client.force_login(self.admin)
        html_adm = self.client.get(reverse("listar_trabajadores")).content.decode()
        self.assertIn('data-paleta="vinotinto"', html_adm)
        self.assertIn('data-esquinas="suave"', html_adm)
        self.assertIn('data-escala="grande"', html_adm)
        self.assertIn('data-contraste="alto"', html_adm)

    def test_restablecer_todo_a_fabrica_limpia_solo_al_usuario_sin_tocar_portada(self):
        self.client.force_login(self.admin)
        self.guardar({
            **VALIDO,
            "paleta": "vinotinto",
            "esquinas": "suave",
            "escala_texto": "grande",
            "alto_contraste": "on",
            "pantalla_inicio": "dashboard_reportes",
        })
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("cambiar_fondo", args=["pc"]), {"imagen": _imagen("adm_pc.png")})
            self.client.post(reverse("cambiar_fondo", args=["movil"]), {"imagen": _imagen("adm_mob.png")})
            self.client.post(reverse("cambiar_portada"), {"imagen": _imagen("portada.png")})

        pref_adm = PreferenciasUsuario.objects.get(user=self.admin)
        fondo_pc_anterior = pref_adm.fondo.name
        fondo_mob_anterior = pref_adm.fondo_movil.name
        portada_anterior = ConfiguracionPlantel.objects.get().foto_plantel.name

        self.client.force_login(self.supervisor)
        self.guardar({**VALIDO, "paleta": "petroleo", "esquinas": "sobrio"})

        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            r_reset = self.client.post(reverse("restablecer_preferencias"))
        self.assertRedirects(r_reset, reverse("personalizacion"), fetch_redirect_response=False)

        pref_adm.refresh_from_db()
        self.assertEqual(pref_adm.modo, "claro")
        self.assertEqual(pref_adm.paleta, "clasico")
        self.assertEqual(pref_adm.esquinas, "estandar")
        self.assertEqual(pref_adm.escala_texto, "normal")
        self.assertFalse(pref_adm.alto_contraste)
        self.assertEqual(pref_adm.pantalla_inicio, "admin-dashboard")
        self.assertFalse(pref_adm.fondo)
        self.assertFalse(pref_adm.fondo_movil)
        self.assertFalse(default_storage.exists(fondo_pc_anterior))
        self.assertFalse(default_storage.exists(fondo_mob_anterior))

        self.assertTrue(default_storage.exists(portada_anterior))
        self.assertEqual(PreferenciasUsuario.objects.get(user=self.supervisor).paleta, "petroleo")
        self.assertRedirects(self.client.get(reverse("afterlogin")), reverse("admin-dashboard"), fetch_redirect_response=False)

    def test_cache_antigua_sin_claves_nuevas_se_autorepara_sin_keyerror(self):
        from django.core.cache import cache
        from hospital.servicios.personalizacion import _clave, apariencia_de

        cache.set(
            _clave(self.admin.pk),
            {
                "modo": "oscuro",
                "paleta": "clasico",
                "distribucion": "clasica",
                "distribucion_movil": "clasica",
                "sonido": True,
                "reducir_animaciones": False,
                "fondo_url": "",
                "fondo_movil_url": "",
            },
            timeout=60,
        )
        datos = apariencia_de(self.admin)
        self.assertEqual(datos["esquinas"], "estandar")
        self.assertEqual(datos["escala_texto"], "normal")
        self.assertFalse(datos["alto_contraste"])
        self.assertEqual(datos["pantalla_inicio"], "admin-dashboard")
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse("afterlogin")), reverse("admin-dashboard"), fetch_redirect_response=False)
