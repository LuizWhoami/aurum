from decimal import Decimal
from django.db.models import QuerySet, Sum
from apps.core.money import ZERO
from .models import Wallet


def get_user_wallets(user, include_archived: bool = True) -> QuerySet[Wallet]:
    qs = Wallet.objects.filter(user=user)
    if not include_archived:
        qs = qs.filter(is_archived=False)
    return qs.order_by("is_archived", "name")


def get_consolidated_balance(user) -> Decimal:
    total = (
        Wallet.objects.filter(user=user, is_archived=False, include_in_net_worth=True)
        .aggregate(total=Sum("current_balance"))
        .get("total")
    )
    return total if total is not None else ZERO
