import calendar
from datetime import date
from django.db.models import Sum
from django.utils import timezone
from apps.core.money import ZERO, quantize_money
from apps.credit_cards.selectors import get_total_open_invoices
from apps.debts.selectors import get_debts_summary
from apps.goals.selectors import get_goals_summary
from apps.investments.selectors import get_portfolio_summary
from apps.transactions.models import Transaction
from apps.wallets.selectors import get_consolidated_balance
from .models import RecurrenceOccurrence, RecurringRule
from .services import advance_date

MONTH_NAMES_PT = ["", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

def get_recurrences_summary(user) -> dict:
    rules = list(RecurringRule.objects.filter(user=user).select_related("wallet", "category"))
    today = timezone.localdate()
    due_count = sum(1 for r in rules if r.is_active and r.next_due_date <= today)
    monthly_income = sum((r.amount for r in rules if r.is_active and r.tx_type == RecurringRule.FlowType.INCOME and r.frequency == RecurringRule.Frequency.MONTHLY), ZERO)
    monthly_expense = sum((r.amount for r in rules if r.is_active and r.tx_type == RecurringRule.FlowType.EXPENSE and r.frequency == RecurringRule.Frequency.MONTHLY), ZERO)
    return {
        "rules": rules,
        "due_count": due_count,
        "monthly_income": quantize_money(monthly_income),
        "monthly_expense": quantize_money(monthly_expense),
        "monthly_net": quantize_money(monthly_income - monthly_expense),
    }

def get_financial_forecast(user, months: int = 6) -> dict:
    today = timezone.localdate()
    starting_cash = get_consolidated_balance(user)
    portfolio = get_portfolio_summary(user)
    goals = get_goals_summary(user)
    debts = get_debts_summary(user)
    open_invoices = get_total_open_invoices(user)
    net_worth = quantize_money(starting_cash + portfolio["total_current"] + goals["total_saved"] - open_invoices - debts["total_balance"])

    buckets = []
    for offset in range(months):
        y = today.year + (today.month - 1 + offset) // 12
        m = (today.month - 1 + offset) % 12 + 1
        m_start = date(y, m, 1)
        m_end = date(y, m, calendar.monthrange(y, m)[1])
        buckets.append({
            "year": y, "month": m, "label": f"{MONTH_NAMES_PT[m]}/{y}",
            "start": m_start, "end": m_end, "income": ZERO, "expense": ZERO,
        })

    horizon_end = buckets[-1]["end"]
    pending_rows = Transaction.objects.filter(
        user=user, status=Transaction.Status.PENDING, competence_date__range=(buckets[0]["start"], horizon_end)
    ).values("tx_type", "competence_date__year", "competence_date__month").annotate(total=Sum("amount"))

    bucket_index = {(b["year"], b["month"]): b for b in buckets}
    for row in pending_rows:
        b = bucket_index.get((row["competence_date__year"], row["competence_date__month"]))
        if not b:
            continue
        val = quantize_money(row["total"] or ZERO)
        if row["tx_type"] == Transaction.TxType.INCOME:
            b["income"] = quantize_money(b["income"] + val)
        elif row["tx_type"] == Transaction.TxType.EXPENSE:
            b["expense"] = quantize_money(b["expense"] + val)

    existing_occ = set(RecurrenceOccurrence.objects.filter(user=user).values_list("rule_id", "scheduled_date"))
    for rule in RecurringRule.objects.filter(user=user, is_active=True):
        cursor = rule.next_due_date
        anchor = rule.start_date.day
        while cursor <= horizon_end:
            if rule.end_date and cursor > rule.end_date:
                break
            if (rule.id, cursor) not in existing_occ:
                target = buckets[0] if cursor < buckets[0]["start"] else bucket_index.get((cursor.year, cursor.month))
                if target:
                    if rule.tx_type == RecurringRule.FlowType.INCOME:
                        target["income"] = quantize_money(target["income"] + rule.amount)
                    else:
                        target["expense"] = quantize_money(target["expense"] + rule.amount)
            cursor = advance_date(cursor, rule.frequency, anchor)

    running = starting_cash
    negative_months = 0
    for b in buckets:
        b["net_flow"] = quantize_money(b["income"] - b["expense"])
        running = quantize_money(running + b["net_flow"])
        b["ending_balance"] = running
        b["is_negative"] = running < ZERO
        if b["is_negative"]:
            negative_months += 1

    return {
        "starting_cash": starting_cash,
        "ending_projected_cash": running,
        "net_worth": net_worth,
        "portfolio_total": portfolio["total_current"],
        "goals_total": goals["total_saved"],
        "debts_total": debts["total_balance"],
        "open_invoices": open_invoices,
        "negative_months": negative_months,
        "buckets": buckets,
    }
