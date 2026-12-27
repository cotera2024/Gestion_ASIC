from decimal import Decimal, InvalidOperation
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.views.decorators.http import require_POST

from hospital.cache.claves import CACHE_IA_VERSION_KEY
from hospital.cache.versiones import incrementar_version_cache
from hospital.forms.ajustes import ConfiguracionPlantelForm
from hospital.models import Cargo, ConfiguracionPlantel

logger = logging.getLogger(__name__)


def configuracion_plantel(request):
    config = ConfiguracionPlantel.objects.first()
    if request.method == "POST":
        form = ConfiguracionPlantelForm(request.POST, request.FILES, instance=config)
        if form.is_valid():
            instancia = form.save(commit=False)
            for campo_logo in ("logo_izq", "logo_centro", "logo_der"):
                if request.POST.get(f"limpiar_{campo_logo}") == "1" and not request.FILES.get(campo_logo):
                    setattr(instancia, campo_logo, None)
            instancia.save()
            messages.success(request, "Configuración institucional guardada correctamente.")
            return redirect("configuracion_plantel")
        else:
            errores = []
            for field, err_list in form.errors.items():
                if field == "__all__":
                    errores.append(", ".join(err_list))
                else:
                    field_obj = form.fields.get(field)
                    label = field_obj.label if (field_obj and field_obj.label) else field
                    errores.append(f"{label}: {', '.join(err_list)}")
            resumen_errores = " | ".join(errores[:4])
            if len(errores) > 4:
                resumen_errores += f" (y {len(errores) - 4} errores más)"
            messages.error(
                request,
                f"No se pudo guardar la configuración institucional. Corrija los siguientes campos: {resumen_errores}"
            )
    else:
        form = ConfiguracionPlantelForm(instance=config)
    cargos = Cargo.objects.order_by("nombre")
    return render(
        request, "pc/ajustes/configuracion_plantel.html", {"form": form, "cargos": cargos}
    )


@login_required
@require_POST
def asignar_sueldo_masivo(request):
    cargo_ids = request.POST.getlist("cargo_ids[]") or request.POST.getlist("cargo_ids")
    sueldo_raw = request.POST.get("sueldo")
    if not cargo_ids:
        return JsonResponse(
            {"ok": False, "error": "No se seleccionaron cargos"}, status=400
        )
    try:
        sueldo = Decimal(sueldo_raw)
    except (TypeError, InvalidOperation):
        return JsonResponse({"ok": False, "error": "Sueldo inválido"}, status=400)
    if not sueldo.is_finite():
        return JsonResponse({"ok": False, "error": "Sueldo inválido"}, status=400)
    if sueldo < 0:
        return JsonResponse({"ok": False, "error": "El sueldo no puede ser un valor negativo."}, status=400)
    if sueldo.as_tuple().exponent < -2:
        return JsonResponse({"ok": False, "error": "El sueldo no puede tener más de 2 cifras decimales."}, status=400)
    if sueldo > Decimal("9999999999.99"):
        return JsonResponse({"ok": False, "error": "El sueldo excede el límite máximo permitido."}, status=400)
    try:
        with transaction.atomic():
            qs = Cargo.objects.filter(id__in=cargo_ids)
            updated = qs.update(sueldo=sueldo)
            if updated:
                transaction.on_commit(lambda: incrementar_version_cache(CACHE_IA_VERSION_KEY))
    except Exception:
        logger.exception("Error al asignar sueldos masivos por cargo")
        return JsonResponse({"ok": False, "error": "No se pudieron actualizar los sueldos. Intente nuevamente."}, status=500)
    return JsonResponse({"ok": True, "updated": updated})


def verificar_plantel(request):
    config = ConfiguracionPlantel.objects.first()
    if not config:
        return JsonResponse(
            {"completo": False, "mensaje": "No existe ninguna configuración creada."}
        )
    campos_obligatorios = [
        "nombre_plantel",
        "direccion",
        "municipio",
        "parroquia",
        "rif",
        "director_nombre",
        "director_cargo",
        "director_cedula",
        "talento_nombre",
        "talento_cargo",
        "talento_cedula",
        "logo_izq",
        "logo_centro",
        "logo_der",
    ]
    faltantes = []
    for campo in campos_obligatorios:
        valor = getattr(config, campo)
        if not valor:
            nombre_legible = campo.replace("_", " ").capitalize()
            faltantes.append(nombre_legible)
    if faltantes:
        return JsonResponse(
            {
                "completo": False,
                "mensaje": "Faltan campos por completar",
                "campos_faltantes": faltantes,
            }
        )
    return JsonResponse({"completo": True})
