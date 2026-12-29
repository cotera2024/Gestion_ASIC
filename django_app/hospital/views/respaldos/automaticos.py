from datetime import datetime
import logging
import os
import shutil
import tempfile
import threading

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from hospital.nucleo.json_rapido import cargar_json_archivo
from hospital.nucleo.reglas import validar_hora
from hospital.servicios.respaldos.progreso import generar_token_progreso
from hospital.servicios.respaldos.automaticos import (
    AUTO_BACKUP_DIR,
    DESTINOS_DE_RESPALDO,
    DIAS_POR_FRECUENCIA,
    calcular_proximo_respaldo,
    ejecutar_respaldo_automatico,
    guardar_config_backup_auto,
    obtener_config_backup_auto,
)
from hospital.servicios.respaldos.drive import check_internet_connection, drive_config_valida
from hospital.servicios.respaldos.progreso import update_progress_local
from hospital.servicios.respaldos.tareas_nube import restore_background_task

logger = logging.getLogger(__name__)


@login_required
def monitor_respaldos(request):
    config = obtener_config_backup_auto()
    os.makedirs(AUTO_BACKUP_DIR, exist_ok=True)

    backups_list = []
    if os.path.exists(AUTO_BACKUP_DIR):
        archivos = [
            f for f in os.listdir(AUTO_BACKUP_DIR)
            if f.startswith("ASIC_AUTO_") and f.endswith(".zip")
        ]

        for arc in archivos:
            ruta_zip = os.path.join(AUTO_BACKUP_DIR, arc)
            ruta_meta = os.path.join(AUTO_BACKUP_DIR, arc[:-4] + ".meta.json")

            meta = None
            if os.path.exists(ruta_meta):
                try:
                    with open(ruta_meta, "r", encoding="utf-8") as fm:
                        meta = cargar_json_archivo(fm)
                except Exception as e:
                    logger.warning(f"Error leyendo metadatos de {arc}: {e}")

            if not meta:
                mtime = os.path.getmtime(ruta_zip)
                dt = datetime.fromtimestamp(mtime)
                tamano_mb = round(os.path.getsize(ruta_zip) / (1024 * 1024), 2)
                meta = {
                    "filename": arc,
                    "timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "fecha_legible": dt.strftime("%d/%m/%Y %I:%M %p"),
                    "motivo": "Automático",
                    "tamano_mb": tamano_mb,
                    "motor_bd": "Desconocido",
                    "destino_configurado": "local",
                    "subido_a_nube": False,
                    "estadisticas": {
                        "trabajadores": {"total": 0, "activos": 0, "jubilados": 0, "reposo": 0, "suspendidos": 0, "incapacitados": 0, "egresados": 0, "fallecidos": 0},
                        "noticias": 0,
                        "planillas": 0,
                        "expedientes": 0,
                        "documentos": 0,
                    }
                }

            backups_list.append(meta)

    backups_list.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    proximo_str = calcular_proximo_respaldo(config.get("hora_ejecucion", "02:00"), config.get("ultimo_respaldo", ""), config.get("frecuencia", "diario"))
    drive_disponible = check_internet_connection() and drive_config_valida(solo_lectura=True)

    context = {
        "config": config,
        "backups": backups_list,
        "total_backups": len(backups_list),
        "proximo_respaldo": proximo_str,
        "drive_disponible": drive_disponible,
        "user_id": request.user.id,
        "progress_token": generar_token_progreso(request.user.id),
    }
    return render(request, "pc/respaldos/respaldos_automaticos.html", context)


@login_required
@csrf_protect
@require_POST
def guardar_configuracion_backup(request):
    config = obtener_config_backup_auto()

    frecuencia = request.POST.get("frecuencia", "diario")
    nueva_hora = request.POST.get("hora_ejecucion", "02:00").strip()
    destino_solicitado = request.POST.get("destino", "local")
    error = None
    if frecuencia not in DIAS_POR_FRECUENCIA:
        error = "La frecuencia elegida no es válida."
    elif not validar_hora(nueva_hora):
        error = "La hora de ejecución no es válida."
    elif destino_solicitado not in DESTINOS_DE_RESPALDO:
        error = "El destino elegido no es válido."
    if error:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": error}, status=400)
        messages.error(request, error)
        return redirect("monitor_respaldos")

    esta_habilitado = request.POST.get("enabled") in ["true", "on", "1"]
    config["enabled"] = esta_habilitado

    drive_ok = settings.ASIC_ONLINE and check_internet_connection() and drive_config_valida(solo_lectura=True)

    if destino_solicitado in ["nube", "hibrido"] and not drive_ok:
        config["destino"] = "local"
        if request.headers.get("x-requested-with") != "XMLHttpRequest":
            messages.warning(request, "Google Drive no está disponible o vinculado. El destino se ajustó automáticamente a 'Local'.")
    else:
        config["destino"] = destino_solicitado

    config["frecuencia"] = frecuencia
    config["hora_ejecucion"] = nueva_hora

    try:
        retencion = int(request.POST.get("retencion_maxima", 7))
        config["retencion_maxima"] = max(1, min(retencion, 50))
    except (ValueError, TypeError):
        config["retencion_maxima"] = 7

    guardar_config_backup_auto(config)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"status": "ok", "message": "Configuración guardada exitosamente."})

    if cache.get("system_backup_lock"):
        messages.info(request, "ℹ️ Hay un respaldo actualmente en curso que finalizará con normalidad.")

    messages.success(request, "Configuración de respaldos automáticos actualizada correctamente.")
    return redirect("monitor_respaldos")


