import re

from hospital.servicios.asistente.borradores.correo import _preparar_borrador_enviar_correo
from hospital.servicios.asistente.borradores.estatus import _preparar_borrador_cambiar_estatus
from hospital.servicios.asistente.borradores.noticia import _preparar_borrador_noticia
from hospital.servicios.asistente.borradores.respaldo import _preparar_borrador_respaldo
from hospital.servicios.asistente.borradores.supervisor import _preparar_borrador_crear_supervisor
from hospital.servicios.asistente.busqueda import _buscar_trabajador_por_identificador
from hospital.servicios.asistente.resumenes.personal import (
    _calcular_prestaciones_y_nomina,
    _generar_reporte_constancias,
    _generar_reporte_descargas,
    _generar_resumen_expediente,
)
from hospital.servicios.asistente.resumenes.sistema import (
    _verificar_salud_catalogos,
    obtener_resumen_bunker_respaldo,
    obtener_resumen_moderacion_comentarios,
    obtener_resumen_monitor_fallas,
    obtener_resumen_notificaciones,
)
from hospital.servicios.asistente.texto import normalizar_texto
from hospital.views.asistente.respuestas import responder_borrador, responder_y_recordar


def _respuesta_directa(request, pregunta, staged_act):
    p_normal = normalizar_texto(pregunta).lower()
    tokens_preg = set(re.findall(r'\b\w+\b', p_normal))

    saludos_directos = {
        "hola", "buenas", "buenos dias", "buenos días", "buenas tardes", "buenas noches",
        "saludos", "epale", "épale", "hey", "hola buenas", "hola asistente", "hola bot",
        "hola asic", "que tal", "qué tal", "como estas", "cómo estás", "como te va", "cómo te va"
    }
    es_saludo_puro = (
        p_normal in saludos_directos or
        (tokens_preg.issubset({"hola", "buenas", "dias", "días", "tardes", "noches", "saludos", "epale", "épale", "hey", "asistente", "bot", "asic", "amigo", "como", "cómo", "estas", "estás", "que", "qué", "tal"}) and len(tokens_preg) <= 4 and bool(tokens_preg.intersection({"hola", "buenas", "saludos", "epale", "épale", "hey"})))
    )
    if es_saludo_puro and not staged_act:
        html_saludo = (
            "<div class='ia-greeting-card' style='padding: 16px 20px; background: rgba(13, 22, 36, 0.85); border-left: 4px solid #6EE7B7; border-radius: 8px; color: #e6eef6; line-height: 1.6;'>"
                    "<div style='font-weight: 700; font-size: 1.05rem; color: #6EE7B7; margin-bottom: 6px;'>"
                    "<i class='fas fa-robot mr-2'></i>¡Hola! Soy el Asistente Inteligente del Sistema ASIC."
                    "</div>"
                    "<p style='margin-bottom: 12px; color: #cbd5e1; font-size: 0.95rem;'>"
                    "Puedo ayudarte a consultar información hospitalaria, gestionar personal, generar gráficas, constancias y respaldos. ¿Qué deseas hacer hoy?"
                    "</p>"
                    "<div style='display: flex; flex-wrap: wrap; gap: 8px;'>"
                    "<span class='badge' style='background: rgba(110, 231, 183, 0.15); color: #6EE7B7; border: 1px solid rgba(110, 231, 183, 0.3); padding: 6px 10px; border-radius: 6px; cursor: pointer;' onclick=\"document.getElementById('inputPregunta').value='¿Cuántos trabajadores activos hay?'; document.getElementById('btnPreguntar').click();\">"
                    "Personal activo</span>"
                    "<span class='badge' style='background: rgba(124, 58, 237, 0.2); color: #c4b5fd; border: 1px solid rgba(124, 58, 237, 0.35); padding: 6px 10px; border-radius: 6px; cursor: pointer;' onclick=\"document.getElementById('inputPregunta').value='Ver monitor de seguridad'; document.getElementById('btnPreguntar').click();\">"
                    "Monitor seguridad</span>"
                    "<span class='badge' style='background: rgba(59, 130, 246, 0.15); color: #93c5fd; border: 1px solid rgba(59, 130, 246, 0.3); padding: 6px 10px; border-radius: 6px; cursor: pointer;' onclick=\"document.getElementById('inputPregunta').value='Graficar trabajadores por estatus'; document.getElementById('btnPreguntar').click();\">"
                    "Gráfica estatus</span>"
                    "<span class='badge' style='background: rgba(234, 179, 8, 0.15); color: #fde047; border: 1px solid rgba(234, 179, 8, 0.3); padding: 6px 10px; border-radius: 6px; cursor: pointer;' onclick=\"document.getElementById('inputPregunta').value='Consultar búnker de respaldos'; document.getElementById('btnPreguntar').click();\">"
                    "Respaldos</span>"
                    "</div>"
                    "</div>"
        )
        return responder_y_recordar(request, pregunta, html_saludo, "¡Hola! Soy el Asistente Inteligente del Sistema ASIC. ¿En qué puedo ayudarte hoy?")

    agradecimientos = {"gracias", "muchas gracias", "vale gracias", "ok gracias", "listo gracias", "gracias asistente", "excelente gracias", "perfecto gracias", "muchisimas gracias", "muchísimas gracias"}
    if (p_normal in agradecimientos or (tokens_preg.issubset({"gracias", "muchas", "ok", "vale", "asistente", "muchisimas", "muchísimas"}) and "gracias" in tokens_preg)) and not staged_act:
        html_gracias = (
            "<div style='padding: 14px 18px; background: rgba(13, 22, 36, 0.85); border-left: 4px solid #10B981; border-radius: 8px; color: #e6eef6; font-size: 0.95rem;'>"
                    "<i class='fas fa-check-circle mr-2' style='color: #10B981;'></i>¡Con mucho gusto! Quedo a tu disposición para cualquier consulta u operación en el sistema ASIC."
                    "</div>"
        )
        return responder_y_recordar(request, pregunta, html_gracias, "¡Con mucho gusto! Quedo a tu disposición.")
    frases_fallas = [
        "monitor de fallas", "monitor de seguridad", "fuerza bruta", "ips bloqueadas",
        "fallas del sistema", "errores del sistema", "incidentes de seguridad", "registro de fallas",
        "registro de seguridad", "ataques al sistema"
    ]
    es_consulta_fallas = (
        any(f in p_normal for f in frases_fallas) or
        ("fallas" in tokens_preg and any(w in tokens_preg for w in {"monitor", "sistema", "hospital", "ver", "hay", "mostrar", "consultar", "revisar", "estado", "cuales", "como"})) or
        ("seguridad" in tokens_preg and any(w in tokens_preg for w in {"monitor", "incidentes", "eventos", "alertas", "auditoria", "estado", "ver"}))
    )
    if es_consulta_fallas and not staged_act:
        data_f = obtener_resumen_monitor_fallas()
        html_fallas = data_f.get("html", "")
        return responder_y_recordar(request, pregunta, html_fallas, f"Reporte de seguridad: {data_f.get('criticos_hoy', 0)} críticos hoy, {data_f.get('ips_bloqueadas', 0)} IPs bloqueadas.")

    frases_notif = [
        "ver notificaciones", "hay notificaciones", "notificaciones pendientes",
        "centro de notificaciones", "bandeja de notificaciones", "alertas pendientes",
        "mis notificaciones", "notificaciones del sistema"
    ]
    es_consulta_notif = (
        any(f in p_normal for f in frases_notif) or
        (tokens_preg.intersection({"notificaciones", "notificacion", "alertas", "alerta"}) and any(w in tokens_preg for w in {"ver", "hay", "mostrar", "pendientes", "revisar", "nuevas", "ultimas", "consultar", "cuales", "cuantas"}))
    )
    if es_consulta_notif and not staged_act:
        data_n = obtener_resumen_notificaciones()
        html_notif = data_n.get("html", "")
        return responder_y_recordar(request, pregunta, html_notif, f"Centro de notificaciones: {data_n.get('no_leidas', 0)} no leídas de {data_n.get('total', 0)} totales.")

    es_consulta_bunker = any(f in p_normal for f in ["bunker", "búnker", "estado del bunker", "respaldos del sistema", "copia de seguridad", "ultimo respaldo", "último respaldo"])
    es_disparo_respaldo = any(f in p_normal for f in ["haz un respaldo", "crear respaldo", "iniciar respaldo", "generar respaldo", "respaldo de emergencia", "respaldo ahora", "hacer respaldo"])

    if es_disparo_respaldo and not staged_act:
        staged_act = {}
        _, _, card_resp = _preparar_borrador_respaldo(staged_act, motivo="Respaldo solicitado vía Asistente IA")
        return responder_borrador(request, pregunta, staged_act, card_resp)

    if es_consulta_bunker and not staged_act:
        data_bunker = obtener_resumen_bunker_respaldo()
        html_bunker = data_bunker.get("html", "")
        return responder_y_recordar(request, pregunta, html_bunker, f"Búnker de respaldos: {data_bunker.get('total', 0)} respaldos almacenados ({data_bunker.get('espacio_mb', 0)} MB).")

    es_consulta_comentarios = any(f in p_normal for f in ["moderar comentarios", "moderacion de comentarios", "comentarios del portal", "comentarios de noticias", "revisar comentarios", "ultimos comentarios"])
    if es_consulta_comentarios and not staged_act:
        data_mod = obtener_resumen_moderacion_comentarios()
        html_mod = data_mod.get("html", "")
        return responder_y_recordar(request, pregunta, html_mod, f"Moderación del portal: {data_mod.get('total', 0)} comentarios auditados.")

    es_consulta_constancia = any(w in p_normal for w in ["constancia", "constancias", "certificado", "planilla de trabajo", "descargar planilla"]) and not any(w in p_normal for w in ["registra", "nuevo trabajador", "agregar"])
    if es_consulta_constancia and not staged_act:
        t_encontrado = _buscar_trabajador_por_identificador(pregunta)
        if not t_encontrado:
            m_c = re.search(r'\b\d{6,10}\b', pregunta)
            if m_c:
                t_encontrado = _buscar_trabajador_por_identificador(m_c.group(0))
        if t_encontrado:
            html_const = _generar_reporte_constancias(t_encontrado)
            return responder_y_recordar(request, pregunta, html_const, f"Se generó el enlace de constancias y certificados oficiales para {t_encontrado.nombres} {t_encontrado.apellidos}.")

    es_consulta_expediente = any(w in p_normal for w in ["expediente", "expedientes", "salud ocupacional", "dotacion", "talla de", "talla bata", "talla zapato", "carga familiar", "cargas familiares"]) and not any(w in p_normal for w in ["registra", "nuevo trabajador", "agregar", "editar"])
    if es_consulta_expediente and not staged_act:
        t_encontrado = _buscar_trabajador_por_identificador(pregunta)
        if not t_encontrado:
            m_c = re.search(r'\b\d{6,10}\b', pregunta)
            if m_c:
                t_encontrado = _buscar_trabajador_por_identificador(m_c.group(0))
        if t_encontrado:
            html_exp = _generar_resumen_expediente(t_encontrado)
            return responder_y_recordar(request, pregunta, html_exp, f"Se consultó el expediente digital y salud ocupacional de {t_encontrado.nombres} {t_encontrado.apellidos}.")

    es_consulta_nomina = any(w in p_normal for w in ["prestaciones", "liquidacion", "liquidación", "tabulador", "cuanto cobra", "cuánto cobra", "cuanto gana", "cuánto gana", "sueldo de", "masa salarial", "nomina de", "nómina de", "nomina general", "nómina general"])
    if es_consulta_nomina and not staged_act:
        card_nom = _calcular_prestaciones_y_nomina(termino=pregunta)
        return responder_y_recordar(request, pregunta, card_nom, "Se calculó el reporte de nómina y prestaciones sociales según LOTTT.")

    es_consulta_export = any(w in p_normal for w in ["reporte excel", "reportes excel", "descargar excel", "exportar a excel", "exportar trabajadores", "excel de trabajadores", "reportes en excel", "exportar fichas", "reporte de personal en excel", "descargar pdf de seguridad", "exportar en excel"])
    if es_consulta_export:
        card_exp = _generar_reporte_descargas(filtro=pregunta)
        return responder_y_recordar(request, pregunta, card_exp, "Se generó el panel de descargas oficiales en Excel y PDF.")

    patron_correo = re.compile(
        r'\b(?:enviar|envia|enviemos|mandar|manda|mandemos|redactar|redacta|redactemos|emitir|emite|escribir|escribe)\b.{0,30}\b(?:correo|correos|email|emails|mensaje\s+institucional)\b|'
                r'\b(?:correo|correos|email|emails)\b.{0,30}\b(?:enviar|envia|enviemos|mandar|manda|mandemos|redactar|redacta|redactemos)\b',
        re.IGNORECASE
    )
    es_disparo_correo = bool(patron_correo.search(p_normal)) or any(w in p_normal for w in ["enviar correo", "mandar correo", "redactar correo", "enviar un correo", "mandar un correo"])
    if es_disparo_correo:
        staged_act = {}
        _, _, card_cor = _preparar_borrador_enviar_correo(staged_act, pregunta=pregunta)
        return responder_borrador(request, pregunta, staged_act, card_cor)

    patron_noticia = re.compile(
        r'\b(?:crear|crea|creemos|publicar|publica|publiquemos|redactar|redacta|redactemos|nueva|nuevo|difundir)\b.{0,30}\b(?:noticia|noticias|comunicado|comunicados|aviso|avisos)\b|'
                r'\b(?:noticia|noticias|comunicado|comunicados|aviso|avisos)\b.{0,30}\b(?:crear|crea|creemos|publicar|publica|publiquemos|redactar|redacta|redactemos|nueva|nuevo|difundir)\b',
        re.IGNORECASE
    )
    es_disparo_noticia = bool(patron_noticia.search(p_normal)) or any(w in p_normal for w in ["publicar noticia", "crear noticia", "redactar noticia", "nueva noticia", "nuevo comunicado", "publicar comunicado", "difundir noticia"])
    if es_disparo_noticia:
        staged_act = {}
        _, _, card_not = _preparar_borrador_noticia(staged_act, pregunta=pregunta)
        return responder_borrador(request, pregunta, staged_act, card_not)

    patron_estatus = re.compile(
        r'\b(?:cambiar|cambia|cambiemos|pasar|pasa|pasemos|poner|pon|pongamos)\b.{0,25}\b(?:estatus|estado|reposo|jubilad[oa]|egresad[oa]|suspendid[oa]|incapacitad[oa]|fallecid[oa]|activ[oa])\b|'
                r'\b(?:jubilar|egresar|suspender|reactivar)\s+(?:a\s+)?',
        re.IGNORECASE
    )
    es_disparo_estatus = bool(patron_estatus.search(p_normal)) or any(w in p_normal for w in ["cambiar estatus", "cambiar de estatus", "poner en reposo", "pasar a reposo", "pasar a jubilado", "jubilar a", "egresar a", "suspender a", "reactivar a"])
    if es_disparo_estatus:
        staged_act = {}
        _, _, card_est = _preparar_borrador_cambiar_estatus(staged_act, pregunta=pregunta)
        return responder_borrador(request, pregunta, staged_act, card_est)

    patron_respaldo = re.compile(
        r'\b(?:hacer|crear|ejecutar|realizar|generar)\b.{0,25}\b(?:respaldo|copia\s+de\s+seguridad|backup|bunker|búnker)\b|'
                r'\b(?:respaldo|copia\s+de\s+seguridad|bunker|búnker)\b.{0,25}\b(?:del\s+sistema|de\s+seguridad|ahora|inmediato|asistido)\b',
        re.IGNORECASE
    )
    es_disparo_respaldo = bool(patron_respaldo.search(p_normal)) or any(w in p_normal for w in ["hacer respaldo", "ejecutar respaldo", "crear respaldo", "respaldo del sistema", "copia de seguridad", "crear bunker"])
    if es_disparo_respaldo:
        staged_act = {}
        _, _, card_resp = _preparar_borrador_respaldo(staged_act, motivo=f"Solicitado vía Asistente IA ({pregunta[:50]})")
        return responder_borrador(request, pregunta, staged_act, card_resp)

    patron_supervisor = re.compile(
        r'\b(?:crear|crea|creemos|registrar|registra|registremos|nuevo|nueva|agregar|agrega|agreguemos|alta|dar\s+de\s+alta)\b.{0,35}\b(?:supervisor|supervisores)\b|'
                r'\b(?:supervisor|supervisores)\b.{0,35}\b(?:crear|crea|creemos|registrar|registra|registremos|nuevo|nueva|agregar|agrega|agreguemos|alta)\b',
        re.IGNORECASE
    )
    es_disparo_supervisor = bool(patron_supervisor.search(p_normal)) or any(w in p_normal for w in ["crear supervisor", "registrar supervisor", "nuevo supervisor", "agregar supervisor"])
    if es_disparo_supervisor:
        staged_act = {}
        _, _, card_sup = _preparar_borrador_crear_supervisor(staged_act, pregunta=pregunta)
        return responder_borrador(request, pregunta, staged_act, card_sup)

    es_disparo_catalogos = any(w in p_normal for w in ["diagnostico de cargos", "diagnóstico de cargos", "salud de catalogos", "salud de catálogos", "verificar catalogos", "verificar catálogos", "cargos sin grado", "cargos sin funciones", "estado de cargos", "estado del plantel", "catalogo de cargos", "catálogo de cargos"])
    if es_disparo_catalogos:
        card_cat = _verificar_salud_catalogos()
        return responder_y_recordar(request, pregunta, card_cat, "Se realizó el diagnóstico de coherencia y salud de catálogos institucionales.")
