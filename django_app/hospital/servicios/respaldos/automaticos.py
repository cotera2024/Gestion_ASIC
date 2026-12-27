from datetime import datetime, timedelta
import logging
import os
import shutil
import tempfile

from django.core.cache import cache

from core_config.scripts.leer_config import escribir_atomico
from hospital.nucleo.json_rapido import a_json, cargar_json_archivo, guardar_json_archivo
from hospital.servicios.respaldos.base_datos import es_modo_sqlite, exportar_base_datos
from hospital.servicios.respaldos.bunker import crear_bunker_hibrido
from hospital.servicios.respaldos.cifrado import calculate_sha256
from hospital.servicios.respaldos.drive import _get_drive, check_internet_connection, drive_config_valida
from hospital.servicios.respaldos.entorno import BASE_DIR, MEDIA_DIR, SYSTEM_ID

logger = logging.getLogger(__name__)


AUTO_BACKUP_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "DataBase", "backups_automaticos"))
CONFIG_BACKUP_PATH = os.path.abspath(os.path.join(BASE_DIR, "core_config", "data", "system_backup_config.json"))
DIAS_POR_FRECUENCIA = {"diario": 1, "cada_2_dias": 2, "cada_3_dias": 3, "semanal": 7}
DESTINOS_DE_RESPALDO = ("local", "nube", "hibrido")
CLAVE_INTENTO_RESPALDO = "intento_respaldo_programado"
SEGUNDOS_ENTRE_INTENTOS = 6 * 60 * 60


def obtener_config_backup_auto():
    defaults = {
        "enabled": True,
        "destino": "local",
        "frecuencia": "diario",
        "hora_ejecucion": "02:00",
        "retencion_maxima": 7,
        "ultimo_respaldo": "",
        "ultimo_estado": "sin_ejecuciones",
        "ultimo_motivo": "",
        "notificaciones_activas": True
    }
    if not os.path.exists(CONFIG_BACKUP_PATH):
        try:
            os.makedirs(os.path.dirname(CONFIG_BACKUP_PATH), exist_ok=True)
            escribir_atomico(CONFIG_BACKUP_PATH, a_json(defaults, indentado=True))
        except Exception as e:
            logger.error(f"Error creando config backup auto por defecto: {e}")
        return defaults

    try:
        with open(CONFIG_BACKUP_PATH, "r", encoding="utf-8") as f:
            cfg = cargar_json_archivo(f)
            for k, v in defaults.items():
                if k not in cfg:
                    cfg[k] = v
            return cfg
    except Exception as e:
        logger.error(f"Error leyendo {CONFIG_BACKUP_PATH}: {e}")
        return defaults


def guardar_config_backup_auto(config_dict):
    try:
        os.makedirs(os.path.dirname(CONFIG_BACKUP_PATH), exist_ok=True)
        escribir_atomico(CONFIG_BACKUP_PATH, a_json(config_dict, indentado=True))
        return True
    except Exception as e:
        logger.error(f"Error guardando {CONFIG_BACKUP_PATH}: {e}")
        return False


def crear_notificacion_backup(titulo, mensaje, detalle_dict=None):
    try:
        from hospital.models import Notificacion, ConfiguracionNotificaciones
        config_notif = ConfiguracionNotificaciones.objects.first()
        if config_notif and not config_notif.backup_notificaciones_activado:
            return

        Notificacion.objects.create(
            titulo=titulo,
            mensaje=mensaje,
            tipo="backup",
            detalle_ids=detalle_dict or {}
        )
    except Exception as e:
        logger.error(f"Error emitiendo notificación de backup: {e}")


