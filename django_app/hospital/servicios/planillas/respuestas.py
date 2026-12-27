from datetime import date
import re

from django.utils.text import slugify

from hospital.models import RespuestaPlanilla

MAX_CAMPOS_PLANILLA = 100
_TIPOS_CAMPO_PERMITIDOS = {
    "text", "textarea", "number", "date", "select",
    "checkbox-group", "radio-group", "header", "paragraph",
}
_RE_CEDULA_VE = re.compile(r"^(?:[VE]-?)?\d{6,9}$", re.IGNORECASE)
_RE_TELEFONO_VE = re.compile(r"^(?:\+?58|0)?(?:412|414|416|424|426|2\d{2})\d{7}$")
_RE_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


_CATALOGOS_ASIC_PERMITIDOS = {
    "manual", "cargos", "ubicaciones", "dependencias",
    "grados", "tipos_personal", "estatus",
}
_COND_OPERADORES_PERMITIDOS = {"igual", "distinto", "contiene", "no_vacio"}
_FECHA_RESTRICCIONES_PERMITIDAS = {"ninguna", "no_futuras", "no_pasadas"}


def _es_booleano_activo(valor):
    return valor in [True, "true", "True", 1, "1", "on"]


def _campo_visible_segun_condicion(config, raw_data):
    cond_campo = str(config.get("cond_campo") or "").strip()
    if not cond_campo:
        return True

    operador = str(config.get("cond_operador") or "igual").strip().lower()
    esperado = str(config.get("cond_valor") or "").strip().lower()
    valor_origen = raw_data.get(cond_campo)

    if isinstance(valor_origen, list):
        valores_norm = [str(x or "").strip().lower() for x in valor_origen if str(x or "").strip()]
        tiene_valor = len(valores_norm) > 0
        if operador == "no_vacio":
            return tiene_valor
        if operador == "igual":
            return esperado in valores_norm
        if operador == "distinto":
            return tiene_valor and esperado not in valores_norm
        if operador == "contiene":
            return any(esperado in x for x in valores_norm) if esperado else tiene_valor
        return True

    val_str = str(valor_origen or "").strip().lower()
    if operador == "no_vacio":
        return bool(val_str)
    if operador == "igual":
        return val_str == esperado
    if operador == "distinto":
        return bool(val_str) and val_str != esperado
    if operador == "contiene":
        return (esperado in val_str) if esperado else bool(val_str)
    return True


def _normalizar_para_unicidad(valor, formato, trabajador_auto):
    s = str(valor or "").strip()
    if not s:
        return ""
    if formato == "cedula" or trabajador_auto == "buscar_cedula":
        return re.sub(r"\D+", "", s)
    if formato == "telefono":
        return re.sub(r"\D+", "", s)
    return s.lower()


def _validar_formato_texto(valor, formato, label):
    s = str(valor or "").strip()
    if not s or not formato or formato == "libre":
        return
    if formato == "cedula":
        limpio = re.sub(r"[\s.]+", "", s)
        if not _RE_CEDULA_VE.match(limpio):
            raise ValueError(f"El campo '{label}' debe ser una cédula válida (ej: V-28123456 o 28123456).")
    elif formato == "telefono":
        limpio = re.sub(r"[\s\-()]+", "", s)
        if not _RE_TELEFONO_VE.match(limpio):
            raise ValueError(f"El campo '{label}' debe ser un teléfono venezolano válido (ej: 0412-1234567).")
    elif formato == "correo":
        if len(s) > 254 or not _RE_CORREO.match(s):
            raise ValueError(f"El campo '{label}' debe ser un correo electrónico válido.")


