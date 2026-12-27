import re
import secrets

from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_correo_destino
from hospital.models import ClientSettings
from hospital.servicios.asistente.busqueda import _buscar_trabajador_por_identificador
from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html
from hospital.servicios.asistente.texto import _extraer_nlp_parametro, _limpiar_prefijo_conversacional


def _preparar_borrador_enviar_correo(staged_action, pregunta="", datos_llm=None):
    staged_action["tipo_accion"] = "enviar_correo"
    datos = staged_action.setdefault("datos_recolectados", {})

    cfg = ClientSettings.objects.first()
    if not cfg or not cfg.smtp_email or not cfg.smtp_password_encrypted:
        return False, ["smtp_no_configurado"], """
        <div class="ia-alert-card mb-4" style="background: rgba(25, 20, 10, 0.94); border: 2px solid #ffb300; border-radius: 16px; padding: 22px; box-shadow: 0 8px 30px rgba(255, 179, 0, 0.25);">
            <div style="display:flex; align-items:center; gap:14px; margin-bottom:12px;">
                <div style="background: rgba(255, 179, 0, 0.2); width: 46px; height: 46px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: #ffb300; font-size: 1.4em;">
                    <i class="fas fa-envelope-open-text"></i>
                </div>
                <div>
                    <h6 style="color: #ffb300; margin: 0; font-weight: 700; font-size: 1.15em;">
                        Servidor SMTP No Configurado
                    </h6>
                    <span style="color: #b0bec5; font-size: 0.85em;">Emisión de Correos Oficiales Inactiva</span>
                </div>
            </div>
            <div style="color: #fff; font-size: 0.98em; line-height: 1.6; margin-bottom: 16px;">
                El sistema no cuenta actualmente con credenciales válidas de correo saliente (SMTP). Para poder redactar y enviar correos institucionales mediante el Asistente IA, debes configurarlo primero en el menú del sistema:
                <ol style="margin: 10px 0; padding-left: 20px; color: #ffe082; font-size: 0.93em;">
                    <li>Accede a <strong>Ajustes del Sistema</strong>.</li>
                    <li>Ingresa la cuenta de correo Gmail institucional emisora (ej: <code>hospital@gmail.com</code>).</li>
                    <li>Ingresa la <strong>Contraseña de Aplicación de 16 caracteres</strong> generada en la seguridad de tu cuenta Google.</li>
                </ol>
            </div>
            <div style="display:flex; gap:10px; flex-wrap:wrap;">
                <a href="/ajustes/servicios/" class="btn btn-warning" style="font-weight: 700; color: #1a202c; border-radius: 20px; padding: 7px 22px; text-decoration: none;">
                    <i class="fas fa-cog me-1"></i> Configurar SMTP en Ajustes del Sistema
                </a>
            </div>
        </div>
        """

    if datos_llm and isinstance(datos_llm, dict):
        for k in ["destinatario_correo", "correo", "email", "destinatario_nombre", "nombre", "asunto", "mensaje", "cuerpo"]:
            v = datos_llm.get(k)
            if v and isinstance(v, str):
                v_clean = v.strip()
                if v_clean.lower() in ["comunicado institucional asic / cdi", "...", "null", "none"]:
                    continue
                if k in ["destinatario_correo", "correo", "email"] and not datos.get("destinatario_correo"):
                    datos["destinatario_correo"] = v_clean
                elif k in ["destinatario_nombre", "nombre"] and not datos.get("destinatario_nombre"):
                    datos["destinatario_nombre"] = v_clean
                elif k == "asunto" and not datos.get("asunto"):
                    datos["asunto"] = v_clean
                elif k in ["mensaje", "cuerpo"] and not datos.get("mensaje"):
                    datos["mensaje"] = v_clean

    destinatario_correo = (datos.get("destinatario_correo") or "").strip()
    destinatario_nom = (datos.get("destinatario_nombre") or "").strip()
    asunto = (datos.get("asunto") or "").strip()
    mensaje = (datos.get("mensaje") or "").strip()
    paso_actual = datos.get("paso_actual", "destinatario")

    preg_clean = pregunta.strip()
    preg_lower = preg_clean.lower()
    patron_correo = re.compile(
        r'\b(?:enviar|envia|enviemos|mandar|manda|mandemos|redactar|redacta|redactemos|emitir|emite|escribir|escribe)\b.{0,30}\b(?:correo|correos|email|emails|mensaje\s+institucional)\b|'
        r'\b(?:correo|correos|email|emails)\b.{0,30}\b(?:enviar|envia|enviemos|mandar|manda|mandemos|redactar|redacta|redactemos)\b',
        re.IGNORECASE
    )
    es_orden_inicio = bool(patron_correo.search(preg_lower))

    if es_orden_inicio:
        for k in ["destinatario_correo", "destinatario_nombre", "asunto", "mensaje"]:
            datos.pop(k, None)
        destinatario_correo = ""
        destinatario_nom = ""
        asunto = ""
        mensaje = ""
        paso_actual = "destinatario"
        datos["paso_actual"] = "destinatario"

    m_email = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', preg_clean)
    if m_email and not destinatario_correo:
        destinatario_correo = m_email.group(0)
        datos["destinatario_correo"] = destinatario_correo

    cand_dest_nlp = _extraer_nlp_parametro(preg_clean, ["para", "destinatario", "enviar a", "env[ií]ale a", "al correo"], stop_words=["asunto", "sobre", "mensaje", "cuerpo", "con el tema"])
    if cand_dest_nlp and not destinatario_correo and "@" in cand_dest_nlp:
        destinatario_correo = cand_dest_nlp
        datos["destinatario_correo"] = destinatario_correo

    cand_asunto_nlp = _extraer_nlp_parametro(preg_clean, ["asunto", "sobre", "con el tema", "de asunto", "tema"], stop_words=["mensaje", "cuerpo", "contenido", "diciendo"])
    if cand_asunto_nlp and not asunto:
        asunto = cand_asunto_nlp.capitalize()
        datos["asunto"] = asunto

    cand_cuerpo_nlp = _extraer_nlp_parametro(preg_clean, ["mensaje", "cuerpo", "contenido", "diciendo", "texto"], es_bloque_texto=True)
    if cand_cuerpo_nlp and not mensaje:
        mensaje = cand_cuerpo_nlp
        datos["mensaje"] = mensaje

    if not destinatario_correo:
        trabajador = None
        if not es_orden_inicio:
            id_limpio = _limpiar_prefijo_conversacional(preg_clean, ["para", "destinatario", "enviaselo a", "envíale a", "el correo es", "es"])
            trabajador = _buscar_trabajador_por_identificador(id_limpio)
            if not trabajador:
                m_c = re.search(r'\b\d{6,10}\b', preg_clean)
                if m_c:
                    trabajador = _buscar_trabajador_por_identificador(m_c.group(0))

        if trabajador and trabajador.correo and "@" in trabajador.correo:
            destinatario_correo = trabajador.correo.strip()
            destinatario_nom = f"{trabajador.nombres} {trabajador.apellidos}".strip()
            datos["destinatario_correo"] = destinatario_correo
            datos["destinatario_nombre"] = destinatario_nom
            paso_actual = "asunto"
            datos["paso_actual"] = "asunto"

        if not destinatario_correo:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "destinatario"
            card_p1 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-paper-plane me-2"></i> Emisión de Correo Oficial &bull; Paso 1 de 3
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 10px;">
                    ¿A quién deseas enviar el correo? Indica el <strong>nombre del trabajador</strong>, su <strong>número de cédula</strong> o escribe directamente su <strong>dirección de correo electrónico</strong>.
                </div>
            </div>
            """
            return False, ["destinatario_correo"], card_p1

    if not asunto:
        if preg_clean and not es_orden_inicio and paso_actual == "asunto":
            cand_a = _limpiar_prefijo_conversacional(preg_clean, ["el asunto es", "asunto", "sobre", "con el tema", "de asunto", "es"])
            if len(cand_a) >= 3:
                asunto = cand_a.capitalize()
                datos["asunto"] = asunto
                paso_actual = "mensaje"
                datos["paso_actual"] = "mensaje"
            else:
                msg_err = """
                <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                    <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                        <i class="fas fa-exclamation-triangle me-1"></i> Asunto muy corto
                    </div>
                    <div style="color: #ffebee; font-size: 0.95em;">
                        El asunto del correo debe tener al menos 3 caracteres. Por favor indica el asunto.
                    </div>
                </div>
                """
                staged_action["estado"] = "recopilando"
                datos["paso_actual"] = "asunto"
                return False, ["asunto_corto"], msg_err
        else:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "asunto"
            card_p2 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-envelope-open-text me-2"></i> Emisión de Correo Oficial &bull; Paso 2 de 3
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 6px;">
                    Destinatario: <strong style="color: #fff; font-size: 1.05em;">{escape(destinatario_nom or destinatario_correo)}</strong> &lt;{escape(destinatario_correo)}&gt;
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 8px;">
                    ¿Cuál es el <strong>Asunto</strong> oficial del correo?
                </div>
            </div>
            """
            return False, ["asunto"], card_p2

    if not mensaje:
        if preg_clean and not es_orden_inicio and paso_actual == "mensaje":
            cand_m = _limpiar_prefijo_conversacional(preg_clean, ["el mensaje es", "mensaje", "cuerpo", "texto", "dice", "diciendo que", "diciendo", "es"])
            if len(cand_m) >= 6:
                mensaje = cand_m
                datos["mensaje"] = mensaje
            else:
                msg_err = """
                <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                    <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                        <i class="fas fa-exclamation-triangle me-1"></i> Mensaje muy breve
                    </div>
                    <div style="color: #ffebee; font-size: 0.95em;">
                        Por favor escribe el mensaje completo que deseas transmitir (al menos 6 caracteres).
                    </div>
                </div>
                """
                staged_action["estado"] = "recopilando"
                datos["paso_actual"] = "mensaje"
                return False, ["mensaje_corto"], msg_err
        else:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "mensaje"
            card_p3 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-pen-fancy me-2"></i> Emisión de Correo Oficial &bull; Paso 3 de 3
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 4px;">
                    Destinatario: <strong style="color: #fff;">{escape(destinatario_nom or destinatario_correo)}</strong> &lt;{escape(destinatario_correo)}&gt;
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 8px;">
                    Asunto: <strong style="color: #ffca28;">{escape(asunto)}</strong>
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 8px;">
                    ¿Cuál es el <strong>Mensaje o cuerpo</strong> del correo institucional?
                </div>
            </div>
            """
            return False, ["mensaje"], card_p3

    if not validar_correo_destino(destinatario_correo):
        datos.pop("destinatario_correo", None)
        staged_action["estado"] = "recopilando"
        staged_action.pop("token", None)
        return False, ["destinatario_correo"], html_errores({"destinatario_correo": "Ingrese una dirección de correo válida."})

    staged_action["datos_recolectados"] = {
        "smtp_email": cfg.smtp_email,
        "destinatario_correo": destinatario_correo,
        "destinatario_nombre": destinatario_nom or destinatario_correo,
        "asunto": asunto,
        "mensaje": mensaje,
    }
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card
