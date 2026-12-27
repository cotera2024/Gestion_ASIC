from decimal import Decimal
import orjson

JSONDecodeError = orjson.JSONDecodeError
_OPCIONES_BASE = orjson.OPT_NON_STR_KEYS


def _valor_por_defecto(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)


def de_json(dato):
    return orjson.loads(dato)


def a_json_bytes(valor, *, indentado=False, ordenado=False) -> bytes:
    opciones = _OPCIONES_BASE
    if indentado:
        opciones |= orjson.OPT_INDENT_2
    if ordenado:
        opciones |= orjson.OPT_SORT_KEYS
    return orjson.dumps(valor, option=opciones, default=_valor_por_defecto)


def a_json(valor, *, indentado=False, ordenado=False) -> str:
    return a_json_bytes(valor, indentado=indentado, ordenado=ordenado).decode("utf-8")


def cargar_json_archivo(archivo):
    return orjson.loads(archivo.read())


def guardar_json_archivo(valor, archivo, *, indentado=False):
    archivo.write(a_json(valor, indentado=indentado))
