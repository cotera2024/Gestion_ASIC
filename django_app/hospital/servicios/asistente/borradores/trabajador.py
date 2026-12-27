from datetime import date
import re
import secrets

from django.utils.html import escape

from hospital.servicios.asistente.validacion import (
    DEPENDENCIAS_VALIDAS,
    TIPOS_PERSONAL_VALIDOS,
    datos_form_desde_trabajador,
    html_errores,
    validar_trabajador,
)
from hospital.models import Cargo, Funciones, GradoInstruccion, Trabajador
from hospital.servicios.asistente.borradores.catalogo import _validar_coherencia_cargo_grado_funciones
from hospital.servicios.asistente.busqueda import _buscar_trabajador_por_identificador, _resolver_catalogo
from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html
from hospital.servicios.asistente.texto import (
    _extraer_nlp_parametro,
    _frase_normalizada,
    _limpiar_prefijo_conversacional,
    _normalizar_dependencia,
    _normalizar_sexo,
    _normalizar_tipo_personal,
    _parsear_fecha_flexible,
)
from hospital.nucleo.validadores_ve import validar_telefono_ve


def _datos_form_registro(datos):
    return {
        "nombres": (datos.get("nombres") or "").strip(),
        "apellidos": (datos.get("apellidos") or "").strip(),
        "cedula": str(datos.get("cedula") or "").strip(),
        "direccion": (datos.get("direccion") or "").strip(),
        "telefono": (datos.get("telefono") or "").strip(),
        "correo": (datos.get("correo") or "").strip(),
        "motivo_egreso": (datos.get("motivo_egreso") or "").strip(),
        "serial_carnet": str(datos.get("serial_carnet") or "").strip(),
        "codigo_carnet": str(datos.get("codigo_carnet") or "").strip(),
        "sexo": _normalizar_sexo(datos.get("sexo")),
        "fecha_nacimiento": _parsear_fecha_flexible(datos.get("fecha_nacimiento")),
        "fecha_ingreso": _parsear_fecha_flexible(datos.get("fecha_ingreso")),
        "grado_instruccion": datos.get("grado_id"),
        "cargo": datos.get("cargo_id"),
        "funciones": datos.get("funciones_id"),
        "codigo": str(datos.get("codigo") or "").strip(),
        "estatus": (datos.get("estatus") or "").strip().lower(),
        "ubicacion_fisica": (datos.get("ubicacion_fisica") or "").strip(),
        "dependencia": _normalizar_dependencia(datos.get("dependencia")),
        "centro_votacion": (datos.get("centro_votacion") or "").strip(),
        "tipo_personal": _normalizar_tipo_personal(datos.get("tipo_personal")),
    }


def _datos_form_edicion(trabajador, cambios):
    data = datos_form_desde_trabajador(trabajador)
    for campo, v in cambios.items():
        nuevo = v.get("nuevo")
        if campo == "cargo":
            data["cargo"] = v.get("cargo_id")
        elif campo == "grado_instruccion":
            data["grado_instruccion"] = v.get("grado_id")
        elif campo == "funciones":
            data["funciones"] = v.get("funciones_id")
        elif campo in ("fecha_nacimiento", "fecha_ingreso"):
            data[campo] = _parsear_fecha_flexible(nuevo) or nuevo
        elif campo == "sexo":
            data[campo] = _normalizar_sexo(nuevo)
        elif campo == "tipo_personal":
            data[campo] = _normalizar_tipo_personal(nuevo)
        elif campo == "dependencia":
            data[campo] = _normalizar_dependencia(nuevo)
        elif campo == "estatus":
            data[campo] = str(nuevo).strip().lower()
        else:
            data[campo] = nuevo
    return data


def _completar_campos_formulario_desde_texto(datos, pregunta):
    preg = _frase_normalizada(pregunta)
    if not _normalizar_sexo(datos.get("sexo")):
        m = re.search(r"\b(femenino|femenina|mujer|masculino|hombre|varon)\b", preg)
        if m:
            datos["sexo"] = _normalizar_sexo(m.group(1))
    if not _normalizar_tipo_personal(datos.get("tipo_personal")):
        for tipo in TIPOS_PERSONAL_VALIDOS:
            if re.search(rf"\b{tipo}\b", preg):
                datos["tipo_personal"] = tipo
                break
    if not _normalizar_dependencia(datos.get("dependencia")):
        for dep in DEPENDENCIAS_VALIDAS:
            if dep.lower() in preg:
                datos["dependencia"] = dep
                break
    if not datos.get("direccion"):
        cand = _extraer_nlp_parametro(pregunta, ["direcci[oó]n", "vive en", "domicilio", "habitaci[oó]n"], es_bloque_texto=True)
        if cand:
            datos["direccion"] = cand
    if not datos.get("ubicacion_fisica"):
        cand = _extraer_nlp_parametro(pregunta, ["ubicaci[oó]n f[ií]sica", "ubicaci[oó]n", "sede"], es_bloque_texto=True)
        if cand:
            datos["ubicacion_fisica"] = cand


