from django import template
import re

register = template.Library()

@register.filter
def sin_parentesis(value):
    try:
        return re.sub(r'\s*\(.*?\)', '', str(value))
    except Exception:
        return ''
