import uuid
from decimal import Decimal
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.accounts.services import register_user
from apps.categories.models import Category
from apps.transactions.models import LedgerEntry, LedgerLine, Transaction
from apps.transactions.selectors import get_ledger_account_balance, get_period_flow_totals
from apps.transactions.services import (
    create_transaction,
    reverse_settled_transaction,
    settle_pending_transaction,
)
from apps.wallets.services import create_wallet


class TransactionsAndLedgerEngineTests(TestCase):
    def setUp(self):
        self.user = register_user(email="tx@aurum.local", full_name="User Tx", password="Password#1234", lgpd_accepted=True)
        self.other_user = register_user(email="other@aurum.local", full_name="Other", password="Password#1234", lgpd_accepted=True)
        self.w_checking = create_wallet(user=self.user, name="Conta Corrente", wallet_type="CHECKING", initial_balance=Decimal("1000.00"))
        self.w_savings = create_wallet(user=self.user, name="Poupança", wallet_type="SAVINGS", initial_balance=Decimal("500.00"))
        self.cat_income = Category.objects.filter(user=self.user, flow_type=Category.FlowType.INCOME).first()
        self.cat_expense = Category.objects.filter(user=self.user, flow_type=Category.FlowType.EXPENSE).first()
        self.today = timezone.localdate()

    def _assert_all_ledger_entries_balanced(self):
        for entry in LedgerEntry.objects.filter(user=self.user):
            agg = LedgerLine.objects.filter(entry=entry).aggregate(d=Sum("debit"), c=Sum("credit"))
            self.assertEqual(agg["d"], agg["c"], f"Assento desbalanceado: {entry.reference_code}")

    def test_income_expense_and_transfer_ledger_consistency(self):
        # 1. Receita de 3000,00
        create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.INCOME,
            status=Transaction.Status.SETTLED,
            amount=Decimal("3000.00"),
            description="Salário",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_income,
        )
        # 2. Despesa de 450,50
        create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=Decimal("450.50"),
            description="Mercado",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_expense,
        )
        # 3. Transferência de 800,00 (não deve entrar como receita nem despesa)
        create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.TRANSFER,
            status=Transaction.Status.SETTLED,
            amount=Decimal("800.00"),
            description="Reserva mensal",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            destination_wallet=self.w_savings,
        )

        self.w_checking.refresh_from_db()
        self.w_savings.refresh_from_db()

        # 1000 + 3000 - 450.50 - 800 = 2749.50
        self.assertEqual(self.w_checking.current_balance, Decimal("2749.50"))
        # 500 + 800 = 1300.00
        self.assertEqual(self.w_savings.current_balance, Decimal("1300.00"))

        self.assertEqual(get_ledger_account_balance(self.w_checking.ledger_account), Decimal("2749.50"))
        self.assertEqual(get_ledger_account_balance(self.w_savings.ledger_account), Decimal("1300.00"))

        totals = get_period_flow_totals(self.user, self.today.year, self.today.month)
        self.assertEqual(totals["income"], Decimal("3000.00"))
        self.assertEqual(totals["expense"], Decimal("450.50"))
        self.assertEqual(totals["net_result"], Decimal("2549.50"))
        self._assert_all_ledger_entries_balanced()

    def test_pending_transaction_only_affects_balance_after_settlement(self):
        pending_tx = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.PENDING,
            amount=Decimal("200.00"),
            description="Conta de Luz Agendada",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_expense,
        )
        self.w_checking.refresh_from_db()
        self.assertEqual(self.w_checking.current_balance, Decimal("1000.00"))

        settle_pending_transaction(tx=pending_tx)
        self.w_checking.refresh_from_db()
        self.assertEqual(self.w_checking.current_balance, Decimal("800.00"))
        self._assert_all_ledger_entries_balanced()

    def test_reversal_preserves_history_and_restores_exact_balance(self):
        tx = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=Decimal("120.00"),
            description="Compra duplicada",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_expense,
        )
        reversal = reverse_settled_transaction(tx=tx)

        tx.refresh_from_db()
        self.w_checking.refresh_from_db()

        self.assertEqual(tx.status, Transaction.Status.REVERSED)
        self.assertEqual(reversal.tx_type, Transaction.TxType.REVERSAL)
        self.assertEqual(self.w_checking.current_balance, Decimal("1000.00"))
        self.assertEqual(get_ledger_account_balance(self.w_checking.ledger_account), Decimal("1000.00"))

        totals = get_period_flow_totals(self.user, self.today.year, self.today.month)
        self.assertEqual(totals["expense"], Decimal("0.00"))
        self._assert_all_ledger_entries_balanced()

    def test_idempotency_key_prevents_duplicate_creation(self):
        idem_key = uuid.uuid4()
        tx1 = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=Decimal("99.90"),
            description="Assinatura",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_expense,
            idempotency_key=idem_key,
        )
        tx2 = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=Decimal("99.90"),
            description="Assinatura",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_expense,
            idempotency_key=idem_key,
        )
        self.assertEqual(tx1.id, tx2.id)
        self.w_checking.refresh_from_db()
        self.assertEqual(self.w_checking.current_balance, Decimal("900.10"))

    def test_user_isolation_on_transaction_detail_and_reversal(self):
        tx = create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.INCOME,
            status=Transaction.Status.SETTLED,
            amount=Decimal("500.00"),
            description="Privado",
            competence_date=self.today,
            due_date=self.today,
            wallet=self.w_checking,
            category=self.cat_income,
        )
        self.client.force_login(self.other_user)
        res_detail = self.client.get(reverse("transactions:detail", args=[tx.pk]))
        res_reverse = self.client.post(reverse("transactions:reverse", args=[tx.pk]))
        self.assertEqual(res_detail.status_code, 404)
        self.assertEqual(res_reverse.status_code, 404)