def _validar_grado_cargo_funciones(cargo_obj, datos, funciones_obj, grado_obj, staged_action):
    if grado_obj:
        valido, err_html, _, _ = _validar_coherencia_cargo_grado_funciones(cargo_obj, grado_obj, funciones_obj)
        if not valido:
            staged_action["estado"] = "recopilando"
            for clave in ("grado_instruccion", "grado_str", "grado", "grado_id"):
                datos.pop(clave, None)
            return (False, ["incoherencia_cargo_grado"], err_html), grado_obj
    else:
        grados_del_cargo = list(cargo_obj.grado.all())
        if len(grados_del_cargo) == 1:
            grado_obj = grados_del_cargo[0]
        elif len(grados_del_cargo) > 1:
            staged_action["estado"] = "recopilando"
            nombres_grados = ", ".join([f"<strong>{escape(str(g.nombre))}</strong>" for g in grados_del_cargo])
            msg_grado = f"""
            <div style="margin-bottom:15px; padding:16px 18px; background: rgba(0, 229, 255, 0.08); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 10px 10px 0;">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; margin-bottom: 6px;">
                    <i class="fas fa-graduation-cap me-1"></i> Grado de Instrucción Requerido
                </div>
                <div style="color: #fff; font-size: 0.95em; line-height: 1.6;">
                    El cargo <strong>{escape(cargo_obj.nombre)}</strong> requiere un grado de instrucción compatible.<br>
                    Grados admitidos para este cargo: {nombres_grados}.<br>
                    ¿Cuál de estos grados posee el trabajador?
                </div>
            </div>
            """
            return (False, ["grado_instruccion"], msg_grado), grado_obj
        else:
            grados_totales = list(GradoInstruccion.objects.all())
            if not grados_totales:
                msg_no_grados = f"""
                <div class="ia-alert-card mb-3" style="background: rgba(25, 20, 10, 0.92); border: 2px solid #ffb300; border-radius: 14px; padding: 18px;">
                    <div style="color: #ffb300; font-weight: bold; margin-bottom: 8px;">
                        <i class="fas fa-exclamation-triangle me-1"></i> No hay Grados de Instrucción en el Sistema
                    </div>
                    <div style="color: #ffebee; font-size: 0.95em; line-height: 1.6;">
                        El sistema hospitalario aún no cuenta con grados de instrucción registrados.<br>
                        Te sugiero registrar los grados académicos (Bachiller, TSU, Universitario, etc.) desde la configuración del plantel antes de afiliar personal.
                    </div>
                    <div style="margin-top: 12px;">
                        <a href="/configurar-plantel/" class="btn btn-sm btn-warning" style="font-weight: 700; color: #1a202c; border-radius: 16px; text-decoration: none; padding: 6px 18px;">
                            <i class="fas fa-sitemap me-1"></i> Ir a Configuración del Plantel
                        </a>
                    </div>
                </div>
                """
                staged_action["estado"] = "recopilando"
                return (False, ["sin_grados_en_sistema"], msg_no_grados), grado_obj

            nombres_grados_disp = ", ".join([f"<strong>{escape(str(g.nombre))}</strong>" for g in grados_totales])
            msg_cargo_sin_grados = f"""
            <div class="ia-alert-card mb-3" style="background: rgba(25, 20, 10, 0.92); border: 2px solid #ffb300; border-radius: 14px; padding: 18px;">
                <div style="color: #ffb300; font-weight: bold; margin-bottom: 8px;">
                    <i class="fas fa-exclamation-triangle me-1"></i> Cargo sin Grados de Instrucción Vinculados
                </div>
                <div style="color: #ffebee; font-size: 0.95em; line-height: 1.6;">
                    El cargo <strong>{escape(cargo_obj.nombre)}</strong> existe pero aún no tiene ningún grado de instrucción asignado en el catálogo.<br>
                    Grados disponibles en el sistema: {nombres_grados_disp}.<br>
                    ¿Cuál de estos grados deseas asignarle a este cargo o posee el trabajador?
                </div>
                <div style="margin-top: 12px;">
                    <a href="/configurar-plantel/" class="btn btn-sm btn-outline-warning" style="font-weight: 600; border-radius: 16px; text-decoration: none; padding: 6px 18px;">
                        <i class="fas fa-cog me-1"></i> Configurar Grados para {escape(cargo_obj.nombre)}
                    </a>
                </div>
            </div>
            """
            staged_action["estado"] = "recopilando"
            return (False, ["cargo_sin_grados_vinculados"], msg_cargo_sin_grados), grado_obj
    return None, grado_obj


