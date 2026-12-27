import logging
import base64
import datetime
import hashlib
import hmac
import re
import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.urls import reverse

from asic_core.red_local import ip_del_cliente
from hospital.forms.acceso import (
    EstablecerNuevaClaveForm,
    RecuperarPorLlaveForm,
    RecuperarPorPreguntasIdentificarForm,
    RecuperarPorPreguntasResponderForm,
)
from hospital.nucleo.json_rapido import a_json_bytes, de_json

logger = logging.getLogger(__name__)


MAX_FALLOS_LLAVE = 5
BLOQUEO_LLAVE_SEGUNDOS = 900
RECOVERY_SESSION_TTL_SEGUNDOS = 600
MAX_IDENTIFICACIONES_PREGUNTAS = 10


# recuperacion con llave y preguntas pq en modo optimo donde no hay internet no funciona el correo y asi es mas facil ps
def descargar_llave_registro_view(request):
    template_name = (
        "mobile/acceso/descargar_llave.html"
        if getattr(request, "is_mobile", False)
        else "pc/acceso/descargar_llave.html"
    )

    recovery_key = request.session.get("pending_recovery_key")
    username = request.session.get("pending_recovery_username")

    if not recovery_key or not username:
        messages.info(request, "No hay ningún archivo de recuperación pendiente.")
        return redirect("adminlogin")

    if request.method == "POST":
        request.session.pop("pending_recovery_key", None)
        request.session.pop("pending_recovery_username", None)
        messages.success(
            request,
            f"Registro completado. Inicie sesión con el usuario '{username}'."
        )
        return redirect("adminlogin")

    context = {
        "recovery_key": recovery_key,
        "username": username,
    }
    return render(request, template_name, context)


def _generar_firma_recovery(token, username):
    secret = settings.SECRET_KEY.encode()
    msg = f"{username.strip().lower()}:{token.strip()}".encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def _verificar_firma_recovery(token, username, firma):
    esperada = _generar_firma_recovery(token, username)
    return hmac.compare_digest(esperada, firma)


def descargar_archivo_key_view(request):
    recovery_key = request.session.get("pending_recovery_key")
    username = request.session.get("pending_recovery_username")

    if not recovery_key or not username:
        return HttpResponse("No hay ningún archivo disponible para descargar.", status=400)

    ahora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    firma = _generar_firma_recovery(recovery_key, username)

    payload = {
        "version": "ASIC-SEC-V2",
        "user": username,
        "token": recovery_key,
        "issued_at": ahora,
        "signature": firma,
    }
    blob_b64 = base64.b64encode(a_json_bytes(payload)).decode()

    contenido = (
        "===================================================================\n"
        "             SISTEMA ASIC - ARCHIVO DE RECUPERACIÓN DE ACCESO      \n"
        "===================================================================\n"
        "ESTRICTAMENTE CONFIDENCIAL - NO MODIFIQUE NI COMPARTA ESTE ARCHIVO\n\n"
        f"USUARIO: {username}\n"
        f"FECHA_EMISION: {ahora}\n"
        "\n"
        "-----BEGIN ASIC RECOVERY BLOB-----\n"
        f"{blob_b64}\n"
        "-----END ASIC RECOVERY BLOB-----\n\n"
        "-------------------------------------------------------------------\n"
        "                     INSTRUCCIONES DE IMPORTACIÓN                  \n"
        "-------------------------------------------------------------------\n"
        "1. Guarde este archivo en un medio seguro (pendrive o disco externo).\n"
        "2. Para restablecer su contraseña administrativa en caso de olvido:\n"
        "   - En la pantalla de Login, seleccione '¿Olvidaste tu contraseña?'\n"
        "   - Elija 'Llave Digital de Rescate (.key)'\n"
        "   - Cargue o arrastre este archivo .key para validación instantánea.\n"
        "3. El sistema verificará la integridad criptográfica 100% offline.\n"
        "===================================================================\n"
    )

    response = HttpResponse(contenido, content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="llave_rescate_{username}.key"'
    return response


def recuperar_por_llave_view(request):
    template_name = (
        "mobile/acceso/recuperar_con_llave.html"
        if getattr(request, "is_mobile", False)
        else "pc/acceso/recuperar_con_llave.html"
    )

    clave_fallos = f"sec_fails_llave_{ip_del_cliente(request)}"
    if cache.get(clave_fallos, 0) >= MAX_FALLOS_LLAVE:
        messages.error(request, "Recuperación bloqueada por exceso de intentos fallidos. Espere 15 minutos.")
        return redirect("adminlogin")

    form = RecuperarPorLlaveForm(request.POST or None, request.FILES or None)

    if request.method == "POST" and form.is_valid():
        username = form.cleaned_data["username"].strip()
        archivo = form.cleaned_data.get("archivo_key")

        token_valido = None
        try:
            if hasattr(archivo, "seek"):
                archivo.seek(0)
            raw_text = archivo.read().decode("utf-8", errors="ignore")
            match_blob = re.search(
                r"-----BEGIN ASIC RECOVERY BLOB-----\s*([A-Za-z0-9+/=\s]+?)\s*-----END ASIC RECOVERY BLOB-----",
                raw_text,
                re.DOTALL
            )
            if match_blob:
                b64_str = re.sub(r"\s+", "", match_blob.group(1))
                data_json = de_json(base64.b64decode(b64_str))
                token_user = data_json.get("user", "").strip()
                token_val = data_json.get("token", "").strip()
                token_sig = data_json.get("signature", "").strip()

                if token_user.lower() == username.lower():
                    if _verificar_firma_recovery(token_val, token_user, token_sig):
                        token_valido = token_val

            if not token_valido:
                match_old = re.search(r"ASIC-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}", raw_text)
                if match_old:
                    token_valido = match_old.group(0).strip()
        except Exception:
            token_valido = None

        if token_valido:
            key_hash = hashlib.sha256(token_valido.encode()).hexdigest()
            user = User.objects.filter(username__iexact=username, is_active=True).first()
            if user:
                perfil = getattr(user, "perfil_seguridad", None)
                if perfil and perfil.recovery_key_hash and hmac.compare_digest(str(perfil.recovery_key_hash), key_hash):
                    request.session["recovery_authorized_user_id"] = user.id
                    request.session["recovery_authorized_method"] = "llave_archivo"
                    request.session["recovery_authorized_exp"] = time.time() + RECOVERY_SESSION_TTL_SEGUNDOS
                    cache.delete(clave_fallos)
                    return redirect("establecer_nueva_clave")

        fallos = cache.get(clave_fallos, 0) + 1
        cache.set(clave_fallos, fallos, timeout=BLOQUEO_LLAVE_SEGUNDOS)
        if fallos >= MAX_FALLOS_LLAVE:
            from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
            from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_CRITICAL
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_AUTH,
                severidad=SEV_CRITICAL,
                accion="BLOQUEO_RECUPERACION_LLAVE",
                descripcion=f"Recuperación por llave bloqueada tras {fallos} intentos fallidos.",
                usuario=None,
            )

        messages.error(
            request,
            "El archivo de rescate .key es inválido, ha sido modificado o no corresponde al usuario indicado."
        )

    return render(request, template_name, {"form": form})


