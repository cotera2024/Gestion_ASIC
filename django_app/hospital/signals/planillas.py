import logging

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from hospital.models import Noticia, PlanillaDinamica, RespuestaPlanilla
from hospital.servicios.planillas.cache import invalidar_cache_full
from hospital.servicios.noticias.portal import invalidar_cache_noticias
from hospital.signals.base import _al_confirmar

logger = logging.getLogger(__name__)


@receiver([post_save, post_delete], sender=RespuestaPlanilla)
def trigger_limpieza_cache_planilla(sender, instance, **kwargs):
    planilla_id = instance.planilla_id
    _al_confirmar(lambda: invalidar_cache_full(planilla_id))
    logger.info(f"Caché de planilla {planilla_id} invalidada por modificación en RespuestaPlanilla.")


@receiver([post_save, post_delete], sender=PlanillaDinamica)
def trigger_limpieza_cache_planilla_dinamica(sender, instance, **kwargs):
    planilla_id = instance.pk
    es_borrado = kwargs.get("signal") is post_delete
    afecta_noticias = es_borrado or Noticia.objects.filter(planilla_asociada_id=planilla_id).exists()

    def _do():
        invalidar_cache_full(planilla_id)
        if afecta_noticias:
            invalidar_cache_noticias()
    _al_confirmar(_do)
    logger.info(f"Caché de planilla {planilla_id} invalidada (noticias={afecta_noticias}).")
