from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from apps.core.models import TimeStampedModel
from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """Modelo customizado de usuário com login via e-mail e registro de consentimento LGPD."""

    email = models.EmailField("E-mail", unique=True, db_index=True)
    full_name = models.CharField("Nome completo", max_length=150)
    is_staff = models.BooleanField("Equipe administrativa", default=False)
    is_active = models.BooleanField("Ativo", default=True)
    lgpd_consent_at = models.DateTimeField("Consentimento LGPD em", null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}>"

    @property
    def short_name(self) -> str:
        parts = self.full_name.strip().split()
        return parts[0] if parts else self.email

    @property
    def initials(self) -> str:
        parts = [p[0].upper() for p in self.full_name.strip().split() if p]
        if len(parts) >= 2:
            return f"{parts[0]}{parts[-1]}"
        return parts[0] if parts else "AU"


class UserProfile(TimeStampedModel):
    """Preferências financeiras e de privacidade vinculadas ao usuário."""

    class Currency(models.TextChoices):
        BRL = "BRL", "Real Brasileiro (R$)"
        USD = "USD", "Dólar Americano (US$)"
        EUR = "EUR", "Euro (€)"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Usuário",
    )
    currency = models.CharField(
        "Moeda padrão",
        max_length=3,
        choices=Currency.choices,
        default=Currency.BRL,
    )
    timezone = models.CharField(
        "Fuso horário",
        max_length=50,
        default="America/Sao_Paulo",
    )
    month_start_day = models.PositiveSmallIntegerField(
        "Dia de virada do mês financeiro",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(28)],
    )
    privacy_hide_values = models.BooleanField(
        "Modo privacidade (ocultar valores)",
        default=False,
    )

    class Meta:
        verbose_name = "Perfil Financeiro"
        verbose_name_plural = "Perfis Financeiros"

    def __str__(self) -> str:
        return f"Perfil de {self.user.email}"
