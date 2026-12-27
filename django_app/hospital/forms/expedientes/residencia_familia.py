import re
from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError

from hospital.forms.expedientes.base import SubFormularioBase
from hospital.models import CargaFamiliar, DotacionSocial, Residencia
from hospital.nucleo.reglas import limpiar_texto


class SubFormularioResidencia(SubFormularioBase):
    direccion = forms.CharField(max_length=250, required=False, widget=forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Dirección completa (Calle, sector, casa/edificio)"}))
    municipio = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Municipio", "pattern": "[A-Za-zÁÉÍÓÚáéíóúÑñÜü\\s\\.\\-]+"}))
    estado = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Estado", "pattern": "[A-Za-zÁÉÍÓÚáéíóúÑñÜü\\s\\.\\-]+"}))
    parroquia = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Parroquia", "pattern": "[A-Za-zÁÉÍÓÚáéíóúÑñÜü\\s\\.\\-]+"}))
    telefono = forms.CharField(required=False, widget=forms.TextInput(attrs={"type": "hidden", "class": "telefono-final"}))

    class Meta:
        model = Residencia
        fields = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and getattr(self.instance, 'pk', None):
            self.fields['telefono'].widget = forms.TextInput(
                attrs={"class": "form-control input-numeric", "maxlength": "15", "placeholder": "Ej: 04121234567"}
            )

    def clean_direccion(self):
        val = self.cleaned_data.get('direccion')
        return limpiar_texto(
            val,
            minimo=5,
            msg_corto="La dirección debe tener al menos 5 caracteres descriptivos.",
            maximo=250,
            msg_largo="La dirección no puede superar 250 caracteres.",
            msg_numeros="La dirección debe contener texto descriptivo (calle, sector, casa), no únicamente números.",
        )

    def clean_municipio(self):
        val = self.cleaned_data.get('municipio')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'municipio', None) == val:
            return val
        return limpiar_texto(
            val,
            maximo=50,
            msg_largo="El municipio no puede superar 50 caracteres.",
            msg_numeros="El municipio no puede ser solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$",
            msg_patron="El municipio solo puede contener letras, espacios y guiones.",
        )

    def clean_estado(self):
        val = self.cleaned_data.get('estado')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'estado', None) == val:
            return val
        return limpiar_texto(
            val,
            maximo=50,
            msg_largo="El estado no puede superar 50 caracteres.",
            msg_numeros="El estado no puede ser solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$",
            msg_patron="El estado solo puede contener letras, espacios y guiones.",
        )

    def clean_parroquia(self):
        val = self.cleaned_data.get('parroquia')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'parroquia', None) == val:
            return val
        return limpiar_texto(
            val,
            maximo=50,
            msg_largo="La parroquia no puede superar 50 caracteres.",
            msg_numeros="La parroquia no puede ser solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$",
            msg_patron="La parroquia solo puede contener letras, espacios y guiones.",
        )

    def clean_telefono(self):
        val = self.cleaned_data.get('telefono')
        if self.instance and getattr(self.instance, 'pk', None) and getattr(self.instance, 'telefono', None) == val:
            return val
        if val:
            val_clean = str(val).strip()
            val_clean = re.sub(r'^\+?58', '0', val_clean)
            val_clean = re.sub(r'[^0-9]', '', val_clean)
            if not val_clean.startswith('0') and len(val_clean) == 10:
                val_clean = '0' + val_clean
            if not val_clean.isdigit():
                raise ValidationError("El número telefónico solo debe contener dígitos numéricos.")
            if len(val_clean) < 7 or len(val_clean) > 15:
                raise ValidationError("El teléfono debe tener entre 7 y 15 dígitos (estándar venezolano: 11 dígitos, ej: 04121234567).")
            if len(val_clean) == 11:
                prefijo = val_clean[:4]
                prefijos_validos = [
                    '0412', '0414', '0424', '0416', '0426',
                    '0212', '0234', '0235', '0238', '0239', '0241', '0242', '0243', '0244', '0245', '0246', '0247', '0248', '0249',
                    '0251', '0252', '0253', '0254', '0255', '0256', '0257', '0258', '0259',
                    '0261', '0262', '0263', '0264', '0265', '0266', '0267', '0268', '0269',
                    '0271', '0272', '0273', '0274', '0275', '0276', '0277', '0278',
                    '0281', '0282', '0283', '0284', '0285', '0286', '0287', '0288', '0289',
                    '0291', '0292', '0293', '0294', '0295'
                ]
                if prefijo not in prefijos_validos:
                    raise ValidationError(f"El prefijo '{prefijo}' no corresponde a un código de área o telefonía móvil reconocido en Venezuela.")
            return val_clean
        return val

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.direccion = self.cleaned_data.get('direccion')
        instance.municipio = self.cleaned_data.get('municipio')
        instance.estado = self.cleaned_data.get('estado')
        instance.parroquia = self.cleaned_data.get('parroquia')
        instance.telefono = self.cleaned_data.get('telefono')
        if commit:
            instance.save()
        return instance


