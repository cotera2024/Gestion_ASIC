import logging
import hashlib

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render

from hospital.nucleo.json_rapido import a_json

from hospital.views.asistente.consulta_ia import _consultar_a_la_ia
from hospital.views.asistente.borrador_en_curso import _atender_borrador_en_curso
from hospital.views.asistente.intenciones import _respuesta_directa
from hospital.cache.cifrada import leer_cifrado
from hospital.servicios.asistente.borradores.supervisor import CLAVES_SUPERVISOR
from hospital.servicios.asistente.confirmacion import _cancelar_accion_ia, _resultado_confirmacion
from hospital.servicios.asistente.control import obtener_version_cache, _verificar_rate_limit_usuario
from hospital.servicios.asistente.presentacion import _html_aviso_ia
from hospital.servicios.asistente.texto import _extraer_resumen_plano, _normalizar_pregunta_para_cache
from hospital.cache.claves import CACHE_IA_VERSION_KEY
from hospital.servicios.configuracion import get_client_config, ia_esta_configurada, mensaje_servicio_faltante

logger = logging.getLogger(__name__)


def _etiqueta_proveedor_ia(endpoint: str) -> str:
    ep = (endpoint or "").lower()
    if "groq.com" in ep:
        return "Groq"
    if "generativelanguage.googleapis.com" in ep:
        return "Google Gemini"
    if "deepseek.com" in ep:
        return "DeepSeek"
    if "anthropic.com" in ep:
        return "Anthropic"
    if "openai.com" in ep:
        return "OpenAI"
    if "127.0.0.1" in ep or "localhost" in ep or "11434" in ep:
        return "Ollama local"
    return "Proveedor IA"