def _validar_y_preparar_borrador_registro(staged_action, pregunta=""):
    datos = staged_action.setdefault("datos_recolectados", {})

    nombres = (datos.get("nombres") or "").strip()
    apellidos = (datos.get("apellidos") or "").strip()
    cedula = re.sub(r'\D', '', str(datos.get("cedula") or ""))
    fecha_nac = _parsear_fecha_flexible(datos.get("fecha_nacimiento"))
    fecha_ing = _parsear_fecha_flexible(datos.get("fecha_ingreso"))
    cargo_str = (datos.get("cargo") or datos.get("cargo_str") or "").strip()
    grado_str = (datos.get("grado_instruccion") or datos.get("grado_str") or datos.get("grado") or "").strip()
    funciones_str = (datos.get("funciones") or datos.get("funciones_str") or "").strip()
    estatus = (datos.get("estatus") or "").strip().lower()
    motivo_egreso = (datos.get("motivo_egreso") or "").strip()

    preg_lower = (pregunta or "").lower()
    if any(neg in preg_lower for neg in ["no tiene telefono", "telefono no tiene", "sin telefono", "ningun telefono"]):
        datos["telefono"] = ""
    if any(neg in preg_lower for neg in ["no tiene correo", "correo no tiene", "sin correo", "ningun correo"]):
        datos["correo"] = ""
    if not estatus:
        for est_posible in ["activo", "reposo", "egresado", "jubilado", "incapacitado", "suspendido", "fallecido"]:
            if re.search(rf"\b{est_posible}\b", preg_lower):
                estatus = est_posible
                datos["estatus"] = est_posible
                break

    if not cedula and pregunta:
        cand_c = _extraer_nlp_parametro(pregunta, ["c[eé]dula", "cedla", "ci", "n[uú]mero de c[eé]dula", "documento", "identidad", "cédula de identidad"])
        if not cand_c:
            m_raw = re.search(r'\b[vVeE]?[- ]?(\d{5,10})\b', pregunta)
            if m_raw and not any(w in preg_lower for w in ["año", "años", "telefono", "celular", "tlf", "202", "199", "198", "197"]):
                cand_c = m_raw.group(1)
        if cand_c:
            cedula = re.sub(r'\D', '', cand_c)
            datos["cedula"] = cedula

    if not nombres and pregunta:
        cand_n = _extraer_nlp_parametro(pregunta, ["nombre", "nombres", "se llama", "llamado", "de nombre", "primer nombre"], stop_words=["apellido", "apellidos", "cedula", "ci", "fecha", "cargo", "estatus", "telefono"])
        if cand_n:
            nombres = cand_n.title()
            datos["nombres"] = nombres

    if not apellidos and pregunta:
        cand_a = _extraer_nlp_parametro(pregunta, ["apellido", "apellidos", "de apellido"], stop_words=["cedula", "ci", "fecha", "cargo", "estatus", "telefono", "nombre"])
        if cand_a:
            apellidos = cand_a.title()
            datos["apellidos"] = apellidos

    if (not nombres or not apellidos) and pregunta and staged_action.get("estado") == "recopilando":
        limp_nom = _limpiar_prefijo_conversacional(pregunta, ["nombre", "se llama", "es", "llamado", "su nombre es"])
        palabras_nom = [p for p in limp_nom.split() if p.isalpha()]
        if len(palabras_nom) >= 2 and not any(w in preg_lower for w in ["activo", "reposo", "cedula", "cargo", "ingreso"]):
            if not nombres:
                nombres = " ".join(palabras_nom[:-1]).title()
                datos["nombres"] = nombres
            if not apellidos:
                apellidos = palabras_nom[-1].title()
                datos["apellidos"] = apellidos

    if not cargo_str and pregunta:
        cand_car = _extraer_nlp_parametro(pregunta, ["cargo", "puesto", "ocupaci[oó]n", "trabaja como", "de cargo", "con el cargo", "el cargo es"], stop_words=["dependencia", "estatus", "tipo", "fecha", "cedula", "ci", "telefono"])
        if cand_car:
            cargo_str = cand_car.title()
            datos["cargo"] = cargo_str
            datos["cargo_str"] = cargo_str
        elif staged_action.get("estado") == "recopilando" and "cargo" in staged_action.get("faltantes", []):
            limp_car = _limpiar_prefijo_conversacional(pregunta, ["cargo", "es", "trabaja como", "puesto"])
            c_db = _resolver_catalogo(Cargo, limp_car)
            if c_db:
                cargo_str = c_db.nombre
                datos["cargo"] = cargo_str
                datos["cargo_str"] = cargo_str
            elif len(limp_car) >= 3 and not re.search(r'\d', limp_car) and not any(w in preg_lower for w in ["activo", "reposo", "jubilado"]):
                cargo_str = limp_car.title()
                datos["cargo"] = cargo_str
                datos["cargo_str"] = cargo_str

    if not datos.get("telefono") and pregunta:
        cand_tel = _extraer_nlp_parametro(pregunta, ["tel[eé]fono", "celular", "m[oó]vil", "tlf", "n[uú]mero de tel[eé]fono"])
        if cand_tel:
            datos["telefono"] = cand_tel

    if not motivo_egreso and pregunta:
        cand_mot = _extraer_nlp_parametro(pregunta, ["motivo", "causa", "raz[oó]n", "por motivo de", "debido a", "diagn[oó]stico"], es_bloque_texto=True)
        if cand_mot:
            motivo_egreso = cand_mot
            datos["motivo_egreso"] = motivo_egreso
        elif staged_action.get("estado") == "recopilando" and any("motivo" in str(f).lower() for f in staged_action.get("faltantes", [])):
            limp_mot = _limpiar_prefijo_conversacional(pregunta, ["motivo", "causa", "raz[oó]n", "por", "debido a", "es"])
            if len(limp_mot) >= 4:
                motivo_egreso = limp_mot
                datos["motivo_egreso"] = motivo_egreso

    if pregunta:
        for g_db in sorted(GradoInstruccion.objects.all(), key=lambda g: -len(g.nombre)):
            if re.search(r'\b' + re.escape(g_db.nombre.lower()) + r'\b', preg_lower):
                grado_str = g_db.nombre
                datos["grado_str"] = g_db.nombre
                datos["grado_instruccion"] = g_db.nombre
                datos.pop("grado", None)
                break

    if not fecha_nac and pregunta:
        cand_fnac = _extraer_nlp_parametro(pregunta, ["nacimiento", "naci[oó]", "nacid[oa]", "fecha de nacimiento"], stop_words=["ingreso", "cargo", "cedula", "estatus"])
        if cand_fnac:
            f_parsed = _parsear_fecha_flexible(cand_fnac)
            if f_parsed:
                fecha_nac = f_parsed
                datos["fecha_nacimiento"] = str(f_parsed)
        elif staged_action.get("estado") == "recopilando" and "fecha de nacimiento" in staged_action.get("faltantes", []):
            f_direct = _parsear_fecha_flexible(pregunta)
            if f_direct:
                fecha_nac = f_direct
                datos["fecha_nacimiento"] = str(f_direct)

    if not fecha_ing and pregunta:
        cand_fing = _extraer_nlp_parametro(pregunta, ["ingreso", "ingres[oó]", "fecha de ingreso", "entr[oó]"], stop_words=["nacimiento", "cargo", "cedula", "estatus"])
        if cand_fing:
            f_parsed = _parsear_fecha_flexible(cand_fing)
            if f_parsed:
                fecha_ing = f_parsed
                datos["fecha_ingreso"] = str(f_parsed)
        elif staged_action.get("estado") == "recopilando" and "fecha de ingreso" in staged_action.get("faltantes", []):
            f_direct = _parsear_fecha_flexible(pregunta)
            if f_direct:
                fecha_ing = f_direct
                datos["fecha_ingreso"] = str(f_direct)

    _completar_campos_formulario_desde_texto(datos, pregunta)

    faltantes = []
    if not nombres:
        faltantes.append("nombres")
    if not apellidos:
        faltantes.append("apellidos")
    if not cedula:
        faltantes.append("cédula")
    if not fecha_nac:
        faltantes.append("fecha de nacimiento")
    if not fecha_ing:
        faltantes.append("fecha de ingreso")
    if not cargo_str:
        faltantes.append("cargo")
    if not _normalizar_sexo(datos.get("sexo")):
        faltantes.append("sexo (Masculino o Femenino)")
    if not _normalizar_dependencia(datos.get("dependencia")):
        faltantes.append(f"dependencia ({', '.join(DEPENDENCIAS_VALIDAS)})")
    if not _normalizar_tipo_personal(datos.get("tipo_personal")):
        faltantes.append("tipo de personal (Obrero, Empleado o Alto nivel)")
    if not (datos.get("ubicacion_fisica") or "").strip():
        faltantes.append("ubicación física")
    if not (datos.get("direccion") or "").strip():
        faltantes.append("dirección de habitación")

    if not estatus:
        faltantes.append("estatus laboral (Activo, Reposo, Egresado, Jubilado, Incapacitado, Suspendido)")
    elif estatus in ['egresado', 'reposo', 'incapacitado', 'suspendido', 'fallecido'] and not motivo_egreso:
        faltantes.append(f"motivo del estatus '{estatus}'")

    if faltantes:
        staged_action["estado"] = "recopilando"
        staged_action["faltantes"] = faltantes
        return False, faltantes, None

    hoy = date.today()
    edad = hoy.year - fecha_nac.year - ((hoy.month, hoy.day) < (fecha_nac.month, fecha_nac.day))
    tel = (datos.get("telefono") or "").strip()
    if tel.lower() in ["no tiene", "no posee", "ninguno", "-"]:
        datos["telefono"] = ""

    cargo_obj = _resolver_catalogo(Cargo, cargo_str)
    if not cargo_obj:
        cargos_existentes = list(Cargo.objects.all())
        if cargos_existentes:
            staged_action["estado"] = "recopilando"
            lista_cargos_html = ", ".join([f"<code>{escape(c.nombre)}</code>" for c in cargos_existentes[:10]])
            msg_c = f"""
            <div style="margin-bottom:15px; padding:16px 18px; background: rgba(255, 179, 0, 0.08); border-left: 4px solid #ffb300; border-radius: 0 10px 10px 0;">
                <div style="color: #ffb300; font-weight: bold; margin-bottom: 6px;">
                    <i class="fas fa-exclamation-triangle me-1"></i> Cargo no registrado en el Catálogo Institucional
                </div>
                <div style="color: #fff; font-size: 0.95em; line-height: 1.6;">
                    El cargo <strong>{escape(cargo_str)}</strong> no se encuentra en el catálogo oficial de cargos del hospital.<br>
                    Cargos registrados disponibles: {lista_cargos_html}.<br>
                    Por favor indica cuál de los cargos registrados posee el trabajador.
                </div>
            </div>
            """
            return False, ["cargo_no_registrado"], msg_c
        else:
            staged_action["estado"] = "recopilando"
            return False, ["sin_cargos_en_sistema"], "El sistema aún no tiene cargos registrados. Regístralos en <a href='/configurar-plantel/'>Configuración del Plantel</a> antes de afiliar personal."

    grado_obj = None
    if grado_str:
        grado_obj = _resolver_catalogo(GradoInstruccion, grado_str)
        if not grado_obj:
            return False, ["grado_invalido"], f"El grado de instrucción <strong>{escape(grado_str)}</strong> no existe en el catálogo institucional. Grados registrados: <strong>{', '.join(GradoInstruccion.objects.values_list('nombre', flat=True))}</strong>."

    funciones_obj = None
    if funciones_str:
        funciones_obj = _resolver_catalogo(Funciones, funciones_str, campo_nombre="descripcion")

    respuesta, grado_obj = _validar_grado_cargo_funciones(cargo_obj, datos, funciones_obj, grado_obj, staged_action)
    if respuesta is not None:
        return respuesta

    if funciones_obj:
        valido, err_html, _, _ = _validar_coherencia_cargo_grado_funciones(cargo_obj, grado_obj, funciones_obj)
        if not valido:
            staged_action["estado"] = "recopilando"
            return False, ["incoherencia_cargo_funciones"], err_html
    else:
        funciones_cargo = list(cargo_obj.funciones.all())
        if len(funciones_cargo) == 1:
            funciones_obj = funciones_cargo[0]
        elif funciones_cargo:
            staged_action["estado"] = "recopilando"
            lista_f = ", ".join(f"<strong>{escape(f.descripcion)}</strong>" for f in funciones_cargo)
            return False, ["funciones"], f"El cargo <strong>{escape(cargo_obj.nombre)}</strong> admite varias funciones: {lista_f}. ¿Cuál corresponde al trabajador?"
        else:
            staged_action["estado"] = "recopilando"
            return False, ["sin_funciones_en_cargo"], f"El cargo <strong>{escape(cargo_obj.nombre)}</strong> no tiene funciones registradas. Regístralas en <a href='/configurar-plantel/'>Configuración del Plantel</a> o pídemelo como una acción de catálogo."

    datos["cargo_id"] = cargo_obj.id
    datos["cargo_str"] = cargo_obj.nombre
    datos["grado_id"] = grado_obj.id
    datos["grado_str"] = grado_obj.nombre
    datos["funciones_id"] = funciones_obj.id
    datos["funciones_str"] = funciones_obj.descripcion
    datos["cedula"] = cedula
    datos["fecha_nacimiento"] = str(fecha_nac)
    datos["fecha_ingreso"] = str(fecha_ing)
    datos["edad"] = edad
    datos["estatus"] = estatus
    if motivo_egreso:
        datos["motivo_egreso"] = motivo_egreso

    form, errores = validar_trabajador(_datos_form_registro(datos))
    if errores:
        for campo in errores:
            datos.pop(campo, None)
        staged_action["estado"] = "recopilando"
        staged_action.pop("token", None)
        return False, list(errores), html_errores(errores)
    datos["cedula"] = form.cleaned_data["cedula"]
    datos["telefono"] = form.cleaned_data.get("telefono") or ""

    preg_lower = (pregunta or "").lower().strip()
    frases_descarte = [
        "no esos no", "esos no", "no esos", "sin esos", "sin eso",
        "dejalo asi", "déjalo así", "asi dejalo", "así déjalo",
        "asi esta bien", "así está bien", "no tiene", "no posee",
        "ninguno", "guarda asi", "guarda así", "no pongas", "no le pongas",
        "proceder", "guardar ya", "listo", "no esos datos", "no esos datos no"
    ]
    if any(frase in preg_lower for frase in frases_descarte):
        staged_action["opcionales_descartados"] = True

    opcionales_faltantes = []
    if not (datos.get("telefono") or "").strip():
        opcionales_faltantes.append("Teléfono")
    if not (datos.get("correo") or "").strip():
        opcionales_faltantes.append("Correo electrónico")

    if opcionales_faltantes and not staged_action.get("opcionales_descartados") and not staged_action.get("aviso_opcionales_mostrado"):
        staged_action["aviso_opcionales_mostrado"] = True
        staged_action["estado"] = "recopilando"
        lista_opc_html = "".join([f"<li style='margin-bottom:6px;'><i class='far fa-circle text-info me-2'></i> <strong>{escape(o)}</strong></li>" for o in opcionales_faltantes])
        msg_opcionales = f"""
        <div style="margin-bottom:20px; padding:18px 20px; background: rgba(0, 229, 255, 0.08); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 12px 12px 0;">
            <div style="color: var(--neon-cyan, #00e5ff); font-weight: 600; margin-bottom: 8px; font-size: 1.1em;">
                <i class="fas fa-user-check"></i> Asistente ASIC &bull; Datos Principales Listos
            </div>
            <div style="color: #e0f7fa; font-size: 1.05em; line-height: 1.7; margin-bottom: 12px;">
                ¡Excelente! Ya recopilé todos los datos obligatorios para <strong>{escape(nombres)} {escape(apellidos)}</strong> (C.I: <strong>{escape(cedula)}</strong>, Cargo: <strong>{escape(cargo_obj.nombre)}</strong>, Grado: <strong>{escape(grado_obj.nombre)}</strong>).
            </div>
            <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(0,229,255,0.3); border-radius: 8px; padding: 12px 16px; margin-bottom: 12px;">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 0.9em; margin-bottom: 8px;">
                    <i class="fas fa-info-circle me-1"></i> AÚN FALTAN ESTOS DATOS OPCIONALES:
                </div>
                <ul style="list-style: none; padding-left: 0; margin-bottom: 0; color: #fff; font-size: 0.95em;">
                    {lista_opc_html}
                </ul>
            </div>
            <div style="color: #b2ebf2; font-size: 0.95em;">
                ¿Deseas suministrar alguno de ellos ahora? Si no los tienes, puedes decirme <em>"no, esos no"</em> o <em>"déjalo así"</em> para proceder a confirmar y guardar el expediente.
            </div>
        </div>
        """
        return False, [], msg_opcionales

    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card