def _verificar_hash_respuesta(respuesta_plana, hash_almacenado):
    if not hash_almacenado or not respuesta_plana:
        return False
    from django.contrib.auth.hashers import check_password
    if hash_almacenado.startswith(("pbkdf2_", "argon2", "bcrypt")):
        return check_password(respuesta_plana, hash_almacenado)
    return hmac.compare_digest(
        hashlib.sha256(respuesta_plana.encode()).hexdigest(),
        str(hash_almacenado),
    )


def recuperar_por_preguntas_view(request):
    template_name = (
        "mobile/acceso/recuperar_con_preguntas.html"
        if getattr(request, "is_mobile", False)
        else "pc/acceso/recuperar_con_preguntas.html"
    )

    client_ip = ip_del_cliente(request)
    username = request.GET.get("username", "").strip() or request.POST.get("username", "").strip()
    user = None
    perfil = None

    if username:
        user = User.objects.filter(username__iexact=username, is_active=True).first()
        if user:
            perfil = getattr(user, "perfil_seguridad", None)

    user_key = (username or "anon").lower()
    lock_key = f"sec_blocked_preguntas_{client_ip}_{user_key}"
    fails_key = f"sec_fails_preguntas_{client_ip}_{user_key}"

    exp_lock = cache.get(lock_key)
    if exp_lock:
        tiempo_restante = int(max(0, exp_lock - time.time()))
        minutos = max(1, int(round(tiempo_restante / 60)))
        messages.error(
            request,
            f"Recuperación temporalmente bloqueada por exceso de intentos fallidos. Espere {minutos} minuto(s) para reintentar."
        )
        return redirect("adminlogin")

    if not user or not perfil:
        form_identificar = RecuperarPorPreguntasIdentificarForm(request.POST or None)
        if request.method == "POST" and "identificar" in request.POST:
            clave_id_ip = f"sec_identificar_preguntas_{client_ip}"
            if cache.get(clave_id_ip, 0) >= MAX_IDENTIFICACIONES_PREGUNTAS:
                messages.error(
                    request,
                    "Demasiados intentos de identificación. Espere unos minutos antes de reintentar.",
                )
                return redirect("adminlogin")
            if not cache.add(clave_id_ip, 1, timeout=900):
                try:
                    cache.incr(clave_id_ip)
                except ValueError:
                    cache.set(clave_id_ip, 1, timeout=900)
            if form_identificar.is_valid():
                uname = form_identificar.cleaned_data["username"].strip()
                target_user = User.objects.filter(username__iexact=uname, is_active=True).first()
                target_perfil = getattr(target_user, "perfil_seguridad", None) if target_user else None
                if target_user and target_perfil and target_perfil.pregunta_1 and target_perfil.pregunta_2:
                    return redirect(f"{reverse('recuperar_por_preguntas')}?username={uname}")
                else:
                    messages.error(
                        request,
                        "El usuario no existe, está suspendido o no tiene preguntas de seguridad configuradas."
                    )
        return render(request, template_name, {
            "form_identificar": form_identificar,
            "fase": "identificar",
        })

    form_respuestas = RecuperarPorPreguntasResponderForm(request.POST or None)
    if request.method == "POST" and "responder" in request.POST:
        if form_respuestas.is_valid():
            r1 = form_respuestas.cleaned_data["respuesta_1"].strip().lower()
            r2 = form_respuestas.cleaned_data["respuesta_2"].strip().lower()

            ok1 = _verificar_hash_respuesta(r1, perfil.respuesta_1_hash)
            ok2 = _verificar_hash_respuesta(r2, perfil.respuesta_2_hash)

            if ok1 and ok2:
                cache.delete(fails_key)
                cache.delete(lock_key)
                request.session["recovery_authorized_user_id"] = user.id
                request.session["recovery_authorized_method"] = "preguntas"
                request.session["recovery_authorized_exp"] = time.time() + RECOVERY_SESSION_TTL_SEGUNDOS
                return redirect("establecer_nueva_clave")
            else:
                intentos = cache.get(fails_key, 0) + 1
                cache.set(fails_key, intentos, timeout=900)
                restantes = max(0, 3 - intentos)

                if intentos >= 3:
                    cache.set(lock_key, time.time() + 900, timeout=900)
                    try:
                        from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                        from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_CRITICAL
                        registrar_evento_seguridad(
                            request=request,
                            modulo=MOD_AUTH,
                            severidad=SEV_CRITICAL,
                            accion="FUERZA_BRUTA_PREGUNTAS",
                            descripcion=f"Se detectaron 3 intentos fallidos consecutivos en la recuperación por preguntas para el usuario '{user.username}' desde {client_ip}. Acceso bloqueado durante 15 minutos.",
                            usuario=user.username,
                            ip=client_ip,
                            detalles={"intentos": intentos, "bloqueo_minutos": 15}
                        )
                    except Exception:
                        logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)
                    messages.error(
                        request,
                        "Ha superado el límite de 3 intentos fallidos. Por seguridad institucional, la recuperación de este usuario ha sido bloqueada durante 15 minutos."
                    )
                    return redirect("adminlogin")
                else:
                    messages.error(
                        request,
                        f"Una o más respuestas son incorrectas. Le queda(n) {restantes} intento(s) antes del bloqueo temporal."
                    )

    return render(request, template_name, {
        "fase": "responder",
        "username": user.username,
        "pregunta_1": perfil.pregunta_1,
        "pregunta_2": perfil.pregunta_2,
        "form_respuestas": form_respuestas,
    })


