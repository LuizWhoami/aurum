from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from apps.core.models import UserOwnedModel
from apps.core.money import ZERO

class Debt(UserOwnedModel):
    class DebtType(models.TextChoices):
        LOAN = "LOAN", "Empréstimo Pessoal / Consignado"
        FINANCING = "FINANCING", "Financiamento (Imóvel / Veículo)"
        RENEGOTIATION = "RENEGOTIATION", "Renegociação / Acordo"
        OVERDRAFT = "OVERDRAFT", "Rotativo / Cheque Especial"
        TAX_LEGAL = "TAX_LEGAL", "Tributário / Parcelamento Fiscal"
        PERSONAL = "PERSONAL", "Dívida Particular"
        OTHER = "OTHER", "Outros Passivos"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Ativa"
        PAID_OFF = "PAID_OFF", "Quitada"
        RENEGOTIATED = "RENEGOTIATED", "Renegociada"

    name = models.CharField("Descrição da dívida", max_length=120)
    creditor = models.CharField("Credor / Instituição", max_length=120, blank=True)
    debt_type = models.CharField("Modalidade", max_length=20, choices=DebtType.choices, default=DebtType.LOAN)
    original_amount = models.DecimalField("Valor original contratado (R$)", max_digits=15, decimal_places=2)
    current_balance = models.DecimalField("Saldo devedor atual (R$)", max_digits=15, decimal_places=2)
    interest_rate_monthly = models.DecimalField("Taxa de juros (% a.m.)", max_digits=6, decimal_places=3, default=Decimal("0.000"))
    total_installments = models.PositiveSmallIntegerField("Total de parcelas", null=True, blank=True)
    paid_installments = models.PositiveSmallIntegerField("Parcelas pagas", default=0)
    due_day = models.PositiveSmallIntegerField("Dia de vencimento", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(31)])
    start_date = models.DateField("Data de contratação", default=timezone.localdate)
    status = models.CharField("Situação", max_length=15, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    notes = models.TextField("Observações", blank=True)

    class Meta:
        verbose_name = "Dívida"
        verbose_name_plural = "Dívidas"
        ordering = ["status", "-current_balance", "name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(original_amount__gt=Decimal("0.00")), name="chk_debt_positive_original"),
            models.CheckConstraint(condition=models.Q(current_balance__gte=Decimal("0.00")), name="chk_debt_non_negative_balance"),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def amortized_amount(self) -> Decimal:
        diff = self.original_amount - self.current_balance
        return diff if diff > ZERO else ZERO

    @property
    def payoff_pct(self) -> int:
        if self.original_amount <= ZERO:
            return 0
        return min(max(int((self.amortized_amount / self.original_amount) * 100), 0), 100)

class DebtPayment(UserOwnedModel):
    debt = models.ForeignKey(Debt, on_delete=models.CASCADE, related_name="payments", verbose_name="Dívida")
    wallet = models.ForeignKey("wallets.Wallet", on_delete=models.PROTECT, related_name="debt_payments", verbose_name="Conta pagadora")
    transaction = models.OneToOneField("transactions.Transaction", on_delete=models.SET_NULL, null=True, blank=True, related_name="debt_payment", verbose_name="Lançamento financeiro")
    payment_date = models.DateField("Data do pagamento", default=timezone.localdate)
    principal_paid = models.DecimalField("Amortização do principal (R$)", max_digits=15, decimal_places=2)
    interest_paid = models.DecimalField("Juros e encargos (R$)", max_digits=15, decimal_places=2, default=ZERO)
    total_paid = models.DecimalField("Valor total desembolsado (R$)", max_digits=15, decimal_places=2)
    installment_paid = models.BooleanField("Abater 1 parcela do cronograma", default=True)
    notes = models.CharField("Observações", max_length=255, blank=True)

    class Meta:
        verbose_name = "Pagamento de Dívida"
        verbose_name_plural = "Pagamentos de Dívidas"
        ordering = ["-payment_date", "-created_at"]

    def __str__(self) -> str:
        return f"Pagamento {self.debt.name} — {self.total_paid}"
