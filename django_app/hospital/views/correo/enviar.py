from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import os
import re
import smtplib

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render

from hospital.nucleo.json_rapido import de_json
from hospital.models import ClientSettings, Trabajador
from hospital.nucleo.cifrado import decrypt_value
from hospital.servicios.configuracion import mensaje_servicio_faltante
from hospital.servicios.correo.conexion import enviar_mensaje_smtp, registrar_falla_smtp
from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.validacion_archivos import validar_contenido_archivo

logger = logging.getLogger(__name__)


def _enviar_correo(
    cfg,
    correo_configurado,
    directorio_trabajadores,
    is_admin,
    request,
    trabajador_seleccionado,
    documento_precargado=None,
    expediente_precargado=None,
):
    if request.method == "POST":
        destinatario_raw = request.POST.get("destinatario", "").strip()
        asunto = request.POST.get("asunto", "").strip()
        mensaje = request.POST.get("mensaje", "").strip()
        archivo = request.FILES.get("archivo")

        def _render_con_datos():
            return render(request, "pc/correo/enviar_correo.html", {
                "correo_configurado": correo_configurado,
                "is_admin": is_admin,
                "directorio_json": directorio_trabajadores,
                "trabajador_seleccionado": trabajador_seleccionado,
                "destinatario_inicial": destinatario_raw,
                "asunto_inicial": asunto,
                "mensaje_inicial": mensaje,
                "documento_precargado": documento_precargado,
                "expediente_precargado": expediente_precargado,
            })

        if not destinatario_raw or re.search(r"[\r\n]", destinatario_raw):
            messages.error(request, "Debe especificar una dirección de correo electrónico válida.")
            return _render_con_datos()
        try:
            validate_email(destinatario_raw)
        except ValidationError:
            messages.error(request, "Debe especificar una dirección de correo electrónico válida.")
            return _render_con_datos()
        destinatario = destinatario_raw

        if not asunto or not mensaje:
            messages.error(request, "Debe completar tanto el asunto como el contenido del mensaje.")
            return _render_con_datos()

        safe_asunto = re.sub(r'[\r\n]+', ' ', asunto).strip()[:150]

        if archivo:
            MAX_UPLOAD_SIZE = 10 * 1024 * 1024
            if archivo.size > MAX_UPLOAD_SIZE:
                messages.error(request, "El archivo adjunto supera el límite permitido de 10 MB.")
                return _render_con_datos()

            try:
                validar_contenido_archivo(archivo, "El archivo adjunto")
            except ValidationError as e_arch:
                messages.error(request, e_arch.messages[0])
                return _render_con_datos()
            ext = os.path.splitext(archivo.name)[1].lower()
            allowed_exts = {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.txt'}
            if ext not in allowed_exts:
                messages.error(
                    request,
                    f"Formato no permitido ({ext}). Solo se admiten documentos (PDF, Word, Excel, TXT) e imágenes (JPG, PNG, WEBP, AVIF)."
                )
                return _render_con_datos()

        if not cfg or not cfg.smtp_email or not cfg.smtp_password_encrypted:
            messages.error(request, "El servicio de correo SMTP no está configurado en el sistema.")
            return _render_con_datos()

        smtp_email = cfg.smtp_email
        smtp_password = decrypt_value(cfg.smtp_password_encrypted)

        msg = MIMEMultipart()
        msg["From"] = smtp_email
        msg["To"] = destinatario
        msg["Subject"] = safe_asunto

        nombre_dest = trabajador_seleccionado["nombre"] if trabajador_seleccionado else "Usuario"
        cuerpo = (
            f"Estimado/a {nombre_dest},\n\n{mensaje}\n\n"
            f"---\nNotificación oficial emitida desde el Sistema ASIC / CDI."
        )
        msg.attach(MIMEText(cuerpo, "plain", "utf-8"))

        if archivo:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(archivo.read())
            encoders.encode_base64(part)
            safe_filename = re.sub(r'[\r\n";]+', '_', os.path.basename(archivo.name))
            part.add_header("Content-Disposition", "attachment", filename=("utf-8", "", safe_filename))
            msg.attach(part)
        else:
            documento_id_adjunto = (request.POST.get("documento_id_adjunto") or "").strip()
            expediente_id_adjunto = (request.POST.get("expediente_id_adjunto") or "").strip()
            if documento_id_adjunto:
                if not documento_id_adjunto.isdigit():
                    messages.error(request, "El documento adjunto indicado no es válido.")
                    return _render_con_datos()
                try:
                    from hospital.models import Documento
                    from hospital.views.biblioteca.documentos import _generar_pdf_bytes_desde_html
                    doc_adj = Documento.objects.filter(id=int(documento_id_adjunto), en_papelera=False).first()
                    if not doc_adj:
                        messages.error(request, "El documento institucional seleccionado ya no está disponible.")
                        return _render_con_datos()
                    doc_bytes = None
                    doc_nombre = ""
                    if doc_adj.archivo_adjunto:
                        doc_adj.archivo_adjunto.seek(0)
                        doc_bytes = doc_adj.archivo_adjunto.read()
                        doc_nombre = os.path.basename(doc_adj.archivo_adjunto.name)
                    elif doc_adj.contenido:
                        doc_bytes = _generar_pdf_bytes_desde_html(doc_adj.titulo, doc_adj.contenido)
                        doc_nombre = f"{doc_adj.titulo}.pdf"

                    if not doc_bytes:
                        messages.error(request, "No se pudo generar el archivo del documento institucional para adjuntarlo.")
                        return _render_con_datos()
                    part = MIMEBase("application", "pdf" if doc_nombre.lower().endswith(".pdf") else "octet-stream")
                    part.set_payload(doc_bytes)
                    encoders.encode_base64(part)
                    safe_filename = re.sub(r'[\r\n";]+', '_', doc_nombre)
                    part.add_header("Content-Disposition", "attachment", filename=("utf-8", "", safe_filename))
                    msg.attach(part)
                except Exception:
                    logger.exception("Error al adjuntar documento institucional %s", documento_id_adjunto)
                    messages.error(request, "No se pudo preparar el documento adjunto. El correo no fue enviado.")
                    return _render_con_datos()
            elif expediente_id_adjunto:
                if not expediente_id_adjunto.isdigit():
                    messages.error(request, "El expediente adjunto indicado no es válido.")
                    return _render_con_datos()
                try:
                    from hospital.models import Expediente
                    from hospital.views.expedientes.exportacion import generar_pdf_expediente_individual_bytes
                    exp_adj = (
                        Expediente.objects.select_related("trabajador")
                        .prefetch_related("archivos_adicionales")
                        .filter(id=int(expediente_id_adjunto))
                        .first()
                    )
                    if not exp_adj:
                        messages.error(request, "El expediente seleccionado ya no está disponible.")
                        return _render_con_datos()
                    pdf_bytes, pdf_nombre = generar_pdf_expediente_individual_bytes(exp_adj)
                    if not pdf_bytes:
                        messages.error(request, "No se pudo generar el PDF del expediente para adjuntarlo.")
                        return _render_con_datos()
                    part = MIMEBase("application", "pdf")
                    part.set_payload(pdf_bytes)
                    encoders.encode_base64(part)
                    safe_filename = re.sub(r'[\r\n";]+', '_', pdf_nombre or f"Ficha_Expediente_{exp_adj.id}.pdf")
                    part.add_header("Content-Disposition", "attachment", filename=("utf-8", "", safe_filename))
                    msg.attach(part)
                except Exception:
                    logger.exception("Error al adjuntar PDF de expediente %s", expediente_id_adjunto)
                    messages.error(request, "No se pudo preparar la ficha PDF del expediente. El correo no fue enviado.")
                    return _render_con_datos()

        try:
            enviar_mensaje_smtp(smtp_email, smtp_password, [destinatario], msg, timeout=15)
            try:
                from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                from hospital.servicios.seguridad.constantes import MOD_SISTEMA, SEV_INFO
                registrar_evento_seguridad(
                    request=request,
                    modulo=MOD_SISTEMA,
                    severidad=SEV_INFO,
                    accion="CORREO_ENVIADO",
                    descripcion=f"El usuario '{request.user.username}' envió un correo institucional a '{destinatario}'.",
                    usuario=request.user,
                    detalles={"destinatario": destinatario, "asunto": safe_asunto[:80]},
                )
            except Exception:
                logger.warning("No se pudo registrar el envío de correo en bitácora", exc_info=True)
            messages.success(
                request,
                f"Correo institucional enviado exitosamente a: {destinatario}"
            )
            return redirect("gmail_trabajador")
        except smtplib.SMTPAuthenticationError as e:
            logger.error("Error de autenticación SMTP al enviar a %s: %s", destinatario, e)
            registrar_falla_smtp(destinatario, "Envío Directo", e)
            messages.error(request, "Error de autenticación con el servidor de correo. Verifique las credenciales SMTP en Ajustes.")
            return _render_con_datos()
        except Exception as e:
            logger.error("Error al enviar correo institucional a %s: %s", destinatario, e)
            registrar_falla_smtp(destinatario, "Envío Directo", e)
            messages.error(request, "No se pudo enviar el correo. Verifique la conexión a internet y la configuración SMTP.")
            return _render_con_datos()


def gmail_trabajador(request):
    cfg = ClientSettings.objects.order_by("-updated_at").first()
    correo_configurado = bool(cfg and cfg.smtp_email and cfg.smtp_password_encrypted)
    is_admin = request.user.groups.filter(name="ADMIN").exists() or request.user.is_superuser
    if not correo_configurado:
        messages.warning(request, mensaje_servicio_faltante("gmail_trabajador", request.user))
        return redirect("admin-dashboard")

    data_buscador = obtener_data_buscador_universal()
    todos = de_json(data_buscador.get('trabajadores_json') or '[]')
    directorio_trabajadores = [
        {
            "id": t["id"],
            "cedula": t.get("cedula", ""),
            "nombre": f"{t.get('nombres', '')} {t.get('apellidos', '')}".strip(),
            "correo": t.get("correo", "") if t.get("correo") and str(t.get("correo")).strip() not in ["", "-", "None"] and "@" in str(t.get("correo")) else "",
            "cargo": t.get("cargo_nombre") or "Personal",
            "dependencia": t.get("dependencia") or "",
        }
        for t in todos
    ]
    directorio_trabajadores.sort(key=lambda x: x["nombre"].lower())

    trabajador_seleccionado = None
    trabajador_id_param = request.GET.get("trabajador_id") or request.POST.get("trabajador_id")
    if trabajador_id_param and str(trabajador_id_param).strip().isdigit():
        t_id = int(str(trabajador_id_param).strip())
        t_found = next((item for item in directorio_trabajadores if item["id"] == t_id), None)
        if t_found:
            trabajador_seleccionado = t_found
        else:
            try:
                t_obj = Trabajador.objects.filter(id=t_id).select_related("cargo").first()
                if t_obj:
                    trabajador_seleccionado = {
                        "id": t_obj.id,
                        "cedula": t_obj.cedula,
                        "nombre": f"{t_obj.nombres} {t_obj.apellidos}".strip(),
                        "correo": t_obj.correo if t_obj.correo and str(t_obj.correo).strip() not in ["", "-", "None"] and "@" in str(t_obj.correo) else "",
                        "cargo": t_obj.cargo.nombre if t_obj.cargo else "Personal",
                        "dependencia": t_obj.dependencia or "",
                    }
            except Exception:
                pass

    destinatario_inicial = request.GET.get("destinatario", "").strip()
    if not destinatario_inicial and trabajador_seleccionado:
        destinatario_inicial = trabajador_seleccionado.get("correo", "")
    asunto_inicial = request.GET.get("asunto", "").strip()
    mensaje_inicial = request.GET.get("mensaje", "").strip()

    documento_id_param = request.GET.get("documento_id") or request.POST.get("documento_id_adjunto")
    documento_precargado = None
    if documento_id_param and str(documento_id_param).strip().isdigit():
        try:
            from hospital.models import Documento
            documento_precargado = Documento.objects.filter(id=int(documento_id_param), en_papelera=False).first()
        except Exception:
            pass

    expediente_id_param = request.GET.get("expediente_id") or request.POST.get("expediente_id_adjunto")
    expediente_precargado = None
    if expediente_id_param and str(expediente_id_param).strip().isdigit():
        try:
            from hospital.models import Expediente
            from hospital.servicios.expedientes.datos import _extraer_datos_unificados
            exp_obj = Expediente.objects.select_related("trabajador").filter(id=int(expediente_id_param)).first()
            if exp_obj:
                exp_data = _extraer_datos_unificados(exp_obj, exp_obj.trabajador)
                expediente_precargado = {
                    "id": exp_obj.id,
                    "titulo": exp_data.get("titulo_principal") or f"Expediente #{exp_obj.id}",
                }
        except Exception:
            pass

    respuesta = _enviar_correo(
        cfg,
        correo_configurado,
        directorio_trabajadores,
        is_admin,
        request,
        trabajador_seleccionado,
        documento_precargado=documento_precargado,
        expediente_precargado=expediente_precargado,
    )
    if respuesta is not None:
        return respuesta

    return render(
        request,
        "pc/correo/enviar_correo.html",
        {
            "correo_configurado": correo_configurado,
            "is_admin": is_admin,
            "directorio_json": directorio_trabajadores,
            "trabajador_seleccionado": trabajador_seleccionado,
            "destinatario_inicial": destinatario_inicial,
            "asunto_inicial": asunto_inicial,
            "mensaje_inicial": mensaje_inicial,
            "documento_precargado": documento_precargado,
            "expediente_precargado": expediente_precargado,
        },
    )


def redactar_correo(request, trabajador_id):
    from urllib.parse import urlencode
    from django.urls import reverse
    params = {"trabajador_id": trabajador_id}
    for clave in ("asunto", "mensaje", "expediente_id", "documento_id", "destinatario"):
        val = request.GET.get(clave)
        if val:
            params[clave] = val
    url = f"{reverse('gmail_trabajador')}?{urlencode(params)}"
    return redirect(url)
