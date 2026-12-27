from django.db import models
from django.utils import timezone


class Carpeta(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, null=True)
    icono = models.CharField(max_length=50, default='fa-folder')
    fecha_creacion = models.DateTimeField(default=timezone.now)
    en_papelera = models.BooleanField(default=False, db_index=True)

    def __str__(self):
        return self.nombre


class PlanillaDinamica(models.Model):
    nombre = models.CharField(max_length=100)
    campos = models.JSONField()
    fecha_creacion = models.DateTimeField(default=timezone.now)
    carpeta = models.ForeignKey(Carpeta, on_delete=models.SET_NULL, null=True, blank=True, related_name='planillas')
    en_papelera = models.BooleanField(default=False, db_index=True)

    def __str__(self):
        return self.nombre


class RespuestaPlanilla(models.Model):
    planilla = models.ForeignKey('PlanillaDinamica', on_delete=models.CASCADE, db_index=True)
    datos = models.JSONField()
    fecha_respuesta = models.DateTimeField(default=timezone.now, db_index=True)

    def __str__(self):
        return f"Respuestas de {self.planilla.nombre} ({self.fecha_respuesta.date()})"
