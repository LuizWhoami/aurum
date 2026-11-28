from decimal import Decimal
from django.db.models import F, QuerySet, Sum
from apps.core.money import ZERO, quantize_money
from .models import CreditCard, CreditCardStatement


def get_card_used_limit(card: CreditCard) -> Decimal:
    """Calcula o limite comprometido (soma do saldo em aberto de todas as faturas do cartão)."""
    agg = CreditCardStatement.objects.filter(
        credit_card=card,
        total_amount__gt=F("paid_amount"),
    ).aggregate(
        total=Sum("total_amount"),
        paid=Sum("paid_amount"),
    )
    total = agg["total"] or ZERO
    paid = agg["paid"] or ZERO
    return max(ZERO, quantize_money(total - paid))


def get_user_cards_with_metrics(user) -> list[dict]:
    cards = CreditCard.objects.filter(user=user).select_related("default_payment_wallet").order_by("-is_active", "name")
    result = []
    for card in cards:
        used = get_card_used_limit(card)
        available = max(ZERO, quantize_money(card.credit_limit - used))
        usage_pct = int((used / card.credit_limit) * 100) if card.credit_limit > ZERO else 0
        open_statement = (
            CreditCardStatement.objects.filter(
                credit_card=card,
                status__in=[
                    CreditCardStatement.Status.OPEN,
                    CreditCardStatement.Status.CLOSED,
                    CreditCardStatement.Status.PARTIALLY_PAID,
                    CreditCardStatement.Status.OVERDUE,
                ],
            )
            .order_by("due_date")
            .first()
        )
        result.append(
            {
                "card": card,
                "used_limit": used,
                "available_limit": available,
                "usage_pct": min(usage_pct, 100),
                "current_statement": open_statement,
            }
        )
    return result


def get_total_open_invoices(user) -> Decimal:
    """Soma total das faturas em aberto de todos os cartões ativos do usuário."""
    agg = CreditCardStatement.objects.filter(
        user=user,
        credit_card__is_active=True,
        total_amount__gt=F("paid_amount"),
    ).aggregate(
        total=Sum("total_amount"),
        paid=Sum("paid_amount"),
    )
    total = agg["total"] or ZERO
    paid = agg["paid"] or ZERO
    return max(ZERO, quantize_money(total - paid))


def get_card_statements(card: CreditCard) -> QuerySet[CreditCardStatement]:
    return CreditCardStatement.objects.filter(credit_card=card).order_by("-reference_month")
