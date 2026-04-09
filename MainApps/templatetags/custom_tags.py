from django import template

register = template.Library()

@register.filter(name='format_employment')
def format_employment(value):
    if value:
        return value.replace('_', ' ').title()
    return ''