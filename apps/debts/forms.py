from decimal import Decimal
from django import forms
from django.utils import timezone
from apps.categories.models import Category
from apps.core.fields import BRLDecimalField
from apps.wallets.models import Wallet
from .models import Debt

class DebtForm(forms.ModelForm):
    original_amount = BRLDecimalField(label="Valor original contratado (R$)", min_value=Decimal("0.01"))
    current_balance = BRLDecimalField(label="Saldo devedor atual (R$)", min_value=Decimal("0.00"))

    class Meta:
        model = Debt
        fields = ["name", "creditor", "debt_type", "original_amount", "current_balance", "interest_rate_monthly", "total_installments", "paid_installments", "due_day", "start_date", "status", "notes"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Financiamento Apartamento"}),
            "creditor": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Caixa Econômica"}),
            "debt_type": forms.Select(attrs={"class": "aurum-input"}),
            "interest_rate_monthly": forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "step": "0.001", "min": "0"}),
            "total_installments": forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "min": "1"}),
            "paid_installments": forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "min": "0"}),
            "due_day": forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "min": "1", "max": "31"}),
            "start_date": forms.DateInput(format="%Y-%m-%d", attrs={"class": "aurum-input", "type": "date"}),
            "status": forms.Select(attrs={"class": "aurum-input"}),
            "notes": forms.Textarea(attrs={"class": "aurum-input", "rows": 2}),
        }

    def __init__(self, *args, is_edit: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_edit:
            self.fields.pop("status")

class DebtPaymentForm(forms.Form):
    wallet = forms.ModelChoiceField(label="Conta pagadora", queryset=Wallet.objects.none(), widget=forms.Select(attrs={"class": "aurum-input"}))
    principal_paid = BRLDecimalField(label="Amortização do principal (R$)", min_value=Decimal("0.00"))
    interest_paid = BRLDecimalField(label="Juros e encargos (R$)", min_value=Decimal("0.00"), required=False)
    payment_date = forms.DateField(label="Data do pagamento", initial=timezone.localdate, widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}))
    category = forms.ModelChoiceField(label="Categoria de despesa", queryset=Category.objects.none(), required=False, widget=forms.Select(attrs={"class": "aurum-input"}))
    installment_paid = forms.BooleanField(label="Contabilizar 1 parcela paga", initial=True, required=False, widget=forms.CheckboxInput(attrs={"class": "aurum-checkbox"}))
    notes = forms.CharField(label="Observações", max_length=255, required=False, widget=forms.TextInput(attrs={"class": "aurum-input"}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["category"].queryset = Category.objects.filter(user=user, is_active=True, flow_type=Category.FlowType.EXPENSE).select_related("parent").order_by("parent__name", "name")
        self.fields["category"].empty_label = "Automática (Empréstimos e Dívidas)"
