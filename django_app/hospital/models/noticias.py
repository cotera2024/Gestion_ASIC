import os

from django.db import models
from django.db.models import Q

from hospital.models.validadores import validar_archivo_comentario

EXTENSIONES_IMAGEN_NOTICIA = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif'}


class Noticia(models.Model):
    titulo = models.CharField(max_length=200)
    contenido = models.TextField()
    fecha_publicacion = models.DateTimeField(auto_now_add=True, db_index=True)
    activo = models.BooleanField(default=True, db_index=True)
    planilla_asociada = models.ForeignKey('PlanillaDinamica', on_delete=models.SET_NULL, null=True, blank=True, related_name='noticias_vinculadas')

    class Meta:
        indexes = [
            models.Index(fields=['activo', 'fecha_publicacion'], name='noticia_activo_fecha_idx'),
        ]
        ordering = ['-fecha_publicacion']

    def __str__(self):
        return self.titulo

    @property
    def json_campos(self):
        if self.planilla_asociada and self.planilla_asociada.campos:
            if isinstance(self.planilla_asociada.campos, str):
                return self.planilla_asociada.campos
            from hospital.nucleo.json_rapido import a_json
            return a_json(self.planilla_asociada.campos)
        return "[]"


class ImagenNoticia(models.Model):
    noticia = models.ForeignKey(Noticia, on_delete=models.CASCADE, related_name='imagenes')
    imagen = models.ImageField(upload_to="imagenes_noticias/%Y/%m/")
    def __str__(self):
        return f"Imagen para {self.noticia.titulo}"


class ArchivoNoticia(models.Model):
    noticia = models.ForeignKey(Noticia, on_delete=models.CASCADE, related_name='archivos')
    archivo = models.FileField(upload_to="archivos_noticias/%Y/%m/")
    def __str__(self):
        return f"Archivo para {self.noticia.titulo}"


class Comentario(models.Model):
    noticia = models.ForeignKey(Noticia, related_name="comentarios", on_delete=models.CASCADE)
    nombre = models.CharField(max_length=100)
    contenido = models.TextField()
    archivo = models.FileField(upload_to='comentarios_archivos/', null=True, blank=True, validators=[validar_archivo_comentario])
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]
        indexes = [
            models.Index(fields=['noticia', 'creado'], name='comentario_noticia_creado_idx'),
        ]

    @property
    def es_imagen(self):
        if not self.archivo:
            return False
        ext = os.path.splitext(self.archivo.name)[1].lower()
        return ext in EXTENSIONES_IMAGEN_NOTICIA

    def __str__(self):
        return f"Comentario de {self.nombre} en {self.noticia.titulo}"


class Respuesta(models.Model):
    comentario = models.ForeignKey(Comentario, related_name="respuestas", on_delete=models.CASCADE)
    nombre = models.CharField(max_length=100)
    contenido = models.TextField()
    archivo = models.FileField(upload_to='respuestas_archivos/', null=True, blank=True, validators=[validar_archivo_comentario])
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["creado"]
        indexes = [
            models.Index(fields=['comentario', 'creado'], name='respuesta_coment_creado_idx'),
        ]

    @property
    def es_imagen(self):
        if not self.archivo:
            return False
        ext = os.path.splitext(self.archivo.name)[1].lower()
        return ext in EXTENSIONES_IMAGEN_NOTICIA

    def __str__(self):
        return f"Respuesta de {self.nombre} a comentario {self.comentario.id}"


class Reaccion(models.Model):
    # Se quitaron los emojis de las etiquetas porque no resultan profesionales ni
    # necesarios en este sistema institucional; las claves siguen iguales por si en
    # el futuro se decide volver a mostrarlos en la interfaz.
    TIPOS = [
        ('like', 'Me gusta'), ('love', 'Me encanta'), ('haha', 'Me divierte'),
        ('wow', 'Me asombra'), ('sad', 'Me entristece'), ('angry', 'Me enoja'),
    ]
    noticia = models.ForeignKey(Noticia, on_delete=models.CASCADE, related_name='reacciones')
    session_id = models.CharField(max_length=255)
    tipo = models.CharField(max_length=10, choices=TIPOS)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('noticia', 'session_id')
        indexes = [
            models.Index(fields=['noticia', 'tipo'], name='reaccion_noticia_tipo_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                check=Q(tipo__in=['like', 'love', 'haha', 'wow', 'sad', 'angry']),
                name="chk_reaccion_tipo"
            )
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} en {self.noticia.titulo} (sesión: {self.session_id[:8]}...)"