@login_required
@csrf_protect
@require_POST
def ejecutar_respaldo_ahora(request):
    if cache.get("system_backup_lock"):
        return JsonResponse({"status": "busy", "message": "Ya existe una tarea de respaldo en ejecución."}, status=429)

    def _ejecutar():
        ejecutar_respaldo_automatico(motivo="Manual bajo demanda")

    t = threading.Thread(target=_ejecutar)
    t.daemon = True
    t.start()

    return JsonResponse({
        "status": "started",
        "message": "Respaldo iniciado en segundo plano. Se le notificará al finalizar."
    })


@login_required
@csrf_protect
@require_POST
def eliminar_respaldo_auto(request):
    raw_filename = request.POST.get("filename", "")
    filename = os.path.basename(raw_filename)

    if not filename.startswith("ASIC_AUTO_") or not filename.endswith(".zip"):
        return JsonResponse({"status": "error", "message": "Nombre de archivo inválido."}, status=400)

    ruta_zip = os.path.join(AUTO_BACKUP_DIR, filename)
    ruta_meta = os.path.join(AUTO_BACKUP_DIR, filename[:-4] + ".meta.json")

    eliminado = False
    if os.path.exists(ruta_zip):
        try:
            os.remove(ruta_zip)
            eliminado = True
        except Exception:
            logger.exception("Error al eliminar archivo de respaldo automático %s", filename)
            return JsonResponse({"status": "error", "message": "No se pudo eliminar el archivo de respaldo."}, status=500)

    if os.path.exists(ruta_meta):
        try:
            os.remove(ruta_meta)
        except Exception:
            logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)

    if eliminado:
        try:
            from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
            from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_WARNING
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_BUNKER,
                severidad=SEV_WARNING,
                accion="RESPALDO_ELIMINADO",
                descripcion=f"El usuario '{request.user.username}' eliminó el archivo de respaldo '{filename}'.",
                detalles={"filename": filename}
            )
        except Exception:
            logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)
        return JsonResponse({"status": "ok", "message": f"Respaldo {filename} eliminado correctamente."})
    return JsonResponse({"status": "error", "message": "El archivo especificado no existe."}, status=404)


@login_required
def descargar_respaldo_auto(request, filename):
    safe_filename = os.path.basename(filename)
    if not safe_filename.startswith("ASIC_AUTO_") or not safe_filename.endswith(".zip"):
        return HttpResponse("Nombre de archivo no permitido", status=400)

    ruta_zip = os.path.join(AUTO_BACKUP_DIR, safe_filename)
    if not os.path.exists(ruta_zip):
        return HttpResponse("Archivo no encontrado", status=404)

    try:
        from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
        from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_INFO
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_BUNKER,
            severidad=SEV_INFO,
            accion="RESPALDO_DESCARGADO",
            descripcion=f"El usuario '{request.user.username}' descargó el archivo de respaldo '{safe_filename}'.",
            detalles={"filename": safe_filename}
        )
    except Exception:
        logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)

    return FileResponse(open(ruta_zip, "rb"), as_attachment=True, filename=safe_filename)


@login_required
@csrf_protect
@require_POST
def restaurar_respaldo_auto(request):
    user_id = request.user.id
    raw_filename = request.POST.get("filename", "")
    filename = os.path.basename(raw_filename)

    if not filename.startswith("ASIC_AUTO_") or not filename.endswith(".zip"):
        return JsonResponse({"status": "error", "message": "Nombre de archivo inválido."}, status=400)

    ruta_zip = os.path.join(AUTO_BACKUP_DIR, filename)
    if not os.path.exists(ruta_zip):
        return JsonResponse({"status": "error", "message": "El respaldo no existe en el disco."}, status=404)

    if not cache.add("system_backup_lock", "true", timeout=3600):
        return JsonResponse({"status": "busy", "message": "Ya hay otra tarea de respaldo o restauración en curso."}, status=429)
    try:
        update_progress_local(user_id, "Preparando restauración desde Monitor...", 0)
        fd, temp_path = tempfile.mkstemp(suffix=".zip")
        os.close(fd)
        shutil.copy2(ruta_zip, temp_path)

        try:
            from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
            from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_CRITICAL
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_BUNKER,
                severidad=SEV_CRITICAL,
                accion="RESTAURACION_SISTEMA",
                descripcion=f"El usuario '{request.user.username}' inició la restauración del sistema desde '{filename}'.",
                detalles={"filename": filename, "origen": "monitor_respaldos"}
            )
        except Exception:
            logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)

        t = threading.Thread(target=restore_background_task, args=(user_id, temp_path, None))
        t.daemon = True
        t.start()

        return JsonResponse({"status": "started", "message": "Restauración iniciada en segundo plano."})
    except Exception:
        cache.delete("system_backup_lock")
        logger.exception("Error al iniciar restauración desde respaldo automático %s", filename)
        return JsonResponse({"status": "error", "message": "No se pudo iniciar la restauración."}, status=500)
