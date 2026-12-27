import logging
import traceback

from django.contrib.auth.models import Group, User
from django.db import transaction
from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_supervisor
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_AUTH, SEV_INFO
from hospital.servicios.asistente.borradores.supervisor import _descifrar_claves_supervisor

logger = logging.getLogger(__name__)


def _crear_supervisor(ip, request, staged_action, user):
    if not (user.is_superuser or user.groups.filter(name='ADMIN').exists()):
        return "<div style='color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-lock me-2'></i> Privilegios insuficientes: Solo los administradores principales pueden crear nuevos supervisores.</div>"
    datos = staged_action.get("datos_recolectados", {})
    datos = dict(datos)
    _descifrar_claves_supervisor(datos)
    form_sup, errores_sup = validar_supervisor(datos)
    if errores_sup:
        return html_errores(errores_sup)
    uname = form_sup.cleaned_data["username"].lower()
    pwd = form_sup.cleaned_data["password"]
    em = (datos.get("email") or "").strip()
    fn = form_sup.cleaned_data["first_name"]
    ln = form_sup.cleaned_data["last_name"]

    try:
        with transaction.atomic():
            nuevo_user = User(username=uname, email=em, first_name=fn, last_name=ln, is_active=True)
            nuevo_user.set_password(pwd)
            nuevo_user.save()

            sup_group, _ = Group.objects.get_or_create(name="Supervisor")
            nuevo_user.groups.add(sup_group)

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_AUTH,
                severidad=SEV_INFO,
                accion="CREAR_SUPERVISOR_IA",
                descripcion=f"El Asistente IA creó exitosamente la cuenta de supervisor '{uname}' ({fn} {ln}) tras confirmación explícita.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"username": uname, "email": em, "grupo": "Supervisor", "supervisor_id": nuevo_user.id}
            )
        except Exception as e_log:
            logger.error("Error auditoría supervisor: %s", e_log)

        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"Registrar supervisor {uname}",
                "asistente": f"Supervisor {uname} creado exitosamente con acceso al sistema."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        return f"""
                <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                        <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                            <i class="fas fa-user-shield me-2"></i> ¡Supervisor Creado con Éxito!
                        </div>
                        <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                            ROL: SUPERVISOR
                        </span>
                    </div>
                    <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                        La cuenta <strong>{escape(uname)}</strong> ha sido activada en el grupo de supervisores institucionales. Ya puede iniciar sesión para gestionar trabajadores y expedientes.
                    </div>
                    <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                        <a href="/panel_supervisores/" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-users-cog me-1"></i> Ver Panel de Supervisores
                        </a>
                    </div>
                </div>
                """
    except Exception as e_sup:
        traceback.print_exc()
        return f"""
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error creando supervisor: {escape(str(e_sup))}
            </div>
            """
