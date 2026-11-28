from decimal import Decimal
from django import forms
from django.utils import timezone
from apps.categories.models import Category
from apps.core.fields import BRLDecimalField
from apps.wallets.models import Wallet
from .models import RecurringRule

class RecurringRuleForm(forms.ModelForm):
    amount = BRLDecimalField(label="Valor previsto (R$)", min_value=Decimal("0.01"))

    class Meta:
        model = RecurringRule
        fields = ["title", "tx_type", "amount", "frequency", "start_date", "end_date", "wallet", "category", "auto_settle", "notes"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Salário Mensal / Aluguel / Internet"}),
            "tx_type": forms.Select(attrs={"class": "aurum-input"}),
            "frequency": forms.Select(attrs={"class": "aurum-input"}),
            "start_date": forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
            "end_date": forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
            "wallet": forms.Select(attrs={"class": "aurum-input"}),
            "category": forms.Select(attrs={"class": "aurum-input"}),
            "auto_settle": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
            "notes": forms.TextInput(attrs={"class": "aurum-input"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["category"].queryset = Category.objects.filter(user=user, is_active=True).select_related("parent").order_by("flow_type", "parent__name", "name")
        self.fields["category"].required = False
        self.fields["category"].empty_label = "Sem categoria"
        if not self.is_bound and not self.instance.pk:
            self.initial["start_date"] = timezone.localdate()
