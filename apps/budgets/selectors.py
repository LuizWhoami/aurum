from datetime import date
from django.db.models import Sum
from apps.core.money import ZERO, quantize_money
from apps.transactions.models import Transaction
from .models import Budget

def get_monthly_budget_overview(user, year: int, month: int) -> dict:
    ref_month = date(year, month, 1)
    budgets = list(
        Budget.objects.filter(user=user, reference_month=ref_month)
        .select_related("category", "category__parent")
        .order_by("category__parent__name", "category__name")
    )
    expense_rows = (
        Transaction.objects.filter(
            user=user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            competence_date__year=year,
            competence_date__month=month,
        )
        .values("category_id")
        .annotate(total=Sum("amount"))
    )
    direct_by_cat = {}
    total_month_expenses = ZERO
    for row in expense_rows:
        val = quantize_money(row["total"] or ZERO)
        total_month_expenses = quantize_money(total_month_expenses + val)
        if row["category_id"]:
            direct_by_cat[row["category_id"]] = quantize_money(direct_by_cat.get(row["category_id"], ZERO) + val)

    budgeted_cat_ids = {b.category_id for b in budgets}
    items = []
    total_planned = ZERO
    total_spent_in_budgets = ZERO

    for b in budgets:
        cat = b.category
        if cat.parent_id is None:
            sub_ids = [sub.id for sub in cat.subcategories.all() if sub.id not in budgeted_cat_ids]
            sub_spent = sum((direct_by_cat.get(sid, ZERO) for sid in sub_ids), ZERO)
            spent = quantize_money(direct_by_cat.get(cat.id, ZERO) + sub_spent)
        else:
            spent = quantize_money(direct_by_cat.get(cat.id, ZERO))

        remaining = quantize_money(b.planned_amount - spent)
        raw_pct = int((spent / b.planned_amount) * 100) if b.planned_amount > ZERO else 0
        if spent > b.planned_amount:
            status_code, status_label = "EXCEEDED", "Estourado"
        elif raw_pct >= b.alert_threshold_pct:
            status_code, status_label = "WARNING", "Atenção"
        else:
            status_code, status_label = "OK", "Dentro da Meta"

        total_planned = quantize_money(total_planned + b.planned_amount)
        total_spent_in_budgets = quantize_money(total_spent_in_budgets + spent)
        items.append({
            "budget": b,
            "spent": spent,
            "remaining": remaining,
            "raw_pct": raw_pct,
            "bar_pct": min(raw_pct, 100),
            "status_code": status_code,
            "status_label": status_label,
        })

    unbudgeted_expenses = max(ZERO, quantize_money(total_month_expenses - total_spent_in_budgets))
    total_remaining = quantize_money(total_planned - total_spent_in_budgets)
    overall_pct = int((total_spent_in_budgets / total_planned) * 100) if total_planned > ZERO else 0

    return {
        "items": items,
        "total_planned": total_planned,
        "total_spent": total_spent_in_budgets,
        "total_remaining": total_remaining,
        "overall_pct": min(overall_pct, 100),
        "raw_overall_pct": overall_pct,
        "unbudgeted_expenses": unbudgeted_expenses,
    }
