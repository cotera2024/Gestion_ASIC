import os
from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.forms import formset_factory

from hospital.forms.base import TopesDeTextoMixin
from hospital.models import Expediente
from hospital.validacion_archivos import validar_contenido_archivo


MAX_ANOTACION = 1000


def validar_fecha_logica(value, min_year=1920, max_year=None, label="La fecha"):
    if not value:
        return
    if isinstance(value, datetime):
        value = value.date()
    hoy = date.today()
    if max_year is not None:
        if value.year > max_year:
            raise ValidationError(f"{label} no puede ser posterior al año {max_year}.")
    elif value > hoy:
        raise ValidationError(f"{label} no puede ser una fecha futura.")
    if value.year < min_year:
        raise ValidationError(f"{label} no puede ser anterior al año {min_year}.")


ALLOWED_EXPEDIENTE_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'}
MAX_EXPEDIENTE_FILE_SIZE = 15 * 1024 * 1024


def validar_archivo_expediente(archivo, label="El archivo adjunto"):
    if not archivo:
        return archivo
    if not isinstance(archivo, UploadedFile):
        return archivo
    if archivo.size > MAX_EXPEDIENTE_FILE_SIZE:
        raise ValidationError(f"{label} supera el límite de 15 MB ({round(archivo.size / (1024*1024), 2)} MB).")
    ext = os.path.splitext(archivo.name)[1].lower()
    if ext not in ALLOWED_EXPEDIENTE_EXTENSIONS:
        raise ValidationError(f"{label} tiene un formato no permitido ({ext}). Solo se admiten PDF e imágenes (PNG, JPG, JPEG, WEBP, GIF).")
    validar_contenido_archivo(archivo, label)
    return archivo


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class ExpedienteUnitarioForm(TopesDeTextoMixin, forms.ModelForm):
    TOPES = {"anotacion": MAX_ANOTACION}
    OPCIONES_FILTRADAS = [c for c in Expediente.CATEGORIAS_CHOICES if c[0] != 'recibos_pago']

    categoria = forms.ChoiceField(
        choices=[("", "--- Seleccione categoría ---")] + OPCIONES_FILTRADAS,
        widget=forms.Select(attrs={"class": "form-control category-selector"}),
        required=True,
    )

    anotacion = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Anotación general..."}),
        required=False,
    )

    class Meta:
        model = Expediente
        fields = ["categoria", "anotacion"]


ExpedienteUnitarioFormSet = formset_factory(ExpedienteUnitarioForm, extra=1)


class SubFormularioBase(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = date.today()
        hoy_str = hoy.strftime('%Y-%m-%d')

        for field_name, form_field in self.fields.items():
            if isinstance(form_field, forms.DateField):
                if field_name == 'fecha_vencimiento':
                    form_field.widget.attrs['min'] = '1950-01-01'
                    form_field.widget.attrs['max'] = f"{hoy.year + 30}-12-31"
                else:
                    form_field.widget.attrs['max'] = hoy_str
                    form_field.widget.attrs['min'] = '1920-01-01'

        if self.instance and getattr(self.instance, 'pk', None):
            for field_name, form_field in self.fields.items():
                if hasattr(self.instance, field_name) and field_name not in self.initial:
                    val = getattr(self.instance, field_name)
                    if not callable(val) and val is not None:
                        if isinstance(val, (date, datetime)):
                            self.initial[field_name] = val.strftime('%Y-%m-%d')
                        else:
                            self.initial[field_name] = val

    def _post_clean(self):
        if self.instance and hasattr(self, 'cleaned_data'):
            for field_name, value in self.cleaned_data.items():
                if hasattr(self.instance, field_name):
                    try:
                        self.instance._meta.get_field(field_name)
                    except Exception:
                        setattr(self.instance, field_name, value)
        super()._post_clean()


class ModernClearableFileInput(forms.ClearableFileInput):
    template_name = "pc/widgets/modern_clearable_file_input.html"

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        if value and hasattr(value, "name") and value.name:
            context["file_basename"] = os.path.basename(value.name)
            ext = os.path.splitext(value.name)[1].lower()
            context["file_is_img"] = ext in [".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"]
            context["file_ext"] = ext.replace(".", "").upper()
        else:
            context["file_basename"] = ""
            context["file_is_img"] = False
            context["file_ext"] = ""
        return context

    def render(self, name, value, attrs=None, renderer=None):
        from django.template.loader import render_to_string
        from django.utils.safestring import mark_safe
        context = self.get_context(name, value, attrs)
        return mark_safe(render_to_string(self.template_name, context))
