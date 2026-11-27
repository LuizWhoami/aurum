from decimal import Decimal
from django.test import SimpleTestCase, TestCase
from apps.core.money import format_brl, parse_brl_decimal, quantize_money, split_installments
from apps.core.ratelimit import is_rate_limited


class MoneyPrecisionTests(SimpleTestCase):
    def test_rejects_float_inputs(self):
        with self.assertRaises(TypeError):
            quantize_money(10.55)

    def test_parse_brl_decimal_formats(self):
        self.assertEqual(parse_brl_decimal("R$ 1.234,56"), Decimal("1234.56"))
        self.assertEqual(parse_brl_decimal("450,90"), Decimal("450.90"))
        self.assertEqual(parse_brl_decimal("1250.00"), Decimal("1250.00"))

    def test_format_brl_positive_and_negative(self):
        self.assertEqual(format_brl(Decimal("15420.5")), "R$ 15.420,50")
        self.assertEqual(format_brl(Decimal("-89.90")), "-R$ 89,90")

    def test_split_installments_preserves_exact_total(self):
        parts = split_installments(Decimal("100.00"), 3)
        self.assertEqual(parts, [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")])
        self.assertEqual(sum(parts), Decimal("100.00"))


class RateLimitAndHealthzTests(TestCase):
    def test_rate_limit_blocks_after_threshold(self):
        for _ in range(3):
            self.assertFalse(is_rate_limited("test_login", "127.0.0.1", limit=3, period_seconds=60))
        self.assertTrue(is_rate_limited("test_login", "127.0.0.1", limit=3, period_seconds=60))

    def test_healthz_endpoint_returns_ok(self):
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "connected"})
