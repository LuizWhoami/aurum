from decimal import Decimal
from django.db import models
from django.utils import timezone
from apps.core.models import UserOwnedModel
from apps.core.money import ZERO, quantize_money

class FinancialGoal(UserOwnedModel):
    class Purpose(models.TextChoices):
        EMERGENCY = "EMERGENCY", "Reserva de Emergência"
        TRAVEL = "TRAVEL", "Viagem"
        PROPERTY = "PROPERTY", "Imóvel / Reforma"
        VEHICLE = "VEHICLE", "Veículo"
        EDUCATION = "EDUCATION", "Educação / Certificações"
        RETIREMENT = "RETIREMENT", "Independência Financeira"
        OTHER = "OTHER", "Outro Objetivo"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Em Andamento"
        COMPLETED = "COMPLETED", "Concluída"
        PAUSED = "PAUSED", "Pausada"

    name = models.CharField("Nome da meta", max_length=120)
    purpose = models.CharField("Finalidade", max_length=20, choices=Purpose.choices, default=Purpose.EMERGENCY)
    target_amount = models.DecimalField("Valor alvo (R$)", max_digits=15, decimal_places=2)
    current_amount = models.DecimalField("Saldo acumulado (R$)", max_digits=15, decimal_places=2, default=ZERO)
    target_date = models.DateField("Prazo alvo", null=True, blank=True)
    linked_wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goals",
        verbose_name="Carteira vinculada (opcional)",
    )
    status = models.CharField("Situação", max_length=15, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    color = models.CharField("Cor", max_length=7, default="#10B981")
    notes = models.TextField("Observações", blank=True)

    class Meta:
        verbose_name = "Meta Financeira"
        verbose_name_plural = "Metas Financeiras"
        ordering = ["status", "target_date", "name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(target_amount__gt=Decimal("0.00")), name="chk_goal_positive_target"),
            models.CheckConstraint(condition=models.Q(current_amount__gte=Decimal("0.00")), name="chk_goal_non_negative_current"),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def remaining_amount(self) -> Decimal:
        diff = self.target_amount - self.current_amount
        return diff if diff > ZERO else ZERO

    @property
    def progress_pct(self) -> int:
        if self.target_amount <= ZERO:
            return 0
        return min(int((self.current_amount / self.target_amount) * 100), 100)

    @property
    def suggested_monthly_deposit(self) -> Decimal | None:
        if not self.target_date or self.remaining_amount <= ZERO:
            return None
        today = timezone.localdate()
        if self.target_date <= today:
            return self.remaining_amount
        months_left = max(1, (self.target_date.year - today.year) * 12 + (self.target_date.month - today.month))
        return quantize_money(self.remaining_amount / Decimal(months_left))

class GoalContribution(UserOwnedModel):
    class MovementType(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Aporte"
        WITHDRAWAL = "WITHDRAWAL", "Resgate"

    goal = models.ForeignKey(FinancialGoal, on_delete=models.CASCADE, related_name="contributions", verbose_name="Meta")
    movement_type = models.CharField("Tipo de movimentação", max_length=15, choices=MovementType.choices)
    amount = models.DecimalField("Valor (R$)", max_digits=15, decimal_places=2)
    movement_date = models.DateField("Data", default=timezone.localdate)
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="goal_contributions",
        verbose_name="Carteira movimentada",
    )
    notes = models.CharField("Observações", max_length=255, blank=True)

    class Meta:
        verbose_name = "Movimentação de Meta"
        verbose_name_plural = "Movimentações de Metas"
        ordering = ["-movement_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.get_movement_type_display()}: {self.goal.name} ({self.amount})"
