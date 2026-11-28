from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.categories.services import seed_default_categories
from apps.wallets.selectors import get_user_wallets
from .forms import TransactionCreateForm
from .models import Transaction
from .selectors import get_filtered_transactions, get_period_flow_totals
from .services import (
    create_transaction,
    delete_transaction,
    reverse_settled_transaction,
    settle_pending_transaction,
)


@require_GET
def transaction_list_view(request):
    today = timezone.localdate()
    year = request.session.get("aurum_year", today.year)
    month = request.session.get("aurum_month", today.month)

    filters = {
        "tx_type": request.GET.get("tx_type", "").strip(),
        "status": request.GET.get("status", "").strip(),
        "wallet": request.GET.get("wallet", "").strip(),
        "date_from": request.GET.get("date_from", "").strip(),
        "date_to": request.GET.get("date_to", "").strip(),
        "q": request.GET.get("q", "").strip(),
    }

    qs = get_filtered_transactions(request.user, filters)
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    totals = get_period_flow_totals(request.user, year=year, month=month)
    wallets = get_user_wallets(request.user, include_archived=True)

    return render(
        request,
        "transactions/transaction_list.html",
        {
            "page_obj": page_obj,
            "totals": totals,
            "selected_year": year,
            "selected_month": month,
            "filters": filters,
            "tx_types": Transaction.TxType.choices,
            "status_choices": Transaction.Status.choices,
            "wallets": wallets,
        },
    )


@require_http_methods(["GET", "POST"])
def transaction_create_view(request):
    seed_default_categories(request.user)
    initial_type = request.GET.get("type", Transaction.TxType.EXPENSE)
    if initial_type not in dict(Transaction.TxType.choices):
        initial_type = Transaction.TxType.EXPENSE

    form = TransactionCreateForm(
        request.POST or None,
        user=request.user,
        initial={"tx_type": initial_type},
    )

    if request.method == "POST" and form.is_valid():
        try:
            create_transaction(
                user=request.user,
                tx_type=form.cleaned_data["tx_type"],
                status=form.cleaned_data["status"],
                amount=form.cleaned_data["amount"],
                description=form.cleaned_data["description"],
                competence_date=form.cleaned_data["competence_date"],
                due_date=form.cleaned_data["due_date"],
                settlement_date=form.cleaned_data["settlement_date"],
                wallet=form.cleaned_data["wallet"],
                destination_wallet=form.cleaned_data["destination_wallet"],
                category=form.cleaned_data["category"],
                notes=form.cleaned_data["notes"],
                idempotency_key=form.cleaned_data["idempotency_key"],
            )
            messages.success(request, "Lançamento registrado e conciliado no Livro-Razão.")
            return redirect("transactions:list")
        except ValidationError as exc:
            form.add_error(None, exc.message)

    return render(request, "transactions/transaction_form.html", {"form": form})


@require_GET
def transaction_detail_view(request, pk):
    tx = get_object_or_404(
        Transaction.objects.select_related(
            "wallet",
            "destination_wallet",
            "category",
            "credit_card",
            "statement",
            "installment_plan",
            "reversed_transaction",
            "ledger_entry",
        ).prefetch_related("ledger_entry__lines__ledger_account"),
        pk=pk,
        user=request.user,
    )
    return render(request, "transactions/transaction_detail.html", {"tx": tx})


@require_POST
def transaction_settle_view(request, pk):
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    try:
        settle_pending_transaction(tx=tx)
        messages.success(request, "Lançamento efetivado e saldo atualizado.")
    except ValidationError as exc:
        messages.error(request, exc.message)
    return redirect("transactions:detail", pk=tx.pk)


@require_POST
def transaction_reverse_view(request, pk):
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    try:
        reversal = reverse_settled_transaction(tx=tx)
        messages.success(request, "Estorno contábil registrado com sucesso.")
        return redirect("transactions:detail", pk=reversal.pk)
    except ValidationError as exc:
        messages.error(request, exc.message)
        return redirect("transactions:detail", pk=tx.pk)


@require_POST
def transaction_delete_view(request, pk):
    tx = get_object_or_404(Transaction, pk=pk, user=request.user)
    delete_all = request.POST.get("scope") == "all"
    try:
        removed_count = delete_transaction(user=request.user, tx=tx, delete_all_installments=delete_all)
        if removed_count > 1:
            messages.success(request, f"{removed_count} parcelas excluídas. Saldos, faturas e Livro-Razão atualizados.")
        else:
            messages.success(request, "Lançamento excluído. Saldos, faturas e Livro-Razão atualizados.")
    except ValidationError as exc:
        messages.error(request, exc.message)
        return redirect("transactions:detail", pk=tx.pk)

    next_url = request.POST.get("next", "").strip()
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("transactions:list")
