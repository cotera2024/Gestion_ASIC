import hashlib
import os

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from django.conf import settings


MIN_CLAVE_RESPALDO = 8
SALT_RESPALDO_BYTES = 16


def get_master_key():
    return settings.CRYPTO_KEY.encode("utf-8")


def generar_salt_respaldo() -> bytes:
    return os.urandom(SALT_RESPALDO_BYTES)


def get_hybrid_key(custom_pwd, salt=None):
    master = get_master_key()
    if salt is None:
        salt_efectivo = master
        material = custom_pwd.encode("utf-8")
    else:
        salt_efectivo = salt
        material = custom_pwd.encode("utf-8") + b"\x00" + master
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt_efectivo,
        iterations=100000,
        backend=default_backend()
    )
    return kdf.derive(material)


def calculate_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for b in iter(lambda: f.read(4096), b""):
            h.update(b)
    return h.hexdigest()
