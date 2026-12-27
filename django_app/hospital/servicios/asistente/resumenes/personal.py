from datetime import date
import re

from django.utils.html import escape

from hospital.models import Cargo, Trabajador
from hospital.servicios.asistente.busqueda import _buscar_trabajador_por_identificador


def _generar_reporte_constancias(trabajador_obj, tipo_solicitado="todas"):
    if not trabajador_obj:
        return "<div style='color:#ffc107; padding:15px;'><i class='fas fa-exclamation-circle'></i> No se encontró el trabajador especificado para emitir la constancia.</div>"

    t = trabajador_obj
    cargo_nom = t.cargo.nombre if t.cargo else "Sin cargo"
    sueldo_str = f"{t.cargo.sueldo:,.2f} Bs." if (t.cargo and t.cargo.sueldo) else "No especificado"
    fing = t.fecha_ingreso.strftime("%d/%m/%Y") if t.fecha_ingreso else "-"
    cedula_txt = escape(str(t.cedula or "-"))
    nombre_txt = escape(f"{t.nombres} {t.apellidos}".strip())

    return f"""
    <div class="ia-certificate-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #00e5ff; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,229,255,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 14px; border-bottom: 1px solid rgba(0,229,255,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #00e5ff; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-file-contract me-2"></i> Emisión de Constancias y Certificados Oficiales
            </div>
            <span style="font-size: 0.85rem; background: rgba(0,229,255,0.15); color: #00e5ff; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #00e5ff;">
                DOCUMENTO LISTO
            </span>
        </div>

        <div style="background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; padding: 14px 18px; margin-bottom: 18px;">
            <div style="color: #fff; font-size: 1.15em; font-weight: bold; margin-bottom: 4px;">
                <i class="fas fa-user-circle text-info me-2"></i> {nombre_txt}
            </div>
            <div style="color: #b0bec5; font-size: 0.95em; display: flex; gap: 20px; flex-wrap: wrap; margin-top: 6px;">
                <span><strong>C.I:</strong> {cedula_txt}</span>
                <span><strong>Cargo:</strong> {escape(cargo_nom)}</span>
                <span><strong>Sueldo Actual:</strong> {sueldo_str}</span>
                <span><strong>Ingreso:</strong> {fing}</span>
            </div>
        </div>

        <div style="color: #b2ebf2; font-weight: 600; font-size: 0.95em; margin-bottom: 12px;">
            <i class="fas fa-print me-1"></i> Selecciona la constancia que deseas descargar o imprimir:
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-bottom: 18px;">
            <div style="background: rgba(0,229,255,0.06); border: 1px solid rgba(0,229,255,0.3); border-radius: 12px; padding: 14px; text-align: left; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #00e5ff; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-file-pdf me-1"></i> Constancia de Trabajo
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Incluye sueldo mensual, cargo institucional, fecha de ingreso y membrete oficial.
                    </div>
                </div>
                <a href="/constancia_articulo/{t.id}/" target="_blank" class="btn btn-sm btn-info" style="font-weight: 700; border-radius: 20px; padding: 6px 14px; text-align: center; text-decoration: none;">
                    <i class="fas fa-download me-1"></i> Descargar PDF Oficial
                </a>
            </div>

            <div style="background: rgba(40,167,69,0.06); border: 1px solid rgba(40,167,69,0.3); border-radius: 12px; padding: 14px; text-align: left; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #81c784; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-file-signature me-1"></i> Constancia de Aceptación
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Certificación oficial de aceptación y adscripción al centro de salud.
                    </div>
                </div>
                <a href="/constancia-aceptacion/{t.id}/" target="_blank" class="btn btn-sm btn-success" style="font-weight: 700; border-radius: 20px; padding: 6px 14px; text-align: center; text-decoration: none;">
                    <i class="fas fa-download me-1"></i> Descargar Aceptación
                </a>
            </div>

            <div style="background: rgba(255,193,7,0.06); border: 1px solid rgba(255,193,7,0.3); border-radius: 12px; padding: 14px; text-align: left; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #ffe082; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-clipboard-list me-1"></i> Planilla de Trabajo
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Ficha completa de registro de personal y datos para archivo físico.
                    </div>
                </div>
                <a href="/planilla/{t.id}/" target="_blank" class="btn btn-sm btn-warning" style="font-weight: 700; color: #1a202c; border-radius: 20px; padding: 6px 14px; text-align: center; text-decoration: none;">
                    <i class="fas fa-download me-1"></i> Descargar Planilla
                </a>
            </div>
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/expedientes/trabajador/{t.id}/" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 5px 16px; text-decoration: none;">
                <i class="fas fa-folder-open me-1"></i> Ver Expediente Digital Completo
            </a>
            <a href="/buscar/?cedula={cedula_txt}" class="btn btn-sm btn-outline-info" style="font-weight: 600; border-radius: 20px; padding: 5px 16px; text-decoration: none;">
                <i class="fas fa-search me-1"></i> Localizar en Buscador
            </a>
        </div>
    </div>
    """


