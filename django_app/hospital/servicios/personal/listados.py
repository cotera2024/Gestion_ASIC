import threading

from django.core.cache import cache

from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import CACHE_IA_VERSION_KEY, CACHE_KEYS_REPORTES_ALL, CACHE_LISTADO_TIMEOUT, CACHE_PREFIX, CACHE_TRABAJADORES_VERSION_KEY
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.models import Trabajador
from hospital.nucleo.bitacora_archivo import registrar_log
from hospital.nucleo.cifrado import decrypt_value
from hospital.nucleo.json_rapido import a_json, de_json


ORDENAR_LIST = ["id"]
ESTATUS_LIST = ["activo", "egresado", "fallecido", "jubilado", "reposo", "incapacitado", "suspendido"]


# el json se divide en dos uno ligero pq la gran mayoria de veces los supervisores solo ven la lista normal y cuando trabajan con un trabajador en especifico se pide el json completo
def generar_key_trabajadores(estatus, ordenar_por):
    version = obtener_version_cache(f"{CACHE_TRABAJADORES_VERSION_KEY}_{estatus}")
    return f"{CACHE_PREFIX}_trabajadores_v{version}_{estatus}_{ordenar_por}"


def generar_key_trabajadores_ligero(estatus, ordenar_por):
    version = obtener_version_cache(f"{CACHE_TRABAJADORES_VERSION_KEY}_{estatus}")
    return f"{CACHE_PREFIX}_trabajadores_ligero_v{version}_{estatus}_{ordenar_por}"


def invalidar_listados_trabajadores(estatuses=None):
    afectados = [est for est in (estatuses or ESTATUS_LIST) if est]
    claves = [generar_key_trabajadores(est, orden) for est in afectados for orden in ORDENAR_LIST]
    claves += [generar_key_trabajadores_ligero(est, orden) for est in afectados for orden in ORDENAR_LIST]
    cache.delete_many(claves + CACHE_KEYS_REPORTES_ALL)
    for est in afectados:
        incrementar_version_cache(f"{CACHE_TRABAJADORES_VERSION_KEY}_{est}")
    incrementar_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    incrementar_version_cache(CACHE_IA_VERSION_KEY)


def invalidar_todos_los_listados():
    invalidar_listados_trabajadores()
    registrar_log("PURGA SELECTIVA: Listados y reportes liquidados.")


def invalidar_cache_trabajadores_afectados(trabajadores_modificados):
    if not trabajadores_modificados:
        return
    invalidar_listados_trabajadores()


CAMPOS_LISTADO = (
    'id',
    '_nombres_encrypted', '_apellidos_encrypted', 'sexo', '_cedula_encrypted',
    'fecha_nacimiento', 'fecha_egreso', '_motivo_egreso_encrypted',
    '_serial_carnet_encrypted', '_codigo_carnet_encrypted', 'edad', 'codigo',
    'fecha_ingreso', 'años_servicio', 'estatus',
    'ubicacion_fisica', 'dependencia', '_direccion_encrypted',
    'perfil_completo', 'porcentaje_datos', 'campos_faltantes',
    '_telefono_encrypted', '_correo_encrypted', 'centro_votacion', 'tipo_personal',
    'grado_instruccion__nombre',
    'cargo__nombre', 'cargo__sueldo', 'cargo__grado__nombre',
    'funciones__descripcion', 'funciones__cargo__nombre', 'funciones__cargo__grado__nombre'
)


