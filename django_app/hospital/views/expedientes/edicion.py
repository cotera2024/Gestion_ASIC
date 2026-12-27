import logging
import os

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render

from hospital.forms.expedientes.base import MAX_ANOTACION, ExpedienteUnitarioFormSet
from hospital.models import ArchivoAdicional, Expediente, Trabajador
from hospital.nucleo.compresion_pdf import optimizar_pdf_sin_perdida
from hospital.servicios.expedientes.catalogo import (
    ALLOWED_EXPEDIENTE_EXTENSIONS,
    MAPA_SUBFORMULARIOS,
    MAX_EXPEDIENTE_FILE_SIZE,
    MODELOS_DETALLE,
    instanciar_subformulario,
    obtener_detalle_expediente,
)
from hospital.validacion_archivos import validar_contenido_archivo

logger = logging.getLogger(__name__)


def _validar_archivos_expediente(archivos):
    validos = []
    errores = []
    for f in archivos:
        if not f or not hasattr(f, "name") or not f.name:
            continue
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_EXPEDIENTE_EXTENSIONS:
            errores.append(
                f"Formato no permitido en '{f.name}'. Solo se admiten: {', '.join(sorted(ALLOWED_EXPEDIENTE_EXTENSIONS))}."
            )
            continue
        if f.size > MAX_EXPEDIENTE_FILE_SIZE:
            mb_size = round(f.size / (1024 * 1024), 2)
            errores.append(
                f"El archivo '{f.name}' supera el límite máximo de 15 MB (tamaño: {mb_size} MB)."
            )
            continue
        try:
            validar_contenido_archivo(f, f"El archivo '{f.name}'")
            validos.append(f)
        except ValidationError as e_arch:
            errores.append(f"{e_arch.messages[0]}")
    return validos, errores


def agregar_expedientes_multiples(request, trabajador_id):
    trabajador = get_object_or_404(Trabajador, id=trabajador_id)
    storage = messages.get_messages(request)
    for _ in storage:
        pass
    if request.method == "POST":
        formset = ExpedienteUnitarioFormSet(request.POST, request.FILES)
        formularios_categoria = []
        if formset.is_valid():
            errores_validacion = False
            lote_valido = []
            nombres_categorias = dict(Expediente.CATEGORIAS_CHOICES)

            for i, form in enumerate(formset):
                categoria = form.cleaned_data.get("categoria")
                anotacion = form.cleaned_data.get("anotacion")
                if not categoria:
                    continue
                prefix_maestro = f"form-{i}"
                sub_form = instanciar_subformulario(categoria, prefix_maestro, request.POST, request.FILES)
                if not sub_form:
                    continue

                if not sub_form.is_valid():
                    errores_validacion = True
                    nombre_bonito = nombres_categorias.get(categoria, categoria)
                    for field, error_list in sub_form.errors.items():
                        for error in error_list:
                            messages.error(request, f"Error en '{nombre_bonito}' - {field}: {error}")
                    formularios_categoria.append((form, sub_form))
                    continue

                archivos_subidos = request.FILES.getlist(f"{prefix_maestro}-archivos_generales")
                archivos_validos, errores_arch = _validar_archivos_expediente(archivos_subidos)
                if errores_arch:
                    errores_validacion = True
                    for err in errores_arch:
                        messages.error(request, err)
                    formularios_categoria.append((form, sub_form))
                    continue

                lote_valido.append((categoria, anotacion, sub_form, archivos_validos))
                formularios_categoria.append((form, sub_form))

            if not errores_validacion:
                try:
                    with transaction.atomic():
                        for categoria, anotacion, sub_form, archivos_validos in lote_valido:
                            exp = Expediente.objects.create(
                                trabajador=trabajador,
                                categoria=categoria,
                                anotacion=anotacion,
                            )
                            for f in archivos_validos:
                                nombre_orig = f.name
                                f_opt = optimizar_pdf_sin_perdida(f)
                                ArchivoAdicional.objects.create(
                                    expediente=exp, archivo=f_opt, nombre_original=nombre_orig
                                )
                            obj = sub_form.save(commit=False)
                            obj.expediente = exp
                            obj.save()
                    messages.success(request, f"{len(lote_valido)} registros guardados.")
                    return redirect("ver_expedientes_trabajador", trabajador_id=trabajador.id)
                except Exception:
                    logger.exception("Error al guardar expedientes múltiples para trabajador %s", trabajador.id)
                    messages.error(request, "No se pudieron guardar los expedientes. Intenta nuevamente.")
        else:
            messages.error(request, "Datos principales incompletos.")
            formularios_categoria = [(form, None) for form in formset]
    else:
        formset = ExpedienteUnitarioFormSet()
        formularios_categoria = [(form, None) for form in formset]
    return render(
        request,
        "pc/expedientes/agregar_expedientes.html",
        {
            "trabajador": trabajador,
            "formset": formset,
            "formularios_categoria": formularios_categoria,
        },
    )