def _validar_y_preparar_borrador_edicion(staged_action, pregunta=""):
    datos = staged_action.setdefault("datos_recolectados", {})
    cambios_propuestos = staged_action.setdefault("cambios", {})

    trabajador = None
    t_id = staged_action.get("trabajador_id") or datos.get("trabajador_id")
    if t_id:
        trabajador = Trabajador.objects.filter(id=t_id).first()

    if not trabajador:
        identificador = staged_action.get("identificador") or datos.get("identificador") or datos.get("cedula") or datos.get("nombre") or ""
        if identificador:
            trabajador = _buscar_trabajador_por_identificador(identificador)
        if not trabajador and pregunta:
            m_ced = re.search(r'\b\d{6,9}\b', pregunta)
            if m_ced:
                trabajador = _buscar_trabajador_por_identificador(m_ced.group(0))
            if not trabajador:
                trabajador = _buscar_trabajador_por_identificador(pregunta)

    if not trabajador:
        staged_action["estado"] = "recopilando"
        return False, ["trabajador_no_localizado"], "No logré identificar a qué trabajador deseas modificar. Por favor indica su nombre completo o número de cédula."

    staged_action["trabajador_id"] = trabajador.id
    staged_action["nombre_completo"] = f"{trabajador.nombres} {trabajador.apellidos}"
    staged_action["cedula"] = trabajador.cedula
    datos["nombre_completo"] = f"{trabajador.nombres} {trabajador.apellidos}"
    datos["cedula"] = trabajador.cedula

    if pregunta:
        cand_t = _extraer_nlp_parametro(pregunta, ["tel[eé]fono", "celular", "m[oó]vil", "tlf", "nuevo tel[eé]fono", "nuevo n[uú]mero"])
        if cand_t:
            datos["telefono"] = cand_t
        m_em = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', pregunta)
        if m_em:
            datos["correo"] = m_em.group(0)
        else:
            cand_em = _extraer_nlp_parametro(pregunta, ["correo", "email", "nuevo correo", "nuevo email"])
            if cand_em and "@" in cand_em:
                datos["correo"] = cand_em
        cand_c = _extraer_nlp_parametro(pregunta, ["cargo", "puesto", "nuevo cargo", "ahora es", "c[aá]mbiale el cargo a", "pasar a cargo", "de cargo"])
        if cand_c:
            datos["cargo"] = cand_c
        for g_db in GradoInstruccion.objects.all():
            if re.search(r'\b' + re.escape(g_db.nombre.lower()) + r'\b', pregunta.lower()):
                datos["grado_instruccion"] = g_db.nombre
                break
        for est in ["activo", "reposo", "jubilado", "egresado", "suspendido", "incapacitado", "fallecido"]:
            if re.search(rf"\b{est}\b", pregunta.lower()):
                datos["estatus"] = est
                break
        cand_mot = _extraer_nlp_parametro(pregunta, ["motivo", "causa", "por", "raz[oó]n", "debido a"], es_bloque_texto=True)
        if cand_mot and len(cand_mot) >= 4 and not any(cand_mot.lower().startswith(x) for x in ["favor", "hola", "asistente"]):
            datos["motivo_egreso"] = cand_mot
        cand_dir = _extraer_nlp_parametro(pregunta, ["direcci[oó]n", "vive en", "nueva direcci[oó]n", "domicilio"], es_bloque_texto=True)
        if cand_dir:
            datos["direccion"] = cand_dir
        cand_dep = _extraer_nlp_parametro(pregunta, ["dependencia", "departamento", "nueva dependencia", "adscrito a"], es_bloque_texto=True)
        if cand_dep:
            datos["dependencia"] = cand_dep

    target_cargo = trabajador.cargo
    target_grado = trabajador.grado_instruccion
    target_funciones = trabajador.funciones

    cargo_solicitado = datos.get("cargo") or datos.get("cargo_str")
    grado_solicitado = datos.get("grado_instruccion") or datos.get("grado_str") or datos.get("grado")
    funciones_solicitadas = datos.get("funciones") or datos.get("funciones_str")

    if cargo_solicitado:
        c_obj = _resolver_catalogo(Cargo, str(cargo_solicitado).strip())
        if not c_obj:
            staged_action["estado"] = "recopilando"
            datos.pop("cargo", None)
            datos.pop("cargo_str", None)
            return False, ["cargo_no_registrado"], f"El cargo <strong>{escape(str(cargo_solicitado))}</strong> no existe en el catálogo. Indica un cargo registrado."
        target_cargo = c_obj

    if grado_solicitado:
        g_obj = _resolver_catalogo(GradoInstruccion, str(grado_solicitado).strip())
        if g_obj:
            target_grado = g_obj

    if funciones_solicitadas:
        f_obj = _resolver_catalogo(Funciones, str(funciones_solicitadas).strip(), campo_nombre="descripcion")
        if f_obj:
            target_funciones = f_obj

    if target_cargo and target_grado:
        valido, err_html, _, _ = _validar_coherencia_cargo_grado_funciones(target_cargo, target_grado, target_funciones)
        if not valido:
            staged_action["estado"] = "recopilando"
            return False, ["incoherencia_cargo_grado"], err_html

    if target_cargo and (not trabajador.cargo or trabajador.cargo.id != target_cargo.id):
        ant_c = trabajador.cargo.nombre if trabajador.cargo else "-"
        cambios_propuestos["cargo"] = {
            "anterior": ant_c,
            "nuevo": target_cargo.nombre,
            "display_anterior": ant_c,
            "display_nuevo": target_cargo.nombre,
            "cargo_id": target_cargo.id
        }
        if target_cargo.funciones.exists() and (not target_funciones or not target_funciones.cargo.filter(id=target_cargo.id).exists()):
            target_funciones = target_cargo.funciones.first()
            if target_funciones and (not trabajador.funciones or trabajador.funciones.id != target_funciones.id):
                cambios_propuestos["funciones"] = {
                    "anterior": trabajador.funciones.descripcion if trabajador.funciones else "-",
                    "nuevo": target_funciones.descripcion,
                    "funciones_id": target_funciones.id
                }

    if target_grado and (not trabajador.grado_instruccion or trabajador.grado_instruccion.id != target_grado.id):
        ant_g = trabajador.grado_instruccion.nombre if trabajador.grado_instruccion else "-"
        cambios_propuestos["grado_instruccion"] = {
            "anterior": ant_g,
            "nuevo": target_grado.nombre,
            "grado_id": target_grado.id
        }

    if target_funciones and (not trabajador.funciones or trabajador.funciones.id != target_funciones.id):
        ant_f = trabajador.funciones.descripcion if trabajador.funciones else "-"
        cambios_propuestos["funciones"] = {
            "anterior": ant_f,
            "nuevo": target_funciones.descripcion,
            "funciones_id": target_funciones.id
        }

    for k, v in list(datos.items()):
        if k in ["trabajador_id", "identificador", "nombre_completo", "cedula", "cargo", "cargo_str", "grado", "grado_str", "grado_instruccion", "funciones", "funciones_str"]:
            continue
        v_str = str(v).strip()
        if not v_str:
            continue

        if k == "estatus":
            v_est = v_str.lower()
            ant_est = trabajador.estatus or "activo"
            if v_est != ant_est:
                cambios_propuestos["estatus"] = {"anterior": ant_est, "nuevo": v_est}
                if v_est != "activo" and not datos.get("motivo_egreso") and not getattr(trabajador, 'motivo_egreso', None):
                    staged_action["estado"] = "recopilando"
                    return False, [f"motivo del cambio a {v_est}"], f"Al cambiar el estatus a <strong>{v_est.capitalize()}</strong>, es obligatorio indicar el motivo. ¿Cuál es el motivo?"

        elif k == "motivo_egreso":
            ant_mot = trabajador.motivo_egreso or "-"
            if v_str != ant_mot:
                cambios_propuestos["motivo_egreso"] = {"anterior": ant_mot, "nuevo": v_str}

        elif k == "telefono":
            ok_tel, fmt_tel, _ = validar_telefono_ve(v_str)
            val_t = fmt_tel if ok_tel else v_str
            ant_t = trabajador.telefono or "-"
            if val_t != ant_t:
                cambios_propuestos["telefono"] = {"anterior": ant_t, "nuevo": val_t}

        elif k == "correo":
            ant_c = trabajador.correo or "-"
            if v_str != ant_c:
                cambios_propuestos["correo"] = {"anterior": ant_c, "nuevo": v_str}

        elif k == "direccion":
            ant_d = trabajador.direccion or "-"
            if v_str != ant_d:
                cambios_propuestos["direccion"] = {"anterior": ant_d, "nuevo": v_str}

        elif k == "dependencia":
            ant_dep = trabajador.dependencia or "-"
            if v_str != ant_dep:
                cambios_propuestos["dependencia"] = {"anterior": ant_dep, "nuevo": v_str}

        elif k == "tipo_personal":
            ant_tp = trabajador.tipo_personal or "-"
            if v_str != ant_tp:
                cambios_propuestos["tipo_personal"] = {"anterior": ant_tp, "nuevo": v_str}

        elif k in ("sexo", "fecha_nacimiento", "fecha_ingreso", "ubicacion_fisica", "centro_votacion", "codigo", "serial_carnet", "codigo_carnet"):
            ant_v = getattr(trabajador, k)
            ant_txt = str(ant_v) if ant_v else "-"
            if v_str != ant_txt:
                cambios_propuestos[k] = {"anterior": ant_txt, "nuevo": v_str}

        elif k == "nombres":
            ant_n = trabajador.nombres or "-"
            if v_str != ant_n:
                cambios_propuestos["nombres"] = {"anterior": ant_n, "nuevo": v_str}

        elif k == "apellidos":
            ant_a = trabajador.apellidos or "-"
            if v_str != ant_a:
                cambios_propuestos["apellidos"] = {"anterior": ant_a, "nuevo": v_str}

    if not cambios_propuestos:
        staged_action["estado"] = "recopilando"
        return False, ["que_desea_modificar"], f"He localizado al trabajador <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> (C.I: <strong>{escape(str(trabajador.cedula))}</strong>). ¿Qué dato deseas modificar? (Por ejemplo: cargo, grado de instrucción, funciones, teléfono, estatus, dirección, correo, etc.)."

    _, errores = validar_trabajador(_datos_form_edicion(trabajador, cambios_propuestos), instancia=trabajador)
    if errores:
        for campo in errores:
            datos.pop(campo, None)
        staged_action["estado"] = "recopilando"
        staged_action.pop("token", None)
        return False, list(errores), html_errores(errores)

    staged_action["cambios"] = cambios_propuestos
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card