def _filas_listado(datos_crudos):
    agrupado = {}
    SEXO_MAP = {'M': 'Masculino', 'F': 'Femenino'}

    for fila in datos_crudos:
        t_id = fila['id']
        if t_id not in agrupado:
            fecha_nac = fila.get('fecha_nacimiento')
            fecha_egr = fila.get('fecha_egreso')
            fecha_ing = fila.get('fecha_ingreso')
            agrupado[t_id] = {
                "id": t_id,
                "nombres": decrypt_value(fila.get('_nombres_encrypted')) or '',
                "apellidos": decrypt_value(fila.get('_apellidos_encrypted')) or '',
                "sexo": fila.get('sexo', ''),
                "sexo_display": SEXO_MAP.get(fila.get('sexo'), fila.get('sexo', '-')),
                "cedula": decrypt_value(fila.get('_cedula_encrypted')) or '',
                "fecha_nacimiento_str": fecha_nac.strftime("%d/%m/%Y") if fecha_nac else "-",
                "fecha_egreso_str": fecha_egr.strftime("%d/%m/%Y") if fecha_egr else "-",
                "motivo_egreso": decrypt_value(fila.get('_motivo_egreso_encrypted')) or "-",
                "serial_carnet": decrypt_value(fila.get('_serial_carnet_encrypted')) or "-",
                "codigo_carnet": decrypt_value(fila.get('_codigo_carnet_encrypted')) or "-",
                "edad": fila.get('edad', 0),
                "codigo": fila.get('codigo', ''),
                "fecha_ingreso_str": fecha_ing.strftime("%d/%m/%Y") if fecha_ing else "-",
                "años_servicio": fila.get('años_servicio', 0),
                "estatus": fila.get('estatus', ''),
                "ubicacion_fisica": fila.get('ubicacion_fisica', ''),
                "dependencia": fila.get('dependencia', ''),
                "direccion": decrypt_value(fila.get('_direccion_encrypted')) or '',
                "telefono": decrypt_value(fila.get('_telefono_encrypted')) or '',
                "correo": decrypt_value(fila.get('_correo_encrypted')) or '',
                "centro_votacion": fila.get('centro_votacion', ''),
                "tipo_personal": fila.get('tipo_personal', ''),
                "grado_instruccion_nombre": fila.get('grado_instruccion__nombre') or "-",
                "cargo_sueldo": float(fila['cargo__sueldo']) if fila.get('cargo__sueldo') is not None else None,
                "perfil_completo": bool(fila.get('perfil_completo', False)),
                "porcentaje_datos": fila.get('porcentaje_datos', 0),
                "campos_faltantes": fila.get('campos_faltantes') or [],
                "_cargos": set(),
                "_cargo_grados": set(),
                "_funciones": set(),
                "_func_cargos": set(),
                "_func_cargo_grados": set(),
            }
        if fila.get('cargo__nombre'):
            agrupado[t_id]["_cargos"].add(fila['cargo__nombre'])
        if fila.get('cargo__grado__nombre'):
            agrupado[t_id]["_cargo_grados"].add(fila['cargo__grado__nombre'])
        if fila.get('funciones__descripcion'):
            agrupado[t_id]["_funciones"].add(fila['funciones__descripcion'])
        if fila.get('funciones__cargo__nombre'):
            agrupado[t_id]["_func_cargos"].add(fila['funciones__cargo__nombre'])
        if fila.get('funciones__cargo__grado__nombre'):
            agrupado[t_id]["_func_cargo_grados"].add(fila['funciones__cargo__grado__nombre'])

    lista_temporal = []
    for t_id, data in agrupado.items():
        data["cargo_nombre"] = ", ".join(filter(None, data["_cargos"])) or "-"
        data["cargo_grado_nombre"] = ", ".join(filter(None, data["_cargo_grados"])) or "-"
        data["funciones_descripcion"] = ", ".join(filter(None, data["_funciones"])) or "-"
        data["funciones_cargo_nombre"] = ", ".join(filter(None, data["_func_cargos"])) or "-"
        data["funciones_cargo_grado"] = ", ".join(filter(None, data["_func_cargo_grados"])) or "-"
        del data["_cargos"], data["_cargo_grados"], data["_funciones"], data["_func_cargos"], data["_func_cargo_grados"]
        lista_temporal.append(data)
    return lista_temporal


_candado_listados = threading.Lock()


