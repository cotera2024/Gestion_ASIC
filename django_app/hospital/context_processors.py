from django.conf import settings

from hospital.nucleo.grupos import nombres_de_grupos
from hospital.servicios.configuracion import plantel_de_pantalla
from hospital.servicios.notificaciones.resumen import resumen_de_notificaciones
from hospital.servicios.personalizacion import APARIENCIA_POR_DEFECTO, apariencia_de

def _configuracion_plantel(request):
    if not hasattr(request, "_configuracion_plantel"):
        try:
            request._configuracion_plantel = plantel_de_pantalla()
        except Exception:
            request._configuracion_plantel = None
    return request._configuracion_plantel

def configuracion_global(request):
    return {"configuracion": _configuracion_plantel(request)}

def notificaciones_globales(request):
    cantidad = 0
    recientes = []

    try:
        if hasattr(request, 'user') and request.user.is_authenticated:

            if request.user.is_superuser or nombres_de_grupos(request.user).intersection(('ADMIN', 'Supervisor')):
                cantidad, recientes = resumen_de_notificaciones()

    except Exception:
        pass

    return {
        "cantidad_notificaciones": cantidad,
        "notificaciones_recientes": recientes,
    }


def system_config(request):
    return {
        "system_config": {
            "online": "enabled" if settings.ASIC_ONLINE else "disabled",
            "graficos": "enabled" if settings.ASIC_GPU_SUPPORT else "disabled",
            "multiusuarios": "enabled" if settings.ASIC_MULTIUSER else "disabled",
            "optimizacion": "enabled" if settings.ASIC_OPTIMIZED else "disabled",
        }
    }


def apariencia(request):
    usuario = getattr(request, "user", None)
    if usuario is not None and usuario.is_authenticated:
        if usuario.is_superuser or nombres_de_grupos(usuario).intersection(("ADMIN", "Supervisor")):
            return {"apariencia": apariencia_de(usuario)}
    return {"apariencia": APARIENCIA_POR_DEFECTO}
