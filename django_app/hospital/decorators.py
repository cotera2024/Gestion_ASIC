import logging
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render

from hospital.nucleo.grupos import nombres_de_grupos

logger = logging.getLogger(__name__)

def groups_required(group_names):

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:

                return redirect('adminlogin')
            if not nombres_de_grupos(request.user).intersection(group_names):
                try:
                    from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                    from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_WARNING
                    ruta = getattr(request, 'path', '')[:100]
                    grupos_requeridos = ", ".join(group_names)
                    grupos_usuario = list(request.user.groups.values_list('name', flat=True))
                    registrar_evento_seguridad(
                        request=request,
                        modulo=MOD_AUTH,
                        severidad=SEV_WARNING,
                        accion="ACCESO_DENEGADO",
                        descripcion=f"Usuario '{request.user.username}' intentó acceder a '{ruta}' sin pertenecer a [{grupos_requeridos}].",
                        detalles={
                            "ruta": ruta,
                            "grupos_requeridos": list(group_names),
                            "grupos_usuario": grupos_usuario
                        }
                    )
                except Exception:
                    logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)
                return redirect('no_autorizado')
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


def group_protection(view):
    return login_required(groups_required(['ADMIN', 'Supervisor'])(view), login_url='adminlogin')


def admin_protection(view):
    return login_required(groups_required(['ADMIN'])(view), login_url='adminlogin')


# respaldos y restauraciones bloqueados en tlf pq si alguien toca eso desde un celular con wifi malo puede cortar la subida o tumbar la bd y ni modo un tlf se lo pueden robar ademas el middleware bloquea todos los dispositivos se puede hacer la excepcion de no bloquear donde esta el admin pero es mejor dejarlo solo para el servidor
def solo_pc_protection(view):
    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        ua = getattr(request, "user_agent", None)
        if ua is not None and getattr(ua, "is_mobile", False):
            es_ajax = (
                request.headers.get("X-Requested-With") == "XMLHttpRequest"
                or "application/json" in (request.headers.get("Accept") or "")
                or request.method != "GET"
            )
            if es_ajax:
                return JsonResponse(
                    {
                        "ok": False,
                        "status": "error",
                        "error": "Los respaldos y restauraciones solo están disponibles desde la PC servidor.",
                    },
                    status=403,
                )
            return render(
                request,
                "mobile/base/no_autorizado.html",
                {
                    "titulo_bloqueo": "Solo disponible en PC Servidor",
                    "mensaje_bloqueo": "Por seguridad y estabilidad de la base de datos, los respaldos locales y en la nube solo se gestionan desde la computadora servidor.",
                    "volver_url": "supremo",
                    "volver_texto": "Volver a Ajustes",
                },
                status=403,
            )
        return view(request, *args, **kwargs)
    return _wrapped


def es_admin(user):
    return "ADMIN" in nombres_de_grupos(user) or user.is_superuser
