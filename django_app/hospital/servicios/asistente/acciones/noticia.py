import logging
import traceback

from django.db import transaction
from django.utils import timezone
from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_noticia
from hospital.models import Noticia
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_SISTEMA, SEV_INFO
from hospital.servicios.noticias.portal import invalidar_cache_noticias

logger = logging.getLogger(__name__)


def _publicar_noticia(ip, request, staged_action, user):
    if not (user.is_superuser or user.groups.filter(name='ADMIN').exists()):
        return "<div style='color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-lock me-2'></i> Privilegios insuficientes: Solo los administradores principales pueden publicar comunicados en el portal.</div>"
    datos = staged_action.get("datos_recolectados", {})
    titulo = (datos.get("titulo") or "").strip()
    contenido = (datos.get("contenido") or "").strip()
    _, errores_not = validar_noticia(titulo, contenido)
    if errores_not:
        return html_errores(errores_not)
    try:
        with transaction.atomic():
            noticia = Noticia.objects.create(
                titulo=titulo,
                contenido=contenido,
                fecha_publicacion=timezone.now(),
                activo=True
            )

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_SISTEMA,
                severidad=SEV_INFO,
                accion="PUBLICAR_NOTICIA_IA",
                descripcion=f"El Asistente IA publicó el comunicado '{noticia.titulo}' (ID: {noticia.id}) tras confirmación explícita del usuario.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"noticia_id": noticia.id, "titulo": noticia.titulo}
            )
        except Exception as e_log:
            logger.error("Error registrando auditoría noticia: %s", e_log)

        try:
            invalidar_cache_noticias()
        except Exception as e_c:
            logger.error("Error invalidando caché noticias: %s", e_c)

        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"Publicar noticia: {noticia.titulo}",
                "asistente": f"Noticia '{noticia.titulo}' publicada con éxito en el portal."
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        return f"""
                <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                        <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                            <i class="fas fa-newspaper me-2"></i> ¡Noticia Publicada con Éxito en el Portal!
                        </div>
                        <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                            ACTIVA EN LÍNEA
                        </span>
                    </div>
                    <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                        El comunicado <strong>"{escape(noticia.titulo)}"</strong> ya está disponible para todo el personal y visitantes en la cartelera digital.
                    </div>
                    <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                        <a href="/noticias/{noticia.id}/" target="_blank" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-eye me-1"></i> Ver Noticia en el Portal
                        </a>
                        <a href="/noticias/" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-globe me-1"></i> Cartelera General
                        </a>
                    </div>
                </div>
                """
    except Exception as e_not:
        traceback.print_exc()
        return f"""
            <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
                <i class="fas fa-exclamation-triangle"></i> Error publicando noticia: {escape(str(e_not))}
            </div>
            """
