from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP
import re

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def quantize_money(value: Decimal | int | str) -> Decimal:
    """Converte e arredonda um valor monetário para exatamente 2 casas decimais."""
    if isinstance(value, float):
        raise TypeError("Valores float são proibidos em operações financeiras do AURUM.")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Valor monetário inválido: {value!r}") from exc
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_brl_decimal(raw: str) -> Decimal:
    """
    Interpreta strings monetárias em formato brasileiro ('1.234,56' ou 'R$ 1.234,56')
    ou padrão internacional ('1234.56') retornando Decimal quantizado.
    """
    if isinstance(raw, Decimal):
        return quantize_money(raw)
    if not isinstance(raw, str):
        raise ValueError("Entrada monetária deve ser string ou Decimal.")

    cleaned = re.sub(r"[R$\s]", "", raw.strip())
    if not cleaned:
        raise ValueError("Valor monetário vazio.")

    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")

    return quantize_money(cleaned)


def format_brl(value: Decimal | None, symbol: str = "R$") -> str:
    """Formata um Decimal no padrão monetário brasileiro (ex.: R$ 1.250,90)."""
    if value is None:
        value = ZERO
    amount = quantize_money(value)
    is_negative = amount < ZERO
    abs_amount = abs(amount)

    integer_part, decimal_part = f"{abs_amount:.2f}".split(".")
    grouped_int = f"{int(integer_part):,}".replace(",", ".")
    prefix = f"-{symbol} " if is_negative else f"{symbol} "
    return f"{prefix}{grouped_int},{decimal_part}"


def split_installments(total: Decimal, count: int) -> list[Decimal]:
    """
    Divide um valor total em `count` parcelas exatas sem perda de centavos.
    Qualquer diferença residual de arredondamento é alocada na 1ª parcela.
    """
    if count < 1:
        raise ValueError("O número de parcelas deve ser maior ou igual a 1.")
    total_q = quantize_money(total)
    if total_q <= ZERO:
        raise ValueError("O valor total para parcelamento deve ser positivo.")

    base = (total_q / Decimal(count)).quantize(CENT, rounding=ROUND_DOWN)
    remainder = total_q - (base * count)
    first = base + remainder
    return [first] + [base for _ in range(count - 1)]
