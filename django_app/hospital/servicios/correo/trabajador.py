from email.mime.text import MIMEText
import logging
import re
import threading

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connections
from django.utils import timezone

from hospital.models import ClientSettings, ConfiguracionPlantel
from hospital.nucleo.cifrado import decrypt_value
from hospital.servicios.correo.conexion import enviar_mensaje_smtp, registrar_falla_smtp

logger = logging.getLogger(__name__)


def _correo_valido(correo):
    texto = (correo or "").strip()
    if not texto or re.search(r"[\r\n]", texto):
        return ""
    try:
        validate_email(texto)
        return texto
    except ValidationError:
        return ""


def get_smtp_config():
    try:
        cfg = ClientSettings.objects.order_by("-updated_at").first()
        if cfg and cfg.smtp_email and cfg.smtp_password_encrypted:
            password = decrypt_value(cfg.smtp_password_encrypted)
            return cfg.smtp_email, password
        else:
            logger.error("Configuración SMTP incompleta o inexistente.")
            return None, None
    except Exception as e:
        logger.error(f"Error al obtener configuración SMTP: {e}")
        return None, None


def get_asic_data():
    try:
        plantel = ConfiguracionPlantel.objects.order_by("-id").first()
        if plantel and plantel.direccion:
            return plantel.nombre_plantel, plantel.direccion
        else:
            logger.warning("Configuración de plantel no encontrada, usando valores por defecto.")
            return "Sistema ASIC", "Dirección no configurada"
    except Exception as e:
        logger.error(f"Error al obtener datos del plantel: {e}")
        return "Sistema ASIC", "Dirección no configurada"


def formatear_datos_trabajador(trabajador):
    datos = []
    datos.append(f"Nombre completo: {trabajador.nombres} {trabajador.apellidos}")
    datos.append(f"Cédula: {trabajador.cedula}")
    datos.append(f"Sexo: {trabajador.get_sexo_display()}")
    datos.append(f"Edad: {trabajador.edad} años")
    if trabajador.grado_instruccion:
        datos.append(f"Grado de instrucción: {trabajador.grado_instruccion.nombre}")
    else:
        datos.append("Grado de instrucción: No registrado")
    if trabajador.cargo:
        datos.append(f"Cargo: {trabajador.cargo.nombre}")
    else:
        datos.append("Cargo: No registrado")
    if trabajador.funciones:
        datos.append(f"Función: {trabajador.funciones.descripcion}")
    else:
        datos.append("Función: No registrada")
    if trabajador.codigo:
        datos.append(f"Código: {trabajador.codigo}")
    datos.append(f"Ubicación física: {trabajador.ubicacion_fisica}")
    datos.append(f"Dependencia: {trabajador.dependencia}")
    datos.append(f"Centro de votación: {trabajador.centro_votacion}")
    datos.append(f"Tipo de personal: {trabajador.get_tipo_personal_display()}")
    if trabajador.telefono:
        datos.append(f"Teléfono: {trabajador.telefono}")
    if trabajador.direccion:
        datos.append(f"Dirección: {trabajador.direccion}")
    if trabajador.serial_carnet:
        datos.append(f"Serial del carnet: {trabajador.serial_carnet}")
    if trabajador.codigo_carnet:
        datos.append(f"Código del carnet: {trabajador.codigo_carnet}")
    return "\n".join(datos)


def enviar_correo_registro(trabajador):
    if not settings.ASIC_ONLINE:
        logger.info("Sistema offline, no se envía correo de registro.")
        return False
    correo_destino = _correo_valido(trabajador.correo)
    if not correo_destino:
        logger.info(f"Trabajador {trabajador.id} no tiene un correo válido, no se envía correo de registro.")
        return False
    smtp_email, smtp_password = get_smtp_config()
    if not smtp_email or not smtp_password:
        logger.error("No se puede enviar correo de registro: falta configuración SMTP.")
        return False
    asic_name, asic_direccion = get_asic_data()
    ahora = timezone.localtime(timezone.now())
    fecha_hora = ahora.strftime("%d/%m/%Y a las %H:%M")
    asunto = f"Registro en el Sistema - {asic_name}"
    datos_trabajador = formatear_datos_trabajador(trabajador)
    cuerpo = f"""{asic_name}
{asic_direccion}

Estimado/a {trabajador.nombres} {trabajador.apellidos},

Le informamos que ha sido registrado en nuestro sistema con los siguientes datos:

{datos_trabajador}

Por favor, verifique que sean correctos. Si encuentra alguna discrepancia o error,
comuníquese con el administrador.

Saludos cordiales.

Fecha de registro: {fecha_hora}
"""
    msg = MIMEText(cuerpo, "plain", "utf-8")
    msg["Subject"] = asunto
    msg["From"] = smtp_email
    msg["To"] = correo_destino
    try:
        enviar_mensaje_smtp(smtp_email, smtp_password, [correo_destino], msg, timeout=10)
        logger.info(f"Correo de registro enviado a {correo_destino}")
        return True
    except Exception as e:
        logger.error(f"Error al enviar correo de registro a {correo_destino}: {e}")
        registrar_falla_smtp(correo_destino, "Registro de Trabajador", e)
        return False

