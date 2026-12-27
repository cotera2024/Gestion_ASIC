from django.contrib import messages
from django.core.cache import cache
from django.http import JsonResponse
from django.template.response import TemplateResponse as render

from hospital.cache.claves import CACHE_TRABAJADORES_VERSION_KEY
from hospital.cache.etag import construir_etag, respuesta_json_etag
from hospital.cache.versiones import obtener_version_cache
from hospital.models import Cargo, Funciones, GradoInstruccion
from hospital.servicios.personal.listados import (
    ESTATUS_LIST,
    obtener_detalle_trabajador,
    obtener_trabajadores_ligeros_por_estatus,
    obtener_trabajadores_por_estatus,
)

CACHE_KEY_CATALOGOS_VACIOS = "asic_catalogos_vacios_v1"


# se cachea esto pq si no cada vez q abren el listado hace 3 consultas a la bd solo pa ver si hay cargos o grados creados
def _catalogos_estan_vacios():
    valor = cache.get(CACHE_KEY_CATALOGOS_VACIOS)
    if valor is None:
        valor = not (
            GradoInstruccion.objects.exists()
            and Cargo.objects.exists()
            and Funciones.objects.exists()
        )
        cache.set(CACHE_KEY_CATALOGOS_VACIOS, valor, timeout=3600)
    return valor


def _purgar_mensajes_descontextualizados(request):
    storage = messages.get_messages(request)
    validos = []
    palabras_prohibidas = ["contraseña", "usuario o contraseña", "bloqueo temporal", "intentos fallidos", "intento(s)"]
    for m in storage:
        txt = str(m.message).lower()
        if not any(p in txt for p in palabras_prohibidas):
            validos.append(m)
    for v in validos:
        messages.add_message(request, v.level, v.message, extra_tags=v.tags)


def _render_listado(request, estatus, plantilla, ligero=True, purgar_mensajes=False, extra_context=None):
    if purgar_mensajes:
        _purgar_mensajes_descontextualizados(request)
    proveedor = obtener_trabajadores_ligeros_por_estatus if ligero else obtener_trabajadores_por_estatus
    contexto = {"trabajadores_json": proveedor(estatus, "id")}
    if extra_context:
        contexto.update(extra_context)
    return render(request, plantilla, contexto)


def listar_trabajadores(request):
    return _render_listado(
        request,
        "activo",
        "pc/personal/listar_trabajadores.html",
        ligero=True,
        purgar_mensajes=True,
        extra_context={"mostrar_modal": _catalogos_estan_vacios()},
    )


def listar_egresados(request):
    return _render_listado(request, "egresado", "pc/personal/listar_egresados.html", ligero=True, purgar_mensajes=True)


def trabajadores_fallecidos(request):
    return _render_listado(request, "fallecido", "pc/personal/listar_fallecidos.html", ligero=True)


def trabajadores_jubilados(request):
    return _render_listado(request, "jubilado", "pc/personal/listar_jubilados.html", ligero=True)


def trabajadores_reposos(request):
    return _render_listado(request, "reposo", "pc/personal/listar_reposos.html", ligero=True)


def trabajadores_incapacitados(request):
    return _render_listado(request, "incapacitado", "pc/personal/listar_incapacitados.html", ligero=True)


def listar_suspendidos(request):
    return _render_listado(request, "suspendido", "pc/personal/listar_suspendidos.html", ligero=True)


def trabajadores_fullscreen(request):
    return _render_listado(request, "activo", "pc/personal/pantalla_completa/activos.html", ligero=False)


def trabajadores_egresados_fullscreen(request):
    return _render_listado(request, "egresado", "pc/personal/pantalla_completa/egresados.html", ligero=False)


def trabajadores_reposos_fullscreen(request):
    return _render_listado(request, "reposo", "pc/personal/pantalla_completa/reposos.html", ligero=False)


def fallecidos_fullscreen(request):
    return _render_listado(request, "fallecido", "pc/personal/pantalla_completa/fallecidos.html", ligero=False)


def jubilados_fullscreen(request):
    return _render_listado(request, "jubilado", "pc/personal/pantalla_completa/jubilados.html", ligero=False)


def trabajadores_incapacitados_fullscreen(request):
    return _render_listado(request, "incapacitado", "pc/personal/pantalla_completa/incapacitados.html", ligero=False)


def suspendidos_fullscreen(request):
    return _render_listado(request, "suspendido", "pc/personal/pantalla_completa/suspendidos.html", ligero=False)


def api_detalle_trabajador(request, trabajador_id):
    v_trab = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    etag = construir_etag("trab-det", trabajador_id, f"v{v_trab}")
    resp = respuesta_json_etag(request, etag, lambda: obtener_detalle_trabajador(trabajador_id))
    if resp is None:
        return JsonResponse({"error": "Trabajador no encontrado"}, status=404)
    return resp


def api_listado_completo_estatus(request, estatus):
    estatus_limpio = str(estatus or "").strip().lower()
    if estatus_limpio not in ESTATUS_LIST:
        return JsonResponse({"error": "Estatus no válido"}, status=400)
    v_est = obtener_version_cache(f"{CACHE_TRABAJADORES_VERSION_KEY}_{estatus_limpio}")
    etag = construir_etag("trab-list", estatus_limpio, f"v{v_est}")
    return respuesta_json_etag(
        request,
        etag,
        lambda: obtener_trabajadores_por_estatus(estatus_limpio, "id"),
    )
