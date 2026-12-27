import logging
import re
import unicodedata

from django.core.exceptions import ValidationError

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render

from hospital.cache.claves import CACHE_CATALOGOS_VERSION_KEY, CACHE_TRABAJADORES_VERSION_KEY
from hospital.cache.etag import construir_etag, respuesta_json_etag
from hospital.cache.versiones import obtener_version_cache
from hospital.decorators import es_admin
from hospital.nucleo.cifrado import obtener_hashes_compatibilidad
from hospital.nucleo.json_rapido import JSONDecodeError, de_json
from hospital.nucleo.reglas import entero_o_none
from hospital.models import Cargo, Carpeta, GradoInstruccion, PlanillaDinamica, RespuestaPlanilla, Trabajador
from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.servicios.planillas.respuestas import sanitizar_y_validar_datos_respuesta
from hospital.servicios.planillas.cache import obtener_todas_respuestas_cacheadas, obtener_version_planilla
from hospital.views.planillas.carpetas import servicio_carpetas_planillas


def usar_planilla(request):
    planillas = PlanillaDinamica.objects.filter(en_papelera=False).order_by("-fecha_creacion")
    seleccionada = None
    p_id = request.GET.get("planilla") or request.POST.get("planilla")
    if p_id:
        seleccionada = get_object_or_404(PlanillaDinamica, id=entero_o_none(p_id), en_papelera=False)

    if request.method == "POST" and "guardar" in request.POST and seleccionada:
        es_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
        datos_json = request.POST.get("datos_respuestas")
        if datos_json:
            try:
                raw_data = de_json(datos_json)
                datos_limpios = {}
                if isinstance(raw_data, list):
                    for campo in raw_data:
                        key = campo.get("name")
                        val = campo.get("userData") if "userData" in campo else campo.get("value")
                        if isinstance(val, list) and len(val) == 1 and campo.get("type") not in ("checkbox-group",):
                            val = val[0]
                        if not key:
                            continue
                        if key in datos_limpios:
                            if not isinstance(datos_limpios[key], list):
                                datos_limpios[key] = [datos_limpios[key]]
                            datos_limpios[key].append(val)
                        else:
                            datos_limpios[key] = val
                else:
                    datos_limpios = raw_data if isinstance(raw_data, dict) else {}

                datos_validados = sanitizar_y_validar_datos_respuesta(seleccionada, datos_limpios)

                RespuestaPlanilla.objects.create(
                    planilla=seleccionada, datos=datos_validados
                )
                if es_ajax:
                    return JsonResponse({"status": "ok", "msg": "Datos guardados correctamente."})
                messages.success(request, "Datos guardados correctamente.")
                return redirect("usar_planilla")
            except (JSONDecodeError, TypeError):
                if es_ajax:
                    return JsonResponse({"status": "error", "msg": "Formato de datos inválido."}, status=400)
                messages.error(request, "Error al procesar los datos enviados.")
            except ValueError as e:
                if es_ajax:
                    return JsonResponse({"status": "error", "msg": str(e)}, status=400)
                messages.error(request, str(e))

    return render(
        request,
        "pc/planillas/usar_planilla.html",
        {"planillas": planillas, "seleccionada": seleccionada},
    )


def obtener_campos(request, planilla_id):
    v_pl = obtener_version_planilla(planilla_id)
    etag = construir_etag("planilla-campos", planilla_id, f"v{v_pl}")

    def _producir():
        planilla = PlanillaDinamica.objects.filter(id=planilla_id).only("campos").first()
        if not planilla:
            return None
        return {"campos": planilla.campos}

    resp = respuesta_json_etag(request, etag, _producir)
    if resp is None:
        return JsonResponse({"error": "Planilla no encontrada"}, status=404)
    return resp


def obtener_campos_planilla(request, planilla_id):
    return obtener_campos(request, planilla_id)


def _normalizar_texto_busqueda(texto):
    plano = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in plano if not unicodedata.combining(c)).lower().strip()


def _limpiar_campo_trabajador(valor):
    s = str(valor or "").strip()
    return "" if s in ("-", "None", "N/A") else s


