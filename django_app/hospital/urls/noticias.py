from django.urls import path

from hospital.decorators import admin_protection
from hospital.views.noticias import administracion, portal

_admin_noticias = admin_protection(administracion.admin_noticias)
_admin_detalle_noticia = admin_protection(administracion.admin_detalle_noticia)
_crear_noticia = admin_protection(administracion.crear_noticia)
_eliminar_noticia = admin_protection(administracion.eliminar_noticia)
_eliminar_comentario = admin_protection(administracion.eliminar_comentario)
_eliminar_respuesta = admin_protection(administracion.eliminar_respuesta)
_eliminar_adjunto = admin_protection(administracion.eliminar_adjunto_noticia)

urlpatterns = [
    path("noticias/", portal.ver_noticias, name="ver_noticias"),
    path("noticias/admin/", _admin_noticias, name="admin_noticias"),
    path("noticias/admin/<int:noticia_id>/", _admin_detalle_noticia, name="admin_detalle_noticia"),
    path("noticias/crear/", _crear_noticia, name="crear_noticia"),
    path("noticias/editar/<int:noticia_id>/", _crear_noticia, name="editar_noticia"),
    path("noticias/eliminar/<int:noticia_id>/", _eliminar_noticia, name="eliminar_noticia"),
    path("noticias/comentarios/eliminar/<int:comentario_id>/", _eliminar_comentario, name="eliminar_comentario"),
    path("noticias/respuestas/eliminar/<int:respuesta_id>/", _eliminar_respuesta, name="eliminar_respuesta"),
    path("noticias/adjuntos/eliminar/<str:tipo>/<int:adjunto_id>/", _eliminar_adjunto, name="eliminar_adjunto_noticia"),
    path("noticias/<int:noticia_id>/", portal.detalle_noticia, name="detalle_noticia"),
    path("noticias/<int:noticia_id>/reaccion/", portal.reaccionar_noticia, name="reaccionar_noticia"),
    path("noticias/<int:noticia_id>/reaccion/detalles/", portal.obtener_detalles_reaccion, name="detalles_reaccion"),
    path("noticias/<int:noticia_id>/descargar/<str:tipo_descarga>/", portal.descargar_contenido, name="descargar_contenido"),
    path("pc/noticias/", portal.ver_noticias),
    path("pc/noticias/admin/", _admin_noticias),
    path("pc/noticias/crear/", _crear_noticia),
    path("pc/noticias/crear/<int:noticia_id>/", _crear_noticia),
    path("pc/noticias/eliminar/<int:noticia_id>/", _eliminar_noticia),
    path("pc/noticias/comentarios/eliminar/<int:comentario_id>/", _eliminar_comentario),
    path("pc/noticias/respuestas/eliminar/<int:respuesta_id>/", _eliminar_respuesta),
    path("pc/noticias/adjuntos/eliminar/<str:tipo>/<int:adjunto_id>/", _eliminar_adjunto),
    path("hospital/noticias/", portal.ver_noticias),
    path("hospital/noticias/admin/", _admin_noticias),
    path("hospital/noticias/crear/", _crear_noticia),
    path("hospital/noticias/crear/<int:noticia_id>/", _crear_noticia),
    path("hospital/noticias/eliminar/<int:noticia_id>/", _eliminar_noticia),
    path("hospital/noticias/comentarios/eliminar/<int:comentario_id>/", _eliminar_comentario),
    path("hospital/noticias/respuestas/eliminar/<int:respuesta_id>/", _eliminar_respuesta),
    path("hospital/noticias/adjuntos/eliminar/<str:tipo>/<int:adjunto_id>/", _eliminar_adjunto),
    path("hospital/noticia/<int:noticia_id>/", portal.detalle_noticia),
    path("hospital/reaccion/<int:noticia_id>/", portal.reaccionar_noticia),
    path("hospital/reaccion/detalles/<int:noticia_id>/", portal.obtener_detalles_reaccion),
    path("hospital/descargar/<int:noticia_id>/<str:tipo_descarga>/", portal.descargar_contenido),
]
