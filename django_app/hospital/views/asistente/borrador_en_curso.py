import re

from django.utils.html import escape

from hospital.servicios.asistente.borradores.catalogo import _validar_y_preparar_borrador_catalogo
from hospital.servicios.asistente.borradores.correo import _preparar_borrador_enviar_correo
from hospital.servicios.asistente.borradores.estatus import _preparar_borrador_cambiar_estatus
from hospital.servicios.asistente.borradores.noticia import _preparar_borrador_noticia
from hospital.servicios.asistente.borradores.respaldo import _preparar_borrador_respaldo
from hospital.servicios.asistente.borradores.supervisor import _preparar_borrador_crear_supervisor
from hospital.servicios.asistente.borradores.trabajador import (
    _validar_y_preparar_borrador_edicion,
    _validar_y_preparar_borrador_registro,
)
from hospital.servicios.asistente.confirmacion import (
    _cancelar_accion_ia,
    _es_cancelacion_explicita,
    _es_confirmacion_explicita,
    _resultado_confirmacion,
)
from hospital.servicios.asistente.texto import _extraer_nlp_parametro, _parsear_fecha_flexible
from hospital.views.asistente.respuestas import responder


def _atender_borrador_en_curso(request, pregunta, staged_act):
    if staged_act and staged_act.get('estado') in ['pendiente_confirmacion', 'recopilando']:
        if _es_cancelacion_explicita(pregunta, staged_act.get('estado')):
            html_canc = _cancelar_accion_ia(request)
            return responder(request, pregunta, html_canc)

        if staged_act.get('estado') == 'pendiente_confirmacion':
            if _es_confirmacion_explicita(pregunta):
                html_res = _resultado_confirmacion(request, staged_act)
                return responder(request, pregunta, html_res)

        if staged_act.get('tipo_accion') == "crear_supervisor":
            _, _, card_sup = _preparar_borrador_crear_supervisor(staged_act, pregunta=pregunta)
            request.session['ia_staged_action'] = staged_act
            request.session.modified = True
            return responder(request, "", card_sup)


