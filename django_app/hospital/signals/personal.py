import logging

from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from hospital.models import Trabajador
from hospital.servicios.expedientes.integridad import auditar_integridad_trabajador
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_PERSONAL, SEV_INFO, SEV_WARNING
from hospital.signals.base import _actualizar_listados, _al_confirmar

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=Trabajador)
def cache_trabajador_pre_save(sender, instance, **kwargs):
    if instance.pk:
        try:
            previo = sender.objects.only('estatus').get(pk=instance.pk)
            instance._estatus_previo = previo.estatus
        except sender.DoesNotExist:
            instance._estatus_previo = None
    else:
        instance._estatus_previo = None

@receiver(post_save, sender=Trabajador)
def invalida_cache_trabajador_save(sender, instance, **kwargs):
    def _do_warming():
        previo = getattr(instance, "_estatus_previo", None)

        if previo and previo != instance.estatus:
            try:
                motivo = getattr(instance, 'motivo_egreso', '') or "Sin motivo especificado"
                sev = SEV_WARNING if instance.estatus in ['egresado', 'fallecido', 'suspendido'] else SEV_INFO
                registrar_evento_seguridad(
                    modulo=MOD_PERSONAL,
                    severidad=sev,
                    accion="CAMBIO_ESTATUS_PERSONAL",
                    descripcion=f"Cambio de estatus del trabajador ID {instance.pk}: '{previo}' -> '{instance.estatus}'. Motivo: {motivo[:100]}",
                    detalles={
                        "trabajador_id": instance.pk,
                        "estatus_previo": previo,
                        "estatus_nuevo": instance.estatus,
                        "motivo": motivo[:200]
                    }
                )
            except Exception as se:
                logger.error(f"Error al registrar auditoría de estatus: {se}")

        try:
            auditar_integridad_trabajador(instance, guardar=True)
        except Exception as ae:
            logger.error(f"Error al auditar integridad de trabajador {instance.pk}: {ae}")
        _actualizar_listados(instance.pk, instance.estatus, previo)

    _al_confirmar(_do_warming)

@receiver(post_delete, sender=Trabajador)
def invalida_cache_trabajador_delete(sender, instance, **kwargs):
    trabajador_id, estatus = instance.pk, instance.estatus
    _al_confirmar(lambda: _actualizar_listados(trabajador_id, estatus))
