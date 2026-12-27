import re
import secrets

from django.contrib.auth.models import User
from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_supervisor
from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html
from hospital.servicios.asistente.texto import (
    _extraer_nlp_parametro,
    _limpiar_prefijo_conversacional,
    _sanitizar_nombre_persona,
)
from hospital.nucleo.cifrado import decrypt_value, encrypt_value


def _generar_sugerencia_username(fn, ln):
    import unicodedata
    def limpiar(txt):
        if not txt:
            return ""
        txt = unicodedata.normalize('NFKD', txt).encode('ASCII', 'ignore').decode('utf-8')
        return re.sub(r'[^a-zA-Z0-9]', '', txt).lower()

    p_fn = limpiar(fn.split()[0]) if fn else "sup"
    p_ln = limpiar(ln.split()[0]) if ln else "user"
    base = f"{p_fn[:1]}{p_ln}" if p_fn and p_ln else f"{p_fn}{p_ln}"
    if len(base) < 4:
        base = f"{p_fn}_{p_ln}"
    if len(base) < 4:
        base = f"sup_{base}"

    candidato = base[:30]
    idx = 1
    while User.objects.filter(username__iexact=candidato).exists():
        candidato = f"{base[:25]}{idx}"
        idx += 1
    return candidato


def _generar_sugerencia_password():
    simbolo = secrets.choice(["#", "@", "%", "&"])
    hex_rnd = secrets.token_hex(2).upper()
    return f"AsicSuper{hex_rnd}{simbolo}2026"


CLAVES_SUPERVISOR = ("password", "sugerencia_password")


def _cifrar_claves_supervisor(datos):
    if datos.get("_claves_cifradas"):
        return
    for k in CLAVES_SUPERVISOR:
        if datos.get(k):
            datos[k] = encrypt_value(datos[k])
    datos["_claves_cifradas"] = True


def _descifrar_claves_supervisor(datos):
    if not datos.pop("_claves_cifradas", False):
        return
    for k in CLAVES_SUPERVISOR:
        if datos.get(k):
            datos[k] = decrypt_value(datos[k])


def _preparar_borrador_crear_supervisor(staged_action, pregunta="", datos_llm=None):
    _descifrar_claves_supervisor(staged_action.setdefault("datos_recolectados", {}))
    try:
        resultado = _preparar_pasos_crear_supervisor(staged_action, pregunta, datos_llm)
        if resultado[0]:
            _, errores = validar_supervisor(staged_action["datos_recolectados"])
            if errores:
                for campo in errores:
                    staged_action["datos_recolectados"].pop(campo, None)
                staged_action["estado"] = "recopilando"
                staged_action.pop("token", None)
                return False, list(errores), html_errores(errores)
        return resultado
    finally:
        _cifrar_claves_supervisor(staged_action["datos_recolectados"])


