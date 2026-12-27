import logging
from django.core.cache import cache

from hospital.models import RespuestaPlanilla
from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import CACHE_LISTADO_TIMEOUT, CACHE_PLANILLA_PREFIX, CACHE_PLANILLAS_VERSION_KEY
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.nucleo.bitacora_archivo import registrar_log

logger = logging.getLogger(__name__)


def generar_key_full(planilla_id):
    return f"{CACHE_PLANILLA_PREFIX}_{planilla_id}"


def obtener_version_planilla(planilla_id) -> int:
    return obtener_version_cache(f"{CACHE_PLANILLAS_VERSION_KEY}_{planilla_id}")


def obtener_todas_respuestas_cacheadas(planilla_id):
    cache_key = generar_key_full(planilla_id)
    data = leer_cifrado(cache_key)
    if data is not None:
        return data
    else:
        qs = RespuestaPlanilla.objects.filter(planilla_id=planilla_id).order_by('-fecha_respuesta')
        respuestas_list = list(qs.values("id", "datos", "fecha_respuesta"))
        guardar_cifrado(cache_key, respuestas_list, timeout=CACHE_LISTADO_TIMEOUT)
        return respuestas_list


def invalidar_cache_full(planilla_id):
    cache.delete(generar_key_full(planilla_id))
    incrementar_version_cache(f"{CACHE_PLANILLAS_VERSION_KEY}_{planilla_id}")
    incrementar_version_cache(CACHE_PLANILLAS_VERSION_KEY)
    registrar_log(f"CACHE PLANILLA: PURGA ID {planilla_id} por modificación.")
    logger.info(f"[PLANILLA] Cache invalidado para planilla {planilla_id}")


def precargar_cache_planillas():
    planilla_ids = RespuestaPlanilla.objects.values_list('planilla_id', flat=True).distinct()
    for pid in planilla_ids:
        obtener_todas_respuestas_cacheadas(pid)
