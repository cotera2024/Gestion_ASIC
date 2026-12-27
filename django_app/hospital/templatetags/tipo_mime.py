

import mimetypes
from django import template

register = template.Library()

@register.filter
def tipo_mime(instance, filename):
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type or ''
