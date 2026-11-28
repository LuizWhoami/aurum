from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.core.money import quantize_money
from .forms import InvestmentAssetForm, InvestmentOperationForm
from .models import InvestmentAsset
from .selectors import get_portfolio_summary
from .services import create_asset, register_investment_operation

@require_GET
def asset_list_view(request):
    return render(request, "investments/asset_list.html", {"summary": get_portfolio_summary(request.user)})

@require_http_methods(["GET", "POST"])
def asset_create_view(request):
    form = InvestmentAssetForm(request.POST or None, user=request.user, is_edit=False)
    if request.method == "POST" and form.is_valid():
        try:
            asset = create_asset(
                user=request.user, ticker=form.cleaned_data["ticker"], name=form.cleaned_data["name"],
                asset_class=form.cleaned_data["asset_class"], institution=form.cleaned_data["institution"],
                quantity=form.cleaned_data["quantity"], average_price=form.cleaned_data["average_price"],
                current_price=form.cleaned_data.get("current_price"), wallet=form.cleaned_data.get("wallet"),
                notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Ativo cadastrado na carteira de investimentos.")
            return redirect("investments:detail", pk=asset.pk)
        except ValidationError as exc:
            form.add_error(None, exc.message)
    return render(request, "investments/asset_form.html", {"form": form, "is_edit": False})

@require_http_methods(["GET", "POST"])
def asset_update_view(request, pk):
    asset = get_object_or_404(InvestmentAsset, pk=pk, user=request.user)
    form = InvestmentAssetForm(request.POST or None, instance=asset, user=request.user, is_edit=True)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        cur_p = updated.current_price or updated.average_price
        updated.current_price = cur_p
        updated.invested_amount = quantize_money(updated.quantity * updated.average_price)
        updated.current_value = quantize_money(updated.quantity * cur_p)
        updated.save()
        messages.success(request, "Dados do ativo atualizados.")
        return redirect("investments:detail", pk=asset.pk)
    return render(request, "investments/asset_form.html", {"form": form, "asset": asset, "is_edit": True})

@require_GET
def asset_detail_view(request, pk):
    asset = get_object_or_404(InvestmentAsset, pk=pk, user=request.user)
    operations = asset.operations.select_related("wallet").all()
    op_form = InvestmentOperationForm(user=request.user)
    return render(request, "investments/asset_detail.html", {"asset": asset, "operations": operations, "op_form": op_form})

@require_POST
def asset_operation_view(request, pk):
    asset = get_object_or_404(InvestmentAsset, pk=pk, user=request.user)
    form = InvestmentOperationForm(request.POST, user=request.user)
    if form.is_valid():
        try:
            register_investment_operation(
                user=request.user, asset=asset, op_type=form.cleaned_data["op_type"],
                total_amount=form.cleaned_data["total_amount"], operation_date=form.cleaned_data["operation_date"],
                quantity=form.cleaned_data.get("quantity"), unit_price=form.cleaned_data.get("unit_price"),
                wallet=form.cleaned_data.get("wallet"), notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Operação registrada com sucesso.")
        except ValidationError as exc:
            messages.error(request, exc.message)
    else:
        messages.error(request, "Verifique os dados informados para a operação.")
    return redirect("investments:detail", pk=asset.pk)

@require_POST
def asset_delete_view(request, pk):
    asset = get_object_or_404(InvestmentAsset, pk=pk, user=request.user)
    asset.delete()
    messages.success(request, "Ativo removido da carteira.")
    return redirect("investments:list")
