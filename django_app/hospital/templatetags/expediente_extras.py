

from django import template
from hospital.models import Expediente

register = template.Library()

@register.filter
def get_category_display(value):
    return dict(Expediente.CATEGORIAS_CHOICES).get(value, value)



@register.filter
def attr(obj, attr_name):
    return getattr(obj, attr_name, None)
