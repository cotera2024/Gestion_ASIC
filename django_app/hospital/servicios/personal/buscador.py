from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import (
    CACHE_KEY_BUSCADOR,
    CACHE_KEY_BUSCADOR_MOVIL,
    CACHE_LISTADO_TIMEOUT,
    CACHE_TRABAJADORES_VERSION_KEY,
)
from hospital.cache.versiones import obtener_version_cache
from hospital.nucleo.json_rapido import a_json, de_json
from hospital.servicios.personal.listados import ESTATUS_LIST, obtener_trabajadores_por_estatus


def obtener_data_buscador_universal(forzar_recarga=False):
    if not forzar_recarga:
        data = leer_cifrado(CACHE_KEY_BUSCADOR)
        if data:
            return data

    version_inicial = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    data_list_completa = []
    for estatus in ESTATUS_LIST:
        json_str = obtener_trabajadores_por_estatus(estatus, "id")
        if json_str:
            try:
                data_list_completa.extend(de_json(json_str))
            except Exception:
                continue

    s_cargos, s_funciones, s_dependencias = set(), set(), set()
    s_estatus, s_grados, s_tipos = set(), set(), set()
    valores_invalidos = {"", "-", None}

    for t in data_list_completa:
        c = t.get("cargo_nombre")
        f = t.get("funciones_descripcion")
        d = t.get("dependencia")
        e = t.get("estatus")
        g = t.get("grado_instruccion_nombre")
        tp = t.get("tipo_personal")

        if c and c not in valores_invalidos:
            s_cargos.add(c)
        if f and f not in valores_invalidos:
            s_funciones.add(f)
        if d and d not in valores_invalidos:
            s_dependencias.add(d)
        if e and e not in valores_invalidos:
            s_estatus.add(e)
        if g and g not in valores_invalidos:
            s_grados.add(g)
        if tp and tp not in valores_invalidos:
            s_tipos.add(tp)

    contexto_buscador = {
        "trabajadores_json": a_json(data_list_completa),
        "cargos": sorted(list(s_cargos)),
        "funciones": sorted(list(s_funciones)),
        "estatus": sorted(list(s_estatus)),
        "dependencias": sorted(list(s_dependencias)),
        "grados": sorted(list(s_grados)),
        "tipos": sorted(list(s_tipos)),
    }

    if obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY) == version_inicial:
        guardar_cifrado(CACHE_KEY_BUSCADOR, contexto_buscador, timeout=CACHE_LISTADO_TIMEOUT)
    return contexto_buscador


CAMPOS_BUSCADOR_MOVIL = (
    "id",
    "cedula",
    "codigo",
    "nombres",
    "apellidos",
    "cargo_nombre",
    "funciones_descripcion",
    "dependencia",
    "grado_instruccion_nombre",
    "tipo_personal",
    "estatus",
    "ubicacion_fisica",
    "perfil_completo",
    "porcentaje_datos",
    "fecha_egreso_str",
    "motivo_egreso",
)


def obtener_data_buscador_movil(forzar_recarga=False):
    if not forzar_recarga:
        data = leer_cifrado(CACHE_KEY_BUSCADOR_MOVIL)
        if data:
            return data

    version_inicial = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    base = obtener_data_buscador_universal(forzar_recarga=forzar_recarga)
    todos = de_json(base.get("trabajadores_json") or "[]")
    ligeros = [{c: t.get(c) for c in CAMPOS_BUSCADOR_MOVIL} for t in todos]
    contexto_movil = {
        **base,
        "trabajadores_json": a_json(ligeros),
    }
    if obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY) == version_inicial:
        guardar_cifrado(CACHE_KEY_BUSCADOR_MOVIL, contexto_movil, timeout=CACHE_LISTADO_TIMEOUT)
    return contexto_movil
