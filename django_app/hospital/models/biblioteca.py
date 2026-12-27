from django.contrib.auth.models import User
from django.db import models


class CategoriaDocumento(models.Model):
    nombre = models.CharField(max_length=100, verbose_name="Nombre de la Carpeta")
    icono = models.CharField(max_length=50, default="fa-folder", verbose_name="Icono FontAwesome")
    descripcion = models.TextField(blank=True)
    activa = models.BooleanField(default=True, db_index=True)
    en_papelera = models.BooleanField(default=False, db_index=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre


class Documento(models.Model):
    categoria = models.ForeignKey(CategoriaDocumento, on_delete=models.SET_NULL, null=True, blank=True, related_name="documentos", db_index=True)
    titulo = models.CharField(max_length=200)
    contenido = models.TextField()
    archivo_adjunto = models.FileField(upload_to='documentos/', null=True, blank=True)
    autor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    en_papelera = models.BooleanField(default=False, db_index=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    @property
    def es_editable(self):
        if self.archivo_adjunto and self.archivo_adjunto.name.lower().endswith(".pdf"):
            return False
        return True

    def __str__(self):
        return self.titulo
