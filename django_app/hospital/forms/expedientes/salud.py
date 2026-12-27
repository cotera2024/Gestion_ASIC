from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError

from hospital.forms.expedientes.base import (
    ModernClearableFileInput,
    SubFormularioBase,
    validar_archivo_expediente,
)
from hospital.models import BioseguridadSalud, SaludPerfil
from hospital.nucleo.reglas import limpiar_texto


class SubFormularioSaludPerfil(SubFormularioBase):
    TIPO_SANGRE_CHOICES = [
        ('', '--- Seleccione Grupo Sanguíneo ---'),
        ('O+', 'O Positivo (O+)'),
        ('O-', 'O Negativo (O-)'),
        ('A+', 'A Positivo (A+)'),
        ('A-', 'A Negativo (A-)'),
        ('B+', 'B Positivo (B+)'),
        ('B-', 'B Negativo (B-)'),
        ('AB+', 'AB Positivo (AB+)'),
        ('AB-', 'AB Negativo (AB-)'),
    ]
    tipo_sangre = forms.ChoiceField(choices=TIPO_SANGRE_CHOICES, required=False, label="Tipo de Sangre", widget=forms.Select(attrs={"class": "form-control"}))
    alergias = forms.CharField(max_length=300, required=False, label="Alergias Conocidas", widget=forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Alergias medicamentosas (ej: Penicilina) o alimentarias..."}))
    patologias_cronicas = forms.CharField(max_length=300, required=False, label="Patologías Crónicas", widget=forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Hipertensión, asma, diabetes, etc..."}))
    apto_psicologico = forms.BooleanField(required=False, label="¿Posee Certificado de Salud Mental (Apto Psicológico)?", widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))
    vacuna_tarjeta_anverso = forms.FileField(required=False, label="Tarjeta de Vacunación (Anverso)", widget=ModernClearableFileInput(attrs={"class": "custom-file-input"}))
    vacuna_tarjeta_reverso = forms.FileField(required=False, label="Tarjeta de Vacunación (Reverso)", widget=ModernClearableFileInput(attrs={"class": "custom-file-input"}))

    class Meta:
        model = SaludPerfil
        fields = []

    def clean_tipo_sangre(self):
        val = self.cleaned_data.get('tipo_sangre')
        if val:
            val = str(val).strip().upper()
            validos = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
            if val not in validos:
                raise ValidationError(f"Tipo de sangre no reconocido ({val}). Seleccione un grupo válido: {', '.join(validos)}")
        return val

    def clean_alergias(self):
        val = self.cleaned_data.get('alergias')
        return limpiar_texto(
            val,
            maximo=300,
            msg_largo="El campo alergias no puede superar 300 caracteres.",
        )

    def clean_patologias_cronicas(self):
        val = self.cleaned_data.get('patologias_cronicas')
        return limpiar_texto(
            val,
            maximo=300,
            msg_largo="El campo patologías crónicas no puede superar 300 caracteres.",
        )

    def clean_vacuna_tarjeta_anverso(self):
        archivo = self.cleaned_data.get('vacuna_tarjeta_anverso')
        return validar_archivo_expediente(archivo, "La tarjeta de vacunación (anverso)")

    def clean_vacuna_tarjeta_reverso(self):
        archivo = self.cleaned_data.get('vacuna_tarjeta_reverso')
        return validar_archivo_expediente(archivo, "La tarjeta de vacunación (reverso)")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.tipo_sangre = self.cleaned_data.get('tipo_sangre')
        instance.alergias = self.cleaned_data.get('alergias')
        instance.patologias_cronicas = self.cleaned_data.get('patologias_cronicas')
        instance.apto_psicologico = self.cleaned_data.get('apto_psicologico')
        if self.cleaned_data.get('vacuna_tarjeta_anverso'):
            instance.vacuna_tarjeta_anverso = self.cleaned_data.get('vacuna_tarjeta_anverso')
        if self.cleaned_data.get('vacuna_tarjeta_reverso'):
            instance.vacuna_tarjeta_reverso = self.cleaned_data.get('vacuna_tarjeta_reverso')
        if commit:
            instance.save()
        return instance


class SubFormularioBioseguridad(SubFormularioBase):
    tipo_documento = forms.ChoiceField(
        choices=BioseguridadSalud.TIPO_DOC_CHOICES,
        required=True,
        label="Tipo de Requisito de Bioseguridad",
        widget=forms.Select(attrs={"class": "form-control shadow-sm select-tipo-bioseguridad-js"})
    )
    especificar_tipo = forms.CharField(
        max_length=100,
        required=False,
        label="Especificar Requisito",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm input-letters-only", "placeholder": "Indique el requisito de bioseguridad"})
    )
    institucion_emisora = forms.CharField(
        max_length=120,
        required=False,
        label="Institución / Sanidad Emisora",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm input-letters-only", "placeholder": "Ej: Sanidad / MPPS, INPSASEL, Epidemiología..."})
    )
    nro_registro = forms.CharField(
        max_length=40,
        required=False,
        label="Nº de Registro / Certificado Sanitario",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm", "placeholder": "Ej: CS-2025-8841"})
    )
    fecha_emision = forms.DateField(
        required=False,
        label="Fecha de Emisión",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control shadow-sm"})
    )
    fecha_vencimiento = forms.DateField(
        required=False,
        label="Fecha de Vencimiento",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control shadow-sm"})
    )
    apto_laboral = forms.BooleanField(
        required=False,
        initial=True,
        label="¿Aptitud Médica / Bioseguridad Certificada?",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"})
    )

    class Meta:
        model = BioseguridadSalud
        fields = []

    def clean_especificar_tipo(self):
        tipo = self.cleaned_data.get('tipo_documento')
        esp = self.cleaned_data.get('especificar_tipo')
        if tipo == 'otro':
            if not esp or not esp.strip():
                raise ValidationError("Debe especificar el requisito si seleccionó 'Otro'.")
            esp = esp.strip()
            if len(esp) < 3:
                raise ValidationError("La especificación debe tener al menos 3 caracteres.")
            if esp.isdigit():
                raise ValidationError("La especificación debe contener letras descriptivas.")
        return esp

    def clean_institucion_emisora(self):
        val = self.cleaned_data.get('institucion_emisora')
        return limpiar_texto(
            val,
            msg_numeros="La institución emisora debe contener letras o nombres de institución.",
            maximo=120,
            msg_largo="La institución no puede superar 120 caracteres.",
        )

    def clean_nro_registro(self):
        val = self.cleaned_data.get('nro_registro')
        return limpiar_texto(
            val,
            patron=r"^[A-Za-z0-9\-\.\/\s]+$",
            msg_patron="El número de registro contiene caracteres inválidos.",
            maximo=40,
            msg_largo="El número de registro no puede exceder 40 caracteres.",
        )

    def clean(self):
        cleaned = super().clean()
        f_em = cleaned.get('fecha_emision')
        f_ven = cleaned.get('fecha_vencimiento')
        hoy = date.today()

        if f_em:
            if isinstance(f_em, datetime):
                f_em = f_em.date()
            if f_em > hoy:
                self.add_error('fecha_emision', "La fecha de emisión no puede ser futura.")
            elif f_em.year < 1980:
                self.add_error('fecha_emision', "La fecha de emisión no puede ser anterior a 1980.")

        if f_ven:
            if isinstance(f_ven, datetime):
                f_ven = f_ven.date()
            if f_em and f_ven < f_em:
                self.add_error('fecha_vencimiento', "La fecha de vencimiento no puede ser anterior a la de emisión.")

        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.tipo_documento = self.cleaned_data.get('tipo_documento')
        instance.especificar_tipo = self.cleaned_data.get('especificar_tipo')
        instance.institucion_emisora = self.cleaned_data.get('institucion_emisora')
        instance.nro_registro = self.cleaned_data.get('nro_registro')
        instance.fecha_emision = self.cleaned_data.get('fecha_emision')
        instance.fecha_vencimiento = self.cleaned_data.get('fecha_vencimiento')
        instance.apto_laboral = bool(self.cleaned_data.get('apto_laboral'))
        if commit:
            instance.save()
        return instance
