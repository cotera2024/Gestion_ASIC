import ipaddress
import logging
import socket
from urllib.parse import urlparse

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.urls import reverse
from django.views.decorators.http import require_POST
import certifi

from hospital.forms.ajustes import ClientSettingsCorreoForm, ClientSettingsIAForm
from hospital.forms.respaldos import UploadJSONForm
from hospital.models import ClientSettings
from hospital.nucleo.cifrado import decrypt_value, encrypt_value
from hospital.servicios.configuracion import ia_esta_configurada, mensaje_servicio_faltante
from hospital.servicios.correo.conexion import email_credentials_available

logger = logging.getLogger(__name__)


def _validar_url_externa_ia(url, permitir_ollama_local=False):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "La URL del proveedor no es válida (debe iniciar con https://)."

    host = parsed.hostname.lower()
    if permitir_ollama_local and host in ("localhost", "127.0.0.1"):
        puerto = parsed.port or (443 if parsed.scheme == "https" else 80)
        if puerto == 11434:
            return True, None
        return False, "Ollama local solo se permite en el puerto 11434."

    if parsed.scheme != "https":
        return False, "Los proveedores remotos deben usar HTTPS."

    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except OSError:
        return False, "No se pudo resolver el servidor del proveedor."

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False, "Dirección de servidor no permitida por seguridad."

    return True, None


def _configuracion_servicios():
    return ClientSettings.objects.order_by("-updated_at").first()


def _guardar_ia(cs, form):
    endpoint = form.cleaned_data["endpoint"].strip()
    api_key = form.cleaned_data.get("api_key", "").strip()
    cs.endpoint = endpoint
    cs.ia_model = form.cleaned_data.get("ia_model", "").strip()
    if api_key:
        cs.api_key_encrypted = encrypt_value(api_key)


def _guardar_correo(cs, form):
    smtp_password = form.cleaned_data.get("smtp_password", "").strip()
    cs.smtp_email = form.cleaned_data["smtp_email"].strip()
    if smtp_password:
        cs.smtp_password_encrypted = encrypt_value(smtp_password)
    receptores = form.cleaned_data.get("receiving_users", "")
    cs.receiving_users = [e.strip() for e in receptores.split(",") if e.strip()]


@login_required
def edit_client_settings(request):
    cs = _configuracion_servicios()

    from hospital.servicios.respaldos.drive import tiene_client_secrets, drive_esta_autorizado, drive_config_valida
    json_cargado = tiene_client_secrets()
    drive_autorizado = drive_esta_autorizado() and drive_config_valida(solo_lectura=True)

    inicial_ia, inicial_correo = {}, {}
    if cs:
        inicial_ia = {"endpoint": cs.endpoint, "ia_model": cs.ia_model}
        inicial_correo = {"smtp_email": cs.smtp_email, "receiving_users": ", ".join(cs.receiving_users or [])}
    form_ia = ClientSettingsIAForm(initial=inicial_ia)
    form_correo = ClientSettingsCorreoForm(initial=inicial_correo)

    if request.method == "POST":
        seccion = request.POST.get("seccion")
        if seccion == "correo":
            form_correo = ClientSettingsCorreoForm(request.POST)
            form, guardar, aviso = form_correo, _guardar_correo, "Configuración del correo guardada correctamente."
            if form.is_valid() and not form.cleaned_data.get("smtp_password") and not (cs and cs.smtp_password_encrypted):
                form.add_error("smtp_password", "Escribe la contraseña del correo.")
        else:
            form_ia = ClientSettingsIAForm(request.POST)
            form, guardar, aviso = form_ia, _guardar_ia, "Configuración del asistente guardada correctamente."
            if form.is_valid():
                endpoint_val = form.cleaned_data["endpoint"].strip()
                ok_url, err_url = _validar_url_externa_ia(endpoint_val, permitir_ollama_local=True)
                if not ok_url:
                    form.add_error("endpoint", err_url)
        if form.is_valid():
            if not cs:
                cs = ClientSettings(user=request.user, endpoint="", ia_model="")
            guardar(cs, form)
            try:
                cs.save()
                try:
                    from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                    from hospital.servicios.seguridad.constantes import MOD_SISTEMA, SEV_INFO
                    accion_log = "CONFIG_CORREO_ACTUALIZADA" if seccion == "correo" else "CONFIG_IA_ACTUALIZADA"
                    registrar_evento_seguridad(
                        request=request,
                        modulo=MOD_SISTEMA,
                        severidad=SEV_INFO,
                        accion=accion_log,
                        descripcion=f"El administrador '{request.user.username}' actualizó la configuración de {'correo SMTP' if seccion == 'correo' else 'asistente IA'}.",
                        usuario=request.user,
                    )
                except Exception:
                    logger.warning("No se pudo registrar cambio de servicios externos en bitácora", exc_info=True)
                messages.success(request, aviso)
                return redirect("edit_client_settings")
            except Exception:
                logger.exception("Error al guardar configuración de servicios externos")
                messages.error(request, "No se pudo guardar la configuración. Intenta nuevamente.")
        else:
            messages.error(request, "No se pudo guardar. Revisa los campos marcados.")

    return render(
        request,
        "pc/ajustes/servicios_externos.html",
        {
            "form_ia": form_ia,
            "form_correo": form_correo,
            "ia_lista": ia_esta_configurada(),
            "correo_listo": email_credentials_available(),
            "upload_form": UploadJSONForm(),
            "json_cargado": json_cargado,
            "drive_autorizado": drive_autorizado,
        },
    )