class SubFormularioCargaFamiliar(SubFormularioBase):
    nombres = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Nombres y Apellidos"}))
    cedula = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Cédula del familiar (si posee)", "maxlength": "15"}))
    fecha_nacimiento = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    parentesco = forms.ChoiceField(choices=[('', '--- Seleccione Parentesco ---'), ('padre', 'Padre'), ('madre', 'Madre'), ('hijo', 'Hijo/a'), ('conyuge', 'Cónyuge'), ('hermano', 'Hermano/a'), ('abuelo', 'Abuelo/a'), ('tio', 'Tío/a'), ('sobrino', 'Sobrino/a'), ('suegro', 'Suegro/a'), ('yerno', 'Yerno/Nuera'), ('cuñado', 'Cuñado/a'), ('otro', 'Otro (Especificar)')], required=False, widget=forms.Select(attrs={"class": "form-control toggle-parentesco-trigger"}))
    especificar_parentesco = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"class": "form-control input-parentesco-otro", "disabled": True}))

    class Meta:
        model = CargaFamiliar
        fields = ["parentesco"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.initial.get('parentesco') == 'otro':
            self.fields['especificar_parentesco'].widget.attrs.pop('disabled', None)

    def clean_nombres(self):
        nombres = self.cleaned_data.get('nombres')
        return limpiar_texto(
            nombres,
            minimo=2,
            msg_corto="El nombre del familiar debe tener al menos 2 caracteres.",
            maximo=60,
            msg_largo="El nombre del familiar no puede superar 60 caracteres.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$",
            msg_patron="El nombre del familiar solo puede contener letras y espacios.",
        )

    def clean_cedula(self):
        cedula = self.cleaned_data.get('cedula')
        if cedula:
            cedula_clean = re.sub(r'^[VEve]-?', '', str(cedula)).strip()
            cedula_clean = re.sub(r'[\.\s]', '', cedula_clean)
            if not cedula_clean.isdigit():
                raise forms.ValidationError("La cédula del familiar solo debe contener números positivos.")
            if len(cedula_clean) < 6 or len(cedula_clean) > 9:
                raise forms.ValidationError("La cédula del familiar debe tener entre 6 y 9 dígitos numéricos (ej: 7, 8 o 9 dígitos).")
            return cedula_clean
        return cedula

    def clean_especificar_parentesco(self):
        val = self.cleaned_data.get('especificar_parentesco')
        if val:
            val = str(val).strip()
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \-]+$", val) or val.isdigit():
                raise forms.ValidationError("El parentesco solo debe contener letras y espacios, sin números.")
            if len(val) < 3:
                raise forms.ValidationError("El parentesco debe tener al menos 3 caracteres.")
            return val
        return val

    def clean(self):
        cleaned = super().clean()
        fnac = cleaned.get("fecha_nacimiento")
        if fnac:
            if isinstance(fnac, datetime):
                fnac = fnac.date()
            hoy = date.today()
            if fnac > hoy:
                self.add_error('fecha_nacimiento', f"La fecha de nacimiento ({fnac.strftime('%d/%m/%Y')}) no puede ser posterior a hoy.")
            elif fnac.year < hoy.year - 120:
                self.add_error('fecha_nacimiento', f"La fecha de nacimiento no puede ser anterior a {hoy.year - 120}.")
        if cleaned.get("parentesco") == "otro" and not cleaned.get("especificar_parentesco"):
            self.add_error('especificar_parentesco', "Especifique el parentesco si seleccionó 'Otro'.")
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.nombres = self.cleaned_data.get('nombres')
        instance.cedula = self.cleaned_data.get('cedula')
        instance.fecha_nacimiento = self.cleaned_data.get('fecha_nacimiento')
        instance.parentesco = self.cleaned_data.get('parentesco')
        instance.especificar_parentesco = self.cleaned_data.get('especificar_parentesco')
        if commit:
            instance.save()
        return instance


