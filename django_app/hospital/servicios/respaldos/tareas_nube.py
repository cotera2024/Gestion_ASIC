from datetime import datetime
from tempfile import TemporaryDirectory
import logging
import os

from django.core.cache import cache
from django.db import connections

from hospital.nucleo.json_rapido import cargar_json_archivo, guardar_json_archivo

from hospital.servicios.respaldos.automaticos import guardar_config_backup_auto, obtener_config_backup_auto
from hospital.servicios.respaldos.base_datos import IS_SQLITE, exportar_base_datos, restaurar_base_datos
from hospital.servicios.respaldos.bunker import (
    crear_bunker_hibrido,
    limpiar_temporales_antiguos,
    motor_restauracion_bunker,
    safe_replace_dir,
)
from hospital.servicios.respaldos.cifrado import calculate_sha256
from hospital.servicios.respaldos.drive import check_internet_connection
from hospital.servicios.respaldos.entorno import MEDIA_DIR, SYSTEM_ID
from hospital.servicios.respaldos.progreso import explicar_error_de_restauracion, update_progress_local, update_task_state_cloud
from hospital.servicios.noticias.comentarios import precargar_cache_comentarios
from hospital.servicios.noticias.portal import precargar_cache_noticias
from hospital.servicios.personal.listados import precargar_cache_trabajadores
from hospital.servicios.planillas.cache import precargar_cache_planillas
from hospital.servicios.reportes.grafica import obtener_data_grafica
from hospital.servicios.reportes.masivo import obtener_data_reporte_masivo

logger = logging.getLogger(__name__)


def registrar_exito_respaldo(motivo="Manual", destino="local"):
    try:
        ahora = datetime.now()
        cfg = obtener_config_backup_auto()
        cfg["ultimo_respaldo"] = ahora.strftime("%Y-%m-%d %H:%M:%S")
        cfg["ultimo_estado"] = "exitoso"
        cfg["ultimo_motivo"] = motivo
        cfg["ultima_verificacion"] = "AES-256 + SHA-256 OK"
        guardar_config_backup_auto(cfg)
        logger.info(f"[BACKUP] Éxito de respaldo registrado: {motivo} ({destino}) en {cfg['ultimo_respaldo']}")
    except Exception as e:
        logger.error(f"[BACKUP] Error al registrar éxito de respaldo: {e}")


def backup_worker_cloud(task_id, drive, db_name, media_dir, custom_pwd=None):
    def progress_callback(pct, msg):
        update_task_state_cloud(task_id, pct, msg)

    try:
        progress_callback(5, "Conectando...")
        if not check_internet_connection():
            raise Exception("Sin Internet.")
        with TemporaryDirectory() as tmp:
            sql = os.path.join(tmp, "backup.sql")
            man = os.path.join(tmp, "manifest.json")
            exportar_base_datos(sql, progress_callback=progress_callback)
            with open(man, "w", encoding="utf-8") as f:
                guardar_json_archivo({
                    "sys": SYSTEM_ID,
                    "sql_sha": calculate_sha256(sql),
                    "db_engine": "sqlite" if IS_SQLITE else "mariadb"
                }, f)
            progress_callback(30, "Protegiendo el respaldo...")
            final_zip = crear_bunker_hibrido(tmp, sql, man, media_dir, custom_pwd, progress_callback=progress_callback)
            progress_callback(88, "Integridad verificada (SHA-256 OK). Subiendo a Drive...")
            fname = f"ASIC_CLOUD_{'HYBRID_' if custom_pwd else ''}{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            f_drive = drive.CreateFile({"title": fname})
            f_drive.SetContentFile(final_zip)
            f_drive.Upload()
            cache.delete("drive_nube_resumen_v1")
            registrar_exito_respaldo(motivo="Manual (Google Drive)", destino="nube")
            progress_callback(100, "Finalizado — Integridad verificada (AES-256 + SHA-256 OK)")
    except Exception as e:
        logger.error("Error en backup_worker_cloud: %s", e)
        update_task_state_cloud(task_id, 0, "Proceso fallido", "error", error_msg=explicar_error_de_restauracion(e))
    finally:
        cache.delete("system_backup_lock")


