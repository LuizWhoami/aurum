from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from apps.accounts.services import register_user
from apps.categories.models import Category
from apps.categories.services import delete_or_archive_category
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction
from apps.wallets.services import create_wallet


class CategoryHierarchyAndProtectionTests(TestCase):
    def setUp(self):
        self.user = register_user(email="cat@aurum.local", full_name="User Cat", password="Password#1234", lgpd_accepted=True)

    def test_seed_categories_created_on_registration(self):
        self.assertTrue(Category.objects.filter(user=self.user, flow_type=Category.FlowType.INCOME).exists())
        self.assertTrue(Category.objects.filter(user=self.user, flow_type=Category.FlowType.EXPENSE).exists())

    def test_category_with_transactions_is_archived_instead_of_deleted(self):
        wallet = create_wallet(user=self.user, name="Carteira", wallet_type="CHECKING", initial_balance=Decimal("500.00"))
        cat = Category.objects.filter(user=self.user, flow_type=Category.FlowType.EXPENSE, parent__isnull=False).first()
        today = timezone.localdate()

        create_transaction(
            user=self.user,
            tx_type=Transaction.TxType.EXPENSE,
            status=Transaction.Status.SETTLED,
            amount=Decimal("45.00"),
            description="Almoço",
            competence_date=today,
            due_date=today,
            wallet=wallet,
            category=cat,
        )

        outcome = delete_or_archive_category(cat)
        self.assertEqual(outcome, "archived")
        cat.refresh_from_db()
        self.assertFalse(cat.is_active)
