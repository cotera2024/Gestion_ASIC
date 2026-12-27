from datetime import date

from hospital.nucleo.cifrado import decrypt_value, encrypt_value


def campo_cifrado(columna, a_texto=False):
    def leer(self):
        return decrypt_value(getattr(self, columna)) or ""

    def escribir(self, valor):
        if valor and a_texto:
            valor = str(valor).strip()
        setattr(self, columna, encrypt_value(valor) if valor else None)

    return property(leer, escribir)


def fecha_cifrada(columna):
    def leer(self):
        valor = decrypt_value(getattr(self, columna))
        if not valor:
            return None
        try:
            return date.fromisoformat(str(valor).strip())
        except Exception:
            return None

    def escribir(self, valor):
        if valor:
            texto = valor.isoformat() if hasattr(valor, "isoformat") else str(valor).strip()
            setattr(self, columna, encrypt_value(texto))
        else:
            setattr(self, columna, None)

    return property(leer, escribir)
