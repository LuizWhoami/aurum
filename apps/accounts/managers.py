from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """Gerenciador de usuários autenticado via e-mail."""

    use_in_migrations = True

    def _create_user(self, email: str, full_name: str, password: str | None, **extra_fields):
        if not email:
            raise ValueError("O endereço de e-mail é obrigatório.")
        if not full_name:
            raise ValueError("O nome completo é obrigatório.")

        normalized_email = self.normalize_email(email).lower()
        user = self.model(email=normalized_email, full_name=full_name.strip(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, full_name: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, full_name, password, **extra_fields)

    def create_superuser(self, email: str, full_name: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superusuário deve possuir is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusuário deve possuir is_superuser=True.")

        return self._create_user(email, full_name, password, **extra_fields)
