import logging

from django.contrib.auth.models import Group, Permission, User
from django.db.models.signals import post_delete, post_migrate, post_save
from django.dispatch import receiver

from hospital.cache.claves import CACHE_IA_VERSION_KEY
from hospital.cache.versiones import incrementar_version_cache
from hospital.signals.base import _al_confirmar

logger = logging.getLogger(__name__)


@receiver(post_migrate)
def crear_grupos_y_permisos(sender, **kwargs):
    if sender.name == 'hospital':
        grupos = ['ADMIN', 'Supervisor']
        for nombre in grupos:
            Group.objects.get_or_create(name=nombre)
        try:
            supervisor_group = Group.objects.get(name="Supervisor")
            permisos = Permission.objects.filter(codename__in=["view_user", "view_group"])
            supervisor_group.permissions.set(permisos)
            logger.info("Grupos y permisos base verificados.")
        except Exception as e:
            logger.error(f"Error al crear grupos/permisos: {e}")

@receiver([post_save, post_delete], sender=User)
def invalida_cache_usuario(sender, instance, **kwargs):
    def _do():
        incrementar_version_cache(CACHE_IA_VERSION_KEY)
        logger.info(f"Caché IA invalidada por actualización en usuario '{instance.username}'.")
    _al_confirmar(_do)
