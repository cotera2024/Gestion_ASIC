from django.db import connection
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from hospital.models import (
    ArchivoAdicional, CarnetPatria, DatosBancarios, DocumentoIdentidad, Expediente, InfoAcademica, Residencia, Trabajador,
)
from hospital.servicios.expedientes.integridad import auditar_integridad_trabajador
from hospital.signals.base import _actualizar_listados, _al_confirmar


def _reauditar_al_confirmar(trabajador_id):
    if not trabajador_id:
        return

    def reauditar():
        trabajador = Trabajador.objects.filter(pk=trabajador_id).first()
        if trabajador:
            auditar_integridad_trabajador(trabajador, guardar=True)
            _actualizar_listados(trabajador.pk, trabajador.estatus)

    reauditar.trabajador_id = trabajador_id
    if any(getattr(entrada[1], "trabajador_id", None) == trabajador_id for entrada in connection.run_on_commit):
        return
    _al_confirmar(reauditar)


@receiver([post_save, post_delete], sender=Expediente)
def expediente_cambiado(sender, instance, **kwargs):
    _reauditar_al_confirmar(instance.trabajador_id)


def _dato_de_expediente_cambiado(sender, instance, **kwargs):
    _reauditar_al_confirmar(
        Expediente.objects.filter(pk=instance.expediente_id).values_list("trabajador_id", flat=True).first()
    )


for _modelo in (ArchivoAdicional, DocumentoIdentidad, CarnetPatria, DatosBancarios, Residencia, InfoAcademica):
    post_save.connect(_dato_de_expediente_cambiado, sender=_modelo)
    post_delete.connect(_dato_de_expediente_cambiado, sender=_modelo)
