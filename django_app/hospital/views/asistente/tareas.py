from collections import Counter
import re
import secrets
import time

from django.utils.html import escape

from hospital.nucleo.json_rapido import a_json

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
from hospital.servicios.asistente.busqueda import _buscar_trabajador_por_identificador
from hospital.servicios.asistente.proveedor_ia import _markdown_seguro
from hospital.servicios.asistente.resumenes.personal import (
    _calcular_prestaciones_y_nomina,
    _generar_reporte_constancias,
    _generar_resumen_expediente,
)
from hospital.servicios.asistente.texto import calcular_similitud_fuzzy, normalizar_texto


CAMPO_MAP = {
    "cedula": "cedula",
    "correo": "correo",
    "telefono": "telefono",
    "cargo": "cargo_nombre",
    "edad": "edad",
    "ubicacion": "ubicacion_fisica",
    "apellidos": "apellidos",
    "nombres": "nombres",
    "funciones": "funciones_descripcion",
    "grado_instruccion": "grado_instruccion_nombre",
    "dependencia": "dependencia",
    "sexo": "sexo_display",
    "fecha_ingreso": "fecha_ingreso_str",
    "años_servicio": "años_servicio",
    "estatus": "estatus",
    "tipo_personal": "tipo_personal",
}


def _tarea_borrador(html_acumulado, pregunta, request, t_json):
    tipo_acc = t_json.get("tipo_accion") or "crear_trabajador"
    staged = request.session.get('ia_staged_action')
    if not staged or staged.get("tipo_accion") != tipo_acc:
        staged = {
            "tipo_accion": tipo_acc,
            "datos_recolectados": {},
            "estado": "recopilando"
        }
    staged["tipo_accion"] = tipo_acc
    nuevos_datos = t_json.get("datos", {})
    if isinstance(nuevos_datos, dict):
        for k, v in nuevos_datos.items():
            if v is not None and str(v).strip() != "":
                staged.setdefault("datos_recolectados", {})[k] = v

    if tipo_acc == "editar_trabajador":
        if t_json.get("cedula"):
            staged["cedula"] = t_json.get("cedula")
        es_valido, faltantes, card_o_msg = _validar_y_preparar_borrador_edicion(staged, pregunta=pregunta)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    elif tipo_acc == "gestionar_catalogo":
        if t_json.get("entidad"):
            staged["entidad"] = t_json.get("entidad")
        if t_json.get("operacion"):
            staged["operacion"] = t_json.get("operacion")
        staged["datos_catalogo"] = staged.get("datos_recolectados", {})
        es_valido, faltantes, card_o_msg = _validar_y_preparar_borrador_catalogo(staged, pregunta=pregunta)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    elif tipo_acc == "ejecutar_respaldo":
        motivo = t_json.get("motivo") or "Respaldo de emergencia solicitado vía Asistente IA"
        _, _, card_o_msg = _preparar_borrador_respaldo(staged, motivo=motivo)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    elif tipo_acc == "publicar_noticia":
        datos_noticia = t_json.get("datos", {})
        _, _, card_o_msg = _preparar_borrador_noticia(staged, pregunta=pregunta, datos_llm=datos_noticia)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    elif tipo_acc == "cambiar_estatus":
        datos_est = t_json.get("datos", {})
        _, _, card_o_msg = _preparar_borrador_cambiar_estatus(staged, pregunta=pregunta, datos_llm=datos_est)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    elif tipo_acc == "enviar_correo":
        datos_correo = t_json.get("datos", {})
        _, _, card_o_msg = _preparar_borrador_enviar_correo(staged, pregunta=pregunta, datos_llm=datos_correo)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    elif tipo_acc == "crear_supervisor":
        datos_sup = t_json.get("datos", {})
        _, _, card_o_msg = _preparar_borrador_crear_supervisor(staged, pregunta=pregunta, datos_llm=datos_sup)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True
        html_acumulado.append(card_o_msg)

    else:
        es_valido, faltantes, card_o_msg = _validar_y_preparar_borrador_registro(staged, pregunta=pregunta)
        request.session['ia_staged_action'] = staged
        if hasattr(request.session, 'modified'):
            request.session.modified = True

        if es_valido or card_o_msg:
            html_acumulado.append(card_o_msg)
        else:
            msg_llm = t_json.get("mensaje") or ""
            lista_faltantes_html = "".join([f"<li style='margin-bottom:6px;'><i class='fas fa-exclamation-circle text-warning me-2'></i> <strong>{escape(str(f).capitalize())}</strong></li>" for f in faltantes])
            html_acumulado.append(f"""
                                            <div style="margin-bottom:20px; padding:18px 20px; background: rgba(0, 229, 255, 0.08); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 12px 12px 0;">
                                                <div style="color: var(--neon-cyan, #00e5ff); font-weight: 600; margin-bottom: 8px; font-size: 1.1em;">
                                                    <i class="fas fa-user-edit"></i> Asistente ASIC &bull; Registro en Progreso
                                                </div>
                                                <div style="color: #e0f7fa; font-size: 1.05em; line-height: 1.7; margin-bottom: 12px;">
                                                    {_markdown_seguro(msg_llm) if msg_llm else "He anotado los datos suministrados. Para preparar la confirmación del expediente, aún requerimos:"}
                                                </div>
                                                <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(255,193,7,0.3); border-radius: 8px; padding: 12px 16px;">
                                                    <div style="color: #ffc107; font-weight: bold; font-size: 0.9em; margin-bottom: 8px;">
                                                        <i class="fas fa-tasks me-1"></i> CAMPOS OBLIGATORIOS FALTANTES:
                                                    </div>
                                                    <ul style="list-style: none; padding-left: 0; margin-bottom: 0; color: #fff; font-size: 0.95em;">
                                                        {lista_faltantes_html}
                                                    </ul>
                                                </div>
                                            </div>
                                            """)


