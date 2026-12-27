import hmac
import logging
import os
import shutil
import tempfile
import time

from hospital.carga_diferida import Diferido
from hospital.nucleo.json_rapido import cargar_json_archivo, guardar_json_archivo
from hospital.servicios.respaldos.cifrado import (
    calculate_sha256,
    generar_salt_respaldo,
    get_hybrid_key,
    get_master_key,
)
from hospital.servicios.respaldos.entorno import SYSTEM_ID

logger = logging.getLogger(__name__)


pyzipper = Diferido("pyzipper")


def get_total_size(path):
    total = 0
    if os.path.exists(path):
        for root, _, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                total += os.path.getsize(fp)
    return total


def safe_replace_dir(src, dst):
    src, dst = str(src), str(dst)
    bak = dst + "_SAFETY_BAK"
    if os.path.exists(bak):
        shutil.rmtree(bak)
    try:
        if os.path.exists(dst):
            os.rename(dst, bak)
        shutil.copytree(src, dst)
        if os.path.exists(bak):
            shutil.rmtree(bak)
    except Exception as e:
        logger.error(f"Fallo swap directorio: {e}")
        if os.path.exists(dst):
            shutil.rmtree(dst)
        if os.path.exists(bak):
            os.rename(bak, dst)
        raise e


def limpiar_temporales_antiguos():
    try:
        tmp_dir = tempfile.gettempdir()
        now = time.time()
        for fname in os.listdir(tmp_dir):
            if (fname.startswith(("backup_local_", "bunker_package", "backup_progress_", "cloud_")) and
                    (fname.endswith(".zip") or fname.endswith(".json") or fname.endswith(".sql"))):
                full_path = os.path.join(tmp_dir, fname)
                try:
                    if os.path.isfile(full_path) and (now - os.path.getmtime(full_path) > 3600):
                        os.remove(full_path)
                except OSError:
                    pass
    except Exception as e:
        logger.debug(f"Error en limpiar_temporales_antiguos: {e}")


class SelfDeletingFile:
    def __init__(self, file_path):
        self.file_path = file_path
        self.file = open(file_path, "rb")

    def read(self, *args):
        return self.file.read(*args)

    def seek(self, *args):
        return self.file.seek(*args)

    def tell(self):
        return self.file.tell()

    def close(self):
        try:
            self.file.close()
        finally:
            if os.path.exists(self.file_path):
                try:
                    os.remove(self.file_path)
                except OSError:
                    pass

    def __iter__(self):
        return iter(self.file)


