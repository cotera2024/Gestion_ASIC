import logging
import os
import threading
import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from hospital.nucleo.json_rapido import de_json

from hospital.servicios.respaldos.cifrado import MIN_CLAVE_RESPALDO
from hospital.servicios.respaldos.base_datos import DB_NAME
from hospital.servicios.respaldos.drive import (
    GoogleAuth,
    _decrypt_vault,
    _drive_auth_dir,
    _encrypt_vault,
    _gauth_config,
    _get_drive,
    drive_config_valida,
    drive_esta_autorizado,
    drive_vault_lock,
    estado_configuracion_drive,
    tiene_client_secrets,
)
from hospital.servicios.respaldos.entorno import MEDIA_DIR
from hospital.servicios.respaldos.progreso import update_task_state_cloud
from hospital.servicios.respaldos.tareas_nube import backup_worker_cloud, restore_worker_cloud

logger = logging.getLogger(__name__)


CACHE_DRIVE_RESUMEN_KEY = "drive_nube_resumen_v1"
CACHE_DRIVE_RESUMEN_TTL = 60


@login_required
@never_cache
def nube(request):
    for _ in messages.get_messages(request):
        pass
    drive_backups = []
    mensaje = ""
    quota_used = 0
    quota_total = 1

    class BackupFile:
        def __init__(self, f):
            self.id = f.get("id")
            self.title = f.get("title")
            self.createdDate = f.get("createdDate")

    resumen_cache = cache.get(CACHE_DRIVE_RESUMEN_KEY)
    if resumen_cache is not None:
        quota_used = resumen_cache.get("quota_used", 0)
        quota_total = resumen_cache.get("quota_total", 1)
        drive_backups = [BackupFile(f) for f in resumen_cache.get("files", [])]
    else:
        drive, err = _get_drive()
        if drive:
            try:
                about = drive.auth.service.about().get().execute()
                quota_used = int(about.get('quotaBytesUsedAggregate', 0))
                quota_total = int(about.get('quotaBytesTotal', 1))
                flist = drive.ListFile({"q": "(title contains 'ASIC_' and title contains '.zip') and trashed=false"}).GetList()
                sfiles = sorted(flist, key=lambda x: x.get("createdDate", ""), reverse=True)
                files_data = [
                    {"id": f.get("id"), "title": f.get("title"), "createdDate": f.get("createdDate")}
                    for f in sfiles
                ]
                drive_backups = [BackupFile(f) for f in files_data]
                cache.set(
                    CACHE_DRIVE_RESUMEN_KEY,
                    {"quota_used": quota_used, "quota_total": quota_total, "files": files_data},
                    timeout=CACHE_DRIVE_RESUMEN_TTL,
                )
            except Exception:
                logger.exception("Error listando respaldos en Google Drive")
                mensaje = "No se pudo consultar la lista de respaldos en Google Drive."
        else:
            mensaje = f"Estado: {err}"
    request.session["backup_token"] = uuid.uuid4().hex
    estado_drive = estado_configuracion_drive()

    return render(
        request,
        "pc/respaldos/respaldo_nube.html",
        {
            "mensaje": mensaje,
            "drive_backups": drive_backups,
            "backup_token": request.session["backup_token"],
            "quota_used": quota_used,
            "quota_total": quota_total,
            "drive_configurada": estado_drive["configurada"],
            "drive_motivo": estado_drive["motivo"],
            "drive_mensaje": estado_drive["mensaje"],
            "json_cargado": tiene_client_secrets(),
            "drive_autorizado": drive_esta_autorizado(),
        },
    )


@login_required
@csrf_protect
def backup_en_nube(request):
    if request.method != "POST":
        return JsonResponse({"error": "Método inválido"}, status=405)
    custom_password = request.POST.get("password", "")
    if custom_password and len(custom_password) < MIN_CLAVE_RESPALDO:
        return JsonResponse({"error": f"La contraseña debe tener al menos {MIN_CLAVE_RESPALDO} caracteres"}, status=400)
    drive, err = _get_drive()
    if not drive:
        return JsonResponse({"error": str(err)}, status=500)
    if not cache.add("system_backup_lock", "true", timeout=3600):
        return JsonResponse({"error": "Ocupado"}, status=429)
    tid = str(uuid.uuid4())
    update_task_state_cloud(tid, 0, "Iniciando...")
    t = threading.Thread(target=backup_worker_cloud, args=(tid, drive, DB_NAME, MEDIA_DIR, custom_password))
    t.daemon = True
    t.start()
    return JsonResponse({"status": "started", "task_id": tid})


@login_required
@csrf_protect
def restaurar_backup_drive(request):
    if request.method != "POST":
        return JsonResponse({"error": "Método inválido"}, status=405)
    file_id = (request.POST.get("file_id") or "").strip()
    if not file_id:
        return JsonResponse({"error": "file_id requerido"}, status=400)
    drive, err = _get_drive()
    if not drive:
        return JsonResponse({"error": str(err)}, status=500)
    if not cache.add("system_backup_lock", "true", timeout=3600):
        return JsonResponse({"error": "Ocupado"}, status=429)
    custom_password = request.POST.get("password", "")
    try:
        from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
        from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_CRITICAL
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_BUNKER,
            severidad=SEV_CRITICAL,
            accion="RESTAURACION_SISTEMA",
            descripcion=f"El administrador '{request.user.username}' inició la restauración desde Google Drive.",
            usuario=request.user,
            detalles={"origen": "google_drive", "file_id": file_id[:64]},
        )
    except Exception:
        logger.warning("No se pudo registrar restauración Drive en bitácora", exc_info=True)
    tid = str(uuid.uuid4())
    update_task_state_cloud(tid, 0, "Iniciando restauración...")
    t = threading.Thread(target=restore_worker_cloud, args=(tid, drive, file_id, DB_NAME, MEDIA_DIR, custom_password))
    t.daemon = True
    t.start()
    return JsonResponse({"status": "started", "task_id": tid})