def editar_expediente(request, expediente_id):
    exp = get_object_or_404(Expediente, id=expediente_id)
    trabajador_id = exp.trabajador_id

    if request.method == "POST":
        cat = exp.categoria
        subform_cls = MAPA_SUBFORMULARIOS.get(cat)
        detalle = obtener_detalle_expediente(exp)
        if not detalle and cat in MODELOS_DETALLE:
            detalle = MODELOS_DETALLE[cat](expediente=exp)

        prefix = f"edit_exp_{exp.id}"
        form = subform_cls(request.POST, request.FILES, instance=detalle, prefix=prefix) if subform_cls else None

        errores = []
        if form and not form.is_valid():
            for campo, err_list in form.errors.items():
                campo_clean = campo.replace(f"{prefix}-", "")
                errores.append(f"{campo_clean}: {', '.join(err_list)}")

        archivos_candidatos = []
        for key_name in [f"{prefix}-archivos_nuevos", f"{prefix}_archivos_nuevos", "archivos_nuevos", "archivos_generales"]:
            if key_name in request.FILES:
                archivos_candidatos.extend(request.FILES.getlist(key_name))

        if not archivos_candidatos:
            for k in request.FILES:
                if "archivos_nuevos" in k:
                    archivos_candidatos.extend(request.FILES.getlist(k))

        archivos_validos, errores_arch = _validar_archivos_expediente(archivos_candidatos)
        errores.extend(errores_arch)

        if errores:
            err_str = "; ".join(errores)
            messages.error(request, f"No se pudo guardar la edición: {err_str}")
            request.session["asic_expediente_modo_edicion"] = exp.id
        else:
            try:
                with transaction.atomic():
                    nueva_anotacion = request.POST.get(f"{prefix}-anotacion", request.POST.get("anotacion"))
                    if nueva_anotacion is not None:
                        exp.anotacion = nueva_anotacion.strip()[:MAX_ANOTACION]
                        exp.save(update_fields=["anotacion"])

                    if form:
                        inst = form.save(commit=False)
                        inst.expediente = exp
                        inst.save()

                    for f in archivos_validos:
                        nombre_orig = f.name
                        f_opt = optimizar_pdf_sin_perdida(f)
                        ArchivoAdicional.objects.create(
                            expediente=exp,
                            archivo=f_opt,
                            nombre_original=nombre_orig,
                        )

                msg = f"Expediente '{exp.get_categoria_display()}' actualizado exitosamente."
                if archivos_validos:
                    msg += f" ({len(archivos_validos)} nuevo(s) soporte(s) digital(es) anexado(s))."
                messages.success(request, msg)
            except Exception:
                logger.exception("Error al guardar cambios en expediente %s", exp.id)
                messages.error(request, "No se pudieron guardar los cambios del expediente. Intenta nuevamente.")
                request.session["asic_expediente_modo_edicion"] = exp.id

        request.session["asic_expediente_abrir"] = exp.id
        return redirect("ver_expedientes_trabajador", trabajador_id=trabajador_id)

    return redirect("ver_expedientes_trabajador", trabajador_id=trabajador_id)


def renombrar_soporte_expediente(request, archivo_id):
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)

    soporte = get_object_or_404(ArchivoAdicional, id=archivo_id)
    nuevo_nombre = request.POST.get("nuevo_nombre", "").strip()

    if not nuevo_nombre:
        return JsonResponse({"error": "El nombre no puede estar vacío."}, status=400)

    if len(nuevo_nombre) > 250:
        nuevo_nombre = nuevo_nombre[:250]

    soporte.nombre_original = nuevo_nombre
    soporte.save(update_fields=["nombre_original"])

    return JsonResponse({
        "success": True,
        "archivo_id": soporte.id,
        "nuevo_nombre": nuevo_nombre,
    })


def eliminar_soporte_expediente(request, archivo_id):
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)

    soporte = get_object_or_404(ArchivoAdicional, id=archivo_id)
    soporte_id = soporte.id
    soporte.delete()

    return JsonResponse({
        "success": True,
        "archivo_id": soporte_id,
        "mensaje": "Soporte eliminado correctamente.",
    })


def eliminar_expediente(request, tipo, expediente_id):
    expediente = get_object_or_404(Expediente, id=expediente_id)
    trabajador_id = expediente.trabajador_id
    if request.method == "POST":
        expediente.delete()
        messages.success(request, "Documento y archivos eliminados correctamente.")
    else:
        messages.info(request, "Debes confirmar la eliminación desde el modal.")
    return redirect("ver_expedientes_trabajador", trabajador_id=trabajador_id)