@login_required
def verificar_configuracion(request, accion):
    if accion == "ia_preguntas":
        destino, completo = "ia_preguntas", ia_esta_configurada()
    elif accion == "gmail_trabajador":
        destino, completo = "gmail_trabajador", email_credentials_available()
    else:
        return redirect("admin-dashboard")

    mensaje = "" if completo else mensaje_servicio_faltante(accion, request.user)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"completo": completo, "url": reverse(destino), "mensaje": mensaje})
    if completo:
        return redirect(destino)
    messages.warning(request, mensaje)
    return redirect("admin-dashboard")


@login_required
@require_POST
def detectar_modelos_ia(request):
    import requests

    endpoint = request.POST.get("endpoint", "").strip()
    api_key = request.POST.get("api_key", "").strip()

    if not api_key:
        try:
            cs = ClientSettings.objects.filter(user=request.user).first() or ClientSettings.objects.latest("updated_at")
            if cs and cs.api_key_encrypted:
                api_key = decrypt_value(cs.api_key_encrypted) or ""
        except Exception:
            pass

    url_lower = endpoint.lower()
    tipo = "openai_compatible"
    if "api.anthropic.com" in url_lower:
        tipo = "claude"
    elif "generativelanguage.googleapis.com" in url_lower:
        tipo = "gemini"
    elif "localhost:11434" in url_lower or "127.0.0.1:11434" in url_lower:
        tipo = "ollama"
    elif "api.groq.com" in url_lower:
        tipo = "groq"
    elif "api.deepseek.com" in url_lower:
        tipo = "deepseek"
    elif "openrouter.ai" in url_lower:
        tipo = "openrouter"

    if not api_key and tipo != "ollama":
        return JsonResponse({
            "ok": False,
            "error": "Por favor ingresa la API Key para conectar con el proveedor.",
            "modelos": []
        }, status=400)

    modelos = []
    error_msg = None

    try:
        if tipo == "claude":
            r = requests.get(
                "https://api.anthropic.com/v1/models",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                timeout=7,
                verify=certifi.where()
            )
            if r.status_code == 200:
                data = r.json().get("data", [])
                modelos = [m.get("id") for m in data if m.get("id")]
            else:
                error_msg = f"Anthropic ({r.status_code}): {r.text[:120]}"

        elif tipo == "gemini":
            r = requests.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers={"x-goog-api-key": api_key},
                timeout=7,
                verify=certifi.where(),
                allow_redirects=False,
            )
            if r.status_code == 200:
                for m in r.json().get("models", []):
                    methods = m.get("supportedGenerationMethods", [])
                    name = m.get("name", "").replace("models/", "")
                    if "generateContent" in methods and "gemini" in name:
                        modelos.append(name)
            else:
                error_msg = f"Gemini respondió con estado HTTP {r.status_code}. Verifique la API Key."

        elif tipo == "ollama":
            parsed = urlparse(endpoint)
            base_url = f"{parsed.scheme or 'http'}://{parsed.netloc or 'localhost:11434'}"
            ok_url, err_url = _validar_url_externa_ia(base_url, permitir_ollama_local=True)
            if not ok_url:
                return JsonResponse({"ok": False, "error": err_url, "modelos": []}, status=400)
            r = requests.get(f"{base_url}/api/tags", timeout=5, allow_redirects=False)
            if r.status_code == 200:
                for m in r.json().get("models", []):
                    name = m.get("name")
                    if name:
                        modelos.append(name)
            else:
                error_msg = f"Ollama no respondió en {base_url} ({r.status_code})"

        else:
            if "/chat/completions" in endpoint:
                models_url = endpoint.replace("/chat/completions", "/models")
            elif "/v1" in endpoint:
                models_url = endpoint.split("/v1")[0] + "/v1/models"
            else:
                parsed = urlparse(endpoint)
                models_url = f"{parsed.scheme}://{parsed.netloc}/v1/models"

            ok_url, err_url = _validar_url_externa_ia(models_url, permitir_ollama_local=False)
            if not ok_url:
                return JsonResponse({"ok": False, "error": err_url, "modelos": []}, status=400)

            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            r = requests.get(models_url, headers=headers, timeout=7, verify=certifi.where(), allow_redirects=False)
            if r.status_code == 200:
                raw_models = r.json().get("data", [])
                ignorar = ("whisper", "tts", "dall-e", "embedding", "moderation", "davinci", "babbage", "curie", "ada", "realtime")
                for m in raw_models:
                    mid = m.get("id") if isinstance(m, dict) else str(m)
                    if mid and not any(ign in mid.lower() for ign in ignorar):
                        modelos.append(mid)

                def sort_key(m_name):
                    ml = m_name.lower()
                    if "4o" in ml or "llama-3.3" in ml or "deepseek" in ml or "sonnet" in ml:
                        return 0
                    if "mini" in ml or "instant" in ml:
                        return 1
                    return 2
                modelos.sort(key=sort_key)
            else:
                error_msg = f"Proveedor ({r.status_code}): {r.text[:120]}"

    except Exception:
        logger.exception("Error consultando modelos de IA en proveedor externo")
        error_msg = "No se pudo establecer conexión con el proveedor de IA. Verifique el endpoint y la conexión."

    if not modelos:
        return JsonResponse({
            "ok": False,
            "error": error_msg or "No se pudieron obtener modelos del proveedor.",
            "modelos": []
        }, status=502)

    return JsonResponse({
        "ok": True,
        "modelos": modelos
    })
