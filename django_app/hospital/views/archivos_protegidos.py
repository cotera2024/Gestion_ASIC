import posixpath

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect
from django.views.static import serve


# solo noticias logos y fondos salen publicos todo lo demas como expedientes cedulas y sellos pasa por aqui pa exigir sesion y q nadie abra archivos pegando la url
def protected_media_serve(request, path):
    ruta = posixpath.normpath(path.replace("\\", "/")).lstrip("/")
    if ".." in ruta.split("/"):
        raise Http404

    public_prefixes = (
        'imagenes_noticias/',
        'archivos_noticias/',
        'comentarios_archivos/',
        'respuestas_archivos/',
        'logos/',
        'public/',
        'fondos/',
    )
    if any(ruta.startswith(p) for p in public_prefixes):
        resp = serve(request, ruta, document_root=settings.MEDIA_ROOT)
        resp.setdefault("Cache-Control", "public, max-age=86400")
        return resp

    if not request.user.is_authenticated:
        return redirect('adminlogin')

    if not (request.user.is_superuser or request.user.groups.filter(name__in=['ADMIN', 'Supervisor']).exists()):
        return redirect('no_autorizado')

    resp = serve(request, ruta, document_root=settings.MEDIA_ROOT)
    resp.setdefault("Cache-Control", "private, max-age=3600")
    return resp
