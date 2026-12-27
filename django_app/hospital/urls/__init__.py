from . import (
    acceso,
    ajustes,
    asistente,
    biblioteca,
    constancias,
    correo,
    expedientes,
    noticias,
    notificaciones,
    panel,
    personal,
    planillas,
    publico,
    reportes,
    respaldos,
    seguridad,
)

urlpatterns = (
    acceso.urlpatterns
    + ajustes.urlpatterns
    + asistente.urlpatterns
    + biblioteca.urlpatterns
    + constancias.urlpatterns
    + correo.urlpatterns
    + expedientes.urlpatterns
    + noticias.urlpatterns
    + notificaciones.urlpatterns
    + panel.urlpatterns
    + personal.urlpatterns
    + planillas.urlpatterns
    + publico.urlpatterns
    + reportes.urlpatterns
    + respaldos.urlpatterns
    + seguridad.urlpatterns
)
