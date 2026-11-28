from datetime import date
from decimal import Decimal
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from apps.accounts.services import register_user
from apps.investments.models import InvestmentAsset, InvestmentOperation
from apps.investments.services import create_asset, register_investment_operation
from apps.recurrences.models import RecurringRule
from apps.recurrences.selectors import get_financial_forecast
from apps.recurrences.services import create_recurring_rule, generate_due_recurrences
from apps.transactions.models import LedgerEntry, LedgerLine, Transaction
from apps.wallets.services import create_wallet

class Phase5InvestmentsRecurrencesTests(TestCase):
    def setUp(self):
        self.user = register_user(email="fase5@aurum.local", full_name="Titular Fase5", password="Password#1234", lgpd_accepted=True)
        self.other_user = register_user(email="intruder5@aurum.local", full_name="Intruder5", password="Password#1234", lgpd_accepted=True)
        self.wallet = create_wallet(user=self.user, name="Conta Invest", wallet_type="CHECKING", initial_balance=Decimal("15000.00"))
        self.client.force_login(self.user)

    def _assert_all_ledger_entries_balanced(self):
        for entry in LedgerEntry.objects.filter(user=self.user):
            agg = LedgerLine.objects.filter(entry=entry).aggregate(d=Sum("debit"), c=Sum("credit"))
            self.assertEqual(agg["d"], agg["c"])

    def test_investment_buy_valuation_dividend_and_sell(self):
        asset = create_asset(user=self.user, ticker="HGLG11", name="CSHG Logística", asset_class=InvestmentAsset.AssetClass.REITS, quantity=Decimal("10"), average_price=Decimal("160.00"), wallet=self.wallet)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.current_balance, Decimal("13400.00"))
        register_investment_operation(user=self.user, asset=asset, op_type=InvestmentOperation.OpType.VALUATION, total_amount=Decimal("1800.00"))
        asset.refresh_from_db()
        self.assertEqual(asset.gain_loss_amount, Decimal("200.00"))
        register_investment_operation(user=self.user, asset=asset, op_type=InvestmentOperation.OpType.DIVIDEND, total_amount=Decimal("11.00"), wallet=self.wallet)
        register_investment_operation(user=self.user, asset=asset, op_type=InvestmentOperation.OpType.SELL, total_amount=Decimal("900.00"), quantity=Decimal("5"), wallet=self.wallet)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.current_balance, Decimal("14311.00"))
        self._assert_all_ledger_entries_balanced()

    def test_recurrence_idempotency_and_forecast_net_worth(self):
        create_recurring_rule(user=self.user, title="Salário", tx_type=RecurringRule.FlowType.INCOME, amount=Decimal("5000.00"), frequency=RecurringRule.Frequency.MONTHLY, start_date=date(2026, 11, 5), wallet=self.wallet, auto_settle=True)
        create_recurring_rule(user=self.user, title="Aluguel", tx_type=RecurringRule.FlowType.EXPENSE, amount=Decimal("2000.00"), frequency=RecurringRule.Frequency.MONTHLY, start_date=date(2026, 11, 10), wallet=self.wallet, auto_settle=False)
        first_run = generate_due_recurrences(user=self.user, up_to_date=date(2026, 11, 27))
        second_run = generate_due_recurrences(user=self.user, up_to_date=date(2026, 11, 27))
        self.assertEqual(first_run, 2)
        self.assertEqual(second_run, 0)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 2)
        forecast = get_financial_forecast(self.user, months=3)
        self.assertEqual(len(forecast["buckets"]), 3)
        self._assert_all_ledger_entries_balanced()

    def test_cross_user_isolation(self):
        asset = create_asset(user=self.user, name="Tesouro Privado", asset_class=InvestmentAsset.AssetClass.FIXED_INCOME, quantity=Decimal("1"), average_price=Decimal("1000.00"))
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(reverse("investments:detail", args=[asset.pk])).status_code, 404)