def validar_esquema_campos(campos):
    if not isinstance(campos, list) or len(campos) == 0:
        raise ValueError("La planilla debe incluir al menos un campo en su diseño.")
    if len(campos) > MAX_CAMPOS_PLANILLA:
        raise ValueError(f"La planilla no puede superar el máximo de {MAX_CAMPOS_PLANILLA} campos.")

    variables_vistas = {}
    nombres_usados = set()
    campos_limpios = []

    for idx, campo in enumerate(campos, start=1):
        if not isinstance(campo, dict):
            raise ValueError(f"El campo #{idx} tiene un formato inválido.")

        tipo = str(campo.get("type") or "").strip()
        if tipo not in _TIPOS_CAMPO_PERMITIDOS:
            raise ValueError(f"Tipo de campo no permitido en el elemento #{idx}: '{tipo}'.")

        copia = dict(campo)

        if tipo not in ("header", "paragraph"):
            raw_name = str(copia.get("name") or "").strip()
            if not raw_name:
                base = slugify(str(copia.get("label") or f"campo_{idx}")).replace("-", "_") or f"campo_{idx}"
                raw_name = base
            candidato = raw_name
            suf = 2
            while candidato in nombres_usados:
                candidato = f"{raw_name}_{suf}"
                suf += 1
            nombres_usados.add(candidato)
            copia["name"] = candidato

        excel_id = str(copia.get("excel_id") or "").strip()
        if excel_id:
            clave_var = excel_id.lower()
            if clave_var in variables_vistas:
                raise ValueError(f"La variable '{excel_id}' está duplicada. Cada variable debe tener un nombre único.")
            variables_vistas[clave_var] = idx
            copia["excel_id"] = excel_id

        if tipo == "number" and copia.get("math_accion") == "calcular":
            op = str(copia.get("math_operacion") or "suma").strip().lower()
            var_a = str(copia.get("math_var_a") or "").strip().lower()
            var_b = str(copia.get("math_var_b") or "").strip().lower()
            vars_multi = [
                v.strip().lower()
                for v in str(copia.get("math_vars_multi") or "").split(",")
                if v.strip()
            ]
            if excel_id:
                clave_propia = excel_id.lower()
                if op in ("suma_lista", "promedio_lista") and clave_propia in vars_multi:
                    raise ValueError(f"La variable calculada '{excel_id}' no puede referenciarse a sí misma.")
                if op not in ("suma_lista", "promedio_lista") and clave_propia in (var_a, var_b):
                    raise ValueError(f"La variable calculada '{excel_id}' no puede referenciarse a sí misma.")
            copia.pop("min", None)
            copia.pop("max", None)

        if tipo == "number":
            unidad = str(copia.get("unidad_texto") or "").strip()[:15]
            copia["unidad_texto"] = unidad
            pos = str(copia.get("unidad_posicion") or "sufijo").strip().lower()
            copia["unidad_posicion"] = pos if pos in ("prefijo", "sufijo") else "sufijo"

        if tipo == "select":
            cat = str(copia.get("catalogo_asic") or "manual").strip().lower()
            copia["catalogo_asic"] = cat if cat in _CATALOGOS_ASIC_PERMITIDOS else "manual"

        if tipo == "date":
            restr = str(copia.get("fecha_restriccion") or "ninguna").strip().lower()
            copia["fecha_restriccion"] = restr if restr in _FECHA_RESTRICCIONES_PERMITIDAS else "ninguna"
            if copia.get("date_accion") != "edad":
                copia.pop("min", None)
                copia.pop("max", None)

        cond_campo = str(copia.get("cond_campo") or "").strip()
        if cond_campo and cond_campo == copia.get("name"):
            raise ValueError(f"El campo '{copia.get('label') or cond_campo}' no puede depender de sí mismo.")
        if cond_campo:
            op_cond = str(copia.get("cond_operador") or "igual").strip().lower()
            copia["cond_operador"] = op_cond if op_cond in _COND_OPERADORES_PERMITIDOS else "igual"
            copia["cond_valor"] = str(copia.get("cond_valor") or "").strip()[:200]
        else:
            copia["cond_campo"] = ""

        campos_limpios.append(copia)

    return campos_limpios


