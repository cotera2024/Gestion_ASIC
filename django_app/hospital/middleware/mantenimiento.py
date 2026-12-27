from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.deprecation import MiddlewareMixin

from hospital.middleware.plantillas_moviles import es_telefono


class MantenimientoMiddleware(MiddlewareMixin):
    def process_request(self, request):

        rutas_permitidas = [
            '/get_progress/', '/respaldos/progreso/', '/backup-progress/', '/nube/status/',
            '/respaldos/', '/respaldos/crear/', '/respaldos/restaurar/', '/respaldos/local/',
            '/backup-restore/', '/pasarela-nube/', '/verificar-drive-config/',
            '/admin/', '/acceso/', '/adminlogin/',
            settings.STATIC_URL, settings.MEDIA_URL,
        ]

        if any(request.path.startswith(ruta) for ruta in rutas_permitidas):
            return None


        # si alguien guarda algo mientras se hace un respaldo o backup se dañan los datos aqui se dispara la pantalla de mantenimiento con el juego del gusanito
        if cache.get("system_backup_lock"):
            is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'
            is_api_or_htmx = request.path.startswith('/api/') or request.path.startswith('/htmx/') or request.path.startswith('/ajax/')

            if is_ajax or is_api_or_htmx:
                return JsonResponse({
                    "error": "Sistema en mantenimiento",
                    "mensaje": "Se está realizando un respaldo o restauración."
                }, status=503)

            plantilla = "mobile/base/mantenimiento.html" if es_telefono(request) else "pc/base/mantenimiento.html"
            return render(request, plantilla, status=503)

        return None
