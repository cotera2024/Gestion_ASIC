import logging
import os
import traceback

from django.utils.html import escape

from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_BUNKER, SEV_INFO
from hospital.servicios.respaldos.automaticos import ejecutar_respaldo_automatico

logger = logging.getLogger(__name__)


def _ejecutar_respaldo(ip, request, staged_action, user):
    if not (user.is_superuser or user.groups.filter(name='ADMIN').exists()):
        return "<div style='color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-lock me-2'></i> Privilegios insuficientes: Solo los administradores principales pueden ejecutar respaldos del sistema.</div>"
    motivo = staged_action.get("motivo", "Respaldo solicitado vía Asistente IA")
    try:
        exito, mensaje_o_ruta = ejecutar_respaldo_automatico(motivo=motivo)
        if not exito:
            return f"""
                <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                    <i class="fas fa-exclamation-triangle"></i> No se pudo completar el respaldo: {escape(str(mensaje_o_ruta))}
                </div>
                """

        nombre_archivo = os.path.basename(mensaje_o_ruta)
        tam_mb = round(os.path.getsize(mensaje_o_ruta) / (1024 * 1024), 2) if os.path.exists(mensaje_o_ruta) else 0

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_BUNKER,
                severidad=SEV_INFO,
                accion="RESPALDO_EMERGENCIA_IA",
                descripcion=f"El Asistente IA ejecutó un respaldo de emergencia cifrado ({nombre_archivo}, {tam_mb} MB) tras confirmación explícita del usuario.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"archivo": nombre_archivo, "tamano_mb": tam_mb, "motivo": motivo}
            )
        except Exception as e_log:
            logger.error("Error registrando auditoría respaldo: %s", e_log)

        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": "Ejecutar respaldo de emergencia",
                "asistente": f"Respaldo generado exitosamente: {nombre_archivo} ({tam_mb} MB)."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        return f"""
            <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                    <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                        <i class="fas fa-shield-alt me-2"></i> Copia de seguridad creada
                    </div>
                    <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                        {tam_mb} MB
                    </span>
                </div>
                <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                    El archivo <strong>{escape(nombre_archivo)}</strong> se guardó en este equipo y, si Google Drive está configurado, se subirá a la nube.
                </div>
                <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                    <a href="/monitor-respaldos/" class="btn btn-sm btn-success" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                        <i class="fas fa-desktop me-1"></i> Ir al Monitor de Respaldos
                    </a>
                    <a href="/respaldos/local/" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                        <i class="fas fa-cloud me-1"></i> Ver respaldos
                    </a>
                </div>
            </div>
            """
    except Exception as e_resp:
        traceback.print_exc()
        return f"""
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error ejecutando respaldo: {escape(str(e_resp))}
            </div>
            """
