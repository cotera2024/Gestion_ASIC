import logging

from django.db import transaction
from django.http import JsonResponse

from hospital.models import Carpeta, Noticia, PlanillaDinamica
from hospital.servicios.carpetas import GestorCarpetasServicio
from hospital.servicios.noticias.portal import invalidar_cache_noticias

logger = logging.getLogger(__name__)


def _notificar_planillas_vinculadas(planilla_pks):
    if planilla_pks and Noticia.objects.filter(planilla_asociada_id__in=planilla_pks).exists():
        transaction.on_commit(invalidar_cache_noticias)


servicio_carpetas_planillas = GestorCarpetasServicio(
    modelo_carpeta=Carpeta,
    modelo_item=PlanillaDinamica,
    campo_fk="carpeta",
    campo_nombre_item="nombre",
    tipo_item="planilla",
    campos_defer_item=("campos",),
    incluir_es_editable=False,
    orden_carpetas="-fecha_creacion",
    on_items_changed=_notificar_planillas_vinculadas,
)


def api_estado_planillas(request):
    if request.method != "GET":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    try:
        datos = servicio_carpetas_planillas.obtener_estado(request.GET.get("v"))
        return JsonResponse(datos)
    except Exception:
        logger.exception("Error en api_estado_planillas")
        return JsonResponse({"status": "error", "msg": "No se pudo consultar el estado."}, status=500)


def crear_carpeta(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    payload, status = servicio_carpetas_planillas.crear_carpeta(
        request.POST.get("nombre"),
        request.POST.get("icono") or request.POST.get("icon"),
    )
    return JsonResponse(payload, status=status)


def editar_carpeta(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    payload, status = servicio_carpetas_planillas.editar_carpeta(
        request.POST.get("carpeta_id") or request.POST.get("item_id"),
        request.POST.get("nombre"),
        request.POST.get("icono") or request.POST.get("icon"),
    )
    return JsonResponse(payload, status=status)


def mover_planilla_a_carpeta(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)
    try:
        payload, status = servicio_carpetas_planillas.procesar_movimiento(
            request.POST.get("tipo"),
            request.POST.get("item_id"),
            request.POST.get("destino"),
            request.POST,
        )
        return JsonResponse(payload, status=status)
    except Exception:
        logger.exception("Error inesperado en api_mover_planilla")
        return JsonResponse({"status": "error", "msg": "No se pudo completar la operación."}, status=500)
