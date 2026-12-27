from django.conf import settings

# se deja sin unsafe-eval pa q no puedan inyectar y ejecutar js raro por eso la calculadora del organizador usa su propio evaluador y no eval()
POLITICA_DE_CONTENIDO = "; ".join((
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: https://*.tile.openstreetmap.org https://*.basemaps.cartocdn.com",
    "font-src 'self' data:",
    "media-src 'self' data: blob:",
    "connect-src 'self' blob:",
    "worker-src 'self' blob:",
    "frame-src 'self' blob: data:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
))


class CabecerasDeSeguridadMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if respuesta.get("Content-Type", "").startswith("text/html"):
            respuesta.headers.setdefault("Content-Security-Policy", POLITICA_DE_CONTENIDO)
        if request.is_secure():
            for nombre in (settings.SESSION_COOKIE_NAME, settings.CSRF_COOKIE_NAME):
                if nombre in respuesta.cookies:
                    respuesta.cookies[nombre]["secure"] = True
        return respuesta
