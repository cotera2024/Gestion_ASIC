from django.urls import path

from hospital.decorators import admin_protection, group_protection
from hospital.views.expedientes import consulta, edicion, exportacion, subformularios

urlpatterns = [
    path('expediente/eliminar/<str:tipo>/<int:expediente_id>/', admin_protection(edicion.eliminar_expediente), name='eliminar_expediente'),
    path('expediente/editar/<int:expediente_id>/', admin_protection(edicion.editar_expediente), name='editar_expediente'),
    path('expediente/soporte/<int:archivo_id>/eliminar/', admin_protection(edicion.eliminar_soporte_expediente), name='eliminar_soporte_expediente'),
    path('expediente/soporte/<int:archivo_id>/renombrar/', admin_protection(edicion.renombrar_soporte_expediente), name='renombrar_soporte_expediente'),
    path("trabajadores/<int:trabajador_id>/expediente/agregar/", admin_protection(edicion.agregar_expedientes_multiples), name="agregar_expedientes_multiples"),
    path('expedientes/trabajador/<int:trabajador_id>/', group_protection(consulta.ver_expediente_trabajador), name='ver_expedientes_trabajador'),
    path('trabajador/<int:trabajador_id>/expediente/', group_protection(consulta.ver_expediente_trabajador), name='ver_expediente_trabajador_dup'),
    path('trabajador/<int:trabajador_id>/plus_expediente/', admin_protection(edicion.agregar_expedientes_multiples), name='plus_expediente'),
    path('expediente/<int:expediente_id>/exportar/<str:formato>/', group_protection(exportacion.exportar_expediente_individual), name='exportar_expediente_individual'),
    path('expedientes/trabajador/<int:trabajador_id>/exportar/<str:formato>/', group_protection(exportacion.exportar_expediente_completo), name='exportar_expediente_completo'),
    path("ajax/cargar-subformulario/", group_protection(subformularios.cargar_subformulario_ajax), name="cargar_subformulario_ajax"),
]
