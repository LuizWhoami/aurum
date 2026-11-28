from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from apps.recurrences.models import RecurringRule
from apps.transactions.models import LedgerAccount, LedgerLine, Transaction
from .forms import WalletCreateForm, WalletUpdateForm
from .models import Wallet
from .selectors import get_consolidated_balance, get_user_wallets
from .services import create_wallet, delete_wallet, update_wallet


def _wallet_has_links(wallet: Wallet) -> bool:
    has_transactions = Transaction.objects.filter(
        Q(wallet=wallet) | Q(destination_wallet=wallet)
    ).exists()
    has_recurrences = RecurringRule.objects.filter(wallet=wallet).exists()
    source_ledger = LedgerAccount.objects.filter(user=wallet.user, wallet=wallet).first()
    has_ledger_lines = (
        LedgerLine.objects.filter(ledger_account=source_ledger).exists() if source_ledger else False
    )
    return has_transactions or has_recurrences or has_ledger_lines


@require_GET
def wallet_list_view(request):
    wallets = get_user_wallets(request.user, include_archived=True)
    consolidated_balance = get_consolidated_balance(request.user)
    confirm_delete_wallet_id = request.session.pop("confirm_delete_wallet_id", None)
    return render(
        request,
        "wallets/wallet_list.html",
        {
            "wallets": wallets,
            "consolidated_balance": consolidated_balance,
            "confirm_delete_wallet_id": confirm_delete_wallet_id,
        },
    )


@require_http_methods(["GET", "POST"])
def wallet_create_view(request):
    form = WalletCreateForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        create_wallet(
            user=request.user,
            name=form.cleaned_data["name"],
            wallet_type=form.cleaned_data["wallet_type"],
            institution=form.cleaned_data["institution"],
            initial_balance=form.cleaned_data["initial_balance"],
            include_in_net_worth=form.cleaned_data["include_in_net_worth"],
            color=form.cleaned_data["color"],
        )
        messages.success(request, "Carteira cadastrada e registrada no Livro-Razão.")
        return redirect("wallets:list")

    return render(request, "wallets/wallet_form.html", {"form": form, "is_edit": False})


@require_http_methods(["GET", "POST"])
def wallet_update_view(request, pk):
    wallet = get_object_or_404(Wallet, pk=pk, user=request.user)
    form = WalletUpdateForm(request.POST or None, instance=wallet, user=request.user)
    if request.method == "POST" and form.is_valid():
        update_wallet(
            wallet=wallet,
            name=form.cleaned_data["name"],
            wallet_type=form.cleaned_data["wallet_type"],
            institution=form.cleaned_data["institution"],
            include_in_net_worth=form.cleaned_data["include_in_net_worth"],
            color=form.cleaned_data["color"],
            is_archived=form.cleaned_data["is_archived"],
        )
        messages.success(request, "Carteira atualizada com sucesso.")
        return redirect("wallets:list")

    return render(
        request,
        "wallets/wallet_form.html",
        {"form": form, "wallet": wallet, "is_edit": True},
    )


@login_required
@require_POST
def wallet_delete_view(request, pk):
    wallet = get_object_or_404(Wallet, pk=pk, user=request.user)
    confirmed = request.POST.get("confirm_delete") == "1"

    if _wallet_has_links(wallet) and not confirmed:
        request.session["confirm_delete_wallet_id"] = str(wallet.pk)
        messages.error(
            request,
            f"Não é possível excluir uma carteira vinculada a lançamentos ou regras. Você realmente quer apagar a carteira \"{wallet.name}\"? Os vínculos serão transferidos para outra carteira.",
        )
        return redirect("wallets:list")

    target_wallet_id = request.POST.get("target_wallet")
    if target_wallet_id:
        target_wallet = get_object_or_404(Wallet, pk=target_wallet_id, user=request.user)
    else:
        target_wallet = (
            Wallet.objects.filter(user=request.user)
            .exclude(pk=wallet.pk)
            .order_by("is_archived", "name")
            .first()
        )

    try:
        delete_wallet(wallet=wallet, target_wallet=target_wallet)
        messages.success(request, "Carteira excluída com sucesso.")
    except (ValidationError, ProtectedError) as exc:
        msg = exc.messages[0] if isinstance(exc, ValidationError) and exc.messages else str(exc)
        messages.error(request, msg)
    return redirect("wallets:list")
