import uuid
from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.money import ZERO, quantize_money
from apps.wallets.models import Wallet
from .models import LedgerAccount, LedgerEntry, LedgerLine, Transaction

def _generate_ref_code() -> str:
    return f"AUR-{uuid.uuid4().hex[:12].upper()}"

def get_or_create_system_ledger_account(user, account_class: str, name: str) -> LedgerAccount:
    account, _ = LedgerAccount.objects.get_or_create(
        user=user, account_class=account_class, is_system=True, wallet=None, credit_card=None, defaults={"name": name}
    )
    return account

def ensure_wallet_ledger_account(wallet: Wallet) -> LedgerAccount:
    account, _ = LedgerAccount.objects.get_or_create(
        user=wallet.user,
        wallet=wallet,
        defaults={"name": f"Carteira: {wallet.name}", "account_class": LedgerAccount.AccountClass.ASSET, "is_system": False},
    )
    return account

@transaction.atomic
def register_wallet_opening_balance(*, wallet: Wallet, opening_balance: Decimal) -> LedgerEntry | None:
    amount = quantize_money(opening_balance)
    wallet_ledger = ensure_wallet_ledger_account(wallet)
    if amount == ZERO:
        return None
    equity_ledger = get_or_create_system_ledger_account(user=wallet.user, account_class=LedgerAccount.AccountClass.EQUITY, name="Patrimônio Líquido de Abertura")
    entry = LedgerEntry.objects.create(user=wallet.user, reference_code=_generate_ref_code(), entry_date=timezone.localdate(), description=f"Saldo inicial — {wallet.name}")
    if amount > ZERO:
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=equity_ledger, debit=ZERO, credit=amount),
        ])
    else:
        abs_amount = abs(amount)
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=equity_ledger, debit=abs_amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=ZERO, credit=abs_amount),
        ])
    return entry

def _lock_wallets_for_transaction(tx: Transaction) -> tuple[Wallet | None, Wallet | None]:
    wallet_ids = sorted({wid for wid in (tx.wallet_id, tx.destination_wallet_id) if wid is not None})
    locked = {w.id: w for w in Wallet.objects.select_for_update().filter(id__in=wallet_ids, user=tx.user)}
    return locked.get(tx.wallet_id), locked.get(tx.destination_wallet_id)

def _post_settled_transaction_to_ledger(tx: Transaction) -> LedgerEntry:
    wallet, dest_wallet = _lock_wallets_for_transaction(tx)
    amount = quantize_money(tx.amount)
    entry_date = tx.settlement_date or tx.competence_date
    entry = LedgerEntry.objects.create(user=tx.user, reference_code=_generate_ref_code(), entry_date=entry_date, description=tx.description, source_transaction=tx, is_reversal=False)
    if tx.tx_type == Transaction.TxType.INCOME:
        wallet_ledger = ensure_wallet_ledger_account(wallet)
        revenue_ledger = get_or_create_system_ledger_account(user=tx.user, account_class=LedgerAccount.AccountClass.REVENUE, name="Receitas Operacionais")
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=revenue_ledger, debit=ZERO, credit=amount),
        ])
        wallet.current_balance = quantize_money(wallet.current_balance + amount)
        wallet.save(update_fields=["current_balance", "updated_at"])
    elif tx.tx_type == Transaction.TxType.EXPENSE:
        wallet_ledger = ensure_wallet_ledger_account(wallet)
        expense_ledger = get_or_create_system_ledger_account(user=tx.user, account_class=LedgerAccount.AccountClass.EXPENSE, name="Despesas Operacionais")
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=expense_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=ZERO, credit=amount),
        ])
        wallet.current_balance = quantize_money(wallet.current_balance - amount)
        wallet.save(update_fields=["current_balance", "updated_at"])
    elif tx.tx_type == Transaction.TxType.TRANSFER:
        origin_ledger = ensure_wallet_ledger_account(wallet)
        dest_ledger = ensure_wallet_ledger_account(dest_wallet)
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=dest_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=origin_ledger, debit=ZERO, credit=amount),
        ])
        wallet.current_balance = quantize_money(wallet.current_balance - amount)
        dest_wallet.current_balance = quantize_money(dest_wallet.current_balance + amount)
        wallet.save(update_fields=["current_balance", "updated_at"])
        dest_wallet.save(update_fields=["current_balance", "updated_at"])
    else:
        raise ValidationError(f"Tipo de transação não suportado: {tx.tx_type}")
    return entry

