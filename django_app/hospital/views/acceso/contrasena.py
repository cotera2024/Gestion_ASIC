from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import smtplib
import threading

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import PasswordResetView
from django.core.cache import cache
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from asic_core.red_local import ip_del_cliente
from hospital.forms.acceso import ASICPasswordChangeForm, UsernamePasswordResetForm
from hospital.models import ClientSettings
from hospital.nucleo.cifrado import decrypt_value

logger = logging.getLogger(__name__)


@login_required
def cambiar_contraseña(request):
    if request.method == "POST":
        form = ASICPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            try:
                from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_INFO
                registrar_evento_seguridad(
                    request=request,
                    modulo=MOD_AUTH,
                    severidad=SEV_INFO,
                    accion="CAMBIO_CONTRASENA",
                    descripcion=f"El administrador '{user.username}' actualizó su contraseña de acceso.",
                    usuario=user,
                    detalles={"usuario": user.username},
                )
            except Exception:
                logger.warning("No se pudo registrar el cambio de contraseña en la bitácora", exc_info=True)
            messages.success(request, "Tu contraseña se ha cambiado correctamente.")
            return redirect("admin-dashboard")
        else:
            messages.error(request, "Hubo un error, revisa los campos.")
    else:
        form = ASICPasswordChangeForm(request.user)
    return render(request, "pc/acceso/cambiar_contrasena.html", {"form": form})


class CustomPasswordResetView(PasswordResetView):
    template_name = "pc/acceso/recuperar_contrasena.html"
    email_template_name = "pc/acceso/recuperar_contrasena_correo.html"
    subject_template_name = "pc/acceso/recuperar_contrasena_asunto.txt"
    success_url = reverse_lazy("password_reset_done")

    def render_to_response(self, context, **response_kwargs):
        return render(self.request, self.template_name, context)


def _enviar_correo_recuperacion(remitente, clave, destinatario, mensaje):
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as server:
            server.login(remitente, clave)
            server.sendmail(remitente, [destinatario], mensaje)
    except smtplib.SMTPAuthenticationError:
        logger.error("[PASSWORD_RESET] Error de autenticación en servidor SMTP.")
    except Exception as e:
        logger.error(f"[PASSWORD_RESET] Error al despachar correo de recuperación: {e}")


def reset_password_by_username(request):
    if getattr(request, 'is_mobile', False):
        template_name = "mobile/acceso/recuperar_por_usuario.html"
    else:
        template_name = "pc/acceso/recuperar_por_usuario.html"

    if request.method == "POST":
        form = UsernamePasswordResetForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data["username"].strip()
            client_ip = ip_del_cliente(request)
            cache_key_ip = f"pwd_reset_cooldown_ip_{client_ip}"
            cache_key_user = f"pwd_reset_cooldown_user_{username.lower()}"

            if cache.get(cache_key_ip) or cache.get(cache_key_user):
                messages.error(
                    request,
                    "Por motivos de seguridad, espere 60 segundos antes de solicitar otro enlace."
                )
                return render(request, template_name, {"form": form})

            cache.set(cache_key_ip, True, timeout=60)
            cache.set(cache_key_user, True, timeout=60)

            user = User.objects.filter(username__iexact=username).first()
            if user and user.email:
                try:
                    uid = urlsafe_base64_encode(force_bytes(user.pk))
                    token = default_token_generator.make_token(user)
                    reset_url = request.build_absolute_uri(
                        reverse("password_reset_confirm", kwargs={"uidb64": uid, "token": token})
                    )
                    cfg = ClientSettings.objects.first()
                    if cfg and cfg.smtp_email and cfg.smtp_password_encrypted:
                        smtp_email = cfg.smtp_email
                        smtp_password = decrypt_value(cfg.smtp_password_encrypted)
                        asunto = "Restablecimiento de Contraseña - Sistema ASIC"
                        cuerpo = (
                            f"Hola {user.first_name or user.username},\n\n"
                            f"Hemos recibido una solicitud para restablecer tu contraseña en el Sistema ASIC.\n"
                            f"Por favor, haz clic en el siguiente enlace para continuar (válido por 30 minutos):\n\n"
                            f"{reset_url}\n\n"
                            f"Si no solicitaste este cambio, puedes ignorar este correo de forma segura.\n\n"
                            f"Atentamente,\nEl Equipo de Gestión Hospitalaria."
                        )
                        msg = MIMEMultipart()
                        msg["From"] = smtp_email
                        msg["To"] = user.email
                        msg["Subject"] = asunto
                        msg.attach(MIMEText(cuerpo, "plain"))
                        threading.Thread(
                            target=_enviar_correo_recuperacion,
                            args=(smtp_email, smtp_password, user.email, msg.as_string()),
                            daemon=True,
                        ).start()
                except Exception as e:
                    logger.error(f"[PASSWORD_RESET] Error al despachar correo de recuperación: {e}")

            messages.success(
                request,
                "Si el nombre de usuario existe en el sistema y tiene un correo asociado, "
                "hemos enviado las instrucciones de recuperación a su bandeja de entrada."
            )
            return redirect("password_reset_done")
    else:
        form = UsernamePasswordResetForm()
    return render(request, template_name, {"form": form})