def _tarea_constancia(html_acumulado, pregunta, t_json):
    term = (t_json.get("termino") or pregunta).strip()
    t_obj = _buscar_trabajador_por_identificador(term)
    if not t_obj:
        m_c = re.search(r'\b\d{6,10}\b', term)
        if m_c:
            t_obj = _buscar_trabajador_por_identificador(m_c.group(0))
    if t_obj:
        card_c = _generar_reporte_constancias(t_obj, tipo_solicitado=t_json.get("tipo_constancia", "todas"))
        html_acumulado.append(card_c)
    else:
        html_acumulado.append(f"""
                                        <div style='color:#ffc107; border:1px solid rgba(255,193,7,0.4); background: rgba(255,193,7,0.05); padding:15px; border-radius:8px; margin-bottom:15px;'>
                                            <i class="fas fa-exclamation-circle"></i> No se encontró al trabajador '{escape(term)}' para emitir sus constancias. Por favor indica su nombre completo o cédula.
                                        </div>
                                        """)


def _tarea_expediente(html_acumulado, pregunta, t_json):
    term = (t_json.get("termino") or pregunta).strip()
    t_obj = _buscar_trabajador_por_identificador(term)
    if not t_obj:
        m_c = re.search(r'\b\d{6,10}\b', term)
        if m_c:
            t_obj = _buscar_trabajador_por_identificador(m_c.group(0))
    if t_obj:
        card_e = _generar_resumen_expediente(t_obj)
        html_acumulado.append(card_e)
    else:
        html_acumulado.append(f"""
                                        <div style='color:#ffc107; border:1px solid rgba(255,193,7,0.4); background: rgba(255,193,7,0.05); padding:15px; border-radius:8px; margin-bottom:15px;'>
                                            <i class="fas fa-exclamation-circle"></i> No se encontró el expediente del trabajador '{escape(term)}'. Por favor verifica la cédula o nombre.
                                        </div>
                                        """)


def _tarea_nomina(html_acumulado, pregunta, t_json):
    term = (t_json.get("termino") or t_json.get("cedula") or pregunta).strip()
    subtipo = t_json.get("subtipo") or t_json.get("tipo_consulta") or "prestaciones"
    card_nom = _calcular_prestaciones_y_nomina(termino=term, consulta_tipo=subtipo)
    html_acumulado.append(card_nom)


def _tarea_conversacion(html_acumulado, saludo, t_json):
    mensaje_texto = t_json.get("mensaje") or t_json.get("texto") or saludo
    html_acumulado.append(f"""
                                    <div style="margin-bottom:20px; padding:18px 20px; background: rgba(0, 229, 255, 0.08); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 12px 12px 0; box-shadow: 0 4px 15px rgba(0,0,0,0.2);">
                                        <div style="color: var(--neon-cyan, #00e5ff); font-weight: 600; margin-bottom: 8px; font-size: 1.1em;">
                                            <i class="fas fa-robot"></i> Asistente ASIC
                                        </div>
                                        <div style="color: #e0f7fa; font-size: 1.05em; line-height: 1.7;">
                                            {_markdown_seguro(mensaje_texto)}
                                        </div>
                                    </div>
                                    """)


