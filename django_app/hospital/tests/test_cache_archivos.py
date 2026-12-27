import io
import json
import os
import shutil
import tempfile
from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TransactionTestCase, override_settings
from PIL import Image

from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.servicios.personal.listados import obtener_trabajadores_por_estatus
from hospital.servicios.reportes.grafica import obtener_data_grafica
from hospital.servicios.reportes.masivo import obtener_data_reporte_masivo
from hospital.cache import cifrada as cc
from hospital.models import Trabajador
from hospital.validacion_archivos import validar_contenido_archivo as validar

CEDULA = "98765432"


def imagen(formato="PNG"):
    b = io.BytesIO()
    Image.new("RGB", (5, 5)).save(b, formato)
    return b.getvalue()


def adj(nombre, contenido):
    return SimpleUploadedFile(nombre, contenido)


class PrimerRespaldoTests(TransactionTestCase):
    def _ejecutar_catchup(self):
        with patch("hospital.servicios.respaldos.automaticos.obtener_config_backup_auto", return_value={"enabled": True, "ultimo_respaldo": ""}), \
                patch("hospital.servicios.respaldos.automaticos.crear_notificacion_backup"), \
                patch("hospital.servicios.respaldos.automaticos.ejecutar_respaldo_automatico") as respaldo:
            from hospital.servicios.respaldos.automaticos import verificar_y_ejecutar_catchup_backup
            verificar_y_ejecutar_catchup_backup()
        return respaldo

    def test_base_recien_instalada_no_se_respalda(self):
        self._ejecutar_catchup().assert_not_called()

    def test_base_con_trabajadores_sin_respaldo_si_se_respalda(self):
        with patch("hospital.models.Trabajador.objects") as trabajadores:
            trabajadores.exists.return_value = True
            self._ejecutar_catchup().assert_called_once()


class ValidacionArchivosTests(TransactionTestCase):
    def test_archivos_reales_pasan(self):
        for nombre, contenido in [("a.png", imagen()), ("a.jpg", imagen("JPEG")), ("a.gif", imagen("GIF")),
                                  ("a.webp", imagen("WEBP")), ("a.pdf", b"%PDF-1.7 x"), ("a.docx", b"PK\x03\x04 x"),
                                  ("a.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 x"), ("a.txt", "ñandú".encode()),
                                  ("a.svg", b"<svg xmlns='x'><rect/></svg>"), ("a.rtf", b"{\\rtf1 x")]:
            f = adj(nombre, contenido)
            validar(f)
            self.assertEqual(f.tell(), 0, nombre)

    def test_contenido_falso_se_rechaza(self):
        for nombre, contenido in [("a.pdf", b"MZ ejecutable"), ("a.jpg", b"<html><script>1</script>"), ("a.png", b"texto"),
                                  ("a.docx", b"no zip"), ("a.txt", b"#!/bin/sh\nrm"), ("a.txt", b"a\x00b"),
                                  ("a.svg", b"<svg onload=alert(1)>"), ("a.svg", b"<svg><script>1</script></svg>"),
                                  ("sinextension", b"\x7fELF x"), ("a.pdf", b"<?php x")]:
            with self.assertRaises(ValidationError, msg=nombre):
                validar(adj(nombre, contenido))


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "cc"}})
class CacheCifradaTests(TransactionTestCase):
    def setUp(self):
        cache.clear()

    def test_ida_y_vuelta(self):
        cc.guardar_cifrado("k", {"a": [1, date(2020, 1, 1)]})
        self.assertEqual(cc.leer_cifrado("k"), {"a": [1, date(2020, 1, 1)]})

    def test_valor_plano_antiguo_se_descarta(self):
        cache.set("k", '{"cedula":"1"}')
        self.assertIsNone(cc.leer_cifrado("k"))
        self.assertIsNone(cache.get("k"))

    def test_valor_movido_o_alterado_se_descarta(self):
        cc.guardar_cifrado("a", "x")
        cache.set("b", cache.get("a"))
        self.assertIsNone(cc.leer_cifrado("b"))
        cc.guardar_cifrado("c", "x")
        v = bytearray(cache.get("c"))
        v[-1] ^= 1
        cache.set("c", bytes(v))
        self.assertIsNone(cc.leer_cifrado("c"))

    def test_clave_distinta_no_rompe_regenera(self):
        cc.guardar_cifrado("k", "x")
        with override_settings(CRYPTO_KEY="otra-clave"):
            self.assertIsNone(cc.leer_cifrado("k"))

    def test_orjson_conserva_tipos_ricos_y_rechaza_objetos_orm(self):
        from datetime import datetime, timezone
        from decimal import Decimal
        muestra = {
            "tupla": (1, "dos", date(2025, 3, 15)),
            "dt": datetime(2026, 12, 26, 10, 30, 0, tzinfo=timezone.utc),
            "dec": Decimal("1234.56"),
            "bin": b"\x00\xffhola",
            "literal": {"__asic_t__": "no_es_especial", "v": 99},
        }
        cc.guardar_cifrado("tipos", muestra)
        recuperado = cc.leer_cifrado("tipos")
        self.assertEqual(recuperado, muestra)
        self.assertIsInstance(recuperado["tupla"], tuple)
        self.assertIsInstance(recuperado["dt"], datetime)
        self.assertIsInstance(recuperado["dec"], Decimal)
        self.assertIsInstance(recuperado["bin"], bytes)

        with self.assertRaises(TypeError):
            cc.guardar_cifrado("malo", Trabajador(sexo="M"))

    def test_cabecera_asicc1_legada_se_descarta_silenciosamente(self):
        cache.set("legado", b"ASICC1" + b"\x00" * 40)
        self.assertIsNone(cc.leer_cifrado("legado"))
        self.assertIsNone(cache.get("legado"))

    def test_argon2_moderado_y_compresion_pdf_sin_perdida(self):
        from django.contrib.auth.hashers import check_password, make_password
        import fitz
        from hospital.nucleo.compresion_pdf import optimizar_pdf_sin_perdida

        clave_hash = make_password("ClaveSegura#2026")
        self.assertTrue(clave_hash.startswith("argon2$argon2id$"))
        self.assertIn("m=19456,t=2,p=1", clave_hash)
        self.assertTrue(check_password("ClaveSegura#2026", clave_hash))

        hash_viejo = make_password("ClaveVieja#2026", hasher="pbkdf2_sha256")
        self.assertTrue(check_password("ClaveVieja#2026", hash_viejo))

        doc = fitz.open()
        pagina = doc.new_page()
        pagina.insert_text((72, 72), "Informe Medico Confidencial - Firma y Sello")
        pdf_sin_comprimir = doc.tobytes(deflate=False, garbage=0)
        doc.close()

        archivo_pdf = adj("informe_medico.pdf", pdf_sin_comprimir)
        resultado = optimizar_pdf_sin_perdida(archivo_pdf)
        resultado.seek(0)
        datos_res = resultado.read()
        self.assertTrue(datos_res.startswith(b"%PDF-"))
        self.assertLessEqual(len(datos_res), len(pdf_sin_comprimir))
        with fitz.open(stream=datos_res, filetype="pdf") as verif:
            self.assertEqual(verif.page_count, 1)
            self.assertIn("Informe Medico Confidencial", verif[0].get_text())

        no_pdf = adj("estudio.dcm", b"DICOM_DATA_INTACTO")
        self.assertIs(optimizar_pdf_sin_perdida(no_pdf), no_pdf)