def enviar_correo_cambio_estatus(trabajador, estatus_anterior, estatus_nuevo):
    if not settings.ASIC_ONLINE:
        logger.info("Sistema offline, no se envía correo de cambio de estatus.")
        return False

    smtp_email, smtp_password = get_smtp_config()
    if not smtp_email or not smtp_password:
        logger.error("No se puede enviar correo de cambio: falta configuración SMTP.")
        registrar_falla_smtp(trabajador.correo or "admin", f"Cambio de Estatus ({estatus_anterior} -> {estatus_nuevo})", "Falta configuración de credenciales SMTP en ajustes")
        return False

    asic_name, asic_direccion = get_asic_data()
    ahora = timezone.localtime(timezone.now())
    fecha_hora = ahora.strftime("%d/%m/%Y a las %H:%M")
    datos_trabajador = formatear_datos_trabajador(trabajador)

    if estatus_nuevo == "fallecido":
        cfg = ClientSettings.objects.order_by("-updated_at").first()
        admin_emails = [c for c in (cfg.receiving_users if (cfg and cfg.receiving_users) else [smtp_email]) if _correo_valido(c)]
        if not admin_emails:
            return False

        asunto = f"[AVISO URGENTE] Notificación Administrativa de Deceso - {asic_name}"
        cuerpo = f"""{asic_name}
{asic_direccion}

NOTIFICACIÓN ADMINISTRATIVA DE DECESO DE PERSONAL

Se ha registrado formalmente el fallecimiento de un integrante del personal:

DATOS DEL TRABAJADOR:
{datos_trabajador}

Causa / Motivo del Deceso: {trabajador.motivo_egreso or 'Fallecimiento'}
Fecha de Registro: {fecha_hora}

ACCIONES ADMINISTRATIVAS Y LEGALES OBLIGATORIAS:
1. Proceder a la desincorporación preventiva en nómina y cuentas bancarias.
2. Archivar el Acta de Defunción en el Expediente Digital correspondiente.
3. Tramitar la liquidación de prestaciones y pensiones de sobrevivencia para causahabientes ante el MPPS / IVSS.

Atentamente,
Sistema Automatizado ASIC
"""
        msg = MIMEText(cuerpo, "plain", "utf-8")
        msg["Subject"] = asunto
        msg["From"] = smtp_email
        msg["To"] = ", ".join(admin_emails)

        try:
            enviar_mensaje_smtp(smtp_email, smtp_password, admin_emails, msg, timeout=10)
            logger.info(f"Notificación de deceso del trabajador #{trabajador.id} enviada a administración: {admin_emails}")
            return True
        except Exception as e:
            logger.error(f"Error al enviar notificación de deceso a administración: {e}")
            registrar_falla_smtp(", ".join(admin_emails), "Notificación de Deceso a Administración", e)
            return False

    correo_destino = _correo_valido(trabajador.correo)
    if not correo_destino:
        logger.info(f"Trabajador #{trabajador.id} no tiene un correo válido, no se envía correo de cambio.")
        return False

    if estatus_nuevo == "jubilado":
        mensaje_especifico = f"Usted ha sido jubilado en nuestro sistema a la edad de {trabajador.edad} años."
        asunto = f"Notificación de Jubilación - {asic_name}"
    elif estatus_nuevo in ["suspendido", "reposo", "incapacitado", "egresado"]:
        motivo = trabajador.motivo_egreso if trabajador.motivo_egreso else "No especificado"
        mensaje_especifico = f"Motivo: {motivo}"
        asunto = f"Notificación de {estatus_nuevo.capitalize()} - {asic_name}"
    elif estatus_nuevo == "activo" and estatus_anterior != "activo":
        mensaje_especifico = f"Usted ha sido reincorporado al sistema y ahora se encuentra en estatus ACTIVO. La fecha de reincorporación es {fecha_hora}."
        asunto = f"Reincorporación al Sistema - {asic_name}"
    else:
        mensaje_especifico = "Su estatus ha sido actualizado."
        asunto = f"Actualización de Estatus - {asic_name}"

    cuerpo = f"""{asic_name}
{asic_direccion}

Estimado/a {trabajador.nombres} {trabajador.apellidos},

Le informamos que en {asic_name} su estatus laboral ha sido actualizado de "{estatus_anterior.upper()}" a "{estatus_nuevo.upper()}" el día {fecha_hora}.

DATOS DEL TRABAJADOR:
{datos_trabajador}

{mensaje_especifico}

Si desconoce esta operación o requiere aclaratorias, comuníquese con el departamento de Recursos Humanos.

Saludos cordiales.
"""
    msg = MIMEText(cuerpo, "plain", "utf-8")
    msg["Subject"] = asunto
    msg["From"] = smtp_email
    msg["To"] = correo_destino
    try:
        enviar_mensaje_smtp(smtp_email, smtp_password, [correo_destino], msg, timeout=10)
        logger.info(f"Correo de cambio de estatus enviado a {correo_destino} ({estatus_anterior} -> {estatus_nuevo})")
        return True
    except Exception as e:
        logger.error(f"Error al enviar correo de cambio a {correo_destino}: {e}")
        registrar_falla_smtp(correo_destino, f"Cambio de Estatus ({estatus_anterior} -> {estatus_nuevo})", e)
        return False

def enviar_correo_registro_en_hilo(trabajador):
    def _tarea():
        try:
            enviar_correo_registro(trabajador)
        finally:
            connections.close_all()

    hilo = threading.Thread(target=_tarea, daemon=True, name="Thread-CorreoRegistro")
    hilo.start()

def enviar_correo_cambio_estatus_en_hilo(trabajador, estatus_anterior, estatus_nuevo):
    def _tarea():
        try:
            enviar_correo_cambio_estatus(trabajador, estatus_anterior, estatus_nuevo)
        finally:
            connections.close_all()

    hilo = threading.Thread(target=_tarea, daemon=True, name="Thread-CorreoCambioEstatus")
    hilo.start()
