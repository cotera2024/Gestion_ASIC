import base64
from datetime import date, datetime
from decimal import Decimal
import hashlib
import os
import zlib

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.core.cache import cache
import orjson

# formato asicc2 sin pickle pq si se filtra crypto_key no puedan ejecutar codigo raro al deserializar
# guardar el bloque cifrado aqui consume menos cpu q desencriptar trabajador por trabajador desde la bd
CABECERA = b"ASICC2"
_MARCADOR = "__asic_t__"
_MARCADOR_BYTES = b'"__asic_t__"'
_cifrador = {}


def _obtener_cifrador():
    huella = hashlib.sha256(str(settings.CRYPTO_KEY).encode()).digest()
    if huella not in _cifrador:
        clave = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"asic-cache-v1").derive(huella)
        _cifrador.clear()
        _cifrador[huella] = AESGCM(clave)
    return _cifrador[huella]


def _empacar(valor):
    if valor is None or isinstance(valor, (str, int, float, bool)):
        return valor
    if isinstance(valor, list):
        return [_empacar(x) for x in valor]
    if isinstance(valor, dict):
        if _MARCADOR in valor:
            return {_MARCADOR: "dict", "v": [[k, _empacar(v)] for k, v in valor.items()]}
        out = {}
        for k, v in valor.items():
            if not isinstance(k, str):
                raise TypeError(
                    f"Las claves de dict en caché cifrada deben ser str, se recibió {type(k).__name__}."
                )
            out[k] = _empacar(v)
        return out
    if isinstance(valor, tuple):
        return {_MARCADOR: "t", "v": [_empacar(x) for x in valor]}
    if isinstance(valor, datetime):
        return {_MARCADOR: "dt", "v": valor.isoformat()}
    if isinstance(valor, date):
        return {_MARCADOR: "d", "v": valor.isoformat()}
    if isinstance(valor, Decimal):
        return {_MARCADOR: "dec", "v": str(valor)}
    if isinstance(valor, bytes):
        return {_MARCADOR: "b", "v": base64.b64encode(valor).decode("ascii")}
    raise TypeError(
        f"Tipo no permitido en caché cifrada ({type(valor).__name__}): "
        "no use instancias ORM ni objetos arbitrarios; serialice a dict/tipos simples antes de guardar."
    )


def _desempacar(valor):
    if isinstance(valor, list):
        return [_desempacar(x) for x in valor]
    if isinstance(valor, dict):
        tipo = valor.get(_MARCADOR)
        if tipo is not None and len(valor) == 2 and "v" in valor:
            dato = valor["v"]
            if tipo == "t":
                return tuple(_desempacar(x) for x in dato)
            if tipo == "dt":
                return datetime.fromisoformat(dato)
            if tipo == "d":
                return date.fromisoformat(dato)
            if tipo == "dec":
                return Decimal(dato)
            if tipo == "b":
                return base64.b64decode(dato.encode("ascii"))
            if tipo == "dict":
                return {k: _desempacar(v) for k, v in dato}
        return {k: _desempacar(v) for k, v in valor.items()}
    return valor


def guardar_cifrado(clave, valor, timeout=None):
    plano = orjson.dumps(_empacar(valor))
    datos = zlib.compress(plano, 1)
    nonce = os.urandom(12)
    cache.set(clave, CABECERA + nonce + _obtener_cifrador().encrypt(nonce, datos, str(clave).encode()), timeout=timeout)


def leer_cifrado(clave):
    bruto = cache.get(clave)
    if bruto is None:
        return None
    try:
        if not isinstance(bruto, bytes) or not bruto.startswith(CABECERA):
            raise ValueError("valor sin cifrar o versión anterior")
        cuerpo = bruto[len(CABECERA):]
        datos = _obtener_cifrador().decrypt(cuerpo[:12], cuerpo[12:], str(clave).encode())
        plano = zlib.decompress(datos)
        valor = orjson.loads(plano)
        if _MARCADOR_BYTES in plano:
            return _desempacar(valor)
        return valor
    except Exception:
        # si cambia la clave o queda corrupto cuando se va la luz se borra y la vista lo vuelve a armar
        cache.delete(clave)
        return None
