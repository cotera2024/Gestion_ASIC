from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ConfiguracionNotificaciones(models.Model):
    jubilacion_activado = models.BooleanField(default=True)
    jubilacion_cada_dias = models.PositiveIntegerField(
        default=7,
        validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    edad_jubilacion_hombre = models.PositiveIntegerField(
        default=60,
        validators=[MinValueValidator(18), MaxValueValidator(100)]
    )
    edad_jubilacion_mujer = models.PositiveIntegerField(
        default=55,
        validators=[MinValueValidator(18), MaxValueValidator(100)]
    )

    MESES_ANTICIPACION_CHOICES = [
        (1, "1 mes antes"),
        (2, "2 meses antes"),
        (3, "3 meses antes"),
        (6, "6 meses antes (Recomendado)"),
        (9, "9 meses antes"),
        (12, "12 meses antes (1 año)"),
    ]
    jubilacion_previa_activada = models.BooleanField(
        default=True,
        verbose_name="Activar alerta preventiva previa a la jubilación"
    )
    jubilacion_anticipacion_meses = models.PositiveIntegerField(
        default=6,
        choices=MESES_ANTICIPACION_CHOICES,
        validators=[MinValueValidator(1), MaxValueValidator(24)],
        verbose_name="Meses de anticipación para alerta de jubilación"
    )

    reposo_activado = models.BooleanField(default=True)
    reposo_cada_dias = models.PositiveIntegerField(
        default=7,
        validators=[MinValueValidator(1), MaxValueValidator(365)]
    )

    suspendidos_activado = models.BooleanField(default=True)
    suspendidos_cada_dias = models.PositiveIntegerField(
        default=7,
        validators=[MinValueValidator(1), MaxValueValidator(365)]
    )

    cumpleanos_activado = models.BooleanField(default=True)
    cumpleanos_email_activado = models.BooleanField(default=False)
    cumpleanos_email_subject = models.CharField(max_length=255, blank=True, null=True, default="¡Feliz cumpleaños, {nombres}!")
    cumpleanos_email_body = models.TextField(blank=True, null=True, default="Hola {nombres},\n\nHoy cumples {edad} años. Te deseamos un excelente día.\n\nSaludos,\nEl Equipo.")
    cumpleanos_email_attachment_path = models.CharField(max_length=512, blank=True, null=True)
    backup_notificaciones_activado = models.BooleanField(default=True)
    seguridad_notificaciones_activado = models.BooleanField(default=True)
    ultima_revision = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(jubilacion_cada_dias__gte=1) & Q(jubilacion_cada_dias__lte=365),
                name="chk_notif_jubilacion_dias"
            ),
            models.CheckConstraint(
                check=Q(reposo_cada_dias__gte=1) & Q(reposo_cada_dias__lte=365),
                name="chk_notif_reposo_dias"
            ),
            models.CheckConstraint(
                check=Q(suspendidos_cada_dias__gte=1) & Q(suspendidos_cada_dias__lte=365),
                name="chk_notif_suspendidos_dias"
            ),
            models.CheckConstraint(
                check=Q(edad_jubilacion_hombre__gte=18) & Q(edad_jubilacion_hombre__lte=100),
                name="chk_notif_edad_jub_hombre"
            ),
            models.CheckConstraint(
                check=Q(edad_jubilacion_mujer__gte=18) & Q(edad_jubilacion_mujer__lte=100),
                name="chk_notif_edad_jub_mujer"
            ),
            models.CheckConstraint(
                check=Q(jubilacion_anticipacion_meses__gte=1) & Q(jubilacion_anticipacion_meses__lte=24),
                name="chk_notif_jub_anticipacion_meses"
            ),
        ]

    def __str__(self):
        return "Configuración General de Notificaciones"


class Notificacion(models.Model):
    TIPOS = [
        ("jubilacion", "Próxima Jubilación"),
        ("reposo", "Trabajadores en Reposo"),
        ("suspendidos", "Trabajadores Suspendidos"),
        ("cumpleanos", "Cumpleaños"),
        ("backup", "Respaldos del Sistema"),
        ("seguridad", "Seguridad e Incidentes"),
        ("otro", "Otra"),
    ]

    titulo = models.CharField(max_length=255)
    mensaje = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS, db_index=True)
    fecha_creacion = models.DateTimeField(default=timezone.now, db_index=True)
    leido = models.BooleanField(default=False, db_index=True)
    detalle_ids = models.JSONField(null=True, blank=True, default=list)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(tipo__in=["jubilacion", "reposo", "suspendidos", "cumpleanos", "backup", "seguridad", "otro"]),
                name="chk_notificacion_tipo"
            )
        ]

    def __str__(self):
        return f"{self.titulo} - {self.fecha_creacion.date()}"
