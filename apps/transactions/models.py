import uuid
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import models
from apps.core.models import UserOwnedModel
from apps.core.money import ZERO


class LedgerAccount(UserOwnedModel):
    """Conta contábil do Livro-Razão (Ativo, Passivo, Patrimônio, Receita ou Despesa)."""

    class AccountClass(models.TextChoices):
        ASSET = "ASSET", "Ativo"
        LIABILITY = "LIABILITY", "Passivo"
        EQUITY = "EQUITY", "Patrimônio Líquido"
        REVENUE = "REVENUE", "Receita"
        EXPENSE = "EXPENSE", "Despesa"

    name = models.CharField("Nome da conta contábil", max_length=120)
    account_class = models.CharField(
        "Classe contábil",
        max_length=15,
        choices=AccountClass.choices,
        db_index=True,
    )
    wallet = models.OneToOneField(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_account",
    )
    credit_card = models.OneToOneField(
        "credit_cards.CreditCard",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_account",
    )
    is_system = models.BooleanField("Conta de sistema", default=False)

    class Meta:
        verbose_name = "Conta Contábil (Ledger)"
        verbose_name_plural = "Contas Contábeis (Ledger)"
        ordering = ["account_class", "name"]

    def __str__(self) -> str:
        return f"[{self.account_class}] {self.name}"