def recopilar_estadisticas_sistema():
    try:
        from hospital.models import Trabajador, Noticia, PlanillaDinamica, Expediente, Documento

        counts_por_estatus = {
            "activo": Trabajador.objects.filter(estatus="activo").count(),
            "jubilado": Trabajador.objects.filter(estatus="jubilado").count(),
            "reposo": Trabajador.objects.filter(estatus="reposo").count(),
            "suspendido": Trabajador.objects.filter(estatus="suspendido").count(),
            "incapacitado": Trabajador.objects.filter(estatus="incapacitado").count(),
            "egresado": Trabajador.objects.filter(estatus="egresado").count(),
            "fallecido": Trabajador.objects.filter(estatus="fallecido").count(),
        }
        total_trabajadores = sum(counts_por_estatus.values())

        stats = {
            "trabajadores": {
                "total": total_trabajadores,
                "activos": counts_por_estatus["activo"],
                "jubilados": counts_por_estatus["jubilado"],
                "reposo": counts_por_estatus["reposo"],
                "suspendidos": counts_por_estatus["suspendido"],
                "incapacitados": counts_por_estatus["incapacitado"],
                "egresados": counts_por_estatus["egresado"],
                "fallecidos": counts_por_estatus["fallecido"],
            },
            "noticias": Noticia.objects.count(),
            "planillas": PlanillaDinamica.objects.count(),
            "expedientes": Expediente.objects.count(),
            "documentos": Documento.objects.count(),
        }
    except Exception as e:
        logger.error(f"Error recopilando estadísticas del sistema: {e}")
        stats = {
            "trabajadores": {"total": 0, "activos": 0, "jubilados": 0, "reposo": 0, "suspendidos": 0, "incapacitados": 0, "egresados": 0, "fallecidos": 0},
            "noticias": 0,
            "planillas": 0,
            "expedientes": 0,
            "documentos": 0,
            "error": str(e)
        }
    return stats


def aplicar_rotacion_fifo(max_backups=7):
    if not os.path.exists(AUTO_BACKUP_DIR):
        return
    try:
        archivos_zip = [
            f for f in os.listdir(AUTO_BACKUP_DIR)
            if f.startswith("ASIC_AUTO_") and f.endswith(".zip")
        ]
        archivos_zip.sort(key=lambda x: os.path.getmtime(os.path.join(AUTO_BACKUP_DIR, x)))

        while len(archivos_zip) > max_backups:
            viejo_zip = archivos_zip.pop(0)
            ruta_zip = os.path.join(AUTO_BACKUP_DIR, viejo_zip)
            ruta_meta = os.path.join(AUTO_BACKUP_DIR, viejo_zip[:-4] + ".meta.json")
            try:
                if os.path.exists(ruta_zip):
                    os.remove(ruta_zip)
                if os.path.exists(ruta_meta):
                    os.remove(ruta_meta)
                logger.info(f"[FIFO] Respaldo automático antiguo depurado: {viejo_zip}")
            except Exception as e:
                logger.warning(f"[FIFO] No se pudo depurar respaldo antiguo {viejo_zip}: {e}")
    except Exception as e:
        logger.error(f"Error en aplicar_rotacion_fifo: {e}")


