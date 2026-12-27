from datetime import timedelta
import logging
import threading

from django.core.cache import cache
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from hospital.models import RegistroSeguridad
from hospital.servicios.seguridad.constantes import (
    ACCIONES_NAVEGACION, MOD_AMENAZA, SEV_CRITICAL, SEV_INFO, SEV_WARNING,
    TOPE_MAX_NAVEGACION, TOPE_MAX_OPERACIONES, TOPE_MAX_SEGURIDAD,
)

logger = logging.getLogger(__name__)


def podar_categoria_fifo(queryset, tope_max: int, margen_buffer: int = 0) -> int:
    try:
        conteo = queryset.count()
        umbral_disparo = tope_max + margen_buffer
        if conteo <= umbral_disparo:
            return 0

        corte = queryset.order_by('-id').values_list('id', flat=True)[tope_max:tope_max + 1]
        if not corte:
            return 0

        id_corte = corte[0]
        borrados, _ = queryset.filter(id__lte=id_corte).delete()
        return borrados
    except Exception as e:
        logger.error(f"[SECURITY-FIFO] Error podando categoría con tope {tope_max}: {e}")
        return 0


def ejecutar_poda_rotativa_bitacora(margen_buffer: int = 0) -> int:
    try:
        total_podados = 0

        qs_nav = RegistroSeguridad.objects.filter(
            severidad=SEV_INFO,
            accion__in=ACCIONES_NAVEGACION
        )
        total_podados += podar_categoria_fifo(qs_nav, TOPE_MAX_NAVEGACION, margen_buffer)

        qs_ops = RegistroSeguridad.objects.filter(severidad=SEV_INFO).exclude(
            accion__in=ACCIONES_NAVEGACION
        )
        total_podados += podar_categoria_fifo(qs_ops, TOPE_MAX_OPERACIONES, margen_buffer)

        qs_sec = RegistroSeguridad.objects.filter(
            Q(severidad__in=[SEV_WARNING, SEV_CRITICAL]) | Q(modulo=MOD_AMENAZA)
        )
        total_podados += podar_categoria_fifo(qs_sec, TOPE_MAX_SEGURIDAD, margen_buffer)

        if total_podados > 0:
            logger.info(f"[SECURITY-FIFO] Poda rotativa completada: {total_podados} registros antiguos rotados.")

        return total_podados
    except Exception as e:
        logger.error(f"[SECURITY-FIFO] Error en ejecutar_poda_rotativa_bitacora: {e}")
        return 0


def disparar_poda_rotativa_asincrona():
    try:
        contador = cache.get("sec_audit_write_count", 0) + 1
        cache.set("sec_audit_write_count", contador, timeout=86400)

        if contador >= 250:
            cache.set("sec_audit_write_count", 0, timeout=86400)

            if cache.add("sec_poda_lock_active", True, timeout=60):

                def _tarea_fondo():
                    try:
                        connection.close()
                        ejecutar_poda_rotativa_bitacora(margen_buffer=500)
                    except Exception as err:
                        logger.error(f"[SECURITY-FIFO] Error en hilo de poda asíncrona: {err}")
                    finally:
                        cache.delete("sec_poda_lock_active")
                        try:
                                connection.close()
                        except Exception:
                            pass

                hilo = threading.Thread(target=_tarea_fondo, daemon=True, name="AsicAuditLogPruner")
                hilo.start()
    except Exception as e:
        logger.error(f"[SECURITY-FIFO] Error al disparar poda asíncrona: {e}")


def purgar_registros_seguridad_antiguos() -> int:
    try:
        ahora = timezone.now()
        limite_info = ahora - timedelta(days=60)
        limite_warning = ahora - timedelta(days=90)

        borrados_info, _ = RegistroSeguridad.objects.filter(severidad=SEV_INFO, fecha_hora__lt=limite_info).delete()
        borrados_warn, _ = RegistroSeguridad.objects.filter(severidad=SEV_WARNING, fecha_hora__lt=limite_warning).delete()
        total_borrados = borrados_info + borrados_warn

        total_borrados += ejecutar_poda_rotativa_bitacora(margen_buffer=0)

        if total_borrados > 0:
            logger.info(f"[SECURITY-PURGE] Purga de bitácora completada: {total_borrados} registros eliminados ({borrados_info} INFO antiguos, {borrados_warn} WARNING antiguos, más rotación FIFO).")
        return total_borrados
    except Exception as e:
        logger.error(f"[SECURITY-PURGE] Error al purgar registros antiguos: {e}")
        return 0