class LedgerEntry(UserOwnedModel):
    """Assento contábil imutável de partidas dobradas (soma de débitos == soma de créditos)."""

    reference_code = models.CharField("Código de referência", max_length=40, unique=True)
    entry_date = models.DateField("Data contábil", db_index=True)
    description = models.CharField("Histórico", max_length=255)
    source_transaction = models.OneToOneField(
        "Transaction",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_entry",
    )
    is_reversal = models.BooleanField("Lançamento de estorno", default=False)

    class Meta:
        verbose_name = "Assento Contábil"
        verbose_name_plural = "Assentos Contábeis"
        ordering = ["-entry_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.reference_code} — {self.description}"


class LedgerLine(models.Model):
    """Partida individual (débito ou crédito) vinculada a um LedgerEntry."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry = models.ForeignKey(
        LedgerEntry,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    ledger_account = models.ForeignKey(
        LedgerAccount,
        on_delete=models.PROTECT,
        related_name="lines",
    )
    debit = models.DecimalField("Débito", max_digits=15, decimal_places=2, default=ZERO)
    credit = models.DecimalField("Crédito", max_digits=15, decimal_places=2, default=ZERO)

    class Meta:
        verbose_name = "Partida Contábil"
        verbose_name_plural = "Partidas Contábeis"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(debit__gt=Decimal("0.00"), credit=Decimal("0.00"))
                    | models.Q(credit__gt=Decimal("0.00"), debit=Decimal("0.00"))
                ),
                name="chk_ledger_line_exclusive_debit_or_credit",
            )
        ]

    def __str__(self) -> str:
        side = f"D {self.debit}" if self.debit > ZERO else f"C {self.credit}"
        return f"{self.ledger_account.name}: {side}"


class Transaction(UserOwnedModel):
    """Movimentação financeira operacional com 4 dimensões temporais e estorno imutável."""

    class TxType(models.TextChoices):
        INCOME = "INCOME", "Receita"
        EXPENSE = "EXPENSE", "Despesa"
        TRANSFER = "TRANSFER", "Transferência"
        CARD_PAYMENT = "CARD_PAYMENT", "Pagamento de Fatura"
        REVERSAL = "REVERSAL", "Estorno"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        SETTLED = "SETTLED", "Efetivado"
        CANCELLED = "CANCELLED", "Cancelado"
        REVERSED = "REVERSED", "Estornado"

    tx_type = models.CharField("Tipo", max_length=15, choices=TxType.choices, db_index=True)
    status = models.CharField("Situação", max_length=15, choices=Status.choices, default=Status.SETTLED, db_index=True)
    amount = models.DecimalField("Valor", max_digits=15, decimal_places=2)

    competence_date = models.DateField("Data de competência", db_index=True)
    due_date = models.DateField("Data de vencimento", db_index=True)
    settlement_date = models.DateField("Data de pagamento/recebimento", null=True, blank=True, db_index=True)

    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="transactions",
        null=True,
        blank=True,
        verbose_name="Conta / Carteira",
    )
    destination_wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="incoming_transfers",
        null=True,
        blank=True,
        verbose_name="Conta de destino",
    )
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="transactions",
        null=True,
        blank=True,
        verbose_name="Categoria",
    )
    credit_card = models.ForeignKey(
        "credit_cards.CreditCard",
        on_delete=models.PROTECT,
        related_name="transactions",
        null=True,
        blank=True,
        verbose_name="Cartão de crédito",
    )
    statement = models.ForeignKey(
        "credit_cards.CreditCardStatement",
        on_delete=models.PROTECT,
        related_name="transactions",
        null=True,
        blank=True,
        verbose_name="Fatura do cartão",
    )
    installment_plan = models.ForeignKey(
        "credit_cards.InstallmentPlan",
        on_delete=models.PROTECT,
        related_name="transactions",
        null=True,
        blank=True,
        verbose_name="Plano de parcelamento",
    )
    installment_number = models.PositiveSmallIntegerField("Número da parcela", null=True, blank=True)

    reversed_transaction = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversal_transaction",
        verbose_name="Transação estornada",
    )

    idempotency_key = models.UUIDField("Chave de idempotência", default=uuid.uuid4, unique=True)
    import_hash = models.CharField("Hash de importação", max_length=64, blank=True, db_index=True)
    description = models.CharField("Descrição", max_length=200)
    notes = models.TextField("Observações", blank=True)

    class Meta:
        verbose_name = "Transação"
        verbose_name_plural = "Transações"
        ordering = ["-competence_date", "-created_at"]
        indexes = [
            models.Index(fields=["user", "competence_date"], name="idx_tx_user_competence"),
            models.Index(fields=["user", "settlement_date"], name="idx_tx_user_settlement"),
            models.Index(fields=["user", "status", "due_date"], name="idx_tx_user_status_due"),
            models.Index(fields=["user", "import_hash"], name="idx_tx_user_import_hash"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0.00")),
                name="chk_transaction_positive_amount",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_tx_type_display()}: {self.description} ({self.amount})"

    def clean(self):
        super().clean()
        if self.amount is not None and self.amount <= ZERO:
            raise ValidationError("O valor da transação deve ser maior que zero.")
        if self.tx_type == self.TxType.TRANSFER:
            if not self.wallet or not self.destination_wallet:
                raise ValidationError("Transferências exigem conta de origem e conta de destino.")
            if self.wallet_id == self.destination_wallet_id:
                raise ValidationError("A conta de destino deve ser diferente da conta de origem.")
            if self.category_id is not None:
                raise ValidationError("Transferências não devem possuir categoria de receita ou despesa.")
        elif self.tx_type == self.TxType.CARD_PAYMENT:
            if not self.wallet or not self.credit_card or not self.statement:
                raise ValidationError("Pagamento de fatura exige carteira pagadora, cartão e fatura.")
        elif self.tx_type == self.TxType.INCOME:
            if not self.wallet:
                raise ValidationError("Receitas exigem uma conta/carteira de destino.")
            if not self.category or self.category.flow_type != self.TxType.INCOME:
                raise ValidationError("Informe uma categoria válida de Receita.")
        elif self.tx_type == self.TxType.EXPENSE:
            if not self.wallet and not self.credit_card:
                raise ValidationError("Despesas exigem uma carteira ou um cartão de crédito.")
            if self.wallet and self.credit_card:
                raise ValidationError("Uma despesa não pode debitar carteira e cartão simultaneamente.")
            if not self.category or self.category.flow_type != self.TxType.EXPENSE:
                raise ValidationError("Informe uma categoria válida de Despesa.")

    @property
    def is_credit_card_purchase(self) -> bool:
        return self.tx_type == self.TxType.EXPENSE and self.credit_card_id is not None

    @property
    def can_reverse(self) -> bool:
        return (
            self.status == self.Status.SETTLED
            and self.tx_type not in (self.TxType.REVERSAL, self.TxType.CARD_PAYMENT)
            and not hasattr(self, "reversal_transaction")
        )

    @property
    def can_settle(self) -> bool:
        return self.status == self.Status.PENDING and self.credit_card_id is None
