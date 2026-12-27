import re
from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError

from hospital.forms.expedientes.base import SubFormularioBase
from hospital.models import DatosAdministrativos, DatosBancarios, ExperienciaLaboral, SeguridadSocial
from hospital.nucleo.reglas import limpiar_texto


class SubFormularioDatosBancarios(SubFormularioBase):
    especificar_banco = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control input-banco-otro", "disabled": True}))
    numero_cuenta = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control input-numeric", "maxlength": "24", "placeholder": "20 dígitos exactos"}))

    BANCOS_VENEZUELA = [
        ('', '--- Seleccione Banco ---'),
        ('0102', '0102 - Banco de Venezuela'),
        ('0105', '0105 - Banco Mercantil'),
        ('0108', '0108 - Banco Provincial'),
        ('0134', '0134 - Banesco'),
        ('0114', '0114 - Bancaribe'),
        ('0115', '0115 - Banco Exterior'),
        ('0128', '0128 - Banco Caroní'),
        ('0137', '0137 - Sofitasa'),
        ('0138', '0138 - Banco Plaza'),
        ('0151', '0151 - BFC Banco Fondo Común'),
        ('0156', '0156 - 100% Banco'),
        ('0157', '0157 - Del Sur'),
        ('0163', '0163 - Banco del Tesoro'),
        ('0166', '0166 - Banco Agrícola de Venezuela'),
        ('0168', '0168 - Bancrecer'),
        ('0169', '0169 - Mi Banco'),
        ('0171', '0171 - Banco Activo'),
        ('0172', '0172 - Bancamiga'),
        ('0174', '0174 - Banplus'),
        ('0175', '0175 - Banco Bicentenario'),
        ('0177', '0177 - Banfanb'),
        ('0191', '0191 - BNC Nacional de Crédito'),
        ('otro', 'Otro (Especificar)'),
    ]

    banco = forms.ChoiceField(choices=BANCOS_VENEZUELA, required=False, widget=forms.Select(attrs={"class": "form-control toggle-banco-trigger"}))
    tipo_cuenta = forms.ChoiceField(choices=[('', '--- Seleccione ---'), ('ahorro', 'Ahorro'), ('corriente', 'Corriente')], required=False, widget=forms.Select(attrs={"class": "form-control"}))

    class Meta:
        model = DatosBancarios
        fields = ["banco", "tipo_cuenta"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.initial.get('banco') == 'otro':
            self.fields['especificar_banco'].widget.attrs.pop('disabled', None)

    def clean_numero_cuenta(self):
        cuenta = self.cleaned_data.get("numero_cuenta")
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'numero_cuenta', None) == cuenta:
            return cuenta
        if cuenta:
            cuenta_clean = re.sub(r'[^0-9]', '', str(cuenta).strip())
            if not cuenta_clean.isdigit():
                raise ValidationError("El número de cuenta bancaria solo debe contener dígitos numéricos.")
            if len(cuenta_clean) != 20:
                raise ValidationError(f"La cuenta bancaria venezolana (SUDEBAN) debe tener exactamente 20 dígitos numéricos (se ingresaron {len(cuenta_clean)} dígitos).")
            return cuenta_clean
        return cuenta

    def clean(self):
        cleaned = super().clean()
        banco = cleaned.get('banco')
        especificar = cleaned.get('especificar_banco')
        cuenta = cleaned.get('numero_cuenta')
        if banco == 'otro':
            if not especificar or not str(especificar).strip():
                self.add_error('especificar_banco', "Debe especificar el nombre de la entidad bancaria.")
            elif not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\-]+$", str(especificar).strip()):
                self.add_error('especificar_banco', "El nombre del banco contiene caracteres no permitidos.")
        elif banco and cuenta and len(cuenta) == 20:
            if not cuenta.startswith(banco):
                self.add_error('numero_cuenta', f"El número de cuenta ingresado inicia con '{cuenta[:4]}', lo cual no coincide con el código del banco seleccionado ({banco}).")
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.banco = self.cleaned_data.get('banco')
        instance.especificar_banco = self.cleaned_data.get('especificar_banco')
        instance.numero_cuenta = self.cleaned_data.get('numero_cuenta')
        instance.tipo_cuenta = self.cleaned_data.get('tipo_cuenta')
        if commit:
            instance.save()
        return instance