def ia_preguntas(request):

    respuesta_final = ""
    pregunta = ""

    try:
        cfg = get_client_config()
        API_KEY = cfg.get("api_key") or ""
        ENDPOINT = (cfg.get("endpoint") or "").strip()
        IA_MODEL = (cfg.get("ia_model") or "").strip()
        if not ENDPOINT:
            ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
            IA_MODEL = IA_MODEL or "llama-3.3-70b-versatile"
        if not ia_esta_configurada(cfg):
            raise RuntimeError("Falta la clave del asistente.")
    except RuntimeError:
        messages.warning(request, mensaje_servicio_faltante("ia_preguntas", request.user))
        return redirect("admin-dashboard")
    except Exception as e:
        return render(
            request, "pc/asistente/consultas_ia.html", {"respuesta": f"Error Config: {e}"}
        )

    if request.method == "POST":
        accion_post = request.POST.get("accion")
        if accion_post == "confirmar_accion_ia":
            staged = request.session.get("ia_staged_action")
            token = (request.POST.get("token") or "").strip()
            if not staged:
                html_resultado = _html_aviso_ia("No hay ninguna acción pendiente", "Esta tarjeta ya no tiene una operación asociada: pudo haberse guardado o cancelado antes. Revisa el listado o dime qué deseas hacer.")
            else:
                html_resultado = _resultado_confirmacion(request, staged, token_recibido=token)
            h_count = len(request.session.get('ia_chat_history', []))
            return JsonResponse({"status": "ok", "resultado_html": html_resultado, "respuesta": html_resultado, "historial_count": h_count})

        if accion_post == "cancelar_accion_ia":
            html_canc = _cancelar_accion_ia(request)
            h_count = len(request.session.get('ia_chat_history', []))
            return JsonResponse({"status": "ok", "resultado_html": html_canc, "respuesta": html_canc, "historial_count": h_count})

        if accion_post == "limpiar_historial":
            request.session['ia_chat_history'] = []
            if 'ia_staged_action' in request.session:
                del request.session['ia_staged_action']
            if hasattr(request.session, 'modified'):
                request.session.modified = True
            return JsonResponse({"status": "ok", "mensaje": "Memoria conversacional y borradores reiniciados.", "historial_count": 0})

        pregunta_raw = request.POST.get("pregunta", "").strip()
        pregunta = pregunta_raw[:1000]

        if pregunta:
            staged_act = request.session.get('ia_staged_action')
            respuesta = _atender_borrador_en_curso(request, pregunta, staged_act)
            if respuesta is not None:
                return respuesta

            respuesta = _respuesta_directa(request, pregunta, staged_act)
            if respuesta is not None:
                return respuesta

            if not _verificar_rate_limit_usuario(request, max_por_minuto=15):
                msg_limit = "<div style='color:#ffc107; padding:15px; border-left:4px solid #ffc107; background:rgba(255,193,7,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-exclamation-triangle'></i> Has realizado muchas consultas consecutivas. Por favor espera unos segundos antes de enviar una nueva consulta para no saturar el servicio.</div>"
                if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("modo_async") == "1":
                    return JsonResponse({"status": "error", "respuesta": msg_limit, "pregunta": pregunta})
                return render(
                    request,
                    "pc/asistente/consultas_ia.html",
                    {
                        "respuesta": msg_limit,
                        "pregunta": pregunta,
                    },
                )

            historial_sesion = request.session.get('ia_chat_history', [])
            historial_contexto = ""
            if historial_sesion:
                lineas_h = []
                for h in historial_sesion[-4:]:
                    u_t = (h.get('usuario') or "").strip()
                    a_t = (h.get('asistente') or "").strip()
                    if u_t and a_t:
                        lineas_h.append(f"- Usuario preguntó: {u_t}\n  Respuesta previa: {a_t}")
                if lineas_h:
                    historial_contexto = (
                        "\nHISTORIAL RECIENTE DE LA CONVERSACIÓN:\n"
                        + "\n".join(lineas_h)
                        + "\n(IMPORTANTE: Utiliza este contexto previo si la consulta actual del usuario hace referencia a datos, pronombres o listas anteriores como 'de esos', 'ellos', 'sus cédulas', 'cuántos son...', 'grafícalos', 'en barras', etc.)\n"
                    )

            staged_act = request.session.get('ia_staged_action')
            contexto_borrador = ""
            if staged_act:
                contexto_borrador = (
                    "\nBORRADOR DE ACCIÓN ACTIVO EN SESIÓN:\n"
                    f"- Tipo de acción: {staged_act.get('tipo_accion')}\n"
                    f"- Estado actual: {staged_act.get('estado')}\n"
                    f"- Datos ya recolectados: {a_json({k: v for k, v in staged_act.get('datos_recolectados', {}).items() if k not in CLAVES_SUPERVISOR})}\n"
                    f"- Campos pendientes/faltantes: {a_json(staged_act.get('faltantes', []))}\n"
                    "(IMPORTANTE: El usuario continúa aportando o modificando campos de este borrador. Debes emitir 'accion_borrador' incorporando estos nuevos datos).\n"
                )

            pregunta_norm = _normalizar_pregunta_para_cache(pregunta)
            hist_seed = "".join([(h.get('usuario') or "")[:25] for h in historial_sesion[-3:]])
            hash_q = hashlib.md5(f"{hist_seed}_{pregunta_norm}".encode("utf-8"), usedforsecurity=False).hexdigest()
            ver_ia = obtener_version_cache(CACHE_IA_VERSION_KEY)
            cache_key_ia = f"ia_resp_v{ver_ia}_{hash_q}"
            respuesta_cacheada = leer_cifrado(cache_key_ia)
            if respuesta_cacheada and not staged_act and not any(k in pregunta.lower() for k in ["registra", "agregar trabajador", "nuevo trabajador", "editar", "modificar"]):
                logger.info(f"[CACHE] Respuesta IA cacheada (Hit v{ver_ia}).")
                respuesta_final = respuesta_cacheada
                resumen_plano = _extraer_resumen_plano(respuesta_final)
                if resumen_plano:
                    hist_actual = request.session.get('ia_chat_history', [])
                    hist_actual.append({"usuario": pregunta, "asistente": resumen_plano})
                    request.session['ia_chat_history'] = hist_actual[-4:]
                    if hasattr(request.session, 'modified'):
                        request.session.modified = True
            else:
                respuesta_final = _consultar_a_la_ia(API_KEY, ENDPOINT, IA_MODEL, cache_key_ia, contexto_borrador, historial_contexto, pregunta, request, respuesta_final)

    hist_count = len(request.session.get('ia_chat_history', []))
    if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("modo_async") == "1":
        is_error = not respuesta_final or "color:#ff4d4d" in respuesta_final or "color:red" in respuesta_final or "Error Interno" in respuesta_final
        return JsonResponse({
            "status": "error" if is_error else "ok",
            "respuesta": respuesta_final,
            "pregunta": pregunta,
            "historial_count": hist_count,
        })

    return render(
        request,
        "pc/asistente/consultas_ia.html",
        {
            "respuesta": respuesta_final,
            "pregunta": pregunta,
            "historial_count": hist_count,
            "historial_sesion": request.session.get('ia_chat_history', []) if hasattr(request, 'session') else [],
            "ia_proveedor": _etiqueta_proveedor_ia(ENDPOINT),
            "ia_modelo": IA_MODEL,
            "ia_es_local": _etiqueta_proveedor_ia(ENDPOINT) == "Ollama local",
            "ia_online": bool(getattr(settings, "ASIC_ONLINE", True)),
        },
    )
