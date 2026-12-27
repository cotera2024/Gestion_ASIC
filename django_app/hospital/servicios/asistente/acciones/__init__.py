from hospital.servicios.asistente.acciones.catalogo import _gestionar_catalogo
from hospital.servicios.asistente.acciones.correo import _enviar_correo
from hospital.servicios.asistente.acciones.estatus import _cambiar_estatus
from hospital.servicios.asistente.acciones.noticia import _publicar_noticia
from hospital.servicios.asistente.acciones.respaldo import _ejecutar_respaldo
from hospital.servicios.asistente.acciones.supervisor import _crear_supervisor
from hospital.servicios.asistente.acciones.trabajador import _crear_trabajador, _editar_trabajador
from hospital.servicios.asistente.control import _verificar_permiso_escritura_ia


def _ejecutar_accion_confirmada(request, staged_action):
    if not _verificar_permiso_escritura_ia(request.user):
        return """
        <div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;">
            <i class="fas fa-exclamation-triangle"></i> No posees privilegios suficientes (ADMIN) para autorizar cambios en la base de datos.
        </div>
        """

    tipo_accion = staged_action.get("tipo_accion")
    user = request.user
    ip = request.META.get('REMOTE_ADDR', '127.0.0.1')
    ua = (request.META.get('HTTP_USER_AGENT') or '')[:250]

    if tipo_accion == "crear_trabajador":
        respuesta = _crear_trabajador(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "editar_trabajador":
        respuesta = _editar_trabajador(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "gestionar_catalogo":
        respuesta = _gestionar_catalogo(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "ejecutar_respaldo":
        respuesta = _ejecutar_respaldo(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "publicar_noticia":
        respuesta = _publicar_noticia(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "cambiar_estatus":
        respuesta = _cambiar_estatus(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "enviar_correo":
        respuesta = _enviar_correo(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    elif tipo_accion == "crear_supervisor":
        respuesta = _crear_supervisor(ip, request, staged_action, user)
        if respuesta is not None:
            return respuesta

    return "<div style='color:#ffc107;'>Acción desconocida.</div>"
