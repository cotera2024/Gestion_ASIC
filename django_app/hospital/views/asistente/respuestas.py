from django.http import JsonResponse
from django.template.response import TemplateResponse as render

PLANTILLA = "pc/asistente/consultas_ia.html"
TURNOS_RECORDADOS = 4


def es_peticion_asincrona(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("modo_async") == "1"


def recordar_turno(request, pregunta, resumen):
    historial = request.session.get("ia_chat_history", [])
    historial.append({"usuario": pregunta, "asistente": resumen})
    request.session["ia_chat_history"] = historial[-TURNOS_RECORDADOS:]
    request.session.modified = True


def responder(request, pregunta, html):
    cantidad = len(request.session.get("ia_chat_history", []))
    if es_peticion_asincrona(request):
        return JsonResponse({"status": "ok", "respuesta": html, "pregunta": pregunta, "historial_count": cantidad})
    return render(request, PLANTILLA, {"respuesta": html, "pregunta": pregunta, "historial_count": cantidad})


def responder_y_recordar(request, pregunta, html, resumen):
    recordar_turno(request, pregunta, resumen)
    return responder(request, pregunta, html)


def responder_borrador(request, pregunta, borrador, html):
    request.session["ia_staged_action"] = borrador
    request.session.modified = True
    return responder(request, pregunta, html)