def _generar_resumen_expediente(trabajador_obj):
    if not trabajador_obj:
        return "<div style='color:#ffc107; padding:15px;'><i class='fas fa-exclamation-circle'></i> No se encontró el trabajador especificado.</div>"

    t = trabajador_obj
    cedula_txt = escape(str(t.cedula or "-"))
    nombre_txt = escape(f"{t.nombres} {t.apellidos}".strip())
    cargo_nom = escape(t.cargo.nombre if t.cargo else "Sin cargo")

    expedientes_qs = t.expedientes.all()
    total_expedientes = expedientes_qs.count()

    if total_expedientes == 0:
        return f"""
        <div class="ia-alert-card mb-4" style="background: rgba(25, 20, 10, 0.94); border: 2px solid #ffb300; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(255,179,0,0.2);">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 12px; border-bottom: 1px solid rgba(255,179,0,0.3); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
                <div style="color: #ffb300; font-weight: 700; font-size: 1.2em;">
                    <i class="fas fa-folder-open me-2"></i> Expediente Digital &bull; {nombre_txt}
                </div>
                <span style="font-size: 0.85rem; background: rgba(255,179,0,0.2); color: #ffd54f; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #ffb300;">
                    EXPEDIENTE PENDIENTE
                </span>
            </div>
            <div style="background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 12px 16px; margin-bottom: 16px;">
                <div style="color: #b0bec5; font-size: 0.95em; display: flex; gap: 20px; flex-wrap: wrap;">
                    <span><strong>Cédula:</strong> {cedula_txt}</span>
                    <span><strong>Cargo:</strong> {cargo_nom}</span>
                    <span><strong>Estatus:</strong> {escape(t.estatus.capitalize())}</span>
                </div>
            </div>
            <div style="color: #ffebee; font-size: 0.98em; line-height: 1.6; margin-bottom: 16px;">
                <i class="fas fa-info-circle text-warning me-1"></i> El trabajador <strong>{nombre_txt}</strong> actualmente <strong>no posee ningún expediente digital ni documentos digitalizados</strong> en el sistema.
                <div style="color: #b0bec5; font-size: 0.9em; margin-top: 6px;">
                    Faltan por registrar: <em>Salud Ocupacional, Dotación de Uniformes, Cargas Familiares, Cuenta Bancaria y Recaudos Escaneados (Cédula, Título, etc.)</em>.
                </div>
                <div style="color: #00e5ff; font-weight: 600; margin-top: 10px;">
                    ¿Deseas adjuntar los documentos del expediente digital ahora?
                </div>
            </div>
            <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                <a href="/trabajadores/{t.id}/expediente/agregar/" class="btn btn-warning" style="font-weight: 700; color: #1a202c; border-radius: 20px; padding: 7px 20px; text-decoration: none;">
                    <i class="fas fa-file-upload me-1"></i> Adjuntar Documentos / Expediente Digital
                </a>
                <a href="/buscar/?cedula={cedula_txt}" class="btn btn-outline-info" style="font-weight: 600; border-radius: 20px; padding: 7px 18px; text-decoration: none;">
                    <i class="fas fa-user me-1"></i> Ver Ficha del Trabajador
                </a>
                <a href="/constancia_articulo/{t.id}/" target="_blank" class="btn btn-outline-success" style="font-weight: 600; border-radius: 20px; padding: 7px 18px; text-decoration: none;">
                    <i class="fas fa-file-contract me-1"></i> Emitir Constancia
                </a>
            </div>
        </div>
        """

    salud_datos = []
    dotacion_datos = []
    cargas_datos = []
    banco_datos = []

    for exp in expedientes_qs:
        if hasattr(exp, 'salud'):
            sp = exp.salud
            if sp.tipo_sangre:
                salud_datos.append(f"<strong>Tipo de Sangre:</strong> {escape(sp.tipo_sangre)}")
            if sp.alergias:
                salud_datos.append(f"<strong>Alergias:</strong> {escape(sp.alergias)}")
            if sp.patologias_cronicas:
                salud_datos.append(f"<strong>Patologías Crónicas:</strong> {escape(sp.patologias_cronicas)}")
            if sp.apto_psicologico:
                salud_datos.append("<strong>Apto Psicológico:</strong> Certificado")

        if hasattr(exp, 'dotacion_social'):
            ds = exp.dotacion_social
            if ds.talla_camisa:
                dotacion_datos.append(f"<strong>Camisa/Bata:</strong> {escape(ds.talla_camisa)}")
            if ds.talla_pantalon:
                dotacion_datos.append(f"<strong>Pantalón:</strong> {escape(ds.talla_pantalon)}")
            if ds.talla_calzado:
                dotacion_datos.append(f"<strong>Calzado:</strong> {escape(ds.talla_calzado)}")
            if ds.talla_gorra:
                dotacion_datos.append(f"<strong>Gorra:</strong> {escape(ds.talla_gorra)}")

        for cf in exp.cargas_familiares.all():
            nom_cf = escape(f"{cf.nombres}".strip())
            par_cf = escape(cf.parentesco or "Familiar")
            cargas_datos.append(f"<li>{nom_cf} ({par_cf})</li>")

        if hasattr(exp, 'banco'):
            db = exp.banco
            if db.banco:
                banco_datos.append(f"<strong>Banco:</strong> {escape(db.banco)}")
            if db.tipo_cuenta:
                banco_datos.append(f"<strong>Tipo:</strong> {escape(db.tipo_cuenta)}")

    salud_html = "".join([f"<div style='margin-bottom:4px;'>{s}</div>" for s in salud_datos]) if salud_datos else "<div style='color:#aaa; font-style:italic;'>Sin registro de salud ocupacional.</div>"
    dotacion_html = "".join([f"<span style='display:inline-block; background:rgba(0,229,255,0.1); border:1px solid rgba(0,229,255,0.3); padding:2px 8px; border-radius:6px; margin:2px 4px 2px 0;'>{d}</span>" for d in dotacion_datos]) if dotacion_datos else "<div style='color:#aaa; font-style:italic;'>Sin registro de dotación de uniformes.</div>"
    cargas_html = f"<ul style='margin-bottom:0; padding-left:18px;'>{''.join(cargas_datos)}</ul>" if cargas_datos else "<div style='color:#aaa; font-style:italic;'>No tiene cargas familiares registradas.</div>"

    return f"""
    <div class="ia-record-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #2979ff; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(41,121,255,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(41,121,255,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #2979ff; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-folder-open me-2"></i> Expediente Digital &bull; {nombre_txt}
            </div>
            <span style="font-size: 0.85rem; background: rgba(41,121,255,0.18); color: #82b1ff; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #2979ff;">
                {total_expedientes} SECCIÓN(ES) REGISTRADA(S)
            </span>
        </div>

        <div style="background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 12px 16px; margin-bottom: 16px;">
            <div style="color: #b0bec5; font-size: 0.95em; display: flex; gap: 20px; flex-wrap: wrap;">
                <span><strong>Cédula:</strong> {cedula_txt}</span>
                <span><strong>Cargo:</strong> {cargo_nom}</span>
                <span><strong>Estatus:</strong> {escape(t.estatus.capitalize())}</span>
                <span><strong>Teléfono:</strong> {escape(t.telefono or 'No posee')}</span>
                <span><strong>Correo:</strong> {escape(t.correo or 'No posee')}</span>
            </div>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; margin-bottom: 18px;">
            <div style="background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 14px;">
                <div style="color: #ff6b6b; font-weight: bold; font-size: 0.95em; margin-bottom: 8px;">
                    <i class="fas fa-heartbeat me-1"></i> Salud Ocupacional:
                </div>
                <div style="color: #e0e0e0; font-size: 0.9em; line-height: 1.6;">
                    {salud_html}
                </div>
            </div>

            <div style="background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 14px;">
                <div style="color: #00e5ff; font-weight: bold; font-size: 0.95em; margin-bottom: 8px;">
                    <i class="fas fa-tshirt me-1"></i> Dotación de Uniformes:
                </div>
                <div style="color: #e0e0e0; font-size: 0.9em; line-height: 1.6;">
                    {dotacion_html}
                </div>
            </div>

            <div style="background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 14px;">
                <div style="color: #ffd166; font-weight: bold; font-size: 0.95em; margin-bottom: 8px;">
                    <i class="fas fa-users me-1"></i> Carga Familiar:
                </div>
                <div style="color: #e0e0e0; font-size: 0.9em; line-height: 1.6;">
                    {cargas_html}
                </div>
            </div>
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/expedientes/trabajador/{t.id}/" class="btn btn-sm btn-primary" style="font-weight: 600; border-radius: 20px; padding: 6px 18px; text-decoration: none;">
                <i class="fas fa-id-card me-1"></i> Abrir Expediente Completo
            </a>
            <a href="/trabajadores/{t.id}/expediente/agregar/" class="btn btn-sm btn-outline-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-file-upload me-1"></i> Adjuntar Nuevo Documento
            </a>
            <a href="/constancia_articulo/{t.id}/" target="_blank" class="btn btn-sm btn-outline-success" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-file-contract me-1"></i> Constancia de Trabajo
            </a>
        </div>
    </div>
    """


