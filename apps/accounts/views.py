import json
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.core.ratelimit import rate_limit
from .forms import (
    AccountDeleteForm,
    AurumAuthenticationForm,
    AurumPasswordChangeForm,
    UserProfileSettingsForm,
    UserRegistrationForm,
)
from .services import (
    delete_user_account,
    ensure_user_profile,
    export_user_personal_data,
    register_user,
)


@rate_limit(scope="accounts_login", limit=5, period_seconds=60)
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:home")

    form = AurumAuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        ensure_user_profile(user)
        login(request, user)
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("core:home")

    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


@rate_limit(scope="accounts_register", limit=5, period_seconds=60)
@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("core:home")

    form = UserRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = register_user(
            email=form.cleaned_data["email"],
            full_name=form.cleaned_data["full_name"],
            password=form.cleaned_data["password1"],
            lgpd_accepted=form.cleaned_data["lgpd_consent"],
        )
        login(request, user)
        messages.success(request, "Conta criada com sucesso. Bem-vindo ao AURUM.")
        return redirect("core:home")

    return render(request, "accounts/register.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "Sessão encerrada com segurança.")
    return redirect("accounts:login")


@require_http_methods(["GET", "POST"])
def profile_view(request):
    profile = ensure_user_profile(request.user)
    profile_form = UserProfileSettingsForm(instance=profile, user=request.user)
    password_form = AurumPasswordChangeForm(user=request.user)
    delete_form = AccountDeleteForm(user=request.user)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update_profile":
            profile_form = UserProfileSettingsForm(request.POST, instance=profile, user=request.user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Preferências pessoais atualizadas.")
                return redirect("accounts:profile")
        elif action == "change_password":
            password_form = AurumPasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Senha alterada com sucesso.")
                return redirect("accounts:profile")

    return render(
        request,
        "accounts/profile.html",
        {
            "profile_form": profile_form,
            "password_form": password_form,
            "delete_form": delete_form,
        },
    )


@require_POST
def toggle_privacy_view(request):
    profile = ensure_user_profile(request.user)
    profile.privacy_hide_values = not profile.privacy_hide_values
    profile.save(update_fields=["privacy_hide_values", "updated_at"])

    referer = request.META.get("HTTP_REFERER")
    if referer and url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        return redirect(referer)
    return redirect("core:home")


@require_GET
def export_lgpd_data_view(request):
    payload = export_user_personal_data(request.user)
    content = json.dumps(payload, indent=2, ensure_ascii=False)
    filename = f"aurum_dados_pessoais_{timezone.now().strftime('%Y%m%d_%H%M%S')}.json"

    response = HttpResponse(content, content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@require_POST
def delete_account_view(request):
    form = AccountDeleteForm(request.POST, user=request.user)
    if form.is_valid():
        user = request.user
        logout(request)
        delete_user_account(user)
        messages.success(request, "Sua conta e todos os dados associados foram excluídos permanentemente.")
        return redirect("accounts:login")

    messages.error(request, "Não foi possível excluir a conta. Verifique a senha informada.")
    return redirect("accounts:profile")
