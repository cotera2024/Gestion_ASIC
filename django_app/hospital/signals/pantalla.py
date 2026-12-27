from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from hospital.models import ConfiguracionPlantel, Notificacion, PreferenciasUsuario
from hospital.servicios.configuracion import invalidar_plantel, sincronizar_archivo_identidad_plantel
from hospital.servicios.notificaciones.resumen import invalidar_resumen_de_notificaciones
from hospital.servicios.personalizacion import invalidar_apariencia
from hospital.signals.base import _al_confirmar


@receiver(post_save, sender=ConfiguracionPlantel)
def renovar_plantel(sender, instance, **kwargs):
    _al_confirmar(lambda: (invalidar_plantel(), sincronizar_archivo_identidad_plantel(instance)))


@receiver(post_delete, sender=ConfiguracionPlantel)
def renovar_plantel_borrado(sender, **kwargs):
    _al_confirmar(lambda: (invalidar_plantel(), sincronizar_archivo_identidad_plantel(False)))


@receiver([post_save, post_delete], sender=Notificacion)
def renovar_resumen_de_notificaciones(sender, **kwargs):
    _al_confirmar(invalidar_resumen_de_notificaciones)


@receiver([post_save, post_delete], sender=PreferenciasUsuario)
def renovar_apariencia(sender, instance, **kwargs):
    usuario_id = instance.user_id
    _al_confirmar(lambda: invalidar_apariencia(usuario_id))
