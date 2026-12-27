from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.views.decorators.http import require_GET

from hospital.forms.ajustes import CargoForm, FuncionesForm, GradoInstruccionForm
from hospital.models import Cargo, Funciones, GradoInstruccion


def admin_sistema(request):
    accion = request.GET.get("accion")
    modelo = request.GET.get("modelo")
    pk = request.GET.get("id")
    grado_obj = None
    cargo_obj = None
    funcion_obj = None
    if accion in ["editar", "borrar"] and pk:
        if modelo == "grado":
            grado_obj = get_object_or_404(GradoInstruccion, pk=pk)
        elif modelo == "cargo":
            cargo_obj = get_object_or_404(Cargo, pk=pk)
        elif modelo == "funcion":
            funcion_obj = get_object_or_404(Funciones, pk=pk)
        if accion == "borrar":
            if request.method != "POST":
                return redirect("admin_sistema")
            if grado_obj:
                if grado_obj.cargos.exists():
                    messages.error(
                        request,
                        "No se puede eliminar este grado porque hay cargos asociados.",
                    )
                elif grado_obj.trabajadores.exists():
                    total_t = grado_obj.trabajadores.count()
                    messages.error(
                        request,
                        f"No se puede eliminar este grado porque está asignado a {total_t} trabajador(es).",
                    )
                else:
                    grado_obj.delete()
                    messages.success(request, "Grado eliminado correctamente.")
            elif cargo_obj:
                if cargo_obj.funciones.exists():
                    messages.error(
                        request,
                        "No se puede eliminar este cargo porque hay funciones asociadas.",
                    )
                elif cargo_obj.trabajadores.exists():
                    total_t = cargo_obj.trabajadores.count()
                    messages.error(
                        request,
                        f"No se puede eliminar este cargo porque está asignado a {total_t} trabajador(es).",
                    )
                else:
                    cargo_obj.delete()
                    messages.success(request, "Cargo eliminado correctamente.")
            elif funcion_obj:
                if funcion_obj.trabajadores.exists():
                    total_t = funcion_obj.trabajadores.count()
                    messages.error(
                        request,
                        f"No se puede eliminar esta función porque está asignada a {total_t} trabajador(es).",
                    )
                else:
                    funcion_obj.delete()
                    messages.success(request, "Función eliminada correctamente.")
            return redirect("admin_sistema")
    grado_form = GradoInstruccionForm(
        request.POST or None, instance=grado_obj, prefix="grado"
    )
    cargo_form = CargoForm(request.POST or None, instance=cargo_obj, prefix="cargo")
    funcion_form = FuncionesForm(
        request.POST or None, instance=funcion_obj, prefix="funcion"
    )
    if request.method == "POST":
        if "grado-submit" in request.POST:
            if grado_form.is_valid():
                grado_form.save()
                messages.success(request, "Grado guardado correctamente.")
                return redirect("admin_sistema")
            else:
                err_msg = "Error al guardar el grado."
                if "nombre" in grado_form.errors:
                    err_msg = grado_form.errors["nombre"][0]
                messages.error(request, err_msg)
        elif "cargo-submit" in request.POST:
            post_data = request.POST.copy()
            grados = post_data.getlist("cargo-grado")
            post_data.setlist(
                "cargo-grado", [g for g in grados if g.strip()]
            )
            cargo_form = CargoForm(post_data, instance=cargo_obj, prefix="cargo")
            if cargo_form.is_valid():
                with transaction.atomic():
                    cargo_instance = cargo_form.save(commit=False)
                    cargo_instance.save()
                    cargo_form.save_m2m()
                messages.success(request, "Cargo guardado correctamente.")
                return redirect("admin_sistema")
            else:
                err_msg = "Error al guardar el cargo."
                if "grado" in cargo_form.errors:
                    err_msg = cargo_form.errors["grado"][0]
                elif "nombre" in cargo_form.errors:
                    err_msg = cargo_form.errors["nombre"][0]
                messages.error(request, err_msg)
        elif "funcion-submit" in request.POST:
            post_data = request.POST.copy()
            cargos = post_data.getlist("funcion-cargo")
            post_data.setlist(
                "funcion-cargo", [c for c in cargos if c.strip()]
            )
            funcion_form = FuncionesForm(post_data, instance=funcion_obj, prefix="funcion")
            if funcion_form.is_valid():
                with transaction.atomic():
                    funcion_instance = funcion_form.save(commit=False)
                    funcion_instance.save()
                    funcion_form.save_m2m()
                messages.success(request, "Función guardada correctamente.")
                return redirect("admin_sistema")
            else:
                err_msg = "Error al guardar la función."
                if "cargo" in funcion_form.errors:
                    err_msg = funcion_form.errors["cargo"][0]
                elif "descripcion" in funcion_form.errors:
                    err_msg = funcion_form.errors["descripcion"][0]
                messages.error(request, err_msg)
    grados = GradoInstruccion.objects.prefetch_related("cargos__funciones").all()
    cargos_unicos = Cargo.objects.prefetch_related("grado").order_by("nombre")
    funciones_unicas = Funciones.objects.prefetch_related("cargo").order_by("descripcion")
    selected_grado_ids = (
        list(cargo_form.instance.grado.values_list("id", flat=True))
        if cargo_form.instance.pk
        else []
    )
    selected_cargo_ids = (
        list(funcion_form.instance.cargo.values_list("id", flat=True))
        if funcion_form.instance.pk
        else []
    )
    context = {
        "grado_form": grado_form,
        "cargo_form": cargo_form,
        "funcion_form": funcion_form,
        "grados": grados,
        "cargos_unicos": cargos_unicos,
        "funciones_unicas": funciones_unicas,
        "selected_grado_ids": selected_grado_ids,
        "selected_cargo_ids": selected_cargo_ids,
    }
    return render(request, "pc/ajustes/catalogos.html", context)