def _paso_nombres(datos, es_orden_inicio, fn, ln, paso_actual, preg_clean, staged_action):
    if not fn or not ln:
        if preg_clean and not es_orden_inicio:
            if not fn and paso_actual in ["nombre_apellido", "nombre"]:
                if re.search(r'\b(?:apellidos?|de\s+apellidos?)\b', preg_clean, flags=re.IGNORECASE):
                    partes = re.split(r'\b(?:apellidos?|de\s+apellidos?)\b', preg_clean, maxsplit=1, flags=re.IGNORECASE)
                    fn_cand = _sanitizar_nombre_persona(partes[0])
                    ln_cand = _sanitizar_nombre_persona(partes[1])
                    if fn_cand:
                        fn = fn_cand
                        datos["first_name"] = fn
                    if ln_cand:
                        ln = ln_cand
                        datos["last_name"] = ln
                else:
                    nombre_tot = _sanitizar_nombre_persona(preg_clean)
                    tokens = nombre_tot.split()
                    if len(tokens) >= 2:
                        fn = " ".join(tokens[:-1])
                        ln = tokens[-1]
                        datos["first_name"] = fn
                        datos["last_name"] = ln
                    elif len(tokens) == 1:
                        fn = tokens[0]
                        datos["first_name"] = fn
                    elif preg_clean:
                        msg_err = f"""
                        <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                            <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                                <i class="fas fa-exclamation-triangle me-1"></i> Nombre no válido
                            </div>
                            <div style="color: #ffebee; font-size: 0.95em;">
                                El nombre debe contener al menos 2 caracteres y solo letras sin números. Por favor indica el nombre del supervisor.
                            </div>
                        </div>
                        """
                        staged_action["estado"] = "recopilando"
                        datos["paso_actual"] = "nombre_apellido"
                        return (False, ["nombre_invalido"], msg_err), fn, ln

            elif fn and not ln and paso_actual in ["apellido", "nombre_apellido"]:
                ape_cand = _sanitizar_nombre_persona(preg_clean)
                if ape_cand:
                    ln = ape_cand
                    datos["last_name"] = ln
                elif preg_clean:
                    msg_err = f"""
                    <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                        <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                            <i class="fas fa-exclamation-triangle me-1"></i> Apellido no válido
                        </div>
                        <div style="color: #ffebee; font-size: 0.95em;">
                            El apellido debe contener al menos 2 caracteres y solo letras sin números. Por favor indica el apellido para <strong>{escape(fn)}</strong>.
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "apellido"
                    return (False, ["apellido_invalido"], msg_err), fn, ln

        if not fn:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "nombre_apellido"
            card_p1 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-user-shield me-2"></i> Registro de Supervisor &bull; Paso 1 de 4
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 10px;">
                    Para comenzar el registro oficial del nuevo supervisor, por favor indícame su <strong>Nombre y Apellido</strong> (por ejemplo: <em>Carlos Mendoza</em>).
                </div>
                <div style="font-size: 0.88em; color: #80deea;">
                    <i class="fas fa-info-circle me-1"></i> Puedes escribir el nombre completo de una vez o solo su primer nombre.
                </div>
            </div>
            """
            return (False, ["nombre_apellido"], card_p1), fn, ln

        if not ln:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "apellido"
            card_p1_ape = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-user-tag me-2"></i> Registro de Supervisor &bull; Paso 1 de 4
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 6px;">
                    Nombre registrado: <strong style="color: #fff; font-size: 1.05em;">{escape(fn)}</strong>.
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 8px;">
                    ¿Cuál es el <strong>Apellido</strong> de {escape(fn)}?
                </div>
            </div>
            """
            return (False, ["apellido"], card_p1_ape), fn, ln
    return None, fn, ln


def _paso_usuario(datos, es_orden_inicio, etiqueta_em, etiqueta_pwd, fn, ln, paso_actual, preg_clean, preg_lower, staged_action, sug_uname, uname):
    if not uname:
        if paso_actual == "username" and preg_clean and not es_orden_inicio and not (etiqueta_pwd or etiqueta_em):
            if any(w in preg_lower for w in ["que pongo", "qué pongo", "cual pongo", "cuál pongo", "como", "cómo", "ayuda", "recomiendas", "recomienda", "ejemplo", "sugiereme", "sugiéreme"]):
                staged_action["estado"] = "recopilando"
                datos["paso_actual"] = "username"
                card_duda_u = f"""
                <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px;">
                    <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                        <i class="fas fa-question-circle me-2"></i> Orientación para Nombre de Usuario
                    </div>
                    <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 10px;">
                        El nombre de usuario es el identificador con el que <strong>{escape(fn)} {escape(ln)}</strong> iniciará sesión en el sistema. Debe tener al menos 4 caracteres y no contener espacios.
                    </div>
                    <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(0,229,255,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #b2ebf2;">
                        <em>Sugerencia lista:</em> <code style="color: #00e5ff; font-weight: bold; font-size: 1.1em;">{sug_uname}</code>
                        <div style="margin-top: 4px; font-size: 0.88em; color: #80deea;">
                            Puedes escribir <strong>"sugerido"</strong> o <strong>"si"</strong> para usar esta sugerencia, o escribir cualquier otro usuario (ej: <code>{fn.lower()}.{ln.lower()}</code>).
                        </div>
                    </div>
                </div>
                """
                return (False, ["username"], card_duda_u), uname

            if any(w in preg_lower for w in ["sugerido", "el sugerido", "si", "ok", "acepto", "usa la sugerencia", "de acuerdo", "continuar", "sugerencia", "usar"]):
                uname = sug_uname
                datos["username"] = uname
            else:
                cand_u = _limpiar_prefijo_conversacional(preg_clean, ["usuario", "login", "nombre de usuario", "user", "es"]).lower()
                if len(cand_u) < 4:
                    msg_u = f"""
                    <div style="background: rgba(20, 25, 40, 0.94); border: 1px solid #ffca28; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 4px 15px rgba(255,202,40,0.15);">
                        <div style="color: #ffca28; font-weight: bold; margin-bottom: 6px;">
                            <i class="fas fa-info-circle me-1"></i> Usuario muy corto
                        </div>
                        <div style="color: #e0f7fa; font-size: 0.95em; margin-bottom: 8px;">
                            El nombre de usuario <strong>{escape(cand_u)}</strong> debe tener al menos 4 caracteres.
                        </div>
                        <div style="font-size: 0.9em; color: #ffe082;">
                            Puedes usar la sugerencia disponible: <code style="color:#00e5ff; font-weight:bold;">{sug_uname}</code> (escribe "sugerido" para aceptarlo).
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "username"
                    return (False, ["username_corto"], msg_u), uname

                if not re.match(r"^[a-zA-Z0-9_.-]+$", cand_u):
                    msg_u = f"""
                    <div style="background: rgba(20, 25, 40, 0.94); border: 1px solid #ffca28; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 4px 15px rgba(255,202,40,0.15);">
                        <div style="color: #ffca28; font-weight: bold; margin-bottom: 6px;">
                            <i class="fas fa-info-circle me-1"></i> Formato de Nombre de Usuario
                        </div>
                        <div style="color: #e0f7fa; font-size: 0.95em; margin-bottom: 8px;">
                            El nombre de usuario no puede contener espacios ni acentos. Debe ser una sola palabra (ej: <code>{sug_uname}</code>).
                        </div>
                        <div style="font-size: 0.9em; color: #ffe082;">
                            Puedes escribir <strong>"sugerido"</strong> para aceptar automáticamente la sugerencia: <code style="color:#00e5ff; font-weight:bold;">{sug_uname}</code>.
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "username"
                    return (False, ["username_invalido"], msg_u), uname

                if User.objects.filter(username__iexact=cand_u).exists():
                    msg_u = f"""
                    <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                        <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                            <i class="fas fa-user-times me-1"></i> Usuario ya registrado
                        </div>
                        <div style="color: #ffebee; font-size: 0.95em; margin-bottom: 8px;">
                            El nombre de usuario <strong>{escape(cand_u)}</strong> ya existe en el sistema. Por favor indica otro nombre de usuario.
                        </div>
                        <div style="font-size: 0.9em; color: #e0f7fa;">
                            Sugerencia alternativa: <code style="color:#00e5ff; font-weight:bold;">{sug_uname}</code>
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "username"
                    return (False, ["username_existente"], msg_u), uname

                uname = cand_u
                datos["username"] = uname

        if not uname:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "username"
            card_p2 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-id-card me-2"></i> Registro de Supervisor &bull; Paso 2 de 4
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 8px;">
                    Supervisor identificado: <strong style="color: #fff; font-size: 1.05em;">{escape(fn)} {escape(ln)}</strong>.
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 12px;">
                    ¿Qué <strong>nombre de usuario (login)</strong> deseas asignarle para su acceso al sistema?
                </div>
                <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(0,229,255,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #b2ebf2;">
                    <em>Sugerencia lista para usar:</em> <code style="color: #00e5ff; font-weight: bold; font-size: 1.1em;">{sug_uname}</code>
                    <div style="margin-top: 4px; font-size: 0.88em; color: #80deea;">
                        (Puedes escribir <strong>"sugerido"</strong> para aceptarlo o ingresar el nombre de usuario que prefieras, mínimo 4 caracteres).
                    </div>
                </div>
            </div>
            """
            return (False, ["username"], card_p2), uname
    return None, uname


def _paso_contrasena(datos, es_orden_inicio, etiqueta_em, etiqueta_fn, etiqueta_ln, etiqueta_u, paso_actual, preg_clean, preg_lower, pwd, staged_action, sug_pwd, uname):
    if not pwd:
        if paso_actual == "password" and preg_clean and not es_orden_inicio and not (etiqueta_u or etiqueta_fn or etiqueta_ln or etiqueta_em):
            es_consulta_ayuda = any(w in preg_lower for w in [
                "recomiendas", "recomienda", "cual pongo", "cuál pongo", "como", "cómo",
                "requisito", "requisitos", "no se", "no sé", "que pongo", "qué pongo",
                "ayuda", "buena o mala", "sirve", "ejemplo", "sugiereme", "sugiéreme",
                "no entiendo", "explica", "explícame", "cual es", "cuál es"
            ])
            if es_consulta_ayuda:
                staged_action["estado"] = "recopilando"
                datos["paso_actual"] = "password"
                card_ayuda_pwd = f"""
                <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px;">
                    <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                        <i class="fas fa-shield-alt me-2"></i> Requisitos y Sugerencia de Contraseña
                    </div>
                    <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 10px;">
                        Para proteger la cuenta del supervisor <strong>{escape(uname)}</strong>, la clave debe tener:
                        <ul style="margin: 6px 0 10px 18px; color: #ffe082;">
                            <li>Más de 8 caracteres.</li>
                            <li>Al menos una letra mayúscula (A-Z).</li>
                            <li>Al menos un símbolo (<strong>#</strong>, <strong>@</strong>, <strong>%</strong> o <strong>&</strong>).</li>
                        </ul>
                    </div>
                    <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(255,202,40,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #fff8e1;">
                        <em>Clave recomendada segura:</em> <code style="color: #ffca28; font-weight: bold; font-size: 1.1em;">{sug_pwd}</code>
                        <div style="margin-top: 4px; font-size: 0.88em; color: #ffe082;">
                            Puedes escribir <strong>"sugerir"</strong> o <strong>"si"</strong> para asignarle esta clave, o escribir tu propia contraseña.
                        </div>
                    </div>
                </div>
                """
                return (False, ["password"], card_ayuda_pwd), pwd

            if any(w in preg_lower for w in ["sugerir", "sugerida", "autogenerar", "automatica", "automática", "la sugerida", "si", "ok", "generar clave", "sugierela", "usar", "acepto"]):
                pwd = sug_pwd
                datos["password"] = pwd
            else:
                cand_pwd = _limpiar_prefijo_conversacional(preg_clean, ["clave", "password", "contrase[ñn]a", "es"])

                palabras_pwd = cand_pwd.split()
                if len(palabras_pwd) > 1 and not any(k in preg_lower for k in ["clave:", "password:", "contraseña:"]):
                    card_p3_rep = f"""
                    <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                        <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                            <i class="fas fa-key me-2"></i> Asignación de Contraseña &bull; Paso 3 de 4
                        </div>
                        <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 8px;">
                            Usuario establecido: <strong style="color: #00e5ff; font-family: monospace; font-size: 1.05em;">{escape(uname)}</strong>
                        </div>
                        <div style="color: #fff; font-size: 0.98em; margin-bottom: 10px;">
                            Por favor ingresa la contraseña para el supervisor (sin espacios) o responde <strong>"sugerir"</strong> para que el sistema le asigne la clave automática recomendada.
                        </div>
                        <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(255,202,40,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #fff8e1;">
                            <em>Clave recomendada:</em> <code style="color: #ffca28; font-weight: bold; font-size: 1.1em;">{sug_pwd}</code>
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "password"
                    return (False, ["password"], card_p3_rep), pwd

                errores_pwd = []
                if len(cand_pwd) <= 8:
                    errores_pwd.append(f"Debe tener <strong>más de 8 caracteres</strong> (tiene {len(cand_pwd)}).")
                if not re.search(r"[A-Z]", cand_pwd):
                    errores_pwd.append("Debe contener al menos una <strong>letra mayúscula (A-Z)</strong>.")
                if not re.search(r"[#@%&]", cand_pwd):
                    errores_pwd.append("Debe contener al menos uno de los símbolos permitidos: <strong>#</strong>, <strong>@</strong>, <strong>%</strong> o <strong>&</strong>.")

                if errores_pwd:
                    lista_err_html = "".join([f"<li style='margin-bottom:4px;'><i class='fas fa-info-circle text-warning me-1'></i> {e}</li>" for e in errores_pwd])
                    msg_pwd = f"""
                    <div style="background: rgba(20, 25, 40, 0.94); border: 1px solid #ffca28; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 4px 15px rgba(255,202,40,0.15);">
                        <div style="color: #ffca28; font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                            <i class="fas fa-shield-alt me-1"></i> Requisitos de Seguridad para la Contraseña
                        </div>
                        <div style="color: #e0f7fa; font-size: 0.95em; margin-bottom: 10px;">
                            La contraseña ingresada para el usuario <strong>{escape(uname)}</strong> requiere cumplir con las siguientes políticas:
                        </div>
                        <ul style="list-style: none; padding-left: 0; color: #ffe082; font-size: 0.92em; margin-bottom: 12px;">
                            {lista_err_html}
                        </ul>
                        <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(255,202,40,0.4); border-radius: 8px; padding: 10px; font-size: 0.92em; color: #fff8e1;">
                            <em>Puedes usar esta contraseña segura sugerida:</em> <code style="color:#ffca28; font-weight:bold; font-size: 1.05em;">{sug_pwd}</code>
                            <div style="margin-top: 4px; font-size: 0.88em; color: #ffe082;">
                                (Escribe tu propia contraseña o responde <strong>"sugerir"</strong> para usar esta clave).
                            </div>
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "password"
                    return (False, ["password_insegura"], msg_pwd), pwd

                pwd = cand_pwd
                datos["password"] = pwd

        if not pwd:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "password"
            card_p3 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-key me-2"></i> Registro de Supervisor &bull; Paso 3 de 4
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 6px;">
                    Usuario establecido: <strong style="color: #00e5ff; font-family: monospace; font-size: 1.05em;">{escape(uname)}</strong>
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 10px;">
                    ¿Qué <strong>contraseña de acceso</strong> deseas asignarle al supervisor?
                </div>
                <div style="background: rgba(0,0,0,0.25); border-left: 3px solid #ffca28; padding: 8px 12px; margin-bottom: 12px; font-size: 0.88em; color: #ffe082;">
                    <strong>Requisitos obligatorios:</strong> más de 8 caracteres, al menos 1 mayúscula (A-Z) y al menos 1 símbolo (<strong>#</strong>, <strong>@</strong>, <strong>%</strong> o <strong>&</strong>).
                </div>
                <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(255,202,40,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #fff8e1;">
                    <em>Clave segura sugerida:</em> <code style="color: #ffca28; font-weight: bold; font-size: 1.1em;">{sug_pwd}</code>
                    <div style="margin-top: 4px; font-size: 0.88em; color: #ffe082;">
                        (Escribe tu propia contraseña o responde <strong>"sugerir"</strong> para que el sistema asigne esta clave segura).
                    </div>
                </div>
            </div>
            """
            return (False, ["password"], card_p3), pwd
    return None, pwd


def _paso_correo(datos, em, es_orden_inicio, etiqueta_fn, etiqueta_ln, etiqueta_pwd, etiqueta_u, paso_actual, preg_clean, preg_lower, staged_action, sug_em):
    if not em:
        if paso_actual == "email" and preg_clean and not es_orden_inicio and not (etiqueta_u or etiqueta_pwd or etiqueta_fn or etiqueta_ln):
            if any(w in preg_lower for w in ["institucional", "el institucional", "si", "ok", "oficial", "de acuerdo", "continuar", "sugerido", "correo institucional", "usar"]):
                em = sug_em
                datos["email"] = em
            else:
                cand_em = _limpiar_prefijo_conversacional(preg_clean, ["correo", "email", "el correo es", "correo electronico", "correo electrónico", "es"])
                if re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", cand_em):
                    em = cand_em
                    datos["email"] = em
                else:
                    msg_em = f"""
                    <div style="background: rgba(20, 25, 40, 0.94); border: 1px solid #ffca28; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 4px 15px rgba(255,202,40,0.15);">
                        <div style="color: #ffca28; font-weight: bold; margin-bottom: 6px;">
                            <i class="fas fa-envelope-open me-1"></i> Formato de Correo Electrónico
                        </div>
                        <div style="color: #e0f7fa; font-size: 0.95em; margin-bottom: 8px;">
                            Indica un correo electrónico válido (ej: <code>usuario@dominio.com</code>) o responde <strong>"institucional"</strong> para asignarle automáticamente <code>{sug_em}</code>.
                        </div>
                    </div>
                    """
                    staged_action["estado"] = "recopilando"
                    datos["paso_actual"] = "email"
                    return (False, ["email_invalido"], msg_em), em

        if not em:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "email"
            card_p4 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-envelope me-2"></i> Registro de Supervisor &bull; Paso 4 de 4
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 8px;">
                    Contraseña configurada con éxito.
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 12px;">
                    Por último, ¿qué <strong>correo electrónico</strong> deseas asignarle al supervisor?
                </div>
                <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(0,229,255,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #b2ebf2;">
                    <em>Correo oficial sugerido:</em> <code style="color: #00e5ff; font-weight: bold; font-size: 1.05em;">{sug_em}</code>
                    <div style="margin-top: 4px; font-size: 0.88em; color: #80deea;">
                        (Responde <strong>"institucional"</strong> para asignarlo automáticamente o ingresa una dirección de correo personal).
                    </div>
                </div>
            </div>
            """
            return (False, ["email"], card_p4), em
    return None, em


def _preparar_pasos_crear_supervisor(staged_action, pregunta="", datos_llm=None):
    staged_action["tipo_accion"] = "crear_supervisor"
    datos = staged_action.setdefault("datos_recolectados", {})

    if datos_llm and isinstance(datos_llm, dict):
        for k in ["first_name", "last_name", "username", "password", "email", "nombre", "apellido", "usuario", "clave", "correo"]:
            v = datos_llm.get(k)
            if v and isinstance(v, str):
                v_clean = v.strip()
                if v_clean.lower() in ["supervisor", "hospitalario", "usuario_supervisor", "...", "clave", "correo", "none", "null"]:
                    continue
                if k in ["first_name", "nombre"] and not datos.get("first_name"):
                    nom_san = _sanitizar_nombre_persona(v_clean)
                    if nom_san:
                        datos["first_name"] = nom_san
                elif k in ["last_name", "apellido"] and not datos.get("last_name"):
                    ape_san = _sanitizar_nombre_persona(v_clean)
                    if ape_san:
                        datos["last_name"] = ape_san
                elif k in ["username", "usuario"] and not datos.get("username"):
                    if v_clean.lower() not in ["supervisor", "supervisores"]:
                        datos["username"] = v_clean
                elif k in ["password", "clave"] and not datos.get("password"):
                    datos["password"] = v_clean
                elif k in ["email", "correo"] and not datos.get("email"):
                    datos["email"] = v_clean

    fn = (datos.get("first_name") or "").strip()
    ln = (datos.get("last_name") or "").strip()
    uname = (datos.get("username") or "").strip()
    pwd = (datos.get("password") or "").strip()
    em = (datos.get("email") or "").strip()
    paso_actual = datos.get("paso_actual", "nombre_apellido")

    preg_clean = pregunta.strip()
    preg_lower = preg_clean.lower()

    etiqueta_fn = False
    cand_fn = _extraer_nlp_parametro(preg_clean, ["nombre", "primer nombre", "se llama", "llamado", "de nombre"], stop_words=["apellido", "apellidos", "usuario", "login", "clave", "password", "correo", "email"])
    if cand_fn and cand_fn.lower() not in ["supervisor", "nuevo", "de", "del"]:
        fn_san = _sanitizar_nombre_persona(cand_fn)
        if fn_san:
            fn = fn_san
            datos["first_name"] = fn
            etiqueta_fn = True

    etiqueta_ln = False
    cand_ln = _extraer_nlp_parametro(preg_clean, ["apellido", "apellidos", "segundo apellido", "de apellido"], stop_words=["usuario", "login", "clave", "password", "correo", "email", "nombre"])
    if cand_ln and cand_ln.lower() not in ["hospitalario", "supervisor"]:
        ln_san = _sanitizar_nombre_persona(cand_ln)
        if ln_san:
            ln = ln_san
            datos["last_name"] = ln
            etiqueta_ln = True

    etiqueta_u = False
    cand_u = _extraer_nlp_parametro(preg_clean, ["usuario", "login", "nombre de usuario", "user"])
    if cand_u and cand_u.lower() not in ["supervisor", "nuevo"]:
        uname = cand_u.lower()
        datos["username"] = uname
        etiqueta_u = True

    etiqueta_pwd = False
    cand_pwd = _extraer_nlp_parametro(preg_clean, ["clave", "password", "contrase[ñn]a"])
    if cand_pwd:
        pwd = cand_pwd
        datos["password"] = pwd
        etiqueta_pwd = True

    etiqueta_em = False
    m_em_raw = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', preg_clean)
    if m_em_raw:
        em = m_em_raw.group(0).strip()
        datos["email"] = em
        etiqueta_em = True
    else:
        cand_em = _extraer_nlp_parametro(preg_clean, ["correo", "email", "correo electronico", "correo electrónico"])
        if cand_em and "@" in cand_em:
            em = cand_em.strip()
            datos["email"] = em
            etiqueta_em = True

    patron_supervisor = re.compile(
        r'\b(?:crear|crea|creemos|registrar|registra|registremos|nuevo|nueva|agregar|agrega|agreguemos|alta|dar\s+de\s+alta)\b.{0,35}\b(?:supervisor|supervisores)\b|'
        r'\b(?:supervisor|supervisores)\b.{0,35}\b(?:crear|crea|creemos|registrar|registra|registremos|nuevo|nueva|agregar|agrega|agreguemos|alta)\b',
        re.IGNORECASE
    )
    es_orden_inicio = bool(patron_supervisor.search(preg_lower))

    if es_orden_inicio:
        for k in ["first_name", "last_name", "username", "password", "email", "sugerencia_username", "sugerencia_password"]:
            datos.pop(k, None)
        fn = ""
        ln = ""
        uname = ""
        pwd = ""
        em = ""
        paso_actual = "nombre_apellido"
        datos["paso_actual"] = "nombre_apellido"

        texto_para_nombre = re.split(r'\b(?:usuario|login|clave|password|contrase[ñn]a|correo|email)\b', preg_clean, flags=re.IGNORECASE)[0]

        if re.search(r'\b(?:apellidos?|de\s+apellidos?)\b', texto_para_nombre, flags=re.IGNORECASE):
            partes = re.split(r'\b(?:apellidos?|de\s+apellidos?)\b', texto_para_nombre, maxsplit=1, flags=re.IGNORECASE)
            fn_cand = _sanitizar_nombre_persona(partes[0])
            ln_cand = _sanitizar_nombre_persona(partes[1])
            if fn_cand:
                fn = fn_cand
                datos["first_name"] = fn
            if ln_cand:
                ln = ln_cand
                datos["last_name"] = ln
        else:
            nombre_total = _sanitizar_nombre_persona(texto_para_nombre)
            tokens = nombre_total.split()
            if len(tokens) >= 2:
                fn = " ".join(tokens[:-1])
                ln = tokens[-1]
                datos["first_name"] = fn
                datos["last_name"] = ln
            elif len(tokens) == 1:
                fn = tokens[0]
                datos["first_name"] = fn

    respuesta, fn, ln = _paso_nombres(datos, es_orden_inicio, fn, ln, paso_actual, preg_clean, staged_action)
    if respuesta is not None:
        return respuesta

    sug_uname = datos.get("sugerencia_username") or _generar_sugerencia_username(fn, ln)
    datos["sugerencia_username"] = sug_uname

    respuesta, uname = _paso_usuario(datos, es_orden_inicio, etiqueta_em, etiqueta_pwd, fn, ln, paso_actual, preg_clean, preg_lower, staged_action, sug_uname, uname)
    if respuesta is not None:
        return respuesta

    sug_pwd = datos.get("sugerencia_password") or _generar_sugerencia_password()
    datos["sugerencia_password"] = sug_pwd

    respuesta, pwd = _paso_contrasena(datos, es_orden_inicio, etiqueta_em, etiqueta_fn, etiqueta_ln, etiqueta_u, paso_actual, preg_clean, preg_lower, pwd, staged_action, sug_pwd, uname)
    if respuesta is not None:
        return respuesta

    sug_em = f"{uname.lower()}@asic.gob.ve"
    respuesta, em = _paso_correo(datos, em, es_orden_inicio, etiqueta_fn, etiqueta_ln, etiqueta_pwd, etiqueta_u, paso_actual, preg_clean, preg_lower, staged_action, sug_em)
    if respuesta is not None:
        return respuesta

    staged_action["tipo_accion"] = "crear_supervisor"
    staged_action["datos_recolectados"] = {
        "first_name": fn,
        "last_name": ln,
        "username": uname,
        "password": pwd,
        "email": em,
    }
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card
