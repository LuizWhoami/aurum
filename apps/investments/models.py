from decimal import Decimal
from django.db import models
from django.utils import timezone
from apps.core.models import UserOwnedModel
from apps.core.money import ZERO, quantize_money

class InvestmentAsset(UserOwnedModel):
    class AssetClass(models.TextChoices):
        FIXED_INCOME = "FIXED_INCOME", "Renda Fixa (CDB / Tesouro / LCI)"
        STOCKS = "STOCKS", "Ações Brasil"
        REITS = "REITS", "Fundos Imobiliários (FIIs)"
        ETF = "ETF", "ETFs / BDRs"
        INTERNATIONAL = "INTERNATIONAL", "Exterior / Dólar"
        CRYPTO = "CRYPTO", "Criptoativos"
        PENSION = "PENSION", "Previdência Privada"
        OTHER = "OTHER", "Outros Ativos"

    ticker = models.CharField("Ticker / Código", max_length=20, blank=True)
    name = models.CharField("Nome do ativo", max_length=120)
    asset_class = models.CharField("Classe do ativo", max_length=20, choices=AssetClass.choices, default=AssetClass.FIXED_INCOME, db_index=True)
    institution = models.CharField("Corretora / Instituição", max_length=100, blank=True)
    quantity = models.DecimalField("Quantidade / Cotas", max_digits=18, decimal_places=6, default=Decimal("1.000000"))
    average_price = models.DecimalField("Preço médio (R$)", max_digits=15, decimal_places=4, default=ZERO)
    current_price = models.DecimalField("Cotação atual (R$)", max_digits=15, decimal_places=4, default=ZERO)
    invested_amount = models.DecimalField("Valor aplicado / Custo (R$)", max_digits=15, decimal_places=2, default=ZERO)
    current_value = models.DecimalField("Posição atual (R$)", max_digits=15, decimal_places=2, default=ZERO)
    is_active = models.BooleanField("Ativo em carteira", default=True, db_index=True)
    notes = models.TextField("Observações", blank=True)

    class Meta:
        verbose_name = "Ativo de Investimento"
        verbose_name_plural = "Ativos de Investimento"
        ordering = ["-current_value", "name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(invested_amount__gte=Decimal("0.00")), name="chk_inv_non_neg_invested"),
            models.CheckConstraint(condition=models.Q(current_value__gte=Decimal("0.00")), name="chk_inv_non_neg_current"),
        ]

    def __str__(self) -> str:
        return f"{self.ticker} — {self.name}" if self.ticker else self.name

    @property
    def gain_loss_amount(self) -> Decimal:
        return quantize_money(self.current_value - self.invested_amount)

    @property
    def gain_loss_pct(self) -> Decimal:
        if self.invested_amount <= ZERO:
            return Decimal("0.00")
        return quantize_money((self.gain_loss_amount / self.invested_amount) * Decimal("100"))

class InvestmentOperation(UserOwnedModel):
    class OpType(models.TextChoices):
        BUY = "BUY", "Aporte / Compra"
        SELL = "SELL", "Resgate / Venda"
        DIVIDEND = "DIVIDEND", "Provento / Dividendo / JCP"
        VALUATION = "VALUATION", "Atualização de Posição"

    asset = models.ForeignKey(InvestmentAsset, on_delete=models.CASCADE, related_name="operations", verbose_name="Ativo")
    op_type = models.CharField("Operação", max_length=15, choices=OpType.choices)
    operation_date = models.DateField("Data", default=timezone.localdate)
    quantity = models.DecimalField("Quantidade", max_digits=18, decimal_places=6, default=ZERO)
    unit_price = models.DecimalField("Preço unitário (R$)", max_digits=15, decimal_places=4, default=ZERO)
    total_amount = models.DecimalField("Valor total (R$)", max_digits=15, decimal_places=2)
    wallet = models.ForeignKey("wallets.Wallet", on_delete=models.PROTECT, null=True, blank=True, related_name="investment_operations", verbose_name="Carteira")
    notes = models.CharField("Observações", max_length=255, blank=True)

    class Meta:
        verbose_name = "Operação de Investimento"
        verbose_name_plural = "Operações de Investimento"
        ordering = ["-operation_date", "-created_at"]
