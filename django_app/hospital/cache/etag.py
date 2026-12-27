import re

from django.http import HttpResponse, HttpResponseNotModified

from hospital.nucleo.json_rapido import a_json_bytes

_CARACTERES_INVALIDOS_ETAG = re.compile(r"[^A-Za-z0-9._-]+")


def _limpiar_segmento(valor) -> str:
    limpio = _CARACTERES_INVALIDOS_ETAG.sub("_", str(valor or "").strip())
    return limpio or "0"


def construir_etag(ambito: str, *partes_version) -> str:
    segmentos = [_limpiar_segmento(ambito)] + [_limpiar_segmento(p) for p in partes_version]
    return '"' + "-".join(segmentos) + '"'


def _normalizar_token_etag(token: str) -> str:
    t = (token or "").strip()
    if t.startswith(("W/", "w/")):
        t = t[2:].strip()
    return t


def coincide_etag(request, etag: str) -> bool:
    cabecera = request.META.get("HTTP_IF_NONE_MATCH")
    if not cabecera:
        return False
    objetivo = _normalizar_token_etag(etag)
    for candidato in cabecera.split(","):
        limpio = _normalizar_token_etag(candidato)
        if limpio == "*" or limpio == objetivo:
            return True
    return False


def aplicar_etag(response, etag: str, *, publico: bool = False):
    response["ETag"] = etag
    response["Cache-Control"] = "public, no-cache" if publico else "private, no-cache"
    vary_esperado = "Accept-Encoding" if publico else "Cookie, Accept-Encoding"
    vary_actual = response.get("Vary", "")
    if not vary_actual:
        response["Vary"] = vary_esperado
    else:
        partes = [p.strip() for p in vary_actual.split(",") if p.strip()]
        for item in vary_esperado.split(", "):
            if item.lower() not in {p.lower() for p in partes}:
                partes.append(item)
        response["Vary"] = ", ".join(partes)
    return response


def respuesta_si_no_modificado(request, etag: str, *, publico: bool = False):
    if request.method not in ("GET", "HEAD"):
        return None
    if coincide_etag(request, etag):
        resp = HttpResponseNotModified()
        return aplicar_etag(resp, etag, publico=publico)
    return None


def respuesta_json_etag(request, etag: str, productor, *, publico: bool = False):
    not_modified = respuesta_si_no_modificado(request, etag, publico=publico)
    if not_modified is not None:
        return not_modified

    payload = productor()
    if payload is None:
        return None

    if isinstance(payload, (bytes, bytearray)):
        cuerpo = bytes(payload)
    elif isinstance(payload, str):
        cuerpo = payload.encode("utf-8")
    else:
        cuerpo = a_json_bytes(payload)

    resp = HttpResponse(cuerpo, content_type="application/json; charset=utf-8")
    return aplicar_etag(resp, etag, publico=publico)