def sanitizar_y_validar_datos_respuesta(planilla, raw_data, respuesta_id_excluir=None):
    if not isinstance(raw_data, dict):
        return {}

    campos_config = {}
    if isinstance(planilla.campos, list):
        for c in planilla.campos:
            if isinstance(c, dict) and c.get("name"):
                campos_config[str(c["name"]).strip()] = c

    campos_permitidos = set(campos_config.keys())

    visibilidad = {
        nombre_campo: _campo_visible_segun_condicion(config, raw_data)
        for nombre_campo, config in campos_config.items()
    }

    for nombre_campo, config in campos_config.items():
        if not visibilidad.get(nombre_campo, True):
            continue
        es_requerido = _es_booleano_activo(config.get("required"))
        label = config.get("label") or nombre_campo
        val = raw_data.get(nombre_campo)

        if es_requerido:
            if val is None or (isinstance(val, str) and not val.strip()) or (isinstance(val, list) and not val):
                raise ValueError(f"El campo '{label}' es obligatorio.")

    datos_filtrados = {}
    for k, v in raw_data.items():
        k_str = str(k).strip()
        if not k_str:
            continue
        if campos_permitidos and k_str not in campos_permitidos:
            continue
        if k_str in visibilidad and not visibilidad[k_str]:
            datos_filtrados[k_str] = ""
            continue

        config = campos_config.get(k_str, {})
        label = config.get("label") or k_str
        tipo = config.get("type", "text")
        val_min = config.get("min")
        val_max = config.get("max")

        if tipo == "text" and isinstance(v, str) and _es_booleano_activo(config.get("solo_mayusculas")):
            v = v.upper()

        if v not in [None, ""]:
            if tipo == "text":
                formato = str(config.get("formato_texto") or "libre").strip().lower()
                if formato == "libre" and config.get("trabajador_auto") == "buscar_cedula":
                    formato = "cedula"
                _validar_formato_texto(v, formato, label)

            elif tipo == "number" and config.get("math_accion") != "calcular":
                try:
                    num_val = float(v)
                    if val_min not in [None, ""] and num_val < float(val_min):
                        raise ValueError(f"El valor de '{label}' ({num_val}) es menor al mínimo permitido ({val_min}).")
                    if val_max not in [None, ""] and num_val > float(val_max):
                        raise ValueError(f"El valor de '{label}' ({num_val}) es mayor al máximo permitido ({val_max}).")
                except (ValueError, TypeError) as e:
                    if "menor al mínimo" in str(e) or "mayor al máximo" in str(e):
                        raise
                    raise ValueError(f"El campo '{label}' debe ser un valor numérico válido.")

            elif tipo == "date":
                restr = str(config.get("fecha_restriccion") or "ninguna").strip().lower()
                es_edad = config.get("date_accion") == "edad" and (val_min not in [None, ""] or val_max not in [None, ""])
                if restr in ("no_futuras", "no_pasadas") or es_edad:
                    try:
                        fecha_val = date.fromisoformat(str(v).strip())
                    except (ValueError, TypeError):
                        raise ValueError(f"La fecha ingresada en '{label}' no es válida.")
                    hoy = date.today()
                    if restr == "no_futuras" and fecha_val > hoy:
                        raise ValueError(f"La fecha en '{label}' no puede ser futura.")
                    if restr == "no_pasadas" and fecha_val < hoy:
                        raise ValueError(f"La fecha en '{label}' no puede ser anterior a hoy.")
                    if es_edad:
                        edad = hoy.year - fecha_val.year - ((hoy.month, hoy.day) < (fecha_val.month, fecha_val.day))
                        if val_min not in [None, ""] and edad < float(val_min):
                            raise ValueError(f"La edad para '{label}' ({edad} años) es menor al mínimo permitido ({val_min}).")
                        if val_max not in [None, ""] and edad > float(val_max):
                            raise ValueError(f"La edad para '{label}' ({edad} años) es mayor al máximo permitido ({val_max}).")

        if isinstance(v, str):
            datos_filtrados[k_str] = v[:10000]
        elif isinstance(v, (int, float, bool)):
            datos_filtrados[k_str] = v
        elif isinstance(v, list):
            datos_filtrados[k_str] = [str(x)[:2000] for x in v[:100]]
        elif v is None:
            datos_filtrados[k_str] = ""
        else:
            datos_filtrados[k_str] = str(v)[:10000]

    campos_unicos = {}
    for nombre_campo, config in campos_config.items():
        if config.get("valor_unico") in [True, "true", "True", 1, "1"]:
            val_actual = datos_filtrados.get(nombre_campo)
            norm = _normalizar_para_unicidad(
                val_actual,
                str(config.get("formato_texto") or "libre").strip().lower(),
                str(config.get("trabajador_auto") or "ninguno").strip().lower(),
            )
            if norm:
                campos_unicos[nombre_campo] = (norm, config, val_actual)

    if campos_unicos and getattr(planilla, "id", None):
        qs_existentes = RespuestaPlanilla.objects.filter(planilla_id=planilla.id)
        if respuesta_id_excluir:
            qs_existentes = qs_existentes.exclude(id=respuesta_id_excluir)
        for datos_prev in qs_existentes.values_list("datos", flat=True).iterator(chunk_size=500):
            if not isinstance(datos_prev, dict):
                continue
            for nombre_campo, (norm_nuevo, config, val_raw) in campos_unicos.items():
                prev_val = datos_prev.get(nombre_campo)
                if prev_val in (None, ""):
                    continue
                norm_prev = _normalizar_para_unicidad(
                    prev_val,
                    str(config.get("formato_texto") or "libre").strip().lower(),
                    str(config.get("trabajador_auto") or "ninguno").strip().lower(),
                )
                if norm_prev and norm_prev == norm_nuevo:
                    etiqueta = config.get("label") or nombre_campo
                    raise ValueError(f"Ya existe un registro con el mismo valor en '{etiqueta}' ({val_raw}).")

    return datos_filtrados


def sanitizar_formula_excel(valor):
    if valor is None:
        return ""
    val_str = str(valor)
    if val_str and val_str[0] in ('=', '+', '-', '@', '\t', '\r'):
        return f"'{val_str}"
    return val_str
