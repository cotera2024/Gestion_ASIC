from django.urls import path

from hospital.decorators import admin_protection, solo_pc_protection
from hospital.views.respaldos import automaticos, local, nube, progreso


def _solo_pc_admin(view):
    return admin_protection(solo_pc_protection(view))


urlpatterns = [
    path('nube/status/<str:task_id>/', _solo_pc_admin(nube.check_task_status), name='check_task_status'),
    path("respaldos/reautorizar/", _solo_pc_admin(nube.reautorizar_drive), name="reautorizar_drive"),
    path('subir_json_drive/', _solo_pc_admin(nube.subir_json_drive), name='subir_json_drive'),
    path('respaldos/crear/', _solo_pc_admin(nube.backup_en_nube), name='backup_en_nube'),
    path('respaldos/', _solo_pc_admin(nube.nube), name='nube'),
    path('nube/borrar/', _solo_pc_admin(nube.borrar_backup_drive), name='borrar_backup_drive'),
    path('respaldos/local/', _solo_pc_admin(local.backup_restore_view), name='backup_restore'),
    path('backup-restore/', _solo_pc_admin(local.backup_restore_view)),
    path('verificar-drive-config/', _solo_pc_admin(nube.verificar_drive_config), name='verificar_drive_config'),
    path('pasarela-nube/', _solo_pc_admin(nube.pasarela_nube), name='pasarela_nube'),
    path('respaldos/restaurar/', _solo_pc_admin(nube.restaurar_backup_drive), name='restaurar_backup_drive'),
    path('monitor-respaldos/', _solo_pc_admin(automaticos.monitor_respaldos), name='monitor_respaldos'),
    path('monitor-respaldos/config/', _solo_pc_admin(automaticos.guardar_configuracion_backup), name='guardar_configuracion_backup'),
    path('monitor-respaldos/ejecutar-ahora/', _solo_pc_admin(automaticos.ejecutar_respaldo_ahora), name='ejecutar_respaldo_ahora'),
    path('monitor-respaldos/eliminar/', _solo_pc_admin(automaticos.eliminar_respaldo_auto), name='eliminar_respaldo_auto'),
    path('monitor-respaldos/descargar/<str:filename>/', _solo_pc_admin(automaticos.descargar_respaldo_auto), name='descargar_respaldo_auto'),
    path('monitor-respaldos/restaurar/', _solo_pc_admin(automaticos.restaurar_respaldo_auto), name='restaurar_respaldo_auto'),
    path('get_progress/', progreso.get_progress, name='get_progress'),
    path("respaldos/progreso/", progreso.get_progress, name="backup_progress"),
    path("backup-progress/", progreso.get_progress),
]
