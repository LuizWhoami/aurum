from django.db.models import Sum
from apps.core.money import ZERO, quantize_money
from .models import Debt, DebtPayment

def get_debts_summary(user) -> dict:
    debts = list(Debt.objects.filter(user=user))
    active_agg = Debt.objects.filter(user=user, status=Debt.Status.ACTIVE).aggregate(total_balance=Sum("current_balance"), total_original=Sum("original_amount"))
    interest_agg = DebtPayment.objects.filter(user=user).aggregate(total_interest=Sum("interest_paid"))
    return {
        "debts": debts,
        "total_balance": quantize_money(active_agg["total_balance"] or ZERO),
        "total_original": quantize_money(active_agg["total_original"] or ZERO),
        "total_interest_paid": quantize_money(interest_agg["total_interest"] or ZERO),
        "active_count": sum(1 for d in debts if d.status == Debt.Status.ACTIVE),
        "paid_off_count": sum(1 for d in debts if d.status == Debt.Status.PAID_OFF),
    }
