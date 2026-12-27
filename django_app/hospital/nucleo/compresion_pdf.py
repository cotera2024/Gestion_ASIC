import logging
import os

from django.core.files.base import ContentFile

from hospital.carga_diferida import Diferido

fitz = Diferido("fitz")
logger = logging.getLogger(__name__)


def _tiene_firma_digital(doc) -> bool:
    try:
        for pagina in doc:
            for widget in pagina.widgets() or ():
                if getattr(widget, "field_type_string", "") == "Signature":
                    return True
    except Exception:
        return False
    return False


def optimizar_pdf_sin_perdida(archivo):
    """
    Reempaqueta un PDF usando compresión estrictamente sin pérdida (garbage=4, deflate=True, clean=True).
    - Nunca recomprime ni degrada imágenes médicas, firmas o sellos escaneados.
    - Omite PDFs cifrados o con firma digital para preservar su validez intacta.
    - Solo sustituye el archivo si el tamaño resultante es estrictamente menor y abre sin errores.
    """
    if not archivo:
        return archivo

    nombre = getattr(archivo, "name", "") or ""
    if not nombre.lower().endswith(".pdf"):
        return archivo

    try:
        archivo.seek(0)
        original = archivo.read()
        archivo.seek(0)
        if not original or not original.startswith(b"%PDF-"):
            return archivo

        with fitz.open(stream=original, filetype="pdf") as doc:
            if doc.is_encrypted or _tiene_firma_digital(doc):
                return archivo
            paginas_orig = doc.page_count
            if paginas_orig <= 0:
                return archivo
            optimizado = doc.tobytes(garbage=4, deflate=True, clean=True)

        if not optimizado or len(optimizado) >= len(original):
            return archivo

        with fitz.open(stream=optimizado, filetype="pdf") as verif:
            if verif.page_count != paginas_orig:
                return archivo

        nuevo = ContentFile(optimizado, name=os.path.basename(nombre))
        nuevo.content_type = getattr(archivo, "content_type", "application/pdf")
        return nuevo
    except Exception:
        logger.debug("No se pudo optimizar PDF sin pérdida (%s); se conserva original.", nombre, exc_info=True)
        try:
            archivo.seek(0)
        except Exception:
            pass
        return archivo