class SubFormularioDotacionSocial(SubFormularioBase):
    comite_salud = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Comité de salud comunitario"}))
    consejo_comunal = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Consejo comunal de residencia"}))
    pertenece_movimiento = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Movimiento social u organización"}))

    TALLAS_CAMISA_CHOICES = [
        ('', '--- Seleccione Talla de Camisa / Bata ---'),
        ('XS', 'XS (Extra Pequeña)'),
        ('S', 'S (Pequeña)'),
        ('M', 'M (Mediana)'),
        ('L', 'L (Grande)'),
        ('XL', 'XL (Extra Grande)'),
        ('XXL', 'XXL (Doble Extra Grande)'),
        ('XXXL', 'XXXL (Triple Extra Grande)'),
    ]
    talla_camisa = forms.ChoiceField(choices=TALLAS_CAMISA_CHOICES, required=False, widget=forms.Select(attrs={"class": "form-control"}))
    talla_pantalon = forms.CharField(max_length=3, required=False, widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Ej: 32", "maxlength": "3"}))
    talla_calzado = forms.CharField(max_length=3, required=False, widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Ej: 40", "maxlength": "3"}))
    talla_gorra = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Ej: Única o estándar"}))

    class Meta:
        model = DotacionSocial
        fields = []

    def clean_talla_pantalon(self):
        val = self.cleaned_data.get('talla_pantalon')
        if val:
            val_clean = re.sub(r'[^0-9]', '', str(val).strip())
            if not val_clean.isdigit():
                raise ValidationError("La talla de pantalón debe ser un número entero positivo.")
            num = int(val_clean)
            if num < 10 or num > 60:
                raise ValidationError("La talla de pantalón debe estar en un rango razonable entre 10 y 60.")
            return val_clean
        return val

    def clean_talla_calzado(self):
        val = self.cleaned_data.get('talla_calzado')
        if val:
            val_clean = re.sub(r'[^0-9]', '', str(val).strip())
            if not val_clean.isdigit():
                raise ValidationError("La talla de calzado debe ser un número entero positivo.")
            num = int(val_clean)
            if num < 20 or num > 50:
                raise ValidationError("La talla de calzado debe estar en un rango razonable entre 20 y 50.")
            return val_clean
        return val

    def clean_comite_salud(self):
        val = self.cleaned_data.get('comite_salud')
        return limpiar_texto(
            val,
            maximo=80,
            msg_largo="El comité de salud no puede superar 80 caracteres.",
            msg_numeros="El comité de salud debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-]+$",
            msg_patron="El comité de salud contiene caracteres no permitidos.",
        )

    def clean_consejo_comunal(self):
        val = self.cleaned_data.get('consejo_comunal')
        return limpiar_texto(
            val,
            maximo=80,
            msg_largo="El consejo comunal no puede superar 80 caracteres.",
            msg_numeros="El consejo comunal debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-]+$",
            msg_patron="El consejo comunal contiene caracteres no permitidos.",
        )

    def clean_pertenece_movimiento(self):
        val = self.cleaned_data.get('pertenece_movimiento')
        return limpiar_texto(
            val,
            maximo=80,
            msg_largo="El nombre del movimiento no puede superar 80 caracteres.",
            msg_numeros="El nombre del movimiento debe contener letras, no solo números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-]+$",
            msg_patron="El nombre del movimiento contiene caracteres no permitidos.",
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.comite_salud = self.cleaned_data.get('comite_salud')
        instance.consejo_comunal = self.cleaned_data.get('consejo_comunal')
        instance.pertenece_movimiento = self.cleaned_data.get('pertenece_movimiento')
        instance.talla_camisa = self.cleaned_data.get('talla_camisa')
        instance.talla_pantalon = self.cleaned_data.get('talla_pantalon')
        instance.talla_calzado = self.cleaned_data.get('talla_calzado')
        instance.talla_gorra = self.cleaned_data.get('talla_gorra')
        if commit:
            instance.save()
        return instance
