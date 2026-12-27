import os

from django import forms

from hospital.forms.base import MAX_CONTENIDO_ENRIQUECIDO, TopesDeTextoMixin
from hospital.models import Comentario, Noticia, PlanillaDinamica, Respuesta
from hospital.nucleo.reglas import limpiar_texto
from hospital.validacion_archivos import validar_contenido_archivo


class NoticiaForm(TopesDeTextoMixin, forms.ModelForm):
    TOPES = {"contenido": MAX_CONTENIDO_ENRIQUECIDO}
    class Meta:
        model = Noticia
        fields = ["titulo", "contenido", "activo", "planilla_asociada"]

        widgets = {
            "titulo": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Título de la noticia"}
            ),
            "contenido": forms.Textarea(
                attrs={"class": "form-control", "placeholder": "Escribe el contenido...", "rows": 5}
            ),
            "activo": forms.CheckboxInput(
                attrs={"class": "form-check-input ml-2"}
            ),
            "planilla_asociada": forms.Select(
                attrs={"class": "form-control"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super(NoticiaForm, self).__init__(*args, **kwargs)
        self.fields['planilla_asociada'].queryset = PlanillaDinamica.objects.filter(en_papelera=False)
        self.fields['planilla_asociada'].empty_label = "Seleccione una planilla (Opcional)"

    def clean_titulo(self):
        titulo = self.cleaned_data.get("titulo", "")
        return limpiar_texto(
            titulo,
            minimo=3,
            msg_corto="El título debe tener al menos 3 caracteres.",
            maximo=200,
            msg_largo="El título no puede superar los 200 caracteres.",
        )

    def clean_contenido(self):
        contenido = self.cleaned_data.get("contenido", "")
        return limpiar_texto(
            contenido,
            minimo=10,
            msg_corto="El contenido de la noticia debe tener al menos 10 caracteres.",
        )


EXTENSIONES_INTERACCION = {
    ".jpg", ".jpeg", ".png", ".webp", ".avif",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".txt",
}
MAX_TAMANO_INTERACCION = 5 * 1024 * 1024


class _InteraccionNoticiaForm(forms.ModelForm):

    ETIQUETA_CONTENIDO = "El comentario"
    website_trap = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={"style": "display:none !important; position:absolute; left:-9999px;", "tabindex": "-1", "autocomplete": "off"}
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("website_trap"):
            raise forms.ValidationError("Petición sospechosa detectada (Anti-Spam).")
        return cleaned_data

    def clean_nombre(self):
        nombre = self.cleaned_data.get("nombre", "")
        return limpiar_texto(
            nombre,
            msg_vacio="Debe indicar su nombre.",
            minimo=2,
            msg_corto="El nombre debe tener al menos 2 caracteres.",
            maximo=60,
            msg_largo="El nombre no puede superar 60 caracteres.",
        )

    def clean_contenido(self):
        contenido = self.cleaned_data.get("contenido", "")
        etiqueta = self.ETIQUETA_CONTENIDO
        vacio = "vacío" if etiqueta.startswith("El ") else "vacía"
        return limpiar_texto(
            contenido,
            msg_vacio=f"{etiqueta} no puede estar {vacio}.",
            minimo=2,
            msg_corto=f"{etiqueta} debe tener al menos 2 caracteres.",
            maximo=3000,
            msg_largo=f"{etiqueta} excede el límite de 3000 caracteres.",
        )

    def clean_archivo(self):
        archivo = self.cleaned_data.get("archivo")
        if archivo:
            if archivo.size > MAX_TAMANO_INTERACCION:
                raise forms.ValidationError(
                    f"El archivo supera el límite de 5 MB (tamaño: {round(archivo.size / (1024 * 1024), 2)} MB)."
                )
            ext = os.path.splitext(archivo.name)[1].lower()
            if ext not in EXTENSIONES_INTERACCION:
                raise forms.ValidationError(
                    f"Formato no permitido ({ext}). Solo se admiten imágenes (JPG, PNG, WEBP, AVIF) y documentos (PDF, Excel, Word, TXT)."
                )
            validar_contenido_archivo(archivo)
        return archivo


class ComentarioForm(_InteraccionNoticiaForm):
    ETIQUETA_CONTENIDO = "El comentario"

    class Meta:
        model = Comentario
        fields = ["nombre", "contenido", "archivo"]
        widgets = {
            "nombre": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Tu nombre..."}
            ),
            "contenido": forms.Textarea(
                attrs={"class": "form-control", "placeholder": "Escribe tu comentario...", "rows": 3}
            ),
            "archivo": forms.ClearableFileInput(attrs={"class": "form-control-file"}),
        }


class RespuestaForm(_InteraccionNoticiaForm):
    ETIQUETA_CONTENIDO = "La respuesta"

    class Meta:
        model = Respuesta
        fields = ["nombre", "contenido", "archivo"]
        widgets = {
            "nombre": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Tu nombre..."}
            ),
            "contenido": forms.Textarea(
                attrs={"class": "form-control", "placeholder": "Escribe tu respuesta...", "rows": 2}
            ),
            "archivo": forms.ClearableFileInput(attrs={"class": "form-control-file"}),
        }
