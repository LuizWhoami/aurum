from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods
from .forms import WalletCreateForm, WalletUpdateForm
from .models import Wallet
from .selectors import get_consolidated_balance, get_user_wallets
from .services import create_wallet, update_wallet


@require_GET
def wallet_list_view(request):
    wallets = get_user_wallets(request.user, include_archived=True)
    consolidated_balance = get_consolidated_balance(request.user)
    return render(
        request,
        "wallets/wallet_list.html",
        {
            "wallets": wallets,
            "consolidated_balance": consolidated_balance,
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
    try:
        wallet.delete()
        messages.success(request, "Carteira excluída com sucesso.")
    except ProtectedError:
        messages.error(request, "Não é possível excluir uma carteira vinculada a lançamentos ou regras.")
    return redirect("wallets:list")
