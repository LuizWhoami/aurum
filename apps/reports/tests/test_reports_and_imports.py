from decimal import Decimal
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from apps.accounts.services import register_user
from apps.reports.models import ImportBatch
from apps.reports.selectors import get_analytical_report
from apps.reports.services import import_statement_file
from apps.transactions.models import Transaction
from apps.wallets.services import create_wallet

class Phase6ReportsAndImportsTests(TestCase):
    def setUp(self):
        self.user = register_user(email="fase6@aurum.local", full_name="Titular Fase6", password="Password#1234", lgpd_accepted=True)
        self.other_user = register_user(email="intruder6@aurum.local", full_name="Intruder6", password="Password#1234", lgpd_accepted=True)
        self.wallet = create_wallet(user=self.user, name="Conta Principal", wallet_type="CHECKING", initial_balance=Decimal("1000.00"))
        self.client.force_login(self.user)

    def test_csv_import_deduplication_and_wallet_balance(self):
        csv_body = "data;descricao;valor\n10/11/2026;Salário Empresa;5000,00\n12/11/2026;Supermercado Central;-350,40\n".encode("utf-8")
        f1 = SimpleUploadedFile("extrato.csv", csv_body, content_type="text/csv")
        b1 = import_statement_file(user=self.user, wallet=self.wallet, uploaded_file=f1, file_format=ImportBatch.FileFormat.CSV)
        self.assertEqual(b1.imported_count, 2)
        self.assertEqual(b1.duplicate_count, 0)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.current_balance, Decimal("5649.60"))

        f2 = SimpleUploadedFile("extrato.csv", csv_body, content_type="text/csv")
        b2 = import_statement_file(user=self.user, wallet=self.wallet, uploaded_file=f2, file_format=ImportBatch.FileFormat.CSV)
        self.assertEqual(b2.imported_count, 0)
        self.assertEqual(b2.duplicate_count, 2)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 2)

    def test_ofx_import_with_fitid_deduplication(self):
        ofx_body = (
            b"<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>"
            b"<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261115<TRNAMT>-120.00<FITID>TX9988<MEMO>Posto Combustivel</STMTTRN>"
            b"</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>"
        )
        b1 = import_statement_file(user=self.user, wallet=self.wallet, uploaded_file=SimpleUploadedFile("banco.ofx", ofx_body), file_format=ImportBatch.FileFormat.OFX)
        b2 = import_statement_file(user=self.user, wallet=self.wallet, uploaded_file=SimpleUploadedFile("banco.ofx", ofx_body), file_format=ImportBatch.FileFormat.OFX)
        self.assertEqual(b1.imported_count, 1)
        self.assertEqual(b2.duplicate_count, 1)

    def test_analytical_report_and_csv_export(self):
        csv_body = "data;descricao;valor\n05/11/2026;Freela Python;2000,00\n08/11/2026;Internet Fibra;-150,00\n".encode("utf-8")
        import_statement_file(user=self.user, wallet=self.wallet, uploaded_file=SimpleUploadedFile("nov.csv", csv_body), file_format=ImportBatch.FileFormat.CSV)
        report = get_analytical_report(self.user, 2026, 11)
        self.assertEqual(report["total_income"], Decimal("2000.00"))
        self.assertEqual(report["total_expense"], Decimal("150.00"))
        self.assertTrue(report["ledger_balanced"])

        resp = self.client.get(reverse("reports:export_csv") + "?scope=all")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Freela Python", resp.content.decode("utf-8"))

        self.client.force_login(self.other_user)
        other_resp = self.client.get(reverse("reports:export_csv") + "?scope=all")
        self.assertNotIn("Freela Python", other_resp.content.decode("utf-8"))