@transaction.atomic
def create_transaction(*, user, tx_type: str, status: str, amount: Decimal, description: str, competence_date: date, due_date: date, settlement_date: date | None = None, wallet: Wallet | None = None, destination_wallet: Wallet | None = None, category=None, notes: str = "", idempotency_key: uuid.UUID | None = None, import_hash: str = "") -> Transaction:
    if idempotency_key:
        existing = Transaction.objects.filter(user=user, idempotency_key=idempotency_key).first()
        if existing:
            return existing
    if wallet and wallet.user_id != user.id:
        raise ValidationError("A carteira selecionada não pertence ao usuário.")
    if destination_wallet and destination_wallet.user_id != user.id:
        raise ValidationError("A carteira de destino não pertence ao usuário.")
    if category and category.user_id != user.id:
        raise ValidationError("A categoria selecionada não pertence ao usuário.")
    clean_amount = quantize_money(amount)
    effective_settlement = settlement_date or competence_date if status == Transaction.Status.SETTLED else None
    tx = Transaction(
        user=user, tx_type=tx_type, status=status, amount=clean_amount, description=description.strip(),
        competence_date=competence_date, due_date=due_date, settlement_date=effective_settlement,
        wallet=wallet, destination_wallet=destination_wallet if tx_type == Transaction.TxType.TRANSFER else None,
        category=None if tx_type == Transaction.TxType.TRANSFER else category,
        notes=notes.strip(), idempotency_key=idempotency_key or uuid.uuid4(), import_hash=import_hash,
    )
    tx.full_clean()
    tx.save()
    if tx.status == Transaction.Status.SETTLED:
        _post_settled_transaction_to_ledger(tx)
    return tx

@transaction.atomic
def settle_pending_transaction(*, tx: Transaction, settlement_date: date | None = None) -> Transaction:
    locked_tx = Transaction.objects.select_for_update().get(pk=tx.pk, user=tx.user)
    if locked_tx.status != Transaction.Status.PENDING:
        raise ValidationError("Apenas transações pendentes podem ser efetivadas.")
    locked_tx.status = Transaction.Status.SETTLED
    locked_tx.settlement_date = settlement_date or timezone.localdate()
    locked_tx.save(update_fields=["status", "settlement_date", "updated_at"])
    _post_settled_transaction_to_ledger(locked_tx)
    return locked_tx

