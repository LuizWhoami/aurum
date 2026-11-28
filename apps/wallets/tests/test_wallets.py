from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from apps.accounts.services import register_user
from apps.transactions.selectors import get_ledger_account_balance
from apps.wallets.services import create_wallet


class WalletAndLedgerSyncTests(TestCase):
    def setUp(self):
        self.user_a = register_user(email="a@aurum.local", full_name="User A", password="Password#1234", lgpd_accepted=True)
        self.user_b = register_user(email="b@aurum.local", full_name="User B", password="Password#1234", lgpd_accepted=True)

    def test_create_wallet_creates_balanced_opening_ledger_entry(self):
        wallet = create_wallet(
            user=self.user_a,
            name="Conta Corrente",
            wallet_type="CHECKING",
            initial_balance=Decimal("2500.75"),
        )
        self.assertEqual(wallet.current_balance, Decimal("2500.75"))
        self.assertEqual(get_ledger_account_balance(wallet.ledger_account), Decimal("2500.75"))

    def test_user_cannot_edit_other_user_wallet(self):
        wallet_a = create_wallet(user=self.user_a, name="Cofre A", wallet_type="SAVINGS", initial_balance=Decimal("100.00"))
        self.client.force_login(self.user_b)
        response = self.client.get(reverse("wallets:update", args=[wallet_a.pk]))
        self.assertEqual(response.status_code, 404)
