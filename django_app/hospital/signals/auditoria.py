import logging

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from hospital.servicios.seguridad.bitacora import obtener_ip_cliente, registrar_evento_seguridad
from hospital.servicios.seguridad.bloqueos import limpiar_intentos_login, registrar_intento_fallido_login
from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_INFO, SEV_WARNING

logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def auditoria_login_exitoso(sender, request, user, **kwargs):
    try:
        ip = obtener_ip_cliente(request)
        limpiar_intentos_login(ip=ip, username=getattr(user, 'username', None))
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_AUTH,
            severidad=SEV_INFO,
            accion="LOGIN_EXITOSO",
            descripcion=f"Inicio de sesión exitoso del usuario '{user.username}'",
            usuario=user,
            detalles={"auth_method": "standard_login"}
        )
    except Exception as e:
        logger.error(f"Error en auditoria_login_exitoso: {e}")

@receiver(user_login_failed)
def auditoria_login_fallido(sender, credentials, request, **kwargs):
    try:
        username_intentado = credentials.get('username', 'desconocido') if credentials else 'desconocido'
        ip = obtener_ip_cliente(request)
        registrar_intento_fallido_login(ip, username_intentado, request=request)
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_AUTH,
            severidad=SEV_WARNING,
            accion="LOGIN_FALLIDO",
            descripcion=f"Intento fallido de inicio de sesión para el usuario '{username_intentado}'",
            usuario=username_intentado,
            detalles={"usuario_intentado": username_intentado}
        )
    except Exception as e:
        logger.error(f"Error en auditoria_login_fallido: {e}")

@receiver(user_logged_out)
def auditoria_logout(sender, request, user, **kwargs):
    try:
        if user and hasattr(user, 'username'):
            username = user.username
        else:
            username = "Sesión cerrada"
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_AUTH,
            severidad=SEV_INFO,
            accion="LOGOUT",
            descripcion=f"Cierre de sesión del usuario '{username}'",
            usuario=user,
            detalles={"evento": "logout"}
        )
    except Exception as e:
        logger.error(f"Error en auditoria_logout: {e}")
