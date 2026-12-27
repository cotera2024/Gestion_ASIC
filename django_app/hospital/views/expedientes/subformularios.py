import logging

from django.http import JsonResponse
from django.template.loader import render_to_string

from hospital.middleware.plantillas_moviles import es_telefono
from hospital.servicios.expedientes.catalogo import instanciar_subformulario

logger = logging.getLogger(__name__)


def cargar_subformulario_ajax(request):
    categoria = request.GET.get("categoria")
    prefix = request.GET.get("prefix", "form-0")
    try:
        subform = instanciar_subformulario(categoria, prefix)
        if subform:
            plantilla = (
                "mobile/expedientes/subformulario_expediente.html"
                if es_telefono(request)
                else "pc/expedientes/subformulario_expediente.html"
            )
            html = render_to_string(plantilla, {"subform": subform}, request=request)
        else:
            html = '<div class="alert alert-warning">Seleccione una categoría válida.</div>'
        return JsonResponse({"html": html})
    except Exception:
        logger.exception("Error cargando subformulario AJAX para categoría %s", categoria)
        return JsonResponse({"error": "No se pudo cargar el subformulario solicitado."}, status=500)
