from django.core.exceptions import ValidationError
from django.db import models
from apps.core.models import UserOwnedModel


class Category(UserOwnedModel):
    """Categoria ou subcategoria (máximo 2 níveis) de receita ou despesa."""

    class FlowType(models.TextChoices):
        INCOME = "INCOME", "Receita"
        EXPENSE = "EXPENSE", "Despesa"

    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="subcategories",
        verbose_name="Categoria principal",
    )
    name = models.CharField("Nome", max_length=80)
    flow_type = models.CharField(
        "Natureza",
        max_length=10,
        choices=FlowType.choices,
        default=FlowType.EXPENSE,
    )
    color = models.CharField("Cor", max_length=7, default="#10B981")
    is_system = models.BooleanField("Categoria padrão do sistema", default=False)
    is_active = models.BooleanField("Ativa", default=True)

    class Meta:
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"
        ordering = ["flow_type", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "flow_type", "parent", "name"],
                name="uq_category_user_flow_parent_name",
            )
        ]

    def __str__(self) -> str:
        if self.parent_id:
            return f"{self.parent.name} / {self.name}"
        return self.name

    def clean(self):
        super().clean()
        if self.parent:
            if self.parent.user_id != self.user_id:
                raise ValidationError("A categoria principal deve pertencer ao mesmo usuário.")
            if self.parent.parent_id is not None:
                raise ValidationError("Subcategorias suportam no máximo 2 níveis hierárquicos.")
            if self.parent.flow_type != self.flow_type:
                raise ValidationError("A subcategoria deve ter a mesma natureza (Receita/Despesa) da categoria principal.")
            if self.pk and self.parent_id == self.pk:
                raise ValidationError("Uma categoria não pode ser pai de si mesma.")
