from decimal import Decimal
from django.db import transaction
from apps.core.money import ZERO, quantize_money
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
