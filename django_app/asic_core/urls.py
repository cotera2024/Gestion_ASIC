from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic.base import RedirectView

from hospital.views.archivos_protegidos import protected_media_serve

urlpatterns = [
    path("tinymce/", include("tinymce.urls")),
    path("admin/", admin.site.urls),
    path("favicon.ico", RedirectView.as_view(url=settings.STATIC_URL + "assets/favicon/favicon.ico")),
    path("media/<path:path>", protected_media_serve, name="protected_media"),
    path("", include("hospital.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_DIR)
