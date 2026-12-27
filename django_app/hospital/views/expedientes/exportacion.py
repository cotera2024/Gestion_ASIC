import base64
import csv
import io
import logging
import mimetypes
import os
import tempfile
import zipfile

from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.template.loader import get_template
from django.template.response import TemplateResponse as render
from django.utils import timezone
from django.utils.text import slugify

from hospital.models import ConfiguracionPlantel, Expediente, Trabajador
from hospital.servicios.expedientes.datos import _extraer_datos_unificados
from hospital.servicios.planillas.respuestas import sanitizar_formula_excel
from hospital.servicios.seguridad.bloqueos import registrar_acceso_expedientes_anomalo
from hospital.nucleo.pdf_concurrencia import generar_pdf_controlado

logger = logging.getLogger(__name__)
MAX_PAGINAS_PDF_ANEXAS = 40


def _nombre_archivo_seguro(texto, respaldo="documento"):
    limpio = slugify(str(texto or "")).replace("-", "_")
    return (limpio or respaldo)[:60]


def _convertir_archivo_a_base64(file_obj_or_path, solo_para_pdf=True):
    if not file_obj_or_path:
        return ""
    try:
        if hasattr(file_obj_or_path, "path") and os.path.exists(file_obj_or_path.path):
            file_path = file_obj_or_path.path
        elif isinstance(file_obj_or_path, str) and os.path.exists(file_obj_or_path):
            file_path = file_obj_or_path
        else:
            return ""

        ext = os.path.splitext(file_path)[1].lower()
        mime, _ = mimetypes.guess_type(file_path)
        if not mime and ext in (".avif", ".webp", ".jpg", ".jpeg", ".png", ".gif", ".bmp"):
            mime = f"image/{ext.lstrip('.')}"
        if not mime or not mime.startswith("image/"):
            return ""

        necesita_transcodificar = solo_para_pdf and ext not in (".jpg", ".jpeg", ".png")
        if necesita_transcodificar:
            try:
                from PIL import Image, ImageOps
                with Image.open(file_path) as im:
                    im = ImageOps.exif_transpose(im)
                    tiene_alfa = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
                    buf = io.BytesIO()
                    if tiene_alfa:
                        im.convert("RGBA").save(buf, format="PNG")
                        out_mime = "image/png"
                    else:
                        im.convert("RGB").save(buf, format="JPEG", quality=88)
                        out_mime = "image/jpeg"
                    encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
                    return f"data:{out_mime};base64,{encoded}"
            except Exception:
                logger.warning("No se pudo transcodificar imagen %s para PDF; intentando lectura directa.", file_path)

        with open(file_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{encoded}"
    except Exception:
        return ""


def _fusionar_pdfs_adjuntos(pdf_base_bytes, rutas_pdf, max_paginas=MAX_PAGINAS_PDF_ANEXAS):
    rutas_validas = [r for r in (rutas_pdf or []) if r and os.path.exists(r)]
    if not pdf_base_bytes or not rutas_validas:
        return pdf_base_bytes
    try:
        import fitz
        doc_final = fitz.open(stream=pdf_base_bytes, filetype="pdf")
        paginas_agregadas = 0
        for ruta in rutas_validas:
            if paginas_agregadas >= max_paginas:
                break
            try:
                with fitz.open(ruta) as adj:
                    if adj.is_encrypted:
                        continue
                    restantes = max_paginas - paginas_agregadas
                    fin = min(len(adj), restantes) - 1
                    if fin >= 0:
                        doc_final.insert_pdf(adj, from_page=0, to_page=fin)
                        paginas_agregadas += fin + 1
            except Exception:
                logger.warning("Omitiendo soporte PDF no fusionable: %s", ruta)
        out = doc_final.tobytes()
        doc_final.close()
        return out
    except Exception:
        logger.warning("PyMuPDF no pudo fusionar anexos PDF; devolviendo PDF base.")
        return pdf_base_bytes


def generar_pdf_expediente_individual_bytes(exp):
    trabajador = exp.trabajador
    data = _extraer_datos_unificados(exp, trabajador)
    plantel = ConfiguracionPlantel.objects.first()

    logo_izq_b64 = _convertir_archivo_a_base64(plantel.logo_izq) if plantel and plantel.logo_izq else ""
    logo_centro_b64 = _convertir_archivo_a_base64(plantel.logo_centro) if plantel and plantel.logo_centro else ""
    logo_der_b64 = _convertir_archivo_a_base64(plantel.logo_der) if plantel and plantel.logo_der else ""
    sello_b64 = _convertir_archivo_a_base64(plantel.sello) if plantel and plantel.sello else ""

    imagenes_b64 = []
    for img in data["archivos_imagenes"]:
        b64 = _convertir_archivo_a_base64(img.get("file_obj"))
        if b64:
            imagenes_b64.append({"b64": b64, "label": img["label"]})

    rutas_pdf_anexos = [
        doc["file_obj"].path
        for doc in data["archivos_documentos"]
        if doc.get("es_pdf") and doc.get("file_obj") and hasattr(doc["file_obj"], "path")
    ]

    context = {
        "item": data,
        "trabajador": trabajador,
        "plantel": plantel,
        "config": plantel,
        "logo_izq_b64": logo_izq_b64,
        "logo_centro_b64": logo_centro_b64,
        "logo_der_b64": logo_der_b64,
        "sello_b64": sello_b64,
        "imagenes_b64": imagenes_b64,
        "fecha_emision": timezone.now(),
    }

    html = get_template("pc/expedientes/pdf_expediente_individual.html").render(context)
    buf = io.BytesIO()
    pisa_status = generar_pdf_controlado(html, dest=buf)
    if pisa_status.err:
        return None, ""

    pdf_final = _fusionar_pdfs_adjuntos(buf.getvalue(), rutas_pdf_anexos)
    nombre_limpio = _nombre_archivo_seguro(data["titulo_principal"], "expediente")
    filename = f"Ficha_Formal_{trabajador.cedula}_{nombre_limpio}.pdf"
    return pdf_final, filename


def exportar_expediente_individual(request, expediente_id, formato):
    registrar_acceso_expedientes_anomalo(request)
    exp = get_object_or_404(
        Expediente.objects.select_related("trabajador").prefetch_related("archivos_adicionales"),
        pk=expediente_id
    )
    trabajador = exp.trabajador
    data = _extraer_datos_unificados(exp, trabajador)
    plantel = ConfiguracionPlantel.objects.first()

    logo_izq_b64 = _convertir_archivo_a_base64(plantel.logo_izq) if plantel and plantel.logo_izq else ""
    logo_centro_b64 = _convertir_archivo_a_base64(plantel.logo_centro) if plantel and plantel.logo_centro else ""
    logo_der_b64 = _convertir_archivo_a_base64(plantel.logo_der) if plantel and plantel.logo_der else ""
    sello_b64 = _convertir_archivo_a_base64(plantel.sello) if plantel and plantel.sello else ""

    formato = (formato or "pdf").lower().strip()

    if formato == "imprimir":
        return render(
            request,
            "pc/expedientes/imprimir_expediente.html",
            {
                "item": data,
                "trabajador": trabajador,
                "plantel": plantel,
                "config": plantel,
                "logo_izq_b64": logo_izq_b64,
                "logo_centro_b64": logo_centro_b64,
                "logo_der_b64": logo_der_b64,
                "sello_b64": sello_b64,
                "fecha_emision": timezone.now(),
            }
        )

    elif formato == "zip":
        temp_zip = tempfile.NamedTemporaryFile(suffix=".zip")
        nombre_limpio = _nombre_archivo_seguro(data["titulo_principal"], "expediente")
        zip_filename = f"Expediente_{trabajador.cedula}_{nombre_limpio}.zip"

        with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            lineas = [
                "INFORMACION DEL REGISTRO",
                "-" * 60,
                f"Documento:           {data['titulo_principal']}",
                f"Categoria:           {data['categoria_secundaria']}",
                f"Identificador:       {data['identificador_clave'] or 'N/A'}",
                f"Fecha_Registro:      {exp.fecha_subida.strftime('%d/%m/%Y %I:%M %p')}",
                f"Observacion:         {exp.anotacion or 'Sin anotacion'}",
                "",
                "DATOS DEL TRABAJADOR:",
                f"Nombres:             {trabajador.nombres}",
                f"Apellidos:           {trabajador.apellidos}",
                f"Cedula:              {trabajador.cedula}",
                f"Cargo:               {trabajador.cargo or 'N/A'}",
                f"Dependencia:         {trabajador.dependencia or 'N/A'}",
                f"Estatus:             {trabajador.estatus or 'N/A'}",
                f"Telefono:            {trabajador.telefono or 'N/A'}",
                f"Correo:              {trabajador.correo or 'N/A'}",
                f"Direccion:           {trabajador.direccion or 'N/A'}",
                "",
                "METADATOS ESPECIFICOS:",
            ]
            for m in data["metadatos_limpios"]:
                lineas.append(f"{m['label']}: {m['valor']}")
            lineas.extend([
                "",
                "ARCHIVOS INCLUIDOS:",
                f"- Imagenes/ ({len(data['archivos_imagenes'])} fotos originales)",
                f"- Archivos/ ({len(data['archivos_documentos'])} documentos anexos)",
            ])
            zf.writestr("INFORMACION_REGISTRO.txt", "\n".join(lineas))

            nombres_img_usados = set()
            for idx, img in enumerate(data["archivos_imagenes"], 1):
                f_obj = img.get("file_obj")
                if f_obj and hasattr(f_obj, "path") and os.path.exists(f_obj.path):
                    orig_name = os.path.basename(f_obj.path)
                    target_name = orig_name
                    if target_name in nombres_img_usados:
                        target_name = f"{idx}_{orig_name}"
                    nombres_img_usados.add(target_name)
                    zf.write(f_obj.path, arcname=f"Imagenes/{target_name}")

            nombres_doc_usados = set()
            for idx, doc in enumerate(data["archivos_documentos"], 1):
                f_obj = doc.get("file_obj")
                if f_obj and hasattr(f_obj, "path") and os.path.exists(f_obj.path):
                    orig_name = os.path.basename(f_obj.path)
                    target_name = orig_name
                    if target_name in nombres_doc_usados:
                        target_name = f"{idx}_{orig_name}"
                    nombres_doc_usados.add(target_name)
                    zf.write(f_obj.path, arcname=f"Archivos/{target_name}")

        temp_zip.seek(0)
        return FileResponse(temp_zip, as_attachment=True, filename=zip_filename, content_type="application/zip")

    else:
        pdf_bytes, filename = generar_pdf_expediente_individual_bytes(exp)
        if not pdf_bytes:
            return HttpResponse("Ocurrió un error al compilar el documento PDF del expediente.", status=500)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


def exportar_expediente_completo(request, trabajador_id, formato):
    registrar_acceso_expedientes_anomalo(request)
    trabajador = get_object_or_404(Trabajador, pk=trabajador_id)
    plantel = ConfiguracionPlantel.objects.first()
    qs_expedientes = (
        Expediente.objects.filter(trabajador=trabajador)
        .select_related(
            "identidad", "carnet_patria", "militar", "residencia", "banco",
            "legal_profesional", "administrativo", "seguridad_social", "salud",
            "bioseguridad", "declaracion_patrimonio",
            "dotacion_social", "personalizado"
        )
        .prefetch_related(
            "archivos_adicionales", "academica", "capacitacion",
            "experiencia", "cargas_familiares"
        )
        .order_by("categoria", "-fecha_subida")
    )

    items = []
    total_archivos_general = 0
    for exp in qs_expedientes:
        d = _extraer_datos_unificados(exp, trabajador)
        total_archivos_general += d["total_archivos"]
        items.append(d)

    formato = (formato or "pdf").lower().strip()

    if formato == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
        response["Content-Disposition"] = f'attachment; filename="Matriz_Recaudos_{trabajador.cedula}.csv"'

        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow([
            "Categoría",
            "Documento / Título",
            "Identificador / Nº",
            "Fecha Registro",
            "Vencimiento",
            "Total Soportes Digitales",
            "Tiene Observación",
            "Detalle de Observación",
        ])

        for it in items:
            exp = it["expediente"]
            meta_dict = {m["label"].strip().lower(): str(m["valor"]).strip() for m in it["metadatos_limpios"]}
            venc = meta_dict.get("fecha de vencimiento", meta_dict.get("vencimiento", "N/A"))
            writer.writerow([
                sanitizar_formula_excel(it["categoria_secundaria"]),
                sanitizar_formula_excel(it["titulo_principal"]),
                sanitizar_formula_excel(it["identificador_clave"] or "N/A"),
                exp.fecha_subida.strftime("%d/%m/%Y"),
                sanitizar_formula_excel(venc),
                it["total_archivos"],
                "Sí" if exp.anotacion else "No",
                sanitizar_formula_excel(exp.anotacion or ""),
            ])
        return response

    elif formato == "zip":
        temp_zip = tempfile.NamedTemporaryFile(suffix=".zip")
        zip_filename = f"Expediente_Digital_{trabajador.cedula}_{timezone.now().strftime('%Y%m%d')}.zip"

        with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            resumen = [
                "INFORMACION DEL TRABAJADOR",
                "-" * 60,
                f"Nombres:             {trabajador.nombres}",
                f"Apellidos:           {trabajador.apellidos}",
                f"Cedula:              {trabajador.cedula}",
                f"Codigo:              {trabajador.codigo or 'N/A'}",
                f"Fecha_Nacimiento:    {trabajador.fecha_nacimiento.strftime('%d/%m/%Y') if trabajador.fecha_nacimiento else 'N/A'} ({trabajador.edad} años)",
                f"Sexo:                {'Masculino' if trabajador.sexo == 'M' else 'Femenino'}",
                f"Telefono:            {trabajador.telefono or 'N/A'}",
                f"Correo:              {trabajador.correo or 'N/A'}",
                f"Direccion:           {trabajador.direccion or 'N/A'}",
                f"Cargo:               {trabajador.cargo or 'N/A'}",
                f"Funciones:           {trabajador.funciones or 'N/A'}",
                f"Grado_Instruccion:   {trabajador.grado_instruccion or 'N/A'}",
                f"Dependencia:         {trabajador.dependencia or 'N/A'}",
                f"Ubicacion_Fisica:    {trabajador.ubicacion_fisica or 'N/A'}",
                f"Tipo_Personal:       {trabajador.tipo_personal.title() if trabajador.tipo_personal else 'N/A'}",
                f"Estatus:             {trabajador.estatus.title() if trabajador.estatus else 'N/A'}",
                f"Fecha_Ingreso:       {trabajador.fecha_ingreso.strftime('%d/%m/%Y') if trabajador.fecha_ingreso else 'N/A'}",
                f"Anos_Servicio:       {getattr(trabajador, 'años_servicio', 0) or 0} años",
                f"Centro_Votacion:     {trabajador.centro_votacion or 'N/A'}",
                f"Total_Expedientes:   {len(items)}",
                f"Total_Soportes:      {total_archivos_general}",
                "",
                "LISTADO DE DOCUMENTOS Y RECAUDOS:",
                "-" * 60,
            ]
            for idx, it in enumerate(items, 1):
                resumen.append(f"{idx}. [{it['categoria_secundaria']}] {it['titulo_principal']} - {it['identificador_clave'] or 'Sin ID'}")
            zf.writestr("INFORMACION_TRABAJADOR.txt", "\n".join(resumen))

            csv_buf = io.StringIO()
            csv_writer = csv.writer(csv_buf)
            csv_writer.writerow(["Categoria", "Titulo", "Identificador", "Fecha_Registro", "Total_Soportes"])
            for it in items:
                csv_writer.writerow([
                    sanitizar_formula_excel(it["categoria_secundaria"]),
                    sanitizar_formula_excel(it["titulo_principal"]),
                    sanitizar_formula_excel(it["identificador_clave"] or "N/A"),
                    it["expediente"].fecha_subida.strftime("%d/%m/%Y"),
                    it["total_archivos"],
                ])
            zf.writestr("MATRIZ_EXPEDIENTES.csv", "\ufeff" + csv_buf.getvalue())

            carpetas_map = {
                "documentos_identidad": "01_Identidad",
                "carnet_patria": "02_Patria_Militar",
                "situacion_militar": "02_Patria_Militar",
                "residencia": "03_Residencia",
                "datos_bancarios": "04_Bancos_Nomina",
                "info_academica": "05_Formacion_Academica",
                "capacitacion": "05_Formacion_Academica",
                "estatus_legal": "06_Colegiatura_Legal",
                "experiencia": "07_Experiencia_Laboral",
                "datos_administrativos": "08_Administrativo",
                "seguridad_social": "09_Seguridad_Social",
                "salud_perfil": "10_Salud_Ocupacional",
                "bioseguridad": "10_Bioseguridad_Salud",
                "declaracion_patrimonio": "11_Declaracion_Patrimonio_CGR",
                "carga_familiar": "12_Carga_Familiar",
                "social_uniforme": "13_Dotacion",
                "categoria_personalizada": "14_Personalizados",
            }

            nombres_usados = set()
            for it in items:
                cat_key = it["expediente"].categoria
                folder = carpetas_map.get(cat_key, "15_Otros_Documentos")
                todos_archs = it["archivos_imagenes"] + it["archivos_documentos"]
                for a_idx, arch in enumerate(todos_archs, 1):
                    f_obj = arch.get("file_obj")
                    if f_obj and hasattr(f_obj, "path") and os.path.exists(f_obj.path):
                        bname = os.path.basename(f_obj.path)
                        zip_path = f"{folder}/{it['expediente'].id}_{bname}"
                        if zip_path in nombres_usados:
                            zip_path = f"{folder}/{it['expediente'].id}_{a_idx}_{bname}"
                        nombres_usados.add(zip_path)
                        zf.write(f_obj.path, arcname=zip_path)

        temp_zip.seek(0)
        return FileResponse(temp_zip, as_attachment=True, filename=zip_filename, content_type="application/zip")

    else:
        rutas_pdf_anexos = []
        for it in items:
            imgs_b64 = []
            for img in it["archivos_imagenes"]:
                f_obj = img.get("file_obj")
                b64 = _convertir_archivo_a_base64(f_obj)
                if b64:
                    imgs_b64.append({
                        "b64": b64,
                        "label": img["label"]
                    })
            it["imagenes_b64"] = imgs_b64
            filas = []
            for i in range(0, len(imgs_b64), 2):
                filas.append(imgs_b64[i:i+2])
            it["filas_imagenes"] = filas
            for doc in it["archivos_documentos"]:
                if doc.get("es_pdf") and doc.get("file_obj") and hasattr(doc["file_obj"], "path"):
                    rutas_pdf_anexos.append(doc["file_obj"].path)

        logo_izq_b64 = _convertir_archivo_a_base64(plantel.logo_izq) if plantel and plantel.logo_izq else ""
        logo_centro_b64 = _convertir_archivo_a_base64(plantel.logo_centro) if plantel and plantel.logo_centro else ""
        logo_der_b64 = _convertir_archivo_a_base64(plantel.logo_der) if plantel and plantel.logo_der else ""
        sello_b64 = _convertir_archivo_a_base64(plantel.sello) if plantel and plantel.sello else ""

        context = {
            "trabajador": trabajador,
            "plantel": plantel,
            "config": plantel,
            "logo_izq_b64": logo_izq_b64,
            "logo_centro_b64": logo_centro_b64,
            "logo_der_b64": logo_der_b64,
            "sello_b64": sello_b64,
            "items": items,
            "total_expedientes": len(items),
            "total_archivos": total_archivos_general,
            "fecha_emision": timezone.now(),
        }

        template = get_template("pc/expedientes/pdf_dossier_completo.html")
        html = template.render(context)
        buf = io.BytesIO()
        pisa_status = generar_pdf_controlado(html, dest=buf)
        if pisa_status.err:
            return HttpResponse("Ocurrió un error al generar el Dossier Digital Unificado en PDF.", status=500)
        pdf_final = _fusionar_pdfs_adjuntos(buf.getvalue(), rutas_pdf_anexos)
        response = HttpResponse(pdf_final, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="Dossier_Completo_{trabajador.cedula}.pdf"'
        return response
