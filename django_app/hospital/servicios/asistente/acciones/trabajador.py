import logging
import traceback

from django.db import transaction
from django.utils.html import escape

from hospital.servicios.asistente.validacion import construir_trabajador, html_errores, validar_trabajador
from hospital.models import Trabajador
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_PERSONAL, SEV_INFO
from hospital.servicios.asistente.borradores.trabajador import _datos_form_edicion, _datos_form_registro
from hospital.servicios.asistente.busqueda import _obtener_url_listado_estatus
from hospital.servicios.correo.trabajador import enviar_correo_cambio_estatus_en_hilo, enviar_correo_registro_en_hilo

logger = logging.getLogger(__name__)


def _crear_trabajador(ip, request, staged_action, user):
    datos = staged_action.get("datos_recolectados", {})
    try:
        form, errores = validar_trabajador(_datos_form_registro(datos))
        if errores:
            return html_errores(errores)
        with transaction.atomic():
            trabajador = construir_trabajador(form)
            trabajador.save()

        enviar_correo_registro_en_hilo(trabajador)

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_PERSONAL,
                severidad=SEV_INFO,
                accion="REGISTRO_TRABAJADOR_IA",
                descripcion=f"El Asistente IA registró exitosamente al trabajador {trabajador.nombres} {trabajador.apellidos} (C.I. {trabajador.cedula}) tras confirmación explícita del usuario.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"trabajador_id": trabajador.id, "cargo": datos.get("cargo_str"), "estatus": trabajador.estatus}
            )
        except Exception as e_log:
            logger.error("Error registrando auditoría: %s", e_log)


        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"Registrar trabajador {trabajador.nombres} {trabajador.apellidos}",
                "asistente": f"Se registró exitosamente en el sistema al trabajador {trabajador.nombres} {trabajador.apellidos} (C.I: {trabajador.cedula}) con cargo {datos.get('cargo_str')} y estatus {trabajador.estatus.capitalize()}."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        url_listado = _obtener_url_listado_estatus(trabajador.estatus)
        cedula_val = escape(trabajador.cedula or "")
        return f"""
                <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                        <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                            <i class="fas fa-check-circle me-2"></i> ¡Expediente Registrado con Éxito en la Base de Datos!
                        </div>
                        <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                            ID #{trabajador.id} &bull; {escape(trabajador.estatus.upper())}
                        </span>
                    </div>
                    <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                        Se ha creado el expediente de <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> (C.I: <strong>{cedula_val}</strong>) bajo el cargo <strong>{escape(datos.get('cargo_str','-'))}</strong> en la dependencia <strong>{escape(trabajador.dependencia or 'DRSG')}</strong>.<br>
                        <small style="color: #a5d6a7;"><i class="fas fa-shield-alt me-1"></i> Datos guardados. Los listados y reportes ya están actualizados.</small>
                    </div>
                    <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                        <a href="/expedientes/trabajador/{trabajador.id}/" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-id-card me-1"></i> Ver Expediente Digital
                        </a>
                        <a href="/buscar/?cedula={cedula_val}" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-search me-1"></i> Abrir en Buscador
                        </a>
                        <a href="{url_listado}" class="btn btn-sm btn-outline-success" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-users me-1"></i> Ver Listado ({escape(trabajador.estatus.capitalize())})
                        </a>
                    </div>
                </div>
                """
    except Exception as e_tx:
        traceback.print_exc()
        return f"""
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error al registrar en Base de Datos: {escape(str(e_tx))}
            </div>
            """


def _editar_trabajador(ip, request, staged_action, user):
    trabajador_id = staged_action.get("trabajador_id")
    cambios = staged_action.get("cambios", {})
    trabajador = Trabajador.objects.filter(id=trabajador_id).first()
    if not trabajador:
        return """
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error: No se localizó el trabajador en la base de datos.
            </div>
            """
    try:
        previo = {"estatus": trabajador.estatus, "fecha_egreso": trabajador.fecha_egreso, "motivo_egreso": trabajador.motivo_egreso}
        form, errores = validar_trabajador(_datos_form_edicion(trabajador, cambios), instancia=trabajador)
        if errores:
            return html_errores(errores)
        detalles_cambios = {c: {"anterior": v.get("display_anterior", v.get("anterior")), "nuevo": v.get("display_nuevo", v.get("nuevo"))} for c, v in cambios.items()}
        with transaction.atomic():
            trabajador = construir_trabajador(form, instancia_previa=previo)
            trabajador.save()

        if previo["estatus"] != trabajador.estatus:
            enviar_correo_cambio_estatus_en_hilo(trabajador, previo["estatus"], trabajador.estatus)

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_PERSONAL,
                severidad=SEV_INFO,
                accion="EDICION_TRABAJADOR_IA",
                descripcion=f"El Asistente IA actualizó los datos de {trabajador.nombres} {trabajador.apellidos} tras confirmación del usuario.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"trabajador_id": trabajador.id, "cambios": detalles_cambios}
            )
        except Exception as e_log:
            logger.error("Error registrando auditoría: %s", e_log)


        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"Actualizar datos de {trabajador.nombres} {trabajador.apellidos}",
                "asistente": f"Se actualizaron exitosamente los datos de {trabajador.nombres} {trabajador.apellidos} (C.I. {trabajador.cedula})."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        url_listado = _obtener_url_listado_estatus(trabajador.estatus)
        cedula_val = escape(trabajador.cedula or "")
        return f"""
                <div style="margin-bottom:20px; padding:20px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 6px 20px rgba(0,0,0,0.25);">
                    <div style="color: #28a745; font-weight: 700; margin-bottom: 8px; font-size: 1.2em;">
                        <i class="fas fa-check-circle"></i> ¡Datos actualizados exitosamente en Base de Datos!
                    </div>
                    <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.7; margin-bottom: 12px;">
                        Se guardaron los cambios para <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> (C.I: <strong>{cedula_val}</strong>). La información y el buscador universal han sido sincronizados al instante.
                    </div>
                    <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                        <a href="/expedientes/trabajador/{trabajador.id}/" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 5px 14px; text-decoration: none;">
                            <i class="fas fa-id-card me-1"></i> Ver Expediente
                        </a>
                        <a href="/buscar/?cedula={cedula_val}" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 5px 14px; text-decoration: none;">
                            <i class="fas fa-search me-1"></i> Ir al Buscador
                        </a>
                        <a href="{url_listado}" class="btn btn-sm btn-outline-success" style="font-weight: 600; border-radius: 20px; padding: 5px 14px; text-decoration: none;">
                            <i class="fas fa-users me-1"></i> Ver Listado ({escape(trabajador.estatus.capitalize())})
                        </a>
                    </div>
                </div>
                """
    except Exception as e_tx:
        traceback.print_exc()
        return f"""
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error al actualizar en Base de Datos: {escape(str(e_tx))}
            </div>
            """
