from decimal import Decimal
from django.db import models
from apps.core.models import UserOwnedModel
from apps.core.money import ZERO


class Wallet(UserOwnedModel):
    """Conta bancária, carteira digital, dinheiro físico ou conta de corretora."""

    class WalletType(models.TextChoices):
        CHECKING = "CHECKING", "Conta Corrente"
        SAVINGS = "SAVINGS", "Poupança"
        DIGITAL = "DIGITAL", "Conta Digital"
        CASH = "CASH", "Dinheiro em Espécie"
        BROKER = "BROKER", "Corretora de Investimentos"

    name = models.CharField("Nome da conta", max_length=100)
    wallet_type = models.CharField(
        "Tipo de conta",
        max_length=20,
        choices=WalletType.choices,
        default=WalletType.CHECKING,
    )
    institution = models.CharField("Instituição financeira", max_length=100, blank=True)
    initial_balance = models.DecimalField(
        "Saldo inicial",
        max_digits=15,
        decimal_places=2,
        default=ZERO,
    )
    current_balance = models.DecimalField(
        "Saldo atual",
        max_digits=15,
        decimal_places=2,
        default=ZERO,
    )
    include_in_net_worth = models.BooleanField("Incluir no patrimônio líquido", default=True)
    is_archived = models.BooleanField("Arquivada", default=False)
    color = models.CharField("Cor de identificação", max_length=7, default="#10B981")

    class Meta:
        verbose_name = "Carteira"
        verbose_name_plural = "Carteiras"
        ordering = ["is_archived", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "name"],
                name="uq_wallet_user_name",
            )
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def is_negative(self) -> bool:
        return self.current_balance < Decimal("0.00")
