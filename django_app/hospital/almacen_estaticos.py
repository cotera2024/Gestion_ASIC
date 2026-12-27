import os

from django.conf import settings
from django.contrib.staticfiles.storage import StaticFilesStorage

_version = None


def version_estaticos():
    global _version
    if _version is None:
        ultimo = 0
        for raiz in settings.STATICFILES_DIRS:
            for carpeta, _, archivos in os.walk(raiz):
                for nombre in archivos:
                    try:
                        ultimo = max(ultimo, int(os.path.getmtime(os.path.join(carpeta, nombre))))
                    except OSError:
                        pass
        _version = str(ultimo)
    return _version


class EstaticosVersionados(StaticFilesStorage):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._direcciones = {}

    def url(self, name):
        try:
            return self._direcciones[name]
        except (KeyError, TypeError):
            pass
        direccion = super().url(name)
        if name and not name.endswith("/"):
            direccion = f"{direccion}?v={version_estaticos()}"
        self._direcciones[name] = direccion
        return direccion
