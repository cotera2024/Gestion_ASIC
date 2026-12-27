from datetime import date
import re

from django.core.cache import cache
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.urls import reverse

from hospital.forms.personal import TrabajadorForm
from hospital.nucleo.cifrado import obtener_hashes_compatibilidad
from hospital.nucleo.json_rapido import a_json, de_json
from hospital.nucleo.reglas import entero_o_none
from hospital.models import Cargo, Funciones, GradoInstruccion, Trabajador
from hospital.servicios.correo.trabajador import (
    enviar_correo_cambio_estatus_en_hilo,
    enviar_correo_registro_en_hilo,
)
from hospital.servicios.personal.buscador import obtener_data_buscador_universal


def _sugerencias_registro_desde_cache():
    try:
        base = obtener_data_buscador_universal()
        todos = de_json(base.get("trabajadores_json") or "[]")
    except Exception:
        return [], []
    invalidos = {"", "-", "Sin asignar", "None"}
    ubicaciones = sorted({
        str(t.get("ubicacion_fisica") or "").strip()
        for t in todos
        if str(t.get("ubicacion_fisica") or "").strip() not in invalidos
    })
    centros = sorted({
        str(t.get("centro_votacion") or "").strip()
        for t in todos
        if str(t.get("centro_votacion") or "").strip() not in invalidos
    })
    return ubicaciones, centros


def api_verificar_campo_trabajador(request):
    cedula_raw = (request.GET.get("cedula") or "").strip()
    codigo_raw = (request.GET.get("codigo") or "").strip()
    excluir_id = entero_o_none(request.GET.get("excluir_id"))

    if cedula_raw:
        cedula = re.sub(r"^[VEve]-?", "", cedula_raw).strip()
        cedula = re.sub(r"[\.\s]", "", cedula)
        if cedula.isdigit() and 6 <= len(cedula) <= 9:
            qs = Trabajador.objects.filter(_cedula_hash__in=obtener_hashes_compatibilidad(cedula))
            if excluir_id:
                qs = qs.exclude(pk=excluir_id)
            existente = qs.only("id", "_nombres_encrypted", "_apellidos_encrypted").first()
            if existente:
                return JsonResponse({
                    "duplicado": True,
                    "campo": "cedula",
                    "trabajador_id": existente.id,
                    "nombre": f"{existente.nombres} {existente.apellidos}".strip(),
                    "url_editar": reverse("editar_trabajador_ruta_anterior", args=[existente.id]),
                })
        return JsonResponse({"duplicado": False, "campo": "cedula"})

    if codigo_raw:
        if codigo_raw.upper() != "CONTRATADO":
            qs = Trabajador.objects.filter(codigo=codigo_raw)
            if excluir_id:
                qs = qs.exclude(pk=excluir_id)
            existente = qs.only("id", "_nombres_encrypted", "_apellidos_encrypted").first()
            if existente:
                return JsonResponse({
                    "duplicado": True,
                    "campo": "codigo",
                    "trabajador_id": existente.id,
                    "nombre": f"{existente.nombres} {existente.apellidos}".strip(),
                    "url_editar": reverse("editar_trabajador_ruta_anterior", args=[existente.id]),
                })
        return JsonResponse({"duplicado": False, "campo": "codigo"})

    return JsonResponse({"duplicado": False})


