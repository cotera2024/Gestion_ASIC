import base64
import hashlib
import hmac
import os

from cryptography.fernet import Fernet
from django.conf import settings

from hospital.nucleo.bitacora_archivo import registrar_log


def _normalizar_fernet_key(key_raw) -> bytes:
    if isinstance(key_raw, str):
        key_raw = key_raw.strip().encode("utf-8")
    try:
        decoded = base64.urlsafe_b64decode(key_raw)
        if len(decoded) == 32:
            return key_raw
    except Exception:
        pass
    key_32 = hashlib.sha256(key_raw).digest()
    return base64.urlsafe_b64encode(key_32)


def get_fernet():
    key = os.environ.get("CRYPTO_KEY") or getattr(settings, "CRYPTO_KEY", None)
    if not key:
        registrar_log("ERROR CRÍTICO: Falta CRYPTO_KEY en variables de entorno.")
        raise RuntimeError("Falta la variable CRYPTO_KEY en entorno o settings.")
    return Fernet(_normalizar_fernet_key(key))


def encrypt_value(plain_text: str) -> str:
    if not plain_text: return ""
    try:
        f = get_fernet()
        token = f.encrypt(plain_text.encode())
        return token.decode()
    except Exception:
        return ""


def decrypt_value(token_str: str) -> str:
    if not token_str: return ""
    try:
        f = get_fernet()
        return f.decrypt(token_str.encode()).decode()
    except Exception:
        return ""


# los hash son pa no tener q desencriptar ya q la cedula esta encriptada y si meten una cedula igual costaria un mundo desencriptar toda la tabla asi q se usa hash y se comprueba mientras el dato sigue encriptado
def calcular_hash_busqueda(valor: str) -> str:
    if not valor:
        return ""
    val_limpio = str(valor).strip()
    if not val_limpio or val_limpio in ["-", "None"]:
        return ""
    key = getattr(settings, "SECRET_KEY", None) or os.environ.get("SECRET_KEY", "asic_fallback_security_pepper_key")
    return hmac.new(key.encode("utf-8"), val_limpio.encode("utf-8"), hashlib.sha256).hexdigest()


def obtener_hashes_compatibilidad(valor: str) -> list[str]:
    h_moderno = calcular_hash_busqueda(valor)
    if not h_moderno:
        return []
    val_limpio = str(valor).strip()
    h_legacy = hashlib.sha256(val_limpio.encode("utf-8")).hexdigest()
    if h_moderno == h_legacy:
        return [h_moderno]
    return [h_moderno, h_legacy]
