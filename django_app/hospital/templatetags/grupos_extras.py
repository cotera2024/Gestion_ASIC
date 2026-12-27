from django import template

from hospital.nucleo.grupos import nombres_de_grupos

register = template.Library()

@register.filter(name='has_group')
def has_group(user, group_name):
    if not user or not hasattr(user, 'is_authenticated') or not user.is_authenticated:
        return False
    if not hasattr(user, 'groups'):
        return False
    return group_name in nombres_de_grupos(user)
