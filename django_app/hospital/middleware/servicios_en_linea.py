import inspect
from functools import lru_cache

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import URLPattern, URLResolver, get_resolver, resolve
from django.utils.deprecation import MiddlewareMixin

RUTAS_CON_CONEXION = {
    "doctorclick", "solicitudes_trabajador", "publico_aceptacion", "publico_trabajo", "publico_ubicacion",
    "ver_noticias", "detalle_noticia", "reaccionar_noticia", "descargar_contenido", "detalles_reaccion",
    "contactus", "contactussuccess", "publi",
    "admin_noticias", "admin_detalle_noticia", "crear_noticia", "editar_noticia", "eliminar_noticia", "eliminar_comentario",
    "eliminar_respuesta", "eliminar_adjunto_noticia",
    "ia_preguntas", "ia_preguntas_alias", "detectar_modelos_ia", "gmail_trabajador", "redactar_correo",
    "edit_client_settings", "nominatim_proxy", "libreta_contactos_mobile",
    "password_reset", "password_reset_done", "password_reset_confirm", "password_reset_complete",
    "password_reset_by_username",
    "nube", "backup_en_nube", "restaurar_backup_drive", "borrar_backup_drive", "pasarela_nube",
    "verificar_drive_config", "subir_json_drive", "reautorizar_drive", "check_task_status",
    "panel_supervisores", "listar_supervisores", "crear_supervisor", "toggle_supervisor",
    "restablecer_clave_supervisor", "eliminar_supervisor",
}


def _identidad_vista(func):
    try:
        vista = inspect.unwrap(func)
    except Exception:
        vista = func
    return getattr(vista, "view_class", vista)


def _recolectar_vistas_en_linea(patterns, destino):
    for pattern in patterns:
        if isinstance(pattern, URLPattern):
            if pattern.name in RUTAS_CON_CONEXION and pattern.callback:
                destino.add(_identidad_vista(pattern.callback))
        elif isinstance(pattern, URLResolver):
            _recolectar_vistas_en_linea(pattern.url_patterns, destino)


@lru_cache(maxsize=1)
def _vistas_con_conexion():
    vistas = set()
    _recolectar_vistas_en_linea(get_resolver().url_patterns, vistas)
    return frozenset(vistas)


class ServiciosEnLineaMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if getattr(settings, 'ASIC_ONLINE', True):
            return None
        try:
            match = resolve(request.path)
        except Exception:
            return None
        if match.url_name not in RUTAS_CON_CONEXION and _identidad_vista(match.func) not in _vistas_con_conexion():
            return None

        mensaje = "Esta función necesita conexión a internet y no está disponible en este modo."
        if request.method != "GET" or request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({"error": "Sin conexión", "mensaje": mensaje}, status=503)
        messages.warning(request, mensaje)
        return redirect("admin-dashboard" if request.user.is_authenticated else "home")
