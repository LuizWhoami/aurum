import uuid
from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.money import ZERO, quantize_money, split_installments
from apps.transactions.models import LedgerAccount, LedgerEntry, LedgerLine, Transaction
from apps.transactions.services import (
    _generate_ref_code,
    ensure_wallet_ledger_account,
    get_or_create_system_ledger_account,
)
from apps.wallets.models import Wallet
from .models import CreditCard, CreditCardStatement, InstallmentPlan


def add_months(base_date: date, months: int) -> date:
    """Avança `months` meses preservando o dia válido (1..28)."""
    month_index = (base_date.month - 1) + months
    year = base_date.year + (month_index // 12)
    month = (month_index % 12) + 1
    day = min(base_date.day, 28)
    return date(year, month, day)


def resolve_statement_cycle(card: CreditCard, purchase_date: date) -> tuple[date, date, date]:
    """
    Determina (reference_month, closing_date, due_date) de uma compra no cartão:
    - Compras antes do dia de fechamento entram na fatura que fecha no mês da compra.
    - Compras no dia ou após o fechamento entram na fatura que fecha no mês seguinte.
    - Se due_day <= closing_day, o vencimento ocorre no mês seguinte ao fechamento.
    """
    if purchase_date.day < card.closing_day:
        closing_date = date(purchase_date.year, purchase_date.month, card.closing_day)
    else:
        next_m = add_months(date(purchase_date.year, purchase_date.month, 1), 1)
        closing_date = date(next_m.year, next_m.month, card.closing_day)

    if card.due_day > card.closing_day:
        due_date = date(closing_date.year, closing_date.month, card.due_day)
    else:
        due_month = add_months(date(closing_date.year, closing_date.month, 1), 1)
        due_date = date(due_month.year, due_month.month, card.due_day)

    reference_month = date(due_date.year, due_date.month, 1)
    return reference_month, closing_date, due_date


def ensure_card_ledger_account(card: CreditCard) -> LedgerAccount:
    account, _ = LedgerAccount.objects.get_or_create(
        user=card.user,
        credit_card=card,
        defaults={
            "name": f"Cartão: {card.name}",
            "account_class": LedgerAccount.AccountClass.LIABILITY,
            "is_system": False,
        },
    )
    return account


def sync_statement_status(statement: CreditCardStatement) -> None:
    """Recalcula o status da fatura com base nos valores acumulados e data atual."""
    today = timezone.localdate()
    if statement.total_amount <= ZERO:
        statement.status = CreditCardStatement.Status.OPEN
    elif statement.paid_amount >= statement.total_amount:
        statement.status = CreditCardStatement.Status.PAID
    elif statement.paid_amount > ZERO:
        statement.status = CreditCardStatement.Status.PARTIALLY_PAID
    elif today > statement.due_date:
        statement.status = CreditCardStatement.Status.OVERDUE
    elif today >= statement.closing_date:
        statement.status = CreditCardStatement.Status.CLOSED
    else:
        statement.status = CreditCardStatement.Status.OPEN


@transaction.atomic
def get_or_create_statement_for_purchase(card: CreditCard, purchase_date: date) -> CreditCardStatement:
    reference_month, closing_date, due_date = resolve_statement_cycle(card, purchase_date)
    statement, created = CreditCardStatement.objects.select_for_update().get_or_create(
        credit_card=card,
        reference_month=reference_month,
        defaults={
            "user": card.user,
            "closing_date": closing_date,
            "due_date": due_date,
            "status": CreditCardStatement.Status.OPEN,
            "total_amount": ZERO,
            "paid_amount": ZERO,
        },
    )
    if created:
        sync_statement_status(statement)
        statement.save(update_fields=["status", "updated_at"])
    return statement


@transaction.atomic
def create_credit_card(
    *,
    user,
    name: str,
    brand: str,
    last_four_digits: str = "",
    credit_limit: Decimal,
    closing_day: int,
    due_day: int,
    default_payment_wallet: Wallet | None = None,
    color: str = "#D4AF37",
) -> CreditCard:
    if default_payment_wallet and default_payment_wallet.user_id != user.id:
        raise ValidationError("A carteira padrão selecionada não pertence ao usuário.")

    card = CreditCard.objects.create(
        user=user,
        name=name.strip(),
        brand=brand,
        last_four_digits=last_four_digits.strip(),
        credit_limit=quantize_money(credit_limit),
        closing_day=closing_day,
        due_day=due_day,
        default_payment_wallet=default_payment_wallet,
        color=color or "#D4AF37",
    )
    ensure_card_ledger_account(card)
    return card


@transaction.atomic
def register_card_purchase(
    *,
    user,
    credit_card: CreditCard,
    category,
    description: str,
    total_amount: Decimal,
    purchase_date: date,
    installments_count: int = 1,
    notes: str = "",
    idempotency_key: uuid.UUID | None = None,
) -> list[Transaction]:
    """
    Registra compra à vista (1x) ou parcelada (Nx) no cartão de crédito:
    - Valida limite disponível;
    - Divide parcelas sem perda de centavos (ajuste na 1ª parcela);
    - Aloca cada parcela na fatura correspondente;
    - Contabiliza Débito em Despesa / Crédito em Passivo do Cartão no Livro-Razão.
    """
    from .selectors import get_card_used_limit

    if idempotency_key:
        existing = list(Transaction.objects.filter(user=user, idempotency_key=idempotency_key))
        if existing:
            return existing

    if credit_card.user_id != user.id or not credit_card.is_active:
        raise ValidationError("Cartão de crédito inválido ou inativo.")
    if category.user_id != user.id or category.flow_type != "EXPENSE":
        raise ValidationError("Selecione uma categoria válida de Despesa.")
    if not (1 <= installments_count <= 48):
        raise ValidationError("O parcelamento deve ser entre 1 e 48 vezes.")

    locked_card = CreditCard.objects.select_for_update().get(pk=credit_card.pk, user=user)
    clean_total = quantize_money(total_amount)
    if clean_total <= ZERO:
        raise ValidationError("O valor da compra deve ser maior que zero.")

    used_limit = get_card_used_limit(locked_card)
    available_limit = quantize_money(locked_card.credit_limit - used_limit)
    if clean_total > available_limit:
        raise ValidationError(
            f"Limite disponível insuficiente no cartão (disponível: R$ {available_limit:.2f})."
        )

    plan = None
    if installments_count > 1:
        plan = InstallmentPlan.objects.create(
            user=user,
            credit_card=locked_card,
            category=category,
            description=description.strip(),
            total_amount=clean_total,
            installments_count=installments_count,
            purchase_date=purchase_date,
        )

    parcel_values = split_installments(clean_total, installments_count)
    card_ledger = ensure_card_ledger_account(locked_card)
    expense_ledger = get_or_create_system_ledger_account(
        user=user,
        account_class=LedgerAccount.AccountClass.EXPENSE,
        name="Despesas Operacionais",
    )

    created_transactions: list[Transaction] = []

    for index, parcel_amount in enumerate(parcel_values, start=1):
        parcel_purchase_date = add_months(purchase_date, index - 1)
        statement = get_or_create_statement_for_purchase(locked_card, parcel_purchase_date)

        parcel_desc = (
            f"{description.strip()} ({index}/{installments_count})"
            if installments_count > 1
            else description.strip()
        )
        tx_key = idempotency_key if (index == 1 and idempotency_key) else uuid.uuid4()

        tx = Transaction.objects.create(
            user=user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=parcel_amount,
            competence_date=statement.reference_month if installments_count > 1 else purchase_date,
            due_date=statement.due_date,
            settlement_date=purchase_date,
            credit_card=locked_card,
            statement=statement,
            installment_plan=plan,
            installment_number=index if installments_count > 1 else None,
            category=category,
            idempotency_key=tx_key,
            description=parcel_desc[:200],
            notes=notes.strip(),
        )

        entry = LedgerEntry.objects.create(
            user=user,
            reference_code=_generate_ref_code(),
            entry_date=tx.competence_date,
            description=tx.description,
            source_transaction=tx,
            is_reversal=False,
        )
        LedgerLine.objects.bulk_create(
            [
                LedgerLine(entry=entry, ledger_account=expense_ledger, debit=parcel_amount, credit=ZERO),
                LedgerLine(entry=entry, ledger_account=card_ledger, debit=ZERO, credit=parcel_amount),
            ]
        )

        statement.total_amount = quantize_money(statement.total_amount + parcel_amount)
        sync_statement_status(statement)
        statement.save(update_fields=["total_amount", "status", "updated_at"])

        created_transactions.append(tx)

    return created_transactions


@transaction.atomic
def pay_credit_card_statement(
    *,
    user,
    statement: CreditCardStatement,
    wallet: Wallet,
    amount: Decimal,
    payment_date: date | None = None,
) -> Transaction:
    """
    Registra pagamento total ou parcial de fatura:
    - Debita o Passivo do Cartão e Credita o Ativo da Carteira (sem duplicar despesa);
    - Atualiza paid_amount e status da fatura;
    - Abate o saldo da carteira pagadora.
    """
    if statement.user_id != user.id:
        raise ValidationError("Fatura não encontrada.")
    if wallet.user_id != user.id or wallet.is_archived:
        raise ValidationError("Carteira inválida para pagamento.")

    locked_statement = (
        CreditCardStatement.objects.select_for_update()
        .select_related("credit_card")
        .get(pk=statement.pk, user=user)
    )
    locked_wallet = Wallet.objects.select_for_update().get(pk=wallet.pk, user=user)

    pay_amount = quantize_money(amount)
    if pay_amount <= ZERO:
        raise ValidationError("O valor do pagamento deve ser maior que zero.")
    if pay_amount > locked_statement.remaining_amount:
        raise ValidationError(
            f"O pagamento excede o saldo em aberto da fatura (R$ {locked_statement.remaining_amount:.2f})."
        )

    effective_date = payment_date or timezone.localdate()
    card = locked_statement.credit_card

    tx = Transaction.objects.create(
        user=user,
        tx_type=Transaction.TxType.CARD_PAYMENT,
        status=Transaction.Status.SETTLED,
        amount=pay_amount,
        competence_date=effective_date,
        due_date=locked_statement.due_date,
        settlement_date=effective_date,
        wallet=locked_wallet,
        credit_card=card,
        statement=locked_statement,
        description=f"Pagamento Fatura {card.name} ({locked_statement.reference_month.strftime('%m/%Y')})",
    )

    card_ledger = ensure_card_ledger_account(card)
    wallet_ledger = ensure_wallet_ledger_account(locked_wallet)

    entry = LedgerEntry.objects.create(
        user=user,
        reference_code=_generate_ref_code(),
        entry_date=effective_date,
        description=tx.description,
        source_transaction=tx,
        is_reversal=False,
    )
    LedgerLine.objects.bulk_create(
        [
            LedgerLine(entry=entry, ledger_account=card_ledger, debit=pay_amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=ZERO, credit=pay_amount),
        ]
    )

    locked_wallet.current_balance = quantize_money(locked_wallet.current_balance - pay_amount)
    locked_wallet.save(update_fields=["current_balance", "updated_at"])

    locked_statement.paid_amount = quantize_money(locked_statement.paid_amount + pay_amount)
    sync_statement_status(locked_statement)
    locked_statement.save(update_fields=["paid_amount", "status", "updated_at"])

    return tx


@transaction.atomic
def delete_credit_card(*, card: CreditCard) -> None:
    """Exclui um cartão de crédito e limpa faturas, parcelas, lançamentos e conta contábil vinculados."""
    from apps.transactions.services import _undo_effect_and_remove_single_tx

    locked_card = CreditCard.objects.select_for_update().get(pk=card.pk, user=card.user)

    txs = list(
        Transaction.objects.select_for_update()
        .filter(user=locked_card.user, credit_card=locked_card)
        .order_by("-created_at")
    )
    for tx in txs:
        current = Transaction.objects.filter(pk=tx.pk).first()
        if not current:
            continue
        if hasattr(current, "reversal_transaction"):
            rev = Transaction.objects.select_for_update().filter(pk=current.reversal_transaction.pk).first()
            if rev:
                _undo_effect_and_remove_single_tx(rev)
            current = Transaction.objects.filter(pk=tx.pk).first()
            if not current:
                continue
        _undo_effect_and_remove_single_tx(current)

    InstallmentPlan.objects.filter(user=locked_card.user, credit_card=locked_card).delete()
    CreditCardStatement.objects.filter(user=locked_card.user, credit_card=locked_card).delete()

    card_ledger = LedgerAccount.objects.filter(user=locked_card.user, credit_card=locked_card).first()
    if card_ledger:
        LedgerLine.objects.filter(ledger_account=card_ledger).delete()
        empty_entry_ids = LedgerEntry.objects.filter(user=locked_card.user, lines__isnull=True).values_list(
            "id", flat=True
        )
        LedgerEntry.objects.filter(id__in=list(empty_entry_ids)).delete()
        card_ledger.delete()

    locked_card.delete()


@transaction.atomic
def delete_credit_card_statement(*, statement: CreditCardStatement) -> None:
    """Exclui uma fatura de cartão e reverte os lançamentos/pagamentos vinculados a ela."""
    from apps.transactions.services import _undo_effect_and_remove_single_tx

    locked_stmt = (
        CreditCardStatement.objects.select_for_update()
        .select_related("credit_card")
        .get(pk=statement.pk, user=statement.user)
    )

    txs = list(
        Transaction.objects.select_for_update()
        .filter(user=locked_stmt.user, statement=locked_stmt)
        .order_by("-created_at")
    )
    for tx in txs:
        current = Transaction.objects.filter(pk=tx.pk).first()
        if not current:
            continue
        if hasattr(current, "reversal_transaction"):
            rev = Transaction.objects.select_for_update().filter(pk=current.reversal_transaction.pk).first()
            if rev:
                _undo_effect_and_remove_single_tx(rev)
            current = Transaction.objects.filter(pk=tx.pk).first()
            if not current:
                continue
        _undo_effect_and_remove_single_tx(current)

    locked_stmt.delete()
