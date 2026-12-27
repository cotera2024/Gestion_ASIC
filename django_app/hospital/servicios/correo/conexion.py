import hashlib
import logging
import smtplib

from django.core.cache import cache
from django.utils import timezone

from hospital.models import ClientSettings, ConfiguracionNotificaciones, Notificacion
from hospital.nucleo.cifrado import decrypt_value

logger = logging.getLogger(__name__)


def get_email_config_from_clientsettings():
    try:
        cs = ClientSettings.objects.latest("updated_at")
        return {
            "EMAIL_HOST_USER": cs.smtp_email or "",
            "EMAIL_HOST_PASSWORD": decrypt_value(getattr(cs, "smtp_password_encrypted", "") or ""),
            "EMAIL_HOST": getattr(cs, "smtp_host", "smtp.gmail.com"),
            "EMAIL_PORT": int(getattr(cs, "smtp_port", 465) or 465),
            "EMAIL_USE_SSL": bool(getattr(cs, "smtp_use_ssl", True)),
            "RECEIVING_USERS": getattr(cs, "receiving_users", []) or [],
        }
    except Exception:
        return {
            "EMAIL_HOST_USER": "", "EMAIL_HOST_PASSWORD": "",
            "EMAIL_HOST": "smtp.gmail.com", "EMAIL_PORT": 465, "EMAIL_USE_SSL": True, "RECEIVING_USERS": []
        }


def email_credentials_available():
    cfg = get_email_config_from_clientsettings()
    return bool(cfg.get("EMAIL_HOST_USER")) and bool(cfg.get("EMAIL_HOST_PASSWORD"))


def enviar_mensaje_smtp(smtp_email, smtp_password, destinatarios, msg, timeout=15, host="smtp.gmail.com", port=465):
    lista_dest = [destinatarios] if isinstance(destinatarios, str) else list(destinatarios)
    with smtplib.SMTP_SSL(host, port, timeout=timeout) as server:
        server.login(smtp_email, smtp_password)
        server.sendmail(smtp_email, lista_dest, msg.as_string())


def registrar_falla_smtp(destinatario, motivo_operacion, error_exc):
    try:
        config_notif = ConfiguracionNotificaciones.objects.first()
        if config_notif and not config_notif.seguridad_notificaciones_activado:
            logger.debug("[SMTP NOTIF] Alertas de seguridad desactivadas en configuración.")
            return

        titulo = "Fallo en Servidor de Correo (SMTP)"
        err_str = str(error_exc) or type(error_exc).__name__
        mensaje = f"Error al enviar correo ({motivo_operacion}) a '{destinatario}': {err_str}"

        categoria = (str(motivo_operacion or "smtp").split(" a ")[0].split("(")[0].strip().lower() or "smtp")
        digest = hashlib.sha256(categoria.encode("utf-8")).hexdigest()[:16]
        clave_cooldown = f"cooldown_notif_smtp_{digest}_{timezone.localdate().strftime('%Y%m%d')}"
        if cache.add(clave_cooldown, True, timeout=1800):
            Notificacion.objects.create(
                titulo=titulo,
                mensaje=mensaje,
                tipo="seguridad",
                detalle_ids={"tipo_detalle": "falla_smtp", "destinatario": str(destinatario), "error": err_str, "operacion": motivo_operacion}
            )
            logger.warning(f"[SMTP NOTIF] Notificación de falla SMTP registrada para '{destinatario}' ({motivo_operacion}).")
    except Exception as e:
        logger.error(f"Error creando notificación de falla SMTP: {e}")