def _guardar_trabajador(form, id, request, trabajador):
    if request.method == "POST":
        if form.is_valid():
            estatus_sel = form.cleaned_data.get("estatus")
            motivo_input = form.cleaned_data.get("motivo_egreso") or ""

            manual_required = {"egresado", "reposo", "incapacitado", "suspendido"}
            auto_motivos = {
                "activo": "Registrado en el sistema",
                "jubilado": "Jubilacion",
                "fallecido": "Deceso",
            }

            estatus_prev = trabajador.estatus if trabajador else None
            if (not id or estatus_prev != estatus_sel) and estatus_sel in manual_required and not motivo_input.strip():
                form.add_error(
                    "motivo_egreso",
                    "Debe ingresar un motivo de egreso para este estatus.",
                )
            else:
                fecha_prev = trabajador.fecha_egreso if trabajador else None
                motivo_prev = trabajador.motivo_egreso if trabajador else None

                t = form.save(commit=False)

                if not id:
                    t.fecha_egreso = date.today()
                    t.motivo_egreso = (
                        motivo_input.strip()
                        if estatus_sel in manual_required
                        else auto_motivos.get(estatus_sel, "Registrado en el sistema")
                    )
                else:
                    if estatus_prev != estatus_sel:
                        t.fecha_egreso = date.today()
                        t.motivo_egreso = (
                            motivo_input.strip()
                            if estatus_sel in manual_required
                            else auto_motivos.get(estatus_sel, motivo_prev or "")
                        )
                    else:
                        t.fecha_egreso = fecha_prev
                        t.motivo_egreso = motivo_prev

                try:
                    m2m_names = {f.name for f in t._meta.many_to_many}
                except Exception:
                    m2m_names = set()
                excluded = m2m_names | {
                    "fecha_egreso",
                    "motivo_egreso",
                    t._meta.pk.name,
                }

                for field_name, value in form.cleaned_data.items():
                    if field_name not in excluded and hasattr(t, field_name):
                        try:
                            setattr(t, field_name, value)
                        except Exception:
                            pass

                if not getattr(t, "fecha_egreso", None):
                    t.fecha_egreso = fecha_prev

                t.grado_instruccion = form.cleaned_data.get("grado_instruccion")
                t.cargo = form.cleaned_data.get("cargo")
                t.funciones = form.cleaned_data.get("funciones")

                if not t.grado_instruccion:
                    form.add_error("grado_instruccion", "Debe seleccionar un Grado de Instrucción.")
                if not t.cargo:
                    form.add_error("cargo", "Debe seleccionar un Cargo.")
                if not t.funciones:
                    form.add_error("funciones", "Debe seleccionar las Funciones correspondientes.")

                if not t.grado_instruccion or not t.cargo or not t.funciones:
                    pass
                else:
                    with transaction.atomic():
                        t.save()
                        try:
                            form.save_m2m()
                        except Exception:
                            pass

                    try:
                        from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
                        from hospital.servicios.seguridad.constantes import MOD_PERSONAL, SEV_INFO
                        if id:
                            registrar_evento_seguridad(
                                request=request,
                                modulo=MOD_PERSONAL,
                                severidad=SEV_INFO,
                                accion="MODIFICACION_TRABAJADOR",
                                descripcion=f"El usuario {request.user.username} modificó la ficha del trabajador ID #{t.id} ({t.nombres} {t.apellidos}).",
                                usuario=request.user,
                                detalles={"trabajador_id": t.id, "accion": "edicion"}
                            )
                        else:
                            registrar_evento_seguridad(
                                request=request,
                                modulo=MOD_PERSONAL,
                                severidad=SEV_INFO,
                                accion="REGISTRO_TRABAJADOR",
                                descripcion=f"El usuario {request.user.username} registró un nuevo trabajador: ID #{t.id} ({t.nombres} {t.apellidos}).",
                                usuario=request.user,
                                detalles={"trabajador_id": t.id, "accion": "creacion"}
                            )
                    except Exception:
                        pass

                    request.session["asic_limpiar_borrador_registro"] = True

                    if id:
                        if estatus_prev != t.estatus:
                            enviar_correo_cambio_estatus_en_hilo(t, estatus_prev, t.estatus)
                        return redirect("listar_trabajadores")

                    enviar_correo_registro_en_hilo(t)
                    return render(
                        request,
                        "pc/expedientes/confirmar_expediente.html",
                        {"trabajador_id": t.id},
                    )


