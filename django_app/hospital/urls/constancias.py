from django.urls import path

from hospital.decorators import group_protection
from hospital.views.constancias import busqueda, pdf

urlpatterns = [
    path("submenu/", group_protection(busqueda.vista_submenu), name="vista_submenu"),
    path("constancia-aceptacion/", group_protection(busqueda.constancia_aceptacion_trabajador), name="constancia_aceptacion_trabajador"),
    path("constancia-aceptacion/<int:trabajador_id>/", pdf.generar_constancia_aceptacion, name="generar_constancia_aceptacion"),
    path("buscar_trabajador_articulo/", group_protection(busqueda.buscar_trabajador_articulo), name="buscar_trabajador_articulo"),
    path("constancia_articulo/<int:trabajador_id>/", pdf.generar_constancia_articulo, name="generar_constancia_articulo"),
    path("buscar-planilla/", group_protection(busqueda.planilla_trabajador), name="buscar_planilla"),
    path("planilla/<int:trabajador_id>/", pdf.generar_planilla_pdf, name="generar_planilla_pdf"),
]
