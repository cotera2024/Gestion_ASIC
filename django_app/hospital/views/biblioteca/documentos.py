from urllib.parse import unquote, urlparse
import io
import logging
import os
import time
import zipfile

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.utils.html import escape
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from hospital.forms.base import MAX_CONTENIDO_ENRIQUECIDO
from hospital.forms.biblioteca import DocumentoForm
from hospital.models import CategoriaDocumento, Documento
from hospital.nucleo.reglas import entero_o_none
from hospital.servicios.biblioteca.importador import extraer_contenido_archivo
from hospital.servicios.biblioteca.sanitizador import sanitizar_html_documento
from hospital.views.biblioteca.carpetas import servicio_carpetas_biblioteca
from hospital.validacion_archivos import validar_contenido_archivo


from hospital.nucleo.compresion_pdf import optimizar_pdf_sin_perdida
from hospital.nucleo.pdf_concurrencia import generar_pdf_controlado

logger = logging.getLogger(__name__)

EXTENSIONES_IMPORTACION_PERMITIDAS = {".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".webp"}
EXTENSIONES_PELIGROSAS = {
    "exe", "bat", "cmd", "sh", "bin", "elf", "php", "py", "pl", "cgi", "jar", "war", "ear",
    "msi", "com", "scr", "vbs", "vbe", "js", "jse", "wsf", "wsh", "ps1", "psm1", "phtml",
    "php3", "php4", "php5", "pht", "dll", "so", "dylib", "htaccess", "config"
}
TAMANO_MAXIMO_IMPORTAR_BYTES = 25 * 1024 * 1024


def validar_archivo_importacion(archivo):
    if not archivo:
        raise ValidationError("Debe seleccionar un archivo para importar.")

    nombre_original = getattr(archivo, "name", "") or ""
    nombre_limpio = os.path.basename(nombre_original).strip()

    if any(c in nombre_original for c in ("\x00", "/", "\\")) or ".." in nombre_original:
        raise ValidationError("El nombre del archivo contiene caracteres o rutas sospechosas.")

    tamano = getattr(archivo, "size", 0)
    if tamano <= 0:
        raise ValidationError("El archivo seleccionado está vacío (0 bytes).")
    if tamano > TAMANO_MAXIMO_IMPORTAR_BYTES:
        raise ValidationError("El archivo supera el límite de 25 MB permitido.")

    partes = nombre_limpio.lower().split(".")
    if len(partes) < 2:
        raise ValidationError("El archivo debe tener una extensión reconocible (.pdf, .docx, .txt, etc.).")

    ext_final = f".{partes[-1]}"
    if ext_final == ".doc":
        raise ValidationError(
            "El formato Word antiguo (.doc) no es compatible para importación editable; guárdelo como .docx o .pdf."
        )
    if ext_final not in EXTENSIONES_IMPORTACION_PERMITIDAS:
        raise ValidationError(
            f"La extensión «{ext_final}» no está permitida. Formatos admitidos: PDF, DOCX, TXT e imágenes."
        )

    for parte in partes[:-1]:
        if parte in EXTENSIONES_PELIGROSAS:
            raise ValidationError("Nombre de archivo sospechoso con doble extensión de script o ejecutable bloqueada.")

    validar_contenido_archivo(archivo, "El archivo importado")

    if ext_final in (".pdf", ".docx"):
        try:
            archivo.seek(0)
            cabecera_bytes = archivo.read()
            archivo.seek(0)

            if ext_final == ".pdf":
                import fitz
                try:
                    with fitz.open(stream=cabecera_bytes, filetype="pdf") as doc_pdf:
                        if getattr(doc_pdf, "is_encrypted", False):
                            raise ValidationError("El archivo PDF está protegido con contraseña. Debe desprotegerlo antes de importarlo.")
                except ValidationError:
                    raise
                except Exception:
                    raise ValidationError("El archivo PDF no tiene un formato válido o se encuentra dañado.")

            elif ext_final == ".docx":
                try:
                    with zipfile.ZipFile(io.BytesIO(cabecera_bytes)) as zf:
                        total_descomprimido = sum(info.file_size for info in zf.infolist())
                        if total_descomprimido > 50 * 1024 * 1024:
                            raise ValidationError("El archivo DOCX expandido supera el límite de seguridad permitido (50 MB).")
                        nombres = zf.namelist()
                        if "word/document.xml" not in nombres and "[Content_Types].xml" not in nombres:
                            raise ValidationError("El archivo DOCX no cuenta con una estructura Word válida.")
                except ValidationError:
                    raise
                except Exception:
                    raise ValidationError("El archivo DOCX está dañado o corrupto.")
        except ValidationError:
            raise
        except Exception:
            logger.exception("Error comprobando archivo importado en biblioteca")
            raise ValidationError("No se pudo verificar la integridad del archivo seleccionado.")
        finally:
            try:
                archivo.seek(0)
            except Exception:
                pass


def _ruta_recurso_pdf(uri, rel):
    for prefijo, raiz in ((settings.MEDIA_URL, settings.MEDIA_ROOT), (settings.STATIC_URL, settings.STATIC_DIR)):
        ruta = urlparse(uri).path
        if ruta.startswith(prefijo):
            base = os.path.realpath(raiz)
            destino = os.path.realpath(os.path.join(base, unquote(ruta[len(prefijo):])))
            if destino.startswith(base + os.sep) and os.path.isfile(destino):
                return destino
    return ""


def _generar_pdf_bytes_desde_html(titulo, contenido_html):
    html_string = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>{escape(titulo)}</title>
        <style>
            @page {{
                size: letter;
                margin: 1.5cm 1.5cm 1.5cm 1.5cm;
                @frame pie {{
                    -pdf-frame-content: pie_pagina;
                    bottom: 0.5cm;
                    right: 1.5cm;
                    width: 3cm;
                    height: 0.8cm;
                }}
            }}
            body {{ font-family: Times-Roman, serif; font-size: 11pt; line-height: 1.2; text-align: justify; }}
            p, li, blockquote {{ margin-top: 0; margin-bottom: 10px; }}
            h1.doc-title {{ text-align: center; margin-bottom: 20px; text-transform: uppercase; font-size: 14pt; border-bottom: 1px solid #000; padding-bottom: 5px; }}
            table {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
            td, th {{ padding: 3px; }}
            #pie_pagina {{ text-align: right; font-size: 8pt; color: #999; }}
        </style>
    </head>
    <body>
        <div id="pie_pagina">Pág <pdf:pagenumber></div>
        <h1 class="doc-title">{escape(titulo)}</h1>
        <div class="contenido-editor">
            {contenido_html}
        </div>
    </body>
    </html>
    """
    salida = io.BytesIO()
    estado = generar_pdf_controlado(html_string, dest=salida, encoding="utf-8", link_callback=_ruta_recurso_pdf)
    if estado.err:
        return None
    return salida.getvalue()


def biblioteca_digital(request):
    todas_carpetas = CategoriaDocumento.objects.filter(activa=True).order_by("nombre")
    documentos = (
        Documento.objects.filter(en_papelera=False)
        .select_related("categoria", "autor")
        .defer("contenido")
        .order_by("-fecha_creacion")
    )
    context = {
        "carpetas": todas_carpetas,
        "documentos": documentos,
        "papelera_docs": Documento.objects.filter(en_papelera=True).select_related("categoria").defer("contenido"),
        "papelera_carpetas": CategoriaDocumento.objects.filter(en_papelera=True),
        "gestor_estado_inicial": servicio_carpetas_biblioteca.construir_estado(),
    }
    return render(request, "pc/biblioteca/biblioteca.html", context)


def api_obtener_contenido(request, pk):
    import hashlib
    from hospital.cache.etag import construir_etag, respuesta_json_etag

    doc = get_object_or_404(Documento.objects.select_related("autor"), pk=pk, en_papelera=False)
    firma_src = f"{doc.id}|{doc.titulo}|{doc.contenido or ''}|{doc.archivo_adjunto.name if doc.archivo_adjunto else ''}|{doc.es_editable}"
    huella = hashlib.sha256(firma_src.encode("utf-8")).hexdigest()[:16]
    etag = construir_etag("doc-cont", doc.id, huella)

    def _producir():
        return {
            "status": "ok",
            "id": doc.id,
            "titulo": doc.titulo,
            "contenido": doc.contenido,
            "autor": doc.autor.username if doc.autor else "Sistema",
            "fecha": doc.fecha_creacion.strftime("%d/%m/%Y"),
            "adjunto_url": doc.archivo_adjunto.url if doc.archivo_adjunto else None,
            "adjunto_nombre": doc.archivo_adjunto.name.split("/")[-1] if doc.archivo_adjunto else None,
            "es_editable": doc.es_editable,
        }

    return respuesta_json_etag(request, etag, _producir)


def upload_image(request):
    if request.method == "POST":
        file_obj = request.FILES.get("file")
        if not file_obj:
            return JsonResponse({"error": "No se recibió ninguna imagen."}, status=400)
        if file_obj.size > 10 * 1024 * 1024:
            return JsonResponse({"error": "La imagen supera el límite máximo de 10 MB."}, status=400)

        from django.utils.text import get_valid_filename
        nombre_seguro = get_valid_filename(os.path.basename(file_obj.name or ""))
        base_name, ext = os.path.splitext(nombre_seguro)
        ext = ext.lower()
        if ext not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif"}:
            return JsonResponse({"error": "Formato no soportado"}, status=400)
        try:
            validar_contenido_archivo(file_obj, "La imagen")
        except ValidationError as e:
            return JsonResponse({"error": e.messages[0]}, status=400)

        base_name = base_name or "imagen"
        file_path = os.path.join("uploads", f"{base_name}{ext}")
        if default_storage.exists(file_path):
            file_path = os.path.join("uploads", f"{base_name}_{os.urandom(4).hex()}{ext}")
        saved_name = default_storage.save(file_path, file_obj)
        file_url = default_storage.url(saved_name)
        return JsonResponse({"location": file_url})
    return JsonResponse({"error": "Bad Request"}, status=400)


def crear_documento(request):
    if request.method == "POST":
        form = DocumentoForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.autor = request.user
            formato_guardado = (request.POST.get("formato_guardado") or "editable").strip().lower()
            sellado_exitoso = False

            if formato_guardado == "pdf" and not doc.archivo_adjunto:
                pdf_bytes = _generar_pdf_bytes_desde_html(doc.titulo, doc.contenido)
                if pdf_bytes:
                    nombre_archivo = f"{slugify(doc.titulo) or 'documento'}_{int(time.time())}.pdf"
                    doc.archivo_adjunto.save(nombre_archivo, ContentFile(pdf_bytes), save=False)
                    sellado_exitoso = True

            doc.save()
            if formato_guardado == "pdf" and (sellado_exitoso or not doc.es_editable):
                messages.success(request, f"El documento «{doc.titulo}» fue guardado y sellado en formato PDF.")
            elif formato_guardado == "pdf":
                messages.warning(
                    request,
                    f"El documento «{doc.titulo}» se guardó en formato editable porque no se pudo generar el PDF sellado.",
                )
            else:
                messages.success(request, f"El documento «{doc.titulo}» fue creado en formato editable.")
            return redirect("biblioteca")
    else:
        form = DocumentoForm()
    carpetas = CategoriaDocumento.objects.filter(activa=True, en_papelera=False).order_by("nombre")
    return render(
        request,
        "pc/biblioteca/crear_documento.html",
        {"form": form, "carpetas": carpetas, "titulo_pagina": "Nuevo Documento"},
    )


@require_POST
def importar_documento(request):
    archivo = request.FILES.get("archivo_adjunto")
    titulo = (request.POST.get("titulo") or "").strip()
    categoria_id = entero_o_none(request.POST.get("categoria"))
    es_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"

    try:
        validar_archivo_importacion(archivo)
    except ValidationError as e:
        mensaje_error = e.messages[0] if hasattr(e, "messages") else str(e)
        if es_ajax:
            return JsonResponse({"status": "error", "mensaje": mensaje_error}, status=400)
        messages.error(request, f"Error al importar archivo: {mensaje_error}")
        return redirect("biblioteca")

    if not titulo:
        nombre_base = os.path.splitext(archivo.name)[0]
        titulo = nombre_base.replace("_", " ").replace("-", " ").strip().title()
        if not titulo:
            titulo = "Documento Importado"

    categoria = None
    if categoria_id:
        categoria = CategoriaDocumento.objects.filter(id=categoria_id, activa=True, en_papelera=False).first()

    ext = os.path.splitext(archivo.name)[1].lower()
    es_imagen = ext in {".png", ".jpg", ".jpeg", ".webp"}
    contenido_html = "" if es_imagen else sanitizar_html_documento(extraer_contenido_archivo(archivo, titulo))
    if ext in {".docx", ".txt"} and len(contenido_html) > MAX_CONTENIDO_ENRIQUECIDO:
        mensaje_limite = (
            f"Este documento es demasiado extenso para el editor editable "
            f"({len(contenido_html):,} caracteres; el máximo permitido es {MAX_CONTENIDO_ENRIQUECIDO:,}). "
            f"Guárdalo como PDF e impórtalo en formato PDF sellado (hasta 25 MB)."
        ).replace(",", ".")
        if es_ajax:
            return JsonResponse({"status": "error", "mensaje": mensaje_limite}, status=400)
        messages.error(request, mensaje_limite)
        return redirect("biblioteca")
    archivo_guardar = optimizar_pdf_sin_perdida(archivo) if ext == ".pdf" else archivo

    doc = Documento.objects.create(
        titulo=titulo[:200],
        categoria=categoria,
        archivo_adjunto=archivo_guardar,
        contenido=contenido_html,
        autor=request.user,
    )

    if es_imagen and doc.archivo_adjunto:
        doc.contenido = sanitizar_html_documento(extraer_contenido_archivo(doc.archivo_adjunto, doc.titulo))
        doc.save(update_fields=["contenido"])

    if doc.es_editable:
        messages.success(request, f"El documento «{doc.titulo}» fue importado en formato editable.")
    else:
        messages.success(request, f"El documento «{doc.titulo}» fue importado y sellado como PDF para lectura fiel.")

    if es_ajax:
        return JsonResponse({"status": "ok", "url": "/biblioteca/", "id": doc.id})

    return redirect("biblioteca")


def editar_documento(request, pk):
    doc = get_object_or_404(Documento, pk=pk)

    if not doc.es_editable:
        messages.warning(
            request,
            f"El documento «{doc.titulo}» está sellado en formato PDF y no admite modificaciones en el editor."
        )
        return redirect("biblioteca")

    carpetas = CategoriaDocumento.objects.filter(activa=True, en_papelera=False).order_by("nombre")
    if request.method == "POST":
        form = DocumentoForm(request.POST, request.FILES, instance=doc)
        if form.is_valid():
            doc = form.save(commit=False)
            formato_guardado = (request.POST.get("formato_guardado") or "editable").strip().lower()
            sellado_exitoso = False

            if formato_guardado == "pdf" and not doc.archivo_adjunto:
                pdf_bytes = _generar_pdf_bytes_desde_html(doc.titulo, doc.contenido)
                if pdf_bytes:
                    nombre_archivo = f"{slugify(doc.titulo) or 'documento'}_{int(time.time())}.pdf"
                    doc.archivo_adjunto.save(nombre_archivo, ContentFile(pdf_bytes), save=False)
                    sellado_exitoso = True

            doc.save()
            if formato_guardado == "pdf" and (sellado_exitoso or not doc.es_editable):
                messages.success(request, f"El documento «{doc.titulo}» fue sellado en formato PDF.")
            elif formato_guardado == "pdf":
                messages.warning(
                    request,
                    f"El documento «{doc.titulo}» se actualizó como editable porque no se pudo compilar el PDF sellado.",
                )
            else:
                messages.success(request, "Documento actualizado correctamente.")
            return redirect("biblioteca")
    else:
        form = DocumentoForm(instance=doc)
    return render(
        request,
        "pc/biblioteca/crear_documento.html",
        {"form": form, "carpetas": carpetas, "titulo_pagina": f"Editar: {doc.titulo}"},
    )


def eliminar_documento(request, pk):
    doc = get_object_or_404(Documento, pk=pk)
    if request.method == "POST":
        doc.delete()
        messages.success(request, "Documento eliminado.")
        return redirect("biblioteca")
    return redirect("biblioteca")


def generar_pdf_stream(request, id_documento):
    doc = get_object_or_404(Documento, pk=id_documento, en_papelera=False)
    nombre_descarga = f"{slugify(doc.titulo) or f'doc_{id_documento}'}.pdf"
    if doc.archivo_adjunto and doc.archivo_adjunto.name.lower().endswith(".pdf"):
        try:
            if default_storage.exists(doc.archivo_adjunto.name):
                archivo = doc.archivo_adjunto.open("rb")
                response = FileResponse(archivo, content_type="application/pdf")
                response["Content-Disposition"] = f'inline; filename="{nombre_descarga}"'
                return response
        except Exception:
            logger.exception("Error abriendo PDF adjunto del documento %s", id_documento)

    pdf_bytes = _generar_pdf_bytes_desde_html(doc.titulo, doc.contenido)
    if not pdf_bytes:
        return HttpResponse("No se pudo generar el PDF de este documento.", status=500)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{nombre_descarga}"'
    return response


def descargar_documento_word(request, id_documento):
    from django.utils.html import escape as html_escape

    doc = get_object_or_404(Documento, pk=id_documento, en_papelera=False)
    nombre_descarga = f"{slugify(doc.titulo) or f'doc_{id_documento}'}.doc"
    titulo_esc = html_escape(doc.titulo or "Documento")
    html_word = (
        "<html xmlns:o='urn:schemas-microsoft-com:office:office' "
        "xmlns:w='urn:schemas-microsoft-com:office:word'>"
        f"<head><meta charset='utf-8'><title>{titulo_esc}</title></head>"
        f"<body>{doc.contenido or ''}</body></html>"
    )
    response = HttpResponse(html_word, content_type="application/msword; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{nombre_descarga}"'
    return response
