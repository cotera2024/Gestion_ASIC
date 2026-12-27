from datetime import date, datetime
import re

from django.core.exceptions import ValidationError

MAX_MOTIVO = 300
MAX_NOMBRE_CARPETA = 100
MIN_NOMBRE_CARPETA = 2
ICONO_VALIDO = re.compile(r"^[a-z0-9 -]{1,50}$")
HORA_VALIDA = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d$")
MAX_ID = 2 ** 63 - 1


def limpiar_texto(valor, *, minimo=None, maximo=None, msg_vacio=None, msg_corto=None, msg_largo=None,
                  msg_numeros=None, patron=None, msg_patron=None):
    if not valor:
        if msg_vacio:
            raise ValidationError(msg_vacio)
        return valor
    texto = str(valor).strip()
    if msg_vacio and not texto:
        raise ValidationError(msg_vacio)
    if minimo is not None and len(texto) < minimo:
        raise ValidationError(msg_corto)
    if maximo is not None and len(texto) > maximo:
        raise ValidationError(msg_largo)
    if msg_numeros and texto.isdigit():
        raise ValidationError(msg_numeros)
    if patron and not re.match(patron, texto):
        raise ValidationError(msg_patron)
    return texto


def validar_fecha_pasada(fecha, anio_minimo, msg_futura, msg_antigua):
    if not fecha:
        return fecha
    if isinstance(fecha, datetime):
        fecha = fecha.date()
    if fecha > date.today():
        raise ValidationError(msg_futura)
    if fecha.year < anio_minimo:
        raise ValidationError(msg_antigua)
    return fecha


def validar_rango(valor, minimo, maximo, mensaje):
    if valor is not None and (valor < minimo or valor > maximo):
        raise ValidationError(mensaje)
    return valor


def entero_o_none(valor):
    texto = str(valor if valor is not None else "").strip()
    if not texto.isascii() or not texto.isdigit() or int(texto) > MAX_ID:
        return None
    return int(texto)


def validar_hora(texto):
    return bool(HORA_VALIDA.match(texto or ""))


def validar_motivo(motivo):
    if len(motivo) > MAX_MOTIVO:
        raise ValidationError(f"El motivo no puede superar {MAX_MOTIVO} caracteres.")
    return motivo


def validar_carpeta(nombre, icono):
    nombre = (nombre or "").strip()
    icono = (icono or "fa-folder").strip()
    if not nombre:
        raise ValidationError("El nombre no puede estar vacío")
    if len(nombre) < MIN_NOMBRE_CARPETA:
        raise ValidationError(f"El nombre debe tener al menos {MIN_NOMBRE_CARPETA} caracteres.")
    if len(nombre) > MAX_NOMBRE_CARPETA:
        raise ValidationError(f"El nombre no puede superar {MAX_NOMBRE_CARPETA} caracteres.")
    if not ICONO_VALIDO.match(icono):
        raise ValidationError("El icono elegido no es válido.")
    return nombre, icono