def api_trabajador_por_cedula(request):
    if request.method != "GET":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)

    q_raw = str(request.GET.get("q") or "").strip()
    ced_raw = str(request.GET.get("cedula") or "").strip()

    import hashlib
    v_trab = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    clave_consulta = hashlib.sha256(f"{q_raw}|{ced_raw}".encode("utf-8")).hexdigest()[:12]
    etag = construir_etag("trab-auto", clave_consulta, f"v{v_trab}")

    def _producir():
        if ced_raw and not q_raw:
            digitos = re.sub(r"\D+", "", ced_raw)
            if len(digitos) < 5 or len(digitos) > 10:
                return {"status": "ok", "encontrado": False, "resultados": []}

            hashes = obtener_hashes_compatibilidad(digitos)
            trab = (
                Trabajador.objects.select_related("cargo", "funciones")
                .filter(_cedula_hash__in=hashes)
                .first()
            )
            if not trab:
                return {"status": "ok", "encontrado": False, "resultados": []}

            nombre_completo = f"{(trab.nombres or '').strip()} {(trab.apellidos or '').strip()}".strip()
            payload = {
                "cedula": _limpiar_campo_trabajador(trab.cedula) or digitos,
                "nombre_completo": nombre_completo,
                "cargo": _limpiar_campo_trabajador(trab.cargo.nombre if trab.cargo else ""),
                "ubicacion": _limpiar_campo_trabajador(trab.ubicacion_fisica),
                "telefono": _limpiar_campo_trabajador(trab.telefono),
                "correo": _limpiar_campo_trabajador(trab.correo),
                "estatus": _limpiar_campo_trabajador(trab.estatus),
            }
            return {
                "status": "ok",
                "encontrado": True,
                "trabajador": payload,
                "resultados": [payload],
            }

        consulta = _normalizar_texto_busqueda(q_raw or ced_raw)
        if len(consulta) < 2:
            return {"status": "ok", "encontrado": False, "resultados": []}

        tokens = [t for t in re.split(r"\s+", consulta) if t]
        digitos_q = re.sub(r"\D+", "", consulta)

        try:
            base = obtener_data_buscador_universal()
            trabajadores = de_json(base.get("trabajadores_json") or "[]")
        except Exception:
            logging.getLogger(__name__).exception("Error leyendo caché del buscador universal para autocompletado")
            trabajadores = []

        coincidencias = []
        for item in trabajadores:
            nombres = _limpiar_campo_trabajador(item.get("nombres"))
            apellidos = _limpiar_campo_trabajador(item.get("apellidos"))
            nombre_completo = f"{nombres} {apellidos}".strip()
            cedula = _limpiar_campo_trabajador(item.get("cedula"))
            ced_digitos = re.sub(r"\D+", "", cedula)

            nombre_norm = _normalizar_texto_busqueda(nombre_completo)
            campo_busqueda = f"{nombre_norm} {ced_digitos}"

            if not all(tok in campo_busqueda for tok in tokens):
                continue

            if digitos_q and ced_digitos == digitos_q:
                prioridad = 0
            elif digitos_q and ced_digitos.startswith(digitos_q):
                prioridad = 1
            elif nombre_norm.startswith(consulta):
                prioridad = 2
            else:
                prioridad = 3

            coincidencias.append(
                (
                    prioridad,
                    nombre_norm,
                    {
                        "cedula": cedula,
                        "nombre_completo": nombre_completo,
                        "cargo": _limpiar_campo_trabajador(item.get("cargo_nombre")),
                        "ubicacion": _limpiar_campo_trabajador(item.get("ubicacion_fisica")),
                        "telefono": _limpiar_campo_trabajador(item.get("telefono")),
                        "correo": _limpiar_campo_trabajador(item.get("correo")),
                        "estatus": _limpiar_campo_trabajador(item.get("estatus")),
                    },
                )
            )

        coincidencias.sort(key=lambda x: (x[0], x[1]))
        resultados = [x[2] for x in coincidencias[:8]]
        return {
            "status": "ok",
            "encontrado": bool(resultados),
            "trabajador": resultados[0] if len(resultados) == 1 else None,
            "resultados": resultados,
        }

    return respuesta_json_etag(request, etag, _producir)


def api_catalogos_asic(request):
    if request.method != "GET":
        return JsonResponse({"status": "error", "msg": "Método no permitido"}, status=405)

    v_trab = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    v_cat = obtener_version_cache(CACHE_CATALOGOS_VERSION_KEY)
    etag = construir_etag("planilla-cats", f"t{v_trab}", f"c{v_cat}")

    def _producir():
        cargos = set()
        ubicaciones = set()
        dependencias = set()
        grados = set()
        tipos_personal = set()
        estatus_set = set()

        try:
            base = obtener_data_buscador_universal()
            for c in base.get("cargos") or []:
                val = _limpiar_campo_trabajador(c)
                if val:
                    cargos.add(val)
            for d in base.get("dependencias") or []:
                val = _limpiar_campo_trabajador(d)
                if val:
                    dependencias.add(val)
            for g in base.get("grados") or []:
                val = _limpiar_campo_trabajador(g)
                if val:
                    grados.add(val)
            for tp in base.get("tipos") or []:
                val = _limpiar_campo_trabajador(tp)
                if val:
                    tipos_personal.add(val)
            for e in base.get("estatus") or []:
                val = _limpiar_campo_trabajador(e)
                if val:
                    estatus_set.add(val)

            trabajadores = de_json(base.get("trabajadores_json") or "[]")
            for item in trabajadores:
                ub = _limpiar_campo_trabajador(item.get("ubicacion_fisica"))
                if ub:
                    ubicaciones.add(ub)
        except Exception:
            logging.getLogger(__name__).exception("Error leyendo caché de catálogos para planillas")

        for nombre in Cargo.objects.values_list("nombre", flat=True):
            val = _limpiar_campo_trabajador(nombre)
            if val:
                cargos.add(val)
        for nombre in GradoInstruccion.objects.values_list("nombre", flat=True):
            val = _limpiar_campo_trabajador(nombre)
            if val:
                grados.add(val)

        if not estatus_set:
            estatus_set.update(["activo", "reposo", "suspendido", "egresado", "incapacitado"])

        return {
            "status": "ok",
            "catalogos": {
                "cargos": sorted(cargos, key=lambda x: x.lower()),
                "ubicaciones": sorted(ubicaciones, key=lambda x: x.lower()),
                "dependencias": sorted(dependencias, key=lambda x: x.lower()),
                "grados": sorted(grados, key=lambda x: x.lower()),
                "tipos_personal": sorted(tipos_personal, key=lambda x: x.lower()),
                "estatus": sorted(estatus_set, key=lambda x: x.lower()),
            },
        }

    return respuesta_json_etag(request, etag, _producir, publico=True)


