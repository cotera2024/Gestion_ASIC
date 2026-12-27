import os

from django.utils import timezone


LOG_FILE = "mantenimiento_hospital.log"


def registrar_log(mensaje):
    timestamp = timezone.localtime().strftime("%Y-%m-%d %H:%M:%S")
    try:
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 5 * 1024 * 1024:
            os.replace(LOG_FILE, f"{LOG_FILE}.1")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {mensaje}\n")
    except Exception:
        pass
