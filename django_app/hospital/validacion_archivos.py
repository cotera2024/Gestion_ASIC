import os
import re

from django.core.exceptions import ValidationError

from hospital.carga_diferida import Diferido

Image = Diferido("PIL.Image")

EXTENSIONES_IMAGEN_PIL = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".ico"}
FIRMA_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
FIRMA_ZIP = (b"PK\x03\x04", b"PK\x05\x06")
FIRMAS = {
    ".pdf": lambda c: b"%PDF-" in c[:1024],
    ".doc": lambda c: c.startswith(FIRMA_OLE),
    ".xls": lambda c: c.startswith(FIRMA_OLE),
    ".docx": lambda c: c.startswith(FIRMA_ZIP),
    ".xlsx": lambda c: c.startswith(FIRMA_ZIP),
    ".odt": lambda c: c.startswith(FIRMA_ZIP),
    ".ods": lambda c: c.startswith(FIRMA_ZIP),
    ".rtf": lambda c: c.startswith(b"{\\rtf"),
    ".avif": lambda c: c[4:8] == b"ftyp" and b"avi" in c[8:32],
}
SOLO_TEXTO = {".txt", ".csv"}
INICIO_PELIGROSO = (b"MZ", b"\x7fELF", b"#!", b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe", b"<?php")
HTML_ACTIVO = re.compile(rb"^\s*(?:<!doctype\s+html|<html|<script|<svg[^>]*onload)", re.IGNORECASE)
SVG_ACTIVO = re.compile(rb"<script|\son\w+\s*=|javascript:|<foreignobject|<iframe|<embed|<object", re.IGNORECASE)

BYTES_CABECERA = 4096


def validar_contenido_archivo(archivo, etiqueta="El archivo"):
    if not archivo:
        return archivo
    ext = os.path.splitext(getattr(archivo, "name", "") or "")[1].lower()
    mensaje = f"{etiqueta} no es un archivo {ext or 'válido'} real: su contenido no corresponde con la extensión."
    try:
        archivo.seek(0)
        cabecera = archivo.read(BYTES_CABECERA)
        archivo.seek(0)

        if cabecera.startswith(INICIO_PELIGROSO) or HTML_ACTIVO.match(cabecera):
            raise ValidationError(f"{etiqueta} contiene código ejecutable y no se permite subirlo.")

        if ext == ".svg":
            contenido = archivo.read()
            if b"<svg" not in contenido.lower() or SVG_ACTIVO.search(contenido):
                raise ValidationError(f"{etiqueta} es un SVG con contenido activo y no se permite subirlo.")
        elif ext in EXTENSIONES_IMAGEN_PIL:
            with Image.open(archivo) as imagen:
                imagen.verify()
        elif ext in FIRMAS:
            if not FIRMAS[ext](cabecera):
                raise ValidationError(mensaje)
        elif ext in SOLO_TEXTO:
            if b"\x00" in cabecera:
                raise ValidationError(mensaje)
    except ValidationError:
        raise
    except Exception:
        raise ValidationError(mensaje)
    finally:
        try:
            archivo.seek(0)
        except Exception:
            pass
    return archivo
