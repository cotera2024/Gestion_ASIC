import importlib


# librerias como xhtml2pdf pesan mucho y generar un pdf es algo muy puntual asi q se cargan solo cuando se usan pa no comerse la ram al prender
class Diferido:
    def __init__(self, modulo, atributo=None):
        self._modulo = modulo
        self._atributo = atributo
        self._objeto = None

    def _cargar(self):
        if self._objeto is None:
            modulo = importlib.import_module(self._modulo)
            self._objeto = getattr(modulo, self._atributo) if self._atributo else modulo
        return self._objeto

    def __getattr__(self, nombre):
        return getattr(self._cargar(), nombre)

    def __call__(self, *args, **kwargs):
        return self._cargar()(*args, **kwargs)
