import hashlib
from datetime import date
from django.core.exceptions import ValidationError
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User, Group
from hospital.models import Trabajador, Cargo, GradoInstruccion, ConfiguracionPlantel
from hospital.forms.constancias import BuscarConstanciaPublicaForm
from hospital.forms.expedientes.formacion import SubFormularioCapacitacion, SubFormularioInfoAcademica
from hospital.forms.expedientes.identidad import SubFormularioDocumentoIdentidad
from hospital.forms.expedientes.laboral import SubFormularioExperiencia
from hospital.forms.expedientes.otros import SubFormularioPersonalizado
from hospital.forms.expedientes.residencia_familia import (
    SubFormularioCargaFamiliar,
    SubFormularioDotacionSocial,
    SubFormularioResidencia,
)
from hospital.forms.personal import TrabajadorForm
from hospital.nucleo.cifrado import calcular_hash_busqueda, decrypt_value, encrypt_value, obtener_hashes_compatibilidad
from hospital.nucleo.validadores_ve import validar_numero_militar, validar_pasaporte_venezolano, validar_rif_venezolano, validar_telefono_ve


class CriptografiaTests(TestCase):

    def test_cifrado_y_descifrado_texto(self):
        texto_original = "Dr. Isaac Cotera - ASIC San Francisco"
        cifrado = encrypt_value(texto_original)
        self.assertNotEqual(texto_original, cifrado)
        descifrado = decrypt_value(cifrado)
        self.assertEqual(texto_original, descifrado)

    def test_cifrado_valores_vacios(self):
        self.assertEqual(encrypt_value(None), "")
        self.assertEqual(encrypt_value(""), "")
        self.assertEqual(decrypt_value(None), "")
        self.assertEqual(decrypt_value(""), "")

    def test_descifrado_token_invalido_registra_advertencia(self):
        with self.assertLogs("hospital.nucleo.cifrado", level="WARNING") as logs:
            resultado = decrypt_value("token-corrupto-no-fernet")
        self.assertEqual(resultado, "")
        self.assertTrue(any("No se pudo descifrar" in m for m in logs.output))

    def test_cifrado_y_hash_fallan_rapido_sin_claves(self):
        import os
        from unittest.mock import patch
        from django.core.exceptions import ImproperlyConfigured
        from django.test import override_settings

        entorno_sin_claves = {k: v for k, v in os.environ.items() if k not in ("CRYPTO_KEY", "SECRET_KEY")}
        with override_settings(CRYPTO_KEY=None, SECRET_KEY=""):
            with patch.dict(os.environ, entorno_sin_claves, clear=True):
                with self.assertLogs("hospital.nucleo.cifrado", level="ERROR"):
                    with self.assertRaises(RuntimeError):
                        encrypt_value("dato-sensible")
                with self.assertRaises((RuntimeError, ImproperlyConfigured)):
                    calcular_hash_busqueda("24111222")


class ValidacionesVenezolanasTests(TestCase):

    def test_validacion_rif_algoritmo_modulo_11(self):
        rif_v_valido = "V-12345678-1"
        valido, rif_formateado, _ = validar_rif_venezolano(rif_v_valido)
        self.assertTrue(valido, f"El RIF {rif_v_valido} debería ser válido")
        self.assertEqual(rif_formateado, "V-12345678-1")

        rif_invalido = "V-12345678-9"
        valido_inv, _, msg_err = validar_rif_venezolano(rif_invalido)
        self.assertFalse(valido_inv)
        self.assertIn("dígito verificador", msg_err.lower())

    def test_validacion_telefono_venezolano(self):
        valido, tel_fmt, _ = validar_telefono_ve("0414-1234567")
        self.assertTrue(valido)
        self.assertEqual(tel_fmt, "0414-1234567")

        valido_digi, tel_digi, _ = validar_telefono_ve("04129876543")
        self.assertTrue(valido_digi)
        self.assertEqual(tel_digi, "0412-9876543")

        valido_fijo, tel_fijo, _ = validar_telefono_ve("0212-5551234")
        self.assertTrue(valido_fijo)

        invalido, _, err = validar_telefono_ve("0419-1234567")
        self.assertFalse(invalido)

    def test_validacion_pasaporte_venezolano(self):
        valido, _ = validar_pasaporte_venezolano("AA1234567")
        self.assertTrue(valido)

        invalido_long, _ = validar_pasaporte_venezolano("A1234567")
        self.assertFalse(invalido_long)

        invalido_caracteres, _ = validar_pasaporte_venezolano("123456789")
        self.assertFalse(invalido_caracteres)

    def test_validacion_numero_militar(self):
        valido, _ = validar_numero_militar("12345678")
        self.assertTrue(valido)
        invalido, _ = validar_numero_militar("abc123456")
        self.assertFalse(invalido)


