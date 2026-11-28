import uuid
from decimal import Decimal
from django import forms
from django.utils import timezone
from apps.categories.models import Category
from apps.core.fields import BRLDecimalField
from apps.wallets.models import Wallet
from .models import CreditCard


class CreditCardForm(forms.ModelForm):
    credit_limit = BRLDecimalField(label="Limite total (R$)", min_value=Decimal("1.00"))

    class Meta:
        model = CreditCard
        fields = [
            "name",
            "brand",
            "last_four_digits",
            "credit_limit",
            "closing_day",
            "due_day",
            "default_payment_wallet",
            "color",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Nubank Ultravioleta"}),
            "brand": forms.Select(attrs={"class": "aurum-input"}),
            "last_four_digits": forms.TextInput(attrs={"class": "aurum-input tabular-nums", "maxlength": "4", "placeholder": "1234"}),
            "closing_day": forms.NumberInput(attrs={"class": "aurum-input", "min": 1, "max": 28}),
            "due_day": forms.NumberInput(attrs={"class": "aurum-input", "min": 1, "max": 28}),
            "default_payment_wallet": forms.Select(attrs={"class": "aurum-input"}),
            "color": forms.TextInput(attrs={"class": "aurum-input", "type": "color", "style": "height: 42px; padding: 0.25rem;"}),
            "is_active": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields["default_payment_wallet"].queryset = Wallet.objects.filter(
            user=user, is_archived=False
        ).order_by("name")
        self.fields["default_payment_wallet"].required = False
        self.fields["default_payment_wallet"].empty_label = "Selecionar no pagamento"

    def clean_name(self) -> str:
        name = self.cleaned_data["name"].strip()
        qs = CreditCard.objects.filter(user=self.user, name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Você já possui um cartão cadastrado com este nome.")
        return name


class CardPurchaseForm(forms.Form):
    idempotency_key = forms.UUIDField(widget=forms.HiddenInput(), initial=uuid.uuid4)

    credit_card = forms.ModelChoiceField(
        label="Cartão de crédito",
        queryset=CreditCard.objects.none(),
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    description = forms.CharField(
        label="Descrição da compra",
        max_length=200,
        widget=forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Notebook Dell / Passagem Aérea"}),
    )
    total_amount = BRLDecimalField(label="Valor total da compra (R$)", min_value=Decimal("0.01"))
    installments_count = forms.IntegerField(
        label="Parcelas (1x = à vista)",
        min_value=1,
        max_value=48,
        initial=1,
        widget=forms.NumberInput(attrs={"class": "aurum-input tabular-nums", "min": 1, "max": 48}),
    )
    category = forms.ModelChoiceField(
        label="Categoria de despesa",
        queryset=Category.objects.none(),
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    purchase_date = forms.DateField(
        label="Data da compra",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
    )
    notes = forms.CharField(
        label="Observações",
        required=False,
        widget=forms.Textarea(attrs={"class": "aurum-input", "rows": 2}),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["credit_card"].queryset = CreditCard.objects.filter(user=user, is_active=True).order_by("name")
        self.fields["category"].queryset = (
            Category.objects.filter(user=user, is_active=True, flow_type=Category.FlowType.EXPENSE)
            .select_related("parent")
            .order_by("parent__name", "name")
        )


class StatementPaymentForm(forms.Form):
    wallet = forms.ModelChoiceField(
        label="Conta pagadora",
        queryset=Wallet.objects.none(),
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    amount = BRLDecimalField(label="Valor a pagar (R$)", min_value=Decimal("0.01"))
    payment_date = forms.DateField(
        label="Data do pagamento",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
