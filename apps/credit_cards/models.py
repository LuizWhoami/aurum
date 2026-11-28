from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from apps.core.models import UserOwnedModel
from apps.core.money import ZERO


class CreditCard(UserOwnedModel):
    """Cartão de crédito com controle de limite, fechamento e vencimento."""

    class Brand(models.TextChoices):
        MASTERCARD = "MASTERCARD", "Mastercard"
        VISA = "VISA", "Visa"
        ELO = "ELO", "Elo"
        AMEX = "AMEX", "American Express"
        HIPERCARD = "HIPERCARD", "Hipercard"
        OTHER = "OTHER", "Outra Bandeira"

    name = models.CharField("Nome do cartão", max_length=100)
    brand = models.CharField("Bandeira", max_length=20, choices=Brand.choices, default=Brand.MASTERCARD)
    last_four_digits = models.CharField(
        "Últimos 4 dígitos",
        max_length=4,
        blank=True,
        validators=[RegexValidator(r"^\d{4}$", "Informe exatamente 4 dígitos numéricos.")],
    )
    credit_limit = models.DecimalField("Limite total", max_digits=15, decimal_places=2)
    closing_day = models.PositiveSmallIntegerField(
        "Dia de fechamento",
        validators=[MinValueValidator(1), MaxValueValidator(28)],
        help_text="Dia do mês em que a fatura fecha (1 a 28).",
    )
    due_day = models.PositiveSmallIntegerField(
        "Dia de vencimento",
        validators=[MinValueValidator(1), MaxValueValidator(28)],
        help_text="Dia do mês em que a fatura vence (1 a 28).",
    )
    default_payment_wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="linked_credit_cards",
        verbose_name="Conta padrão para pagamento",
    )
    color = models.CharField("Cor do cartão", max_length=7, default="#D4AF37")
    is_active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Cartão de Crédito"
        verbose_name_plural = "Cartões de Crédito"
        ordering = ["-is_active", "name"]
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="uq_credit_card_user_name"),
            models.CheckConstraint(
                condition=models.Q(credit_limit__gt=Decimal("0.00")),
                name="chk_credit_card_positive_limit",
            ),
        ]

    def __str__(self) -> str:
        suffix = f" •••• {self.last_four_digits}" if self.last_four_digits else ""
        return f"{self.name}{suffix}"


class CreditCardStatement(UserOwnedModel):
    """Fatura mensal de um cartão de crédito."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Aberta"
        CLOSED = "CLOSED", "Fechada"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Parcialmente Paga"
        PAID = "PAID", "Paga"
        OVERDUE = "OVERDUE", "Vencida"

    credit_card = models.ForeignKey(
        CreditCard,
        on_delete=models.PROTECT,
        related_name="statements",
        verbose_name="Cartão",
    )
    reference_month = models.DateField("Mês de referência (1º dia do vencimento)", db_index=True)
    closing_date = models.DateField("Data de fechamento")
    due_date = models.DateField("Data de vencimento", db_index=True)
    status = models.CharField(
        "Situação",
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True,
    )
    total_amount = models.DecimalField("Valor total da fatura", max_digits=15, decimal_places=2, default=ZERO)
    paid_amount = models.DecimalField("Valor pago", max_digits=15, decimal_places=2, default=ZERO)

    class Meta:
        verbose_name = "Fatura de Cartão"
        verbose_name_plural = "Faturas de Cartão"
        ordering = ["-reference_month"]
        constraints = [
            models.UniqueConstraint(
                fields=["credit_card", "reference_month"],
                name="uq_statement_card_reference_month",
            )
        ]

    def __str__(self) -> str:
        return f"{self.credit_card.name} — {self.reference_month.strftime('%m/%Y')}"

    @property
    def remaining_amount(self) -> Decimal:
        diff = self.total_amount - self.paid_amount
        return diff if diff > ZERO else ZERO

    @property
    def is_settled(self) -> bool:
        return self.remaining_amount == ZERO and self.total_amount > ZERO


class InstallmentPlan(UserOwnedModel):
    """Plano de compra parcelada no cartão de crédito."""

    credit_card = models.ForeignKey(
        CreditCard,
        on_delete=models.PROTECT,
        related_name="installment_plans",
        verbose_name="Cartão",
    )
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="installment_plans",
        verbose_name="Categoria",
    )
    description = models.CharField("Descrição da compra", max_length=200)
    total_amount = models.DecimalField("Valor total da compra", max_digits=15, decimal_places=2)
    installments_count = models.PositiveSmallIntegerField(
        "Quantidade de parcelas",
        validators=[MinValueValidator(1), MaxValueValidator(48)],
    )
    purchase_date = models.DateField("Data da compra")

    class Meta:
        verbose_name = "Compra Parcelada"
        verbose_name_plural = "Compras Parceladas"
        ordering = ["-purchase_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.description} ({self.installments_count}x)"