@transaction.atomic
def reverse_settled_transaction(*, tx: Transaction, reversal_date: date | None = None) -> Transaction:
    from apps.credit_cards.models import CreditCardStatement
    from apps.credit_cards.services import sync_statement_status
    locked_tx = Transaction.objects.select_for_update().select_related("ledger_entry").get(pk=tx.pk, user=tx.user)
    if not locked_tx.can_reverse:
        raise ValidationError("Esta transação não pode ser estornada.")
    effective_date = reversal_date or timezone.localdate()
    wallet, dest_wallet = _lock_wallets_for_transaction(locked_tx)
    amount = quantize_money(locked_tx.amount)
    locked_tx.status = Transaction.Status.REVERSED
    locked_tx.save(update_fields=["status", "updated_at"])
    reversal_tx = Transaction.objects.create(
        user=locked_tx.user, tx_type=Transaction.TxType.REVERSAL, status=Transaction.Status.SETTLED, amount=amount,
        competence_date=effective_date, due_date=effective_date, settlement_date=effective_date,
        wallet=locked_tx.wallet, destination_wallet=locked_tx.destination_wallet, credit_card=locked_tx.credit_card,
        statement=locked_tx.statement, category=locked_tx.category, reversed_transaction=locked_tx,
        description=f"Estorno: {locked_tx.description}"[:200], notes=f"Estorno referente ao lançamento {locked_tx.id}",
    )
    reversal_entry = LedgerEntry.objects.create(user=locked_tx.user, reference_code=_generate_ref_code(), entry_date=effective_date, description=reversal_tx.description, source_transaction=reversal_tx, is_reversal=True)
    LedgerLine.objects.bulk_create([
        LedgerLine(entry=reversal_entry, ledger_account=line.ledger_account, debit=line.credit, credit=line.debit)
        for line in locked_tx.ledger_entry.lines.all()
    ])
    if locked_tx.credit_card_id and locked_tx.statement_id:
        stmt = CreditCardStatement.objects.select_for_update().get(pk=locked_tx.statement_id)
        stmt.total_amount = max(ZERO, quantize_money(stmt.total_amount - amount))
        sync_statement_status(stmt)
        stmt.save(update_fields=["total_amount", "status", "updated_at"])
    elif locked_tx.tx_type == Transaction.TxType.INCOME:
        wallet.current_balance = quantize_money(wallet.current_balance - amount)
        wallet.save(update_fields=["current_balance", "updated_at"])
    elif locked_tx.tx_type == Transaction.TxType.EXPENSE:
        wallet.current_balance = quantize_money(wallet.current_balance + amount)
        wallet.save(update_fields=["current_balance", "updated_at"])
    elif locked_tx.tx_type == Transaction.TxType.TRANSFER:
        wallet.current_balance = quantize_money(wallet.current_balance + amount)
        dest_wallet.current_balance = quantize_money(dest_wallet.current_balance - amount)
        wallet.save(update_fields=["current_balance", "updated_at"])
        dest_wallet.save(update_fields=["current_balance", "updated_at"])
    return reversal_tx

