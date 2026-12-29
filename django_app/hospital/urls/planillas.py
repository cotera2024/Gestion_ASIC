from django.urls import path

from hospital.decorators import admin_protection, group_protection
from hospital.views.planillas import carpetas, editor, importacion, respuestas, uso

urlpatterns = [
    path('planilla/crear/', admin_protection(editor.crear_planilla), name='crear_planilla'),
    path('planillas/', admin_protection(editor.listar_planillas), name='listar_planillas'),
    path('planillas/respuestas/', admin_protection(respuestas.listar_respuestas_planillas), name='listar_respuestas_planillas'),
    path('planillas/eliminar/<int:planilla_id>/', admin_protection(editor.eliminar_planilla), name='eliminar_planilla'),
    path('planillas/duplicar/<int:planilla_id>/', admin_protection(editor.duplicar_planilla), name='duplicar_planilla'),
    path('planillas/respuestas/eliminar/<int:respuesta_id>/', admin_protection(respuestas.eliminar_respuesta_planilla), name='eliminar_respuesta_planilla'),
    path('planillas/usar/', admin_protection(uso.usar_planilla), name='usar_planilla'),
    path('planillas/editar/<int:planilla_id>/', admin_protection(editor.editar_planilla), name='editar_planilla'),
    path('planillas/importar/', admin_protection(importacion.importar_planilla_excel), name='importar_planilla_excel'),
    path('planillas/crear_carpeta/', admin_protection(carpetas.crear_carpeta), name='crear_carpeta_planillas'),
    path('planillas/editar_carpeta/', admin_protection(carpetas.editar_carpeta), name='editar_carpeta_planillas'),
    path('planillas/estado/', group_protection(carpetas.api_estado_planillas), name='api_estado_planillas'),
    path('planillas/mover_planilla/', admin_protection(carpetas.mover_planilla_a_carpeta), name='mover_planilla'),
    path('respuestas/eliminar/<int:respuesta_id>/', admin_protection(respuestas.eliminar_respuesta_ajax), name='eliminar_respuesta_ajax'),
    path('respuestas/editar/<int:respuesta_id>/', admin_protection(respuestas.editar_respuesta_ajax), name='editar_respuesta'),
    path('planillas/descargar/<int:planilla_id>/', group_protection(respuestas.descargar_planilla_excel), name='descargar_planilla_excel'),
    path('planillas/obtener_campos/<int:planilla_id>/', group_protection(uso.obtener_campos), name='obtener_campos'),
    path('planillas/completas/', group_protection(uso.planillas_completas), name='planillas_completas'),
    path('planillas/obtener_campos_detalles/<int:planilla_id>/', group_protection(uso.obtener_campos_planilla), name='obtener_campos_planilla'),
    path('api/planillas/trabajador-por-cedula/', group_protection(uso.api_trabajador_por_cedula), name='api_planilla_trabajador_cedula'),
    # Público a propósito: las planillas embebidas en /noticias/ cargan desplegables desde aquí
    # (sin datos personales; esos están protegidos en trabajador-por-cedula).
    path('api/planillas/catalogos-asic/', uso.api_catalogos_asic, name='api_planilla_catalogos_asic'),
]
