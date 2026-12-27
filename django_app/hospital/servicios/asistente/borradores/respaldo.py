import secrets

from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html


def _preparar_borrador_respaldo(staged_action, motivo="Ejecutado a solicitud vía Asistente IA"):
    staged_action["tipo_accion"] = "ejecutar_respaldo"
    staged_action["motivo"] = motivo
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card
