from decimal import Decimal
from django import forms
from django.utils import timezone
from apps.core.fields import BRLDecimalField
from apps.wallets.models import Wallet
from .models import FinancialGoal, GoalContribution

class FinancialGoalForm(forms.ModelForm):
    target_amount = BRLDecimalField(label="Valor alvo (R$)", min_value=Decimal("1.00"))
    initial_amount = BRLDecimalField(label="Saldo inicial já acumulado (R$)", min_value=Decimal("0.00"), required=False)

    class Meta:
        model = FinancialGoal
        fields = ["name", "purpose", "target_amount", "target_date", "linked_wallet", "status", "color", "notes"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Reserva de Emergência"}),
            "purpose": forms.Select(attrs={"class": "aurum-input"}),
            "target_date": forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
            "linked_wallet": forms.Select(attrs={"class": "aurum-input"}),
            "status": forms.Select(attrs={"class": "aurum-input"}),
            "color": forms.TextInput(attrs={"class": "aurum-input", "type": "color", "style": "height: 42px; padding: 0.25rem;"}),
            "notes": forms.Textarea(attrs={"class": "aurum-input", "rows": 2}),
        }

    def __init__(self, *args, user, is_edit: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["linked_wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["linked_wallet"].required = False
        self.fields["linked_wallet"].empty_label = "Nenhuma carteira específica"
        if not is_edit:
            self.fields.pop("status")
        else:
            self.fields.pop("initial_amount")

class GoalMovementForm(forms.Form):
    movement_type = forms.ChoiceField(label="Operação", choices=GoalContribution.MovementType.choices, widget=forms.Select(attrs={"class": "aurum-input"}))
    amount = BRLDecimalField(label="Valor (R$)", min_value=Decimal("0.01"))
    movement_date = forms.DateField(label="Data", initial=timezone.localdate, widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}))
    wallet = forms.ModelChoiceField(label="Debitar/Creditar carteira (opcional)", queryset=Wallet.objects.none(), required=False, widget=forms.Select(attrs={"class": "aurum-input"}))
    notes = forms.CharField(label="Observação", max_length=255, required=False, widget=forms.TextInput(attrs={"class": "aurum-input"}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["wallet"].empty_label = "Somente registro na meta"