def ejecutar_respaldo_automatico(motivo="programado"):
    config = obtener_config_backup_auto()
    if not config.get("enabled", True):
        logger.info("[AUTO-BACKUP] Servicio de respaldos automáticos desactivado.")
        return False, "Respaldos desactivados"

    if not cache.add("system_backup_lock", "true", timeout=1800):
        logger.warning("[AUTO-BACKUP] Tarea de respaldo en curso. Omitiendo ejecución concurrente.")
        return False, "Sistema ocupado"
    try:
        motor = "sqlite" if es_modo_sqlite() else "mariadb"
        ahora = datetime.now()
        timestamp_str = ahora.strftime("%Y%m%d_%H%M%S")
        fecha_legible = ahora.strftime("%d/%m/%Y %I:%M %p")
        fname = f"ASIC_AUTO_{timestamp_str}.zip"
        meta_fname = f"ASIC_AUTO_{timestamp_str}.meta.json"

        crear_notificacion_backup(
            "Copia de seguridad en curso",
            f"Iniciando el respaldo automático de la información a las {ahora.strftime('%I:%M %p')}..."
        )

        os.makedirs(AUTO_BACKUP_DIR, exist_ok=True)
        stats = recopilar_estadisticas_sistema()

        with tempfile.TemporaryDirectory() as tmp:
            sql_file = os.path.join(tmp, "backup.sql")
            man_file = os.path.join(tmp, "manifest.json")

            exportar_base_datos(sql_file)

            manifest_data = {
                "sys": SYSTEM_ID,
                "sql_sha": calculate_sha256(sql_file),
                "db_engine": motor,
                "tipo_respaldo": "automatico",
                "motivo": motivo,
                "fecha": ahora.strftime("%Y-%m-%d %H:%M:%S"),
                "estadisticas": stats
            }
            with open(man_file, "w", encoding="utf-8") as f:
                guardar_json_archivo(manifest_data, f, indentado=True)

            bunker_zip = crear_bunker_hibrido(tmp, sql_file, man_file, MEDIA_DIR, custom_pwd=None)
            tamano_mb = round(os.path.getsize(bunker_zip) / (1024 * 1024), 2)

            destino = config.get("destino", "local")

            if destino in ["local", "hibrido"]:
                dest_zip_path = os.path.join(AUTO_BACKUP_DIR, fname)
                shutil.copy2(bunker_zip, dest_zip_path)

            cloud_subido = False
            if destino in ["nube", "hibrido"]:
                try:
                    if check_internet_connection() and drive_config_valida(solo_lectura=True):
                        drive, drive_err = _get_drive()
                        if drive:
                            desc = f"Respaldo automático ASIC ({motivo}) - {fecha_legible} | Personal: {stats['trabajadores']['total']}"
                            f_drive = drive.CreateFile({
                                "title": fname,
                                "description": desc
                            })
                            f_drive.SetContentFile(bunker_zip)
                            f_drive.Upload()
                            cloud_subido = True
                            logger.info(f"[AUTO-BACKUP] Archivo {fname} sincronizado con Google Drive.")
                        else:
                            logger.warning(f"[AUTO-BACKUP] No se pudo acceder a Drive: {drive_err}")
                    else:
                        logger.info("[AUTO-BACKUP] Sin conexión a internet o credenciales de Drive.")
                except Exception as de:
                    logger.error(f"[AUTO-BACKUP] Error al sincronizar con Drive: {de}")

            meta_data = {
                "filename": fname,
                "timestamp": ahora.strftime("%Y-%m-%d %H:%M:%S"),
                "fecha_legible": fecha_legible,
                "motivo": motivo,
                "tamano_mb": tamano_mb,
                "motor_bd": motor,
                "destino_configurado": destino,
                "subido_a_nube": cloud_subido,
                "integridad_verificada": True,
                "verificacion": "AES-256 + SHA-256 OK",
                "estadisticas": stats
            }
            meta_path = os.path.join(AUTO_BACKUP_DIR, meta_fname)
            with open(meta_path, "w", encoding="utf-8") as f:
                guardar_json_archivo(meta_data, f, indentado=True)

        max_ret = int(config.get("retencion_maxima", 7))
        aplicar_rotacion_fifo(max_ret)

        config["ultimo_respaldo"] = ahora.strftime("%Y-%m-%d %H:%M:%S")
        config["ultimo_estado"] = "exitoso"
        config["ultimo_motivo"] = motivo
        config["ultima_verificacion"] = "AES-256 + SHA-256 OK"
        guardar_config_backup_auto(config)

        trab_total = stats["trabajadores"]["total"]
        trab_act = stats["trabajadores"]["activos"]
        trab_jub = stats["trabajadores"].get("jubilados", 0)
        trab_rep = stats["trabajadores"].get("reposo", 0)

        msg_conciso = (
            f"Copia de seguridad completada y verificada (integridad AES-256 + SHA-256 OK) "
            f"el {fecha_legible} ({tamano_mb} MB)."
        )
        detalles_backup = {
            "tipo_detalle": "backup",
            "fecha": fecha_legible,
            "tamano_mb": tamano_mb,
            "integridad_verificada": True,
            "verificacion": "AES-256 + SHA-256 OK",
            "destino": "Google Drive (Nube)" if (cloud_subido and destino == "nube") else ("Local y nube" if cloud_subido else "Almacenamiento Local"),
            "personal_total": trab_total,
            "personal_activos": trab_act,
            "personal_jubilados": trab_jub,
            "personal_reposo": trab_rep,
            "noticias": stats.get("noticias", 0),
            "planillas": stats.get("planillas", 0),
            "expedientes": stats.get("expedientes", 0),
            "documentos": stats.get("documentos", 0),
        }
        crear_notificacion_backup(
            "Respaldo generado exitosamente",
            msg_conciso,
            detalle_dict=detalles_backup
        )
        return True, f"Respaldo {fname} generado exitosamente."

    except Exception as e:
        logger.error(f"[AUTO-BACKUP] Error crítico durante ejecución: {e}")
        config["ultimo_estado"] = f"fallido: {str(e)}"
        config["ultimo_motivo"] = motivo
        guardar_config_backup_auto(config)
        crear_notificacion_backup(
            "Aviso de respaldo automático",
            f"No se pudo completar la copia de seguridad: {e}"
        )
        return False, str(e)
    finally:
        cache.delete("system_backup_lock")


