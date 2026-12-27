import re
from datetime import date, datetime

from django import forms
from django.core.exceptions import ValidationError

from hospital.forms.expedientes.base import SubFormularioBase
from hospital.models import CategoriaPersonalizada, DeclaracionPatrimonio
from hospital.nucleo.reglas import limpiar_texto


class SubFormularioDeclaracionPatrimonio(SubFormularioBase):
    tipo_declaracion = forms.ChoiceField(
        choices=DeclaracionPatrimonio.TIPO_DECLARACION_CHOICES,
        required=True,
        label="Tipo de Declaración CGR",
        widget=forms.Select(attrs={"class": "form-control shadow-sm"})
    )
    nro_certificado_cgr = forms.CharField(
        max_length=50,
        required=False,
        label="Nº de Certificado / Comprobante CGR",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm", "placeholder": "Ej: CGR-DJP-2025-0987654"})
    )
    fecha_declaracion = forms.DateField(
        required=False,
        label="Fecha de Presentación ante CGR",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control shadow-sm"})
    )
    ejercicio_fiscal = forms.CharField(
        max_length=4,
        required=False,
        label="Ejercicio Fiscal Declarado (Año)",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm input-numeric", "placeholder": "Ej: 2025", "maxlength": "4"})
    )
    organismo_adscrito = forms.CharField(
        max_length=120,
        required=False,
        label="Órgano / Ente Adscrito",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm input-letters-only", "placeholder": "Ej: MPPS / ASIC / Barrio Adentro"})
    )

    class Meta:
        model = DeclaracionPatrimonio
        fields = []

    def clean_nro_certificado_cgr(self):
        val = self.cleaned_data.get('nro_certificado_cgr')
        if val:
            val = str(val).strip()
            if not re.match(r"^[A-Za-z0-9\-\.\/\s]+$", val):
                raise ValidationError("El certificado CGR solo debe contener letras, números, guiones y barras.")
            if len(val) < 4 or len(val) > 50:
                raise ValidationError("El certificado CGR debe tener entre 4 y 50 caracteres.")
        return val

    def clean_ejercicio_fiscal(self):
        val = self.cleaned_data.get('ejercicio_fiscal')
        if val:
            val_clean = re.sub(r'[^0-9]', '', str(val).strip())
            hoy = date.today()
            if not val_clean.isdigit() or len(val_clean) != 4 or int(val_clean) < 2000 or int(val_clean) > (hoy.year + 1):
                raise ValidationError(f"El ejercicio fiscal debe ser un año válido de 4 dígitos entre 2000 y {hoy.year + 1}.")
            return val_clean
        return val

    def clean_organismo_adscrito(self):
        val = self.cleaned_data.get('organismo_adscrito')
        return limpiar_texto(
            val,
            msg_numeros="El ente adscrito debe contener letras.",
            maximo=120,
            msg_largo="El ente adscrito no puede superar 120 caracteres.",
        )

    def clean(self):
        cleaned = super().clean()
        f_dec = cleaned.get('fecha_declaracion')
        hoy = date.today()

        if f_dec:
            if isinstance(f_dec, datetime):
                f_dec = f_dec.date()
            if f_dec > hoy:
                self.add_error('fecha_declaracion', "La fecha de la declaración no puede ser futura.")
            elif f_dec.year < 2000:
                self.add_error('fecha_declaracion', "La fecha de declaración no puede ser anterior al año 2000.")

        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.tipo_declaracion = self.cleaned_data.get('tipo_declaracion')
        instance.nro_certificado_cgr = self.cleaned_data.get('nro_certificado_cgr')
        instance.fecha_declaracion = self.cleaned_data.get('fecha_declaracion')
        instance.ejercicio_fiscal = self.cleaned_data.get('ejercicio_fiscal')
        instance.organismo_adscrito = self.cleaned_data.get('organismo_adscrito')
        if commit:
            instance.save()
        return instance


