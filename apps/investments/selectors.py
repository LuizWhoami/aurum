from decimal import Decimal
from django.db.models import Sum
from apps.core.money import ZERO, quantize_money
from .models import InvestmentAsset, InvestmentOperation

def get_portfolio_summary(user) -> dict:
    assets = list(InvestmentAsset.objects.filter(user=user, is_active=True))
    total_invested = sum((a.invested_amount for a in assets), ZERO)
    total_current = sum((a.current_value for a in assets), ZERO)
    total_gain = quantize_money(total_current - total_invested)
    gain_pct = quantize_money((total_gain / total_invested) * Decimal("100")) if total_invested > ZERO else Decimal("0.00")
    div_agg = InvestmentOperation.objects.filter(user=user, op_type=InvestmentOperation.OpType.DIVIDEND).aggregate(total=Sum("total_amount"))
    total_dividends = quantize_money(div_agg["total"] or ZERO)

    class_map = {}
    labels = dict(InvestmentAsset.AssetClass.choices)
    for a in assets:
        class_map[a.asset_class] = quantize_money(class_map.get(a.asset_class, ZERO) + a.current_value)
    allocation = []
    for code, val in sorted(class_map.items(), key=lambda x: x[1], reverse=True):
        pct = int((val / total_current) * 100) if total_current > ZERO else 0
        allocation.append({"code": code, "label": labels.get(code, code), "amount": val, "pct": pct})

    return {
        "assets": assets,
        "total_invested": quantize_money(total_invested),
        "total_current": quantize_money(total_current),
        "total_gain": total_gain,
        "gain_pct": gain_pct,
        "total_dividends": total_dividends,
        "allocation": allocation,
    }
