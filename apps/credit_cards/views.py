from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.categories.services import seed_default_categories
from apps.transactions.models import Transaction
from .forms import CardPurchaseForm, CreditCardForm, StatementPaymentForm
from .models import CreditCard, CreditCardStatement
from .selectors import (
    get_card_statements,
    get_card_used_limit,
    get_total_open_invoices,
    get_user_cards_with_metrics,
)
from .services import (
    create_credit_card,
    delete_credit_card,
    delete_credit_card_statement,
    pay_credit_card_statement,
    register_card_purchase,
)


@require_GET
def card_list_view(request):
    cards_data = get_user_cards_with_metrics(request.user)
    total_open_invoices = get_total_open_invoices(request.user)
    confirm_delete_card_id = request.session.pop("confirm_delete_card_id", None)
    return render(
        request,
        "credit_cards/card_list.html",
        {
            "cards_data": cards_data,
            "total_open_invoices": total_open_invoices,
            "confirm_delete_card_id": confirm_delete_card_id,
        },
    )


@require_http_methods(["GET", "POST"])
def card_create_view(request):
    form = CreditCardForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            create_credit_card(
                user=request.user,
                name=form.cleaned_data["name"],
                brand=form.cleaned_data["brand"],
                last_four_digits=form.cleaned_data["last_four_digits"],
                credit_limit=form.cleaned_data["credit_limit"],
                closing_day=form.cleaned_data["closing_day"],
                due_day=form.cleaned_data["due_day"],
                default_payment_wallet=form.cleaned_data["default_payment_wallet"],
                color=form.cleaned_data["color"],
            )
            messages.success(request, "Cartão de crédito cadastrado com sucesso.")
            return redirect("credit_cards:list")
        except ValidationError as exc:
            form.add_error(None, exc.message)

    return render(request, "credit_cards/card_form.html", {"form": form, "is_edit": False})


