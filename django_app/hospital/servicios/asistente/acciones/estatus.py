import logging
from datetime import date
import traceback

from django.db import transaction
from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_estatus
from hospital.models import Trabajador
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_PERSONAL, SEV_INFO
from hospital.servicios.asistente.busqueda import _obtener_url_listado_estatus
from hospital.servicios.correo.trabajador import enviar_correo_cambio_estatus_en_hilo

logger = logging.getLogger(__name__)


def _cambiar_estatus(ip, request, staged_action, user):
    datos = staged_action.get("datos_recolectados", {})
    t_id = datos.get("trabajador_id")
    trabajador = Trabajador.objects.filter(id=t_id).first() if t_id else None
    if not trabajador:
        return "<div style='color:#ff4d4d;'><i class='fas fa-exclamation-triangle'></i> No se encontró el trabajador especificado.</div>"

    nuevo_est = (datos.get("nuevo_estatus") or "activo").lower().strip()
    motivo = (datos.get("motivo") or "").strip()
    est_prev = trabajador.estatus

    errores_est = validar_estatus(nuevo_est, motivo)
    if errores_est:
        return html_errores(errores_est)

    try:
        with transaction.atomic():
            trabajador.estatus = nuevo_est
            if est_prev != nuevo_est:
                trabajador.fecha_egreso = date.today()
            if motivo:
                trabajador.motivo_egreso = motivo
            trabajador.save()

        if est_prev != nuevo_est:
            enviar_correo_cambio_estatus_en_hilo(trabajador, est_prev, nuevo_est)

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_PERSONAL,
                severidad=SEV_INFO,
                accion="CAMBIO_ESTATUS_IA",
                descripcion=f"El Asistente IA actualizó el estatus de {trabajador.nombres} {trabajador.apellidos} de '{est_prev}' a '{nuevo_est}' (Motivo: {motivo or 'No especificado'}).",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"trabajador_id": trabajador.id, "estatus_anterior": est_prev, "nuevo_estatus": nuevo_est, "motivo": motivo}
            )
        except Exception as e_log:
            logger.error("Error registrando auditoría cambio estatus: %s", e_log)


        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"Cambiar estatus de {trabajador.nombres} {trabajador.apellidos} a {nuevo_est}",
                "asistente": f"El estatus del trabajador {trabajador.nombres} {trabajador.apellidos} fue cambiado exitosamente a {nuevo_est.upper()}."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        url_est = _obtener_url_listado_estatus(nuevo_est)
        return f"""
                <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                        <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                            <i class="fas fa-user-check me-2"></i> ¡Estatus Actualizado Exitosamente!
                        </div>
                        <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                            NUEVO ESTATUS: {escape(nuevo_est.upper())}
                        </span>
                    </div>
                    <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                        El trabajador <strong>{escape(trabajador.nombres)} {escape(trabajador.apellidos)}</strong> (C.I: <strong>{escape(str(trabajador.cedula))}</strong>) ahora figura como <strong>{escape(nuevo_est.capitalize())}</strong> en el sistema.
                    </div>
                    <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                        <a href="{url_est}" class="btn btn-sm btn-success" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-list me-1"></i> Ver Listado de {escape(nuevo_est.capitalize())}
                        </a>
                        <a href="/buscar/?cedula={escape(str(trabajador.cedula))}" class="btn btn-sm btn-outline-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-id-card me-1"></i> Ficha del Trabajador
                        </a>
                    </div>
                </div>
                """
    except Exception as e_est:
        traceback.print_exc()
        return f"""
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error al cambiar estatus: {escape(str(e_est))}
            </div>
            """
