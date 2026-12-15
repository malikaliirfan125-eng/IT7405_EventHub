from django import template

from ..utils import format_bhd

register = template.Library()


@register.filter
def bhd(fils):
    """12500 -> 'BHD 12.500'."""
    return format_bhd(fils)


@register.filter
def status_badge(status):
    """Map an event/booking status to a Bootstrap contextual colour class."""
    return {
        "DRAFT": "secondary",
        "PUBLISHED": "success",
        "CONFIRMED": "primary",
        "CHECKED_IN": "success",
        "CANCELLED": "danger",
    }.get(status, "light text-dark")
