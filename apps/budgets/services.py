from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from apps.categories.models import Category
from apps.core.money import ZERO, quantize_money
from .models import Budget

def normalize_month(year: int, month: int) -> date:
    return date(year, month, 1)

@transaction.atomic
def upsert_budget(
    *,
    user,
    category: Category,
    year: int,
    month: int,
    planned_amount: Decimal,
    alert_threshold_pct: int = 80,
    notes: str = "",
) -> Budget:
    if category.user_id != user.id:
        raise ValidationError("A categoria selecionada não pertence ao usuário.")
    if category.flow_type != Category.FlowType.EXPENSE:
        raise ValidationError("Orçamentos só podem ser definidos para categorias de Despesa.")
    clean_amount = quantize_money(planned_amount)
    if clean_amount <= ZERO:
        raise ValidationError("O valor planejado do orçamento deve ser maior que zero.")
    budget, _ = Budget.objects.update_or_create(
        user=user,
        category=category,
        reference_month=normalize_month(year, month),
        defaults={
            "planned_amount": clean_amount,
            "alert_threshold_pct": alert_threshold_pct,
            "notes": notes.strip(),
        },
    )
    return budget

@transaction.atomic
def copy_previous_month_budgets(*, user, target_year: int, target_month: int) -> int:
    target_ref = normalize_month(target_year, target_month)
    prev_ref = date(target_year - 1, 12, 1) if target_month == 1 else date(target_year, target_month - 1, 1)
    prev_budgets = Budget.objects.filter(user=user, reference_month=prev_ref, category__is_active=True).select_related("category")
    existing_cat_ids = set(Budget.objects.filter(user=user, reference_month=target_ref).values_list("category_id", flat=True))
    created_count = 0
    for item in prev_budgets:
        if item.category_id not in existing_cat_ids:
            Budget.objects.create(
                user=user,
                category=item.category,
                reference_month=target_ref,
                planned_amount=item.planned_amount,
                alert_threshold_pct=item.alert_threshold_pct,
                notes=item.notes,
            )
            created_count += 1
    return created_count

@transaction.atomic
def delete_budget(*, user, budget: Budget) -> None:
    if budget.user_id != user.id:
        raise ValidationError("Orçamento não encontrado.")
    budget.delete()
