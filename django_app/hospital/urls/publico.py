from django.urls import path

from hospital.views.constancias import publico
from hospital.views.publico import contacto, portada, salud

urlpatterns = [
    path("", portada.home_view, name="home"),
    path("acerca-de/", portada.aboutus_view, name="aboutus"),
    path("contacto/", contacto.contactus_view, name="contactus"),
    path("contacto/enviado/", contacto.contactus_success_view, name="contactussuccess"),
    path("manual/", portada.manual, name="publi"),
    path("portal/", portada.doctorclick_view, name="doctorclick"),
    path("aboutus/", portada.aboutus_view),
    path("contactus/", contacto.contactus_view),
    path("contactussuccess/", contacto.contactus_success_view),
    path("doctorclick/", portada.doctorclick_view),
    path('solicitudes/', portada.solicitudes_trabajador, name='solicitudes_trabajador'),
    path('app/', portada.portal_descarga_app, name='descarga_app'),
    path('app/descargar/', portada.descargar_apk_binario, name='descargar_apk_binario'),
    path('app/descargar/pc/', portada.descargar_conector_pc, name='descargar_conector_pc'),
    path('app/descargar/apk/', portada.descargar_apk_binario, name='descargar_apk'),
    path('app/identidad/', portada.identidad_plantel_app, name='identidad_plantel_app'),
    path('publico/aceptacion/', publico.planilla_trabajador_aceptacion, name='publico_aceptacion'),
    path('publico/constancia-trabajo/', publico.planilla_trabajador_trabajo, name='publico_trabajo'),
    path('publico/ubicacion/', publico.planilla_ubicacion_publico, name='publico_ubicacion'),
    path('health/', salud.estado_salud, name='estado_salud'),
]