def _calcular_prestaciones_y_nomina(termino=None, consulta_tipo="prestaciones"):
    if termino:
        trabajador = _buscar_trabajador_por_identificador(termino)
        if not trabajador:
            m_c = re.search(r'\b\d{6,10}\b', termino)
            if m_c:
                trabajador = _buscar_trabajador_por_identificador(m_c.group(0))

        if trabajador:
            t = trabajador
            sueldo_base = float(t.cargo.sueldo) if (t.cargo and t.cargo.sueldo) else 130.0
            salario_diario = sueldo_base / 30.0

            hoy = date.today()
            fing = t.fecha_ingreso or hoy
            dias_servicio_total = max(1, (hoy - fing).days)
            anos_servicio = max(0, t.años_servicio if t.años_servicio is not None else (dias_servicio_total // 365))
            meses_fraccion = (dias_servicio_total % 365) // 30

            trimestres = max(1, dias_servicio_total // 90)
            dias_garantia = trimestres * 15
            monto_garantia = dias_garantia * salario_diario

            dias_adicionales = min(30, max(0, (anos_servicio - 1) * 2)) if anos_servicio > 1 else 0
            monto_dias_adicionales = dias_adicionales * salario_diario

            dias_vac = min(30, 15 + anos_servicio)
            fraccion_ano = (dias_servicio_total % 365) / 365.0
            dias_vac_fraccion = dias_vac * fraccion_ano
            monto_vacaciones = dias_vac_fraccion * salario_diario
            monto_bono_vac = monto_vacaciones

            dias_utilidades_fraccion = 30.0 * fraccion_ano
            monto_utilidades = dias_utilidades_fraccion * salario_diario

            total_prestaciones_acumuladas = monto_garantia + monto_dias_adicionales
            total_liquidacion_renuncia = total_prestaciones_acumuladas + monto_vacaciones + monto_bono_vac + monto_utilidades
            doble_indemnizacion = total_prestaciones_acumuladas
            total_despido = total_liquidacion_renuncia + doble_indemnizacion

            ced_txt = escape(str(t.cedula or "-"))
            nom_txt = escape(f"{t.nombres} {t.apellidos}".strip())
            carg_txt = escape(t.cargo.nombre if t.cargo else "Sin cargo")
            fing_txt = fing.strftime("%d/%m/%Y")

            return f"""
            <div class="ia-payroll-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #00e676; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,230,118,0.2);">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 14px; border-bottom: 1px solid rgba(0,230,118,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
                    <div style="color: #00e676; font-weight: 700; font-size: 1.2em;">
                        <i class="fas fa-calculator me-2"></i> Consultor de Nómina y Liquidación LOTTT
                    </div>
                    <span style="font-size: 0.85rem; background: rgba(0,230,118,0.15); color: #b9f6ca; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #00e676;">
                        CÁLCULO OFICIAL
                    </span>
                </div>

                <div style="background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; padding: 14px 18px; margin-bottom: 18px;">
                    <div style="color: #fff; font-size: 1.15em; font-weight: bold; margin-bottom: 4px;">
                        <i class="fas fa-user-circle text-success me-2"></i> {nom_txt} (C.I: {ced_txt})
                    </div>
                    <div style="color: #b0bec5; font-size: 0.92em; display: flex; gap: 18px; flex-wrap: wrap; margin-top: 6px;">
                        <span><strong>Cargo:</strong> {carg_txt}</span>
                        <span><strong>Fecha Ingreso:</strong> {fing_txt}</span>
                        <span><strong>Tiempo de Servicio:</strong> {anos_servicio} años, {meses_fraccion} meses</span>
                        <span><strong>Sueldo Mensual Base:</strong> <strong style="color:#00e5ff;">{sueldo_base:,.2f} Bs.</strong></span>
                        <span><strong>Salario Diario:</strong> {salario_diario:,.2f} Bs.</span>
                    </div>
                </div>

                <div style="overflow-x: auto; background: rgba(0,0,0,0.35); border-radius: 12px; border: 1px solid rgba(255,255,255,0.08); margin-bottom: 18px;">
                    <table style="width: 100%; text-align: left; border-collapse: collapse; font-size: 0.92em;">
                        <thead>
                            <tr style="border-bottom: 1px solid rgba(0,230,118,0.3); color: #00e676; text-transform: uppercase;">
                                <th style="padding: 9px 12px;">Concepto Laboral (LOTTT)</th>
                                <th style="padding: 9px 12px; text-align:center;">Días</th>
                                <th style="padding: 9px 12px; text-align:right;">Subtotal Estimado</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr style="border-bottom: 1px solid rgba(255,255,255,0.06);">
                                <td style="padding: 8px 12px; color: #fff;">Garantía de Prestaciones Sociales (Art. 142)</td>
                                <td style="padding: 8px 12px; text-align:center; color: #b0bec5;">{dias_garantia} d</td>
                                <td style="padding: 8px 12px; text-align:right; color: #00e676; font-weight:bold;">{monto_garantia:,.2f} Bs.</td>
                            </tr>
                            <tr style="border-bottom: 1px solid rgba(255,255,255,0.06);">
                                <td style="padding: 8px 12px; color: #fff;">Días Adicionales por Antigüedad (Art. 142 lit. b)</td>
                                <td style="padding: 8px 12px; text-align:center; color: #b0bec5;">{dias_adicionales} d</td>
                                <td style="padding: 8px 12px; text-align:right; color: #00e676; font-weight:bold;">{monto_dias_adicionales:,.2f} Bs.</td>
                            </tr>
                            <tr style="border-bottom: 1px solid rgba(255,255,255,0.06);">
                                <td style="padding: 8px 12px; color: #fff;">Vacaciones Fraccionadas</td>
                                <td style="padding: 8px 12px; text-align:center; color: #b0bec5;">{round(dias_vac_fraccion, 1)} d</td>
                                <td style="padding: 8px 12px; text-align:right; color: #ffca28; font-weight:bold;">{monto_vacaciones:,.2f} Bs.</td>
                            </tr>
                            <tr style="border-bottom: 1px solid rgba(255,255,255,0.06);">
                                <td style="padding: 8px 12px; color: #fff;">Bono Vacacional Fraccionado (Art. 192)</td>
                                <td style="padding: 8px 12px; text-align:center; color: #b0bec5;">{round(dias_vac_fraccion, 1)} d</td>
                                <td style="padding: 8px 12px; text-align:right; color: #ffca28; font-weight:bold;">{monto_bono_vac:,.2f} Bs.</td>
                            </tr>
                            <tr style="border-bottom: 1px solid rgba(255,255,255,0.06);">
                                <td style="padding: 8px 12px; color: #fff;">Aguinaldos / Utilidades Fraccionadas (Art. 131)</td>
                                <td style="padding: 8px 12px; text-align:center; color: #b0bec5;">{round(dias_utilidades_fraccion, 1)} d</td>
                                <td style="padding: 8px 12px; text-align:right; color: #ffca28; font-weight:bold;">{monto_utilidades:,.2f} Bs.</td>
                            </tr>
                        </tbody>
                    </table>
                </div>

                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; margin-bottom: 18px;">
                    <div style="background: rgba(0,230,118,0.1); border: 1px solid rgba(0,230,118,0.35); border-radius: 12px; padding: 14px;">
                        <div style="color: #69f0ae; font-size: 0.85em; font-weight: bold; text-transform: uppercase;">Retiro Voluntario / Renuncia</div>
                        <div style="font-size: 1.5em; font-weight: 800; color: #fff; margin-top: 4px;">{total_liquidacion_renuncia:,.2f} Bs.</div>
                        <div style="color: #b0bec5; font-size: 0.8em; margin-top: 4px;">Prestaciones + Vacaciones + Utilidades</div>
                    </div>
                    <div style="background: rgba(255,193,7,0.1); border: 1px solid rgba(255,193,7,0.35); border-radius: 12px; padding: 14px;">
                        <div style="color: #ffe082; font-size: 0.85em; font-weight: bold; text-transform: uppercase;">Despido Injustificado (Art. 92)</div>
                        <div style="font-size: 1.5em; font-weight: 800; color: #fff; margin-top: 4px;">{total_despido:,.2f} Bs.</div>
                        <div style="color: #b0bec5; font-size: 0.8em; margin-top: 4px;">Incluye indemnización doble sobre prestaciones</div>
                    </div>
                </div>

                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                    <a href="/constancia_articulo/{t.id}/" target="_blank" class="btn btn-sm btn-outline-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                        <i class="fas fa-file-invoice-dollar me-1"></i> Constancia con Sueldo
                    </a>
                    <a href="/buscar/?cedula={ced_txt}" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                        <i class="fas fa-user me-1"></i> Ficha del Trabajador
                    </a>
                </div>
            </div>
            """

    cargos_qs = Cargo.objects.all().order_by('-sueldo')
    filas_cargos = []
    total_masa_mensual = 0.0
    total_trabajadores_activos = Trabajador.objects.filter(estatus="activo").count()

    for c in cargos_qs[:10]:
        s = float(c.sueldo) if c.sueldo else 0.0
        conteo_c = Trabajador.objects.filter(cargo=c, estatus="activo").count()
        subtotal_c = s * conteo_c
        total_masa_mensual += subtotal_c
        filas_cargos.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.9em;">
            <td style="padding: 8px 12px; color: #fff; font-weight: 600;">{escape(c.nombre)}</td>
            <td style="padding: 8px 12px; color: #00e5ff; font-weight: bold; text-align:right;">{s:,.2f} Bs.</td>
            <td style="padding: 8px 12px; text-align:center; color: #b0bec5;">{conteo_c}</td>
            <td style="padding: 8px 12px; text-align:right; color: #00e676; font-weight: bold;">{subtotal_c:,.2f} Bs.</td>
        </tr>
        """)

    return f"""
    <div class="ia-payroll-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #00e676; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,230,118,0.2);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(0,230,118,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #00e676; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-coins me-2"></i> Tabulador Salarial y Nómina General Hospitalaria
            </div>
            <span style="font-size: 0.85rem; background: rgba(0,230,118,0.15); color: #b9f6ca; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #00e676;">
                {total_trabajadores_activos} ACTIVOS
            </span>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 18px;">
            <div style="background: rgba(0,230,118,0.1); border: 1px solid rgba(0,230,118,0.3); border-radius: 10px; padding: 12px; text-align: center;">
                <div style="font-size: 0.8em; color: #b9f6ca; font-weight: bold;">Masa Salarial Mensual Proyectada</div>
                <div style="font-size: 1.4em; font-weight: 800; color: #fff; margin-top: 4px;">{total_masa_mensual:,.2f} Bs.</div>
            </div>
            <div style="background: rgba(0,229,255,0.1); border: 1px solid rgba(0,229,255,0.3); border-radius: 10px; padding: 12px; text-align: center;">
                <div style="font-size: 0.8em; color: #80deea; font-weight: bold;">Cargos en Tabulador</div>
                <div style="font-size: 1.4em; font-weight: 800; color: #fff; margin-top: 4px;">{Cargo.objects.count()}</div>
            </div>
        </div>

        <div style="overflow-x: auto; background: rgba(0,0,0,0.35); border-radius: 12px; border: 1px solid rgba(255,255,255,0.08); margin-bottom: 18px;">
            <table style="width: 100%; text-align: left; border-collapse: collapse;">
                <thead>
                    <tr style="border-bottom: 1px solid rgba(0,230,118,0.3); color: #00e676; font-size: 0.85em; text-transform: uppercase;">
                        <th style="padding: 8px 12px;">Cargo</th>
                        <th style="padding: 8px 12px; text-align:right;">Sueldo Base</th>
                        <th style="padding: 8px 12px; text-align:center;">Activos</th>
                        <th style="padding: 8px 12px; text-align:right;">Total Mensual</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(filas_cargos) if filas_cargos else '<tr><td colspan="4" style="padding:15px; text-align:center; color:#aaa;">Sin cargos con sueldo asignado.</td></tr>'}
                </tbody>
            </table>
        </div>

        <div style="color:#b2ebf2; font-size:0.9em; margin-bottom:14px;">
            <i class="fas fa-info-circle me-1"></i> Puedes pedirme: <em>"Calcula las prestaciones de [Nombre o Cédula]"</em> para ver el desglose individual según la LOTTT.
        </div>
    </div>
    """


def _generar_reporte_descargas(filtro=None, saludo=None):
    saludo_txt = saludo or "Generador de Reportes y Exportación Oficial:"
    total_t = Trabajador.objects.count()
    activos_t = Trabajador.objects.filter(estatus="activo").count()

    return f"""
    <div class="ia-export-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #00e5ff; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,229,255,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 14px; border-bottom: 1px solid rgba(0,229,255,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #00e5ff; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-file-excel me-2"></i> Reportes Oficiales en Excel y PDF
            </div>
            <span style="font-size: 0.85rem; background: rgba(0,229,255,0.15); color: #00e5ff; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #00e5ff;">
                EXPORTACIÓN AL VUELO
            </span>
        </div>

        <p style="color: #e0f7fa; font-size: 0.95em; margin-bottom: 16px;">
            {escape(saludo_txt)} Selecciona el formato y categoría que deseas descargar inmediatamente:
        </p>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-bottom: 18px;">
            <div style="background: rgba(40,167,69,0.08); border: 1px solid rgba(40,167,69,0.3); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #81c784; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-file-excel me-1"></i> Personal Activo
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Nómina activa ({activos_t} trabajadores) con cargo, sueldo y dependencias.
                    </div>
                </div>
                <a href="/exportar/activos/" class="btn btn-sm btn-success" style="font-weight: 700; border-radius: 20px; padding: 6px 14px; text-decoration: none; text-align: center;">
                    <i class="fas fa-download me-1"></i> Descargar Excel (.xlsx)
                </a>
            </div>

            <div style="background: rgba(0,229,255,0.08); border: 1px solid rgba(0,229,255,0.3); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #00e5ff; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-users me-1"></i> Padrón General
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Todos los registros del hospital ({total_t} trabajadores en total).
                    </div>
                </div>
                <a href="/exportar-trabajadores-excel/" class="btn btn-sm btn-info" style="font-weight: 700; border-radius: 20px; padding: 6px 14px; text-decoration: none; text-align: center;">
                    <i class="fas fa-download me-1"></i> Descargar General (.xlsx)
                </a>
            </div>

            <div style="background: rgba(255,193,7,0.08); border: 1px solid rgba(255,193,7,0.3); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #ffe082; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-id-card-alt me-1"></i> Fichas Completas
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Reporte integral con salud, dotación, carnets y cargas familiares.
                    </div>
                </div>
                <a href="/exportar_fichas_excel/" class="btn btn-sm btn-warning" style="font-weight: 700; color: #1a202c; border-radius: 20px; padding: 6px 14px; text-decoration: none; text-align: center;">
                    <i class="fas fa-download me-1"></i> Descargar Fichas (.xlsx)
                </a>
            </div>

            <div style="background: rgba(239,83,80,0.08); border: 1px solid rgba(239,83,80,0.3); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                    <div style="color: #ef9a9a; font-weight: bold; font-size: 1.02em; margin-bottom: 4px;">
                        <i class="fas fa-user-injured me-1"></i> Reposos y Jubilados
                    </div>
                    <div style="color: #ccc; font-size: 0.85em; margin-bottom: 12px;">
                        Listados específicos de contingencias médicas y personal jubilado.
                    </div>
                </div>
                <div style="display:flex; gap:6px;">
                    <a href="/exportar/reposo/" class="btn btn-sm btn-outline-light" style="flex:1; font-weight: 600; border-radius: 16px; padding: 5px 8px; font-size: 0.82em; text-decoration: none; text-align: center;">
                        Reposos
                    </a>
                    <a href="/exportar/jubilados/" class="btn btn-sm btn-outline-warning" style="flex:1; font-weight: 600; border-radius: 16px; padding: 5px 8px; font-size: 0.82em; text-decoration: none; text-align: center;">
                        Jubilados
                    </a>
                </div>
            </div>
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/monitor-seguridad/exportar-excel/" class="btn btn-sm btn-outline-success" style="font-weight: 600; border-radius: 20px; padding: 5px 16px; text-decoration: none;">
                <i class="fas fa-shield-alt me-1"></i> Auditoría de Seguridad (Excel)
            </a>
        </div>
    </div>
    """
