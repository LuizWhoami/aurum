from decimal import Decimal
from django.db import models
from django.utils import timezone
from apps.core.models import UserOwnedModel

class RecurringRule(UserOwnedModel):
    class Frequency(models.TextChoices):
        MONTHLY = "MONTHLY", "Mensal"
        BIWEEKLY = "BIWEEKLY", "Quinzenal"
        WEEKLY = "WEEKLY", "Semanal"
        YEARLY = "YEARLY", "Anual"

    class FlowType(models.TextChoices):
        INCOME = "INCOME", "Receita Recorrente"
        EXPENSE = "EXPENSE", "Despesa Recorrente"

    title = models.CharField("Descrição", max_length=120)
    tx_type = models.CharField("Natureza", max_length=15, choices=FlowType.choices, default=FlowType.EXPENSE)
    amount = models.DecimalField("Valor previsto (R$)", max_digits=15, decimal_places=2)
    frequency = models.CharField("Frequência", max_length=15, choices=Frequency.choices, default=Frequency.MONTHLY)
    start_date = models.DateField("Data de início", default=timezone.localdate)
    end_date = models.DateField("Data final (opcional)", null=True, blank=True)
    next_due_date = models.DateField("Próxima ocorrência", db_index=True)
    wallet = models.ForeignKey("wallets.Wallet", on_delete=models.PROTECT, related_name="recurring_rules", verbose_name="Carteira")
    category = models.ForeignKey("categories.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="recurring_rules", verbose_name="Categoria")
    auto_settle = models.BooleanField("Efetivar automaticamente ao gerar", default=False)
    is_active = models.BooleanField("Regra ativa", default=True, db_index=True)
    notes = models.CharField("Observações", max_length=255, blank=True)

    class Meta:
        verbose_name = "Regra Recorrente"
        verbose_name_plural = "Regras Recorrentes"
        ordering = ["-is_active", "next_due_date", "title"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=Decimal("0.00")), name="chk_rec_positive_amount"),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.get_frequency_display()})"

class RecurrenceOccurrence(UserOwnedModel):
    rule = models.ForeignKey(RecurringRule, on_delete=models.CASCADE, related_name="occurrences", verbose_name="Regra")
    scheduled_date = models.DateField("Data programada", db_index=True)
    transaction = models.OneToOneField("transactions.Transaction", on_delete=models.SET_NULL, null=True, blank=True, related_name="recurrence_occurrence", verbose_name="Lançamento gerado")

    class Meta:
        verbose_name = "Ocorrência Gerada"
        verbose_name_plural = "Ocorrências Geradas"
        ordering = ["-scheduled_date"]
        constraints = [
            models.UniqueConstraint(fields=["rule", "scheduled_date"], name="uq_recurrence_rule_scheduled_date"),
        ]
