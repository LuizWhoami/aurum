from django.db.models import Sum
from apps.core.money import ZERO, quantize_money
from .models import FinancialGoal

def get_goals_summary(user) -> dict:
    goals = list(FinancialGoal.objects.filter(user=user).select_related("linked_wallet"))
    agg = FinancialGoal.objects.filter(user=user).aggregate(total_target=Sum("target_amount"), total_saved=Sum("current_amount"))
    total_target = quantize_money(agg["total_target"] or ZERO)
    total_saved = quantize_money(agg["total_saved"] or ZERO)
    active_count = sum(1 for g in goals if g.status == FinancialGoal.Status.ACTIVE)
    completed_count = sum(1 for g in goals if g.status == FinancialGoal.Status.COMPLETED)
    overall_pct = int((total_saved / total_target) * 100) if total_target > ZERO else 0
    return {
        "goals": goals,
        "total_target": total_target,
        "total_saved": total_saved,
        "active_count": active_count,
        "completed_count": completed_count,
        "overall_pct": min(overall_pct, 100),
    }
