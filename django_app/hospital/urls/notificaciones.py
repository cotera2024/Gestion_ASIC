from django.urls import path

from hospital.decorators import admin_protection
from hospital.views.notificaciones import bandeja, configuracion

urlpatterns = [
    path('notificaciones/', admin_protection(bandeja.notificaciones), name='notificaciones'),
    path("configuracion-notificaciones/", admin_protection(configuracion.configurar_notificaciones), name="configurar_notificaciones"),
    path('notificaciones/marcar/<int:pk>/', admin_protection(bandeja.marcar_leida), name='marcar_leida'),
    path('notificaciones/marcar-todas/', admin_protection(bandeja.marcar_leida_todas), name='marcar_leida_todas'),
    path('notificaciones/borrar/<int:pk>/', admin_protection(bandeja.borrar_notificacion), name='borrar_notificacion'),
    path('notificaciones/borrar-todas/', admin_protection(bandeja.borrar_todas_notificaciones), name='borrar_todas_notificaciones'),
]
