from django import forms
from apps.categories.models import Category
from apps.wallets.models import Wallet
from .models import ImportBatch

class StatementImportForm(forms.Form):
    wallet = forms.ModelChoiceField(label="Carteira destino dos lançamentos", queryset=Wallet.objects.none(), widget=forms.Select(attrs={"class": "aurum-input"}))
    file_format = forms.ChoiceField(label="Formato do arquivo", choices=ImportBatch.FileFormat.choices, widget=forms.Select(attrs={"class": "aurum-input"}))
    statement_file = forms.FileField(label="Arquivo CSV ou OFX (máx. 5 MB)", widget=forms.ClearableFileInput(attrs={"class": "aurum-input", "accept": ".csv,.ofx,.txt"}))
    default_expense_category = forms.ModelChoiceField(label="Categoria padrão para saídas (opcional)", queryset=Category.objects.none(), required=False, widget=forms.Select(attrs={"class": "aurum-input"}))
    default_income_category = forms.ModelChoiceField(label="Categoria padrão para entradas (opcional)", queryset=Category.objects.none(), required=False, widget=forms.Select(attrs={"class": "aurum-input"}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wallet"].queryset = Wallet.objects.filter(user=user, is_archived=False).order_by("name")
        self.fields["default_expense_category"].queryset = Category.objects.filter(user=user, is_active=True, flow_type=Category.FlowType.EXPENSE).order_by("parent__name", "name")
        self.fields["default_expense_category"].empty_label = "Classificação automática por nome"
        self.fields["default_income_category"].queryset = Category.objects.filter(user=user, is_active=True, flow_type=Category.FlowType.INCOME).order_by("parent__name", "name")
        self.fields["default_income_category"].empty_label = "Classificação automática por nome"