class SubFormularioPersonalizado(SubFormularioBase):
    nombre_categoria = forms.CharField(
        max_length=80,
        required=True,
        label="Nombre del Documento / Categoría",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm", "placeholder": "Nombre del documento o categoría"})
    )
    descripcion = forms.CharField(
        max_length=300,
        required=False,
        label="Descripción / Observación",
        widget=forms.Textarea(attrs={"class": "form-control shadow-sm", "rows": 3, "placeholder": "Descripción del documento..."})
    )
    incluir_detalles_formales = forms.BooleanField(
        required=False,
        label="¿Desea incluir detalles formales de control (Fechas, Entidad, Nº de Oficio)?",
        widget=forms.CheckboxInput(attrs={"class": "toggle-detalles-formales-trigger"})
    )
    entidad_emisora = forms.CharField(
        max_length=120,
        required=False,
        label="Entidad u Organismo Emisor",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm input-letters-only", "placeholder": "Ej: Alcaldía, MPPS, Colegio, Instituto..."})
    )
    nro_control_oficio = forms.CharField(
        max_length=50,
        required=False,
        label="Nº de Control u Oficio",
        widget=forms.TextInput(attrs={"class": "form-control shadow-sm", "placeholder": "Ej: OF-2025-0042 o Memorándum Nº 12"})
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

    class Meta:
        model = CategoriaPersonalizada
        fields = []

    def clean_nombre_categoria(self):
        val = self.cleaned_data.get('nombre_categoria')
        return limpiar_texto(
            val,
            minimo=2,
            msg_corto="El nombre de la categoría debe tener al menos 2 caracteres.",
            maximo=80,
            msg_largo="El nombre de la categoría no puede superar 80 caracteres.",
            msg_numeros="El nombre de la categoría debe contener letras descriptivas, no únicamente números.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9 \.\,\-\(\)\/\:\°\#]+$",
            msg_patron="El nombre de la categoría contiene caracteres no permitidos.",
        )

    def clean_descripcion(self):
        val = self.cleaned_data.get('descripcion')
        return limpiar_texto(
            val,
            maximo=300,
            msg_largo="La descripción no puede superar 300 caracteres.",
        )

    def clean_entidad_emisora(self):
        val = self.cleaned_data.get('entidad_emisora')
        return limpiar_texto(
            val,
            msg_numeros="La entidad emisora debe contener letras o nombres de institución.",
            maximo=120,
            msg_largo="La entidad emisora no puede superar 120 caracteres.",
        )

    def clean_nro_control_oficio(self):
        val = self.cleaned_data.get('nro_control_oficio')
        return limpiar_texto(
            val,
            patron=r"^[A-Za-z0-9\-\.\/\s]+$",
            msg_patron="El número de control u oficio contiene caracteres no permitidos.",
            maximo=50,
            msg_largo="El número de control u oficio no puede superar 50 caracteres.",
        )

    def clean(self):
        cleaned = super().clean()
        if self.instance:
            self.instance.nombre_categoria = cleaned.get('nombre_categoria')
            self.instance.descripcion = cleaned.get('descripcion')
            self.instance.incluir_detalles_formales = bool(cleaned.get('incluir_detalles_formales'))
            self.instance.entidad_emisora = cleaned.get('entidad_emisora')
            self.instance.nro_control_oficio = cleaned.get('nro_control_oficio')
            self.instance.fecha_emision = cleaned.get('fecha_emision')
            self.instance.fecha_vencimiento = cleaned.get('fecha_vencimiento')

        f_em = cleaned.get('fecha_emision')
        f_ven = cleaned.get('fecha_vencimiento')
        hoy = date.today()

        if f_em:
            if isinstance(f_em, datetime):
                f_em = f_em.date()
            if f_em > hoy:
                self.add_error('fecha_emision', "La fecha de emisión no puede ser futura.")
            elif f_em.year < 1970:
                self.add_error('fecha_emision', "La fecha de emisión no puede ser anterior a 1970.")

        if f_ven:
            if isinstance(f_ven, datetime):
                f_ven = f_ven.date()
            if f_em and f_ven < f_em:
                self.add_error('fecha_vencimiento', "La fecha de vencimiento no puede ser anterior a la fecha de emisión.")

        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.nombre_categoria = self.cleaned_data.get('nombre_categoria')
        instance.descripcion = self.cleaned_data.get('descripcion')
        instance.incluir_detalles_formales = bool(self.cleaned_data.get('incluir_detalles_formales'))
        instance.entidad_emisora = self.cleaned_data.get('entidad_emisora')
        instance.nro_control_oficio = self.cleaned_data.get('nro_control_oficio')
        instance.fecha_emision = self.cleaned_data.get('fecha_emision')
        instance.fecha_vencimiento = self.cleaned_data.get('fecha_vencimiento')
        if commit:
            instance.save()
        return instance
