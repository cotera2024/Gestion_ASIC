import os
import re

from django.core.exceptions import ValidationError


def validar_nombre_apellido(value):
    if not re.match(r"^[a-zA-ZáéíóúÁÉÍÓÚñÑ]+(?: [a-zA-ZáéíóúÁÉÍÓÚñÑ]+)*$", value):
        raise ValidationError("El campo solo puede contener letras y espacios (no múltiples consecutivos).")
    if len(value) > 50:
        raise ValidationError("El campo no puede tener más de 50 caracteres.")


def validar_cedula(value):
    if not re.match(r"^\d{5,10}$", value):
        raise ValidationError("La cédula debe tener entre 5 y 10 dígitos numéricos.")


def validar_telefono(value):
    if not re.match(r"^\d{11}$", value):
        raise ValidationError("El teléfono debe tener 11 dígitos numéricos.")


def validar_peso_archivo(value):
    limit_mb = 20
    if value.size > limit_mb * 1024 * 1024:
        raise ValidationError(f"El archivo es demasiado pesado (máximo {limit_mb}MB).")


def validar_archivo_comentario(value):
    limit_mb = 5
    if value.size > limit_mb * 1024 * 1024:
        raise ValidationError(f"El archivo es demasiado pesado (máximo {limit_mb} MB).")
    allowed_exts = {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.txt'}
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in allowed_exts:
        raise ValidationError(f"Formato no permitido ({ext}). Solo se admiten imágenes (JPG, PNG, WEBP, AVIF) y documentos (PDF, Word, Excel, TXT). Los videos y ejecutables no están permitidos.")
