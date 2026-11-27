import json
from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import User
from apps.accounts.services import register_user


class AccountsAuthAndLgpdTests(TestCase):
    def setUp(self):
        self.password = "SenhaForte#2026"
        self.user = register_user(
            email="titular@aurum.local",
            full_name="Titular Aurum",
            password=self.password,
            lgpd_accepted=True,
        )

    def test_unauthenticated_user_redirected_to_login(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_login_and_logout_flow(self):
        login_res = self.client.post(
            reverse("accounts:login"),
            {"username": "titular@aurum.local", "password": self.password},
        )
        self.assertRedirects(login_res, reverse("core:home"))

        logout_res = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(logout_res, reverse("accounts:login"))

    def test_register_creates_user_and_profile(self):
        res = self.client.post(
            reverse("accounts:register"),
            {
                "full_name": "Novo Investidor",
                "email": "novo@aurum.local",
                "password1": "SenhaSegura@999",
                "password2": "SenhaSegura@999",
                "lgpd_consent": True,
            },
        )
        self.assertRedirects(res, reverse("core:home"))
        created = User.objects.get(email="novo@aurum.local")
        self.assertIsNotNone(created.lgpd_consent_at)
        self.assertEqual(created.profile.currency, "BRL")

    def test_lgpd_export_returns_valid_json_for_authenticated_user(self):
        self.client.force_login(self.user)
        res = self.client.get(reverse("accounts:export_lgpd"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/json; charset=utf-8")
        data = json.loads(res.content.decode("utf-8"))
        self.assertEqual(data["account"]["email"], "titular@aurum.local")

    def test_lgpd_delete_account_removes_user_permanently(self):
        self.client.force_login(self.user)
        res = self.client.post(
            reverse("accounts:delete_account"),
            {"confirm_password": self.password},
        )
        self.assertRedirects(res, reverse("accounts:login"))
        self.assertFalse(User.objects.filter(email="titular@aurum.local").exists())
