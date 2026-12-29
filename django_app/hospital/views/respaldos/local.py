from datetime import datetime
import logging
import os
import shutil
import tempfile
import threading

logger = logging.getLogger(__name__)

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect

from hospital.nucleo.json_rapido import guardar_json_archivo

from hospital.servicios.respaldos.cifrado import MIN_CLAVE_RESPALDO
from hospital.servicios.respaldos.base_datos import IS_SQLITE, exportar_base_datos
from hospital.servicios.respaldos.bunker import (
    SelfDeletingFile,
    crear_bunker_hibrido,
    limpiar_temporales_antiguos,
)
from hospital.servicios.respaldos.cifrado import calculate_sha256
from hospital.servicios.respaldos.entorno import BASE_DIR, MEDIA_DIR, SYSTEM_ID
from hospital.servicios.respaldos.progreso import generar_token_progreso, get_progress_file, update_progress_local
from hospital.servicios.respaldos.tareas_nube import registrar_exito_respaldo, restore_background_task


def _process_backup(request, user_id, post_data):
    custom_password = post_data.get("password", "")
    if custom_password and len(custom_password) < MIN_CLAVE_RESPALDO:
        return JsonResponse({"status": "error", "message": f"La contraseña debe tener al menos {MIN_CLAVE_RESPALDO} caracteres"}, status=400)

    if not cache.add("system_backup_lock", "true", timeout=3600):
        return JsonResponse({"status": "error", "message": "Ya hay una tarea en curso"}, status=429)

    limpiar_temporales_antiguos()
    prog_file = get_progress_file(user_id)
    if os.path.exists(prog_file):
        try:
            os.remove(prog_file)
        except OSError:
            pass

    try:
        def progress_callback(pct, msg):
            update_progress_local(user_id, msg, pct)

        progress_callback(0, "Preparando respaldo...")
        progress_callback(10, "Iniciando backup...")
        if custom_password:
            fname = f"backup_local_HYBRID_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        else:
            fname = f"backup_local_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        out_path = os.path.join(tempfile.gettempdir(), fname)
        with tempfile.TemporaryDirectory() as tmp:
            sql = os.path.join(tmp, "backup.sql")
            man = os.path.join(tmp, "manifest.json")
            exportar_base_datos(sql, progress_callback=progress_callback)
            progress_callback(30, "Firmando...")
            with open(man, "w", encoding="utf-8") as f:
                guardar_json_archivo({
                    "sys": SYSTEM_ID,
                    "sql_sha": calculate_sha256(sql),
                    "db_engine": "sqlite" if IS_SQLITE else "mariadb"
                }, f)
            progress_callback(40, "Empaquetando respaldo...")
            final_zip = crear_bunker_hibrido(tmp, sql, man, MEDIA_DIR, custom_password, progress_callback=progress_callback)
            progress_callback(100, "Integridad verificada (AES-256 + SHA-256 OK). Preparando descarga...")
            shutil.move(final_zip, out_path)
            registrar_exito_respaldo(motivo="Manual (Descarga Local)", destino="local")

        try:
            from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
            from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_INFO
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_BUNKER,
                severidad=SEV_INFO,
                accion="RESPALDO_LOCAL_DESCARGADO",
                descripcion=f"El administrador '{request.user.username}' generó y descargó el respaldo local '{fname}'.",
                usuario=request.user,
                detalles={"filename": fname, "hibrido": bool(custom_password), "integridad_verificada": True},
            )
        except Exception:
            logger.warning("No se pudo registrar respaldo local en bitácora", exc_info=True)

        if os.name == "posix":
            f = open(out_path, "rb")
            try:
                os.unlink(out_path)
            except OSError:
                pass
            return FileResponse(f, as_attachment=True, filename=fname)
        else:
            wrapped_file = SelfDeletingFile(out_path)
            return FileResponse(wrapped_file, as_attachment=True, filename=fname)
    except Exception:
        logger.exception("Error al generar respaldo local")
        update_progress_local(user_id, "Error al generar el respaldo local.", 0)
        return HttpResponse("No se pudo generar el respaldo local. Revise los registros del servidor.", status=500)
    finally:
        cache.delete("system_backup_lock")


@login_required
@csrf_protect
@never_cache
def backup_restore_view(request):
    user_id = request.user.id if request.user.is_authenticated else None

    if user_id is None:
        return redirect('adminlogin')

    if request.method == "GET" and request.GET.get("backup") == "1":
        return HttpResponse(
            "Método no permitido. Por motivos de seguridad, la generación de respaldos debe realizarse mediante POST con token CSRF.",
            status=405
        )

    if request.method == "POST":
        if request.POST.get("backup") == "true":
            return _process_backup(request, user_id, request.POST)
        else:
            if not request.FILES.get("backup_file"):
                return JsonResponse({"status": "error", "message": "No se envió ningún archivo"}, status=400)
            f = request.FILES["backup_file"]
            if f.size > 500 * 1024 * 1024:
                return JsonResponse({"status": "error", "message": "El archivo no puede superar 500 MB"}, status=400)
            if not cache.add("system_backup_lock", "true", timeout=3600):
                return JsonResponse({"status": "error", "message": "Ya hay una tarea en curso"}, status=429)
            try:
                custom_password = request.POST.get("password", "")
                update_progress_local(user_id, "Preparando motor de restauración...", 0)
                update_progress_local(user_id, "Recibiendo archivo...", 2)
                fd, temp_path = tempfile.mkstemp(suffix=".zip")
                os.close(fd)
                with open(temp_path, "wb+") as d:
                    for c in f.chunks():
                        d.write(c)
                try:
                    from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                    from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_CRITICAL
                    registrar_evento_seguridad(
                        request=request,
                        modulo=MOD_BUNKER,
                        severidad=SEV_CRITICAL,
                        accion="RESTAURACION_SISTEMA",
                        descripcion=f"El administrador '{request.user.username}' inició la restauración local del sistema.",
                        usuario=request.user,
                        detalles={"origen": "respaldo_local"},
                    )
                except Exception:
                    logger.warning("No se pudo registrar restauración local en bitácora", exc_info=True)
                t = threading.Thread(target=restore_background_task, args=(user_id, temp_path, custom_password))
                t.daemon = True
                t.start()
                return JsonResponse({"status": "started", "message": "Iniciado"})
            except Exception:
                cache.delete("system_backup_lock")
                logger.exception("Error al iniciar restauración local")
                return JsonResponse({"status": "error", "message": "No se pudo iniciar la restauración local."}, status=500)

    prog_file = get_progress_file(user_id)
    try:
        with open(prog_file, "w", encoding="utf-8") as f:
            guardar_json_archivo({"percent": 0, "message": "Sistema listo.", "status": "waiting"}, f)
    except OSError:
        pass

    disco_info = {}
    try:
        total, used, free = shutil.disk_usage(BASE_DIR)
        disco_info = {
            "total_gb": round(total / (1024**3), 1),
            "usado_gb": round(used / (1024**3), 1),
            "libre_gb": round(free / (1024**3), 1),
            "pct_usado": round((used / total) * 100, 1),
        }
    except Exception as e:
        disco_info = {"total_gb": 0, "usado_gb": 0, "libre_gb": 0, "pct_usado": 0}

    return render(
        request,
        "pc/respaldos/respaldo_local.html",
        {
            "user_id": user_id,
            "progress_token": generar_token_progreso(user_id),
            "disco_info": disco_info,
        },
    )