def restore_worker_cloud(task_id, drive, file_id, db_name, media_target, custom_pwd=None):
    def progress_callback(pct, msg):
        update_task_state_cloud(task_id, pct, msg)

    success = False
    try:
        limpiar_temporales_antiguos()
        progress_callback(10, "Descargando...")
        f_drive = drive.CreateFile({"id": file_id})
        with TemporaryDirectory() as tmp:
            zpath = os.path.join(tmp, "cloud.zip")
            f_drive.GetContentFile(zpath)
            ext = os.path.join(tmp, "ext")
            os.makedirs(ext, exist_ok=True)
            progress_callback(30, "Consultando manifiesto de seguridad...")
            motor_restauracion_bunker(zpath, ext, custom_pwd, progress_callback=lambda p, m: progress_callback(30 + int(p*0.4), m))

            sql = os.path.join(ext, "backup.sql")
            if not os.path.exists(sql):
                for r, _, fs in os.walk(ext):
                    for x in fs:
                        if x.endswith(".sql"):
                            sql = os.path.join(r, x)
            if not sql or not os.path.exists(sql):
                raise Exception("No se encontró archivo SQL válido en el respaldo.")

            man_info = {}
            man_file = os.path.join(ext, "manifest.json")
            if os.path.exists(man_file):
                try:
                    with open(man_file, "r", encoding="utf-8") as fm:
                        man_info = cargar_json_archivo(fm)
                except Exception:
                    pass

            restaurar_base_datos(sql, tmp, man_info=man_info, progress_callback=progress_callback)

            progress_callback(90, "Actualizando Media y Caché...")
            m_src = os.path.join(ext, "media")
            if os.path.exists(m_src):
                safe_replace_dir(m_src, media_target)
            estado_tarea = cache.get(f"task_progress_{task_id}")
            cache.clear()
            cache.set("system_backup_lock", "true", timeout=3600)
            if estado_tarea is not None:
                cache.set(f"task_progress_{task_id}", estado_tarea, timeout=3600)
            progress_callback(94, "Recargando caché del sistema...")
            connections.close_all()
            try:
                precargar_cache_trabajadores()
                precargar_cache_planillas()
                precargar_cache_noticias()
                precargar_cache_comentarios()
                obtener_data_reporte_masivo(forzar_recarga=True)
                obtener_data_grafica(forzar_recarga=True)
            except Exception as e:
                logger.warning(f"Error al recargar caché: {e}")
            success = True
    except Exception as e:
        logger.error("Error en restore_worker_cloud: %s", e)
        update_task_state_cloud(task_id, 0, "Proceso fallido", "error", error_msg=explicar_error_de_restauracion(e))
    finally:
        cache.delete("system_backup_lock")
        if success:
            progress_callback(100, "Sistema Restaurado")


def restore_background_task(user_id, zip_path, custom_pwd=None):
    def progress_callback(pct, msg):
        update_progress_local(user_id, msg, pct)

    success = False
    try:
        limpiar_temporales_antiguos()
        progress_callback(5, "Iniciando...")
        with TemporaryDirectory() as tmp:
            ext = os.path.join(tmp, "ext")
            os.makedirs(ext, exist_ok=True)
            progress_callback(10, "Consultando manifiesto de seguridad...")
            motor_restauracion_bunker(zip_path, ext, custom_pwd, progress_callback=lambda p, m: progress_callback(10 + int(p*0.3), m))

            sql = None
            for r, _, fs in os.walk(ext):
                for x in fs:
                    if x.endswith(".sql"):
                        sql = os.path.join(r, x)
            if not sql or not os.path.exists(sql):
                raise Exception("No se encontró archivo SQL válido en el respaldo.")

            man_info = {}
            man_file = os.path.join(ext, "manifest.json")
            if os.path.exists(man_file):
                try:
                    with open(man_file, "r", encoding="utf-8") as fm:
                        man_info = cargar_json_archivo(fm)
                except Exception:
                    pass

            restaurar_base_datos(sql, tmp, man_info=man_info, progress_callback=progress_callback)

            progress_callback(85, "Restaurando Media...")
            m_src = os.path.join(ext, "media")
            if not os.path.exists(m_src):
                for r, d, _ in os.walk(ext):
                    if "media" in d:
                        m_src = os.path.join(r, "media")
            if os.path.exists(m_src):
                safe_replace_dir(m_src, MEDIA_DIR)
            progress_callback(95, "Purgando Memoria...")
            cache.clear()
            cache.set("system_backup_lock", "true", timeout=3600)
            connections.close_all()
            try:
                precargar_cache_trabajadores()
                precargar_cache_planillas()
                precargar_cache_noticias()
                precargar_cache_comentarios()
                obtener_data_reporte_masivo(forzar_recarga=True)
                obtener_data_grafica(forzar_recarga=True)
            except Exception as e:
                logger.warning(f"Error al recargar caché: {e}")
            success = True
    except Exception as e:
        logger.error(f"Error en restore_background_task: {str(e)}")
        mensaje_limpio = explicar_error_de_restauracion(e)
        pide_clave = "requiere contraseña" in mensaje_limpio.lower()
        update_progress_local(
            user_id,
            mensaje_limpio,
            0,
            status="error",
            is_hybrid_request=pide_clave,
        )
    finally:
        cache.delete("system_backup_lock")
        if os.path.exists(zip_path):
            try:
                os.remove(zip_path)
            except OSError:
                pass
        if success:
            progress_callback(100, "Listo")
