from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from apps.accounts.services import register_user
from apps.budgets.selectors import get_monthly_budget_overview
from apps.budgets.services import copy_previous_month_budgets, upsert_budget
from apps.categories.models import Category
from apps.debts.models import Debt
from apps.debts.services import create_debt, register_debt_payment
from apps.goals.models import FinancialGoal, GoalContribution
from apps.goals.services import create_goal, register_goal_movement
from apps.transactions.models import LedgerEntry, LedgerLine, Transaction
from apps.transactions.services import create_transaction, delete_transaction
from apps.wallets.services import create_wallet

class Phase4BudgetsGoalsDebtsTests(TestCase):
    def setUp(self):
        self.user = register_user(email="fase4@aurum.local", full_name="Titular Fase4", password="Password#1234", lgpd_accepted=True)
        self.other_user = register_user(email="intruder4@aurum.local", full_name="Intruder", password="Password#1234", lgpd_accepted=True)
        self.wallet = create_wallet(user=self.user, name="Conta Corrente", wallet_type="CHECKING", initial_balance=Decimal("10000.00"))
        self.expense_cat = Category.objects.filter(user=self.user, flow_type=Category.FlowType.EXPENSE, parent__isnull=True).first()
        self.client.force_login(self.user)

    def _assert_all_ledger_entries_balanced(self):
        for entry in LedgerEntry.objects.filter(user=self.user):
            agg = LedgerLine.objects.filter(entry=entry).aggregate(d=Sum("debit"), c=Sum("credit"))
            self.assertEqual(agg["d"], agg["c"])

    def test_budget_execution_threshold_and_copy_previous_month(self):
        upsert_budget(user=self.user, category=self.expense_cat, year=2026, month=10, planned_amount=Decimal("1000.00"), alert_threshold_pct=80)
        create_transaction(user=self.user, tx_type=Transaction.TxType.EXPENSE, status=Transaction.Status.SETTLED, amount=Decimal("850.00"), description="Despesa Orçamento", competence_date=date(2026, 10, 12), due_date=date(2026, 10, 12), wallet=self.wallet, category=self.expense_cat)
        overview = get_monthly_budget_overview(self.user, 2026, 10)
        self.assertEqual(overview["total_spent"], Decimal("850.00"))
        self.assertEqual(overview["items"][0]["status_code"], "WARNING")
        self.assertEqual(copy_previous_month_budgets(user=self.user, target_year=2026, target_month=11), 1)

    def test_goal_deposits_withdrawals_completion_and_ledger_balance(self):
        goal = create_goal(user=self.user, name="Reserva", purpose=FinancialGoal.Purpose.EMERGENCY, target_amount=Decimal("5000.00"), initial_amount=Decimal("1000.00"), linked_wallet=self.wallet)
        register_goal_movement(user=self.user, goal=goal, movement_type=GoalContribution.MovementType.DEPOSIT, amount=Decimal("4000.00"), wallet=self.wallet)
        goal.refresh_from_db()
        self.wallet.refresh_from_db()
        self.assertEqual(goal.status, FinancialGoal.Status.COMPLETED)
        self.assertEqual(self.wallet.current_balance, Decimal("6000.00"))
        register_goal_movement(user=self.user, goal=goal, movement_type=GoalContribution.MovementType.WITHDRAWAL, amount=Decimal("500.00"), wallet=self.wallet)
        goal.refresh_from_db()
        self.assertEqual(goal.status, FinancialGoal.Status.ACTIVE)
        self._assert_all_ledger_entries_balanced()
        with self.assertRaises(ValidationError):
            register_goal_movement(user=self.user, goal=goal, movement_type=GoalContribution.MovementType.WITHDRAWAL, amount=Decimal("9000.00"))

    def test_debt_amortization_payoff_and_transaction_delete_rollback(self):
        debt = create_debt(user=self.user, name="Empréstimo", original_amount=Decimal("3000.00"), current_balance=Decimal("2000.00"), total_installments=10, paid_installments=3)
        p1 = register_debt_payment(user=self.user, debt=debt, wallet=self.wallet, principal_paid=Decimal("1000.00"), interest_paid=Decimal("200.00"), payment_date=date(2026, 11, 5))
        debt.refresh_from_db()
        self.assertEqual(debt.current_balance, Decimal("1000.00"))
        delete_transaction(user=self.user, tx=p1.transaction)
        debt.refresh_from_db()
        self.assertEqual(debt.current_balance, Decimal("2000.00"))
        register_debt_payment(user=self.user, debt=debt, wallet=self.wallet, principal_paid=Decimal("2000.00"), interest_paid=Decimal("50.00"), payment_date=date(2026, 11, 10))
        debt.refresh_from_db()
        self.assertEqual(debt.status, Debt.Status.PAID_OFF)
        self._assert_all_ledger_entries_balanced()

    def test_cross_user_isolation(self):
        goal = create_goal(user=self.user, name="Meta Privada", purpose=FinancialGoal.Purpose.TRAVEL, target_amount=Decimal("2000.00"))
        debt = create_debt(user=self.user, name="Dívida Privada", original_amount=Decimal("1000.00"))
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(reverse("goals:detail", args=[goal.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("debts:detail", args=[debt.pk])).status_code, 404)
