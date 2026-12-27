import logging
from typing import Any, Dict, Optional

from asic_core.red_local import ip_del_cliente
from hospital.models import ConfiguracionNotificaciones, Notificacion, RegistroSeguridad
from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_INFO, SEV_WARNING
from hospital.servicios.seguridad.poda import disparar_poda_rotativa_asincrona

logger = logging.getLogger(__name__)


def obtener_ip_cliente(request) -> str:
    if not request:
        return "127.0.0.1"
    return ip_del_cliente(request)


def registrar_evento_seguridad(
    request=None,
    modulo: str = MOD_AUTH,
    severidad: str = SEV_INFO,
    accion: str = "",
    descripcion: str = "",
    usuario=None,
    ip: Optional[str] = None,
    detalles: Optional[Dict[str, Any]] = None
) -> Optional[Any]:
    try:
        user_obj = None
        user_str = ""

        if usuario:
            if hasattr(usuario, 'username'):
                user_obj = usuario
                user_str = usuario.username
            elif isinstance(usuario, str):
                user_str = usuario
        elif request and hasattr(request, 'user') and request.user.is_authenticated:
            user_obj = request.user
            user_str = request.user.username
        elif not user_str:
            user_str = "Anónimo / Sistema"

        ip_addr = ip or (obtener_ip_cliente(request) if request else "127.0.0.1")

        ua_str = ""
        if request:
            ua_str = request.META.get('HTTP_USER_AGENT', '')[:250]

        detalles_dict = detalles if isinstance(detalles, dict) else {}

        accion_limpia = str(accion)[:80]
        user_str_limpio = str(user_str)[:150]
        ip_limpia = str(ip_addr)[:45]

        registro = RegistroSeguridad.objects.create(
            usuario=user_obj,
            usuario_str=user_str_limpio,
            ip_address=ip_limpia,
            user_agent=ua_str,
            modulo=modulo,
            severidad=severidad,
            accion=accion_limpia,
            descripcion=descripcion,
            detalles=detalles_dict
        )

        disparar_poda_rotativa_asincrona()

        return registro

    except Exception as e:
        logger.error(f"[SECURITY-LOGGER] Error al registrar evento de seguridad: {e}", exc_info=False)
        return None


def crear_notificacion_seguridad(titulo: str, mensaje: str, severidad: str = SEV_WARNING, detalle_ids: list = None):
    try:
        config = ConfiguracionNotificaciones.objects.first()
        if config and not config.seguridad_notificaciones_activado:
            logger.debug("[SECURITY-NOTIF] Alertas de seguridad silenciadas en configuración.")
            return None

        notif = Notificacion.objects.create(
            titulo=titulo[:255],
            mensaje=mensaje,
            tipo="seguridad",
            detalle_ids=detalle_ids or []
        )
        return notif
    except Exception as e:
        logger.error(f"[SECURITY-NOTIF] Error al generar notificación de seguridad: {e}")
        return None