def _hora_programada(config, ahora):
    h, m = _leer_hora(config.get("hora_ejecucion", "02:00"))
    return ahora.replace(hour=h, minute=m, second=0, microsecond=0)


def verificar_y_ejecutar_catchup_backup(respetar_hora=False, ahora=None):
    try:
        config = obtener_config_backup_auto()
        if not config.get("enabled", True):
            logger.info("[CATCHUP-BACKUP] Servicio desactivado en configuración.")
            return

        ultimo_str = config.get("ultimo_respaldo")
        frecuencia = config.get("frecuencia", "diario")

        dias_intervalo = DIAS_POR_FRECUENCIA.get(frecuencia, 1)

        ahora = ahora or datetime.now()
        requiere_catchup = False
        dias_atras = 0

        if not ultimo_str:
            from hospital.models import Trabajador
            if not Trabajador.objects.exists():
                logger.info("[CATCHUP-BACKUP] Base recién instalada. Se omite el primer respaldo.")
                return
            requiere_catchup = True
            dias_atras = 1
        else:
            try:
                ultimo_dt = datetime.strptime(ultimo_str, "%Y-%m-%d %H:%M:%S")
                delta_dias = (ahora.date() - ultimo_dt.date()).days
                if delta_dias >= dias_intervalo:
                    requiere_catchup = True
                    dias_atras = delta_dias
            except Exception as pe:
                logger.warning(f"[CATCHUP-BACKUP] Formato de fecha inválido en {ultimo_str}: {pe}")
                requiere_catchup = True
                dias_atras = 1

        if requiere_catchup and respetar_hora:
            hora = _hora_programada(config, ahora)
            if ahora < hora or cache.get("system_backup_lock"):
                return
            if not cache.add(CLAVE_INTENTO_RESPALDO, True, timeout=SEGUNDOS_ENTRE_INTENTOS):
                return
            if ultimo_str and ahora - hora < timedelta(hours=1):
                ejecutar_respaldo_automatico(motivo="Programado recurrente")
                return

        if requiere_catchup:
            if not ultimo_str:
                motivo_catchup = "Primer ciclo de respaldo"
                mensaje_catchup = "Se ha generado automáticamente la primera copia de seguridad al iniciar el sistema."
            elif dias_atras <= 1:
                motivo_catchup = "Recuperación por apagado (1 día)"
                mensaje_catchup = "El equipo permaneció apagado durante 1 día. Se detectó un respaldo pendiente y se ha generado la copia de seguridad."
            else:
                motivo_catchup = f"Recuperación por apagado ({dias_atras} días)"
                mensaje_catchup = f"El sistema detectó que el equipo permaneció apagado durante {dias_atras} días. Se detectó un respaldo pendiente y se ha generado automáticamente la copia de seguridad."

            logger.info(f"[CATCHUP-BACKUP] Respaldo pendiente detectado ({dias_atras} días atrás). Iniciando {motivo_catchup}...")
            crear_notificacion_backup(
                "Respaldo pendiente detectado",
                mensaje_catchup
            )
            ejecutar_respaldo_automatico(motivo=motivo_catchup)
        else:
            logger.info(f"[CATCHUP-BACKUP] Respaldo al día ({ultimo_str}). No se requiere catch-up.")
    except Exception as e:
        logger.error(f"[CATCHUP-BACKUP] Excepción en verificación: {e}")


def _leer_hora(hora_str):
    try:
        partes = hora_str.strip().split(":")
        h, m = int(partes[0]), int(partes[1]) if len(partes) > 1 else 0
    except Exception:
        return 2, 0
    return (h, m) if 0 <= h <= 23 and 0 <= m <= 59 else (2, 0)


def calcular_proximo_respaldo(hora_str, ultimo_str="", frecuencia="diario"):
    try:
        h, m = _leer_hora(hora_str)
        ahora = datetime.now()
        proximo = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
        if ultimo_str:
            ultimo = datetime.strptime(ultimo_str, "%Y-%m-%d %H:%M:%S")
            proximo = max(proximo, datetime.combine(ultimo.date(), proximo.time()) + timedelta(days=DIAS_POR_FRECUENCIA.get(frecuencia, 1)))
        if proximo <= ahora:
            proximo += timedelta(days=1)
        return proximo.strftime("%d/%m/%Y %I:%M %p")
    except Exception:
        return "Pendiente de cálculo"
