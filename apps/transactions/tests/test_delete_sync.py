from datetime import date
from decimal import Decimal
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from apps.accounts.services import register_user
from apps.categories.models import Category
from apps.credit_cards.models import CreditCardStatement
from apps.credit_cards.selectors import get_card_used_limit, get_total_open_invoices
from apps.credit_cards.services import (
    create_credit_card,
    pay_credit_card_statement,
    register_card_purchase,
)
from apps.transactions.models import LedgerEntry, LedgerLine, Transaction
from apps.transactions.services import create_transaction
from apps.wallets.selectors import get_consolidated_balance
from apps.wallets.services import create_wallet


class TransactionDeleteSyncTests(TestCase):
    def setUp(self):
        self.user = register_user(email="del@aurum.local", full_name="Titular Delete", password="Password#1234", lgpd_accepted=True)
        self.other_user = register_user(email="otherdel@aurum.local", full_name="Other", password="Password#1234", lgpd_accepted=True)
        self.wallet_a = create_wallet(user=self.user, name="Conta Corrente", wallet_type="CHECKING", initial_balance=Decimal("2000.00"))
        self.wallet_b = create_wallet(user=self.user, name="Reserva", wallet_type="SAVINGS", initial_balance=Decimal("1000.00"))
        self.expense_cat = Category.objects.filter(user=self.user, flow_type=Category.FlowType.EXPENSE).first()
        self.income_cat = Category.objects.filter(user=self.user, flow_type=Category.FlowType.INCOME).first()
        self.card = create_credit_card(
            user=self.user,
            name="Cartão Gold",
            brand="VISA",
            last_four_digits="4321",
            credit_limit=Decimal("5000.00"),
            closing_day=10,
            due_day=20,
            default_payment_wallet=self.wallet_a,
        )
        self.client.force_login(self.user)

    def _assert_ledger_balanced(self):
        for entry in LedgerEntry.objects.filter(user=self.user):
            agg = LedgerLine.objects.filter(entry=entry).aggregate(d=Sum("debit"), c=Sum("credit"))
            self.assertEqual(agg["d"], agg["c"])

    def test_delete_wallet_expense_income_and_transfer_updates_balances(self):
        tx_exp = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=Decimal("350.00"),
            description="Mercado",
            competence_date=date(2026, 8, 5),
            due_date=date(2026, 8, 5),
            wallet=self.wallet_a,
            category=self.expense_cat,
        )
        tx_trf = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.TRANSFER,
            status=Transaction.Status.SETTLED,
            amount=Decimal("500.00"),
            description="Aporte Reserva",
            competence_date=date(2026, 8, 6),
            due_date=date(2026, 8, 6),
            wallet=self.wallet_a,
            destination_wallet=self.wallet_b,
        )

        self.wallet_a.refresh_from_db()
        self.wallet_b.refresh_from_db()
        self.assertEqual(self.wallet_a.current_balance, Decimal("1150.00"))
        self.assertEqual(self.wallet_b.current_balance, Decimal("1500.00"))

        # Excluir despesa -> saldo da conta A sobe para 1500,00
        res1 = self.client.post(reverse("transactions:delete", args=[tx_exp.pk]))
        self.assertEqual(res1.status_code, 302)
        self.wallet_a.refresh_from_db()
        self.assertEqual(self.wallet_a.current_balance, Decimal("1500.00"))

        # Excluir transferência -> conta A volta a 2000,00 e conta B volta a 1000,00
        res2 = self.client.post(reverse("transactions:delete", args=[tx_trf.pk]))
        self.assertEqual(res2.status_code, 302)
        self.wallet_a.refresh_from_db()
        self.wallet_b.refresh_from_db()
        self.assertEqual(self.wallet_a.current_balance, Decimal("2000.00"))
        self.assertEqual(self.wallet_b.current_balance, Decimal("1000.00"))
        self.assertEqual(get_consolidated_balance(self.user), Decimal("3000.00"))
        self._assert_ledger_balanced()

    def test_delete_card_purchase_and_statement_payment_updates_card_and_wallet(self):
        txs = register_card_purchase(
            user=self.user,
            credit_card=self.card,
            category=self.expense_cat,
            description="Notebook",
            total_amount=Decimal("600.00"),
            purchase_date=date(2026, 9, 2),
            installments_count=2,
        )
        self.assertEqual(get_card_used_limit(self.card), Decimal("600.00"))
        self.assertEqual(get_total_open_invoices(self.user), Decimal("600.00"))

        # Pagar a 1ª fatura (300,00)
        stmt1 = txs[0].statement
        payment_tx = pay_credit_card_statement(
            user=self.user,
            statement=stmt1,
            wallet=self.wallet_a,
            amount=Decimal("300.00"),
            payment_date=date(2026, 9, 20),
        )
        self.wallet_a.refresh_from_db()
        self.assertEqual(self.wallet_a.current_balance, Decimal("1700.00"))
        self.assertEqual(get_card_used_limit(self.card), Decimal("300.00"))

        # Excluir o pagamento da fatura -> carteira volta a 2000,00 e fatura reabre
        self.client.post(reverse("transactions:delete", args=[payment_tx.pk]))
        self.wallet_a.refresh_from_db()
        stmt1.refresh_from_db()
        self.assertEqual(self.wallet_a.current_balance, Decimal("2000.00"))
        self.assertEqual(stmt1.paid_amount, Decimal("0.00"))
        self.assertEqual(get_card_used_limit(self.card), Decimal("600.00"))

        # Excluir todas as parcelas da compra -> limite utilizado volta a 0,00
        self.client.post(reverse("transactions:delete", args=[txs[0].pk]), {"scope": "all"})
        self.assertEqual(get_card_used_limit(self.card), Decimal("0.00"))
        self.assertEqual(get_total_open_invoices(self.user), Decimal("0.00"))
        self.assertEqual(CreditCardStatement.objects.filter(credit_card=self.card, total_amount__gt=0).count(), 0)
        self._assert_ledger_balanced()

    def test_cannot_delete_other_user_transaction(self):
        tx = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.INCOME,
            status=Transaction.Status.SETTLED,
            amount=Decimal("100.00"),
            description="Pix",
            competence_date=date(2026, 8, 10),
            due_date=date(2026, 8, 10),
            wallet=self.wallet_a,
            category=self.income_cat,
        )
        self.client.force_login(self.other_user)
        response = self.client.post(reverse("transactions:delete", args=[tx.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Transaction.objects.filter(pk=tx.pk).exists())
