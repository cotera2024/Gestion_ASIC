import json
import os
import shutil
import sys
import time
from pathlib import Path

DJANGO_APP_DIR = Path(__file__).resolve().parent.parent.parent
CONFIG_FILE = DJANGO_APP_DIR / "core_config" / "data" / "system_config.json"


def escribir_atomico(ruta, texto):
    ruta = Path(ruta)
    temporal = ruta.with_name(f".{ruta.name}.{os.getpid()}.tmp")
    try:
        with open(temporal, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        if ruta.exists():
            shutil.copymode(ruta, temporal)
        for intento in range(5):
            try:
                os.replace(temporal, ruta)
                return
            except PermissionError:
                if intento == 4:
                    raise
                time.sleep(0.2)
    finally:
        temporal.unlink(missing_ok=True)


def guardar_config(config, ruta=CONFIG_FILE):
    escribir_atomico(ruta, json.dumps(config, indent=2, ensure_ascii=False))


def leer_config():
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def modo_base_datos(config):
    modo = config.get("modo_db")
    if modo in ("sqlite", "mariadb"):
        return modo
    optimo = config.get("optimizacion") == "enabled" and config.get("multiusuarios") == "disabled"
    return "sqlite" if optimo else "mariadb"


def leer_clave_root():
    try:
        for linea in (DJANGO_APP_DIR / ".env").read_text(encoding="utf-8").splitlines():
            if linea.startswith("DB_PASSWORD_ROOT="):
                return linea.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


def base_de_otra_copia(puerto, carpeta):
    try:
        import psutil
        carpeta = Path(carpeta).resolve()
        for conexion in psutil.net_connections(kind="tcp"):
            if conexion.status == psutil.CONN_LISTEN and conexion.laddr.port == puerto and conexion.pid:
                actual = Path(psutil.Process(conexion.pid).cwd()).resolve()
                return carpeta != actual and carpeta not in actual.parents
    except Exception:
        pass
    return False


def main():
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    config = leer_config()
    if orden == "listo":
        return 0 if config.get("gui_done") is True else 1
    if orden == "modo":
        print(modo_base_datos(config))
        return 0
    if orden == "clave":
        print(leer_clave_root())
        return 0
    if orden == "dependencias":
        try:
            import django  # noqa: F401
            import PyQt5  # noqa: F401
            import cryptography  # noqa: F401
            import orjson  # noqa: F401
        except ImportError as e:
            print(f"Falta la librería: {e.name}")
            return 1
        return 0
    print("Uso: leer_config.py listo|modo|clave|dependencias")
    return 2


if __name__ == "__main__":
    sys.exit(main())
