import logging

from django.db import transaction

from hospital.servicios.personal.listados import actualizar_trabajador_en_listados, invalidar_listados_trabajadores

logger = logging.getLogger(__name__)


def _al_confirmar(funcion):
    transaction.on_commit(funcion, robust=True)


def _actualizar_listados(trabajador_id, estatus, estatus_previo=None):
    try:
        actualizar_trabajador_en_listados(trabajador_id, estatus, estatus_previo)
    except Exception as e:
        logger.error(f"Error refrescando caché del trabajador {trabajador_id}: {e}")
        invalidar_listados_trabajadores({estatus, estatus_previo})
