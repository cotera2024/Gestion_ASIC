from django.urls import path

from hospital.decorators import admin_protection
from hospital.views.ajustes import servicios_externos
from hospital.views.asistente import consultas

urlpatterns = [
    path("consultas-ia/", admin_protection(consultas.ia_preguntas), name="ia_preguntas"),
    path("ia-preguntas/", admin_protection(consultas.ia_preguntas), name="ia_preguntas_alias"),
    path("api/detectar-modelos-ia/", admin_protection(servicios_externos.detectar_modelos_ia), name="detectar_modelos_ia"),
]
