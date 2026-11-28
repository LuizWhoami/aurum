from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from apps.core.money import ZERO, quantize_money
from apps.credit_cards.models import CreditCard
from apps.recurrences.models import RecurringRule
from apps.transactions.models import LedgerAccount, LedgerLine, Transaction
from apps.transactions.services import ensure_wallet_ledger_account
from .models import Wallet


@transaction.atomic
def create_wallet(
    *,
    user,
    name: str,
    wallet_type: str,
    institution: str = "",
    initial_balance: Decimal = ZERO,
    include_in_net_worth: bool = True,
    color: str = "#10B981",
) -> Wallet:
    """Cria a carteira, sua conta contábil no Ledger e o lançamento de saldo de abertura."""
    from apps.transactions.services import register_wallet_opening_balance

    opening = quantize_money(initial_balance)
    wallet = Wallet.objects.create(
        user=user,
        name=name.strip(),
        wallet_type=wallet_type,
        institution=institution.strip(),
        initial_balance=opening,
        current_balance=opening,
        include_in_net_worth=include_in_net_worth,
        color=color or "#10B981",
    )
    register_wallet_opening_balance(wallet=wallet, opening_balance=opening)
    return wallet


@transaction.atomic
def update_wallet(
    *,
    wallet: Wallet,
    name: str,
    wallet_type: str,
    institution: str = "",
    include_in_net_worth: bool = True,
    color: str = "#10B981",
    is_archived: bool = False,
) -> Wallet:
    """Atualiza metadados cadastrais da carteira sem alterar saldos auditados pelo Ledger."""
    wallet.name = name.strip()
    wallet.wallet_type = wallet_type
    wallet.institution = institution.strip()
    wallet.include_in_net_worth = include_in_net_worth
    wallet.color = color or "#10B981"
    wallet.is_archived = is_archived
    wallet.save(
        update_fields=[
            "name",
            "wallet_type",
            "institution",
            "include_in_net_worth",
            "color",
            "is_archived",
            "updated_at",
        ]
    )
    if hasattr(wallet, "ledger_account"):
        wallet.ledger_account.name = f"Carteira: {wallet.name}"
        wallet.ledger_account.save(update_fields=["name", "updated_at"])
    return wallet


def _recalculate_wallet_ledger_balance(wallet: Wallet) -> Decimal:
    account = ensure_wallet_ledger_account(wallet)
    totals = LedgerLine.objects.filter(ledger_account=account).aggregate(
        total_debit=Sum("debit"),
        total_credit=Sum("credit"),
    )
    debit = totals["total_debit"] or ZERO
    credit = totals["total_credit"] or ZERO
    balance = quantize_money(debit - credit)
    wallet.current_balance = balance
    wallet.save(update_fields=["current_balance", "updated_at"])
    return balance


@transaction.atomic
def delete_wallet(*, wallet: Wallet, target_wallet: Wallet | None = None) -> None:
    """Exclui uma carteira, realocando vínculos e partidas contábeis para target_wallet quando necessário."""
    locked_wallet = Wallet.objects.select_for_update().get(pk=wallet.pk, user=wallet.user)

    has_transactions = Transaction.objects.filter(
        Q(wallet=locked_wallet) | Q(destination_wallet=locked_wallet)
    ).exists()
    has_recurrences = RecurringRule.objects.filter(wallet=locked_wallet).exists()
    source_ledger = LedgerAccount.objects.filter(user=locked_wallet.user, wallet=locked_wallet).first()
    has_ledger_lines = (
        LedgerLine.objects.filter(ledger_account=source_ledger).exists() if source_ledger else False
    )

    if (has_transactions or has_recurrences or has_ledger_lines) and target_wallet is None:
        raise ValidationError(
            "Selecione ou mantenha outra carteira para transferir os lançamentos e regras antes de excluir."
        )

    if target_wallet is not None:
        if target_wallet.pk == locked_wallet.pk or target_wallet.user_id != locked_wallet.user_id:
            raise ValidationError("A carteira de destino deve ser outra carteira válida do mesmo usuário.")
        locked_target = Wallet.objects.select_for_update().get(pk=target_wallet.pk, user=locked_wallet.user)

        # Remove transferências diretas entre origem e destino para evitar wallet == destination_wallet
        Transaction.objects.filter(
            tx_type=Transaction.TxType.TRANSFER,
        ).filter(
            Q(wallet=locked_wallet, destination_wallet=locked_target)
            | Q(wallet=locked_target, destination_wallet=locked_wallet)
        ).delete()

        Transaction.objects.filter(wallet=locked_wallet).update(wallet=locked_target)
        Transaction.objects.filter(destination_wallet=locked_wallet).update(destination_wallet=locked_target)
        RecurringRule.objects.filter(wallet=locked_wallet).update(wallet=locked_target)
        CreditCard.objects.filter(default_payment_wallet=locked_wallet).update(
            default_payment_wallet=locked_target
        )

        if source_ledger:
            target_ledger = ensure_wallet_ledger_account(locked_target)
            LedgerLine.objects.filter(ledger_account=source_ledger).update(ledger_account=target_ledger)
            source_ledger.delete()

        _recalculate_wallet_ledger_balance(locked_target)
    else:
        CreditCard.objects.filter(default_payment_wallet=locked_wallet).update(
            default_payment_wallet=None
        )
        if source_ledger:
            source_ledger.delete()

    locked_wallet.delete()