def _continuar_borrador(html_acumulado, preg_baja, pregunta, request, staged_act):
    if not staged_act:
        staged_act = {
            "tipo_accion": "crear_trabajador",
            "datos_recolectados": {},
            "estado": "recopilando"
        }

    tipo_act = staged_act.get("tipo_accion", "crear_trabajador")

    if tipo_act == "editar_trabajador":
        es_valido, faltantes, card_o_msg = _validar_y_preparar_borrador_edicion(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if es_valido and card_o_msg:
            html_acumulado = [card_o_msg]

    elif tipo_act == "gestionar_catalogo":
        es_valido, faltantes, card_o_msg = _validar_y_preparar_borrador_catalogo(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if es_valido and card_o_msg:
            html_acumulado = [card_o_msg]

    elif tipo_act == "ejecutar_respaldo":
        _, _, card_o_msg = _preparar_borrador_respaldo(staged_act, motivo=staged_act.get("motivo", "Respaldo asistido"))
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if card_o_msg:
            html_acumulado = [card_o_msg]

    elif tipo_act == "publicar_noticia":
        _, _, card_o_msg = _preparar_borrador_noticia(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if card_o_msg:
            html_acumulado = [card_o_msg]

    elif tipo_act == "cambiar_estatus":
        _, _, card_o_msg = _preparar_borrador_cambiar_estatus(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if card_o_msg:
            html_acumulado = [card_o_msg]

    elif tipo_act == "enviar_correo":
        _, _, card_o_msg = _preparar_borrador_enviar_correo(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if card_o_msg:
            html_acumulado = [card_o_msg]

    elif tipo_act == "crear_supervisor":
        _, _, card_o_msg = _preparar_borrador_crear_supervisor(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        if card_o_msg:
            html_acumulado = [card_o_msg]

    else:
        cand_c = _extraer_nlp_parametro(pregunta, ["c[eé]dula", "cedla", "ci", "n[uú]mero de c[eé]dula", "documento", "identidad"])
        if not cand_c:
            m_raw = re.search(r'\b[vVeE]?[- ]?(\d{5,10})\b', pregunta)
            if m_raw and not any(w in preg_baja for w in ["año", "años", "telefono", "celular", "tlf", "202", "199", "198", "197"]):
                cand_c = m_raw.group(1)
        if cand_c:
            staged_act["datos_recolectados"]["cedula"] = re.sub(r'\D', '', cand_c)

        cand_n = _extraer_nlp_parametro(pregunta, ["nombre", "nombres", "se llama", "llamado", "de nombre", "primer nombre"], stop_words=["apellido", "apellidos", "cedula", "ci", "fecha", "cargo", "estatus", "telefono"])
        if cand_n:
            staged_act["datos_recolectados"]["nombres"] = cand_n.strip().title()

        cand_a = _extraer_nlp_parametro(pregunta, ["apellido", "apellidos", "de apellido"], stop_words=["cedula", "ci", "fecha", "cargo", "estatus", "telefono", "nombre"])
        if cand_a:
            staged_act["datos_recolectados"]["apellidos"] = cand_a.strip().title()

        cand_car = _extraer_nlp_parametro(pregunta, ["cargo", "puesto", "ocupaci[oó]n", "trabaja como", "de cargo", "con el cargo", "el cargo es"], stop_words=["dependencia", "estatus", "tipo", "fecha", "cedula", "ci", "telefono"])
        if cand_car:
            staged_act["datos_recolectados"]["cargo"] = cand_car.strip().title()

        cand_fnac = _extraer_nlp_parametro(pregunta, ["nacimiento", "naci[oó]", "nacid[oa]", "fecha de nacimiento"], stop_words=["ingreso", "cargo", "cedula", "estatus"])
        if cand_fnac:
            f_p = _parsear_fecha_flexible(cand_fnac)
            if f_p:
                staged_act["datos_recolectados"]["fecha_nacimiento"] = str(f_p)

        cand_fing = _extraer_nlp_parametro(pregunta, ["ingreso", "ingres[oó]", "fecha de ingreso", "entr[oó]"], stop_words=["nacimiento", "cargo", "cedula", "estatus"])
        if cand_fing:
            f_p = _parsear_fecha_flexible(cand_fing)
            if f_p:
                staged_act["datos_recolectados"]["fecha_ingreso"] = str(f_p)

        es_valido, faltantes, card_o_msg = _validar_y_preparar_borrador_registro(staged_act, pregunta=pregunta)
        request.session['ia_staged_action'] = staged_act
        if hasattr(request.session, 'modified'):
            request.session.modified = True

        if card_o_msg:
            html_acumulado = [card_o_msg]
        elif not any("ia-action-report-card" in h for h in html_acumulado) and faltantes:
            for h_idx, h_chunk in enumerate(html_acumulado):
                if "queda completo" in h_chunk or "completado exitosamente" in h_chunk:
                    lista_f_html = "".join([f"<li style='margin-bottom:4px;'><i class='fas fa-exclamation-circle text-warning me-2'></i> <strong>{escape(str(f).capitalize())}</strong></li>" for f in faltantes])
                    html_acumulado[h_idx] = f"""
                                            <div style="margin-bottom:20px; padding:18px 20px; background: rgba(0, 229, 255, 0.08); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 12px 12px 0;">
                                                <div style="color: var(--neon-cyan, #00e5ff); font-weight: 600; margin-bottom: 8px; font-size: 1.1em;">
                                                    <i class="fas fa-user-edit"></i> Asistente ASIC &bull; Registro en Progreso
                                                </div>
                                                <div style="color: #e0f7fa; font-size: 1.05em; line-height: 1.7; margin-bottom: 12px;">
                                                    He anotado los nuevos datos. Para preparar la confirmación oficial del expediente, aún requerimos:
                                                </div>
                                                <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(255,193,7,0.3); border-radius: 8px; padding: 12px 16px;">
                                                    <div style="color: #ffc107; font-weight: bold; font-size: 0.9em; margin-bottom: 8px;">
                                                        <i class="fas fa-tasks me-1"></i> CAMPOS OBLIGATORIOS FALTANTES:
                                                    </div>
                                                    <ul style="list-style: none; padding-left: 0; margin-bottom: 0; color: #fff; font-size: 0.95em;">
                                                        {lista_f_html}
                                                    </ul>
                                                </div>
                                            </div>
                                            """
    return html_acumulado
