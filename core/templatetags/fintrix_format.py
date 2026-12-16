from decimal import Decimal
from django import template

register = template.Library()

@register.filter
def money_paisa(value, currency="PKR"):
    try:
        amount = Decimal(value) / Decimal("100")
        return f"{currency} {amount:,.2f}"
    except (TypeError, ValueError, ArithmeticError):
        return f"{currency} 0.00"
