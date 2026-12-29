from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def json_listo(texto, identificador):
    return format_html(
        '<script id="{}" type="application/json">{}</script>',
        identificador,
        mark_safe(  # nosec B308 B703 - JSON escapado para script application/json
            str(texto).replace("&", "\\u0026").replace("<", "\\u003C").replace(">", "\\u003E")
        ),
    )
