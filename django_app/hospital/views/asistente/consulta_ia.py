import logging
import re
import traceback

from django.utils.html import escape

from hospital.cache.cifrada import guardar_cifrado
from hospital.nucleo.json_rapido import de_json
from hospital.servicios.asistente.prompts import _construir_prompt
from hospital.servicios.asistente.proveedor_ia import (
    _extraer_json_tareas,
    _markdown_seguro,
    _texto_plano_ia,
    ejecutar_llamada_ia,
)
from hospital.servicios.asistente.resumenes.personal import _generar_reporte_descargas
from hospital.servicios.asistente.resumenes.sistema import (
    _verificar_salud_catalogos,
    obtener_resumen_bunker_respaldo,
    obtener_resumen_moderacion_comentarios,
    obtener_resumen_monitor_fallas,
    obtener_resumen_notificaciones,
)
from hospital.servicios.asistente.texto import _extraer_resumen_plano
from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.servicios.reportes.grafica import obtener_data_grafica
from hospital.servicios.reportes.masivo import obtener_data_reporte_masivo
from hospital.views.asistente.borrador_en_curso import _continuar_borrador
from hospital.views.asistente.tareas import (
    _tarea_borrador,
    _tarea_buscar,
    _tarea_constancia,
    _tarea_conversacion,
    _tarea_diagrama,
    _tarea_estadistica,
    _tarea_expediente,
    _tarea_grafica,
    _tarea_listar,
    _tarea_nomina,
)

logger = logging.getLogger(__name__)