@require_http_methods(["GET", "POST"])
def card_update_view(request, pk):
    card = get_object_or_404(CreditCard, pk=pk, user=request.user)
    form = CreditCardForm(request.POST or None, instance=card, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        if hasattr(card, "ledger_account"):
            card.ledger_account.name = f"Cartão: {card.name}"
            card.ledger_account.save(update_fields=["name", "updated_at"])
        messages.success(request, "Cartão atualizado com sucesso.")
        return redirect("credit_cards:detail", pk=card.pk)

    return render(request, "credit_cards/card_form.html", {"form": form, "card": card, "is_edit": True})


@require_GET
def card_detail_view(request, pk):
    card = get_object_or_404(CreditCard, pk=pk, user=request.user)
    statements = get_card_statements(card)
    used_limit = get_card_used_limit(card)
    available_limit = max(0, card.credit_limit - used_limit)

    selected_statement_id = request.GET.get("statement")
    active_statement = None
    if selected_statement_id:
        active_statement = statements.filter(pk=selected_statement_id).first()
    if not active_statement:
        active_statement = statements.first()

    statement_transactions = []
    payment_form = None
    if active_statement:
        statement_transactions = (
            Transaction.objects.filter(
                user=request.user,
                statement=active_statement,
                tx_type__in=[Transaction.TxType.EXPENSE, Transaction.TxType.REVERSAL],
            )
            .select_related("category", "installment_plan")
            .order_by("-competence_date", "-created_at")
        )
        if active_statement.remaining_amount > 0:
            payment_form = StatementPaymentForm(
                user=request.user,
                initial={
                    "wallet": card.default_payment_wallet_id,
                    "amount": f"{active_statement.remaining_amount:.2f}".replace(".", ","),
                },
            )

    confirm_delete_statement_id = request.session.pop("confirm_delete_statement_id", None)

    return render(
        request,
        "credit_cards/card_detail.html",
        {
            "card": card,
            "statements": statements,
            "active_statement": active_statement,
            "statement_transactions": statement_transactions,
            "payment_form": payment_form,
            "used_limit": used_limit,
            "available_limit": available_limit,
            "confirm_delete_statement_id": confirm_delete_statement_id,
        },
    )


@require_http_methods(["GET", "POST"])
def card_purchase_create_view(request):
    seed_default_categories(request.user)
    initial_card = request.GET.get("card")
    form = CardPurchaseForm(
        request.POST or None,
        user=request.user,
        initial={"credit_card": initial_card} if initial_card else None,
    )

    if request.method == "POST" and form.is_valid():
        try:
            txs = register_card_purchase(
                user=request.user,
                credit_card=form.cleaned_data["credit_card"],
                category=form.cleaned_data["category"],
                description=form.cleaned_data["description"],
                total_amount=form.cleaned_data["total_amount"],
                purchase_date=form.cleaned_data["purchase_date"],
                installments_count=form.cleaned_data["installments_count"],
                notes=form.cleaned_data["notes"],
                idempotency_key=form.cleaned_data["idempotency_key"],
            )
            count = len(txs)
            if count > 1:
                messages.success(request, f"Compra parcelada em {count}x lançada nas respectivas faturas.")
            else:
                messages.success(request, "Compra no cartão registrada na fatura correspondente.")
            return redirect("credit_cards:detail", pk=form.cleaned_data["credit_card"].pk)
        except ValidationError as exc:
            form.add_error(None, exc.message)

    return render(request, "credit_cards/purchase_form.html", {"form": form})


@require_POST
def statement_pay_view(request, pk):
    statement = get_object_or_404(CreditCardStatement, pk=pk, user=request.user)
    form = StatementPaymentForm(request.POST, user=request.user)
    if form.is_valid():
        try:
            pay_credit_card_statement(
                user=request.user,
                statement=statement,
                wallet=form.cleaned_data["wallet"],
                amount=form.cleaned_data["amount"],
                payment_date=form.cleaned_data["payment_date"],
            )
            messages.success(request, "Pagamento de fatura registrado e conciliado sem duplicidade.")
        except ValidationError as exc:
            messages.error(request, exc.message)
    else:
        messages.error(request, "Dados inválidos para pagamento da fatura.")

    return redirect(f"/cartoes/{statement.credit_card_id}/?statement={statement.pk}")


@login_required
@require_POST
def card_delete_view(request, pk):
    card = get_object_or_404(CreditCard, pk=pk, user=request.user)
    has_links = (
        CreditCardStatement.objects.filter(credit_card=card).exists()
        or Transaction.objects.filter(credit_card=card).exists()
    )
    confirmed = request.POST.get("confirm_delete") == "1"

    if has_links and not confirmed:
        request.session["confirm_delete_card_id"] = str(card.pk)
        messages.error(
            request,
            f"Não é possível excluir o cartão \"{card.name}\" sem confirmação porque ele possui compras ou faturas vinculadas. Você realmente quer apagar este cartão e seus registros?",
        )
        return redirect("credit_cards:list")

    try:
        delete_credit_card(card=card)
        messages.success(request, "Cartão de crédito excluído com sucesso.")
    except ValidationError as exc:
        msg = exc.messages[0] if exc.messages else str(exc)
        messages.error(request, msg)
    return redirect("credit_cards:list")


@login_required
@require_POST
def statement_delete_view(request, pk):
    statement = get_object_or_404(CreditCardStatement, pk=pk, user=request.user)
    card_id = statement.credit_card_id
    has_links = Transaction.objects.filter(statement=statement).exists()
    confirmed = request.POST.get("confirm_delete") == "1"

    if has_links and not confirmed:
        request.session["confirm_delete_statement_id"] = str(statement.pk)
        messages.error(
            request,
            f"Não é possível excluir a fatura {statement.reference_month.strftime('%m/%Y')} sem confirmação porque ela possui lançamentos ou pagamentos vinculados. Você realmente quer apagar esta fatura?",
        )
        return redirect(f"/cartoes/{card_id}/?statement={statement.pk}")

    try:
        delete_credit_card_statement(statement=statement)
        messages.success(request, "Fatura excluída com sucesso.")
    except ValidationError as exc:
        msg = exc.messages[0] if exc.messages else str(exc)
        messages.error(request, msg)
    return redirect(f"/cartoes/{card_id}/")