def crear_bunker_hibrido(tmp_dir, sql_path, man_path, media_path, custom_pwd=None, progress_callback=None):
    raw_data_zip = os.path.join(tmp_dir, "raw_data.zip")
    kdf_salt = generar_salt_respaldo() if custom_pwd else None
    password = get_hybrid_key(custom_pwd, salt=kdf_salt) if custom_pwd else get_master_key()

    total_media_size = get_total_size(media_path) if media_path and os.path.exists(media_path) else 0
    processed_size = 0

    with pyzipper.AESZipFile(raw_data_zip, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as z:
        z.setpassword(password)
        z.write(sql_path, "backup.sql")
        if progress_callback:
            progress_callback(5, "SQL empaquetado")
        z.write(man_path, "manifest.json")
        if progress_callback:
            progress_callback(10, "Manifiesto empaquetado")

        if media_path and os.path.exists(media_path):
            files_to_zip = []
            for r, _, fs in os.walk(media_path):
                for f in fs:
                    full = os.path.join(r, f)
                    arc = os.path.join("media", os.path.relpath(full, media_path))
                    files_to_zip.append((full, arc))

            for idx, (full, arc) in enumerate(files_to_zip):
                z.write(full, arc)
                processed_size += os.path.getsize(full)
                if total_media_size > 0 and progress_callback:
                    pct = 10 + int(70 * processed_size / total_media_size)
                    progress_callback(pct, f"Comprimiendo {os.path.basename(full)}")

    vigilante_data = {
        "mode": "HYBRID" if custom_pwd else "MASTER",
        "ts": time.time(),
        "sys": SYSTEM_ID,
        "inner_hash": calculate_sha256(raw_data_zip),
    }
    if kdf_salt is not None:
        vigilante_data["kdf_salt"] = kdf_salt.hex()

    vigilante_path = os.path.join(tmp_dir, "vigilante.json")
    with open(vigilante_path, "w", encoding="utf-8") as f:
        guardar_json_archivo(vigilante_data, f)

    final_zip = os.path.join(tmp_dir, "bunker_package.zip")
    with pyzipper.AESZipFile(final_zip, "w", compression=pyzipper.ZIP_STORED, encryption=pyzipper.WZ_AES) as z:
        z.setpassword(get_master_key())
        z.write(vigilante_path, "vigilante.json")
        if progress_callback:
            progress_callback(90, "Empaquetando respaldo final")
        z.write(raw_data_zip, "secure_data.zip")
        if progress_callback:
            progress_callback(95, "Respaldo empaquetado")

    if progress_callback:
        progress_callback(96, "Verificando integridad criptográfica del respaldo...")
    verificar_integridad_bunker(final_zip, custom_pwd=custom_pwd)
    if progress_callback:
        progress_callback(99, "Integridad verificada (AES-256 + SHA-256 OK)")

    return final_zip


def _sha256_de_stream(stream) -> str:
    import hashlib
    h = hashlib.sha256()
    for bloque in iter(lambda: stream.read(65536), b""):
        h.update(bloque)
    return h.hexdigest()


def verificar_integridad_bunker(zip_path, custom_pwd=None):
    """Comprueba descifrado AES-256, inner_hash, ausencia de Zip Slip y sql_sha sin restaurar nada."""
    if not zip_path or not os.path.exists(zip_path):
        raise Exception("El archivo de respaldo generado no existe para verificación.")

    with tempfile.TemporaryDirectory() as tmp_verif:
        with pyzipper.AESZipFile(zip_path, "r") as z_outer:
            z_outer.setpassword(get_master_key())
            nombres_ext = set(z_outer.namelist())
            if "vigilante.json" not in nombres_ext or "secure_data.zip" not in nombres_ext:
                raise Exception("Verificación fallida: faltan vigilante.json o secure_data.zip.")
            z_outer.extract("vigilante.json", tmp_verif)
            z_outer.extract("secure_data.zip", tmp_verif)

        with open(os.path.join(tmp_verif, "vigilante.json"), "r", encoding="utf-8") as f:
            v_info = cargar_json_archivo(f)

        modo = v_info.get("mode")
        inner_zip = os.path.join(tmp_verif, "secure_data.zip")
        inner_hash_esperado = v_info.get("inner_hash")
        if not inner_hash_esperado:
            raise Exception("Verificación fallida: vigilante.json no contiene inner_hash.")
        calc_inner = calculate_sha256(inner_zip)
        if not hmac.compare_digest(str(calc_inner), str(inner_hash_esperado)):
            raise Exception("Verificación fallida: inner_hash de secure_data.zip no coincide.")

        if modo == "HYBRID" and not custom_pwd:
            raise Exception("Verificación fallida: el respaldo híbrido requiere contraseña.")

        kdf_salt_hex = v_info.get("kdf_salt")
        kdf_salt = bytes.fromhex(kdf_salt_hex) if kdf_salt_hex else None
        password = get_hybrid_key(custom_pwd, salt=kdf_salt) if modo == "HYBRID" else get_master_key()
        with pyzipper.AESZipFile(inner_zip, "r") as z_inner:
            z_inner.setpassword(password)
            entradas = z_inner.infolist()
            base_abs = os.path.abspath(tmp_verif)
            nombres = set()
            media_count = 0
            for info in entradas:
                destino = os.path.abspath(os.path.join(tmp_verif, info.filename))
                if not (destino == base_abs or destino.startswith(base_abs + os.sep)):
                    raise Exception(f"Verificación fallida: ruta insegura detectada ({info.filename}).")
                nombres.add(info.filename)
                if info.filename.startswith("media/") and not info.is_dir():
                    media_count += 1

            if "backup.sql" not in nombres or "manifest.json" not in nombres:
                raise Exception("Verificación fallida: faltan backup.sql o manifest.json en el paquete interno.")

            z_inner.extract("manifest.json", tmp_verif)
            with open(os.path.join(tmp_verif, "manifest.json"), "r", encoding="utf-8") as fm:
                man_info = cargar_json_archivo(fm)

            with z_inner.open("backup.sql", "r") as sql_stream:
                sql_sha_calc = _sha256_de_stream(sql_stream)

            sql_sha_esperado = man_info.get("sql_sha")
            if sql_sha_esperado and not hmac.compare_digest(str(sql_sha_calc), str(sql_sha_esperado)):
                raise Exception("Verificación fallida: el hash SHA-256 de backup.sql no coincide con manifest.json.")

    return {
        "ok": True,
        "modo": modo or "MASTER",
        "inner_hash_ok": True,
        "sql_sha_ok": True,
        "archivos_internos": len(entradas),
        "archivos_media": media_count,
        "motor_bd": man_info.get("db_engine", ""),
    }


def motor_restauracion_bunker(zip_path, extract_dir, custom_pwd=None, progress_callback=None):
    try:
        with pyzipper.AESZipFile(zip_path, "r") as z_outer:
            z_outer.setpassword(get_master_key())
            z_outer.extract("vigilante.json", extract_dir)
            if progress_callback:
                progress_callback(10, "Manifiesto de seguridad extraído")
            z_outer.extract("secure_data.zip", extract_dir)
            if progress_callback:
                progress_callback(20, "Datos internos extraídos")

        v_path = os.path.join(extract_dir, "vigilante.json")
        with open(v_path, "r", encoding="utf-8") as f:
            v_info = cargar_json_archivo(f)

        if v_info.get("mode") == "HYBRID" and not custom_pwd:
            raise Exception("Este respaldo requiere contraseña.")

        inner_zip = os.path.join(extract_dir, "secure_data.zip")
        if v_info.get("inner_hash"):
            calc_hash = calculate_sha256(inner_zip)
            if not hmac.compare_digest(str(calc_hash), str(v_info["inner_hash"])):
                raise Exception("El hash del contenido no coincide. Posible corrupción.")

        kdf_salt_hex = v_info.get("kdf_salt")
        kdf_salt = bytes.fromhex(kdf_salt_hex) if kdf_salt_hex else None
        password = get_hybrid_key(custom_pwd, salt=kdf_salt) if v_info.get("mode") == "HYBRID" else get_master_key()

        try:
            with pyzipper.AESZipFile(inner_zip, "r") as z_inner:
                z_inner.setpassword(password)
                file_list = z_inner.infolist()
                total_size = sum(f.file_size for f in file_list)
                extracted_size = 0
                base_extract = os.path.abspath(extract_dir)
                for f in file_list:
                    target_path = os.path.abspath(os.path.join(extract_dir, f.filename))
                    if not (target_path == base_extract or target_path.startswith(base_extract + os.sep)):
                        raise Exception(
                            f"Alerta de Seguridad (Zip Slip detectado): Entrada ilegítima '{f.filename}' en el paquete de respaldo."
                        )
                    z_inner.extract(f, extract_dir)
                    extracted_size += f.file_size
                    if total_size > 0 and progress_callback:
                        pct = 20 + int(60 * extracted_size / total_size)
                        progress_callback(pct, f"Extrayendo {os.path.basename(f.filename)}")
        except RuntimeError as e:
            if "Bad password" in str(e):
                raise Exception("Contraseña errónea") from e
            raise

        if progress_callback:
            progress_callback(100, "Extracción completa")
        return True
    except Exception as e:
        raise e
