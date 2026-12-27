import logging
import os
import sys

from django.apps import AppConfig
from django.db.utils import OperationalError, ProgrammingError

logger = logging.getLogger(__name__)


def es_el_servidor():
    if "runserver" in sys.argv:
        return os.environ.get("RUN_MAIN") == "true"
    return os.environ.get("ASIC_SERVIDOR") == "1"


class HospitalConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = "hospital"

    def ready(self):
        import hospital.signals  # noqa: F401

        if not es_el_servidor():
            return
        try:
            from django.contrib.auth.models import Group
            Group.objects.get_or_create(name='ADMIN')
            Group.objects.get_or_create(name='Supervisor')

            from hospital.tareas import programador
            programador.start()
        except (OperationalError, ProgrammingError):
            logger.warning("Base de datos no accesible aún: no se inician las tareas en segundo plano.")