class SubFormularioExperiencia(SubFormularioBase):
    empresa = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Empresa o Institución"}))
    cargo = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Cargo desempeñado"}))
    fecha_inicio = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    fecha_fin = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))

    class Meta:
        model = ExperienciaLaboral
        fields = []

    def clean_empresa(self):
        val = self.cleaned_data.get('empresa')
        return limpiar_texto(
            val,
            maximo=100,
            msg_largo="El nombre de la empresa no puede superar 100 caracteres.",
            msg_numeros="El nombre de la empresa debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-\:\(\)\'\"]+$",
            msg_patron="El nombre de la empresa contiene caracteres no permitidos.",
        )

    def clean_cargo(self):
        val = self.cleaned_data.get('cargo')
        return limpiar_texto(
            val,
            maximo=80,
            msg_largo="El cargo no puede superar 80 caracteres.",
            msg_numeros="El cargo debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-]+$",
            msg_patron="El cargo contiene caracteres no permitidos.",
        )

    def clean(self):
        cleaned = super().clean()
        inicio = cleaned.get("fecha_inicio")
        fin = cleaned.get("fecha_fin")
        hoy = date.today()
        if inicio:
            if isinstance(inicio, datetime):
                inicio = inicio.date()
            if inicio > hoy:
                self.add_error('fecha_inicio', f"La fecha de inicio laboral ({inicio.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            elif inicio.year < 1950:
                self.add_error('fecha_inicio', "La fecha de inicio no puede ser anterior al año 1950.")
        if fin:
            if isinstance(fin, datetime):
                fin = fin.date()
            if fin > hoy:
                self.add_error('fecha_fin', f"La fecha de egreso laboral ({fin.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            elif fin.year < 1950:
                self.add_error('fecha_fin', "La fecha de fin no puede ser anterior al año 1950.")
        if inicio and fin and inicio > fin:
            self.add_error('fecha_fin', "La fecha de egreso/fin no puede ser anterior a la fecha de inicio.")
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.empresa = self.cleaned_data.get('empresa')
        instance.cargo = self.cleaned_data.get('cargo')
        instance.fecha_inicio = self.cleaned_data.get('fecha_inicio')
        instance.fecha_fin = self.cleaned_data.get('fecha_fin')
        if commit:
            instance.save()
        return instance


class SubFormularioDatosAdministrativos(SubFormularioBase):
    tiene_fp020 = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))
    tiene_djp = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))
    fecha_toma_posesion = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))

    class Meta:
        model = DatosAdministrativos
        fields = []

    def clean_fecha_toma_posesion(self):
        fecha = self.cleaned_data.get('fecha_toma_posesion')
        if fecha:
            if isinstance(fecha, datetime):
                fecha = fecha.date()
            hoy = date.today()
            if fecha > hoy:
                raise ValidationError(f"La fecha de toma de posesión ({fecha.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            if fecha.year < 1950:
                raise ValidationError("La fecha de toma de posesión no puede ser anterior al año 1950.")
        return fecha

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.tiene_fp020 = self.cleaned_data.get('tiene_fp020')
        instance.tiene_djp = self.cleaned_data.get('tiene_djp')
        instance.fecha_toma_posesion = self.cleaned_data.get('fecha_toma_posesion')
        if commit:
            instance.save()
        return instance


class SubFormularioSeguridadSocial(SubFormularioBase):
    numero_ivss = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Número IVSS (solo dígitos)", "maxlength": "20"}))
    fecha_afiliacion = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))

    class Meta:
        model = SeguridadSocial
        fields = []

    def clean_numero_ivss(self):
        val = self.cleaned_data.get('numero_ivss')
        if val:
            val_clean = re.sub(r'[^0-9]', '', str(val).strip())
            if not val_clean.isdigit():
                raise ValidationError("El número IVSS solo debe contener dígitos numéricos.")
            if len(val_clean) < 6 or len(val_clean) > 20:
                raise ValidationError("El número IVSS debe contener entre 6 y 20 dígitos numéricos.")
            return val_clean
        return val

    def clean_fecha_afiliacion(self):
        fecha = self.cleaned_data.get('fecha_afiliacion')
        if fecha:
            if isinstance(fecha, datetime):
                fecha = fecha.date()
            hoy = date.today()
            if fecha > hoy:
                raise ValidationError(f"La fecha de afiliación al IVSS ({fecha.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            if fecha.year < 1944:
                raise ValidationError("La fecha de afiliación no puede ser anterior a 1944 (año de promulgación de la Seguridad Social en Venezuela).")
        return fecha

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.numero_ivss = self.cleaned_data.get('numero_ivss')
        instance.fecha_afiliacion = self.cleaned_data.get('fecha_afiliacion')
        if commit:
            instance.save()
        return instance
