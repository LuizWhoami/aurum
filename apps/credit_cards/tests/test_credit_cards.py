from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from apps.accounts.services import register_user
from apps.categories.models import Category
from apps.credit_cards.models import CreditCardStatement
from apps.credit_cards.selectors import get_card_used_limit
from apps.credit_cards.services import (
    create_credit_card,
    pay_credit_card_statement,
    register_card_purchase,
)
from apps.transactions.models import LedgerEntry, LedgerLine
from apps.transactions.selectors import get_period_flow_totals
from apps.transactions.services import reverse_settled_transaction
from apps.wallets.services import create_wallet


class CreditCardsStatementsAndInstallmentsTests(TestCase):
    def setUp(self):
        self.user = register_user(email="card@aurum.local", full_name="Titular Card", password="Password#1234", lgpd_accepted=True)
        self.other_user = register_user(email="intruder@aurum.local", full_name="Intruder", password="Password#1234", lgpd_accepted=True)
        self.wallet = create_wallet(user=self.user, name="Conta Principal", wallet_type="CHECKING", initial_balance=Decimal("5000.00"))
        self.category = Category.objects.filter(user=self.user, flow_type=Category.FlowType.EXPENSE).first()
        self.card = create_credit_card(
            user=self.user,
            name="Aurum Black",
            brand="MASTERCARD",
            last_four_digits="9876",
            credit_limit=Decimal("3000.00"),
            closing_day=10,
            due_day=20,
            default_payment_wallet=self.wallet,
        )

    def _assert_all_ledger_entries_balanced(self):
        for entry in LedgerEntry.objects.filter(user=self.user):
            agg = LedgerLine.objects.filter(entry=entry).aggregate(d=Sum("debit"), c=Sum("credit"))
            self.assertEqual(agg["d"], agg["c"], f"Assento desbalanceado: {entry.reference_code}")

    def test_statement_cycle_before_and_after_closing_day(self):
        # Compra dia 05/03 (antes do fechamento dia 10) -> vence 20/03
        tx_before = register_card_purchase(
            user=self.user,
            credit_card=self.card,
            category=self.category,
            description="Compra Antes Fechamento",
            total_amount=Decimal("150.00"),
            purchase_date=date(2026, 3, 5),
        )[0]
        self.assertEqual(tx_before.statement.reference_month, date(2026, 3, 1))
        self.assertEqual(tx_before.statement.due_date, date(2026, 3, 20))

        # Compra dia 10/03 (no dia do fechamento) -> vence 20/04
        tx_after = register_card_purchase(
            user=self.user,
            credit_card=self.card,
            category=self.category,
            description="Compra Pós Fechamento",
            total_amount=Decimal("250.00"),
            purchase_date=date(2026, 3, 10),
        )[0]
        self.assertEqual(tx_after.statement.reference_month, date(2026, 4, 1))
        self.assertEqual(tx_after.statement.due_date, date(2026, 4, 20))

    def test_installments_split_and_statement_payment_without_double_counting(self):
        # Compra parcelada de R$ 100,00 em 3x em 02/05/2026 -> 33.34, 33.33, 33.33
        txs = register_card_purchase(
            user=self.user,
            credit_card=self.card,
            category=self.category,
            description="Equipamento",
            total_amount=Decimal("100.00"),
            purchase_date=date(2026, 5, 2),
            installments_count=3,
        )
        self.assertEqual(len(txs), 3)
        self.assertEqual([t.amount for t in txs], [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")])
        self.assertEqual(get_card_used_limit(self.card), Decimal("100.00"))

        # Despesa de Maio deve ser exatamente 33,34
        may_flow = get_period_flow_totals(self.user, 2026, 5)
        self.assertEqual(may_flow["expense"], Decimal("33.34"))

        # Pagar integralmente a fatura de Maio (33,34)
        may_stmt = CreditCardStatement.objects.get(credit_card=self.card, reference_month=date(2026, 5, 1))
        pay_credit_card_statement(
            user=self.user,
            statement=may_stmt,
            wallet=self.wallet,
            amount=Decimal("33.34"),
            payment_date=date(2026, 5, 20),
        )

        self.wallet.refresh_from_db()
        may_stmt.refresh_from_db()

        self.assertEqual(self.wallet.current_balance, Decimal("4966.66"))
        self.assertEqual(may_stmt.status, CreditCardStatement.Status.PAID)
        self.assertEqual(get_card_used_limit(self.card), Decimal("66.66"))

        # Despesa de Maio continua sendo 33,34 (pagamento de fatura NÃO duplicou despesa)
        may_flow_after_payment = get_period_flow_totals(self.user, 2026, 5)
        self.assertEqual(may_flow_after_payment["expense"], Decimal("33.34"))
        self._assert_all_ledger_entries_balanced()

    def test_purchase_above_available_limit_is_blocked(self):
        with self.assertRaises(ValidationError):
            register_card_purchase(
                user=self.user,
                credit_card=self.card,
                category=self.category,
                description="Compra Acima do Limite",
                total_amount=Decimal("3500.00"),
                purchase_date=date(2026, 6, 1),
            )

    def test_reversing_card_purchase_updates_statement_total(self):
        tx = register_card_purchase(
            user=self.user,
            credit_card=self.card,
            category=self.category,
            description="Compra Estornada",
            total_amount=Decimal("400.00"),
            purchase_date=date(2026, 7, 3),
        )[0]
        reverse_settled_transaction(tx=tx, reversal_date=date(2026, 7, 4))

        stmt = CreditCardStatement.objects.get(pk=tx.statement_id)
        self.assertEqual(stmt.total_amount, Decimal("0.00"))
        self.assertEqual(get_card_used_limit(self.card), Decimal("0.00"))
        self._assert_all_ledger_entries_balanced()

    def test_user_isolation_on_credit_cards(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("credit_cards:detail", args=[self.card.pk]))
        self.assertEqual(response.status_code, 404)