class SeguridadRutasTests(TestCase):

    def setUp(self):
        self.client = Client()
        self.admin_group, _ = Group.objects.get_or_create(name="ADMIN")
        self.supervisor_group, _ = Group.objects.get_or_create(name="Supervisor")
        self.usuario_comun = User.objects.create_user(username="comun", password="password123")
        self.usuario_admin = User.objects.create_user(username="admin_test", password="password123")
        self.usuario_admin.groups.add(self.admin_group)

    def test_api_reporte_scroll_bloqueada_sin_autenticacion(self):
        url = reverse("api_reporte_scroll")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("adminlogin"), response.url)

    def test_api_reporte_scroll_permitida_para_personal_autorizado(self):
        self.client.login(username="admin_test", password="password123")
        url = reverse("api_reporte_scroll") + "?tipo=cargos"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_protected_media_serve_bloquea_acceso_anonimo_a_expedientes(self):
        response = self.client.get("/media/expedientes_anexos/exp_confidencial.pdf")
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("adminlogin"), response.url)

    def test_protected_media_serve_bloquea_usuario_sin_rol(self):
        self.client.login(username="comun", password="password123")
        response = self.client.get("/media/expedientes_anexos/exp_confidencial.pdf")
        self.assertEqual(response.status_code, 302)
        self.assertIn("no-autorizado", response.url)


class TrabajadorModelSecurityTests(TestCase):

    def test_creacion_trabajador_cifrado_y_hash(self):
        cargo = Cargo.objects.create(nombre="Médico Especialista")
        grado = GradoInstruccion.objects.create(nombre="Universitario")

        trabajador = Trabajador(
            nombres="Carlos Andrés",
            apellidos="Pérez Gómez",
            cedula="18765432",
            cargo=cargo,
            grado_instruccion=grado,
            estatus="activo",
            fecha_nacimiento=date(1990, 5, 12),
            fecha_ingreso=date(2018, 1, 15),
        )
        trabajador.save()

        self.assertNotEqual(trabajador._cedula_encrypted, "18765432")
        self.assertNotEqual(trabajador._nombres_encrypted, "Carlos Andrés")

        self.assertEqual(trabajador.cedula, "18765432")
        self.assertEqual(trabajador.nombres, "Carlos Andrés")

        self.assertIsNotNone(trabajador._cedula_hash)
        self.assertEqual(len(trabajador._cedula_hash), 64)


