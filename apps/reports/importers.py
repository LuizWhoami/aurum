import csv
import hashlib
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from apps.core.money import ZERO, quantize_money

def decode_statement_bytes(raw_bytes: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")

def parse_flexible_date(raw: str) -> date | None:
    clean = (raw or "").strip()
    if not clean:
        return None
    digits = re.match(r"^(\d{8})", clean)
    if digits and len(clean) >= 8 and clean[:8].isdigit():
        try:
            return datetime.strptime(digits.group(1), "%Y%m%d").date()
        except ValueError:
            pass
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(clean[:10], fmt).date()
        except ValueError:
            continue
    return None

def parse_flexible_amount(raw: str) -> Decimal | None:
    clean = (raw or "").strip().replace("R$", "").replace(" ", "")
    if not clean:
        return None
    if "," in clean and "." in clean:
        if clean.rfind(",") > clean.rfind("."):
            clean = clean.replace(".", "").replace(",", ".")
        else:
            clean = clean.replace(",", "")
    elif "," in clean:
        clean = clean.replace(",", ".")
    try:
        return quantize_money(Decimal(clean))
    except InvalidOperation:
        return None

def compute_import_hash(*, user_id, wallet_id, tx_date: date, signed_amount: Decimal, description: str, unique_ref: str = "") -> str:
    norm_desc = re.sub(r"\s+", " ", (description or "").strip().lower())
    payload = f"{user_id}|{wallet_id}|{tx_date.isoformat()}|{signed_amount:.2f}|{norm_desc}|{unique_ref}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def parse_csv_rows(text: str) -> tuple[list[dict], int]:
    sample = text[:2048]
    delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    parsed = []
    errors = 0
    seen_counter: dict[tuple, int] = {}
    for row in reader:
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        raw_date = norm.get("data") or norm.get("competencia") or norm.get("competência") or norm.get("date") or norm.get("data_competencia") or norm.get("dt") or ""
        raw_desc = norm.get("descricao") or norm.get("descrição") or norm.get("historico") or norm.get("histórico") or norm.get("memo") or norm.get("description") or norm.get("title") or ""
        raw_val = norm.get("valor") or norm.get("valor_brl") or norm.get("amount") or norm.get("value") or ""
        raw_type = (norm.get("tipo") or norm.get("type") or "").lower()

        tx_date = parse_flexible_date(raw_date)
        amount = parse_flexible_amount(raw_val)
        if not tx_date or amount is None or amount == ZERO or not raw_desc:
            errors += 1
            continue
        if raw_type in ("d", "debito", "débito", "despesa", "expense", "saida", "saída") and amount > ZERO:
            amount = -amount
        elif raw_type in ("c", "credito", "crédito", "receita", "income", "entrada") and amount < ZERO:
            amount = abs(amount)

        key = (tx_date, amount, raw_desc.lower())
        occ = seen_counter.get(key, 0) + 1
        seen_counter[key] = occ
        parsed.append({"date": tx_date, "amount": amount, "description": raw_desc[:200], "unique_ref": f"csv-{occ}"})
    return parsed, errors

def parse_ofx_rows(text: str) -> tuple[list[dict], int]:
    blocks = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", text, flags=re.IGNORECASE | re.DOTALL)
    parsed = []
    errors = 0
    seen_counter: dict[tuple, int] = {}
    for blk in blocks:
        dt_m = re.search(r"<DTPOSTED>\s*([^\r\n<]+)", blk, flags=re.IGNORECASE)
        amt_m = re.search(r"<TRNAMT>\s*([^\r\n<]+)", blk, flags=re.IGNORECASE)
        fit_m = re.search(r"<FITID>\s*([^\r\n<]+)", blk, flags=re.IGNORECASE)
        memo_m = re.search(r"<MEMO>\s*([^\r\n<]+)", blk, flags=re.IGNORECASE)
        name_m = re.search(r"<NAME>\s*([^\r\n<]+)", blk, flags=re.IGNORECASE)

        tx_date = parse_flexible_date(dt_m.group(1) if dt_m else "")
        amount = parse_flexible_amount(amt_m.group(1) if amt_m else "")
        desc = ((memo_m.group(1) if memo_m else "") or (name_m.group(1) if name_m else "")).strip() or "Lançamento OFX"
        fitid = (fit_m.group(1).strip() if fit_m else "")

        if not tx_date or amount is None or amount == ZERO:
            errors += 1
            continue
        if fitid:
            ref = f"fitid:{fitid}"
        else:
            key = (tx_date, amount, desc.lower())
            occ = seen_counter.get(key, 0) + 1
            seen_counter[key] = occ
            ref = f"ofx-{occ}"
        parsed.append({"date": tx_date, "amount": amount, "description": desc[:200], "unique_ref": ref})
    return parsed, errors
