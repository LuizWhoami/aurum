from decimal import Decimal
from django import forms
from django.utils import timezone
from apps.core.fields import BRLDecimalField
from apps.wallets.models import Wallet
from .models import InvestmentAsset, InvestmentOperation

class InvestmentAssetForm(forms.ModelForm):
    quantity = forms.DecimalField(label="Quantidade / Cotas", max_digits=18, decimal_places=6, initial=Decimal("1"), min_value=Decimal("0.000001"), widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "step": "any"}))
    average_price = forms.DecimalField(label="Preço médio / Valor unitário (R$)", max_digits=15, decimal_places=4, min_value=Decimal("0.00"), widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "step": "any"}))
    current_price = forms.DecimalField(label="Cotação atual (R$)", max_digits=15, decimal_places=4, min_value=Decimal("0.00"), required=False, widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "step": "any"}))
    wallet = forms.ModelChoiceField(label="Debitar aporte inicial da carteira (opcional)", queryset=Wallet.objects.none(), required=False, widget=forms.Select(attrs={"class": "aurum-input"}))

    class Meta:
        model = InvestmentAsset
        fields = ["ticker", "name", "asset_class", "institution", "quantity", "average_price", "current_price", "notes"]
        widgets = {
            "ticker": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: PETR4, HGLG11, CDB-110"}),
            "name": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Tesouro Selic 2029"}),
            "asset_class": forms.Select(attrs={"class": "aurum-input"}),
            "institution": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: BTG Pactual / NuInvest"}),
            "notes": forms.Textarea(attrs={"class": "aurum-input", "rows": 2}),
        }

    def __init__(self, *args, user, is_edit: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["wallet"].empty_label = "Não debitar carteira (apenas cadastro)"
        if is_edit:
            self.fields.pop("wallet")

class InvestmentOperationForm(forms.Form):
    op_type = forms.ChoiceField(label="Tipo de operação", choices=InvestmentOperation.OpType.choices, widget=forms.Select(attrs={"class": "aurum-input"}))
    total_amount = BRLDecimalField(label="Valor total da operação / Nova posição (R$)", min_value=Decimal("0.01"))
    operation_date = forms.DateField(label="Data", initial=timezone.localdate, widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}))
    quantity = forms.DecimalField(label="Quantidade de cotas (opcional)", max_digits=18, decimal_places=6, required=False, widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "step": "any"}))
    unit_price = forms.DecimalField(label="Preço unitário (opcional)", max_digits=15, decimal_places=4, required=False, widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "step": "any"}))
    wallet = forms.ModelChoiceField(label="Carteira vinculada (opcional)", queryset=Wallet.objects.none(), required=False, widget=forms.Select(attrs={"class": "aurum-input"}))
    notes = forms.CharField(label="Observações", max_length=255, required=False, widget=forms.TextInput(attrs={"class": "aurum-input"}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["wallet"].empty_label = "Sem movimentação em conta corrente"
