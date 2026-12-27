import re
from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError

from hospital.forms.expedientes.base import SubFormularioBase
from hospital.models import Capacitacion, EstatusLegalProfesional, InfoAcademica
from hospital.nucleo.reglas import limpiar_texto


class SubFormularioInfoAcademica(SubFormularioBase):
    institucion = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Universidad / Institución"}))
    titulo_obtenido = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Título obtenido"}))
    fecha_graduacion = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))

    class Meta:
        model = InfoAcademica
        fields = []

    def clean_institucion(self):
        val = self.cleaned_data.get('institucion')
        return limpiar_texto(
            val,
            maximo=100,
            msg_largo="El nombre de la institución no puede superar 100 caracteres.",
            msg_numeros="El nombre de la institución debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-\'\"]+$",
            msg_patron="El nombre de la institución contiene caracteres no permitidos.",
        )

    def clean_titulo_obtenido(self):
        val = self.cleaned_data.get('titulo_obtenido')
        return limpiar_texto(
            val,
            maximo=100,
            msg_largo="El título obtenido no puede superar 100 caracteres.",
            msg_numeros="El título obtenido debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-]+$",
            msg_patron="El título obtenido contiene caracteres no permitidos.",
        )

    def clean_fecha_graduacion(self):
        fecha = self.cleaned_data.get('fecha_graduacion')
        if fecha:
            if isinstance(fecha, datetime):
                fecha = fecha.date()
            hoy = date.today()
            if fecha > hoy:
                raise ValidationError(f"La fecha de graduación ({fecha.strftime('%d/%m/%Y')}) no puede ser futura (posterior a hoy).")
            if fecha.year < 1940:
                raise ValidationError("La fecha de graduación no puede ser anterior al año 1940.")
        return fecha

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.institucion = self.cleaned_data.get('institucion')
        instance.titulo_obtenido = self.cleaned_data.get('titulo_obtenido')
        instance.fecha_graduacion = self.cleaned_data.get('fecha_graduacion')
        if commit:
            instance.save()
        return instance


class SubFormularioEstatusLegal(SubFormularioBase):
    matricula_mpps = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nº Matrícula Sanitaria MPPS"}))
    colegio_profesional = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Colegio Profesional"}))
    nro_colegiado = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nº de Colegiado"}))
    cumple_articulo_8 = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))
    fecha_carta_conducta = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    codigo_antecedentes = forms.CharField(max_length=30, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Código Certificación MIJP"}))

    class Meta:
        model = EstatusLegalProfesional
        fields = []

    def clean_matricula_mpps(self):
        val = self.cleaned_data.get('matricula_mpps')
        if val:
            val = str(val).strip().upper()
            val_clean = re.sub(r'\s+', '', val)
            if not re.match(r"^[A-Z0-9\-\/]+$", val_clean):
                raise ValidationError("La matrícula MPPS solo debe contener letras, números, guiones y barras diagonales.")
            if len(val_clean) > 20:
                raise ValidationError("La matrícula MPPS no puede superar 20 caracteres.")
            return val_clean
        return val

    def clean_nro_colegiado(self):
        val = self.cleaned_data.get('nro_colegiado')
        if val:
            val = str(val).strip().upper()
            val_clean = re.sub(r'\s+', '', val)
            if not re.match(r"^[A-Z0-9\-\/]+$", val_clean):
                raise ValidationError("El número de colegiado solo debe contener letras, números, guiones y barras diagonales.")
            if len(val_clean) > 20:
                raise ValidationError("El número de colegiado no puede superar 20 caracteres.")
            return val_clean
        return val

    def clean_colegio_profesional(self):
        val = self.cleaned_data.get('colegio_profesional')
        return limpiar_texto(
            val,
            maximo=80,
            msg_largo="El colegio profesional no puede superar 80 caracteres.",
            msg_numeros="El nombre del colegio profesional debe contener letras, no únicamente números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\,\-]+$",
            msg_patron="El nombre del colegio profesional solo puede contener letras y espacios.",
        )

    def clean_codigo_antecedentes(self):
        val = self.cleaned_data.get('codigo_antecedentes')
        return limpiar_texto(
            val,
            maximo=30,
            msg_largo="El código de antecedentes no puede superar 30 caracteres.",
        )

    def clean_fecha_carta_conducta(self):
        fecha = self.cleaned_data.get('fecha_carta_conducta')
        if fecha:
            if isinstance(fecha, datetime):
                fecha = fecha.date()
            hoy = date.today()
            if fecha > hoy:
                raise ValidationError(f"La fecha de la carta de buena conducta ({fecha.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            if fecha.year < 1970:
                raise ValidationError("La fecha de la carta de buena conducta no puede ser anterior a 1970.")
        return fecha

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.matricula_mpps = self.cleaned_data.get('matricula_mpps')
        instance.colegio_profesional = self.cleaned_data.get('colegio_profesional')
        instance.nro_colegiado = self.cleaned_data.get('nro_colegiado')
        instance.cumple_articulo_8 = self.cleaned_data.get('cumple_articulo_8')
        instance.fecha_carta_conducta = self.cleaned_data.get('fecha_carta_conducta')
        instance.codigo_antecedentes = self.cleaned_data.get('codigo_antecedentes')
        if commit:
            instance.save()
        return instance


class SubFormularioCapacitacion(SubFormularioBase):
    nombre_actividad = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nombre del curso / taller"}))
    institucion = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Institución emisora"}))
    horas_academicas = forms.IntegerField(required=False, widget=forms.NumberInput(attrs={"class": "form-control input-numeric", "placeholder": "Total horas", "min": "1", "max": "10000"}))
    fecha_realizacion = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))

    class Meta:
        model = Capacitacion
        fields = []

    def clean_nombre_actividad(self):
        val = self.cleaned_data.get('nombre_actividad')
        return limpiar_texto(
            val,
            maximo=100,
            msg_largo="El nombre de la actividad no puede superar 100 caracteres.",
            msg_numeros="El nombre de la actividad debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-\:\(\)\'\"]+$",
            msg_patron="El nombre de la actividad contiene caracteres no permitidos.",
        )

    def clean_institucion(self):
        val = self.cleaned_data.get('institucion')
        return limpiar_texto(
            val,
            maximo=100,
            msg_largo="La institución no puede superar 100 caracteres.",
            msg_numeros="La institución debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-\:\(\)\'\"]+$",
            msg_patron="La institución contiene caracteres no permitidos.",
        )

    def clean_fecha_realizacion(self):
        fecha = self.cleaned_data.get('fecha_realizacion')
        if fecha:
            if isinstance(fecha, datetime):
                fecha = fecha.date()
            hoy = date.today()
            if fecha > hoy:
                raise ValidationError(f"La fecha de realización ({fecha.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            if fecha.year < 1950:
                raise ValidationError("La fecha de realización del curso no puede ser anterior a 1950.")
        return fecha

    def clean_horas_academicas(self):
        horas = self.cleaned_data.get('horas_academicas')
        if horas is not None:
            if horas <= 0:
                raise forms.ValidationError("Las horas académicas deben ser un valor entero positivo mayor a 0.")
            if horas > 10000:
                raise forms.ValidationError("Las horas académicas no pueden superar 10,000.")
        return horas

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.nombre_actividad = self.cleaned_data.get('nombre_actividad')
        instance.institucion = self.cleaned_data.get('institucion')
        instance.horas_academicas = self.cleaned_data.get('horas_academicas')
        instance.fecha_realizacion = self.cleaned_data.get('fecha_realizacion')
        if commit:
            instance.save()
        return instance
