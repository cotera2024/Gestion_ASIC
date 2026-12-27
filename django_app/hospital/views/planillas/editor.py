from functools import wraps
from hospital.middleware.plantillas_moviles import es_telefono
import logging

logger = logging.getLogger(__name__)

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.utils import timezone

from hospital.models import Carpeta, PlanillaDinamica
from hospital.nucleo.json_rapido import JSONDecodeError, a_json, de_json
from hospital.nucleo.reglas import entero_o_none
from hospital.servicios.planillas.respuestas import validar_esquema_campos


def _solo_en_computadora(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if es_telefono(request):
            messages.info(request, "El constructor de planillas solo está disponible en computadora.")
            return redirect("listar_planillas")
        return vista(request, *args, **kwargs)
    return envoltura


@_solo_en_computadora
def editar_planilla(request, planilla_id):
    planilla = get_object_or_404(PlanillaDinamica, id=planilla_id)

    if request.method == "POST":
        try:
            data = de_json(request.body)
            if not isinstance(data, dict):
                raise ValueError("Payload inválido")
            nombre = str(data.get("nombre", planilla.nombre) or "").strip()[:100]
            if not nombre:
                return JsonResponse({"status": "error", "msg": "Debe indicar un nombre para la planilla."}, status=400)
            campos_validados = validar_esquema_campos(data.get("campos"))
            if "carpeta_id" in data:
                cid = entero_o_none(data.get("carpeta_id"))
                planilla.carpeta = Carpeta.objects.filter(id=cid, en_papelera=False).first() if cid else None
            planilla.nombre = nombre
            planilla.campos = campos_validados
            planilla.save()
            return JsonResponse({"status": "ok", "id": planilla.id})
        except (JSONDecodeError, TypeError):
            return JsonResponse({"status": "error", "msg": "Datos de planilla inválidos."}, status=400)
        except ValueError as e:
            return JsonResponse({"status": "error", "msg": str(e)}, status=400)
        except Exception:
            logger.exception("Error al editar planilla")
            return JsonResponse({"status": "error", "msg": "No se pudo guardar la planilla."}, status=500)

    campos_json = a_json(planilla.campos)
    carpetas = Carpeta.objects.filter(en_papelera=False).order_by("nombre")
    total_respuestas = planilla.respuestaplanilla_set.count()
    return render(
        request,
        "pc/planillas/editor_planilla.html",
        {
            "planilla": planilla,
            "campos_existentes": campos_json,
            "carpetas": carpetas,
            "total_respuestas": total_respuestas,
            "es_edicion": True,
        },
    )


@_solo_en_computadora
def crear_planilla(request):
    if request.method == "POST":
        try:
            data = de_json(request.body)
            if not isinstance(data, dict):
                raise ValueError("Payload inválido")
            nombre = str(data.get("nombre", "") or "").strip()[:100]
            if not nombre:
                return JsonResponse({"status": "error", "msg": "Debe indicar un nombre para la planilla."}, status=400)
            campos_validados = validar_esquema_campos(data.get("campos"))
            cid = entero_o_none(data.get("carpeta_id"))
            carpeta = Carpeta.objects.filter(id=cid, en_papelera=False).first() if cid else None
            planilla = PlanillaDinamica.objects.create(
                nombre=nombre,
                campos=campos_validados,
                carpeta=carpeta,
                fecha_creacion=timezone.now(),
            )
            return JsonResponse({"status": "ok", "id": planilla.id})
        except (JSONDecodeError, TypeError):
            return JsonResponse({"status": "error", "msg": "Datos de planilla inválidos."}, status=400)
        except ValueError as e:
            return JsonResponse({"status": "error", "msg": str(e)}, status=400)
        except Exception:
            logger.exception("Error al crear planilla")
            return JsonResponse({"status": "error", "msg": "No se pudo crear la planilla."}, status=500)

    carpetas = Carpeta.objects.filter(en_papelera=False).order_by("nombre")
    return render(request, "pc/planillas/editor_planilla.html", {"carpetas": carpetas})


def listar_planillas(request):
    planillas = PlanillaDinamica.objects.filter(en_papelera=False).order_by("-fecha_creacion")
    carpetas = Carpeta.objects.filter(en_papelera=False).order_by("nombre")
    return render(
        request,
        "pc/planillas/listar_planillas.html",
        {"planillas": planillas, "carpetas": carpetas},
    )


def eliminar_planilla(request, planilla_id):
    planilla = get_object_or_404(PlanillaDinamica, id=planilla_id)
    if request.method == "POST":
        planilla.delete()
        messages.success(request, f'La planilla "{planilla.nombre}" fue eliminada correctamente.')
        return redirect("listar_planillas")
    messages.error(request, "No se pudo eliminar la planilla.")
    return redirect("listar_planillas")


def duplicar_planilla(request, planilla_id):
    planilla = get_object_or_404(PlanillaDinamica, id=planilla_id, en_papelera=False)
    if request.method == "POST":
        nuevo_nombre = f"{planilla.nombre[:90]} (Copia)"
        PlanillaDinamica.objects.create(
            nombre=nuevo_nombre,
            campos=list(planilla.campos) if isinstance(planilla.campos, list) else [],
            carpeta=planilla.carpeta if (planilla.carpeta and not planilla.carpeta.en_papelera) else None,
            fecha_creacion=timezone.now(),
        )
        messages.success(request, f'Se creó la copia "{nuevo_nombre}" lista para editar.')
    return redirect("listar_planillas")
