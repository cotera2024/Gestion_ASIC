import logging

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from hospital.models import ArchivoNoticia, Comentario, ImagenNoticia, Noticia, Reaccion, Respuesta
from hospital.servicios.noticias.comentarios import invalidar_cache_comentarios
from hospital.servicios.noticias.portal import invalidar_cache_noticias
from hospital.signals.base import _al_confirmar

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Noticia)
def invalida_cache_noticia_save(sender, instance, created, **kwargs):
    def _do():
        noticia_id = instance.pk
        invalidar_cache_noticias(noticia_id=noticia_id)
        logger.info(f"Caché de noticias invalidada por guardado (ID: {noticia_id})")
    _al_confirmar(_do)

@receiver(post_delete, sender=Noticia)
def invalida_cache_noticia_delete(sender, instance, **kwargs):
    noticia_id = instance.pk
    def _do():
        invalidar_cache_noticias(noticia_id=noticia_id)
        logger.info(f"Caché de noticias invalidada por eliminación (ID: {noticia_id})")
    _al_confirmar(_do)

@receiver(post_save, sender=Reaccion)
@receiver(post_delete, sender=Reaccion)
def invalida_cache_reaccion(sender, instance, **kwargs):
    def _do():
        noticia_id = instance.noticia_id
        invalidar_cache_noticias(noticia_id=noticia_id, invalidar_ia=False)
        logger.info(f"Caché de noticias invalidada por reacción en noticia {noticia_id}")
    _al_confirmar(_do)

@receiver(post_save, sender=ImagenNoticia)
@receiver(post_delete, sender=ImagenNoticia)
@receiver(post_save, sender=ArchivoNoticia)
@receiver(post_delete, sender=ArchivoNoticia)
def invalida_cache_multimedia_noticia(sender, instance, **kwargs):
    def _do():
        noticia_id = instance.noticia_id
        invalidar_cache_noticias(noticia_id=noticia_id)
        logger.info(f"Caché de noticias invalidada por multimedia en noticia {noticia_id}")
    _al_confirmar(_do)

@receiver(post_save, sender=Comentario)
@receiver(post_delete, sender=Comentario)
@receiver(post_save, sender=Respuesta)
@receiver(post_delete, sender=Respuesta)
def invalida_cache_comentarios_por_respuesta(sender, instance, **kwargs):
    if isinstance(instance, Comentario):
        noticia_id = instance.noticia_id
    else:
        noticia_id = Comentario.objects.filter(pk=instance.comentario_id).values_list("noticia_id", flat=True).first()
    def _do():
        invalidar_cache_comentarios(noticia_id)
        logger.info(f"Caché de comentarios invalidada para noticia {noticia_id}")
    _al_confirmar(_do)

@receiver(post_delete, sender=Noticia)
def invalida_comentarios_al_eliminar_noticia(sender, instance, **kwargs):
    noticia_id = instance.pk
    def _do():
        invalidar_cache_comentarios(noticia_id)
        logger.info(f"Caché de comentarios invalidada por eliminación de noticia {noticia_id}")
    _al_confirmar(_do)
