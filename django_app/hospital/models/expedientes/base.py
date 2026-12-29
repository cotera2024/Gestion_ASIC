import mimetypes
import os

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Expediente(models.Model):
    CATEGORIAS_CHOICES = [
        ("documentos_identidad", "Documentos de identidad"), ("carnet_patria", "Carnet de la Patria"),
        ("situacion_militar", "Situación Militar"), ("residencia", "Información de residencia"),
        ("datos_bancarios", "Datos Bancarios"), ("recibos_pago", "Histórico de Pagos / Vouchers"),
        ("info_academica", "Información Académica"), ("estatus_legal", "Estatus Legal y Profesional (MPPS)"),
        ("capacitacion", "Capacitación Continua"), ("experiencia", "Experiencia Laboral"),
        ("datos_administrativos", "Formatos Administrativos (Ingreso)"), ("seguridad_social", "Seguridad Social"),
        ("salud_perfil", "Perfil de Salud y Vacunación"),
        ("bioseguridad", "Requisitos de Bioseguridad y Salud Ocupacional"),
        ("declaracion_patrimonio", "Declaración Jurada de Patrimonio (CGR)"),
        ("carga_familiar", "Carga Familiar"),
        ("social_uniforme", "Datos Sociales y Dotación"), ("categoria_personalizada", "Otras Categorías (Personalizado)"),
    ]

    trabajador = models.ForeignKey('Trabajador', on_delete=models.CASCADE, related_name='expedientes')
    categoria = models.CharField(max_length=50, choices=CATEGORIAS_CHOICES, db_index=True)
    anotacion = models.TextField(blank=True, null=True, default="Sin anotación")
    fecha_subida = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(categoria__in=[
                    "documentos_identidad", "carnet_patria", "situacion_militar", "residencia",
                    "datos_bancarios", "recibos_pago", "info_academica", "estatus_legal",
                    "capacitacion", "experiencia", "datos_administrativos", "seguridad_social",
                    "salud_perfil", "bioseguridad", "declaracion_patrimonio",
                    "carga_familiar", "social_uniforme", "categoria_personalizada"
                ]),
                name="chk_expediente_categoria"
            )
        ]

    def __str__(self):
        return f"{self.trabajador} - {self.get_categoria_display()}"


class ArchivoAdicional(models.Model):
    expediente = models.ForeignKey(Expediente, on_delete=models.CASCADE, related_name='archivos_adicionales')
    archivo = models.FileField(upload_to="expedientes_anexos/")
    nombre_original = models.CharField(max_length=255, blank=True)
    tipo_mime = models.CharField(max_length=100, blank=True)
    tamano_kb = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    fecha_carga = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(tamano_kb__gte=0),
                name="chk_archivo_tamano_no_negativo"
            )
        ]

    def save(self, *args, **kwargs):
        if self.archivo:
            if not self.nombre_original:
                self.nombre_original = os.path.basename(getattr(self.archivo, 'name', '') or '')
            mime, _ = mimetypes.guess_type(self.nombre_original or getattr(self.archivo, 'name', ''))
            self.tipo_mime = mime or 'application/octet-stream'
            try:
                if hasattr(self.archivo, 'size') and self.archivo.size:
                    self.tamano_kb = max(1, int(self.archivo.size / 1024))
                elif hasattr(self.archivo, 'storage') and self.archivo.storage.exists(self.archivo.name):
                    self.tamano_kb = int(self.archivo.storage.size(self.archivo.name) / 1024)
            except (OSError, ValueError):
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre_original
