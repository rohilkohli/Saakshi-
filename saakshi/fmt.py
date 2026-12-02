"""Pure formatting helpers: exact decimals, Indian digit grouping, digit-by-digit speech text."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

TWO_PLACES = Decimal("0.01")


def dstr(d: Optional[Decimal]) -> Optional[str]:
    """Exact, normalised decimal text: Decimal('5240.00') -> '5240', Decimal('52.40') -> '52.4'."""
    if d is None:
        return None
    if d == 0:
        return "0"
    return format(d.normalize(), "f")


def money(d: Decimal) -> Decimal:
    """Round to paise, half up (never banker's rounding for money)."""
    return d.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_indian(d: Decimal | int | str) -> str:
    """Indian digit grouping: 135454 -> '1,35,454'; 2585 -> '2,585'; keeps decimals if any."""
    dec = Decimal(str(d)) if not isinstance(d, Decimal) else d
    sign = "-" if dec < 0 else ""
    text = dstr(abs(dec)) or "0"
    int_part, _, frac = text.partition(".")
    if len(int_part) > 3:
        head, tail = int_part[:-3], int_part[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        int_part = ",".join(groups + [tail])
    return f"{sign}{int_part}" + (f".{frac}" if frac else "")


def inr(d: Decimal | int | str) -> str:
    """'₹1,35,454' (decimals only when present)."""
    return "₹" + format_indian(d)


def spell_digits(text: str) -> str:
    """Digit-by-digit text for speech: '5240' -> '5 2 4 0'; '52.4' -> '5 2 point 4'."""
    out: list[str] = []
    for ch in text:
        if ch.isdigit():
            out.append(ch)
        elif ch == ".":
            out.append("point")
        # commas, spaces and signs are dropped on purpose
    return " ".join(out)


def split_weight(total_kg: Decimal) -> tuple[Decimal, Decimal]:
    """Total kilograms -> (whole quintals, remaining kilograms). 5240 -> (52, 40)."""
    quintals = (total_kg // Decimal(100))
    kilo = total_kg - quintals * Decimal(100)
    return quintals, kilo


def weight_display(total_kg: Decimal) -> str:
    q, k = split_weight(total_kg)
    parts: list[str] = []
    if q:
        parts.append(f"{dstr(q)} quintal")
    if k or not q:
        parts.append(f"{dstr(k)} kilo")
    return " ".join(parts) + f" ({format_indian(total_kg)} kg)"


def weight_spoken(total_kg: Decimal) -> str:
    q, k = split_weight(total_kg)
    parts: list[str] = []
    if q:
        parts.append(f"{spell_digits(dstr(q) or '')} quintal")
    if k or not q:
        parts.append(f"{spell_digits(dstr(k) or '')} kilo")
    return " ".join(parts)


def rate_spoken(rate: Decimal) -> str:
    return f"{spell_digits(dstr(rate) or '')} rupees per quintal"


def percent_spoken(pct: Decimal) -> str:
    return f"{spell_digits(dstr(pct) or '')} percent"


def amount_spoken(amount: Decimal) -> str:
    return f"{spell_digits(dstr(amount) or '')} rupees"
