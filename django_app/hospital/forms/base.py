from django.core.validators import MaxLengthValidator


MAX_CONTENIDO_ENRIQUECIDO = 200_000


class TopesDeTextoMixin:
    TOPES = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre, maximo in self.TOPES.items():
            self.fields[nombre].validators.append(MaxLengthValidator(maximo))
            self.fields[nombre].widget.attrs["maxlength"] = maximo
