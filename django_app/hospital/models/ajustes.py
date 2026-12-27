import os
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class ClientSettings(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='client_settings')
    api_key_encrypted = models.TextField(blank=True, null=True)
    endpoint = models.URLField(
        default="https://api.groq.com/openai/v1/chat/completions",
        blank=True,
        null=True,
        help_text="URL del endpoint de inferencia de la IA"
    )
    ia_model = models.CharField(
        max_length=150,
        blank=True,
        null=True,
        default="llama-3.3-70b-versatile",
        help_text="Nombre del modelo de IA (ej: deepseek-chat, llama-3.3-70b-versatile, gpt-4o-mini)"
    )
    smtp_email = models.EmailField(blank=True, null=True)
    smtp_password_encrypted = models.TextField(blank=True, null=True)
    receiving_users = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Settings de {self.user.username}"


class PerfilSeguridadUsuario(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='perfil_seguridad')
    pregunta_1 = models.CharField(max_length=255, blank=True, null=True)
    respuesta_1_hash = models.CharField(max_length=128, blank=True, null=True)
    pregunta_2 = models.CharField(max_length=255, blank=True, null=True)
    respuesta_2_hash = models.CharField(max_length=128, blank=True, null=True)
    recovery_key_hash = models.CharField(max_length=128, blank=True, null=True)
    recovery_key_created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Perfil de Seguridad de {self.user.username}"


class ConfiguracionPlantel(models.Model):
    nombre_plantel = models.CharField(max_length=200, default="Sistema ASIC")
    direccion = models.TextField()
    municipio = models.CharField(max_length=200)
    parroquia = models.CharField(max_length=200)
    estado = models.CharField(max_length=200, blank=True)
    rif = models.CharField(max_length=50)

    director_nombre = models.CharField(max_length=200)
    director_cargo = models.CharField(max_length=200)
    director_cedula = models.CharField(max_length=20)

    talento_nombre = models.CharField(max_length=200)
    talento_cargo = models.CharField(max_length=200)
    talento_cedula = models.CharField(max_length=20)

    logo_izq = models.ImageField(upload_to="logos/", blank=True, null=True)
    logo_centro = models.ImageField(upload_to="logos/", blank=True, null=True)
    logo_der = models.ImageField(upload_to="logos/", blank=True, null=True)
    sello = models.ImageField(upload_to="sellos/", blank=True, null=True)
    foto_plantel = models.ImageField(upload_to="fondos/", blank=True, null=True)
    pie_texto = models.CharField(max_length=200, blank=True)
    sueldo = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal('0.00'))]
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(sueldo__gte=0) | Q(sueldo__isnull=True),
                name="chk_plantel_sueldo_no_negativo"
            )
        ]

    def __str__(self):
        return "Configuración General del Plantel"


def ruta_fondo_usuario(instancia, nombre):
    ext = os.path.splitext(nombre or "")[1].lower()
    if ext not in (".avif", ".webp", ".jpg", ".jpeg", ".png"):
        ext = ".avif"
    return f"fondos_usuario/{uuid.uuid4().hex}{ext}"


class PreferenciasUsuario(models.Model):

    MODOS = [("claro", "Claro"), ("oscuro", "Oscuro"), ("auto", "Automático")]
    PALETAS = [
        ("clasico", "Clásico"),
        ("oceano", "Océano"),
        ("esmeralda", "Esmeralda"),
        ("atardecer", "Atardecer"),
        ("grafito", "Grafito"),
        ("vinotinto", "Vinotinto"),
        ("indigo", "Índigo"),
        ("petroleo", "Petróleo"),
    ]
    DISTRIBUCIONES = [
        ("clasica", "Barra superior"),
        ("iconos_derecha", "Iconos a la derecha"),
        ("inferior", "Barra inferior"),
        ("tarjetas", "Tarjetas"),
        ("lateral_izquierda", "Menú a la izquierda"),
        ("lateral_derecha", "Menú a la derecha"),
    ]
    DISTRIBUCIONES_MOVIL = [("clasica", "Barra inferior"), ("tarjetas", "Tarjetas")]
    ESQUINAS = [
        ("sobrio", "Sobrio"),
        ("estandar", "Estándar"),
        ("suave", "Suave"),
    ]
    ESCALAS_TEXTO = [
        ("pequeno", "Compacto"),
        ("normal", "Normal"),
        ("grande", "Grande"),
    ]
    PANTALLAS_INICIO = [
        ("admin-dashboard", "Panel de Inicio"),
        ("listar_trabajadores", "Listado de Trabajadores"),
        ("dashboard_reportes", "Reportes y Estadísticas"),
        ("planillas_completas", "Biblioteca de Planillas"),
        ("biblioteca", "Biblioteca de Documentos"),
        ("notificaciones", "Bandeja de Notificaciones"),
    ]
    PANTALLAS_SOLO_ADMIN = {"notificaciones"}

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preferencias")
    modo = models.CharField(max_length=10, choices=MODOS, default="claro")
    paleta = models.CharField(max_length=15, choices=PALETAS, default="clasico")
    distribucion = models.CharField(max_length=20, choices=DISTRIBUCIONES, default="clasica")
    distribucion_movil = models.CharField(max_length=20, choices=DISTRIBUCIONES_MOVIL, default="clasica")
    esquinas = models.CharField(max_length=12, choices=ESQUINAS, default="estandar")
    escala_texto = models.CharField(max_length=12, choices=ESCALAS_TEXTO, default="normal")
    alto_contraste = models.BooleanField(default=False)
    pantalla_inicio = models.CharField(max_length=30, choices=PANTALLAS_INICIO, default="admin-dashboard")
    sonido = models.BooleanField(default=True)
    reducir_animaciones = models.BooleanField(default=False)
    fondo = models.ImageField(upload_to=ruta_fondo_usuario, blank=True, null=True)
    fondo_movil = models.ImageField(upload_to=ruta_fondo_usuario, blank=True, null=True)

    def __str__(self):
        return f"Preferencias del usuario {self.user_id}"
