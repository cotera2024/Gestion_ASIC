import os

from django import forms
from tinymce.widgets import TinyMCE

from hospital.forms.base import MAX_CONTENIDO_ENRIQUECIDO, TopesDeTextoMixin
from hospital.models import CategoriaDocumento, Documento
from hospital.nucleo.reglas import limpiar_texto
from hospital.servicios.biblioteca.sanitizador import sanitizar_html_documento
from hospital.validacion_archivos import validar_contenido_archivo


class CategoriaForm(TopesDeTextoMixin, forms.ModelForm):
    TOPES = {"descripcion": 500}

    class Meta:
        model = CategoriaDocumento
        fields = ['nombre', 'descripcion']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Protocolos COVID'}),
            'descripcion': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Breve descripción...'}),
        }

    def clean_nombre(self):
        nombre = self.cleaned_data.get('nombre', '')
        return limpiar_texto(
            nombre,
            minimo=2,
            msg_corto="El nombre de la categoría debe tener al menos 2 caracteres.",
            maximo=100,
            msg_largo="El nombre de la categoría no puede superar 100 caracteres.",
        )


class DocumentoForm(TopesDeTextoMixin, forms.ModelForm):
    TOPES = {"contenido": MAX_CONTENIDO_ENRIQUECIDO}
    contenido = forms.CharField(
        widget=TinyMCE(
            attrs={'cols': 80, 'rows': 30}
        ),
        required=False
    )

    class Meta:
        model = Documento
        fields = ['titulo', 'categoria', 'contenido', 'archivo_adjunto']
        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Informe Médico...'}),
            'categoria': forms.Select(attrs={'class': 'form-select'}),
            'archivo_adjunto': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['categoria'].queryset = CategoriaDocumento.objects.filter(
            activa=True, en_papelera=False
        ).order_by('nombre')

    def clean_contenido(self):
        return sanitizar_html_documento(self.cleaned_data.get('contenido', ''))

    def clean_titulo(self):
        titulo = self.cleaned_data.get('titulo', '')
        return limpiar_texto(
            titulo,
            minimo=3,
            msg_corto="El título debe tener al menos 3 caracteres.",
            maximo=200,
            msg_largo="El título no puede superar 200 caracteres.",
        )

    def clean_archivo_adjunto(self):
        archivo = self.cleaned_data.get('archivo_adjunto')
        if archivo:
            if archivo.size > 25 * 1024 * 1024:
                raise forms.ValidationError(f"El archivo adjunto supera el límite de 25 MB (tamaño: {round(archivo.size / (1024*1024), 2)} MB).")
            ext = os.path.splitext(archivo.name)[1].lower()
            peligrosas = {'.exe', '.bat', '.cmd', '.sh', '.php', '.py', '.js', '.vbs', '.msi', '.scr', '.com', '.pif'}
            if ext in peligrosas:
                raise forms.ValidationError(f"Por motivos de seguridad, no se permiten archivos ejecutables o scripts ({ext}).")
            validar_contenido_archivo(archivo, "El archivo adjunto")
        return archivo