def actualizar_trabajador_en_listados(trabajador_id, estatus, estatus_previo=None):
    nuevas = _filas_listado(Trabajador.objects.filter(pk=trabajador_id).values(*CAMPOS_LISTADO))
    nueva = nuevas[0] if nuevas else None
    afectados = {e for e in (estatus, estatus_previo) if e}
    with _candado_listados:
        vigentes = {}
        for est in afectados:
            contenido = leer_cifrado(generar_key_trabajadores(est, "id"))
            if contenido:
                vigentes[est] = de_json(contenido)
        invalidar_listados_trabajadores(afectados)
        for est, lista in vigentes.items():
            lista = [t for t in lista if t["id"] != trabajador_id]
            if nueva and nueva["estatus"] == est:
                lista.append(nueva)
                lista.sort(key=lambda t: t["id"])
            if len(lista) == Trabajador.objects.filter(estatus=est).count():
                guardar_cifrado(generar_key_trabajadores(est, "id"), a_json(lista), timeout=CACHE_LISTADO_TIMEOUT)


def obtener_trabajadores_por_estatus(estatus, ordenar_por="id"):
    cache_key = generar_key_trabajadores(estatus, ordenar_por)

    json_data = leer_cifrado(cache_key)

    if json_data is None:
        datos_crudos = Trabajador.objects.filter(estatus=estatus).values(*CAMPOS_LISTADO).order_by(ordenar_por)
        lista_temporal = _filas_listado(datos_crudos)

        json_data = a_json(lista_temporal)
        guardar_cifrado(cache_key, json_data, timeout=CACHE_LISTADO_TIMEOUT)

    return json_data


CAMPOS_LISTADO_LIGERO = (
    "id",
    "cedula",
    "nombres",
    "apellidos",
    "cargo_nombre",
    "estatus",
    "dependencia",
    "ubicacion_fisica",
    "perfil_completo",
    "porcentaje_datos",
    "campos_faltantes",
)

CAMPOS_LISTADO_LIGERO_NO_ACTIVO = CAMPOS_LISTADO_LIGERO + (
    "fecha_egreso_str",
    "motivo_egreso",
)


def obtener_trabajadores_ligeros_por_estatus(estatus, ordenar_por="id"):
    cache_key = generar_key_trabajadores_ligero(estatus, ordenar_por)
    json_ligero = leer_cifrado(cache_key)
    if json_ligero is None:
        lista_completa = de_json(obtener_trabajadores_por_estatus(estatus, ordenar_por))
        campos = CAMPOS_LISTADO_LIGERO if estatus == "activo" else CAMPOS_LISTADO_LIGERO_NO_ACTIVO
        lista_ligera = [{c: fila.get(c) for c in campos} for fila in lista_completa]
        json_ligero = a_json(lista_ligera)
        guardar_cifrado(cache_key, json_ligero, timeout=CACHE_LISTADO_TIMEOUT)
    return json_ligero


def obtener_detalle_trabajador(trabajador_id):
    filas = _filas_listado(Trabajador.objects.filter(pk=trabajador_id).values(*CAMPOS_LISTADO))
    return filas[0] if filas else None


CAMPOS_CONTACTO = (
    "id", "nombres", "apellidos", "cedula", "tipo_personal", "dependencia", "ubicacion_fisica",
    "telefono", "correo", "cargo_nombre",
)


def obtener_contactos():
    contactos = [
        {campo: fila.get(campo) for campo in CAMPOS_CONTACTO}
        for estatus in ESTATUS_LIST
        for fila in de_json(obtener_trabajadores_por_estatus(estatus))
    ]
    contactos.sort(key=lambda c: (c["apellidos"].lower(), c["nombres"].lower()))
    return contactos


def precargar_cache_trabajadores():
    for estatus in ESTATUS_LIST:
        for ordenar_por in ORDENAR_LIST:
            obtener_trabajadores_por_estatus(estatus, ordenar_por)