class HashCriptograficoYDuplicadosTests(TestCase):

    def test_calcular_hash_busqueda_determinismo_y_seguridad(self):
        h1 = calcular_hash_busqueda("24111222")
        h2 = calcular_hash_busqueda("24111222")
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 64)

        h3 = calcular_hash_busqueda("24111223")
        self.assertNotEqual(h1, h3)

        sha_plano = hashlib.sha256("24111222".encode("utf-8")).hexdigest()
        self.assertNotEqual(h1, sha_plano)

    def test_obtener_hashes_compatibilidad(self):
        hashes = obtener_hashes_compatibilidad("24111222")
        self.assertEqual(len(hashes), 2)
        self.assertIn(calcular_hash_busqueda("24111222"), hashes)
        self.assertIn(hashlib.sha256("24111222".encode("utf-8")).hexdigest(), hashes)

    def test_validacion_duplicados_trabajador_form_con_hmac(self):
        cargo = Cargo.objects.create(nombre="Enfermero")
        grado = GradoInstruccion.objects.create(nombre="TSU")

        trabajador = Trabajador(
            nombres="Luis",
            apellidos="Morales",
            cedula="23456789",
            fecha_nacimiento=date(1993, 4, 15),
            fecha_ingreso=date(2017, 3, 1),
            cargo=cargo,
            grado_instruccion=grado,
            estatus="activo",
        )
        trabajador.codigo_carnet = "0001234567"
        trabajador.serial_carnet = "0007654321"
        trabajador.save()

        form = TrabajadorForm()
        form.cleaned_data = {"cedula": "23456789"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_cedula()
        self.assertIn("ya está registrada", str(ctx.exception))

        form.cleaned_data = {"codigo_carnet": "0001234567"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_codigo_carnet()
        self.assertIn("ya está registrado", str(ctx.exception))

        form.cleaned_data = {"serial_carnet": "0007654321"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_serial_carnet()
        self.assertIn("ya está registrado", str(ctx.exception))

        form_edit = TrabajadorForm(instance=trabajador)
        form_edit.cleaned_data = {"cedula": "23456789"}
        self.assertEqual(form_edit.clean_cedula(), "23456789")

    def test_compatibilidad_duplicados_con_hash_legacy_sha256(self):
        cargo = Cargo.objects.create(nombre="Bioanalista")
        grado = GradoInstruccion.objects.create(nombre="Licenciado")

        trabajador = Trabajador(
            nombres="Elena",
            apellidos="Rivas",
            cedula="24999888",
            fecha_nacimiento=date(1991, 10, 5),
            fecha_ingreso=date(2016, 2, 10),
            cargo=cargo,
            grado_instruccion=grado,
            estatus="activo",
        )
        trabajador.save()

        legacy_hash = hashlib.sha256("24999888".encode("utf-8")).hexdigest()
        Trabajador.objects.filter(pk=trabajador.pk).update(_cedula_hash=legacy_hash)

        form = TrabajadorForm()
        form.cleaned_data = {"cedula": "24999888"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_cedula()
        self.assertIn("ya está registrada", str(ctx.exception))


class ConstanciasPublicasSeguridadTests(TestCase):

    def setUp(self):
        self.client = Client()
        self.admin_group, _ = Group.objects.get_or_create(name="ADMIN")
        self.usuario_admin = User.objects.create_user(username="admin_constancias", password="password123")
        self.usuario_admin.groups.add(self.admin_group)

        self.config = ConfiguracionPlantel.objects.create(
            nombre_plantel="ASIC San Francisco",
            direccion="Calle Central",
            municipio="San Francisco",
            parroquia="San Francisco",
            estado="Zulia",
            rif="G-20012345-0",
            director_nombre="Dra. Mendez",
            director_cargo="Directora",
            director_cedula="11222333",
            talento_nombre="Lic. Romero",
            talento_cargo="RRHH",
            talento_cedula="14555666",
            pie_texto="Salud Integral",
        )

        self.cargo = Cargo.objects.create(nombre="Médico General", sueldo=150.00)
        self.grado = GradoInstruccion.objects.create(nombre="Universitario")

        self.trabajador = Trabajador(
            nombres="Ana",
            apellidos="Pacheco",
            cedula="21555444",
            fecha_nacimiento=date(1994, 6, 18),
            fecha_ingreso=date(2019, 8, 1),
            cargo=self.cargo,
            grado_instruccion=self.grado,
            estatus="activo",
        )
        self.trabajador.save()

        self.otro_trabajador = Trabajador(
            nombres="Mario",
            apellidos="Duarte",
            cedula="18999777",
            fecha_nacimiento=date(1988, 11, 23),
            fecha_ingreso=date(2015, 3, 15),
            cargo=self.cargo,
            grado_instruccion=self.grado,
            estatus="activo",
        )
        self.otro_trabajador.save()

    def test_busqueda_publica_rechaza_fecha_nacimiento_incorrecta(self):
        url = reverse("publico_trabajo")
        response = self.client.get(url, {"cedula": "21555444", "fecha_nacimiento": "1990-01-01"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["trabajador"])
        self.assertTrue(response.context["busqueda_realizada"])
        self.assertNotIn("publico_autorizado_trabajador_id", self.client.session)

    def test_busqueda_publica_exitosa_con_cedula_y_fecha_correcta_autoriza_sesion(self):
        url = reverse("publico_trabajo")
        response = self.client.get(url, {"cedula": "21555444", "fecha_nacimiento": "1994-06-18"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.context["trabajador"])
        self.assertEqual(response.context["trabajador"].id, self.trabajador.id)
        self.assertEqual(self.client.session.get("publico_autorizado_trabajador_id"), self.trabajador.id)

    def test_descarga_pdf_bloqueada_sin_autenticacion_ni_sesion_previa(self):
        url = reverse("generar_planilla_pdf", kwargs={"trabajador_id": self.trabajador.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("publico_trabajo"), response.url)

    def test_descarga_pdf_bloquea_idor_intentando_descargar_otro_trabajador(self):
        self.client.get(reverse("publico_trabajo"), {"cedula": "21555444", "fecha_nacimiento": "1994-06-18"})

        url_otro = reverse("generar_planilla_pdf", kwargs={"trabajador_id": self.otro_trabajador.id})
        response = self.client.get(url_otro)
        self.assertEqual(response.status_code, 302)

    def test_descarga_pdf_exitosa_para_trabajador_con_sesion_2fa(self):
        self.client.get(reverse("publico_trabajo"), {"cedula": "21555444", "fecha_nacimiento": "1994-06-18"})

        url = reverse("generar_planilla_pdf", kwargs={"trabajador_id": self.trabajador.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

    def test_descarga_pdf_permitida_directamente_para_administrador(self):
        self.client.login(username="admin_constancias", password="password123")
        for nombre_url in ("generar_planilla_pdf", "generar_constancia_aceptacion", "generar_constancia_articulo"):
            url = reverse(nombre_url, kwargs={"trabajador_id": self.otro_trabajador.id})
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, nombre_url)
            self.assertEqual(response["Content-Type"], "application/pdf", nombre_url)
            self.assertTrue(response.content.startswith(b"%PDF-"), nombre_url)
            self.assertGreater(len(response.content), 800, nombre_url)


class ValidacionCamposExpedientesYTrabajadorTests(TestCase):

    def test_validacion_cedula_digitos_venezolanos(self):
        form = TrabajadorForm()

        form.cleaned_data = {"cedula": "12345"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_cedula()
        self.assertIn("entre 6 y 9 dígitos", str(ctx.exception))

        form.cleaned_data = {"cedula": "1234567890"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_cedula()
        self.assertIn("entre 6 y 9 dígitos", str(ctx.exception))

        form.cleaned_data = {"cedula": "2412345A"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_cedula()
        self.assertIn("solo debe contener números", str(ctx.exception))

        form.cleaned_data = {"cedula": "987654"}
        self.assertEqual(form.clean_cedula(), "987654")

        form.cleaned_data = {"cedula": "7123456"}
        self.assertEqual(form.clean_cedula(), "7123456")

        form.cleaned_data = {"cedula": "24123456"}
        self.assertEqual(form.clean_cedula(), "24123456")

        form.cleaned_data = {"cedula": "100123456"}
        self.assertEqual(form.clean_cedula(), "100123456")

        form.cleaned_data = {"cedula": "V-24.123.456"}
        self.assertEqual(form.clean_cedula(), "24123456")

    def test_validacion_correo_electronico(self):
        form = TrabajadorForm()

        form.cleaned_data = {"correo": "medico.guardia@hospital.gob.ve"}
        self.assertEqual(form.clean_correo(), "medico.guardia@hospital.gob.ve")

        form.cleaned_data = {"correo": ""}
        self.assertEqual(form.clean_correo(), "-")

        form.cleaned_data = {"correo": "medico@hospital"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_correo()
        self.assertIn("dirección de correo válida", str(ctx.exception))

        form.cleaned_data = {"correo": "medicohospital.com"}
        with self.assertRaises(ValidationError):
            form.clean_correo()

    def test_validacion_campos_texto_rechazan_numeros(self):
        form = TrabajadorForm()

        form.cleaned_data = {"nombres": "Carlos 123"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_nombres()
        self.assertIn("solo puede contener letras", str(ctx.exception))

        form.cleaned_data = {"apellidos": "Pérez 456"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_apellidos()
        self.assertIn("solo puede contener letras", str(ctx.exception))

        form.cleaned_data = {"direccion": "12345678"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_direccion()
        self.assertIn("no únicamente números", str(ctx.exception))

        form.cleaned_data = {"centro_votacion": "987654"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_centro_votacion()
        self.assertIn("no solo números", str(ctx.exception))

        form.cleaned_data = {"ubicacion_fisica": "555"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_ubicacion_fisica()
        self.assertIn("no solo números", str(ctx.exception))

    def test_validacion_campo_codigo_permite_alfanumerico(self):
        form = TrabajadorForm()

        form.cleaned_data = {"codigo": "DOC-102"}
        self.assertEqual(form.clean_codigo(), "DOC-102")

        form.cleaned_data = {"codigo": "MEDIC_99"}
        self.assertEqual(form.clean_codigo(), "MEDIC_99")

        form.cleaned_data = {"codigo": "DOC@#%!"}
        with self.assertRaises(ValidationError) as ctx:
            form.clean_codigo()
        self.assertIn("solo puede contener letras, números", str(ctx.exception))

    def test_validacion_subformularios_expedientes(self):
        form_res = SubFormularioResidencia()
        form_res.cleaned_data = {"municipio": "12345"}
        with self.assertRaises(ValidationError):
            form_res.clean_municipio()

        form_res.cleaned_data = {"estado": "998877"}
        with self.assertRaises(ValidationError):
            form_res.clean_estado()

        form_res.cleaned_data = {"parroquia": "4455"}
        with self.assertRaises(ValidationError):
            form_res.clean_parroquia()

        form_res.cleaned_data = {"municipio": "San Francisco"}
        self.assertEqual(form_res.clean_municipio(), "San Francisco")

        form_acad = SubFormularioInfoAcademica()
        form_acad.cleaned_data = {"institucion": "123456"}
        with self.assertRaises(ValidationError) as ctx:
            form_acad.clean_institucion()
        self.assertIn("debe contener letras", str(ctx.exception))

        form_acad.cleaned_data = {"titulo_obtenido": "7890"}
        with self.assertRaises(ValidationError):
            form_acad.clean_titulo_obtenido()

        form_cap = SubFormularioCapacitacion()
        form_cap.cleaned_data = {"nombre_actividad": "998877"}
        with self.assertRaises(ValidationError):
            form_cap.clean_nombre_actividad()

        form_exp = SubFormularioExperiencia()
        form_exp.cleaned_data = {"empresa": "112233"}
        with self.assertRaises(ValidationError):
            form_exp.clean_empresa()

        form_exp.cleaned_data = {"cargo": "445566"}
        with self.assertRaises(ValidationError):
            form_exp.clean_cargo()

        form_fam = SubFormularioCargaFamiliar()
        form_fam.cleaned_data = {"nombres": "Hijo 1"}
        with self.assertRaises(ValidationError):
            form_fam.clean_nombres()

        form_fam.cleaned_data = {"cedula": "12345"}
        with self.assertRaises(ValidationError):
            form_fam.clean_cedula()

        form_fam.cleaned_data = {"cedula": "28111222"}
        self.assertEqual(form_fam.clean_cedula(), "28111222")

        form_fam.cleaned_data = {"especificar_parentesco": "12345"}
        with self.assertRaises(ValidationError):
            form_fam.clean_especificar_parentesco()

    def test_documento_identidad_permite_cedula_vencida_y_bloquea_fechas_absurdas(self):
        data_vencida = {
            "form-0_identidad-tipo_documento": "cedula",
            "form-0_identidad-numero": "18456123",
            "form-0_identidad-fecha_vencimiento": "2020-03-10",
        }
        form_vencida = SubFormularioDocumentoIdentidad(data_vencida, prefix="form-0_identidad")
        self.assertTrue(form_vencida.is_valid(), f"Errores inesperados: {form_vencida.errors}")
        inst = form_vencida.save(commit=False)
        self.assertEqual(inst.fecha_vencimiento, date(2020, 3, 10))

        data_absurda = {
            "form-0_identidad-tipo_documento": "cedula",
            "form-0_identidad-numero": "18456123",
            "form-0_identidad-fecha_vencimiento": "1940-01-01",
        }
        form_absurda = SubFormularioDocumentoIdentidad(data_absurda, prefix="form-0_identidad")
        self.assertFalse(form_absurda.is_valid())
        self.assertIn("1950", str(form_absurda.errors))

    def test_subformulario_personalizado_valida_nombre_categoria_correctamente(self):
        data_pers = {
            "form-0_personalizado-nombre_categoria": "Constancia de Trabajo Previo",
            "form-0_personalizado-descripcion": "Documento entregado por RRHH anterior",
            "form-0_personalizado-incluir_detalles_formales": False,
        }
        form_pers = SubFormularioPersonalizado(data_pers, prefix="form-0_personalizado")
        self.assertTrue(form_pers.is_valid(), f"Errores en categoría personalizada: {form_pers.errors}")
        inst = form_pers.save(commit=False)
        self.assertEqual(inst.nombre_categoria, "Constancia de Trabajo Previo")
        self.assertEqual(inst.descripcion, "Documento entregado por RRHH anterior")
