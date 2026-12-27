import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import re

from django.conf import settings
from django.utils.html import escape

from hospital.servicios.asistente.validacion import validar_correo_destino
from hospital.models import ClientSettings
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_SISTEMA, SEV_INFO
from hospital.nucleo.cifrado import decrypt_value
from hospital.servicios.correo.conexion import enviar_mensaje_smtp, registrar_falla_smtp

logger = logging.getLogger(__name__)


def _enviar_correo(ip, request, staged_action, user):
    datos = staged_action.get("datos_recolectados", {})
    destinatario = (datos.get("destinatario_correo") or "").strip()
    destinatario_nom = (datos.get("destinatario_nombre") or "").strip()
    asunto = re.sub(r'[\r\n]+', ' ', (datos.get("asunto") or "")).strip()
    mensaje = (datos.get("mensaje") or "").strip()

    if not asunto or not mensaje:
        return "<div style='color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-exclamation-circle me-2'></i> El asunto y el mensaje son obligatorios para enviar el correo.</div>"

    if not validar_correo_destino(destinatario):
        return "<div style='color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-exclamation-circle me-2'></i> La dirección de correo del destinatario es inválida.</div>"

    if not getattr(settings, "ASIC_ONLINE", True):
        return """
            <div style="color:#ffc107; padding:15px; border-left:4px solid #ffc107; background:rgba(255,193,7,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-wifi"></i> El sistema está en modo sin conexión; el envío de correos no está disponible.
            </div>
            """

    cfg = ClientSettings.objects.order_by("-updated_at").first()
    if not cfg or not cfg.smtp_email or not cfg.smtp_password_encrypted:
        return """
            <div style="color:#ffc107; padding:15px; border-left:4px solid #ffc107; background:rgba(255,193,7,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> El servidor SMTP de correo no está configurado en el sistema (Ajustes de Cliente / Email).
            </div>
            """

    smtp_email = cfg.smtp_email
    smtp_password = decrypt_value(cfg.smtp_password_encrypted)

    msg = MIMEMultipart()
    msg["From"] = smtp_email
    msg["To"] = destinatario
    msg["Subject"] = asunto

    cuerpo_txt = (
        f"Estimado/a {destinatario_nom},\n\n{mensaje}\n\n"
            f"---\nNotificación oficial emitida desde el Asistente Inteligente ASIC / CDI."
    )
    msg.attach(MIMEText(cuerpo_txt, "plain", "utf-8"))

    try:
        enviar_mensaje_smtp(smtp_email, smtp_password, [destinatario], msg, timeout=15)

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_SISTEMA,
                severidad=SEV_INFO,
                accion="ENVIAR_CORREO_IA",
                descripcion=f"El Asistente IA envió correo a {destinatario_nom} ({destinatario}) con asunto '{asunto}'.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"destinatario": destinatario, "asunto": asunto}
            )
        except Exception as e_log:
            logger.error("Error auditoría correo: %s", e_log)

        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"Enviar correo a {destinatario_nom} ({destinatario}): {asunto}",
                "asistente": f"Correo electrónico enviado exitosamente a {destinatario}."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        return f"""
            <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                    <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                        <i class="fas fa-paper-plane me-2"></i> ¡Correo Enviado Satisfactoriamente!
                    </div>
                    <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                        SMTP GMAIL ENTREGADO
                    </span>
                </div>
                <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                    El mensaje fue despachado a <strong>{escape(destinatario_nom)}</strong> (&lt;{escape(destinatario)}&gt;) bajo el asunto: <em>"{escape(asunto)}"</em>.
                </div>
                <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                    <a href="/gmail/" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                        <i class="fas fa-envelope-open-text me-1"></i> Módulo de Mensajería
                    </a>
                </div>
            </div>
            """
    except Exception as e_mail:
        logger.exception("Fallo al enviar correo desde el Asistente IA a %s", destinatario)
        registrar_falla_smtp(destinatario, "Envío Asistente IA", e_mail)
        return """
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> No se pudo enviar el correo vía SMTP. Verifique la conexión a internet y las credenciales de correo en Ajustes.
            </div>
            """
