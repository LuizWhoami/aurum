from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from .models import User, UserProfile


class AurumAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(
            attrs={
                "class": "aurum-input",
                "placeholder": "voce@exemplo.com",
                "autocomplete": "email",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "aurum-input",
                "placeholder": "••••••••••",
                "autocomplete": "current-password",
            }
        ),
    )


class UserRegistrationForm(forms.Form):
    full_name = forms.CharField(
        label="Nome completo",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "aurum-input",
                "placeholder": "Ex.: Ana Clara Mendes",
                "autocomplete": "name",
            }
        ),
    )
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(
            attrs={
                "class": "aurum-input",
                "placeholder": "voce@exemplo.com",
                "autocomplete": "email",
            }
        ),
    )
    password1 = forms.CharField(
        label="Senha (mínimo 10 caracteres)",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "aurum-input",
                "placeholder": "Crie uma senha forte",
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Confirme a senha",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "aurum-input",
                "placeholder": "Repita a senha",
                "autocomplete": "new-password",
            }
        ),
    )
    lgpd_consent = forms.BooleanField(
        label="Li e concordo com o tratamento dos meus dados financeiros pessoais conforme a LGPD.",
        required=True,
        widget=forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
    )

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Já existe uma conta cadastrada com este e-mail.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "As senhas informadas não coincidem.")
            else:
                temp_user = User(
                    email=cleaned.get("email", ""),
                    full_name=cleaned.get("full_name", ""),
                )
                validate_password(p1, user=temp_user)
        return cleaned


class UserProfileSettingsForm(forms.ModelForm):
    full_name = forms.CharField(
        label="Nome completo",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "aurum-input"}),
    )

    class Meta:
        model = UserProfile
        fields = ["currency", "timezone", "month_start_day", "privacy_hide_values"]
        widgets = {
            "currency": forms.Select(attrs={"class": "aurum-input"}),
            "timezone": forms.TextInput(attrs={"class": "aurum-input"}),
            "month_start_day": forms.NumberInput(attrs={"class": "aurum-input", "min": 1, "max": 28}),
            "privacy_hide_values": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
        }

    def __init__(self, *args, user: User, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields["full_name"].initial = user.full_name

    def save(self, commit: bool = True) -> UserProfile:
        profile = super().save(commit=False)
        self.user.full_name = self.cleaned_data["full_name"].strip()
        if commit:
            self.user.save(update_fields=["full_name", "updated_at"])
            profile.save()
        return profile


class AurumPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "aurum-input"


class AccountDeleteForm(forms.Form):
    confirm_password = forms.CharField(
        label="Digite sua senha atual para confirmar a exclusão permanente",
        strip=False,
        widget=forms.PasswordInput(attrs={"class": "aurum-input", "placeholder": "Sua senha atual"}),
    )

    def __init__(self, *args, user: User, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_confirm_password(self) -> str:
        password = self.cleaned_data["confirm_password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("Senha incorreta. A exclusão foi cancelada.")
        return password