def registrar_trabajador(request, id=None):
    if id:
        trabajador = get_object_or_404(Trabajador, id=id)
        form = TrabajadorForm(request.POST or None, instance=trabajador)
        if request.method == "GET":
            if "estatus" in form.fields:
                form.fields["estatus"].initial = trabajador.estatus
            if "motivo_egreso" in form.fields:
                form.fields["motivo_egreso"].initial = trabajador.motivo_egreso or ""
    else:
        trabajador = None
        form = TrabajadorForm(request.POST or None)

    if "fecha_egreso" in form.fields:
        del form.fields["fecha_egreso"]

    respuesta = _guardar_trabajador(form, id, request, trabajador)
    if respuesta is not None:
        return respuesta

    mapa_catalogos = cache.get("asic_mapa_catalogos_registro_v1")
    if mapa_catalogos is None:
        grados_cargos = {
            g.id: [{"id": c.id, "nombre": c.nombre} for c in g.cargos.all()]
            for g in GradoInstruccion.objects.prefetch_related("cargos")
        }
        funciones_validas = {}
        for func in Funciones.objects.prefetch_related("cargo"):
            for c in func.cargo.all():
                funciones_validas.setdefault(c.id, []).append(
                    {"id": func.id, "descripcion": func.descripcion}
                )
        mapa_catalogos = {
            "grados_cargos": grados_cargos,
            "funciones_validas": funciones_validas,
        }
        cache.set("asic_mapa_catalogos_registro_v1", mapa_catalogos, timeout=3600)
    grados_cargos = mapa_catalogos["grados_cargos"]
    funciones_validas = mapa_catalogos["funciones_validas"]

    def _grado_id():
        if request.method == "POST":
            return entero_o_none(request.POST.get("grado_instruccion"))
        return (
            trabajador.grado_instruccion.id
            if trabajador and trabajador.grado_instruccion
            else None
        )

    def _cargo_id():
        if request.method == "POST":
            return entero_o_none(request.POST.get("cargo"))
        return trabajador.cargo.id if trabajador and trabajador.cargo else None

    grados_qs = GradoInstruccion.objects.all()
    grado_id = _grado_id()
    if grado_id:
        cargos_qs = Cargo.objects.filter(grado__id=grado_id).distinct()
    elif request.method == "POST":
        cargos_qs = Cargo.objects.all()
    else:
        cargos_qs = Cargo.objects.none()

    cargo_id = _cargo_id()
    if cargo_id:
        funciones_qs = Funciones.objects.filter(cargo__id=cargo_id).distinct()
    elif request.method == "POST":
        funciones_qs = Funciones.objects.all()
    else:
        funciones_qs = Funciones.objects.none()

    if "grado_instruccion" in form.fields:
        form.fields["grado_instruccion"].queryset = grados_qs

    if "cargo" in form.fields:
        form.fields["cargo"].queryset = cargos_qs

    if "funciones" in form.fields:
        form.fields["funciones"].queryset = funciones_qs

    edad = anos_trabajados = None
    grado_seleccionado = cargo_seleccionado = funcion_seleccionada = ""
    fecha_nac_str = fecha_ingreso_str = ""
    today = date.today()

    if request.method == "POST":
        fecha_nac_str = request.POST.get("fecha_nacimiento") or ""
        fecha_ingreso_str = request.POST.get("fecha_ingreso") or ""
        grado_seleccionado = request.POST.get("grado_instruccion") or ""
        cargo_seleccionado = request.POST.get("cargo") or ""
        funcion_seleccionada = request.POST.get("funciones") or ""

        post_edad = request.POST.get("edad")
        if post_edad and str(post_edad).strip().isdigit():
            edad = int(post_edad)
        elif fecha_nac_str:
            try:
                fnac = date.fromisoformat(fecha_nac_str)
                edad = (
                    today.year
                    - fnac.year
                    - ((today.month, today.day) < (fnac.month, fnac.day))
                )
            except Exception:
                pass

        post_anos = request.POST.get("años_servicio")
        if post_anos and str(post_anos).strip().isdigit():
            anos_trabajados = int(post_anos)
        elif fecha_ingreso_str:
            try:
                fing = date.fromisoformat(fecha_ingreso_str)
                anos_trabajados = (
                    today.year
                    - fing.year
                    - ((today.month, today.day) < (fing.month, fing.day))
                )
            except Exception:
                pass

    elif trabajador:
        if trabajador.fecha_nacimiento:
            edad = (
                today.year
                - trabajador.fecha_nacimiento.year
                - (
                    (today.month, today.day)
                    < (
                        trabajador.fecha_nacimiento.month,
                        trabajador.fecha_nacimiento.day,
                    )
                )
            )
            fecha_nac_str = trabajador.fecha_nacimiento.strftime("%Y-%m-%d")
        if trabajador.fecha_ingreso:
            anos_trabajados = (
                today.year
                - trabajador.fecha_ingreso.year
                - (
                    (today.month, today.day)
                    < (trabajador.fecha_ingreso.month, trabajador.fecha_ingreso.day)
                )
            )
            fecha_ingreso_str = trabajador.fecha_ingreso.strftime("%Y-%m-%d")

        grado_seleccionado = (
            trabajador.grado_instruccion.id if trabajador.grado_instruccion else ""
        )
        cargo_seleccionado = trabajador.cargo.id if trabajador.cargo else ""
        funcion_seleccionada = trabajador.funciones.id if trabajador.funciones else ""

    ubicaciones_sugeridas, centros_sugeridos = _sugerencias_registro_desde_cache()
    limpiar_borrador = bool(request.session.pop("asic_limpiar_borrador_registro", False)) if request.method == "GET" else False

    context = {
        "form": form,
        "grados": grados_qs,
        "cargos": cargos_qs,
        "funciones": funciones_qs,
        "grados_cargos_json": a_json(grados_cargos),
        "funciones_validas_json": a_json(funciones_validas),
        "edad": edad,
        "anos_trabajados": anos_trabajados,
        "fecha_nac_str": fecha_nac_str,
        "fecha_ingreso_str": fecha_ingreso_str,
        "grado_seleccionado": grado_seleccionado,
        "cargo_seleccionado": str(cargo_seleccionado or ""),
        "funcion_seleccionada": str(funcion_seleccionada or ""),
        "trabajador": trabajador,
        "ubicaciones_sugeridas": ubicaciones_sugeridas,
        "centros_sugeridos": centros_sugeridos,
        "limpiar_borrador": limpiar_borrador,
    }

    return render(request, "pc/personal/registrar_trabajador.html", context)
