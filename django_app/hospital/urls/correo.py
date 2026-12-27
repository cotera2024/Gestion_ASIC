from django.urls import path

from hospital.decorators import group_protection
from hospital.views.correo import enviar

urlpatterns = [
    path("trabajadores/<int:trabajador_id>/correo/", group_protection(enviar.redactar_correo), name="redactar_correo"),
    path("gmail/", group_protection(enviar.gmail_trabajador), name="gmail_trabajador"),
]