def _tarea_listar(html_acumulado, saludo, todos_trabajadores):
    total_t = len(todos_trabajadores)
    saludo_txt = saludo or "Listado de Personal:"
    limite = min(total_t, 30)

    filas_html = []
    for t in todos_trabajadores[:limite]:
        carg = t.get('cargo_nombre', '-')
        if not carg or carg == "-":
            carg = "Sin cargo"
        est = (t.get('estatus') or 'Activo').capitalize()
        badge_color = "#28a745" if "activ" in est.lower() else "#ffc107"
        filas_html.append(f"""
                                        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
                                            <td style="padding: 10px; font-weight: 600; color: #fff;">{t.get('nombres','')} {t.get('apellidos','')}</td>
                                            <td style="padding: 10px; color: #ccc;">{t.get('cedula', '-')}</td>
                                            <td style="padding: 10px; color: #00e5ff;">{carg}</td>
                                            <td style="padding: 10px;"><span style="background: {badge_color}33; color: {badge_color}; padding: 3px 8px; border-radius: 12px; font-size: 0.85em; font-weight: bold; border: 1px solid {badge_color};">{est}</span></td>
                                        </tr>
                                        """)

    aviso_mas = ""
    if total_t > limite:
        aviso_mas = f"<p style='color: #888; font-size: 0.9em; margin-top: 10px; text-align: right;'><i class='fas fa-info-circle'></i> Mostrando {limite} de {total_t} trabajadores registrados.</p>"

    html_acumulado.append(f"""
                                    <div style="margin-bottom: 25px;">
                                        <div style="margin-bottom: 12px; color: var(--neon-cyan, #00e5ff); font-size: 1.15em; font-weight: bold;">
                                            <i class="fas fa-users"></i> {saludo_txt} (Total: {total_t})
                                        </div>
                                        <div style="overflow-x: auto; background: rgba(0,0,0,0.25); border-radius: 12px; border: 1px solid rgba(255,255,255,0.1); padding: 10px;">
                                            <table style="width: 100%; text-align: left; border-collapse: collapse;">
                                                <thead>
                                                    <tr style="border-bottom: 2px solid rgba(0,229,255,0.3); color: #00e5ff; font-size: 0.9em; text-transform: uppercase;">
                                                        <th style="padding: 10px;">Nombre y Apellido</th>
                                                        <th style="padding: 10px;">Cédula</th>
                                                        <th style="padding: 10px;">Cargo</th>
                                                        <th style="padding: 10px;">Estatus</th>
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {''.join(filas_html)}
                                                </tbody>
                                            </table>
                                            {aviso_mas}
                                        </div>
                                    </div>
                                    """)


