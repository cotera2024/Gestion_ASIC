import re
from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError

from hospital.forms.expedientes.base import (
    ModernClearableFileInput,
    SubFormularioBase,
    validar_archivo_expediente,
)
from hospital.models import CarnetPatria, DocumentoIdentidad, SituacionMilitar
from hospital.nucleo.reglas import limpiar_texto
from hospital.nucleo.validadores_ve import (
    validar_numero_militar,
    validar_pasaporte_venezolano,
    validar_rif_venezolano,
)


class SubFormularioDocumentoIdentidad(SubFormularioBase):
    numero = forms.CharField(max_length=25, required=False, label="Número de Documento", widget=forms.TextInput(attrs={"class": "form-control input-doc-identidad", "maxlength": "25", "placeholder": "Cédula, RIF o Pasaporte"}))
    fecha_vencimiento = forms.DateField(required=False, label="Fecha de Vencimiento", widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    archivo_anverso = forms.FileField(required=False, label="Documento Digital (Anverso)", widget=ModernClearableFileInput(attrs={"class": "custom-file-input"}))
    archivo_reverso = forms.FileField(required=False, label="Documento Digital (Reverso)", widget=ModernClearableFileInput(attrs={"class": "custom-file-input"}))

    class Meta:
        model = DocumentoIdentidad
        fields = ["tipo_documento", "archivo_anverso", "archivo_reverso"]
        labels = {
            "tipo_documento": "Tipo de Documento",
        }
        widgets = {
            "tipo_documento": forms.Select(attrs={"class": "form-control select-tipo-doc"}),
        }

    def clean_fecha_vencimiento(self):
        fecha = self.cleaned_data.get('fecha_vencimiento')
        if not fecha:
            return fecha
        if isinstance(fecha, datetime):
            fecha = fecha.date()
        hoy = date.today()
        if fecha.year < 1950:
            raise ValidationError("La fecha de vencimiento no puede ser anterior al año 1950.")
        if fecha.year > hoy.year + 30:
            raise ValidationError(f"La fecha de vencimiento no puede ser superior a 30 años en el futuro (máximo año {hoy.year + 30}).")
        return fecha

    def clean_archivo_anverso(self):
        archivo = self.cleaned_data.get('archivo_anverso')
        return validar_archivo_expediente(archivo, "El documento anverso")

    def clean_archivo_reverso(self):
        archivo = self.cleaned_data.get('archivo_reverso')
        return validar_archivo_expediente(archivo, "El documento reverso")

    def clean_numero(self):
        numero = self.cleaned_data.get('numero')
        if numero:
            numero = str(numero).strip().upper()
            if len(numero) > 25:
                raise ValidationError("El número de documento no puede exceder 25 caracteres.")
        return numero

    def clean(self):
        cleaned = super().clean()
        tipo = cleaned.get('tipo_documento')
        numero = cleaned.get('numero')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'numero', None) == numero:
            return cleaned
        if numero:
            if tipo == 'cedula':
                num_clean = re.sub(r'^[VEve]-?', '', numero).strip()
                num_clean = re.sub(r'[\.\s]', '', num_clean)
                num_digits = re.sub(r'[^0-9]', '', num_clean)
                if not num_digits or not num_clean.isdigit():
                    self.add_error('numero', "Para Cédula de Identidad solo debe ingresar números.")
                elif len(num_digits) < 6 or len(num_digits) > 9:
                    self.add_error('numero', "La cédula venezolana debe contener entre 6 y 9 dígitos numéricos (ej: 7, 8 o 9 dígitos).")
                else:
                    cleaned['numero'] = num_digits
            elif tipo == 'rif':
                ok, rif_estandar, msg = validar_rif_venezolano(numero)
                if ok:
                    cleaned['numero'] = rif_estandar
                else:
                    self.add_error('numero', msg)
            elif tipo == 'pasaporte':
                pasaporte_clean = re.sub(r'\s+', '', numero).upper()
                ok, msg = validar_pasaporte_venezolano(pasaporte_clean)
                if ok:
                    cleaned['numero'] = pasaporte_clean
                else:
                    if re.match(r'^[A-Z0-9\-]{6,20}$', pasaporte_clean):
                        cleaned['numero'] = pasaporte_clean
                    else:
                        self.add_error('numero', msg)
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        num = self.cleaned_data.get('numero')
        if not num and self.cleaned_data.get('tipo_documento') == 'cedula':
            if hasattr(instance, 'expediente') and instance.expediente and hasattr(instance.expediente, 'trabajador'):
                ced = getattr(instance.expediente.trabajador, 'cedula', None)
                if ced:
                    num = ced
        instance.numero = num
        instance.fecha_vencimiento = self.cleaned_data.get('fecha_vencimiento')
        if commit:
            instance.save()
        return instance


