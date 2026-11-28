from decimal import Decimal
from django.db.models import Case, DecimalField, Q, QuerySet, Sum, Value, When
from apps.core.money import ZERO
from .models import LedgerAccount, LedgerLine, Transaction


def get_filtered_transactions(user, filters: dict) -> QuerySet[Transaction]:
    qs = (
        Transaction.objects.filter(user=user)
        .select_related("wallet", "destination_wallet", "category", "category__parent", "reversed_transaction")
    )

    tx_type = filters.get("tx_type")
    if tx_type:
        qs = qs.filter(tx_type=tx_type)

    status = filters.get("status")
    if status:
        qs = qs.filter(status=status)

    wallet_id = filters.get("wallet")
    if wallet_id:
        qs = qs.filter(Q(wallet_id=wallet_id) | Q(destination_wallet_id=wallet_id))

    category_id = filters.get("category")
    if category_id:
        qs = qs.filter(Q(category_id=category_id) | Q(category__parent_id=category_id))

    date_from = filters.get("date_from")
    if date_from:
        qs = qs.filter(competence_date__gte=date_from)

    date_to = filters.get("date_to")
    if date_to:
        qs = qs.filter(competence_date__lte=date_to)

    search = (filters.get("q") or "").strip()
    if search:
        qs = qs.filter(Q(description__icontains=search) | Q(notes__icontains=search))

    return qs.order_by("-competence_date", "-created_at")


def get_period_flow_totals(user, year: int, month: int) -> dict[str, Decimal]:
    """
    Calcula receitas e despesas efetivadas na competência informada.
    Exclui transferências, lançamentos estornados e lançamentos de estorno.
    """
    agg = Transaction.objects.filter(
        user=user,
        status=Transaction.Status.SETTLED,
        competence_date__year=year,
        competence_date__month=month,
    ).aggregate(
        income=Sum(
            Case(
                When(tx_type=Transaction.TxType.INCOME, then="amount"),
                default=Value(ZERO),
                output_field=DecimalField(max_digits=15, decimal_places=2),
            )
        ),
        expense=Sum(
            Case(
                When(tx_type=Transaction.TxType.EXPENSE, then="amount"),
                default=Value(ZERO),
                output_field=DecimalField(max_digits=15, decimal_places=2),
            )
        ),
    )
    income = agg["income"] or ZERO
    expense = agg["expense"] or ZERO
    return {
        "income": income,
        "expense": expense,
        "net_result": income - expense,
    }


def get_ledger_account_balance(ledger_account: LedgerAccount) -> Decimal:
    """Calcula o saldo líquido diretamente das partidas imutáveis do Livro-Razão."""
    agg = LedgerLine.objects.filter(ledger_account=ledger_account).aggregate(
        total_debit=Sum("debit"),
        total_credit=Sum("credit"),
    )
    debit = agg["total_debit"] or ZERO
    credit = agg["total_credit"] or ZERO
    return debit - credit