def _consultar_a_la_ia(API_KEY, ENDPOINT, IA_MODEL, cache_key_ia, contexto_borrador, historial_contexto, pregunta, request, respuesta_final):
    try:
        contexto_catalogo, contexto_seguridad_notif, pregunta_limpia, system_prompt = _construir_prompt(pregunta)

        user_prompt = f"""{historial_contexto}
{contexto_borrador}
{contexto_catalogo}
{contexto_seguridad_notif}
Consulta del usuario:
<consulta_usuario>
{pregunta_limpia}
</consulta_usuario>
JSON de intenciones:"""

        texto_ia, error_red = ejecutar_llamada_ia(
            endpoint=ENDPOINT,
            prompt=user_prompt,
            api_key=API_KEY,
            model=IA_MODEL,
            system_prompt=system_prompt,
        )
        if error_red:
            respuesta_final = f"<p style='color:#ff4d4d;'>{escape(error_red)}</p>"
        elif texto_ia:
            logger.info(f"[CHATBOT] Respuesta IA recibida ({len(texto_ia)} caracteres).")
            tareas = _extraer_json_tareas(texto_ia)

            _cache_local = {}

            def _obtener_trabajadores():
                if "trabajadores" not in _cache_local:
                    buscador_data = obtener_data_buscador_universal()
                    _cache_local["trabajadores"] = de_json(buscador_data["trabajadores_json"])
                return _cache_local["trabajadores"]

            def _obtener_reporte_masivo():
                if "reporte_masivo" not in _cache_local:
                    _cache_local["reporte_masivo"] = obtener_data_reporte_masivo()
                return _cache_local["reporte_masivo"]

            def _obtener_datos_grafica():
                if "datos_grafica" not in _cache_local:
                    _cache_local["datos_grafica"] = obtener_data_grafica()
                return _cache_local["datos_grafica"]

            html_acumulado = []

            if not tareas:
                clean_text = re.sub(r'```(?:json)?\s*', '', texto_ia).replace("```", "").strip()
                html_text = _markdown_seguro(clean_text)
                html_acumulado.append(f"""
                            <div class="ia-respuesta-libre" style="margin-bottom:20px; padding:18px 20px; background: var(--bg-surface, #f8fafc); border: 1px solid var(--border-subtle, #e2e8f0); border-left: 4px solid var(--accent, #1a348a); border-radius: 0 12px 12px 0;">
                                <div style="color: var(--accent, #1a348a); font-weight: 600; margin-bottom: 8px; font-size: 1.05em;">
                                    <i class="fas fa-robot"></i> Asistente ASIC
                                </div>
                                <div style="color: var(--text-main, #0f172a); font-size: 1.02em; line-height: 1.7;">
                                    {html_text}
                                </div>
                            </div>
                            """)
            else:
                for t_json in tareas:
                    if not isinstance(t_json, dict):
                        continue
                    tipo = t_json.get("tipo")
                    saludo = _texto_plano_ia(t_json.get("saludo", "Resultado:"))
                    t_json["saludo"] = saludo

                    if tipo == "accion_borrador":
                        _tarea_borrador(html_acumulado, pregunta, request, t_json)

                    elif tipo == "monitor_fallas":
                        data_fallas = obtener_resumen_monitor_fallas()
                        html_acumulado.append(data_fallas.get("html", "<p>Sin datos del monitor de fallas.</p>"))

                    elif tipo == "notificaciones":
                        data_notif = obtener_resumen_notificaciones()
                        html_acumulado.append(data_notif.get("html", "<p>Sin notificaciones pendientes.</p>"))

                    elif tipo == "constancia":
                        _tarea_constancia(html_acumulado, pregunta, t_json)

                    elif tipo == "expediente":
                        _tarea_expediente(html_acumulado, pregunta, t_json)

                    elif tipo == "bunker":
                        data_bunker = obtener_resumen_bunker_respaldo()
                        html_acumulado.append(data_bunker.get("html", "<p>Sin datos del búnker.</p>"))

                    elif tipo == "moderar_comentarios":
                        data_com = obtener_resumen_moderacion_comentarios()
                        html_acumulado.append(data_com.get("html", "<p>Sin comentarios recientes.</p>"))

                    elif tipo == "nomina":
                        _tarea_nomina(html_acumulado, pregunta, t_json)

                    elif tipo in ["reporte_exportar", "exportar", "reporte_excel", "reporte_pdf"]:
                        filtro_rep = t_json.get("filtro") or t_json.get("tipo_reporte")
                        card_rep = _generar_reporte_descargas(filtro=filtro_rep, saludo=saludo)
                        html_acumulado.append(card_rep)

                    elif tipo in ["catalogo", "verificar_catalogo", "salud_catalogo", "cargos_funciones"]:
                        card_cat = _verificar_salud_catalogos()
                        html_acumulado.append(card_cat)

                    elif tipo in ["conversacion", "saludo", "respuesta", "mensaje", "explicacion"] or ("mensaje" in t_json and tipo != "estadistica"):
                        _tarea_conversacion(html_acumulado, saludo, t_json)

                    elif tipo == "listar" or (tipo == "buscar" and not (t_json.get("termino") or "").strip()):
                        _tarea_listar(html_acumulado, saludo, _obtener_trabajadores())

                    elif tipo == "buscar":
                        _tarea_buscar(html_acumulado, saludo, t_json, _obtener_trabajadores())

                    elif tipo == "estadistica":
                        _tarea_estadistica(_obtener_datos_grafica(), html_acumulado, _obtener_reporte_masivo(), saludo, t_json)

                    elif tipo == "grafica":
                        _tarea_grafica(_obtener_datos_grafica(), html_acumulado, saludo, t_json, _obtener_trabajadores())

                    elif tipo == "diagrama":
                        _tarea_diagrama(html_acumulado, saludo, t_json)

            if not html_acumulado:
                clean_text = re.sub(r'```(?:json)?\s*', '', texto_ia).replace("```", "").strip()
                html_acumulado.append(f"""
                            <div class="ia-respuesta-libre" style="margin-bottom:15px; padding:18px; background: var(--bg-surface, #f8fafc); border: 1px solid var(--border-subtle, #e2e8f0); border-left: 4px solid var(--accent, #1a348a); border-radius: 0 10px 10px 0; color: var(--text-main, #0f172a); font-size: 1.02em; line-height: 1.7;">
                                <i class="fas fa-robot" style="color: var(--accent, #1a348a); margin-right:8px;"></i> {_markdown_seguro(clean_text)}
                            </div>
                            """)

            staged_act = request.session.get('ia_staged_action')
            preg_baja = pregunta.lower()
            es_intento_registro = any(w in preg_baja for w in [
                "registra", "registro", "agregar trabajador", "nuevo trabajador",
                "fecha de nacimiento", "nacio", "nació", "cargo vigilante", "cargo "
            ]) and not any(w in preg_baja for w in [
                "editar", "modificar", "actualizar", "cambiar", "respaldo", "bunker",
                "noticia", "comunicado", "comentario", "estatus", "nomina", "nómina",
                "prestaciones", "correo", "email", "supervisor", "excel", "pdf", "exportar"
            ])

            if staged_act or es_intento_registro:
                html_acumulado = _continuar_borrador(html_acumulado, preg_baja, pregunta, request, staged_act)

            respuesta_final = "".join(html_acumulado)

            is_error = (
                not respuesta_final
                or "color:#ff4d4d" in respuesta_final
                or "color:red" in respuesta_final
                or "Error" in respuesta_final
            )
            borrador_final = request.session.get('ia_staged_action')
            if respuesta_final and not is_error:
                if not borrador_final and "data-token=" not in respuesta_final:
                    guardar_cifrado(cache_key_ia, respuesta_final, timeout=60*60*24)
                resumen_plano = _extraer_resumen_plano(respuesta_final)
                if resumen_plano and not (borrador_final and borrador_final.get("tipo_accion") == "crear_supervisor"):
                    hist_actual = request.session.get('ia_chat_history', [])
                    hist_actual.append({"usuario": pregunta, "asistente": resumen_plano})
                    request.session['ia_chat_history'] = hist_actual[-4:]
                    if hasattr(request.session, 'modified'):
                        request.session.modified = True
        else:
            respuesta_final = """
                        <div class="ia-friendly-error mb-4" style="background: rgba(25, 20, 10, 0.92); border: 2px solid #ffb300; border-radius: 16px; padding: 22px; box-shadow: 0 8px 30px rgba(255, 179, 0, 0.2);">
                            <div style="display: flex; align-items: center; margin-bottom: 12px; gap: 12px;">
                                <div style="background: rgba(255, 179, 0, 0.2); width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: #ffb300; font-size: 1.3em;">
                                    <i class="fas fa-satellite-dish"></i>
                                </div>
                                <div>
                                    <h6 style="color: #ffb300; margin: 0; font-weight: 700; font-size: 1.1em;">
                                        Pausa Temporal de Conexión con la IA
                                    </h6>
                                    <span style="color: #b0bec5; font-size: 0.85em;">El proveedor no envió respuesta en esta interacción</span>
                                </div>
                            </div>
                            <div style="color: #ffebee; font-size: 0.98em; line-height: 1.6; margin-bottom: 16px;">
                                Los motores de inteligencia artificial se encuentran momentáneamente congestionados o sin cuota disponible.
                                Puedes intentar nuevamente tu consulta en unos segundos, o bien usar los accesos directos del sistema.
                            </div>
                            <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                                <a href="/trabajadores/listar/" class="btn btn-sm btn-outline-info" style="border-radius: 20px; padding: 5px 16px; font-weight: 600; text-decoration: none;">
                                    <i class="fas fa-users me-1"></i> Lista de Personal
                                </a>
                                <a href="/buscar_trabajador_articulo/" class="btn btn-sm btn-outline-warning" style="border-radius: 20px; padding: 5px 16px; font-weight: 600; text-decoration: none;">
                                    <i class="fas fa-file-contract me-1"></i> Constancias
                                </a>
                            </div>
                        </div>
                        """
    except Exception as e:
        traceback.print_exc()
        detalles_error = str(e)
        respuesta_final = f"""
                    <div class="ia-friendly-error mb-4" style="background: rgba(25, 12, 18, 0.92); border: 2px solid #ff5252; border-radius: 16px; padding: 22px; box-shadow: 0 8px 30px rgba(255, 82, 82, 0.25);">
                        <div style="display: flex; align-items: center; margin-bottom: 12px; gap: 12px;">
                            <div style="background: rgba(255, 82, 82, 0.2); width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: #ff5252; font-size: 1.3em;">
                                <i class="fas fa-stethoscope"></i>
                            </div>
                            <div>
                                <h6 style="color: #ff5252; margin: 0; font-weight: 700; font-size: 1.1em;">
                                    Asistente ASIC &bull; Detalle en la Operación
                                </h6>
                                <span style="color: #b0bec5; font-size: 0.85em;">Diagnóstico Amigable del Sistema</span>
                            </div>
                        </div>
                        <div style="color: #ffebee; font-size: 0.98em; line-height: 1.6; margin-bottom: 16px;">
                            No te preocupes, la base de datos y el sistema siguen funcionando con normalidad. Ocurrió un detalle puntual al procesar esta solicitud:
                            <div style="background: rgba(0,0,0,0.35); border-left: 3px solid #ff5252; padding: 10px 14px; margin: 10px 0; border-radius: 4px; font-family: monospace; font-size: 0.9em; color: #ffcdd2;">
                                {escape(detalles_error if detalles_error else 'Consulta no completada por contingencia temporal de procesamiento.')}
                            </div>
                            <strong>¿Qué puedes hacer?</strong>
                            <ul style="margin: 8px 0 0 0; padding-left: 20px; color: #eceff1; font-size: 0.93em;">
                                <li>Verifica que los datos indicados (cédula, nombres o parámetros) sean correctos.</li>
                                <li>Reformula tu consulta de manera directa (ej: <em>"Buscar cédula 12345678"</em>, <em>"Liquidación de María Pérez"</em>).</li>
                                <li>O utiliza los módulos directos desde el menú principal.</li>
                            </ul>
                        </div>
                        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                            <a href="/consultas-ia/" class="btn btn-sm btn-outline-light" style="border-radius: 20px; padding: 5px 16px; font-weight: 600; text-decoration: none;">
                                <i class="fas fa-redo me-1"></i> Nueva Consulta
                            </a>
                            <a href="/trabajadores/listar/" class="btn btn-sm btn-outline-info" style="border-radius: 20px; padding: 5px 16px; font-weight: 600; text-decoration: none;">
                                <i class="fas fa-users me-1"></i> Ver Personal
                            </a>
                        </div>
                    </div>
                    """
    return respuesta_final
