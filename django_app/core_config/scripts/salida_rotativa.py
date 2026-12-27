import io
import os
import threading
from pathlib import Path


class SalidaRotativa(io.TextIOBase):

    MAXIMO = 5 * 1024 * 1024
    COPIAS = 3

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.candado = threading.Lock()
        self.archivo = open(self.ruta, "a", encoding="utf-8", errors="replace")

    def writable(self):
        return True

    def write(self, texto):
        with self.candado:
            self.archivo.write(texto)
            self.archivo.flush()
            if self.archivo.tell() >= self.MAXIMO:
                self._rotar()
        return len(texto)

    def _rotar(self):
        self.archivo.close()
        try:
            for numero in range(self.COPIAS - 1, 0, -1):
                anterior = Path(f"{self.ruta}.{numero}")
                if anterior.exists():
                    os.replace(anterior, f"{self.ruta}.{numero + 1}")
            os.replace(self.ruta, f"{self.ruta}.1")
        except OSError:
            pass
        self.archivo = open(self.ruta, "a", encoding="utf-8", errors="replace")
