from decimal import Decimal
from django import forms
from apps.categories.models import Category
from apps.core.fields import BRLDecimalField

class BudgetForm(forms.Form):
    category = forms.ModelChoiceField(
        label="Categoria de despesa",
        queryset=Category.objects.none(),
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    planned_amount = BRLDecimalField(label="Limite mensal planejado (R$)", min_value=Decimal("1.00"))
    alert_threshold_pct = forms.IntegerField(
        label="Alertar ao atingir (%)",
        min_value=1,
        max_value=100,
        initial=80,
        widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "min": 1, "max": 100}),
    )
    notes = forms.CharField(
        label="Observações",
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Teto mensal com supermercado"}),
    )

    def __init__(self, *args, user, lock_category: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = (
            Category.objects.filter(user=user, is_active=True, flow_type=Category.FlowType.EXPENSE)
            .select_related("parent")
            .order_by("parent__name", "name")
        )
        if lock_category:
            self.fields["category"].disabled = True
