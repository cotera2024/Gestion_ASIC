from django.utils.html import escape


def _generar_reporte_confirmacion_html(staged_action):
    token = staged_action.get("token", "")
    tipo_accion = staged_action.get("tipo_accion", "")

    if tipo_accion == "crear_trabajador":
        badge_titulo = "NUEVO REGISTRO DE TRABAJADOR"
        icono_accion = "fa-user-plus"
    elif tipo_accion == "gestionar_catalogo":
        badge_titulo = "GESTIÓN DE CATÁLOGO INSTITUCIONAL"
        icono_accion = "fa-layer-group"
    elif tipo_accion == "ejecutar_respaldo":
        badge_titulo = "COPIA DE SEGURIDAD"
        icono_accion = "fa-shield-alt"
    elif tipo_accion == "publicar_noticia":
        badge_titulo = "PORTAL INSTITUCIONAL &bull; PUBLICAR NOTICIA"
        icono_accion = "fa-newspaper"
    elif tipo_accion == "cambiar_estatus":
        badge_titulo = "CAMBIO DE ESTATUS LABORAL"
        icono_accion = "fa-user-tag"
    elif tipo_accion == "enviar_correo":
        badge_titulo = "ENVÍO DE CORREO INSTITUCIONAL (SMTP)"
        icono_accion = "fa-paper-plane"
    elif tipo_accion == "crear_supervisor":
        badge_titulo = "REGISTRO DE NUEVO SUPERVISOR"
        icono_accion = "fa-user-shield"
    else:
        badge_titulo = "ACTUALIZACIÓN DE TRABAJADOR"
        icono_accion = "fa-user-edit"

    filas_html = []
    if tipo_accion == "crear_trabajador":
        datos = staged_action.get("datos_recolectados", {})
        campos_mostrar = [
            ("Nombres", datos.get("nombres")),
            ("Apellidos", datos.get("apellidos")),
            ("Cédula de Identidad", datos.get("cedula")),
            ("Sexo", "Masculino" if datos.get("sexo") == "M" else "Femenino"),
            ("Fecha de Nacimiento", datos.get("fecha_nacimiento")),
            ("Fecha de Ingreso", datos.get("fecha_ingreso")),
            ("Cargo", datos.get("cargo_str") or datos.get("cargo")),
            ("Grado de Instrucción", datos.get("grado_str") or datos.get("grado_instruccion")),
            ("Funciones Asignadas", datos.get("funciones_str") or datos.get("funciones")),
            ("Estatus Laboral", (datos.get("estatus") or "activo").capitalize()),
            ("Motivo de Estatus", datos.get("motivo_egreso") if datos.get("estatus") != "activo" else None),
            ("Teléfono", datos.get("telefono") or "No posee"),
            ("Correo Electrónico", datos.get("correo") or "No posee"),
            ("Dirección", datos.get("direccion") or "No especificada"),
            ("Dependencia", datos.get("dependencia") or "DRSG"),
            ("Tipo de Personal", (datos.get("tipo_personal") or "empleado").capitalize()),
        ]
        for etiqueta, valor in campos_mostrar:
            if valor is not None:
                filas_html.append(f"""
                <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
                    <td style="padding: 8px 12px; color: #00e5ff; font-weight: 600; width: 38%;">{escape(etiqueta)}</td>
                    <td style="padding: 8px 12px; color: #fff;">{escape(str(valor))}</td>
                </tr>
                """)
    elif tipo_accion == "gestionar_catalogo":
        detalles = staged_action.get("detalles_catalogo", {})
        for etiqueta, valor in detalles.items():
            if valor is not None:
                filas_html.append(f"""
                <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
                    <td style="padding: 9px 12px; color: #ffca28; font-weight: 600; width: 38%;">{escape(etiqueta)}</td>
                    <td style="padding: 9px 12px; color: #fff; font-weight: bold;">{escape(str(valor))}</td>
                </tr>
                """)
    elif tipo_accion == "ejecutar_respaldo":
        motivo = staged_action.get("motivo", "Respaldo solicitado vía Asistente IA")
        filas_html.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #00e676; font-weight: 600; width: 38%;">Tipo de Respaldo</td>
            <td style="padding: 10px 12px; color: #fff; font-weight: bold;">Base de datos y archivos</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #00e676; font-weight: 600;">Motivo Declarado</td>
            <td style="padding: 10px 12px; color: #fff;">{escape(motivo)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #00e676; font-weight: 600;">Destino</td>
            <td style="padding: 10px 12px; color: #fff;">Este equipo y Google Drive, si está configurado</td>
        </tr>
        """)
    elif tipo_accion == "publicar_noticia":
        datos = staged_action.get("datos_recolectados", {})
        tit = datos.get("titulo", "Sin título")
        cont = datos.get("contenido", "")
        cont_prev = escape(cont[:180] + ("..." if len(cont) > 180 else ""))
        filas_html.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #e040fb; font-weight: 600; width: 35%;">Título del Comunicado</td>
            <td style="padding: 10px 12px; color: #fff; font-weight: bold;">{escape(tit)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #e040fb; font-weight: 600;">Vista Previa del Contenido</td>
            <td style="padding: 10px 12px; color: #e0f7fa; line-height: 1.6;">{cont_prev}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #e040fb; font-weight: 600;">Visibilidad</td>
            <td style="padding: 10px 12px; color: #28a745; font-weight: bold;">Activa e Inmediata en el Portal</td>
        </tr>
        """)
    elif tipo_accion == "cambiar_estatus":
        datos = staged_action.get("datos_recolectados", {})
        t_nom = datos.get("trabajador_nombre", "Trabajador")
        t_ced = datos.get("trabajador_cedula", "-")
        ant = (datos.get("estatus_anterior") or "activo").capitalize()
        nue = (datos.get("nuevo_estatus") or "activo").capitalize()
        mot = datos.get("motivo") or "No especificado"

        filas_html.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ffca28; font-weight: 600; width: 35%;">Trabajador</td>
            <td style="padding: 10px 12px; color: #fff; font-weight: bold;">{escape(t_nom)} (C.I: {escape(str(t_ced))})</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ffca28; font-weight: 600;">Estatus Actual</td>
            <td style="padding: 10px 12px; color: #ff6b6b; font-weight: bold; text-decoration: line-through;">{escape(ant)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ffca28; font-weight: 600;">Nuevo Estatus</td>
            <td style="padding: 10px 12px; color: #51cf66; font-weight: bold; font-size: 1.05em;">{escape(nue)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ffca28; font-weight: 600;">Motivo / Justificación</td>
            <td style="padding: 10px 12px; color: #e0f7fa;">{escape(mot)}</td>
        </tr>
        """)
    elif tipo_accion == "enviar_correo":
        datos = staged_action.get("datos_recolectados", {})
        de_mail = datos.get("smtp_email", "Servidor ASIC")
        para_nom = datos.get("destinatario_nombre", "")
        para_mail = datos.get("destinatario_correo", "")
        asunto = datos.get("asunto", "Sin asunto")
        msg_prev = escape(datos.get("mensaje", "")[:180] + ("..." if len(datos.get("mensaje", "")) > 180 else ""))

        filas_html.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #29b6f6; font-weight: 600; width: 35%;">Remitente Oficial (SMTP)</td>
            <td style="padding: 10px 12px; color: #fff;">{escape(de_mail)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #29b6f6; font-weight: 600;">Destinatario</td>
            <td style="padding: 10px 12px; color: #fff; font-weight: bold;">{escape(para_nom)} &lt;{escape(para_mail)}&gt;</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #29b6f6; font-weight: 600;">Asunto</td>
            <td style="padding: 10px 12px; color: #ffe082; font-weight: bold;">{escape(asunto)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #29b6f6; font-weight: 600;">Contenido del Correo</td>
            <td style="padding: 10px 12px; color: #e0f7fa; line-height: 1.6;">{msg_prev}</td>
        </tr>
        """)
    elif tipo_accion == "crear_supervisor":
        datos = staged_action.get("datos_recolectados", {})
        fn = datos.get("first_name", "Supervisor")
        ln = datos.get("last_name", "Hospitalario")
        uname = datos.get("username", "")
        pwd = datos.get("password", "")
        em = datos.get("email", "")

        filas_html.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ab47bc; font-weight: 600; width: 35%;">Nombre y Apellido</td>
            <td style="padding: 10px 12px; color: #fff; font-weight: bold;">{escape(fn)} {escape(ln)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ab47bc; font-weight: 600; width: 35%;">Nombre de Usuario (Login)</td>
            <td style="padding: 10px 12px; color: #00e5ff; font-weight: bold; font-family: monospace;">{escape(uname)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ab47bc; font-weight: 600;">Rol Asignado</td>
            <td style="padding: 10px 12px; color: #81c784; font-weight: bold;">Supervisor (Gestión Operativa y Personal)</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ab47bc; font-weight: 600;">Correo Electrónico</td>
            <td style="padding: 10px 12px; color: #e0f7fa;">{escape(em)}</td>
        </tr>
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
            <td style="padding: 10px 12px; color: #ab47bc; font-weight: 600;">Contraseña Asignada</td>
            <td style="padding: 10px 12px; color: #ffca28; font-family: monospace; font-weight: bold;">{escape(pwd)}</td>
        </tr>
        """)
    else:
        filas_html.append("""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.15); color: #00e5ff; font-weight: bold;">
            <th style="padding: 8px 12px;">Campo</th>
            <th style="padding: 8px 12px;">Valor Anterior</th>
            <th style="padding: 8px 12px;">Valor Nuevo</th>
        </tr>
        """)
        cambios = staged_action.get("cambios", {})
        for campo, val_dict in cambios.items():
            nom_c = campo.replace("_", " ").capitalize()
            ant = val_dict.get("display_anterior", val_dict.get("anterior", "-")) or "-"
            nue = val_dict.get("display_nuevo", val_dict.get("nuevo", "-")) or "-"
            filas_html.append(f"""
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);">
                <td style="padding: 9px 12px; color: #00e5ff; font-weight: 600;">{escape(nom_c)}</td>
                <td style="padding: 9px 12px; color: #ff6b6b; text-decoration: line-through;">{escape(str(ant))}</td>
                <td style="padding: 9px 12px; color: #51cf66; font-weight: bold;">{escape(str(nue))}</td>
            </tr>
            """)

    return f"""
    <div class="ia-action-report-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid var(--neon-cyan, #00e5ff); border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,229,255,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(0,229,255,0.25); padding-bottom: 10px;">
            <div style="color: var(--neon-cyan, #00e5ff); font-weight: 700; font-size: 1.15em;">
                <i class="fas {icono_accion} me-2"></i> {badge_titulo}
            </div>
            <span style="font-size: 0.8rem; background: rgba(255,193,7,0.18); color: #ffc107; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #ffc107;">
                <i class="fas fa-lock me-1"></i> CONFIRMACIÓN REQUERIDA
            </span>
        </div>
        <p style="color: #e0f7fa; font-size: 0.95em; margin-bottom: 14px;">
            He recopilado y validado todos los datos. Por favor revisa el resumen a continuación para autorizar la operación en la Base de Datos:
        </p>
        <div style="overflow-x: auto; background: rgba(0,0,0,0.35); border-radius: 12px; border: 1px solid rgba(255,255,255,0.1); margin-bottom: 18px;">
            <table style="width: 100%; text-align: left; border-collapse: collapse; font-size: 0.95em;">
                <tbody>
                    {''.join(filas_html)}
                </tbody>
            </table>
        </div>
        <div style="background: rgba(255,193,7,0.08); border-left: 3px solid #ffc107; padding: 10px 14px; border-radius: 0 8px 8px 0; color: #ffecb3; font-size: 0.85em; margin-bottom: 18px;">
            <i class="fas fa-shield-alt me-1 text-warning"></i> <strong>Protocolo de Seguridad:</strong> Ningún dato se escribirá en la base de datos hasta que presiones Confirmar o indiques por voz/texto "Sí, confirma".
        </div>
        <div style="display: flex; gap: 12px; flex-wrap: wrap;">
            <button type="button" class="btn btn-success btn-confirmar-ia" data-token="{token}" onclick="window.ejecutarConfirmacionIA && window.ejecutarConfirmacionIA(this)" style="font-weight: 700; padding: 10px 22px; border-radius: 30px; box-shadow: 0 4px 15px rgba(40,167,69,0.4); border:none; display:flex; align-items:center; gap:8px; cursor:pointer;">
                <i class="fas fa-check-circle"></i> Confirmar y Guardar en BD
            </button>
            <button type="button" class="btn btn-outline-danger btn-cancelar-ia" data-token="{token}" onclick="window.ejecutarCancelacionIA && window.ejecutarCancelacionIA(this)" style="font-weight: 600; padding: 10px 20px; border-radius: 30px; background: rgba(255,77,77,0.1); border: 1px solid #ff4d4d; color: #ff4d4d; display:flex; align-items:center; gap:8px; cursor:pointer;">
                <i class="fas fa-times-circle"></i> Cancelar / Denegar
            </button>
        </div>
    </div>
    """


MSG_YA_PROCESADA = "Esta acción ya fue procesada."


def _html_aviso_ia(titulo, detalle):
    return f"""
    <div style="margin-bottom:15px; padding:16px 18px; background: rgba(0, 229, 255, 0.08); border-left: 4px solid var(--neon-cyan, #00e5ff); border-radius: 0 10px 10px 0;">
        <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; margin-bottom: 6px;"><i class="fas fa-info-circle me-1"></i> {escape(titulo)}</div>
        <div style="color: #e0f7fa; font-size: 0.95em; line-height: 1.6;">{escape(detalle)}</div>
    </div>
    """
