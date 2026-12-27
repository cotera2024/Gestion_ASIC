from django.core.cache import cache
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from hospital.cache.claves import CACHE_CATALOGOS_VERSION_KEY, CACHE_IA_VERSION_KEY
from hospital.cache.versiones import incrementar_version_cache
from hospital.models import Cargo, Funciones, GradoInstruccion
from hospital.servicios.personal.listados import invalidar_listados_trabajadores
from hospital.signals.base import _al_confirmar

CACHE_KEY_CATALOGOS_VACIOS = "asic_catalogos_vacios_v1"
CACHE_KEY_MAPA_CATALOGOS = "asic_mapa_catalogos_registro_v1"


def _invalidar_estado_catalogos():
    cache.delete_many([CACHE_KEY_CATALOGOS_VACIOS, CACHE_KEY_MAPA_CATALOGOS])
    incrementar_version_cache(CACHE_CATALOGOS_VERSION_KEY)


def _invalidar_por_catalogo():
    _al_confirmar(_invalidar_estado_catalogos)
    _al_confirmar(invalidar_listados_trabajadores)


def _lo_usa_algun_trabajador(instance):
    relacion = getattr(instance, "trabajadores", None)
    return relacion is None or relacion.exists()


@receiver(post_save, sender=GradoInstruccion)
@receiver(post_save, sender=Cargo)
@receiver(post_save, sender=Funciones)
def catalogo_guardado(sender, instance, created, **kwargs):
    _al_confirmar(_invalidar_estado_catalogos)
    if created or not _lo_usa_algun_trabajador(instance):
        _al_confirmar(lambda: incrementar_version_cache(CACHE_IA_VERSION_KEY))
    else:
        _invalidar_por_catalogo()


@receiver(post_delete, sender=GradoInstruccion)
@receiver(post_delete, sender=Cargo)
@receiver(post_delete, sender=Funciones)
def catalogo_borrado(sender, instance, **kwargs):
    _invalidar_por_catalogo()


@receiver(m2m_changed, sender=Funciones.cargo.through)
@receiver(m2m_changed, sender=Cargo.grado.through)
def relacion_de_catalogo_cambiada(sender, instance, action, **kwargs):
    if action in ("post_add", "post_remove", "post_clear"):
        _al_confirmar(_invalidar_estado_catalogos)
        if _lo_usa_algun_trabajador(instance):
            _invalidar_por_catalogo()