def establecer_nueva_clave_view(request):
    template_name = (
        "mobile/acceso/establecer_contrasena.html"
        if getattr(request, "is_mobile", False)
        else "pc/acceso/establecer_contrasena.html"
    )

    user_id = request.session.get("recovery_authorized_user_id")
    exp_ts = request.session.get("recovery_authorized_exp")
    if not user_id or (exp_ts is not None and time.time() > float(exp_ts)):
        request.session.pop("recovery_authorized_user_id", None)
        request.session.pop("recovery_authorized_method", None)
        request.session.pop("recovery_authorized_exp", None)
        messages.error(request, "No tiene una sesión de recuperación autorizada o ha expirado.")
        return redirect("adminlogin")

    user = get_object_or_404(User, id=user_id, is_active=True)
    form = EstablecerNuevaClaveForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        nueva_clave = form.cleaned_data["new_password"]
        user.set_password(nueva_clave)
        user.save()

        request.session.pop("recovery_authorized_user_id", None)
        request.session.pop("recovery_authorized_method", None)
        request.session.pop("recovery_authorized_exp", None)

        try:
            from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
            from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_INFO
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_AUTH,
                severidad=SEV_INFO,
                accion="RECUPERACION_CLAVE_EXITOSA",
                descripcion=f"El usuario '{user.username}' restableció su contraseña satisfactoriamente.",
                usuario=user
            )
        except Exception:
            logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)

        messages.success(
            request,
            "¡Contraseña restablecida exitosamente! Ya puede iniciar sesión con su nueva clave."
        )
        return redirect("adminlogin")

    return render(request, template_name, {
        "form": form,
        "username": user.username,
    })