def _tarea_buscar(html_acumulado, saludo, t_json, todos_trabajadores):
    raw_query = (t_json.get("termino") or "").strip()
    query_clean = normalizar_texto(raw_query).lower()
    pedidos = set(t_json.get("datos_pedidos", []))
    mostrar_todo = "todo" in pedidos or not pedidos

    resultados = []
    cedula_map = {str(t.get('cedula', '')).strip(): t for t in todos_trabajadores if t.get('cedula')}
    if raw_query in cedula_map:
        resultados.append(cedula_map[raw_query])

    if not resultados and query_clean:
        por_nombre = []
        por_cargo = []
        por_estatus = []
        for t in todos_trabajadores:
            nombre_completo = normalizar_texto(f"{t.get('nombres','')} {t.get('apellidos','')}").lower()
            cargo_norm = normalizar_texto(t.get('cargo_nombre', '')).lower()
            estatus_norm = normalizar_texto(t.get('estatus', '')).lower()

            if query_clean in nombre_completo:
                por_nombre.append(t)
            elif query_clean in cargo_norm:
                por_cargo.append(t)
            elif query_clean in estatus_norm or estatus_norm in query_clean:
                por_estatus.append(t)

            if len(por_nombre) >= 10:
                break
        resultados = por_nombre or por_cargo or por_estatus

    es_coincidencia_fuzzy = False
    if not resultados and query_clean:
        candidatos_con_puntaje = []
        tokens_raw = [tok for tok in re.split(r'\s+', query_clean) if tok]
        tokens_query = [t for t in tokens_raw if len(t) > 1 and t not in ('dr', 'dra', 'lic', 'sr', 'sra', 'de', 'del', 'la', 'los', 'el', 'las')]
        if not tokens_query:
            tokens_query = tokens_raw

        for t in todos_trabajadores:
            nombre_completo = normalizar_texto(f"{t.get('nombres','')} {t.get('apellidos','')}").lower()
            cargo_norm = normalizar_texto(t.get('cargo_nombre', '')).lower()
            estatus_norm = normalizar_texto(t.get('estatus', '')).lower()

            tokens_nombre = [tok for tok in re.split(r'\s+', nombre_completo) if tok]
            sims_nombre = []
            for tq in tokens_query:
                max_sim_n = max([calcular_similitud_fuzzy(tq, tn) for tn in tokens_nombre], default=0.0)
                sims_nombre.append(max_sim_n)
            score_nombre = sum(sims_nombre) / len(sims_nombre) if sims_nombre else 0.0

            tokens_cargo = [tok for tok in re.split(r'\s+', cargo_norm) if tok]
            sims_cargo = []
            for tq in tokens_query:
                max_sim_c = max([calcular_similitud_fuzzy(tq, tc) for tc in tokens_cargo], default=0.0)
                sims_cargo.append(max_sim_c)
            score_cargo = sum(sims_cargo) / len(sims_cargo) if sims_cargo else 0.0

            score_estatus = 0.9 if any(calcular_similitud_fuzzy(tq, estatus_norm) >= 0.8 for tq in tokens_query) else 0.0

            best_score = max(score_nombre, score_cargo, score_estatus)
            if best_score >= 0.72:
                candidatos_con_puntaje.append((best_score, t))

        if candidatos_con_puntaje:
            candidatos_con_puntaje.sort(key=lambda x: x[0], reverse=True)
            top_score = candidatos_con_puntaje[0][0]
            resultados = [c[1] for c in candidatos_con_puntaje if c[0] >= (top_score - 0.15)][:6]
            es_coincidencia_fuzzy = True

    if resultados:
        if es_coincidencia_fuzzy:
            html_acumulado.append(f"""
                                            <div style="margin-bottom:12px;">
                                                <span style="background:rgba(0,229,255,0.12); border:1px solid var(--neon-cyan, #00e5ff); color:#00e5ff; padding:4px 12px; border-radius:20px; font-size:0.85em; font-weight:600;">
                                                    <i class="fas fa-spell-check me-1"></i> Búsqueda fonética inteligente: coincidencia aproximada para "{escape(raw_query)}"
                                                </span>
                                            </div>
                                            """)

        if len(resultados) == 1:
            principal = resultados[0]
            subtitulo = principal.get('cargo_nombre', 'Sin cargo')
            if subtitulo == "-" or not subtitulo:
                subtitulo = "Sin cargo"

            nombre_completo = f"{principal.get('nombres','')} {principal.get('apellidos','')}".strip()
            intro = f"{escape(saludo)} Para <strong>{escape(nombre_completo)}</strong> encontré lo siguiente:"
            html_acumulado.append(
                f"<div style='margin-bottom:10px; color:#aaa; font-style:italic;'>{intro}</div>"
            )

            li = []
            if mostrar_todo:
                for display, json_key in CAMPO_MAP.items():
                    valor = principal.get(json_key)
                    if valor and valor != "-" and valor != "N/A":
                        li.append(f"<li><b>{escape(display.replace('_', ' ').capitalize())}:</b> {escape(str(valor))}</li>")
            else:
                for campo in pedidos:
                    json_key = CAMPO_MAP.get(campo)
                    if json_key:
                        valor = principal.get(json_key, "N/A")
                        if valor and valor != "-":
                            li.append(f"<li><b>{escape(campo.replace('_', ' ').capitalize())}:</b> {escape(str(valor))}</li>")
                    else:
                        valor = principal.get(campo)
                        if valor:
                            li.append(f"<li><b>{escape(campo.replace('_', ' ').capitalize())}:</b> {escape(str(valor))}</li>")

            if not li:
                li.append("<li>No hay información adicional disponible.</li>")

            html_acumulado.append(f"""
                                            <div style="margin-bottom:20px; border-left:5px solid #00cfd5; padding-left:15px; background: rgba(0, 207, 213, 0.05); border-radius: 0 8px 8px 0; padding-top:10px; padding-bottom:10px;">
                                                <h3 style="color:#00cfd5; margin:0;">{escape(principal.get('nombres',''))} {escape(principal.get('apellidos',''))}</h3>
                                                <small style="color: #ccc; display:block; margin-bottom:10px;">{escape(subtitulo)}</small>
                                                <ul style="list-style:none; padding:0; color:white; font-size:1.1em; line-height:1.8;">{"".join(li)}</ul>
                                            </div>""")
        else:
            filas_coincidencias = []
            for r in resultados:
                carg = r.get('cargo_nombre', '-')
                if not carg or carg == "-":
                    carg = "Sin cargo"
                nom_r = escape(f"{r.get('nombres','')} {r.get('apellidos','')}")
                ced_r = escape(str(r.get('cedula','-')))
                carg_r = escape(str(carg))
                est_r = escape(str(r.get('estatus','Activo')))
                filas_coincidencias.append(f"""
                                                <div style="margin-bottom:10px; padding:12px; border:1px solid rgba(255,255,255,0.1); border-radius:8px; background:rgba(0,0,0,0.3); display:flex; justify-content:space-between; align-items:center;">
                                                    <div>
                                                        <strong style="color:#00e5ff; font-size:1.05em;"><i class="fas fa-user"></i> {nom_r}</strong>
                                                        <div style="color:#aaa; font-size:0.9em; margin-top:3px;">C.I: {ced_r} &bull; Cargo: {carg_r}</div>
                                                    </div>
                                                    <span style="color:#28a745; font-size:0.85em; font-weight:bold; border:1px solid #28a745; padding:2px 8px; border-radius:10px;">{est_r}</span>
                                                </div>
                                                """)
            html_acumulado.append(f"""
                                            <div style="margin-bottom:20px;">
                                                <div style="margin-bottom:12px; color:var(--neon-cyan, #00e5ff); font-size:1.1em; font-weight:bold;">
                                                    <i class="fas fa-search"></i> Coincidencias encontradas para "{escape(raw_query)}" ({len(resultados)}):
                                                </div>
                                                {''.join(filas_coincidencias)}
                                            </div>
                                            """)
    else:
        html_acumulado.append(f"""
                                        <div style='color:#ffc107; border:1px solid rgba(255,193,7,0.4); background: rgba(255,193,7,0.05); padding:15px; border-radius:8px; margin-bottom:15px;'>
                                            <i class="fas fa-exclamation-circle"></i> No se encontraron trabajadores asociados a <b>"{escape(raw_query)}"</b>.
                                        </div>""")


