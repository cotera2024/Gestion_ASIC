import hashlib
import secrets
import traceback

from django.core.cache import cache

from hospital.servicios.asistente.acciones import _ejecutar_accion_confirmada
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
from hospital.servicios.asistente.presentacion import MSG_YA_PROCESADA, _html_aviso_ia
from hospital.servicios.asistente.texto import _frase_normalizada


FRASES_CONFIRMAR = {
    "si", "si confirma", "si confirmo", "si guarda", "si guardalo", "si adelante", "si procede",
    "confirma", "confirmo", "confirmar", "confirmalo", "guarda", "guardar", "guardalo",
    "procede", "proceder", "adelante", "dale", "acepto", "correcto", "de acuerdo",
}
FRASES_CANCELAR = {
    "cancela", "cancelar", "cancelalo", "cancelar operacion", "denegar", "descarta", "descartar", "descartalo",
    "anula", "anular", "anulalo", "olvidalo", "rechazar", "abortar", "reiniciar", "reinicia", "resetear",
    "limpiar", "salir", "empezar de nuevo", "comenzar de nuevo", "ya no quiero", "no hacer nada",
}


def _es_confirmacion_explicita(texto: str) -> bool:
    return _frase_normalizada(texto) in FRASES_CONFIRMAR


def _es_cancelacion_explicita(texto: str, estado: str) -> bool:
    frase = _frase_normalizada(texto)
    return frase in FRASES_CANCELAR or (frase == "no" and estado == "pendiente_confirmacion")


def _repreparar_borrador(request, staged):
    tipo = staged.get("tipo_accion")
    try:
        if tipo == "editar_trabajador":
            resultado = _validar_y_preparar_borrador_edicion(staged)
        elif tipo == "gestionar_catalogo":
            resultado = _validar_y_preparar_borrador_catalogo(staged)
        elif tipo == "ejecutar_respaldo":
            resultado = _preparar_borrador_respaldo(staged, motivo=staged.get("motivo") or "Respaldo solicitado vía Asistente IA")
        elif tipo == "publicar_noticia":
            resultado = _preparar_borrador_noticia(staged)
        elif tipo == "cambiar_estatus":
            resultado = _preparar_borrador_cambiar_estatus(staged)
        elif tipo == "enviar_correo":
            resultado = _preparar_borrador_enviar_correo(staged)
        elif tipo == "crear_supervisor":
            resultado = _preparar_borrador_crear_supervisor(staged)
        else:
            staged["opcionales_descartados"] = True
            resultado = _validar_y_preparar_borrador_registro(staged)
    except Exception:
        traceback.print_exc()
        return _html_aviso_ia("No pude actualizar el resumen", "Tus datos siguen guardados en el borrador y no se escribió nada. Envíame el dato que quieras completar o pulsa «Nuevo Tema» para empezar de nuevo.")

    request.session['ia_staged_action'] = staged
    request.session.modified = True
    valido, faltantes, html = resultado
    if valido:
        return _html_aviso_ia("Resumen actualizado", "Los datos pudieron cambiar, así que preparé el resumen de nuevo. Revísalo y confirma; todavía no se guardó nada.") + html
    if html:
        return html
    lista = ", ".join(str(f) for f in faltantes)
    return _html_aviso_ia("Faltan datos para continuar", f"Todavía no se guardó nada. Indícame: {lista}.")


def _resultado_confirmacion(request, staged, token_recibido=None):
    autorizado, html = _confirmar_borrador(request, staged, token_recibido=token_recibido)
    if autorizado:
        return html
    if html == MSG_YA_PROCESADA:
        return _html_aviso_ia("Esta acción ya se procesó", "No se repitió la operación. Puedes revisar el resultado en el módulo correspondiente.")
    return _repreparar_borrador(request, staged)


def _confirmar_borrador(request, staged, token_recibido=None):
    token = (staged.get("token") or "").strip()
    if staged.get("estado") != "pendiente_confirmacion" or not token:
        return False, "Esta acción aún no tiene una tarjeta de confirmación vigente."
    if token_recibido is not None and not secrets.compare_digest(token, token_recibido):
        return False, "El token de la acción es inválido o ha caducado."
    if not cache.add(f"ia_token_usado_{hashlib.sha256(token.encode()).hexdigest()}", 1, 60 * 60 * 24):
        return False, MSG_YA_PROCESADA

    html = _ejecutar_accion_confirmada(request, staged)

    if 'ia_staged_action' in request.session:
        vigente = request.session['ia_staged_action']
        vigente["estado"] = "recopilando"
        vigente.pop("token", None)
        request.session['ia_staged_action'] = vigente
        request.session.modified = True
    return True, html


def _cancelar_accion_ia(request, staged_action=None):
    if hasattr(request, 'session') and 'ia_staged_action' in request.session:
        del request.session['ia_staged_action']
    if hasattr(request, 'session'):
        hist_actual = request.session.get('ia_chat_history', [])
        hist_actual.append({
            "usuario": "Cancelar operación",
            "asistente": "Operación cancelada. El borrador fue descartado sin modificar la base de datos."
        })
        request.session['ia_chat_history'] = hist_actual[-6:]
        if hasattr(request.session, 'modified'):
            request.session.modified = True
    return """
    <div style="margin-bottom:20px; padding:18px 20px; background: rgba(255, 77, 77, 0.08); border-left: 4px solid #ff4d4d; border-radius: 0 14px 14px 0; box-shadow: 0 4px 15px rgba(0,0,0,0.2);">
        <div style="color: #ff4d4d; font-weight: 600; margin-bottom: 8px; font-size: 1.1em;">
            <i class="fas fa-ban"></i> Operación Cancelada
        </div>
        <div style="color: #ffcdd2; font-size: 1.05em; line-height: 1.7;">
            Se ha descartado el borrador correctamente. No se aplicó ninguna modificación a la Base de Datos. ¿En qué otra consulta puedo ayudarte?
        </div>
    </div>
    """
