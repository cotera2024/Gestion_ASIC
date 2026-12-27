from django.template.response import TemplateResponse as render

from hospital.middleware.plantillas_moviles import es_telefono
from hospital.servicios.personal.buscador import obtener_data_buscador_movil, obtener_data_buscador_universal


def buscar_trabajador(request):
    contexto = (
        obtener_data_buscador_movil()
        if es_telefono(request)
        else obtener_data_buscador_universal()
    )
    return render(
        request,
        "pc/personal/buscar_trabajador.html",
        contexto,
    )
