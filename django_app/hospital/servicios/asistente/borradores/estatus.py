import re
import secrets

from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_estatus
from hospital.models import Trabajador
from hospital.servicios.asistente.busqueda import _buscar_trabajador_por_identificador
from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html
from hospital.servicios.asistente.texto import _extraer_nlp_parametro, _limpiar_prefijo_conversacional


def _preparar_borrador_cambiar_estatus(staged_action, pregunta="", datos_llm=None):
    datos = datos_llm or staged_action.setdefault("datos_recolectados", {})
    t_id = datos.get("trabajador_id") or staged_action.get("trabajador_id")
    trabajador = None
    if t_id:
        trabajador = Trabajador.objects.filter(id=t_id).first()

    if not trabajador:
        term = datos.get("termino") or datos.get("cedula") or datos.get("nombre")
        if not term:
            term_nlp = _extraer_nlp_parametro(pregunta, ["trabajador", "funcionario", "empleado", "a", "al", "para"], stop_words=["a", "en", "estatus", "por", "motivo", "como"])
            term = term_nlp or pregunta
        trabajador = _buscar_trabajador_por_identificador(term)
        if not trabajador and pregunta:
            m_c = re.search(r'\b\d{6,10}\b', pregunta)
            if m_c:
                trabajador = _buscar_trabajador_por_identificador(m_c.group(0))

    if not trabajador:
        staged_action["estado"] = "recopilando"
        return False, ["trabajador_no_identificado"], "No logré identificar a qué trabajador deseas cambiarle el estatus. Por favor indica su nombre completo o cédula."

    nuevo_est = (datos.get("nuevo_estatus") or datos.get("estatus") or "").lower().strip()
    if not nuevo_est:
        p_low = (pregunta or "").lower()
        for e in ["activo", "reposo", "jubilado", "egresado", "suspendido", "incapacitado", "fallecido"]:
            if e in p_low:
                nuevo_est = e
                break

    if not nuevo_est:
        staged_action["estado"] = "recopilando"
        staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
        return False, ["nuevo_estatus"], f"Identifiqué al trabajador <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> (C.I: {escape(str(trabajador.cedula))}, Estatus actual: <strong>{escape(trabajador.estatus.upper())}</strong>). ¿A cuál nuevo estatus deseas cambiarlo? (Activo, Reposo, Jubilado, Egresado, Suspendido, Incapacitado, Fallecido)."

    if trabajador.estatus.lower() == nuevo_est:
        staged_action["estado"] = "cancelado"
        return False, ["mismo_estatus"], f"El trabajador <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> ya se encuentra en estatus <strong>{escape(nuevo_est.upper())}</strong>. No es necesario realizar ningún cambio."

    motivo = (datos.get("motivo") or datos.get("motivo_egreso") or "").strip()
    p_low = (pregunta or "").lower()

    if not motivo:
        motivo_cand = _extraer_nlp_parametro(pregunta, ["motivo", "causa", "raz[oó]n", "por motivo de", "debido a", "diagn[oó]stico", "por"], es_bloque_texto=True)
        if motivo_cand and len(motivo_cand) >= 4 and not any(motivo_cand.lower().startswith(x) for x in ["favor", "hola", "asistente", "cambiar", "cambio"]):
            motivo = motivo_cand
        elif staged_action.get("estado") == "recopilando" and pregunta:
            cand_resp = _limpiar_prefijo_conversacional(pregunta, ["motivo", "causa", "raz[oó]n", "por", "debido a", "diagn[oó]stico", "es"])
            if len(cand_resp) >= 4 and not any(w in p_low for w in ["cambiar estatus", "cambio de estatus", "reposo", "egresado", "jubilado", "suspendido", "incapacitado", "fallecido"]):
                motivo = cand_resp

    errores_est = validar_estatus(nuevo_est, "x")
    if errores_est:
        staged_action["estado"] = "recopilando"
        return False, list(errores_est), html_errores(errores_est)

    if nuevo_est == "activo":
        motivo = motivo or "Reincorporación laboral activa y reanudación de funciones"
    elif nuevo_est == "reposo":
        if not motivo or any(g in motivo.lower() for g in ["solicitado vía", "cambio a estatus", "reposo solicitado"]):
            staged_action["estado"] = "recopilando"
            staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
            staged_action["datos_recolectados"]["nuevo_estatus"] = "reposo"
            return False, ["motivo_reposo"], f"Para colocar a <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> en <strong>REPOSO MÉDICO</strong>, se requiere el diagnóstico o causa médica y los días otorgados. Por favor indícame el motivo médico."
    elif nuevo_est == "egresado":
        if not motivo or any(g in motivo.lower() for g in ["solicitado vía", "cambio a estatus"]):
            staged_action["estado"] = "recopilando"
            staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
            staged_action["datos_recolectados"]["nuevo_estatus"] = "egresado"
            return False, ["motivo_egreso"], f"Para procesar el <strong>EGRESO</strong> de <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong>, indícame por favor la causa de desincorporación (ej: renuncia voluntaria, fin de contrato, despido justificado)."
    elif nuevo_est == "jubilado":
        if not motivo or any(g in motivo.lower() for g in ["solicitado vía", "cambio a estatus"]):
            staged_action["estado"] = "recopilando"
            staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
            staged_action["datos_recolectados"]["nuevo_estatus"] = "jubilado"
            return False, ["motivo_jubilacion"], f"Para tramitar la <strong>JUBILACIÓN</strong> de <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong>, indícame la resolución ministerial o causal de jubilación (años de servicio cumplidos o edad reglamentaria)."
    elif nuevo_est == "incapacitado":
        if not motivo or any(g in motivo.lower() for g in ["solicitado vía", "cambio a estatus"]):
            staged_action["estado"] = "recopilando"
            staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
            staged_action["datos_recolectados"]["nuevo_estatus"] = "incapacitado"
            return False, ["motivo_incapacidad"], f"Para registrar la <strong>INCAPACIDAD</strong> de <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong>, indícame por favor el dictamen del IVSS o diagnóstico médico laboral."
    elif nuevo_est == "suspendido":
        if not motivo or any(g in motivo.lower() for g in ["solicitado vía", "cambio a estatus"]):
            staged_action["estado"] = "recopilando"
            staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
            staged_action["datos_recolectados"]["nuevo_estatus"] = "suspendido"
            return False, ["motivo_suspension"], f"Para registrar la <strong>SUSPENSIÓN</strong> de <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong>, indícame la causa administrativa o medida disciplinaria correspondiente."
    elif nuevo_est == "fallecido":
        if not motivo or any(g in motivo.lower() for g in ["solicitado vía", "cambio a estatus"]):
            staged_action["estado"] = "recopilando"
            staged_action["datos_recolectados"]["trabajador_id"] = trabajador.id
            staged_action["datos_recolectados"]["nuevo_estatus"] = "fallecido"
            return False, ["motivo_fallecido"], f"Para asentar el estatus <strong>FALLECIDO</strong> de <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong>, indícame la fecha de defunción o causa asentada en el acta médica."

    staged_action["tipo_accion"] = "cambiar_estatus"
    staged_action["datos_recolectados"] = {
        "trabajador_id": trabajador.id,
        "trabajador_nombre": f"{trabajador.nombres} {trabajador.apellidos}".strip(),
        "trabajador_cedula": trabajador.cedula,
        "estatus_anterior": trabajador.estatus,
        "nuevo_estatus": nuevo_est,
        "motivo": motivo,
    }
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card
