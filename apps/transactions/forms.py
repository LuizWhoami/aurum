import uuid
from decimal import Decimal
from django import forms
from django.utils import timezone
from apps.categories.models import Category
from apps.core.fields import BRLDecimalField
from apps.wallets.models import Wallet
from .models import Transaction


class TransactionCreateForm(forms.Form):
    idempotency_key = forms.UUIDField(widget=forms.HiddenInput(), initial=uuid.uuid4)

    tx_type = forms.ChoiceField(
        label="Tipo de movimentação",
        choices=[
            (Transaction.TxType.EXPENSE, "Despesa"),
            (Transaction.TxType.INCOME, "Receita"),
            (Transaction.TxType.TRANSFER, "Transferência entre Contas"),
        ],
        widget=forms.Select(attrs={"class": "aurum-input", "id": "id_tx_type"}),
    )
    status = forms.ChoiceField(
        label="Situação",
        choices=[
            (Transaction.Status.SETTLED, "Efetivado (Pago / Recebido)"),
            (Transaction.Status.PENDING, "Pendente (Agendado)"),
        ],
        widget=forms.Select(attrs={"class": "aurum-input", "id": "id_status"}),
    )
    description = forms.CharField(
        label="Descrição",
        max_length=200,
        widget=forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Supermercado Mensal"}),
    )
    amount = BRLDecimalField(
        label="Valor (R$)",
        min_value=Decimal("0.01"),
    )
    wallet = forms.ModelChoiceField(
        label="Conta / Carteira de origem",
        queryset=Wallet.objects.none(),
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    destination_wallet = forms.ModelChoiceField(
        label="Conta de destino (apenas para Transferência)",
        queryset=Wallet.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    category = forms.ModelChoiceField(
        label="Categoria",
        queryset=Category.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "aurum-input"}),
    )
    competence_date = forms.DateField(
        label="Data de competência",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
    )
    due_date = forms.DateField(
        label="Data de vencimento",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
    )
    settlement_date = forms.DateField(
        label="Data de pagamento / recebimento",
        required=False,
        widget=forms.DateInput(attrs={"class": "aurum-input", "type": "date"}),
    )
    notes = forms.CharField(
        label="Observações",
        required=False,
        widget=forms.Textarea(attrs={"class": "aurum-input", "rows": 2, "placeholder": "Detalhes opcionais..."}),
    )

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        active_wallets = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["wallet"].queryset = active_wallets
        self.fields["destination_wallet"].queryset = active_wallets
        self.fields["category"].queryset = (
            Category.objects.filter(user=user, is_active=True)
            .select_related("parent")
            .order_by("flow_type", "parent__name", "name")
        )

    def clean(self):
        cleaned = super().clean()
        tx_type = cleaned.get("tx_type")
        wallet = cleaned.get("wallet")
        dest_wallet = cleaned.get("destination_wallet")
        category = cleaned.get("category")

        if tx_type == Transaction.TxType.TRANSFER:
            if not dest_wallet:
                self.add_error("destination_wallet", "Selecione a conta de destino da transferência.")
            elif wallet and dest_wallet == wallet:
                self.add_error("destination_wallet", "A conta de destino deve ser diferente da conta de origem.")
        else:
            if not category:
                self.add_error("category", "Selecione uma categoria para receitas e despesas.")
            elif category.flow_type != tx_type:
                self.add_error(
                    "category",
                    f"Esta categoria é de {category.get_flow_type_display()}, incompatível com o tipo selecionado.",
                )
        return cleaned