class DiskCacheRealTests(TransactionTestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.ajuste = override_settings(CACHES={"default": {"BACKEND": "diskcache.DjangoCache", "LOCATION": self.dir, "SHARDS": 2, "DATABASE_TIMEOUT": 30, "OPTIONS": {"sqlite_journal_mode": "WAL"}}})
        self.ajuste.enable()
        self.addCleanup(self.ajuste.disable)
        cache.clear()

    def bytes_en_disco(self):
        total = b""
        for r, _, fs in os.walk(self.dir):
            for f in fs:
                with open(os.path.join(r, f), "rb") as h:
                    total += h.read()
        return total

    def test_datos_personales_no_quedan_legibles_y_el_listado_funciona(self):
        t = Trabajador(sexo="F", fecha_nacimiento=date(1990, 1, 1), fecha_ingreso=date(2015, 1, 1), edad=30, años_servicio=5)
        t.nombres, t.apellidos, t.cedula, t.direccion = "Zoraida", "Quintero", CEDULA, "Calle Secreta"
        t.save()
        listado = json.loads(obtener_trabajadores_por_estatus("activo", "id"))
        self.assertEqual(listado[0]["cedula"], CEDULA)
        self.assertEqual(json.loads(obtener_trabajadores_por_estatus("activo", "id"))[0]["nombres"], "Zoraida")
        self.assertIn(CEDULA, obtener_data_buscador_universal(forzar_recarga=True)["trabajadores_json"])
        obtener_data_reporte_masivo(forzar_recarga=True)
        obtener_data_grafica(forzar_recarga=True)
        crudo = self.bytes_en_disco()
        for dato in [CEDULA.encode(), b"Zoraida", b"Calle Secreta"]:
            self.assertNotIn(dato, crudo)

    def test_comando_borra_lo_plano_antiguo(self):
        cache.set("viejo", "Zoraida" * 5000)
        call_command("purgar_cache_plana")
        self.assertNotIn(b"Zoraida", self.bytes_en_disco())
        self.assertIsNone(cache.get("viejo"))


class SubidasEnFormulariosTests(TransactionTestCase):
    def test_comentario_rechaza_pdf_falso(self):
        from hospital.forms.noticias import ComentarioForm
        f = ComentarioForm({"nombre": "Ana", "contenido": "Hola mundo aquí"}, {"archivo": adj("a.pdf", b"MZ falso")})
        self.assertIn("archivo", f.errors)

    def test_expediente_rechaza_imagen_falsa(self):
        from hospital.forms.expedientes.base import validar_archivo_expediente
        with self.assertRaises(ValidationError):
            validar_archivo_expediente(adj("a.jpg", b"<html>"))

    def test_subida_tinymce_rechaza_imagen_falsa(self):
        admin = User.objects.create_user("jefe", password="x")
        admin.groups.add(Group.objects.get_or_create(name="ADMIN")[0])
        c = Client()
        c.force_login(admin)
        with tempfile.TemporaryDirectory() as raiz, override_settings(MEDIA_ROOT=raiz):
            r = c.post("/tinymce/upload/", {"file": adj("a.png", b"<html>x")})
            self.assertIn("error", r.json())
