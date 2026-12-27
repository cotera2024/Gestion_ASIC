import logging
import os
import threading

from django.core.cache import cache
from django.utils import timezone

from hospital.nucleo.bitacora_archivo import registrar_log
from hospital.servicios.expedientes.integridad import auditar_integridad_masiva
from hospital.servicios.notificaciones.alertas import generar_notificaciones, limpiar_notificaciones_basura
from hospital.servicios.personal.antiguedad import actualizar_años_servicio, actualizar_edad_masiva
from hospital.servicios.precarga import precargar_reportes_background
from hospital.servicios.seguridad.poda import purgar_registros_seguridad_antiguos

logger = logging.getLogger(__name__)

CLAVE_ULTIMO_MANTENIMIENTO = "ultimo_mantenimiento_diario"
CLAVE_REINTENTO = "reintento_mantenimiento_diario"
CANDADO_MANTENIMIENTO = "lock_mantenimiento_scheduler"
SEGUNDOS_ANTES_DE_REINTENTAR = 60 * 60
SEGUNDOS_CANDADO = 30 * 60


def purgar_sesiones_vencidas():
    from django.contrib.sessions.models import Session

    eliminadas, _ = Session.objects.filter(expire_date__lt=timezone.now()).delete()
    if eliminadas:
        registrar_log(f"MANTENIMIENTO: {eliminadas} sesiones vencidas eliminadas.")


def _pasos_de_mantenimiento():
    return (
        ("edades", actualizar_edad_masiva),
        ("años de servicio", actualizar_años_servicio),
        ("auditoría de datos", auditar_integridad_masiva),
        ("notificaciones", generar_notificaciones),
        ("limpieza de notificaciones", limpiar_notificaciones_basura),
        ("purga de bitácora", purgar_registros_seguridad_antiguos),
        ("purga de sesiones", purgar_sesiones_vencidas),
        ("precarga de datos", precargar_reportes_background),
    )


# edad y años de servicio no se calculan en sql al vuelo pq no tiene sentido traer todo de la cache y despertar mariadb solo pa calcular edades asi todo es cache cache y cache
# en pc viejas de 2 ghz y 4 de ram tarda como 1 segundo en actualizar 500 trabajadores osea en lo q haces login y vas a reportes ya calculo todo
def tarea_mantenimiento_diario():
    if not cache.add(CANDADO_MANTENIMIENTO, "bloqueado", timeout=SEGUNDOS_CANDADO):
        logger.info("Otro proceso ya está haciendo el mantenimiento.")
        return

    _hilo_en_segundo_plano()
    try:
        fallos = []
        for nombre, paso in _pasos_de_mantenimiento():
            try:
                paso()
            except Exception as e:
                fallos.append(nombre)
                logger.exception("Falló el paso de mantenimiento '%s'", nombre)
                registrar_log(f"ERROR MANTENIMIENTO: {nombre}: {e}")

        if fallos:
            cache.set(CLAVE_REINTENTO, True, timeout=SEGUNDOS_ANTES_DE_REINTENTAR)
            registrar_log(f"Mantenimiento incompleto. Se reintenta en una hora: {', '.join(fallos)}")
        else:
            cache.set(CLAVE_ULTIMO_MANTENIMIENTO, timezone.localdate().isoformat(), timeout=None)
            registrar_log("Mantenimiento completado.")
    finally:
        cache.delete(CANDADO_MANTENIMIENTO)


def _hilo_en_segundo_plano():
    # bajamos prioridad del hilo pa q no ponga lento el sistema si arranca justo cuando alguien entro
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -1)
        else:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
    except (OSError, AttributeError):
        pass


def tarea_mantenimiento_pendiente():
    if cache.get(CLAVE_ULTIMO_MANTENIMIENTO) == timezone.localdate().isoformat():
        return
    if cache.get(CLAVE_REINTENTO) or cache.get("system_backup_lock"):
        return
    tarea_mantenimiento_diario()
