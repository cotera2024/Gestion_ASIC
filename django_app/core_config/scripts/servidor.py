import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from salida_rotativa import SalidaRotativa  # noqa: E402


if os.environ.get("ASIC_LOG_ARCHIVO"):
    sys.stdout = sys.stderr = SalidaRotativa(os.environ["ASIC_LOG_ARCHIVO"])

DJANGO_APP_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(DJANGO_APP_DIR))
os.chdir(DJANGO_APP_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "asic_core.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402
from waitress import serve  # noqa: E402

GIGABYTE = 1024 ** 3


def _entero(variable, por_defecto):
    try:
        return int(os.environ.get(variable, por_defecto))
    except ValueError:
        return por_defecto


def _ram_gb():
    try:
        import psutil
        return psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        return 0.0


# gunicorn en linux es mas rapido mucho mas pero es mejor waitress para no tener q mantener dos
# si el equipo tiene poquita ram se bajan los hilos a 4 para no trancar la pc (se probo en una laptop del gobierno y funciono)
def _calcular_hilos():
    if os.environ.get("WAITRESS_THREADS"):
        return max(2, _entero("WAITRESS_THREADS", 8))

    try:
        from leer_config import leer_config
        config = leer_config()
    except Exception:
        config = {}

    if os.environ.get("ASIC_MODO_OPTIMO") == "1" or config.get("optimizacion") == "enabled":
        return 4

    nucleos = os.cpu_count() or 2
    ram = _ram_gb()
    if 0 < ram < 3.5:
        return 4
    if 0 < ram < 6.0:
        return min(8, max(4, nucleos * 2))
    return min(16, max(6, nucleos * 2))


def main():
    os.environ["ASIC_SERVIDOR"] = "1"
    aplicacion = get_wsgi_application()
    # si se fue la luz en medio de un respaldo esto destraba el sistema al prender
    from django.core.cache import cache
    cache.delete("system_backup_lock")

    opciones_proxy = {}
    if os.environ.get("ASIC_CENTRALIZADO") == "1":
        opciones_proxy = {
            "trusted_proxy": "127.0.0.1",
            "trusted_proxy_count": 1,
            "trusted_proxy_headers": "x-forwarded-for x-forwarded-proto",
        }
    host = os.environ.get("ASIC_HOST", "127.0.0.1")
    puerto = _entero("ASIC_PUERTO", 8000)
    hilos = _calcular_hilos()
    print(f"Servidor ASIC activo en {host}:{puerto} ({hilos} hilos)", flush=True)
    serve(
        aplicacion,
        host=host,
        port=puerto,
        threads=hilos,
        # 4gb y 600s pq los respaldos grandes por wifi lento tardan bastante
        max_request_body_size=4 * GIGABYTE,
        channel_timeout=600,
        **opciones_proxy,
    )


if __name__ == "__main__":
    main()
