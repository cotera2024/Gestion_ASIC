import logging
import os
import socket
import threading

from django.conf import settings

from hospital.carga_diferida import Diferido
from hospital.servicios.respaldos.bunker import pyzipper
from hospital.servicios.respaldos.cifrado import get_master_key

logger = logging.getLogger(__name__)


GoogleAuth = Diferido("pydrive2.auth", "GoogleAuth")
GoogleDrive = Diferido("pydrive2.drive", "GoogleDrive")


def check_internet_connection():
    for host, port in (("www.googleapis.com", 443), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=3):
                return True
        except OSError:
            continue
    return False


drive_vault_lock = threading.RLock()


def _drive_auth_dir():
    base = os.path.join(settings.BASE_DIR, "drive_auth")
    os.makedirs(base, exist_ok=True)
    return base


def _vault_path():
    return os.path.join(_drive_auth_dir(), "secure_vault.zip")


def _encrypt_vault(preservar_archivos=False):
    with drive_vault_lock:
        vault = _vault_path()
        base = _drive_auth_dir()
        files = ["client_secrets.json", "credentials.json"]
        existing = [f for f in files if os.path.exists(os.path.join(base, f))]
        if not existing:
            return False
        try:
            with pyzipper.AESZipFile(vault, 'w', compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as zf:
                zf.setpassword(get_master_key())
                for f in existing:
                    zf.write(os.path.join(base, f), arcname=f)
            if not preservar_archivos:
                for f in existing:
                    try:
                        os.remove(os.path.join(base, f))
                    except OSError:
                        pass
            return True
        except Exception as e:
            logger.error(f"Error al crear bóveda cifrada: {e}")
            return False


def _decrypt_vault():
    with drive_vault_lock:
        vault = _vault_path()
        if not os.path.exists(vault):
            return False
        base = _drive_auth_dir()
        try:
            with pyzipper.AESZipFile(vault, 'r') as zf:
                zf.setpassword(get_master_key())
                base_path = os.path.abspath(base)
                for member in zf.infolist():
                    target_path = os.path.abspath(os.path.join(base, member.filename))
                    if not (target_path == base_path or target_path.startswith(base_path + os.sep)):
                        raise Exception(f"Ruta maliciosa detectada en la bóveda: {member.filename}")
                    zf.extract(member, base)
            return True
        except Exception as e:
            logger.error(f"Error al descifrar bóveda: {e}")
            return False


def drive_config_valida(solo_lectura=False):
    if solo_lectura:
        return tiene_client_secrets() and drive_esta_autorizado()
    vault = _vault_path()
    if not os.path.exists(vault):
        return False
    with drive_vault_lock:
        try:
            if not _decrypt_vault():
                return False
            gauth = GoogleAuth(settings_file=os.path.join(str(settings.BASE_DIR), "settings.yaml"))
            gauth.settings.update(_gauth_config())
            cred_path = os.path.join(_drive_auth_dir(), "credentials.json")
            if os.path.exists(cred_path):
                gauth.LoadCredentialsFile(cred_path)
                if gauth.credentials and gauth.access_token_expired:
                    gauth.Refresh()
                    gauth.SaveCredentialsFile(cred_path)
                if gauth.credentials is None:
                    return False
                return True
            return False
        except Exception:
            return False
        finally:
            _encrypt_vault(preservar_archivos=False)


def tiene_client_secrets():
    base = _drive_auth_dir()
    if os.path.exists(os.path.join(base, "client_secrets.json")):
        return True
    vault = _vault_path()
    if os.path.exists(vault):
        try:
            with pyzipper.AESZipFile(vault, 'r') as zf:
                zf.setpassword(get_master_key())
                return "client_secrets.json" in zf.namelist()
        except Exception:
            return False
    return False


def drive_esta_autorizado():
    base = _drive_auth_dir()
    if os.path.exists(os.path.join(base, "credentials.json")):
        return True
    vault = _vault_path()
    if os.path.exists(vault):
        try:
            with pyzipper.AESZipFile(vault, 'r') as zf:
                zf.setpassword(get_master_key())
                return "credentials.json" in zf.namelist()
        except Exception:
            return False
    return False


def estado_configuracion_drive():
    has_secrets = tiene_client_secrets()
    has_creds = drive_esta_autorizado()
    valido = drive_config_valida(solo_lectura=True)
    if not has_secrets:
        return {
            "configurada": False,
            "motivo": "falta_json",
            "mensaje": "Falta cargar el archivo JSON de configuración."
        }
    if not has_creds or not valido:
        return {
            "configurada": False,
            "motivo": "falta_auth",
            "mensaje": "Las credenciales JSON están cargadas, pero falta autorizar la cuenta de Google Drive."
        }
    return {
        "configurada": True,
        "motivo": "",
        "mensaje": "Conexión a Google Drive operativa y autorizada."
    }


def _gauth_config():
    base = _drive_auth_dir()
    return {
        "client_config_backend": "file",
        "client_config_file": os.path.join(base, "client_secrets.json"),
        "save_credentials": True,
        "save_credentials_backend": "file",
        "save_credentials_file": os.path.join(base, "credentials.json"),
        "oauth_scope": ["https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"],
    }


def _get_drive():
    with drive_vault_lock:
        if not _decrypt_vault():
            return None, "No se pudieron leer las credenciales de Google Drive."
        base = _drive_auth_dir()
        try:
            gauth = GoogleAuth(settings_file=os.path.join(str(settings.BASE_DIR), "settings.yaml"))
            gauth.settings.update(_gauth_config())
            cred_file = os.path.join(base, "credentials.json")
            if os.path.exists(cred_file):
                gauth.LoadCredentialsFile(cred_file)
            if gauth.credentials and gauth.access_token_expired:
                gauth.Refresh()
                gauth.SaveCredentialsFile(cred_file)
            gauth.Authorize()
            drive = GoogleDrive(gauth)
            gauth.SaveCredentialsFile(cred_file)
            return drive, None
        except Exception as e:
            logger.error(f"Error al obtener drive: {e}")
            return None, str(e)
        finally:
            _encrypt_vault()