@login_required
@csrf_protect
@require_POST
def borrar_backup_drive(request):
    file_id = (request.POST.get("file_id") or "").strip()
    if not file_id:
        return JsonResponse({"error": "file_id requerido"}, status=400)
    drive, _ = _get_drive()
    if drive:
        try:
            drive.CreateFile({"id": file_id}).Delete()
            cache.delete(CACHE_DRIVE_RESUMEN_KEY)
            try:
                from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_WARNING
                registrar_evento_seguridad(
                    request=request,
                    modulo=MOD_BUNKER,
                    severidad=SEV_WARNING,
                    accion="RESPALDO_NUBE_ELIMINADO",
                    descripcion=f"El administrador '{request.user.username}' eliminó un respaldo en Google Drive.",
                    usuario=request.user,
                    detalles={"file_id": file_id[:64]},
                )
            except Exception:
                logger.warning("No se pudo registrar borrado en Drive en bitácora", exc_info=True)
            return JsonResponse({"status": "deleted"})
        except Exception:
            logger.exception("Error al eliminar respaldo en Google Drive")
            return JsonResponse({"error": "No se pudo eliminar el respaldo en Google Drive."}, status=500)
    return JsonResponse({"error": "Google Drive no está disponible."}, status=500)


@login_required
def check_task_status(request, task_id):
    d = cache.get(f"task_progress_{task_id}")
    if not d:
        return JsonResponse({"status": "unknown"}, status=404)
    if d.get("status") in ["finished", "error"]:
        cache.delete("system_backup_lock")
    return JsonResponse(d)


@login_required
@csrf_protect
def subir_json_drive(request):
    if request.method == "POST":
        if "file" not in request.FILES:
            messages.error(request, "No se seleccionó ningún archivo.")
            return redirect("edit_client_settings")
        archivo = request.FILES["file"]
        if archivo.size > 2 * 1024 * 1024:
            messages.error(request, "El archivo no puede superar 2 MB.")
            return redirect("edit_client_settings")
        if not archivo.name.lower().endswith(".json"):
            messages.error(request, "Archivo inválido. Debe tener extensión .json.")
            return redirect("edit_client_settings")
        try:
            archivo.seek(0)
            raw_bytes = archivo.read()
            parsed = de_json(raw_bytes)
        except Exception:
            messages.error(request, "El archivo no es un JSON sintácticamente válido.")
            return redirect("edit_client_settings")

        if not isinstance(parsed, dict) or not any(
            isinstance(parsed.get(k), dict) and parsed[k].get("client_id")
            for k in ("installed", "web")
        ):
            messages.error(
                request,
                "El archivo JSON no corresponde a credenciales OAuth válidas de Google Drive (faltan claves 'installed'/'web' y 'client_id').",
            )
            return redirect("edit_client_settings")

        dest = os.path.join(_drive_auth_dir(), "client_secrets.json")
        try:
            with open(dest, "wb") as f:
                f.write(raw_bytes)
        except Exception:
            logger.exception("Error al guardar client_secrets.json de Drive")
            messages.error(request, "No se pudo guardar el archivo de credenciales en disco.")
            return redirect("edit_client_settings")

        with drive_vault_lock:
            try:
                _encrypt_vault(preservar_archivos=True)
            except Exception as e:
                logger.warning(f"Aviso al asegurar bóveda: {e}")

        messages.success(request, "Archivo JSON de configuración cargado correctamente.")
        return redirect("edit_client_settings")
    return redirect("edit_client_settings")


@login_required
@require_POST
def reautorizar_drive(request):
    with drive_vault_lock:
        try:
            _decrypt_vault()
            base = _drive_auth_dir()
            cred_file = os.path.join(base, "credentials.json")
            secrets_file = os.path.join(base, "client_secrets.json")
            if not os.path.exists(secrets_file):
                messages.error(request, "Falta el archivo JSON de configuración (debes subirlo primero).")
                return redirect("edit_client_settings")
            if os.path.exists(cred_file):
                os.remove(cred_file)
            gauth = GoogleAuth(settings_file=os.path.join(str(settings.BASE_DIR), "settings.yaml"))
            gauth.settings.update(_gauth_config())
            gauth.GetFlow()
            gauth.flow.params.update({"access_type": "offline", "prompt": "consent"})
            gauth.LocalWebserverAuth(port_numbers=[8080, 8090, 8095])
            gauth.SaveCredentialsFile(cred_file)
            cache.delete(CACHE_DRIVE_RESUMEN_KEY)
            messages.success(request, "Google Drive autorizado correctamente.")
        except Exception:
            logger.exception("Error en reautorizar_drive")
            messages.error(request, "No se pudo completar la autorización con Google Drive. Verifique las credenciales y conexión.")
        finally:
            _encrypt_vault()
    return redirect("edit_client_settings")


@login_required
@never_cache
def pasarela_nube(request):
    if drive_config_valida(solo_lectura=True):
        return redirect("nube")
    messages.error(request, "activar_modal_drive")
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(referer)
    return redirect("admin_sistema")


@login_required
def verificar_drive_config(request):
    return JsonResponse({"ok": drive_config_valida(True)})
