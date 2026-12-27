import os
import platform

from django.conf import settings


SYSTEM = platform.system()
SYSTEM_ID = "ASIC_COTERA_V5_BUNKER"
BASE_DIR = settings.BASE_DIR
MEDIA_DIR = str(settings.MEDIA_ROOT)
SUBPROCESS_TIMEOUT = 600


if SYSTEM == "Windows":
    DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
else:
    DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Descargas")


os.makedirs(DOWNLOAD_DIR, exist_ok=True)
