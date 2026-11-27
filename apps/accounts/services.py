from django.db import transaction
from django.utils import timezone
from .models import User, UserProfile


@transaction.atomic
def register_user(*, email: str, full_name: str, password: str, lgpd_accepted: bool) -> User:
    """Cria usuário, perfil financeiro padrão e carimba aceite LGPD de forma atômica."""
    if not lgpd_accepted:
        raise ValueError("O aceite dos termos de privacidade (LGPD) é obrigatório.")

    user = User.objects.create_user(
        email=email,
        full_name=full_name,
        password=password,
        lgpd_consent_at=timezone.now(),
    )
    UserProfile.objects.create(user=user)
    return user


def ensure_user_profile(user: User) -> UserProfile:
    """Garante que qualquer usuário (inclusive criado via createsuperuser) tenha perfil."""
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def export_user_personal_data(user: User) -> dict:
    """Gera pacote estruturado de portabilidade de dados pessoais conforme LGPD."""
    profile = ensure_user_profile(user)
    return {
        "exported_at": timezone.now().isoformat(),
        "platform": "AURUM",
        "account": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "created_at": user.created_at.isoformat(),
            "last_login": user.last_login.isoformat() if user.last_login else None,
            "lgpd_consent_at": user.lgpd_consent_at.isoformat() if user.lgpd_consent_at else None,
        },
        "preferences": {
            "currency": profile.currency,
            "timezone": profile.timezone,
            "month_start_day": profile.month_start_day,
            "privacy_hide_values": profile.privacy_hide_values,
        },
    }


@transaction.atomic
def delete_user_account(user: User) -> None:
    """Executa exclusão definitiva da conta e dados associados (Direito ao Esquecimento LGPD)."""
    user.delete()