@require_GET
def api_cargos_por_grado(request, grado_id):
    from hospital.cache.claves import CACHE_CATALOGOS_VERSION_KEY
    from hospital.cache.etag import construir_etag, respuesta_json_etag
    from hospital.cache.versiones import obtener_version_cache

    v_cat = obtener_version_cache(CACHE_CATALOGOS_VERSION_KEY)
    etag = construir_etag("cat-cargos", grado_id, f"v{v_cat}")

    def _producir():
        if not GradoInstruccion.objects.filter(id=grado_id).exists():
            return None
        cargos = Cargo.objects.filter(grado__id=grado_id).prefetch_related("grado").distinct()
        return [
            {
                "id": c.id,
                "nombre": c.nombre,
                "grados": [g.nombre for g in c.grado.all()],
            }
            for c in cargos
        ]

    resp = respuesta_json_etag(request, etag, _producir)
    if resp is None:
        return JsonResponse({"error": "Grado no encontrado"}, status=404)
    return resp


@require_GET
def api_funciones_por_cargo(request, cargo_id):
    from hospital.cache.claves import CACHE_CATALOGOS_VERSION_KEY
    from hospital.cache.etag import construir_etag, respuesta_json_etag
    from hospital.cache.versiones import obtener_version_cache

    v_cat = obtener_version_cache(CACHE_CATALOGOS_VERSION_KEY)
    etag = construir_etag("cat-funcs", cargo_id, f"v{v_cat}")

    def _producir():
        if not Cargo.objects.filter(id=cargo_id).exists():
            return None
        funciones = Funciones.objects.filter(cargo__id=cargo_id).prefetch_related("cargo").distinct()
        return [
            {
                "id": f.id,
                "descripcion": f.descripcion,
                "cargos": [c.nombre for c in f.cargo.all()],
            }
            for f in funciones
        ]

    resp = respuesta_json_etag(request, etag, _producir)
    if resp is None:
        return JsonResponse({"error": "Cargo no encontrado"}, status=404)
    return resp


def api_arbol_completo(request):
    from hospital.cache.claves import CACHE_CATALOGOS_VERSION_KEY
    from hospital.cache.etag import construir_etag, respuesta_json_etag
    from hospital.cache.versiones import obtener_version_cache

    v_cat = obtener_version_cache(CACHE_CATALOGOS_VERSION_KEY)
    etag = construir_etag("cat-arbol", f"v{v_cat}")

    def _producir():
        grados = GradoInstruccion.objects.prefetch_related("cargos__funciones").all()
        data = []
        for grado in grados:
            grado_data = {"id": grado.id, "nombre": grado.nombre, "cargos": []}
            for cargo in grado.cargos.all():
                cargo_data = {
                    "nombre": cargo.nombre,
                    "funciones": [f.descripcion for f in cargo.funciones.all()],
                }
                grado_data["cargos"].append(cargo_data)
            data.append(grado_data)
        return data

    return respuesta_json_etag(request, etag, _producir)


def api_arbol_grado(request, grado_id):
    from hospital.cache.claves import CACHE_CATALOGOS_VERSION_KEY
    from hospital.cache.etag import construir_etag, respuesta_json_etag
    from hospital.cache.versiones import obtener_version_cache

    v_cat = obtener_version_cache(CACHE_CATALOGOS_VERSION_KEY)
    etag = construir_etag("cat-arbol-grado", grado_id, f"v{v_cat}")

    def _producir():
        grado = GradoInstruccion.objects.prefetch_related("cargos__funciones").filter(pk=grado_id).first()
        if not grado:
            return None
        data = {"id": grado.id, "nombre": grado.nombre, "cargos": []}
        for cargo in grado.cargos.all():
            cargo_data = {"nombre": cargo.nombre, "funciones": []}
            for funcion in cargo.funciones.all():
                cargo_data["funciones"].append(funcion.descripcion)
            data["cargos"].append(cargo_data)
        return data

    resp = respuesta_json_etag(request, etag, _producir)
    if resp is None:
        return JsonResponse({"error": "Grado no encontrado"}, status=404)
    return resp
