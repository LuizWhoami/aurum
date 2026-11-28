from django import forms
from apps.core.fields import BRLDecimalField
from apps.core.money import ZERO
from .models import Wallet


class WalletCreateForm(forms.ModelForm):
    initial_balance = BRLDecimalField(
        label="Saldo inicial (R$)",
        initial="0,00",
        required=True,
    )

    class Meta:
        model = Wallet
        fields = ["name", "wallet_type", "institution", "initial_balance", "include_in_net_worth", "color"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Nubank Principal"}),
            "wallet_type": forms.Select(attrs={"class": "aurum-input"}),
            "institution": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Nu Pagamentos S.A."}),
            "include_in_net_worth": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
            "color": forms.TextInput(attrs={"class": "aurum-input", "type": "color", "style": "height: 42px; padding: 0.25rem;"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_name(self) -> str:
        name = self.cleaned_data["name"].strip()
        if Wallet.objects.filter(user=self.user, name__iexact=name).exists():
            raise forms.ValidationError("Você já possui uma carteira com este nome.")
        return name


class WalletUpdateForm(forms.ModelForm):
    class Meta:
        model = Wallet
        fields = ["name", "wallet_type", "institution", "include_in_net_worth", "color", "is_archived"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "aurum-input"}),
            "wallet_type": forms.Select(attrs={"class": "aurum-input"}),
            "institution": forms.TextInput(attrs={"class": "aurum-input"}),
            "include_in_net_worth": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
            "color": forms.TextInput(attrs={"class": "aurum-input", "type": "color", "style": "height: 42px; padding: 0.25rem;"}),
            "is_archived": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_name(self) -> str:
        name = self.cleaned_data["name"].strip()
        qs = Wallet.objects.filter(user=self.user, name__iexact=name).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Você já possui outra carteira com este nome.")
        return name