class SubFormularioCarnetPatria(SubFormularioBase):
    codigo = forms.CharField(max_length=15, required=False, label="Código del Carnet", widget=forms.TextInput(attrs={"class": "form-control input-numeric", "maxlength": "15", "placeholder": "Código numérico (10 dígitos)"}))
    serial = forms.CharField(max_length=15, required=False, label="Serial del Carnet", widget=forms.TextInput(attrs={"class": "form-control input-numeric", "maxlength": "15", "placeholder": "Serial numérico (10 dígitos)"}))
    imagen_anverso = forms.FileField(required=False, label="Carnet Digital (Anverso)", widget=ModernClearableFileInput(attrs={"class": "custom-file-input"}))
    imagen_reverso = forms.FileField(required=False, label="Carnet Digital (Reverso)", widget=ModernClearableFileInput(attrs={"class": "custom-file-input"}))

    class Meta:
        model = CarnetPatria
        fields = ["imagen_anverso", "imagen_reverso"]

    def clean_codigo(self):
        val = self.cleaned_data.get('codigo')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'codigo', None) == val:
            return val
        if val:
            val_clean = re.sub(r'[\s\.\-]', '', str(val).strip())
            if not val_clean.isdigit():
                raise ValidationError("El código del Carnet de la Patria debe contener únicamente números positivos (sin letras ni signos).")
            if len(val_clean) < 6 or len(val_clean) > 12:
                raise ValidationError("El código del carnet debe tener entre 6 y 12 dígitos numéricos (estándar Patria: 10 dígitos).")
            return val_clean
        return val

    def clean_serial(self):
        val = self.cleaned_data.get('serial')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'serial', None) == val:
            return val
        if val:
            val_clean = re.sub(r'[\s\.\-]', '', str(val).strip())
            if not val_clean.isdigit():
                raise ValidationError("El serial del Carnet de la Patria debe contener únicamente números positivos (sin letras ni signos).")
            if len(val_clean) < 6 or len(val_clean) > 12:
                raise ValidationError("El serial del carnet debe tener entre 6 y 12 dígitos numéricos (estándar Patria: 10 dígitos).")
            return val_clean
        return val

    def clean_imagen_anverso(self):
        archivo = self.cleaned_data.get('imagen_anverso')
        return validar_archivo_expediente(archivo, "La imagen anversa del carnet")

    def clean_imagen_reverso(self):
        archivo = self.cleaned_data.get('imagen_reverso')
        return validar_archivo_expediente(archivo, "La imagen reversa del carnet")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.codigo = self.cleaned_data.get('codigo')
        instance.serial = self.cleaned_data.get('serial')
        if commit:
            instance.save()
        return instance


class SubFormularioSituacionMilitar(SubFormularioBase):
    numero_inscripcion = forms.CharField(max_length=25, required=False, widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Número de inscripción militar"}))
    circunscripcion = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Circunscripción Militar"}))

    class Meta:
        model = SituacionMilitar
        fields = []

    def clean_numero_inscripcion(self):
        val = self.cleaned_data.get('numero_inscripcion')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'numero_inscripcion', None) == val:
            return val
        if val:
            val_clean = re.sub(r'[\s\.]', '', str(val).strip().upper())
            valido, msg = validar_numero_militar(val_clean)
            if not valido:
                if not re.match(r"^[A-Z0-9\-]{6,25}$", val_clean):
                    raise ValidationError(msg)
            return val_clean
        return val

    def clean_circunscripcion(self):
        val = self.cleaned_data.get('circunscripcion')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'circunscripcion', None) == val:
            return val
        return limpiar_texto(
            val,
            maximo=80,
            msg_largo="La circunscripción no puede superar 80 caracteres.",
            msg_numeros="La circunscripción no puede ser solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-]+$",
            msg_patron="La circunscripción contiene caracteres no permitidos.",
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.numero_inscripcion = self.cleaned_data.get('numero_inscripcion')
        instance.circunscripcion = self.cleaned_data.get('circunscripcion')
        if commit:
            instance.save()
        return instance
