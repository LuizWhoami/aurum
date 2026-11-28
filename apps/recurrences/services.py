import calendar
from datetime import date, timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.money import ZERO, quantize_money
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction
from .models import RecurrenceOccurrence, RecurringRule

def advance_date(current_date: date, frequency: str, anchor_day: int) -> date:
    if frequency == RecurringRule.Frequency.WEEKLY:
        return current_date + timedelta(days=7)
    if frequency == RecurringRule.Frequency.BIWEEKLY:
        return current_date + timedelta(days=14)
    if frequency == RecurringRule.Frequency.YEARLY:
        target_year = current_date.year + 1
        max_day = calendar.monthrange(target_year, current_date.month)[1]
        return date(target_year, current_date.month, min(anchor_day, max_day))
    year = current_date.year + (1 if current_date.month == 12 else 0)
    month = 1 if current_date.month == 12 else current_date.month + 1
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(anchor_day, max_day))

@transaction.atomic
def create_recurring_rule(*, user, title: str, tx_type: str, amount: Decimal, frequency: str, start_date: date, wallet, category=None, end_date: date | None = None, auto_settle: bool = False, notes: str = "") -> RecurringRule:
    if wallet.user_id != user.id or wallet.is_archived:
        raise ValidationError("Carteira inválida para a regra recorrente.")
    if category and category.user_id != user.id:
        raise ValidationError("Categoria inválida.")
    clean_amount = quantize_money(amount)
    if clean_amount <= ZERO:
        raise ValidationError("O valor da recorrência deve ser maior que zero.")
    if end_date and end_date < start_date:
        raise ValidationError("A data final não pode ser anterior à data de início.")
    return RecurringRule.objects.create(
        user=user, title=title.strip(), tx_type=tx_type, amount=clean_amount, frequency=frequency,
        start_date=start_date, end_date=end_date, next_due_date=start_date, wallet=wallet,
        category=category, auto_settle=auto_settle, is_active=True, notes=notes.strip(),
    )

@transaction.atomic
def generate_due_recurrences(*, user, up_to_date: date | None = None) -> int:
    horizon = up_to_date or timezone.localdate()
    rules = list(RecurringRule.objects.select_for_update().filter(user=user, is_active=True, next_due_date__lte=horizon).select_related("wallet", "category"))
    created_count = 0
    for rule in rules:
        anchor_day = rule.start_date.day
        cursor = rule.next_due_date
        while cursor <= horizon:
            if rule.end_date and cursor > rule.end_date:
                rule.is_active = False
                break
            already = RecurrenceOccurrence.objects.filter(rule=rule, scheduled_date=cursor).exists()
            if not already:
                tx_status = Transaction.Status.SETTLED if rule.auto_settle else Transaction.Status.PENDING
                tx = create_transaction(
                    user=user, tx_type=rule.tx_type, status=tx_status, amount=rule.amount,
                    description=f"{rule.title} (Recorrente)"[:200], competence_date=cursor,
                    due_date=cursor, settlement_date=cursor if rule.auto_settle else None,
                    wallet=rule.wallet, category=rule.category, notes=rule.notes,
                )
                RecurrenceOccurrence.objects.create(user=user, rule=rule, scheduled_date=cursor, transaction=tx)
                created_count += 1
            cursor = advance_date(cursor, rule.frequency, anchor_day)
            if rule.end_date and cursor > rule.end_date:
                rule.is_active = False
                break
        rule.next_due_date = cursor
        rule.save(update_fields=["next_due_date", "is_active", "updated_at"])
    return created_count
