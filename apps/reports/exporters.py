import csv
import io
from apps.transactions.models import Transaction

def build_transactions_csv(user, year: int | None = None, month: int | None = None) -> str:
    qs = Transaction.objects.filter(user=user).select_related("wallet", "credit_card", "category", "category__parent").order_by("-competence_date", "-created_at")
    if year and month:
        qs = qs.filter(competence_date__year=year, competence_date__month=month)

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["Competencia", "Liquidacao", "Tipo", "Status", "Descricao", "Categoria", "Conta_Cartao", "Valor_BRL", "Observacoes"])
    for tx in qs:
        cat_label = str(tx.category) if tx.category else ""
        origin = tx.wallet.name if tx.wallet else (tx.credit_card.name if tx.credit_card else "")
        signed = -tx.amount if tx.tx_type == Transaction.TxType.EXPENSE else tx.amount
        val_str = f"{signed:.2f}".replace(".", ",")
        writer.writerow([
            tx.competence_date.strftime("%d/%m/%Y"),
            tx.settlement_date.strftime("%d/%m/%Y") if tx.settlement_date else "",
            tx.get_tx_type_display(),
            tx.get_status_display(),
            tx.description,
            cat_label,
            origin,
            val_str,
            tx.notes,
        ])
    return buf.getvalue()
