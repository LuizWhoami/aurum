from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.money import ZERO, quantize_money
from apps.transactions.models import LedgerAccount, LedgerEntry, LedgerLine
from apps.transactions.services import _generate_ref_code, ensure_wallet_ledger_account, get_or_create_system_ledger_account
from apps.wallets.models import Wallet
from .models import InvestmentAsset, InvestmentOperation

@transaction.atomic
def create_asset(*, user, name: str, asset_class: str, ticker: str = "", institution: str = "", quantity: Decimal = Decimal("1"), average_price: Decimal = ZERO, current_price: Decimal | None = None, wallet: Wallet | None = None, notes: str = "") -> InvestmentAsset:
    clean_qty = Decimal(quantity or Decimal("1")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    clean_avg = Decimal(average_price or ZERO).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    if clean_qty <= Decimal("0") or clean_avg < Decimal("0"):
        raise ValidationError("Quantidade deve ser positiva e preço médio não pode ser negativo.")
    clean_cur_price = Decimal(current_price).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if current_price is not None else clean_avg
    invested = quantize_money(clean_qty * clean_avg)
    cur_val = quantize_money(clean_qty * clean_cur_price)
    asset = InvestmentAsset.objects.create(
        user=user, ticker=ticker.strip().upper(), name=name.strip(), asset_class=asset_class,
        institution=institution.strip(), quantity=clean_qty, average_price=clean_avg,
        current_price=clean_cur_price, invested_amount=invested, current_value=cur_val, notes=notes.strip(),
    )
    if invested > ZERO:
        InvestmentOperation.objects.create(
            user=user, asset=asset, op_type=InvestmentOperation.OpType.BUY,
            operation_date=timezone.localdate(), quantity=clean_qty, unit_price=clean_avg,
            total_amount=invested, wallet=wallet, notes="Posição inicial cadastrada",
        )
        if wallet is not None:
            _post_investment_wallet_ledger(user=user, wallet=wallet, asset=asset, amount=invested, direction="OUT", entry_date=timezone.localdate(), label="Aporte Inicial")
    return asset

def _post_investment_wallet_ledger(*, user, wallet: Wallet, asset: InvestmentAsset, amount: Decimal, direction: str, entry_date: date, label: str) -> None:
    if wallet.user_id != user.id or wallet.is_archived:
        raise ValidationError("Carteira inválida para movimentação de investimento.")
    locked_wallet = Wallet.objects.select_for_update().get(pk=wallet.pk, user=user)
    wallet_ledger = ensure_wallet_ledger_account(locked_wallet)
    entry = LedgerEntry.objects.create(user=user, reference_code=_generate_ref_code(), entry_date=entry_date, description=f"{label}: {asset.name}"[:200])
    if direction == "OUT":
        inv_ledger = get_or_create_system_ledger_account(user=user, account_class=LedgerAccount.AccountClass.ASSET, name="Carteira de Investimentos")
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=inv_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=ZERO, credit=amount),
        ])
        locked_wallet.current_balance = quantize_money(locked_wallet.current_balance - amount)
    elif direction == "IN_SELL":
        inv_ledger = get_or_create_system_ledger_account(user=user, account_class=LedgerAccount.AccountClass.ASSET, name="Carteira de Investimentos")
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=inv_ledger, debit=ZERO, credit=amount),
        ])
        locked_wallet.current_balance = quantize_money(locked_wallet.current_balance + amount)
    elif direction == "IN_DIVIDEND":
        rev_ledger = get_or_create_system_ledger_account(user=user, account_class=LedgerAccount.AccountClass.REVENUE, name="Receitas de Investimentos")
        LedgerLine.objects.bulk_create([
            LedgerLine(entry=entry, ledger_account=wallet_ledger, debit=amount, credit=ZERO),
            LedgerLine(entry=entry, ledger_account=rev_ledger, debit=ZERO, credit=amount),
        ])
        locked_wallet.current_balance = quantize_money(locked_wallet.current_balance + amount)
    locked_wallet.save(update_fields=["current_balance", "updated_at"])

@transaction.atomic
def register_investment_operation(*, user, asset: InvestmentAsset, op_type: str, total_amount: Decimal, operation_date: date | None = None, quantity: Decimal | None = None, unit_price: Decimal | None = None, wallet: Wallet | None = None, notes: str = "") -> InvestmentOperation:
    locked_asset = InvestmentAsset.objects.select_for_update().get(pk=asset.pk, user=user)
    clean_total = quantize_money(total_amount)
    if clean_total <= ZERO:
        raise ValidationError("O valor da operação deve ser maior que zero.")
    clean_qty = Decimal(quantity or ZERO).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    clean_unit = Decimal(unit_price or ZERO).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    eff_date = operation_date or timezone.localdate()

    if op_type == InvestmentOperation.OpType.BUY:
        locked_asset.invested_amount = quantize_money(locked_asset.invested_amount + clean_total)
        locked_asset.current_value = quantize_money(locked_asset.current_value + clean_total)
        if clean_qty > ZERO:
            locked_asset.quantity = (locked_asset.quantity + clean_qty).quantize(Decimal("0.000001"))
        if locked_asset.quantity > ZERO:
            locked_asset.average_price = (locked_asset.invested_amount / locked_asset.quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            locked_asset.current_price = clean_unit if clean_unit > ZERO else (locked_asset.current_value / locked_asset.quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        if wallet is not None:
            _post_investment_wallet_ledger(user=user, wallet=wallet, asset=locked_asset, amount=clean_total, direction="OUT", entry_date=eff_date, label="Aporte Investimento")
    elif op_type == InvestmentOperation.OpType.SELL:
        if clean_total > locked_asset.current_value:
            raise ValidationError("O valor do resgate excede a posição atual do ativo.")
        ratio = clean_total / locked_asset.current_value if locked_asset.current_value > ZERO else Decimal("1")
        cost_cut = quantize_money(locked_asset.invested_amount * ratio)
        locked_asset.invested_amount = max(ZERO, quantize_money(locked_asset.invested_amount - cost_cut))
        locked_asset.current_value = max(ZERO, quantize_money(locked_asset.current_value - clean_total))
        if clean_qty > ZERO:
            locked_asset.quantity = max(Decimal("0"), (locked_asset.quantity - clean_qty).quantize(Decimal("0.000001")))
        if wallet is not None:
            _post_investment_wallet_ledger(user=user, wallet=wallet, asset=locked_asset, amount=clean_total, direction="IN_SELL", entry_date=eff_date, label="Resgate Investimento")
    elif op_type == InvestmentOperation.OpType.DIVIDEND:
        if wallet is not None:
            _post_investment_wallet_ledger(user=user, wallet=wallet, asset=locked_asset, amount=clean_total, direction="IN_DIVIDEND", entry_date=eff_date, label="Provento Investimento")
    elif op_type == InvestmentOperation.OpType.VALUATION:
        locked_asset.current_value = clean_total
        if locked_asset.quantity > ZERO:
            locked_asset.current_price = (clean_total / locked_asset.quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    else:
        raise ValidationError("Tipo de operação inválido.")

    locked_asset.save(update_fields=["quantity", "average_price", "current_price", "invested_amount", "current_value", "updated_at"])
    return InvestmentOperation.objects.create(
        user=user, asset=locked_asset, op_type=op_type, operation_date=eff_date,
        quantity=clean_qty, unit_price=clean_unit, total_amount=clean_total, wallet=wallet, notes=notes.strip(),
    )
