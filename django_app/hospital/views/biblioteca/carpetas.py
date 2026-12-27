import logging

from django.http import JsonResponse

from hospital.models import CategoriaDocumento, Documento
from hospital.servicios.carpetas import GestorCarpetasServicio

logger = logging.getLogger(__name__)

servicio_carpetas_biblioteca = GestorCarpetasServicio(
    modelo_carpeta=CategoriaDocumento,
    modelo_item=Documento,
    campo_fk="categoria",
    campo_nombre_item="titulo",
    tipo_item="documento",
    filtro_carpetas={"activa": True},
    defaults_crear_carpeta={"activa": True},
    campos_defer_item=("contenido",),
    incluir_es_editable=True,
    orden_carpetas="nombre",
)


def api_estado_biblioteca(request):
    if request.method != "GET":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    try:
        datos = servicio_carpetas_biblioteca.obtener_estado(request.GET.get("v"))
        return JsonResponse(datos)
    except Exception:
        logger.exception("Error en api_estado_biblioteca")
        return JsonResponse({"status": "error", "msg": "No se pudo consultar el estado."}, status=500)


def api_crear_carpeta(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    payload, status = servicio_carpetas_biblioteca.crear_carpeta(
        request.POST.get("nombre"),
        request.POST.get("icono") or request.POST.get("icon"),
    )
    return JsonResponse(payload, status=status)


def api_editar_carpeta(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    payload, status = servicio_carpetas_biblioteca.editar_carpeta(
        request.POST.get("carpeta_id") or request.POST.get("item_id"),
        request.POST.get("nombre"),
        request.POST.get("icono") or request.POST.get("icon"),
    )
    return JsonResponse(payload, status=status)


def api_mover_documento(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    try:
        payload, status = servicio_carpetas_biblioteca.procesar_movimiento(
            request.POST.get("tipo"),
            request.POST.get("item_id"),
            request.POST.get("destino"),
            request.POST,
        )
        return JsonResponse(payload, status=status)
    except Exception:
        logger.exception("Error en api_mover_documento")
        return JsonResponse({"status": "error", "msg": "No se pudo completar la operación."}, status=500)
