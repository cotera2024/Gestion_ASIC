import re

from hospital.nucleo.json_rapido import de_json
from hospital.models import Trabajador
from hospital.servicios.asistente.texto import calcular_similitud_fuzzy, normalizar_texto
from hospital.nucleo.cifrado import obtener_hashes_compatibilidad
from hospital.servicios.personal.buscador import obtener_data_buscador_universal


def _resolver_catalogo(modelo, texto, campo_nombre="nombre"):
    if not texto:
        return None
    texto_norm = normalizar_texto(texto).lower().strip()
    todos = list(modelo.objects.all())
    for obj in todos:
        val = getattr(obj, campo_nombre, "")
        if normalizar_texto(val).lower().strip() == texto_norm:
            return obj
    best_obj = None
    best_score = 0.0
    for obj in todos:
        val = getattr(obj, campo_nombre, "")
        score = calcular_similitud_fuzzy(texto_norm, val)
        if score > best_score and score >= 0.70:
            best_score = score
            best_obj = obj
    return best_obj


def _buscar_trabajador_por_identificador(identificador):
    if not identificador:
        return None
    ident = str(identificador).strip()
    if not ident:
        return None
    if ident.isdigit() and len(ident) <= 6:
        t = Trabajador.objects.filter(id=int(ident)).first()
        if t:
            return t
    cedula_digits = re.sub(r'\D', '', ident)
    if cedula_digits:
        ced_hashes = obtener_hashes_compatibilidad(cedula_digits)
        t = Trabajador.objects.filter(_cedula_hash__in=ced_hashes).first()
        if t:
            return t
    try:
        buscador_data = obtener_data_buscador_universal()
        todos = de_json(buscador_data['trabajadores_json'])
        ident_norm = normalizar_texto(ident).lower()
        for item in todos:
            nom_comp = normalizar_texto(f"{item.get('nombres','')} {item.get('apellidos','')}").lower()
            ced_item = str(item.get('cedula', '')).strip()
            if ident_norm in nom_comp or nom_comp in ident_norm or (ced_item and (ident_norm == ced_item or ced_item in ident_norm)):
                t_id = item.get('id')
                if t_id:
                    return Trabajador.objects.filter(id=t_id).first()

            tokens_query = set(ident_norm.split())
            tokens_item = set(p for p in nom_comp.split() if len(p) >= 3)
            tokens_item.discard('apeliido')
            tokens_item.discard('apellido')
            tokens_item.discard('nombre')
            if tokens_item:
                coincidentes = tokens_query.intersection(tokens_item)
                if len(coincidentes) >= min(2, len(tokens_item)):
                    t_id = item.get('id')
                    if t_id:
                        return Trabajador.objects.filter(id=t_id).first()
    except Exception:
        pass
    return None


def _obtener_url_listado_estatus(estatus):
    est = (estatus or 'activo').lower().strip()
    mapa = {
        'activo': '/trabajadores/listar/',
        'activos': '/trabajadores/listar/',
        'suspendido': '/suspendidos/',
        'suspendidos': '/suspendidos/',
        'reposo': '/trabajadores/reposos/',
        'reposos': '/trabajadores/reposos/',
        'incapacitado': '/trabajadores/incapacitados/',
        'incapacitados': '/trabajadores/incapacitados/',
        'egresado': '/egresados/',
        'egresados': '/egresados/',
        'fallecido': '/trabajadores/fallecidos/',
        'fallecidos': '/trabajadores/fallecidos/',
        'jubilado': '/trabajadores/jubilados/',
        'jubilados': '/trabajadores/jubilados/',
    }
    return mapa.get(est, '/trabajadores/listar/')
