from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from apps.core.models import UserOwnedModel

class Budget(UserOwnedModel):
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.CASCADE,
        related_name="budgets",
        verbose_name="Categoria de despesa",
    )
    reference_month = models.DateField("Mês de referência (1º dia do mês)", db_index=True)
    planned_amount = models.DecimalField("Valor planejado (R$)", max_digits=15, decimal_places=2)
    alert_threshold_pct = models.PositiveSmallIntegerField(
        "Alerta ao atingir (%)",
        default=80,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    notes = models.CharField("Observações", max_length=255, blank=True)

    class Meta:
        verbose_name = "Orçamento"
        verbose_name_plural = "Orçamentos"
        ordering = ["category__parent__name", "category__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "category", "reference_month"],
                name="uq_budget_user_category_month",
            ),
            models.CheckConstraint(
                condition=models.Q(planned_amount__gt=Decimal("0.00")),
                name="chk_budget_positive_planned_amount",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.category} — {self.reference_month.strftime('%m/%Y')}"
