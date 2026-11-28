from decimal import Decimal
from django import forms
from apps.core.money import parse_brl_decimal


class BRLDecimalField(forms.CharField):
    """Campo de formulário que converte entradas BRL ('1.250,90') ou ('1250.90') para Decimal."""

    def __init__(self, *args, min_value: Decimal | None = None, **kwargs):
        self.min_value = min_value
        kwargs.setdefault(
            "widget",
            forms.TextInput(
                attrs={
                    "class": "aurum-input tabular-nums",
                    "data-money-input": "true",
                    "placeholder": "0,00",
                    "inputmode": "decimal",
                }
            ),
        )
        super().__init__(*args, **kwargs)

    def to_python(self, value) -> Decimal | None:
        if value in (None, ""):
            return None
        if isinstance(value, Decimal):
            return value
        try:
            return parse_brl_decimal(str(value))
        except ValueError as exc:
            raise forms.ValidationError("Informe um valor monetário válido (ex.: 1.250,90).") from exc

    def validate(self, value):
        super().validate(value)
        if value is not None and self.min_value is not None and value < self.min_value:
            raise forms.ValidationError(f"O valor deve ser maior ou igual a {self.min_value}.")
