from decimal import Decimal
from django import template
from apps.core.money import ZERO, format_brl, quantize_money

register = template.Library()


@register.filter(name="brl")
def brl_filter(value) -> str:
    if value in (None, ""):
        return format_brl(ZERO)
    return format_brl(value)


@register.filter(name="abs_decimal")
def abs_decimal_filter(value) -> Decimal:
    if value in (None, ""):
        return ZERO
    return abs(quantize_money(value))


@register.simple_tag(takes_context=True)
def active_nav(context, url_prefix: str) -> str:
    request = context.get("request")
    if not request:
        return ""
    if url_prefix == "/" and request.path == "/":
        return "is-active"
    if url_prefix != "/" and request.path.startswith(url_prefix):
        return "is-active"
    return ""
