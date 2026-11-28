from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.core.money import ZERO
from .forms import DebtForm, DebtPaymentForm
from .models import Debt
from .selectors import get_debts_summary
from .services import create_debt, register_debt_payment

@require_GET
def debt_list_view(request):
    return render(request, "debts/debt_list.html", {"summary": get_debts_summary(request.user)})

@require_http_methods(["GET", "POST"])
def debt_create_view(request):
    form = DebtForm(request.POST or None, is_edit=False)
    if request.method == "POST" and form.is_valid():
        try:
            debt = create_debt(
                user=request.user, name=form.cleaned_data["name"], creditor=form.cleaned_data["creditor"],
                debt_type=form.cleaned_data["debt_type"], original_amount=form.cleaned_data["original_amount"],
                current_balance=form.cleaned_data["current_balance"], interest_rate_monthly=form.cleaned_data["interest_rate_monthly"],
                total_installments=form.cleaned_data["total_installments"], paid_installments=form.cleaned_data["paid_installments"],
                due_day=form.cleaned_data["due_day"], start_date=form.cleaned_data["start_date"], notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Dívida cadastrada com sucesso.")
            return redirect("debts:detail", pk=debt.pk)
        except ValidationError as exc:
            form.add_error(None, exc.message)
    return render(request, "debts/debt_form.html", {"form": form, "is_edit": False})

@require_http_methods(["GET", "POST"])
def debt_update_view(request, pk):
    debt = get_object_or_404(Debt, pk=pk, user=request.user)
    form = DebtForm(request.POST or None, instance=debt, is_edit=True)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        if updated.current_balance == ZERO:
            updated.status = Debt.Status.PAID_OFF
        updated.save()
        messages.success(request, "Dívida atualizada com sucesso.")
        return redirect("debts:detail", pk=debt.pk)
    return render(request, "debts/debt_form.html", {"form": form, "debt": debt, "is_edit": True})

@require_GET
def debt_detail_view(request, pk):
    debt = get_object_or_404(Debt, pk=pk, user=request.user)
    payments = debt.payments.select_related("wallet", "transaction").all()
    payment_form = DebtPaymentForm(user=request.user) if debt.current_balance > ZERO else None
    return render(request, "debts/debt_detail.html", {"debt": debt, "payments": payments, "payment_form": payment_form})

@require_POST
def debt_pay_view(request, pk):
    debt = get_object_or_404(Debt, pk=pk, user=request.user)
    form = DebtPaymentForm(request.POST, user=request.user)
    if form.is_valid():
        try:
            register_debt_payment(
                user=request.user, debt=debt, wallet=form.cleaned_data["wallet"],
                principal_paid=form.cleaned_data["principal_paid"], interest_paid=form.cleaned_data.get("interest_paid") or ZERO,
                payment_date=form.cleaned_data["payment_date"], category=form.cleaned_data["category"],
                installment_paid=form.cleaned_data["installment_paid"], notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Pagamento registrado, saldo devedor abatido e lançado na carteira.")
        except ValidationError as exc:
            messages.error(request, exc.message)
    else:
        messages.error(request, "Verifique os valores informados para o pagamento.")
    return redirect("debts:detail", pk=debt.pk)

@require_POST
def debt_delete_view(request, pk):
    debt = get_object_or_404(Debt, pk=pk, user=request.user)
    debt.delete()
    messages.success(request, "Registro de dívida excluído.")
    return redirect("debts:list")
