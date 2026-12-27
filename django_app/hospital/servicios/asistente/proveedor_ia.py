import logging
import re
import time

import certifi
import urllib3

from hospital.carga_diferida import Diferido
from hospital.nucleo.json_rapido import de_json

logger = logging.getLogger(__name__)


bleach = Diferido("bleach")
requests = Diferido("requests")
markdown = Diferido("markdown")


urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


_ETIQUETAS_IA = ["p", "br", "strong", "em", "ul", "ol", "li", "code", "pre", "blockquote", "h4", "h5", "h6", "a"]


def _markdown_seguro(texto) -> str:
    html = markdown.markdown(str(texto or ""))
    return bleach.clean(html, tags=_ETIQUETAS_IA, attributes={"a": ["href", "title"]}, protocols=["http", "https", "mailto"], strip=True)


def _texto_plano_ia(texto) -> str:
    return bleach.clean(str(texto or ""), tags=[], strip=True)


def _sin_secretos(texto) -> str:
    return re.sub(r'(?i)((?:api[_-]?)?key=)[^&\s\'"]+', r'\1***', str(texto or ""))


def _es_endpoint_gemini(endpoint: str) -> bool:
    return "generativelanguage.googleapis.com" in (endpoint or "").lower()


def _es_endpoint_anthropic(endpoint: str) -> bool:
    return "api.anthropic.com" in (endpoint or "").lower()


def _extraer_json_tareas(texto_ia: str):
    if not texto_ia:
        return None
    clean = re.sub(r'```(?:json)?\s*', '', texto_ia).replace("```", "").strip()
    try:
        res = de_json(clean)
        if isinstance(res, (dict, list)):
            return [res] if isinstance(res, dict) else res
    except Exception:
        pass

    match_arr = re.search(r'\[\s*\{.*\}\s*\]', texto_ia, re.DOTALL)
    if match_arr:
        try:
            res = de_json(match_arr.group(0))
            if isinstance(res, list):
                return res
        except Exception:
            pass

    match_obj = re.search(r'\{[^{}]*\}', texto_ia, re.DOTALL)
    if match_obj:
        try:
            res = de_json(match_obj.group(0))
            if isinstance(res, dict):
                return [res]
        except Exception:
            pass

    return None


def ejecutar_llamada_ia(endpoint, prompt, api_key="", model="", reintentos=3, system_prompt=""):
    intentos = 0
    es_gemini = _es_endpoint_gemini(endpoint)
    es_anthropic = _es_endpoint_anthropic(endpoint)

    if es_gemini:
        url = endpoint
        if model:
            if "/models/" in url and ":generateContent" in url:
                url = re.sub(r"/models/[^/:]+:generateContent", f"/models/{model}:generateContent", url)
            elif "/models/" not in url and ":generateContent" in url:
                url = re.sub(r"models/[^/:]+", f"models/{model}", url)
            elif "/models/" not in url:
                url = url.rstrip("/") + f"/models/{model}:generateContent"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["x-goog-api-key"] = api_key
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "thinkingConfig": {"thinkingBudget": 0},
                "temperature": 0.1
            }
        }
        if system_prompt:
            payload["system_instruction"] = {"parts": [{"text": system_prompt}]}
    elif es_anthropic:
        url = endpoint
        headers = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01"
        }
        modelo_efectivo = (model or "").strip() or "claude-3-5-haiku-20241022"
        payload = {
            "model": modelo_efectivo,
            "max_tokens": 1024,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1
        }
        if system_prompt:
            payload["system"] = system_prompt
    else:
        url = endpoint
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        modelo_efectivo = (model or "").strip() or "llama-3.3-70b-versatile"
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": modelo_efectivo,
            "messages": messages,
            "temperature": 0.1
        }

    while intentos < reintentos:
        try:
            if es_gemini:
                proto = f"Gemini ({model or 'default'})"
            elif es_anthropic:
                proto = f"Claude/Anthropic ({payload.get('model')})"
            else:
                proto = f"OpenAI-Compatible ({payload.get('model')})"

            logger.info(f"[LOG] IA Intento {intentos + 1} vía {proto}...")
            ca_bundle = certifi.where() if url.lower().startswith("https://") else None
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=25, verify=ca_bundle or True)
            except requests.exceptions.SSLError:
                logger.warning("[LOG] Advertencia de certificado SSL en conexión externa. Reintentando con certifi bundle...")
                r = requests.post(url, headers=headers, json=payload, timeout=25, verify=certifi.where())

            if r.status_code == 200:
                data = r.json()
                if es_gemini:
                    texto = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                elif es_anthropic:
                    texto = data["content"][0]["text"].strip()
                else:
                    texto = data["choices"][0]["message"]["content"].strip()
                return texto, None
            elif r.status_code == 429:
                logger.warning(f"[LOG] Rate limit (429) detectado en proveedor de IA (intento {intentos + 1}/{reintentos})...")
                if intentos == reintentos - 1:
                    return None, "Límite de consultas por minuto alcanzado (Rate Limit 429). Por favor espera unos 15-30 segundos antes de enviar otra consulta, o utiliza un modelo más rápido (ej: 'gemini-2.5-flash-lite' o Groq en Configuración)."
                time.sleep(4 * (intentos + 1))
            else:
                detalle = ""
                try:
                    detalle = f": {_sin_secretos(r.text[:140])}"
                except Exception:
                    pass
                return None, f"Error API ({r.status_code}){detalle}"
        except Exception as e:
            logger.error(f"[LOG] Error Red / Proveedor IA: {_sin_secretos(e)}")
            if intentos == reintentos - 1:
                return None, f"Error de conexión con el proveedor de IA: {_sin_secretos(e)}"
            time.sleep(2)
        intentos += 1
    return None, "Tiempo agotado al consultar al proveedor de IA."
