from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.categories.models import Category
from apps.core.money import ZERO, quantize_money
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction
from apps.wallets.models import Wallet
from .models import Debt, DebtPayment

def _get_or_create_debt_expense_category(user) -> Category:
    cat = Category.objects.filter(user=user, flow_type=Category.FlowType.EXPENSE, name__iexact="Empréstimos e Dívidas").first()
    if cat:
        return cat
    return Category.objects.create(user=user, name="Empréstimos e Dívidas", flow_type=Category.FlowType.EXPENSE, color="#EF4444")

@transaction.atomic
def create_debt(*, user, name: str, creditor: str = "", debt_type: str = Debt.DebtType.LOAN, original_amount: Decimal, current_balance: Decimal | None = None, interest_rate_monthly: Decimal = Decimal("0.000"), total_installments: int | None = None, paid_installments: int = 0, due_day: int | None = None, start_date: date | None = None, notes: str = "") -> Debt:
    clean_original = quantize_money(original_amount)
    clean_balance = quantize_money(current_balance) if current_balance is not None else clean_original
    if clean_original <= ZERO:
        raise ValidationError("O valor original da dívida deve ser maior que zero.")
    if clean_balance < ZERO:
        raise ValidationError("O saldo devedor não pode ser negativo.")
    status = Debt.Status.PAID_OFF if clean_balance == ZERO else Debt.Status.ACTIVE
    return Debt.objects.create(
        user=user, name=name.strip(), creditor=creditor.strip(), debt_type=debt_type,
        original_amount=clean_original, current_balance=clean_balance,
        interest_rate_monthly=interest_rate_monthly or Decimal("0.000"),
        total_installments=total_installments, paid_installments=paid_installments or 0,
        due_day=due_day, start_date=start_date or timezone.localdate(), status=status, notes=notes.strip(),
    )

@transaction.atomic
def register_debt_payment(*, user, debt: Debt, wallet: Wallet, principal_paid: Decimal, interest_paid: Decimal = ZERO, payment_date: date | None = None, category: Category | None = None, installment_paid: bool = True, notes: str = "") -> DebtPayment:
    locked_debt = Debt.objects.select_for_update().get(pk=debt.pk, user=user)
    if wallet.user_id != user.id or wallet.is_archived:
        raise ValidationError("Carteira inválida para pagamento.")
    clean_principal = quantize_money(principal_paid)
    clean_interest = quantize_money(interest_paid or ZERO)
    total_paid = quantize_money(clean_principal + clean_interest)
    if total_paid <= ZERO:
        raise ValidationError("O valor total pago deve ser maior que zero.")
    if clean_principal < ZERO or clean_interest < ZERO:
        raise ValidationError("Os valores de principal e juros não podem ser negativos.")
    if clean_principal > locked_debt.current_balance:
        raise ValidationError(f"A amortização excede o saldo devedor atual (R$ {locked_debt.current_balance:.2f}).")
    effective_date = payment_date or timezone.localdate()
    expense_category = category or _get_or_create_debt_expense_category(user)
    tx = create_transaction(
        user=user, tx_type=Transaction.TxType.EXPENSE, status=Transaction.Status.SETTLED, amount=total_paid,
        description=f"Pagamento Dívida: {locked_debt.name}"[:200], competence_date=effective_date,
        due_date=effective_date, settlement_date=effective_date, wallet=wallet, category=expense_category,
        notes=f"Principal: R$ {clean_principal:.2f} | Juros: R$ {clean_interest:.2f}. {notes}".strip(),
    )
    payment = DebtPayment.objects.create(
        user=user, debt=locked_debt, wallet=wallet, transaction=tx, payment_date=effective_date,
        principal_paid=clean_principal, interest_paid=clean_interest, total_paid=total_paid,
        installment_paid=installment_paid, notes=notes.strip(),
    )
    locked_debt.current_balance = quantize_money(locked_debt.current_balance - clean_principal)
    if installment_paid:
        locked_debt.paid_installments += 1
    if locked_debt.current_balance == ZERO:
        locked_debt.status = Debt.Status.PAID_OFF
    locked_debt.save(update_fields=["current_balance", "paid_installments", "status", "updated_at"])
    return payment