def _tarea_estadistica(datos_grafica, html_acumulado, reporte_masivo, saludo, t_json):
    clave_original = t_json.get("clave", "total").lower().strip()
    sinonimos = {
        "activo": "activos",
        "active": "activos",
        "total_activos": "activos",
        "egresado": "egresados",
        "jubilado": "jubilados",
        "fallecido": "fallecidos",
        "incapacitado": "incapacitados",
        "reposo": "reposo",
        "suspendido": "suspendidos",
        "total": "total",
    }
    clave = sinonimos.get(clave_original, clave_original)

    valor = None
    if clave == "total":
        valor = reporte_masivo.get("total_trabajadores")
    elif clave in ["activos", "egresados", "jubilados", "fallecidos", "incapacitados", "reposo", "suspendidos"]:
        valor = datos_grafica.get(clave)

    if valor is None:
        valor = "No disponible"

    html_acumulado.append(f"""
                                    <div style="margin-bottom:15px; padding:15px; background: rgba(0, 229, 255, 0.06); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 8px 8px 0;">
                                        <div style="color:var(--neon-cyan, #00e5ff); font-weight:bold; font-size:1.1em; margin-bottom:6px;">{escape(saludo)}</div>
                                        <p style="font-size:1.25em; color:white; margin:0;">El dato solicitado es: <strong style="color:var(--neon-cyan, #00e5ff);">{escape(str(valor))}</strong></p>
                                    </div>
                                    """)


