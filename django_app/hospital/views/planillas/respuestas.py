from io import BytesIO
import logging

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from hospital.carga_diferida import Diferido
from hospital.models import PlanillaDinamica, RespuestaPlanilla
from hospital.nucleo.json_rapido import JSONDecodeError, de_json
from hospital.nucleo.reglas import entero_o_none
from hospital.servicios.planillas.respuestas import sanitizar_formula_excel, sanitizar_y_validar_datos_respuesta

logger = logging.getLogger(__name__)

xlsxwriter = Diferido("xlsxwriter")


@require_POST
def eliminar_respuesta_ajax(request, respuesta_id):
    try:
        respuesta = RespuestaPlanilla.objects.get(id=respuesta_id)
        respuesta.delete()
        return JsonResponse({"success": True, "msg": "Respuesta eliminada"})
    except RespuestaPlanilla.DoesNotExist:
        return JsonResponse({"success": False, "msg": "Respuesta no encontrada"})


@require_POST
def editar_respuesta_ajax(request, respuesta_id):
    try:
        respuesta = RespuestaPlanilla.objects.get(id=respuesta_id)
        raw_datos = request.POST.get("datos", "{}")
        try:
            datos = de_json(raw_datos or "{}")
        except (JSONDecodeError, TypeError, ValueError):
            return JsonResponse({"success": False, "msg": "Formato JSON de datos inválido."}, status=400)

        datos_validados = sanitizar_y_validar_datos_respuesta(
            respuesta.planilla, datos, respuesta_id_excluir=respuesta.id
        )
        respuesta.datos = datos_validados
        respuesta.save()
        return JsonResponse({"success": True, "msg": "Respuesta actualizada"})
    except RespuestaPlanilla.DoesNotExist:
        return JsonResponse({"success": False, "msg": "Respuesta no encontrada"})
    except (ValueError, ValidationError) as e:
        msg = e.messages[0] if isinstance(e, ValidationError) and e.messages else str(e)
        return JsonResponse({"success": False, "msg": msg}, status=400)
    except Exception:
        logger.exception("Error inesperado en editar_respuesta_ajax")
        return JsonResponse({"success": False, "msg": "No se pudo actualizar la respuesta."}, status=500)


def listar_respuestas_planillas(request):
    planillas = list(PlanillaDinamica.objects.filter(en_papelera=False).order_by("-fecha_creacion"))
    agrupadas = {}
    if planillas:
        for resp in RespuestaPlanilla.objects.filter(planilla__in=planillas).order_by("-fecha_respuesta"):
            agrupadas.setdefault(resp.planilla_id, []).append(resp)
    planillas_respuestas = {p: agrupadas[p.id] for p in planillas if p.id in agrupadas}
    return render(
        request,
        "pc/planillas/respuestas_planillas.html",
        {"planillas_respuestas": planillas_respuestas},
    )


@require_POST
def eliminar_respuesta_planilla(request, respuesta_id):
    try:
        respuesta = RespuestaPlanilla.objects.get(id=respuesta_id)
        respuesta.delete()
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"success": True, "msg": "Respuesta eliminada correctamente."})
        messages.success(request, "Respuesta de planilla eliminada correctamente ")
    except RespuestaPlanilla.DoesNotExist:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"success": False, "msg": "La respuesta no existe o ya fue eliminada."}, status=404)
        messages.error(request, "La respuesta no existe o ya fue eliminada.")
    except Exception:
        logger.exception("Error inesperado en eliminar_respuesta_planilla")
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"success": False, "msg": "No se pudo eliminar la respuesta."}, status=500)
        messages.error(request, "No se pudo eliminar la respuesta. Intenta nuevamente.")
    referer = request.META.get("HTTP_REFERER")
    if referer:
        return redirect(referer)
    return redirect("listar_respuestas_planillas")


def descargar_planilla_excel(request, planilla_id):
    planilla = get_object_or_404(PlanillaDinamica, id=planilla_id)

    ids_filas = []
    if request.method == "POST":
        ids_filas = [i for i in (entero_o_none(x) for x in request.POST.getlist("ids_filas")) if i is not None]

    if ids_filas:
        respuestas = RespuestaPlanilla.objects.filter(
            planilla=planilla, id__in=ids_filas
        )
    else:
        respuestas = RespuestaPlanilla.objects.filter(planilla=planilla)

    mis_columnas = []
    if request.method == "POST":
        for key in ["mis_columnas", "campos", "columnas_seleccionadas"]:
            lista = request.POST.getlist(key)
            if lista:
                mis_columnas = lista
                break
    else:
        if isinstance(planilla.campos, list):
            mis_columnas = [c.get("name") for c in planilla.campos]

    headers = ["Nro"]
    keys_validas = []

    if isinstance(planilla.campos, list):
        for col in planilla.campos:
            if not isinstance(col, dict):
                continue
            name = col.get("name")
            label = col.get("label", name)
            tipo = col.get("type")
            if name in mis_columnas and tipo not in ["header", "paragraph", "hidden"]:
                headers.append(sanitizar_formula_excel(str(label).upper()))
                keys_validas.append(name)

    if not keys_validas:
        return HttpResponse("Selecciona al menos una columna válida.", status=400)

    output = BytesIO()
    wb = xlsxwriter.Workbook(output, {"in_memory": True, "constant_memory": True, "remove_timezone": True})
    ws = wb.add_worksheet("Datos")

    fmt_header = wb.add_format({
        "bold": True,
        "font_color": "#FFFFFF",
        "font_size": 11,
        "font_name": "Arial",
        "bg_color": "#0D6EFD",
        "align": "center",
        "valign": "vcenter",
        "text_wrap": True,
        "border": 1,
    })
    fmt_celda = wb.add_format({"valign": "vcenter", "border": 1})

    ws.set_row(0, 25)
    for col_idx, h in enumerate(headers):
        ws.write(0, col_idx, h, fmt_header)

    for i, resp in enumerate(respuestas, start=1):
        data = resp.datos or {}
        ws.write(i, 0, i, fmt_celda)
        for col_idx, key in enumerate(keys_validas, start=1):
            val = data.get(key, "")
            if isinstance(val, list):
                val = ", ".join(map(str, val))
            if val is None:
                val = ""
            ws.write(i, col_idx, sanitizar_formula_excel(val), fmt_celda)

    ws.set_column(0, len(headers) - 1, 20)
    ws.freeze_panes(1, 0)
    wb.close()

    nombre_seguro = slugify(planilla.nombre) or f"planilla_{planilla.id}"
    nombre_archivo = f"Reporte_{nombre_seguro}.xlsx"
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
    return response
