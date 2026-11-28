from decimal import Decimal
from django.db.models import Sum
from apps.core.money import ZERO, quantize_money
from apps.credit_cards.selectors import get_total_open_invoices
from apps.debts.selectors import get_debts_summary
from apps.goals.selectors import get_goals_summary
from apps.investments.selectors import get_portfolio_summary
from apps.recurrences.selectors import MONTH_NAMES_PT
from apps.transactions.models import LedgerLine, Transaction
from apps.wallets.selectors import get_consolidated_balance

def _category_breakdown(user, year: int, month: int, tx_type: str) -> tuple[list[dict], Decimal]:
    rows = (
        Transaction.objects.filter(
            user=user, tx_type=tx_type, status=Transaction.Status.SETTLED,
            competence_date__year=year, competence_date__month=month,
        )
        .values("category__name", "category__parent__name", "category__color")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    items = []
    grand_total = ZERO
    for r in rows:
        val = quantize_money(r["total"] or ZERO)
        grand_total = quantize_money(grand_total + val)
        parent = r["category__parent__name"]
        name = r["category__name"] or "Sem Categoria"
        label = f"{parent} › {name}" if parent else name
        items.append({"label": label, "color": r["category__color"] or "#D4AF37", "amount": val})
    for it in items:
        it["pct"] = int((it["amount"] / grand_total) * 100) if grand_total > ZERO else 0
    return items, grand_total

def get_analytical_report(user, year: int, month: int) -> dict:
    income_items, total_income = _category_breakdown(user, year, month, Transaction.TxType.INCOME)
    expense_items, total_expense = _category_breakdown(user, year, month, Transaction.TxType.EXPENSE)
    net_result = quantize_money(total_income - total_expense)
    savings_rate = quantize_money((net_result / total_income) * Decimal("100")) if total_income > ZERO else Decimal("0.00")

    history = []
    max_bar = Decimal("1.00")
    for offset in range(5, -1, -1):
        total_m = year * 12 + (month - 1) - offset
        hy, hm = total_m // 12, total_m % 12 + 1
        agg = Transaction.objects.filter(
            user=user, status=Transaction.Status.SETTLED,
            tx_type__in=[Transaction.TxType.INCOME, Transaction.TxType.EXPENSE],
            competence_date__year=hy, competence_date__month=hm,
        ).values("tx_type").annotate(total=Sum("amount"))
        inc, exp = ZERO, ZERO
        for row in agg:
            if row["tx_type"] == Transaction.TxType.INCOME:
                inc = quantize_money(row["total"] or ZERO)
            elif row["tx_type"] == Transaction.TxType.EXPENSE:
                exp = quantize_money(row["total"] or ZERO)
        max_bar = max(max_bar, inc, exp)
        history.append({"label": f"{MONTH_NAMES_PT[hm]}/{str(hy)[2:]}", "income": inc, "expense": exp, "net": quantize_money(inc - exp)})
    for h in history:
        h["inc_pct"] = int((h["income"] / max_bar) * 100)
        h["exp_pct"] = int((h["expense"] / max_bar) * 100)

    cash = get_consolidated_balance(user)
    inv = get_portfolio_summary(user)["total_current"]
    goals = get_goals_summary(user)["total_saved"]
    invoices = get_total_open_invoices(user)
    debts = get_debts_summary(user)["total_balance"]
    total_assets = quantize_money(cash + inv + goals)
    total_liabilities = quantize_money(invoices + debts)
    net_worth = quantize_money(total_assets - total_liabilities)

    ledger_agg = LedgerLine.objects.filter(entry__user=user).aggregate(debits=Sum("debit"), credits=Sum("credit"))
    total_debits = quantize_money(ledger_agg["debits"] or ZERO)
    total_credits = quantize_money(ledger_agg["credits"] or ZERO)

    return {
        "income_items": income_items, "total_income": total_income,
        "expense_items": expense_items, "total_expense": total_expense,
        "net_result": net_result, "savings_rate": savings_rate, "history": history,
        "cash": cash, "investments": inv, "goals": goals, "invoices": invoices, "debts": debts,
        "total_assets": total_assets, "total_liabilities": total_liabilities, "net_worth": net_worth,
        "total_debits": total_debits, "total_credits": total_credits,
        "ledger_balanced": total_debits == total_credits,
    }
