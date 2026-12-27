from django.urls import path

from hospital.decorators import admin_protection
from hospital.views.seguridad import exportacion, monitor

urlpatterns = [
    path('monitor-seguridad/', admin_protection(monitor.monitor_seguridad), name='monitor_seguridad'),
    path('monitor-seguridad/desbloquear-ip/', admin_protection(monitor.desbloquear_ip_ajax), name='desbloquear_ip_ajax'),
    path('monitor-seguridad/limpiar-registros/', admin_protection(monitor.limpiar_registros_seguridad_ajax), name='limpiar_registros_seguridad_ajax'),
    path('monitor-seguridad/exportar-excel/', admin_protection(exportacion.exportar_auditoria_excel), name='exportar_auditoria_excel'),
]
