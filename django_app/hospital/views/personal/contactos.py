import re

from django.http import HttpResponse
from django.template.response import TemplateResponse as render

from hospital.servicios.personal.listados import obtener_contactos


def libreta_contactos_mobile(request):
    return render(request, 'mobile/personal/libreta_contactos.html', {'contactos': obtener_contactos()})


def _limpiar_campo_vcard(valor, max_len=120):
    return re.sub(r"[\r\n;]+", " ", str(valor or "")).strip()[:max_len]


def descargar_vcard_contacto(request):
    nombre = _limpiar_campo_vcard(request.GET.get("nombre"), 100) or "Contacto"
    tel = _limpiar_campo_vcard(request.GET.get("tel"), 40)
    dep = _limpiar_campo_vcard(request.GET.get("dep"), 100)
    cargo = _limpiar_campo_vcard(request.GET.get("cargo"), 100)
    if not tel or tel in ("-", "None"):
        return HttpResponse("Sin teléfono registrado.", status=400, content_type="text/plain; charset=utf-8")

    vcard = (
        "BEGIN:VCARD\r\n"
        "VERSION:3.0\r\n"
        f"FN:{nombre}\r\n"
        f"ORG:ASIC - {dep}\r\n"
        f"TITLE:{cargo}\r\n"
        f"TEL;TYPE=CELL,VOICE:{tel}\r\n"
        "END:VCARD\r\n"
    )
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", nombre).strip("_") or "Contacto"
    resp = HttpResponse(vcard, content_type="text/vcard; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{slug}_ASIC.vcf"'
    return resp
