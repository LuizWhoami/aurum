from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.money import ZERO, quantize_money
from apps.transactions.models import LedgerAccount, LedgerEntry, LedgerLine
from apps.transactions.services import _generate_ref_code, ensure_wallet_ledger_account, get_or_create_system_ledger_account
from apps.wallets.models import Wallet
from .models import FinancialGoal, GoalContribution

@transaction.atomic
def create_goal(*, user, name: str, purpose: str, target_amount: Decimal, initial_amount: Decimal = ZERO, target_date: date | None = None, linked_wallet: Wallet | None = None, color: str = "#10B981", notes: str = "") -> FinancialGoal:
    if linked_wallet and linked_wallet.user_id != user.id:
        raise ValidationError("A carteira selecionada não pertence ao usuário.")
    clean_target = quantize_money(target_amount)
    clean_initial = quantize_money(initial_amount or ZERO)
    if clean_target <= ZERO:
        raise ValidationError("O valor alvo da meta deve ser maior que zero.")
    if clean_initial < ZERO:
        raise ValidationError("O saldo inicial da meta não pode ser negativo.")
    status = FinancialGoal.Status.COMPLETED if clean_initial >= clean_target else FinancialGoal.Status.ACTIVE
    goal = FinancialGoal.objects.create(
        user=user, name=name.strip(), purpose=purpose, target_amount=clean_target,
        current_amount=clean_initial, target_date=target_date, linked_wallet=linked_wallet,
        status=status, color=color or "#10B981", notes=notes.strip(),
    )
    if clean_initial > ZERO:
        GoalContribution.objects.create(
            user=user, goal=goal, movement_type=GoalContribution.MovementType.DEPOSIT,
            amount=clean_initial, movement_date=timezone.localdate(), notes="Saldo inicial da meta",
        )
    return goal

@transaction.atomic
def register_goal_movement(*, user, goal: FinancialGoal, movement_type: str, amount: Decimal, movement_date: date | None = None, wallet: Wallet | None = None, notes: str = "") -> GoalContribution:
    locked_goal = FinancialGoal.objects.select_for_update().get(pk=goal.pk, user=user)
    clean_amount = quantize_money(amount)
    if clean_amount <= ZERO:
        raise ValidationError("O valor da movimentação deve ser maior que zero.")
    if movement_type == GoalContribution.MovementType.WITHDRAWAL and clean_amount > locked_goal.current_amount:
        raise ValidationError("O valor do resgate excede o saldo acumulado na meta.")
    locked_wallet = None
    if wallet is not None:
        if wallet.user_id != user.id or wallet.is_archived:
            raise ValidationError("Carteira inválida para esta operação.")
        locked_wallet = Wallet.objects.select_for_update().get(pk=wallet.pk, user=user)
    effective_date = movement_date or timezone.localdate()
    contribution = GoalContribution.objects.create(
        user=user, goal=locked_goal, movement_type=movement_type, amount=clean_amount,
        movement_date=effective_date, wallet=locked_wallet, notes=notes.strip(),
    )
    if movement_type == GoalContribution.MovementType.DEPOSIT:
        locked_goal.current_amount = quantize_money(locked_goal.current_amount + clean_amount)
    else:
        locked_goal.current_amount = quantize_money(locked_goal.current_amount - clean_amount)
    if locked_goal.current_amount >= locked_goal.target_amount:
        locked_goal.status = FinancialGoal.Status.COMPLETED
    elif locked_goal.status == FinancialGoal.Status.COMPLETED:
        locked_goal.status = FinancialGoal.Status.ACTIVE
    locked_goal.save(update_fields=["current_amount", "status", "updated_at"])
    if locked_wallet is not None:
        wallet_ledger = ensure_wallet_ledger_account(locked_wallet)
        goal_reserve_ledger = get_or_create_system_ledger_account(user=user, account_class=LedgerAccount.AccountClass.ASSET, name="Reservas em Metas Financeiras")
        entry = LedgerEntry.objects.create(user=user, reference_code=_generate_ref_code(), entry_date=effective_date, description=f"{contribution.get_movement_type_display()} Meta: {locked_goal.name}")
        if movement_type == GoalContribution.MovementType.DEPOSIT:
            LedgerLine.objects.bulk_create([
                LedgerLine(entry=entry, ledger_account=goal_reserve_ledger, debit=clean_amount, credit=ZERO),
                LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=ZERO, credit=clean_amount),
            ])
            locked_wallet.current_balance = quantize_money(locked_wallet.current_balance - clean_amount)
        else:
            LedgerLine.objects.bulk_create([
                LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=clean_amount, credit=ZERO),
                LedgerLine(entry=entry, ledger_account=goal_reserve_ledger, debit=ZERO, credit=clean_amount),
            ])
            locked_wallet.current_balance = quantize_money(locked_wallet.current_balance + clean_amount)
        locked_wallet.save(update_fields=["current_balance", "updated_at"])
    return contribution