def planillas_completas(request):
    if (
        request.method == "POST"
        and request.headers.get("x-requested-with") == "XMLHttpRequest"
    ):
        accion = request.POST.get("accion")
        planilla_id = request.POST.get("planilla_id")

        if (
            accion in ["guardar", "editar_respuesta", "obtener_respuestas"]
            and not planilla_id
        ):
            return JsonResponse({"status": "error", "msg": "Falta ID"}, status=400)

        planilla = get_object_or_404(PlanillaDinamica, id=entero_o_none(planilla_id))

        if accion == "guardar" or accion == "editar_respuesta":
            if not es_admin(request.user):
                return JsonResponse({"status": "error", "msg": "No autorizado para modificar registros."}, status=403)
            try:
                raw_datos = request.POST.get("datos")
                if not raw_datos:
                    return JsonResponse({"status": "error", "msg": "No se recibieron datos para guardar."}, status=400)
                try:
                    datos = de_json(raw_datos)
                except (JSONDecodeError, TypeError, ValueError):
                    return JsonResponse({"status": "error", "msg": "Formato JSON de datos inválido o corrupto."}, status=400)

                resp_id = entero_o_none(request.POST.get("respuesta_id")) if accion == "editar_respuesta" else None
                if accion == "editar_respuesta" and not resp_id:
                    return JsonResponse({"status": "error", "msg": "Falta el ID de la respuesta a editar."}, status=400)

                datos_validados = sanitizar_y_validar_datos_respuesta(
                    planilla, datos, respuesta_id_excluir=resp_id
                )

                if accion == "guardar":
                    RespuestaPlanilla.objects.create(planilla=planilla, datos=datos_validados)
                elif accion == "editar_respuesta":
                    r = RespuestaPlanilla.objects.filter(id=resp_id, planilla=planilla).first()
                    if not r:
                        return JsonResponse({"status": "error", "msg": "Respuesta no encontrada."}, status=404)
                    r.datos = datos_validados
                    r.save()
                return JsonResponse({"status": "ok"})
            except (ValueError, ValidationError) as e:
                msg = e.messages[0] if isinstance(e, ValidationError) and e.messages else str(e)
                return JsonResponse({"status": "error", "msg": msg}, status=400)
            except Exception:
                logging.getLogger(__name__).exception("Error inesperado en usar_planilla")
                return JsonResponse({"status": "error", "msg": "No se pudo guardar la respuesta."}, status=500)

        if accion == "obtener_respuestas":
            limite_raw = request.POST.get("limite")
            offset_raw = request.POST.get("offset")
            limite = int(limite_raw) if (limite_raw and limite_raw.isdigit()) else 5000
            offset = int(offset_raw) if (offset_raw and offset_raw.isdigit()) else 0
            limite = min(max(limite, 1), 10000)

            respuestas = obtener_todas_respuestas_cacheadas(planilla.id)
            total = len(respuestas)
            respuestas_paginadas = respuestas[offset : offset + limite]
            return JsonResponse(
                {
                    "status": "ok",
                    "respuestas": respuestas_paginadas,
                    "total": total,
                    "campos": planilla.campos,
                    "nombre_planilla": planilla.nombre,
                }
            )

    planillas = PlanillaDinamica.objects.filter(en_papelera=False).select_related("carpeta").defer("campos").order_by("-fecha_creacion")
    carpetas = Carpeta.objects.filter(en_papelera=False).order_by("-fecha_creacion")
    papelera_planillas = PlanillaDinamica.objects.filter(en_papelera=True).select_related("carpeta").defer("campos")
    papelera_carpetas = Carpeta.objects.filter(en_papelera=True)

    return render(
        request,
        "pc/planillas/biblioteca_planillas.html",
        {
            "planillas": planillas,
            "carpetas": carpetas,
            "papelera_planillas": papelera_planillas,
            "papelera_carpetas": papelera_carpetas,
            "gestor_estado_inicial": servicio_carpetas_planillas.construir_estado(),
        },
    )