def _undo_effect_and_remove_single_tx(locked_tx: Transaction) -> None:
    from apps.credit_cards.models import CreditCardStatement, InstallmentPlan
    from apps.credit_cards.services import sync_statement_status
    from apps.debts.models import Debt, DebtPayment

    debt_payment = DebtPayment.objects.select_for_update().filter(transaction=locked_tx).first()
    if debt_payment:
        debt = Debt.objects.select_for_update().get(pk=debt_payment.debt_id)
        debt.current_balance = quantize_money(debt.current_balance + debt_payment.principal_paid)
        if debt_payment.installment_paid and debt.paid_installments > 0:
            debt.paid_installments -= 1
        if debt.current_balance > ZERO and debt.status == Debt.Status.PAID_OFF:
            debt.status = Debt.Status.ACTIVE
        debt.save(update_fields=["current_balance", "paid_installments", "status", "updated_at"])
        debt_payment.delete()

    wallet, dest_wallet = _lock_wallets_for_transaction(locked_tx)
    amount = quantize_money(locked_tx.amount)
    if locked_tx.tx_type == Transaction.TxType.REVERSAL and locked_tx.reversed_transaction_id:
        orig = Transaction.objects.select_for_update().get(pk=locked_tx.reversed_transaction_id)
        if orig.credit_card_id and orig.statement_id:
            stmt = CreditCardStatement.objects.select_for_update().get(pk=orig.statement_id)
            stmt.total_amount = quantize_money(stmt.total_amount + amount)
            sync_statement_status(stmt)
            stmt.save(update_fields=["total_amount", "status", "updated_at"])
        elif orig.tx_type == Transaction.TxType.INCOME and wallet:
            wallet.current_balance = quantize_money(wallet.current_balance + amount)
            wallet.save(update_fields=["current_balance", "updated_at"])
        elif orig.tx_type == Transaction.TxType.EXPENSE and wallet:
            wallet.current_balance = quantize_money(wallet.current_balance - amount)
            wallet.save(update_fields=["current_balance", "updated_at"])
        elif orig.tx_type == Transaction.TxType.TRANSFER and wallet and dest_wallet:
            wallet.current_balance = quantize_money(wallet.current_balance - amount)
            dest_wallet.current_balance = quantize_money(dest_wallet.current_balance + amount)
            wallet.save(update_fields=["current_balance", "updated_at"])
            dest_wallet.save(update_fields=["current_balance", "updated_at"])
        orig.status = Transaction.Status.SETTLED
        orig.save(update_fields=["status", "updated_at"])
    elif locked_tx.status == Transaction.Status.SETTLED:
        if locked_tx.tx_type == Transaction.TxType.CARD_PAYMENT:
            if wallet:
                wallet.current_balance = quantize_money(wallet.current_balance + amount)
                wallet.save(update_fields=["current_balance", "updated_at"])
            if locked_tx.statement_id:
                stmt = CreditCardStatement.objects.select_for_update().get(pk=locked_tx.statement_id)
                stmt.paid_amount = max(ZERO, quantize_money(stmt.paid_amount - amount))
                sync_statement_status(stmt)
                stmt.save(update_fields=["paid_amount", "status", "updated_at"])
        elif locked_tx.credit_card_id and locked_tx.statement_id:
            stmt = CreditCardStatement.objects.select_for_update().get(pk=locked_tx.statement_id)
            stmt.total_amount = max(ZERO, quantize_money(stmt.total_amount - amount))
            sync_statement_status(stmt)
            stmt.save(update_fields=["total_amount", "status", "updated_at"])
        elif locked_tx.tx_type == Transaction.TxType.INCOME and wallet:
            wallet.current_balance = quantize_money(wallet.current_balance - amount)
            wallet.save(update_fields=["current_balance", "updated_at"])
        elif locked_tx.tx_type == Transaction.TxType.EXPENSE and wallet:
            wallet.current_balance = quantize_money(wallet.current_balance + amount)
            wallet.save(update_fields=["current_balance", "updated_at"])
        elif locked_tx.tx_type == Transaction.TxType.TRANSFER and wallet and dest_wallet:
            wallet.current_balance = quantize_money(wallet.current_balance + amount)
            dest_wallet.current_balance = quantize_money(dest_wallet.current_balance - amount)
            wallet.save(update_fields=["current_balance", "updated_at"])
            dest_wallet.save(update_fields=["current_balance", "updated_at"])
    LedgerEntry.objects.filter(source_transaction=locked_tx).delete()
    plan_id = locked_tx.installment_plan_id
    locked_tx.delete()
    if plan_id and not Transaction.objects.filter(installment_plan_id=plan_id).exists():
        InstallmentPlan.objects.filter(pk=plan_id).delete()

@transaction.atomic
def delete_transaction(*, user, tx: Transaction, delete_all_installments: bool = False) -> int:
    locked_tx = Transaction.objects.select_for_update().filter(pk=tx.pk, user=user).first()
    if not locked_tx:
        raise ValidationError("Lançamento não encontrado.")
    if delete_all_installments and locked_tx.installment_plan_id:
        siblings = list(Transaction.objects.select_for_update().filter(user=user, installment_plan_id=locked_tx.installment_plan_id).order_by("-installment_number", "-created_at"))
        count = 0
        for item in siblings:
            if hasattr(item, "reversal_transaction"):
                rev = Transaction.objects.select_for_update().get(pk=item.reversal_transaction.pk)
                _undo_effect_and_remove_single_tx(rev)
                item = Transaction.objects.select_for_update().get(pk=item.pk)
            _undo_effect_and_remove_single_tx(item)
            count += 1
        return count
    if hasattr(locked_tx, "reversal_transaction"):
        rev = Transaction.objects.select_for_update().get(pk=locked_tx.reversal_transaction.pk)
        _undo_effect_and_remove_single_tx(rev)
        locked_tx = Transaction.objects.select_for_update().get(pk=locked_tx.pk)
    _undo_effect_and_remove_single_tx(locked_tx)
    return 1
