from email.mime.text import MIMEText
import logging
import re
import threading

from django.contrib import messages
from django.core.cache import cache
from django.db import connections
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render

from asic_core.red_local import ip_del_cliente
from hospital.forms.publico import ContactusForm
from hospital.models import ClientSettings
from hospital.nucleo.cifrado import decrypt_value
from hospital.servicios.correo.conexion import enviar_mensaje_smtp, registrar_falla_smtp

logger = logging.getLogger(__name__)


def _send_contact_email_async(smtp_email, smtp_password, receivers, subject, cuerpo):
    def _worker():
        try:
            msg = MIMEText(cuerpo, "plain", "utf-8")
            msg["Subject"] = subject
            msg["From"] = smtp_email
            msg["To"] = ", ".join(receivers)
            enviar_mensaje_smtp(smtp_email, smtp_password, receivers, msg, timeout=12)
            logger.info(f"[SOPORTE] Correo enviado exitosamente a {receivers}")
        except Exception as e:
            logger.error(f"[SOPORTE] Fallo al enviar correo en segundo plano: {e}")
            registrar_falla_smtp(", ".join(receivers), "Formulario Contacto/Soporte", e)
        finally:
            connections.close_all()

    thread = threading.Thread(target=_worker, daemon=True, name="Thread-SoporteContactus")
    thread.start()


def contactus_view(request):
    form = ContactusForm()
    if request.method == "POST":
        client_ip = ip_del_cliente(request)
        rate_key = f"rl_contactus_{client_ip}"
        attempts = cache.get(rate_key, 0)
        if attempts >= 5:
            messages.warning(
                request,
                "Has realizado varios envíos recientemente. Por favor, espera unos minutos antes de enviar otro mensaje."
            )
            return render(request, "pc/publico/contacto.html", {"form": ContactusForm(request.POST)})

        form = ContactusForm(request.POST)
        if form.is_valid():
            if form.cleaned_data.get("website_hp"):
                return redirect("contactussuccess")

            if not cache.add(rate_key, 1, timeout=600):
                try:
                    cache.incr(rate_key)
                except ValueError:
                    cache.set(rate_key, attempts + 1, timeout=600)

            raw_name = form.cleaned_data["Name"]
            raw_email = form.cleaned_data["Email"]
            message_body = form.cleaned_data["Message"]

            safe_name = re.sub(r'[\r\n]+', ' ', raw_name).strip()[:50]
            safe_email = re.sub(r'[\r\n]+', '', raw_email).strip()[:100]

            cfg = ClientSettings.objects.order_by("-updated_at").first()
            if not cfg:
                messages.error(request, "El servicio de soporte por correo no está configurado actualmente en el sistema.")
                return render(request, "pc/publico/contacto.html", {"form": form})

            smtp_email = cfg.smtp_email
            smtp_password = decrypt_value(cfg.smtp_password_encrypted) if cfg.smtp_password_encrypted else ""
            receivers = cfg.receiving_users
            if not smtp_email or not smtp_password or not receivers:
                messages.error(request, "La configuración de correo del sistema está incompleta.")
                return render(request, "pc/publico/contacto.html", {"form": form})

            cuerpo = f"Mensaje de soporte/contacto recibido desde ASIC:\n\nRemitente: {safe_name}\nCorreo: {safe_email}\nIP: {client_ip}\n\nMensaje:\n{message_body}"
            subject = f"Contacto ASIC: {safe_name} || {safe_email}"

            _send_contact_email_async(smtp_email, smtp_password, receivers, subject, cuerpo)
            return redirect("contactussuccess")

    return render(request, "pc/publico/contacto.html", {"form": form})


def contactus_success_view(request):
    return render(request, "pc/publico/contacto_enviado.html")