def _tarea_grafica(datos_grafica, html_acumulado, saludo, t_json, todos_trabajadores):
    tipo_grafica = (t_json.get("tipo_grafica") or "doughnut").lower().strip()
    if tipo_grafica not in ["doughnut", "bar", "pie", "line", "polarArea"]:
        tipo_grafica = "doughnut"
    metrica = (t_json.get("metrica") or "estatus").lower().strip()
    titulo_grafica = escape(t_json.get("titulo") or "Visualización Estadística")
    saludo_graf = escape(saludo or "Aquí tienes la gráfica interactiva solicitada:")
    chart_id = f"ia_chart_{int(time.time()*1000)}_{secrets.token_hex(3)}"

    colores = [
        "rgba(0, 229, 255, 0.85)",
        "rgba(41, 121, 255, 0.85)",
        "rgba(0, 230, 118, 0.85)",
        "rgba(255, 171, 0, 0.85)",
        "rgba(255, 23, 68, 0.85)",
        "rgba(213, 0, 249, 0.85)",
        "rgba(255, 110, 64, 0.85)",
    ]

    if metrica == "sexo":
        conteo_sexo = Counter([t.get("sexo_display") or t.get("sexo") or "No especificado" for t in todos_trabajadores])
        labels = list(conteo_sexo.keys()) or ["Masculino", "Femenino"]
        data_values = list(conteo_sexo.values()) or [0, 0]
    elif metrica == "cargos":
        cargos_list = [t.get("cargo_nombre") for t in todos_trabajadores if t.get("cargo_nombre") and t.get("cargo_nombre") != "-"]
        top_cargos = Counter(cargos_list).most_common(7)
        if top_cargos:
            labels = [c[0] for c in top_cargos]
            data_values = [c[1] for c in top_cargos]
        else:
            labels = ["Sin cargos registrados"]
            data_values = [0]
    else:
        labels = ["Activos", "Reposo", "Incapacitados", "Jubilados", "Egresados", "Fallecidos", "Suspendidos"]
        data_values = [
            datos_grafica.get("activos", 0),
            datos_grafica.get("reposo", 0),
            datos_grafica.get("incapacitados", 0),
            datos_grafica.get("jubilados", 0),
            datos_grafica.get("egresados", 0),
            datos_grafica.get("fallecidos", 0),
            datos_grafica.get("suspendidos", 0),
        ]

    labels_json = a_json(labels)
    values_json = a_json(data_values)
    colores_json = a_json(colores[:len(labels)])
    is_linear = "true" if tipo_grafica in ["bar", "line"] else "false"

    html_acumulado.append(f"""
                                    <div class="ia-chart-card mb-4" style="background: var(--color-superficie, #ffffff); border: 1px solid var(--color-borde, #d5dde4); border-radius: var(--radius, 12px); padding: 18px; box-shadow: var(--shadow-sm);">
                                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 10px; gap: 8px; flex-wrap: wrap;">
                                            <h6 style="color: var(--color-acento, #0b5d78); margin: 0; font-weight: 700; font-size: 1.05em;">
                                                <i class="fas fa-chart-pie me-2"></i> {titulo_grafica}
                                            </h6>
                                            <span style="font-size: 0.78rem; background: var(--color-acento-suave, #e6f2f6); color: var(--color-acento, #0b5d78); padding: 3px 10px; border-radius: 999px; text-transform: uppercase; font-weight: 700; border: 1px solid var(--color-borde, #d5dde4);">{tipo_grafica}</span>
                                        </div>
                                        <div style="color: var(--color-texto-suave, #526270); font-style: italic; font-size: 0.92em; margin-bottom: 12px;">{saludo_graf}</div>
                                        <div style="position: relative; height: 300px; width: 100%;">
                                            <canvas id="{chart_id}"></canvas>
                                        </div>
                                    </div>
                                    <script>
                                    (function() {{
                                        function initIAChart() {{
                                            if (typeof Chart === 'undefined') {{
                                                setTimeout(initIAChart, 80);
                                                return;
                                            }}
                                            var canvas = document.getElementById('{chart_id}');
                                            if (!canvas) return;
                                            var cs = getComputedStyle(document.documentElement);
                                            var txtColor = (cs.getPropertyValue('--color-texto') || '#16202a').trim();
                                            var mutedColor = (cs.getPropertyValue('--color-texto-suave') || '#526270').trim();
                                            var borderColor = (cs.getPropertyValue('--color-borde') || '#d5dde4').trim();
                                            var accentColor = (cs.getPropertyValue('--color-acento') || '#0b5d78').trim();
                                            var surfaceColor = (cs.getPropertyValue('--color-superficie') || '#ffffff').trim();
                                            var isLinear = {is_linear};
                                            new Chart(canvas.getContext('2d'), {{
                                                type: '{tipo_grafica}',
                                                data: {{
                                                    labels: {labels_json},
                                                    datasets: [{{
                                                        label: '{titulo_grafica}',
                                                        data: {values_json},
                                                        backgroundColor: {colores_json},
                                                        borderColor: surfaceColor,
                                                        borderWidth: 1.5
                                                    }}]
                                                }},
                                                options: {{
                                                    responsive: true,
                                                    maintainAspectRatio: false,
                                                    legend: {{
                                                        position: 'bottom',
                                                        labels: {{ fontColor: txtColor, fontSize: 11, boxWidth: 14 }}
                                                    }},
                                                    tooltips: {{
                                                        backgroundColor: surfaceColor,
                                                        titleFontColor: accentColor,
                                                        bodyFontColor: txtColor,
                                                        borderColor: borderColor,
                                                        borderWidth: 1
                                                    }},
                                                    scales: isLinear ? {{
                                                        yAxes: [{{ ticks: {{ fontColor: mutedColor, beginAtZero: true }}, gridLines: {{ color: borderColor }} }}],
                                                        xAxes: [{{ ticks: {{ fontColor: mutedColor }}, gridLines: {{ display: false }} }}]
                                                    }} : {{}}
                                                }}
                                            }});
                                        }}
                                        initIAChart();
                                    }})();
                                    </script>
                                    """)


