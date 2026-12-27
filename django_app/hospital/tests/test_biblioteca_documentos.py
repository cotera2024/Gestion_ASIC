import io
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from hospital.models import Carpeta, CategoriaDocumento, Documento, PlanillaDinamica
from hospital.views.biblioteca.documentos import (
    validar_archivo_importacion,
)


class BibliotecaDocumentosSeguridadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("admin_test", "admin@hospital.gob.ve", "secreto123")
        grupo_admin, _ = Group.objects.get_or_create(name="ADMIN")
        self.user.groups.add(grupo_admin)
        self.client = Client()
        self.client.force_login(self.user)
        self.categoria = CategoriaDocumento.objects.create(nombre="Dirección Médica")

    def test_es_editable_propiedad(self):
        doc_normal = Documento.objects.create(
            titulo="Protocolo Médico",
            contenido="<p>Texto editable de prueba</p>",
            autor=self.user,
        )
        self.assertTrue(doc_normal.es_editable)

        doc_pdf = Documento.objects.create(
            titulo="Informe Quirúrgico",
            contenido="<p>Informe en PDF</p>",
            archivo_adjunto=ContentFile(b"%PDF-1.4 de prueba", name="informe.pdf"),
            autor=self.user,
        )
        self.assertFalse(doc_pdf.es_editable)

        doc_docx = Documento.objects.create(
            titulo="Plantilla Administrativa",
            contenido="<p>Plantilla Word</p>",
            archivo_adjunto=ContentFile(b"PK\x03\x04 fake docx", name="plantilla.docx"),
            autor=self.user,
        )
        self.assertTrue(doc_docx.es_editable)

    def test_validar_archivo_importacion_extensiones_peligrosas(self):
        archivos_maliciosos = [
            ("script.sh", b"#!/bin/bash\necho hack"),
            ("programa.exe", b"MZ\x90\x00\x03\x00\x00\x00"),
            ("backdoor.php", b"<?php phpinfo(); ?>"),
            ("test.py", b"import os; os.system('ls')"),
            ("payload.js", b"alert(1)"),
        ]
        for nombre, contenido in archivos_maliciosos:
            f = SimpleUploadedFile(nombre, contenido)
            with self.assertRaises(ValidationError, msg=f"No bloqueó archivo peligroso: {nombre}"):
                validar_archivo_importacion(f)

    def test_validar_archivo_importacion_doble_extension(self):
        f = SimpleUploadedFile("documento.php.pdf", b"%PDF-1.5 prueba")
        with self.assertRaises(ValidationError):
            validar_archivo_importacion(f)

        f2 = SimpleUploadedFile("informe.exe.docx", b"PK\x03\x04 prueba")
        with self.assertRaises(ValidationError):
            validar_archivo_importacion(f2)

    def test_validar_archivo_importacion_vacio_y_traversal(self):
        f_vacio = SimpleUploadedFile("vacio.pdf", b"")
        with self.assertRaises(ValidationError):
            validar_archivo_importacion(f_vacio)

        f_traversal = SimpleUploadedFile("../../../etc/passwd.pdf", b"%PDF-1.4 prueba")
        with self.assertRaises(ValidationError):
            validar_archivo_importacion(f_traversal)

    def test_api_obtener_contenido_es_editable(self):
        doc_editable = Documento.objects.create(
            titulo="Normativa",
            contenido="<p>Texto</p>",
            autor=self.user,
        )
        resp = self.client.get(reverse("api_obtener_contenido", args=[doc_editable.id]))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data.get("es_editable"))

        doc_sellado = Documento.objects.create(
            titulo="Gaceta Oficial",
            contenido="<p>Sellado</p>",
            archivo_adjunto=ContentFile(b"%PDF-1.4 prueba", name="gaceta.pdf"),
            autor=self.user,
        )
        resp2 = self.client.get(reverse("api_obtener_contenido", args=[doc_sellado.id]))
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertFalse(data2.get("es_editable"))

    def test_editar_documento_bloqueado_para_pdf(self):
        doc_pdf = Documento.objects.create(
            titulo="Documento Bloqueado",
            contenido="<p>Contenido PDF</p>",
            archivo_adjunto=ContentFile(b"%PDF-1.4 prueba", name="bloqueado.pdf"),
            autor=self.user,
        )
        resp = self.client.get(reverse("editar_documento", args=[doc_pdf.id]), follow=True)
        self.assertRedirects(resp, reverse("biblioteca"))
        mensajes = [str(m) for m in resp.context.get("messages", [])]
        self.assertTrue(any("sellado en formato PDF" in m for m in mensajes))

    def test_crear_documento_formato_pdf_sellado(self):
        datos = {
            "titulo": "Certificado Sellado",
            "contenido": "<p>Contenido oficial inalterable</p>",
            "categoria": str(self.categoria.id),
            "formato_guardado": "pdf",
        }
        resp = self.client.post(reverse("crear_documento"), datos, follow=True)
        self.assertRedirects(resp, reverse("biblioteca"))
        doc = Documento.objects.filter(titulo="Certificado Sellado").first()
        self.assertIsNotNone(doc)
        self.assertFalse(doc.es_editable)
        self.assertTrue(doc.archivo_adjunto.name.endswith(".pdf"))

    def test_sincronizacion_carpeta_y_papelera_documentos(self):
        url = reverse("api_mover_documento")
        doc_a = Documento.objects.create(
            titulo="Manual Clínico",
            contenido="<p>Editable</p>",
            categoria=self.categoria,
            autor=self.user,
        )
        doc_pdf = Documento.objects.create(
            titulo="Resolución PDF",
            contenido="<p>PDF</p>",
            archivo_adjunto=ContentFile(b"%PDF-1.4 demo", name="resolucion.pdf"),
            categoria=self.categoria,
            autor=self.user,
        )

        resp_trash = self.client.post(url, {"tipo": "carpeta", "item_id": self.categoria.id, "destino": "papelera"})
        self.assertEqual(resp_trash.status_code, 200)
        data_trash = resp_trash.json()
        self.assertEqual(data_trash["status"], "ok")
        self.assertCountEqual(data_trash["item_ids"], [str(doc_a.id), str(doc_pdf.id)])
        doc_a.refresh_from_db()
        doc_pdf.refresh_from_db()
        self.assertTrue(doc_a.en_papelera)
        self.assertTrue(doc_pdf.en_papelera)

        resp_rest_doc = self.client.post(url, {"tipo": "documento", "item_id": doc_a.id, "destino": "restaurar"})
        self.assertEqual(resp_rest_doc.status_code, 200)
        data_rest_doc = resp_rest_doc.json()
        self.assertEqual(data_rest_doc["folder_id"], "0")
        self.assertEqual(data_rest_doc["nombre"], "Manual Clínico")
        self.assertTrue(data_rest_doc["es_editable"])
        doc_a.refresh_from_db()
        self.assertIsNone(doc_a.categoria_id)
        self.assertFalse(doc_a.en_papelera)

        resp_rest_folder = self.client.post(url, {"tipo": "carpeta", "item_id": self.categoria.id, "destino": "restaurar"})
        self.assertEqual(resp_rest_folder.status_code, 200)
        data_rf = resp_rest_folder.json()
        self.assertEqual(data_rf["status"], "ok")
        self.assertEqual(len(data_rf["items"]), 1)
        self.assertEqual(data_rf["items"][0]["id"], str(doc_pdf.id))
        self.assertFalse(data_rf["items"][0]["es_editable"])
        doc_pdf.refresh_from_db()
        self.assertFalse(doc_pdf.en_papelera)

        self.client.post(url, {"tipo": "documento", "item_id": doc_pdf.id, "destino": "papelera"})
        resp_rest_in = self.client.post(url, {"tipo": "documento", "item_id": doc_pdf.id, "destino": "restaurar"})
        self.assertEqual(resp_rest_in.json()["folder_id"], str(self.categoria.id))

        self.client.post(url, {"tipo": "carpeta", "item_id": self.categoria.id, "destino": "papelera"})
        resp_del = self.client.post(url, {"tipo": "carpeta", "item_id": self.categoria.id, "destino": "eliminar_definitivo"})
        self.assertEqual(resp_del.status_code, 200)
        self.assertEqual(resp_del.json()["deleted_item_ids"], [str(doc_pdf.id)])
        self.assertFalse(CategoriaDocumento.objects.filter(id=self.categoria.id).exists())
        self.assertFalse(Documento.objects.filter(id=doc_pdf.id).exists())
        self.assertTrue(Documento.objects.filter(id=doc_a.id).exists())

        cat_extra = CategoriaDocumento.objects.create(nombre="Extra")
        resp_bad = self.client.post(url, {"tipo": "carpeta", "item_id": cat_extra.id, "destino": "0"})
        self.assertEqual(resp_bad.status_code, 400)

    def test_sincronizacion_carpeta_y_papelera_planillas(self):
        url = reverse("mover_planilla")
        carpeta = Carpeta.objects.create(nombre="Censos", icono="fa-folder")
        p1 = PlanillaDinamica.objects.create(nombre="Censo A", campos=[], carpeta=carpeta)
        p2 = PlanillaDinamica.objects.create(nombre="Censo B", campos=[], carpeta=carpeta)

        r_trash = self.client.post(url, {"tipo": "carpeta", "item_id": carpeta.id, "destino": "papelera"})
        self.assertEqual(r_trash.status_code, 200)
        self.assertCountEqual(r_trash.json()["item_ids"], [str(p1.id), str(p2.id)])
        p1.refresh_from_db()
        p2.refresh_from_db()
        self.assertTrue(p1.en_papelera and p2.en_papelera)

        r_p1 = self.client.post(url, {"tipo": "planilla", "item_id": p1.id, "destino": "restaurar"})
        self.assertEqual(r_p1.status_code, 200)
        self.assertEqual(r_p1.json()["folder_id"], "0")
        self.assertEqual(r_p1.json()["nombre"], "Censo A")

        r_rf = self.client.post(url, {"tipo": "carpeta", "item_id": carpeta.id, "destino": "restaurar"})
        self.assertEqual(r_rf.status_code, 200)
        self.assertEqual(len(r_rf.json()["items"]), 1)
        self.assertEqual(r_rf.json()["items"][0]["id"], str(p2.id))

        self.client.post(url, {"tipo": "carpeta", "item_id": carpeta.id, "destino": "papelera"})
        r_del = self.client.post(url, {"tipo": "carpeta", "item_id": carpeta.id, "destino": "eliminar_definitivo"})
        self.assertEqual(r_del.status_code, 200)
        self.assertEqual(r_del.json()["deleted_item_ids"], [str(p2.id)])
        self.assertFalse(Carpeta.objects.filter(id=carpeta.id).exists())
        self.assertFalse(PlanillaDinamica.objects.filter(id=p2.id).exists())
        self.assertTrue(PlanillaDinamica.objects.filter(id=p1.id).exists())

    def test_editar_carpeta_y_estado_sincronizado_multiusuario(self):
        resp_estado_1 = self.client.get(reverse("api_estado_biblioteca"))
        self.assertEqual(resp_estado_1.status_code, 200)
        d1 = resp_estado_1.json()
        self.assertTrue(d1["changed"])
        v1 = d1["version"]
        self.assertTrue(v1)

        resp_sin_cambios = self.client.get(reverse("api_estado_biblioteca"), {"v": v1})
        self.assertEqual(resp_sin_cambios.status_code, 200)
        self.assertFalse(resp_sin_cambios.json()["changed"])
        self.assertNotIn("items", resp_sin_cambios.json())

        resp_edit_doc = self.client.post(
            reverse("api_editar_carpeta"),
            {"carpeta_id": self.categoria.id, "nombre": "Dirección General", "icono": "fa-hospital"},
        )
        self.assertEqual(resp_edit_doc.status_code, 200)
        ed = resp_edit_doc.json()
        self.assertEqual(ed["status"], "ok")
        self.assertEqual(ed["nombre"], "Dirección General")
        self.assertEqual(ed["icono"], "fa-hospital")
        self.assertNotEqual(ed["version"], v1)
        self.categoria.refresh_from_db()
        self.assertEqual(self.categoria.nombre, "Dirección General")
        self.assertEqual(self.categoria.icono, "fa-hospital")

        resp_estado_2 = self.client.get(reverse("api_estado_biblioteca"), {"v": v1})
        d2 = resp_estado_2.json()
        self.assertTrue(d2["changed"])
        self.assertEqual(d2["version"], ed["version"])

        resp_bad_edit = self.client.post(
            reverse("api_editar_carpeta"),
            {"carpeta_id": self.categoria.id, "nombre": "   ", "icono": "fa-folder"},
        )
        self.assertEqual(resp_bad_edit.status_code, 400)

        carpeta_p = Carpeta.objects.create(nombre="Epidemiología", icono="fa-folder")
        r_p_est_1 = self.client.get(reverse("api_estado_planillas"))
        self.assertEqual(r_p_est_1.status_code, 200)
        vp1 = r_p_est_1.json()["version"]
        self.assertFalse(self.client.get(reverse("api_estado_planillas"), {"v": vp1}).json()["changed"])

        r_p_edit = self.client.post(
            reverse("editar_carpeta_planillas"),
            {"carpeta_id": carpeta_p.id, "nombre": "Vigilancia 2026", "icono": "fa-shield-virus"},
        )
        self.assertEqual(r_p_edit.status_code, 200)
        self.assertEqual(r_p_edit.json()["nombre"], "Vigilancia 2026")
        self.assertEqual(r_p_edit.json()["icono"], "fa-shield-virus")
        self.assertTrue(self.client.get(reverse("api_estado_planillas"), {"v": vp1}).json()["changed"])

    def test_sanitizacion_xss_documento_y_herramientas(self):
        resp = self.client.post(
            reverse("crear_documento"),
            {
                "titulo": "Protocolo Seguro",
                "contenido": '<p style="text-align:center;">Texto válido</p><script>alert(1)</script><img src="/media/uploads/ok.jpg" onerror="alert(2)">',
                "categoria": str(self.categoria.id),
                "formato_guardado": "editable",
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse("biblioteca"))
        doc = Documento.objects.get(titulo="Protocolo Seguro")
        self.assertIn("Texto válido", doc.contenido)
        self.assertIn("/media/uploads/ok.jpg", doc.contenido)
        self.assertNotIn("<script", doc.contenido.lower())
        self.assertNotIn("onerror", doc.contenido.lower())

        resp_herr = self.client.post(
            reverse("htmx_num_letras"),
            {
                "modo_conversion": "unidades",
                "tipo_unidad": "temperatura",
                "valor": "37",
                "unidad_origen": "c",
                "unidad_destino": "<img src=x onerror=alert(1)>",
            },
        )
        self.assertEqual(resp_herr.status_code, 200)
        cuerpo = resp_herr.content.decode("utf-8")
        self.assertNotIn("<img", cuerpo.lower())
        self.assertIn("no reconocida", cuerpo.lower())

    def test_papelera_bloqueada_en_apis_y_importacion_imagen_y_pdf(self):
        doc_trash = Documento.objects.create(
            titulo="Borrador En Papelera",
            contenido="<p>Oculto</p>",
            en_papelera=True,
            autor=self.user,
        )
        self.assertEqual(self.client.get(reverse("api_obtener_contenido", args=[doc_trash.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("pdf_stream_movil", args=[doc_trash.id])).status_code, 404)

        f_doc = SimpleUploadedFile("viejo.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64)
        with self.assertRaises(ValidationError):
            validar_archivo_importacion(f_doc)

        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (4, 4), color=(20, 80, 140)).save(buf, format="PNG")
        img_upload = SimpleUploadedFile("placa_prueba.png", buf.getvalue(), content_type="image/png")
        resp_img = self.client.post(
            reverse("importar_documento"),
            {"titulo": "Soporte Gráfico", "categoria": str(self.categoria.id), "archivo_adjunto": img_upload},
            follow=True,
        )
        self.assertRedirects(resp_img, reverse("biblioteca"))
        doc_img = Documento.objects.get(titulo="Soporte Gráfico")
        self.assertIn("<img", doc_img.contenido)
        self.assertIn(doc_img.archivo_adjunto.url, doc_img.contenido)

        import fitz
        pdf_doc = fitz.open()
        page = pdf_doc.new_page()
        page.insert_text((72, 72), "Circular Institucional")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        pdf_upload = SimpleUploadedFile("circular.pdf", pdf_bytes, content_type="application/pdf")
        resp_pdf = self.client.post(
            reverse("importar_documento"),
            {"titulo": "Circular Sellada", "categoria": str(self.categoria.id), "archivo_adjunto": pdf_upload},
            follow=True,
        )
        self.assertRedirects(resp_pdf, reverse("biblioteca"))
        doc_pdf = Documento.objects.get(titulo="Circular Sellada")
        self.assertFalse(doc_pdf.es_editable)
        self.assertNotIn("data:image/", doc_pdf.contenido)
        self.assertIn("1 página", doc_pdf.contenido)

    def test_importador_docx_preserva_orden_tablas_y_formato(self):
        import docx

        doc_word = docx.Document()
        p1 = doc_word.add_paragraph()
        r1 = p1.add_run("Introducción importante")
        r1.bold = True
        tabla = doc_word.add_table(rows=2, cols=2)
        tabla.cell(0, 0).text = "Cargo"
        tabla.cell(0, 1).text = "Cantidad"
        tabla.cell(1, 0).text = "Médicos"
        tabla.cell(1, 1).text = "12"
        p2 = doc_word.add_paragraph()
        r2 = p2.add_run("Conclusión final")
        r2.italic = True

        buf = io.BytesIO()
        doc_word.save(buf)
        upload = SimpleUploadedFile(
            "informe_orden.docx",
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        resp = self.client.post(
            reverse("importar_documento"),
            {"titulo": "Informe Word Ordenado", "categoria": str(self.categoria.id), "archivo_adjunto": upload},
            follow=True,
        )
        self.assertRedirects(resp, reverse("biblioteca"))
        doc_guardado = Documento.objects.get(titulo="Informe Word Ordenado")
        html_doc = doc_guardado.contenido
        self.assertIn("<strong>Introducción importante</strong>", html_doc)
        self.assertIn("<em>Conclusión final</em>", html_doc)
        pos_p1 = html_doc.index("Introducción importante")
        pos_tbl = html_doc.index("<table")
        pos_p2 = html_doc.index("Conclusión final")
        self.assertTrue(pos_p1 < pos_tbl < pos_p2, "La tabla debe quedar entre el párrafo 1 y el párrafo 2")

    def test_importador_planillas_excel_nombres_seguros_carpeta_y_multihoja(self):
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Personal"
        ws.append(["Nro. Cédula", "Nombre y Apellido", "Obs.", "Obs."])
        ws.append([28123456.0, "Ana Pérez", "Activa", "Turno A"])
        ws2 = wb.create_sheet("Resumen")
        ws2.append(["Dato"])
        ws2.append(["Extra"])

        buf = io.BytesIO()
        wb.save(buf)
        carpeta = Carpeta.objects.create(nombre="Nóminas", icono="fa-users")
        upload = SimpleUploadedFile(
            "nomina.xlsx",
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp = self.client.post(
            reverse("importar_planilla_excel"),
            {"nombre_nueva_planilla": "Nómina Marzo", "carpeta": str(carpeta.id), "archivo_excel": upload},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["total_hojas"], 2)
        self.assertIn("primera hoja de 2", data["msg"])

        planilla = PlanillaDinamica.objects.get(id=data["planilla_id"])
        self.assertEqual(planilla.carpeta_id, carpeta.id)
        nombres = [c["name"] for c in planilla.campos]
        etiquetas = [c["label"] for c in planilla.campos]
        for n in nombres:
            self.assertNotIn(".", n)
            self.assertNotIn(" ", n)
        self.assertEqual(len(set(nombres)), 4)
        self.assertEqual(etiquetas[0], "Nro. Cédula")
        resp_row = planilla.respuestaplanilla_set.first()
        self.assertEqual(resp_row.datos[nombres[0]], "28123456")

    def test_constructor_planillas_validacion_esquema_calculos_y_usar_planilla(self):
        import json

        url_crear = reverse("crear_planilla")
        carpeta = Carpeta.objects.create(nombre="Clínica", icono="fa-stethoscope")

        r_vacia = self.client.post(url_crear, json.dumps({"nombre": "Vacía", "campos": []}), content_type="application/json")
        self.assertEqual(r_vacia.status_code, 400)

        r_dup = self.client.post(
            url_crear,
            json.dumps({
                "nombre": "Dup",
                "campos": [
                    {"type": "number", "name": "n1", "label": "Peso", "excel_id": "peso"},
                    {"type": "number", "name": "n2", "label": "Peso 2", "excel_id": "PESO"},
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_dup.status_code, 400)

        r_circ = self.client.post(
            url_crear,
            json.dumps({
                "nombre": "Circular",
                "campos": [
                    {
                        "type": "number", "name": "n1", "label": "Total",
                        "excel_id": "total", "math_accion": "calcular", "math_var_a": "total", "math_var_b": "otro",
                    },
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_circ.status_code, 400)

        r_ok = self.client.post(
            url_crear,
            json.dumps({
                "nombre": "Balance Diario",
                "carpeta_id": carpeta.id,
                "campos": [
                    {"type": "text", "name": "paciente", "label": "Paciente", "required": True},
                    {"type": "number", "name": "dif", "label": "Diferencia", "excel_id": "dif", "math_accion": "calcular", "min": "0"},
                    {"type": "date", "name": "proxima_cita", "label": "Próxima Cita", "date_accion": "nada", "min": "0"},
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_ok.status_code, 200)
        planilla = PlanillaDinamica.objects.get(id=r_ok.json()["id"])
        self.assertEqual(planilla.carpeta_id, carpeta.id)
        self.assertNotIn("min", planilla.campos[1])
        self.assertNotIn("min", planilla.campos[2])

        url_usar = reverse("usar_planilla")
        r_bad = self.client.post(
            url_usar,
            {
                "planilla": planilla.id,
                "guardar": "true",
                "datos_respuestas": json.dumps([{"name": "paciente", "type": "text", "userData": [""]}]),
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_bad.status_code, 400)
        self.assertIn("obligatorio", r_bad.json()["msg"].lower())

        r_save = self.client.post(
            url_usar,
            {
                "planilla": planilla.id,
                "guardar": "true",
                "datos_respuestas": json.dumps([
                    {"name": "paciente", "type": "text", "userData": ["Carlos Ruiz"]},
                    {"name": "dif", "type": "number", "userData": ["-5"]},
                    {"name": "proxima_cita", "type": "date", "userData": ["2099-05-10"]},
                ]),
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_save.status_code, 200)
        self.assertEqual(r_save.json()["status"], "ok")
        guardada = planilla.respuestaplanilla_set.first()
        self.assertEqual(guardada.datos["paciente"], "Carlos Ruiz")
        self.assertEqual(guardada.datos["dif"], "-5")
        self.assertEqual(guardada.datos["proxima_cita"], "2099-05-10")

        r_dup_p = self.client.post(reverse("duplicar_planilla", args=[planilla.id]), follow=True)
        self.assertRedirects(r_dup_p, reverse("listar_planillas"))
        copia = PlanillaDinamica.objects.filter(nombre="Balance Diario (Copia)").first()
        self.assertIsNotNone(copia)
        self.assertEqual(copia.carpeta_id, carpeta.id)
        self.assertEqual(len(copia.campos), len(planilla.campos))
        self.assertEqual(copia.respuestaplanilla_set.count(), 0)

        r_imc = self.client.post(
            url_crear,
            json.dumps({
                "nombre": "Triaje IMC",
                "campos": [
                    {"type": "header", "label": "Signos Vitales"},
                    {"type": "paragraph", "label": "Complete peso y talla."},
                    {"type": "number", "name": "peso", "label": "Peso", "excel_id": "peso"},
                    {"type": "number", "name": "talla", "label": "Talla", "excel_id": "talla"},
                    {
                        "type": "number", "name": "talla2", "label": "Talla2",
                        "excel_id": "talla2", "math_accion": "calcular", "math_operacion": "potencia",
                        "math_var_a": "talla", "math_var_b": "2",
                    },
                    {
                        "type": "text", "name": "estado_imc", "label": "Clasificación",
                        "rango_accion": "clasificador", "rango_var_origen": "talla2",
                        "rango_reglas": "18.5:Bajo peso\n25:Normal\n30:Sobrepeso",
                    },
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_imc.status_code, 200)

    def test_planillas_formatos_unicidad_y_autocompletado_trabajador(self):
        import json
        from datetime import date
        from hospital.models import Cargo, Trabajador

        cargo = Cargo.objects.create(nombre="Enfermero Especialista")
        trab = Trabajador(
            sexo="F",
            fecha_nacimiento=date(1992, 6, 15),
            edad=33,
            cargo=cargo,
            fecha_ingreso=date(2020, 1, 10),
            años_servicio=6,
            ubicacion_fisica="CDI Central",
        )
        trab.nombres = "María"
        trab.apellidos = "González"
        trab.cedula = "24555666"
        trab.telefono = "04121234567"
        trab.correo = "maria@cdi.gob.ve"
        trab.save()

        r_auto = self.client.get(reverse("api_planilla_trabajador_cedula"), {"cedula": "V-24.555.666"})
        self.assertEqual(r_auto.status_code, 200)
        d_auto = r_auto.json()
        self.assertTrue(d_auto["encontrado"])
        self.assertEqual(d_auto["trabajador"]["nombre_completo"], "María González")
        self.assertEqual(d_auto["trabajador"]["cargo"], "Enfermero Especialista")
        self.assertEqual(d_auto["trabajador"]["ubicacion"], "CDI Central")
        self.assertEqual(d_auto["trabajador"]["telefono"], "04121234567")

        r_no = self.client.get(reverse("api_planilla_trabajador_cedula"), {"cedula": "99999999"})
        self.assertEqual(r_no.status_code, 200)
        self.assertFalse(r_no.json()["encontrado"])

        from django.test import override_settings
        with override_settings(
            CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "test-auto-trab"}}
        ):
            r_nom = self.client.get(reverse("api_planilla_trabajador_cedula"), {"q": "maria gonz"})
            self.assertEqual(r_nom.status_code, 200)
            d_nom = r_nom.json()
            self.assertTrue(d_nom["encontrado"])
            self.assertEqual(len(d_nom["resultados"]), 1)
            self.assertEqual(d_nom["resultados"][0]["nombre_completo"], "María González")
            self.assertEqual(d_nom["resultados"][0]["cedula"], "24555666")

            r_parc = self.client.get(reverse("api_planilla_trabajador_cedula"), {"q": "2455"})
            self.assertEqual(r_parc.status_code, 200)
            self.assertTrue(r_parc.json()["encontrado"])

            r_vac = self.client.get(reverse("api_planilla_trabajador_cedula"), {"q": "rebeca_inexistente"})
            self.assertEqual(r_vac.status_code, 200)
            self.assertFalse(r_vac.json()["encontrado"])
            self.assertEqual(r_vac.json()["resultados"], [])

        planilla = PlanillaDinamica.objects.create(
            nombre="Jornada Vacunación",
            campos=[
                {"type": "text", "name": "ced", "label": "Cédula", "formato_texto": "cedula", "trabajador_auto": "buscar_cedula", "valor_unico": True, "required": True},
                {"type": "text", "name": "tel", "label": "Teléfono", "formato_texto": "telefono"},
                {"type": "text", "name": "mail", "label": "Correo", "formato_texto": "correo"},
            ],
        )
        url_comp = reverse("planillas_completas")

        r_bad_ced = self.client.post(
            url_comp,
            {"accion": "guardar", "planilla_id": planilla.id, "datos": json.dumps({"ced": "abc", "tel": "04121234567"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_bad_ced.status_code, 400)

        r_bad_tel = self.client.post(
            url_comp,
            {"accion": "guardar", "planilla_id": planilla.id, "datos": json.dumps({"ced": "V-24555666", "tel": "12345"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_bad_tel.status_code, 400)

        r_bad_mail = self.client.post(
            url_comp,
            {"accion": "guardar", "planilla_id": planilla.id, "datos": json.dumps({"ced": "V-24555666", "mail": "sin-arroba"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_bad_mail.status_code, 400)

        r_ok = self.client.post(
            url_comp,
            {"accion": "guardar", "planilla_id": planilla.id, "datos": json.dumps({"ced": "V-24555666", "tel": "0412-1234567", "mail": "maria@cdi.gob.ve"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_ok.status_code, 200)
        resp_id = planilla.respuestaplanilla_set.first().id

        r_dup = self.client.post(
            url_comp,
            {"accion": "guardar", "planilla_id": planilla.id, "datos": json.dumps({"ced": "24555666", "tel": "04141234567"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_dup.status_code, 400)
        self.assertIn("ya existe un registro", r_dup.json()["msg"].lower())

        r_edit = self.client.post(
            url_comp,
            {"accion": "editar_respuesta", "planilla_id": planilla.id, "respuesta_id": resp_id, "datos": json.dumps({"ced": "V-24555666", "tel": "0414-7654321", "mail": "maria@cdi.gob.ve"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_edit.status_code, 200)

    def test_planillas_condicionales_catalogos_fechas_formulas_y_paridad_noticias(self):
        import json
        from datetime import date, timedelta
        from django.core.cache import cache
        from hospital.models import Cargo, GradoInstruccion, Noticia, RespuestaPlanilla

        Cargo.objects.create(nombre="Médico Integral")
        GradoInstruccion.objects.create(nombre="Universitario")

        anon = Client()
        r_cat = anon.get(reverse("api_planilla_catalogos_asic"))
        self.assertEqual(r_cat.status_code, 200)
        d_cat = r_cat.json()
        self.assertEqual(d_cat["status"], "ok")
        self.assertIn("Médico Integral", d_cat["catalogos"]["cargos"])
        self.assertIn("Universitario", d_cat["catalogos"]["grados"])
        r_priv = anon.get(reverse("api_planilla_trabajador_cedula"), {"q": "maria"})
        self.assertIn(r_priv.status_code, (302, 403))

        r_self_cond = self.client.post(
            reverse("crear_planilla"),
            json.dumps({
                "nombre": "Cond Circular",
                "campos": [
                    {"type": "text", "name": "c1", "label": "Campo 1", "cond_campo": "c1", "cond_operador": "igual", "cond_valor": "Si"},
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_self_cond.status_code, 400)

        r_self_lista = self.client.post(
            reverse("crear_planilla"),
            json.dumps({
                "nombre": "Lista Circular",
                "campos": [
                    {"type": "number", "name": "n1", "label": "Total", "excel_id": "tot", "math_accion": "calcular", "math_operacion": "suma_lista", "math_vars_multi": "a, tot, b"},
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_self_lista.status_code, 400)

        r_ok_plan = self.client.post(
            reverse("crear_planilla"),
            json.dumps({
                "nombre": "Censo Integral",
                "campos": [
                    {"type": "text", "name": "ced", "label": "Cédula", "formato_texto": "cedula", "valor_unico": True, "required": True},
                    {"type": "text", "name": "sede", "label": "Sede", "solo_mayusculas": True, "required": True},
                    {"type": "select", "name": "cargo_sel", "label": "Cargo", "catalogo_asic": "cargos"},
                    {"type": "radio-group", "name": "tiene_alergia", "label": "¿Alergias?", "required": True, "values": [{"label": "Sí", "value": "Sí"}, {"label": "No", "value": "No"}]},
                    {"type": "text", "name": "cual_alergia", "label": "Especifique", "required": True, "cond_campo": "tiene_alergia", "cond_operador": "igual", "cond_valor": "Sí"},
                    {"type": "date", "name": "f_nac", "label": "Nacimiento", "excel_id": "f_nac", "fecha_restriccion": "no_futuras"},
                    {"type": "date", "name": "f_cita", "label": "Próxima Cita", "excel_id": "f_cita", "fecha_restriccion": "no_pasadas"},
                    {"type": "number", "name": "dias", "label": "Días", "excel_id": "dias", "math_accion": "calcular", "math_operacion": "dias_entre", "math_var_a": "f_nac", "math_var_b": "f_cita", "unidad_texto": "días", "unidad_posicion": "sufijo"},
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r_ok_plan.status_code, 200)
        planilla = PlanillaDinamica.objects.get(nombre="Censo Integral")
        noticia = Noticia.objects.create(titulo="Jornada Censo", contenido="Complete el formulario.", planilla_asociada=planilla)
        url_noticia = reverse("detalle_noticia", args=[noticia.id])
        url_comp = reverse("planillas_completas")

        hoy = date.today()
        manana = (hoy + timedelta(days=1)).isoformat()
        ayer = (hoy - timedelta(days=1)).isoformat()

        r_n1 = anon.post(
            url_noticia,
            {"action_llenar_planilla": "1", "datos": json.dumps({"ced": "V-20111222", "sede": "cdi sur", "tiene_alergia": "Sí"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_n1.status_code, 400)
        self.assertIn("especifique", r_n1.json()["msg"].lower())

        r_n2 = anon.post(
            url_noticia,
            {"action_llenar_planilla": "1", "datos": json.dumps({"ced": "V-20111222", "sede": "cdi sur", "tiene_alergia": "No", "f_nac": manana})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_n2.status_code, 400)
        self.assertIn("futura", r_n2.json()["msg"].lower())

        r_n3 = anon.post(
            url_noticia,
            {"action_llenar_planilla": "1", "datos": json.dumps({"ced": "V-20111222", "sede": "cdi sur", "tiene_alergia": "No", "f_cita": ayer})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_n3.status_code, 400)
        self.assertIn("anterior", r_n3.json()["msg"].lower())

        r_n_ok = anon.post(
            url_noticia,
            {"action_llenar_planilla": "1", "datos": json.dumps({
                "ced": "V-20111222", "sede": "cdi sur", "cargo_sel": "Médico Integral",
                "tiene_alergia": "No", "cual_alergia": "texto residual oculto",
                "f_nac": ayer, "f_cita": manana, "dias": 2,
            })},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_n_ok.status_code, 200)
        resp_guardada = RespuestaPlanilla.objects.filter(planilla=planilla).first()
        self.assertEqual(resp_guardada.datos["sede"], "CDI SUR")
        self.assertEqual(resp_guardada.datos["cual_alergia"], "")

        cache.clear()
        r_dup_not = anon.post(
            url_noticia,
            {"action_llenar_planilla": "1", "datos": json.dumps({"ced": "20111222", "sede": "cdi norte", "tiene_alergia": "No"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_dup_not.status_code, 400)
        self.assertIn("ya existe un registro", r_dup_not.json()["msg"].lower())

        r_b_bad = self.client.post(
            url_comp,
            {"accion": "guardar", "planilla_id": planilla.id, "datos": json.dumps({"ced": "V-20999888", "sede": "cdi este", "tiene_alergia": "Sí"})},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_b_bad.status_code, 400)

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"
        for url_chk, cliente in [
            (reverse("ver_noticias"), anon),
            (reverse("planillas_completas"), self.client),
            (reverse("usar_planilla") + f"?planilla={planilla.id}", self.client),
        ]:
            resp_pc = cliente.get(url_chk)
            self.assertEqual(resp_pc.status_code, 200)
            self.assertIn("motor_calculos_planilla.js", resp_pc.content.decode("utf-8"), f"Falta motor en PC: {url_chk}")

            resp_mob = cliente.get(url_chk, HTTP_USER_AGENT=ua_movil)
            self.assertEqual(resp_mob.status_code, 200)
            self.assertIn("motor_calculos_planilla.js", resp_mob.content.decode("utf-8"), f"Falta motor en Móvil: {url_chk}")

    def test_herramientas_flotantes_backend_y_plantillas_sin_htmx_muerto(self):
        url_h = reverse("htmx_num_letras")
        self.assertEqual(self.client.get(url_h).status_code, 405)

        r_bs = self.client.post(url_h, {"modo_conversion": "letras", "valor": "1250.50", "formato_moneda": "1"})
        self.assertEqual(r_bs.status_code, 200)
        self.assertIn("bolívares con 50/100", r_bs.content.decode("utf-8").lower())

        r_big = self.client.post(url_h, {"modo_conversion": "letras", "valor": "1e300"})
        self.assertEqual(r_big.status_code, 200)
        self.assertIn("fuera de rango", r_big.content.decode("utf-8").lower())

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"
        for ua in [None, ua_movil]:
            headers = {"HTTP_USER_AGENT": ua} if ua else {}
            r_bib = self.client.get(reverse("biblioteca"), **headers)
            self.assertEqual(r_bib.status_code, 200)
            html = r_bib.content.decode("utf-8")
            self.assertIn("herramientas_flotantes.js", html)
            self.assertNotIn("htmx.min.js", html)

    def test_admin_detalle_noticia_comentarios_y_listados_unificados(self):
        from hospital.models import Comentario, Noticia, Respuesta

        noticia = Noticia.objects.create(titulo="Aviso Interno", contenido="Contenido oficial de prueba.")
        url_adm = reverse("admin_detalle_noticia", args=[noticia.id])

        anon = Client()
        self.assertIn(anon.get(url_adm).status_code, (302, 403))

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"
        for ua in [None, ua_movil]:
            headers = {"HTTP_USER_AGENT": ua} if ua else {}
            r_get = self.client.get(url_adm, **headers)
            self.assertEqual(r_get.status_code, 200)
            self.assertIn(reverse("admin_noticias"), r_get.content.decode("utf-8"))

        r_com = self.client.post(url_adm, {"nombre": "Admin ASIC", "contenido": "Comentario oficial"})
        self.assertRedirects(r_com, url_adm)
        com = Comentario.objects.get(noticia=noticia)

        r_resp = self.client.post(url_adm, {"comentario_id": com.id, "nombre": "Admin ASIC", "contenido": "Respuesta interna"})
        self.assertRedirects(r_resp, url_adm)
        resp_obj = Respuesta.objects.get(comentario=com)

        r_del_r = self.client.post(reverse("eliminar_respuesta", args=[resp_obj.id]), {"origen": "admin"})
        self.assertRedirects(r_del_r, url_adm)
        r_del_c = self.client.post(reverse("eliminar_comentario", args=[com.id]), {"origen": "admin"})
        self.assertRedirects(r_del_c, url_adm)

        for nombre_url in [
            "listar_trabajadores",
            "listar_egresados",
            "listar_suspendidos",
            "jubilado_trabajador",
            "fallecido_trabajador",
            "trabajadores_reposos",
            "incapacitados_trabajador",
        ]:
            self.assertEqual(self.client.get(reverse(nombre_url)).status_code, 200, f"Falló {nombre_url}")

    def test_exportacion_expedientes_pdf_webp_fusion_correo_y_notificaciones_globales(self):
        from datetime import date
        import fitz
        from PIL import Image
        from hospital.models import ArchivoAdicional, Expediente, Notificacion, Trabajador
        from hospital.views.expedientes.exportacion import _convertir_archivo_a_base64

        trab = Trabajador(
            sexo="M",
            fecha_nacimiento=date(1990, 5, 10),
            edad=35,
            fecha_ingreso=date(2020, 1, 1),
            años_servicio=6,
        )
        trab.nombres = "Carlos"
        trab.apellidos = "Mendoza"
        trab.cedula = "22334455"
        trab.correo = "carlos@cdi.gob.ve"
        trab.save()

        exp = Expediente.objects.create(trabajador=trab, categoria="categoria_personalizada", anotacion="Soporte de prueba")

        buf_webp = io.BytesIO()
        Image.new("RGB", (20, 20), color=(11, 93, 120)).save(buf_webp, format="WEBP")
        sop_webp = ArchivoAdicional.objects.create(
            expediente=exp,
            archivo=ContentFile(buf_webp.getvalue(), name="foto_soporte.webp"),
            nombre_original="foto_soporte.webp",
            tipo_mime="image/webp",
        )

        pdf_anexo = fitz.open()
        p = pdf_anexo.new_page()
        p.insert_text((72, 72), "ANEXO_PDF_FUSIONADO_ASIC")
        pdf_anexo_bytes = pdf_anexo.tobytes()
        pdf_anexo.close()
        ArchivoAdicional.objects.create(
            expediente=exp,
            archivo=ContentFile(pdf_anexo_bytes, name="anexo_oficial.pdf"),
            nombre_original="anexo_oficial.pdf",
            tipo_mime="application/pdf",
        )

        data_uri = _convertir_archivo_a_base64(sop_webp.archivo)
        self.assertTrue(data_uri.startswith("data:image/jpeg;base64,"))

        r_pdf = self.client.get(reverse("exportar_expediente_individual", args=[exp.id, "pdf"]))
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf["Content-Type"], "application/pdf")
        doc_out = fitz.open(stream=r_pdf.content, filetype="pdf")
        texto_total = "\n".join(pg.get_text() for pg in doc_out)
        doc_out.close()
        self.assertIn("ANEXO_PDF_FUSIONADO_ASIC", texto_total)

        r_csv = self.client.get(reverse("exportar_expediente_completo", args=[trab.id, "csv"]))
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("text/csv", r_csv["Content-Type"])

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"
        for ua in [None, ua_movil]:
            headers = {"HTTP_USER_AGENT": ua} if ua else {}
            r_ver = self.client.get(reverse("ver_expedientes_trabajador", args=[trab.id]), **headers)
            self.assertEqual(r_ver.status_code, 200)
            html = r_ver.content.decode("utf-8")
            self.assertNotIn("Abrir en Gmail", html)
            self.assertNotIn("mail.google.com", html)
            self.assertIn("/exportar/csv/", html)

        r_red = self.client.get(
            reverse("redactar_correo", args=[trab.id]),
            {"asunto": "Ficha", "mensaje": "Resumen", "expediente_id": str(exp.id)},
        )
        self.assertEqual(r_red.status_code, 302)
        self.assertIn(f"expediente_id={exp.id}", r_red["Location"])
        self.assertIn("asunto=Ficha", r_red["Location"])

        from hospital.servicios.notificaciones.resumen import invalidar_resumen_de_notificaciones
        Notificacion.objects.create(titulo="Alerta Global", mensaje="Prueba de ondas", tipo="backup", leido=False)
        invalidar_resumen_de_notificaciones()
        r_fuera = self.client.get(reverse("listar_trabajadores"))
        self.assertEqual(r_fuera.status_code, 200)
        self.assertIn("has-notifications", r_fuera.content.decode("utf-8"))

    def test_ajustes_personalizacion_catalogos_supervisores_clave_y_plantel(self):
        from datetime import date
        from decimal import Decimal
        from PIL import Image
        from django.contrib.auth.models import Group, User
        from hospital.cache.claves import CACHE_IA_VERSION_KEY
        from hospital.cache.versiones import obtener_version_cache
        from hospital.models import Cargo, ConfiguracionPlantel, Funciones, GradoInstruccion, RegistroSeguridad, Trabajador

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"

        g1 = GradoInstruccion.objects.create(nombre="Universitario Test")
        g2 = GradoInstruccion.objects.create(nombre="Postgrado Test")
        c1 = Cargo.objects.create(nombre="Médico Auditor", sueldo=Decimal("100.00"))
        c1.grado.add(g1, g2)
        f1 = Funciones.objects.create(descripcion="Auditar historias")
        f1.cargo.add(c1)
        trab = Trabajador(
            sexo="F",
            fecha_nacimiento=date(1992, 3, 15),
            edad=34,
            fecha_ingreso=date(2021, 2, 1),
            años_servicio=5,
            grado_instruccion=g1,
            cargo=c1,
            funciones=f1,
        )
        trab.nombres = "Elena"
        trab.apellidos = "Rivas"
        trab.cedula = "24556677"
        trab.save()

        self.client.post(f"{reverse('admin_sistema')}?modelo=funcion&accion=borrar&id={f1.id}")
        self.assertTrue(Funciones.objects.filter(pk=f1.id).exists())

        r_cat_mob = self.client.get(reverse("admin_sistema"), HTTP_USER_AGENT=ua_movil)
        self.assertEqual(r_cat_mob.status_code, 200)
        html_mob = r_cat_mob.content.decode("utf-8")
        self.assertIn(f"?modelo=grado&accion=editar&id={g1.id}", html_mob)
        self.assertEqual(html_mob.count('data-id="' + str(c1.id) + '" data-grado-ids='), 1)

        sup = User.objects.create_user(username="sup_audit", password="OldPassword#1")
        grp_sup, _ = Group.objects.get_or_create(name="Supervisor")
        sup.groups.add(grp_sup)

        r_toggle = self.client.post(reverse("toggle_supervisor", args=[sup.id]))
        self.assertEqual(r_toggle.status_code, 302)
        sup.refresh_from_db()
        self.assertFalse(sup.is_active)

        r_reset = self.client.post(
            reverse("restablecer_clave_supervisor", args=[sup.id]),
            {"new_password1": "NuevaClave#2026", "new_password2": "NuevaClave#2026"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_reset.status_code, 200)
        self.assertTrue(r_reset.json()["ok"])
        sup.refresh_from_db()
        self.assertTrue(sup.check_password("NuevaClave#2026"))

        sup.is_active = True
        sup.save(update_fields=["is_active"])
        self.client.force_login(sup)
        r_sup_pwd = self.client.get(reverse("cambiar_contraseña"))
        self.assertRedirects(r_sup_pwd, reverse("no_autorizado"), fetch_redirect_response=False)

        self.client.force_login(self.user)
        self.user.set_password("AdminVieja#123")
        self.user.save()
        self.client.force_login(self.user)
        r_chg = self.client.post(
            reverse("cambiar_contraseña"),
            {
                "old_password": "AdminVieja#123",
                "new_password1": "AdminNueva#456",
                "new_password2": "AdminNueva#456",
            },
        )
        self.assertEqual(r_chg.status_code, 302)
        self.assertTrue(RegistroSeguridad.objects.filter(accion="CAMBIO_CONTRASENA").exists())

        self.client.logout()
        r_anon = self.client.get(reverse("verificar_plantel"))
        self.assertEqual(r_anon.status_code, 302)

        self.user.refresh_from_db()
        self.client.force_login(self.user)
        v_antes = obtener_version_cache(CACHE_IA_VERSION_KEY)
        with self.captureOnCommitCallbacks(execute=True):
            r_sueldo = self.client.post(
                reverse("asignar_sueldo_masivo"),
                {"cargo_ids[]": [str(c1.id)], "sueldo": "250.50"},
            )
        self.assertEqual(r_sueldo.status_code, 200)
        self.assertGreater(obtener_version_cache(CACHE_IA_VERSION_KEY), v_antes)

        buf_logo = io.BytesIO()
        Image.new("RGB", (40, 40), color=(16, 42, 56)).save(buf_logo, format="WEBP")
        plantel = ConfiguracionPlantel.objects.create(
            nombre_plantel="ASIC Central",
            direccion="Av. Principal",
            municipio="Infante",
            parroquia="Valle de la Pascua",
            estado="Guárico",
            rif="G-20001234-5",
            director_nombre="Dra. Ana Perez",
            director_cargo="Directora",
            director_cedula="12345678",
            talento_nombre="Lcdo. Luis Gomez",
            talento_cargo="Jefe Talento Humano",
            talento_cedula="15678901",
            sueldo=Decimal("500.00"),
            logo_izq=ContentFile(buf_logo.getvalue(), name="logo_izq.webp"),
        )
        r_const = self.client.get(reverse("generar_planilla_pdf", args=[trab.id]))
        self.assertEqual(r_const.status_code, 200)
        self.assertEqual(r_const["Content-Type"], "application/pdf")

        r_save_plantel = self.client.post(
            reverse("configuracion_plantel"),
            {
                "nombre_plantel": "ASIC Central",
                "direccion": "Av. Principal",
                "municipio": "Infante",
                "parroquia": "Valle de la Pascua",
                "estado": "Guárico",
                "rif": "G-20001234-5",
                "director_nombre": "Dra. Ana Perez",
                "director_cargo": "Directora",
                "director_cedula": "12345678",
                "talento_nombre": "Lcdo. Luis Gomez",
                "talento_cargo": "Jefe Talento Humano",
                "talento_cedula": "15678901",
                "pie_texto": "Pie oficial",
                "limpiar_logo_izq": "1",
            },
        )
        self.assertEqual(r_save_plantel.status_code, 302)
        plantel.refresh_from_db()
        self.assertEqual(plantel.sueldo, Decimal("500.00"))
        self.assertFalse(plantel.logo_izq)

    def test_endurecimiento_constancias_correo_servicios_respaldos_seguridad_y_recuperacion(self):
        from datetime import date
        import time as _time
        from django.contrib.auth.models import Group, User
        from django.core.cache import cache
        from hospital.forms.constancias import BuscarConstanciaPublicaForm
        from hospital.models import ClientSettings, ConfiguracionPlantel, Expediente, PerfilSeguridadUsuario, RegistroSeguridad, Trabajador
        from hospital.nucleo.cifrado import encrypt_value
        from hospital.views.seguridad.exportacion import _sanitizar_celda_excel

        with self.assertNumQueries(0):
            BuscarConstanciaPublicaForm()

        ConfiguracionPlantel.objects.create(
            nombre_plantel="ASIC Prueba",
            direccion="Av. Bolivar",
            municipio="Infante",
            parroquia="Valle de la Pascua",
            rif="G-20001234-5",
            director_nombre="Dra. Ana",
            director_cargo="Directora",
            director_cedula="12345678",
            talento_nombre="Lcdo. Luis",
            talento_cargo="Talento",
            talento_cedula="15678901",
        )
        t_egresado = Trabajador(
            sexo="M",
            fecha_nacimiento=date(1988, 4, 10),
            edad=38,
            fecha_ingreso=date(2015, 1, 1),
            años_servicio=10,
            estatus="egresado",
        )
        t_egresado.nombres = "Pedro"
        t_egresado.apellidos = "Egresado"
        t_egresado.cedula = "19112233"
        t_egresado.save()

        self.client.logout()
        r_egr = self.client.get(reverse("publico_trabajo"), {"cedula": "19112233"})
        self.assertEqual(r_egr.status_code, 200)
        self.assertIsNone(r_egr.context["trabajador"])

        r_sello = self.client.get("/media/sellos/sello_institucional.png")
        self.assertEqual(r_sello.status_code, 302)
        self.assertIn(reverse("adminlogin"), r_sello["Location"])

        self.client.force_login(self.user)
        ClientSettings.objects.create(
            user=self.user,
            smtp_email="sistema@cdi.gob.ve",
            smtp_password_encrypted=encrypt_value("clave_app_smtp"),
        )
        t_act = Trabajador(
            sexo="F",
            fecha_nacimiento=date(1994, 5, 1),
            edad=32,
            fecha_ingreso=date(2020, 1, 1),
            años_servicio=6,
            estatus="activo",
        )
        t_act.nombres = "Maria"
        t_act.apellidos = "Activa"
        t_act.cedula = "23445566"
        t_act.save()
        exp = Expediente.objects.create(trabajador=t_act, categoria="categoria_personalizada")
        r_crlf = self.client.post(
            reverse("gmail_trabajador"),
            {
                "destinatario": "victima@cdi.gob.ve\r\nBcc: atacante@evil.com",
                "asunto": "Prueba",
                "mensaje": "Cuerpo",
                "expediente_id_adjunto": str(exp.id),
            },
        )
        self.assertEqual(r_crlf.status_code, 200)
        self.assertIsNotNone(r_crlf.context["expediente_precargado"])

        r_ssrf = self.client.post(
            reverse("edit_client_settings"),
            {"seccion": "ia", "endpoint": "http://169.254.169.254/latest/meta-data/", "ia_model": "x"},
        )
        self.assertEqual(r_ssrf.status_code, 200)
        self.assertTrue(r_ssrf.context["form_ia"].errors.get("endpoint"))

        u_sin_rol = User.objects.create_user(username="usuario_comun_verif", password="Password#123")
        self.client.force_login(u_sin_rol)
        self.assertRedirects(
            self.client.get(reverse("verificar_configuracion", args=["ia_preguntas"])),
            reverse("no_autorizado"),
            fetch_redirect_response=False,
        )

        self.client.force_login(self.user)
        cache.delete("system_backup_lock")
        fake_big = SimpleUploadedFile("enorme.zip", b"x")
        fake_big.size = 501 * 1024 * 1024
        from django.test import RequestFactory
        from hospital.views.respaldos.local import backup_restore_view
        rf = RequestFactory()
        req = rf.post(reverse("backup_restore"))
        req._dont_enforce_csrf_checks = True
        req.user = self.user
        req.FILES["backup_file"] = fake_big
        r_big = backup_restore_view(req)
        self.assertEqual(r_big.status_code, 400)
        self.assertIsNone(cache.get("system_backup_lock"))

        r_bad_json = self.client.post(
            reverse("subir_json_drive"),
            {"file": SimpleUploadedFile("falso.json", b'{"hola": 1}', content_type="application/json")},
        )
        self.assertEqual(r_bad_json.status_code, 302)

        r_open_redir = self.client.get(reverse("pasarela_nube"), HTTP_REFERER="https://evil.example.com/phish")
        self.assertEqual(r_open_redir.status_code, 302)
        self.assertNotIn("evil.example.com", r_open_redir["Location"])

        self.assertEqual(_sanitizar_celda_excel("=CMD|' /C calc'!A0"), "'=CMD|' /C calc'!A0")
        self.assertEqual(_sanitizar_celda_excel("Normal"), "Normal")
        r_xls = self.client.get(reverse("exportar_auditoria_excel"))
        self.assertEqual(r_xls.status_code, 200)
        self.assertTrue(RegistroSeguridad.objects.filter(accion="AUDITORIA_EXPORTADA").exists())

        cache.set("sec_fails_llave_10.0.0.55", 5, timeout=300)
        r_unblock = self.client.post(reverse("desbloquear_ip_ajax"), {"ip": "10.0.0.55"})
        self.assertEqual(r_unblock.status_code, 200)
        self.assertIsNone(cache.get("sec_fails_llave_10.0.0.55"))

        self.client.logout()
        u_susp = User.objects.create_user(username="sup_suspendido", password="OldPassword#1", is_active=False)
        PerfilSeguridadUsuario.objects.create(user=u_susp, pregunta_1="P1", pregunta_2="P2")
        s = self.client.session
        s["recovery_authorized_user_id"] = u_susp.id
        s["recovery_authorized_exp"] = _time.time() - 5
        s.save()
        r_exp = self.client.get(reverse("establecer_nueva_clave"))
        self.assertRedirects(r_exp, reverse("adminlogin"), fetch_redirect_response=False)

    def test_paridad_pantallas_moviles_y_notificaciones_bell_pulse(self):
        from hospital.models import Notificacion
        from hospital.servicios.notificaciones.resumen import invalidar_resumen_de_notificaciones

        ua_movil = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Mobile Safari/537.36"
        Notificacion.objects.create(titulo="Aviso Movil", mensaje="Onda roja", tipo="backup", leido=False)
        invalidar_resumen_de_notificaciones()

        rutas_moviles = [
            "admin-dashboard",
            "supremo",
            "personalizacion",
            "admin_sistema",
            "panel_supervisores",
            "cambiar_contraseña",
            "configuracion_plantel",
            "listar_trabajadores",
            "listar_egresados",
            "listar_suspendidos",
            "jubilado_trabajador",
            "fallecido_trabajador",
            "trabajadores_reposos",
            "incapacitados_trabajador",
            "buscar_trabajador",
            "libreta_contactos_mobile",
            "dashboard_reportes",
            "biblioteca",
            "planillas_completas",
            "notificaciones",
            "admin_noticias",
            "monitor_seguridad",
        ]
        for nombre in rutas_moviles:
            r = self.client.get(reverse(nombre), HTTP_USER_AGENT=ua_movil)
            self.assertEqual(r.status_code, 200, f"Falló vista móvil: {nombre}")

        for nombre_restringido in ("monitor_respaldos", "backup_restore"):
            r_res = self.client.get(reverse(nombre_restringido), HTTP_USER_AGENT=ua_movil)
            self.assertEqual(r_res.status_code, 403, f"Debía bloquearse en móvil: {nombre_restringido}")

        html_supremo = self.client.get(reverse("supremo"), HTTP_USER_AGENT=ua_movil).content.decode("utf-8")
        self.assertIn("notif-bell-pulse", html_supremo)
        self.assertIn(reverse("verificar_configuracion", args=["gmail_trabajador"]), html_supremo)
        self.assertNotIn(reverse("monitor_respaldos"), html_supremo)
        self.assertNotIn(reverse("backup_restore"), html_supremo)
        self.assertIn(reverse("panel_supervisores"), html_supremo)
        self.assertIn('data-target="#warningModal"', html_supremo)
