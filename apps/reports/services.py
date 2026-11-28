from django.core.exceptions import ValidationError
from django.db import transaction
from apps.categories.models import Category
from apps.core.money import ZERO
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction
from apps.wallets.models import Wallet
from .importers import compute_import_hash, decode_statement_bytes, parse_csv_rows, parse_ofx_rows
from .models import ImportBatch

def _resolve_fallback_category(user, flow_type: str, user_categories: list[Category]) -> Category:
    existing = next((c for c in user_categories if c.flow_type == flow_type), None)
    if existing:
        return existing
    name = "Outras Receitas" if flow_type == Category.FlowType.INCOME else "Outras Despesas"
    cat, _ = Category.objects.get_or_create(
        user=user,
        flow_type=flow_type,
        parent=None,
        name=name,
        defaults={"is_active": True},
    )
    user_categories.append(cat)
    return cat

def _match_category(categories: list[Category], flow_type: str, description: str) -> Category | None:
    desc_low = description.lower()
    for cat in categories:
        if cat.flow_type == flow_type and len(cat.name) >= 4 and cat.name.lower() in desc_low:
            return cat
    return None

@transaction.atomic
def import_statement_file(*, user, wallet: Wallet, uploaded_file, file_format: str, default_expense_category: Category | None = None, default_income_category: Category | None = None) -> ImportBatch:
    if wallet.user_id != user.id or wallet.is_archived:
        raise ValidationError("Carteira inválida para importação.")

    raw_bytes = uploaded_file.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise ValidationError("O arquivo excede o limite máximo de 5 MB.")

    text = decode_statement_bytes(raw_bytes)
    if file_format == ImportBatch.FileFormat.OFX:
        rows, error_count = parse_ofx_rows(text)
    else:
        rows, error_count = parse_csv_rows(text)

    if not rows and error_count == 0:
        raise ValidationError("Nenhum lançamento válido encontrado no arquivo enviado.")

    user_categories = list(Category.objects.filter(user=user, is_active=True))
    imported_count = 0
    duplicate_count = 0

    for item in rows:
        signed_amt = item["amount"]
        tx_hash = compute_import_hash(
            user_id=user.id, wallet_id=wallet.id, tx_date=item["date"],
            signed_amount=signed_amt, description=item["description"], unique_ref=item["unique_ref"],
        )
        if Transaction.objects.filter(user=user, import_hash=tx_hash).exists():
            duplicate_count += 1
            continue

        if signed_amt > ZERO:
            tx_type = Transaction.TxType.INCOME
            cat = (
                _match_category(user_categories, Category.FlowType.INCOME, item["description"])
                or default_income_category
                or _resolve_fallback_category(user, Category.FlowType.INCOME, user_categories)
            )
        else:
            tx_type = Transaction.TxType.EXPENSE
            cat = (
                _match_category(user_categories, Category.FlowType.EXPENSE, item["description"])
                or default_expense_category
                or _resolve_fallback_category(user, Category.FlowType.EXPENSE, user_categories)
            )

        create_transaction(
            user=user, tx_type=tx_type, status=Transaction.Status.SETTLED, amount=abs(signed_amt),
            description=item["description"], competence_date=item["date"], due_date=item["date"],
            settlement_date=item["date"], wallet=wallet, category=cat, import_hash=tx_hash,
            notes=f"Importado de {uploaded_file.name}"[:250],
        )
        imported_count += 1

    return ImportBatch.objects.create(
        user=user, file_name=uploaded_file.name[:255], file_format=file_format, wallet=wallet,
        total_rows=len(rows) + error_count, imported_count=imported_count,
        duplicate_count=duplicate_count, error_count=error_count,
    )