def _tarea_diagrama(html_acumulado, saludo, t_json):
    codigo_raw = t_json.get("codigo_mermaid") or t_json.get("diagrama") or ""
    codigo_limpio = re.sub(r'```(?:mermaid)?\s*', '', codigo_raw).replace("```", "").strip()
    if not codigo_limpio:
        codigo_limpio = "graph TD\\n  A[CDI / Hospital] --> B[Personal Médico]\\n  A --> C[Personal Administrativo]"
    titulo_diag = escape(t_json.get("titulo") or "Diagrama Estructurado")
    saludo_diag = escape(saludo or "Diagrama de flujo / estructura generado:")
    diag_id = f"ia_diag_{int(time.time()*1000)}_{secrets.token_hex(3)}"

    html_acumulado.append(f"""
                                    <div class="ia-diagram-card mb-4" style="background: rgba(10,25,45,0.75); border: 1px solid rgba(41,121,255,0.35); border-radius: 16px; padding: 20px; box-shadow: 0 8px 32px rgba(0,0,0,0.5);">
                                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 12px;">
                                            <h6 style="color: var(--neon-cyan); margin: 0; font-weight: 700; font-size: 1.1em;">
                                                <i class="fas fa-project-diagram me-2"></i> {titulo_diag}
                                            </h6>
                                            <span style="font-size: 0.8rem; background: rgba(41,121,255,0.2); color: #2979ff; padding: 3px 12px; border-radius: 20px; font-weight: bold; border: 1px solid rgba(41,121,255,0.4);">MERMAID SVG</span>
                                        </div>
                                        <div style="color:#aaa; font-style:italic; font-size:0.95em; margin-bottom:14px;">{saludo_diag}</div>
                                        <div class="mermaid-container" style="background: rgba(0,0,0,0.35); border-radius: 12px; padding: 18px; overflow-x: auto; text-align: center; border: 1px solid rgba(255,255,255,0.06);">
                                            <pre class="mermaid" id="{diag_id}" style="margin:0; background:transparent;">{escape(codigo_limpio)}</pre>
                                        </div>
                                    </div>
                                    <script>
                                    (function() {{
                                        function initIADiagram() {{
                                            if (typeof mermaid === 'undefined') {{
                                                setTimeout(initIADiagram, 80);
                                                return;
                                            }}
                                            try {{
                                                mermaid.init(undefined, document.getElementById('{diag_id}'));
                                            }} catch(err) {{
                                                console.warn("Mermaid error:", err);
                                            }}
                                        }}
                                        initIADiagram();
                                    }})();
                                    </script>
                                    """)
