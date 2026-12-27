from datetime import datetime
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from hospital.tareas.mantenimiento import tarea_mantenimiento_pendiente

logger = logging.getLogger(__name__)

MINUTOS_ENTRE_REVISIONES = 10


def _respaldo_pendiente(**opciones):
    from hospital.servicios.respaldos.automaticos import verificar_y_ejecutar_catchup_backup
    verificar_y_ejecutar_catchup_backup(**opciones)


def tarea_arranque():
    tarea_mantenimiento_pendiente()
    _respaldo_pendiente()


def tarea_vigia():
    tarea_mantenimiento_pendiente()
    _respaldo_pendiente(respetar_hora=True)


def start():
    scheduler = BackgroundScheduler(job_defaults={"misfire_grace_time": None, "coalesce": True, "max_instances": 1})
    scheduler.add_job(tarea_arranque, "date", run_date=datetime.now(), id="tareas_al_arrancar")
    scheduler.add_job(tarea_vigia, "interval", minutes=MINUTOS_ENTRE_REVISIONES, id="vigia_de_pendientes")
    scheduler.start()
    logger.info("Tareas en segundo plano activas.")
