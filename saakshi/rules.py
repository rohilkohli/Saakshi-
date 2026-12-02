"""Deterministic rules. Pure functions: values in, flags out. The language model never does this."""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .config import Settings
from .fmt import dstr, format_indian, inr, money
from .models import Flag, FlagCode, SaleValues, Severity


def scale_tolerance_kg(scale_kg: Decimal, settings: Settings) -> Decimal:
    return max(settings.scale_tolerance_abs_kg, scale_kg * settings.scale_tolerance_pct / Decimal(100))


def _kg(d: Decimal) -> str:
    return f"{format_indian(d)} kg"


def evaluate_flags(values: SaleValues, scale_kg: Optional[Decimal], settings: Settings) -> list[Flag]:
    """Clarify flags first (likely mishearings), then approval flags (rule exceptions)."""
    clarify: list[Flag] = []
    approval: list[Flag] = []
    rule = settings.rule_for(values.crop)

    # --- plausibility: a value outside these ranges is more likely misheard than true
    if not (settings.weight_min_kg <= values.total_kg <= settings.weight_max_kg):
        clarify.append(Flag(
            FlagCode.IMPLAUSIBLE_WEIGHT, Severity.CLARIFY,
            f"Weight {_kg(values.total_kg)} is outside the expected range "
            f"{_kg(settings.weight_min_kg)} to {_kg(settings.weight_max_kg)}. A digit may have been misheard.",
        ))
    if not (settings.moisture_min_pct <= values.moisture_pct <= settings.moisture_max_pct):
        clarify.append(Flag(
            FlagCode.IMPLAUSIBLE_MOISTURE, Severity.CLARIFY,
            f"Moisture {dstr(values.moisture_pct)}% is outside the plausible range "
            f"{dstr(settings.moisture_min_pct)}% to {dstr(settings.moisture_max_pct)}%. A digit may have been misheard.",
        ))
    if rule is not None:
        lo = rule.reference_rate * settings.rate_min_factor
        hi = rule.reference_rate * settings.rate_max_factor
        if not (lo <= values.rate_per_quintal <= hi):
            clarify.append(Flag(
                FlagCode.IMPLAUSIBLE_RATE, Severity.CLARIFY,
                f"Rate {inr(values.rate_per_quintal)} per quintal is far from the reference {inr(rule.reference_rate)}; "
                f"expected {inr(lo)} to {inr(hi)}. A digit may have been misheard.",
            ))
        elif values.rate_per_quintal < rule.reference_rate:
            impact = money((rule.reference_rate - values.rate_per_quintal) * values.total_kg / Decimal(100))
            approval.append(Flag(
                FlagCode.BELOW_REFERENCE_RATE, Severity.APPROVAL,
                f"Rate {inr(values.rate_per_quintal)} per quintal is {inr(rule.reference_rate - values.rate_per_quintal)} "
                f"below the reference rate {inr(rule.reference_rate)} ({rule.season}): {inr(impact)} less than the reference amount on this sale.",
                impact_inr=dstr(impact),
            ))
        if (settings.moisture_min_pct <= values.moisture_pct <= settings.moisture_max_pct
                and values.moisture_pct > rule.moisture_limit):
            approval.append(Flag(
                FlagCode.ABOVE_MOISTURE_LIMIT, Severity.APPROVAL,
                f"Moisture {dstr(values.moisture_pct)}% is above the {dstr(rule.moisture_limit)}% limit.",
            ))

    # --- cross-check against the scale reading, when a scale feed is connected
    if scale_kg is not None:
        tol = scale_tolerance_kg(scale_kg, settings)
        diff = abs(values.total_kg - scale_kg)
        if diff > tol:
            approval.append(Flag(
                FlagCode.SCALE_MISMATCH, Severity.APPROVAL,
                f"Weight {_kg(values.total_kg)} differs from the scale reading {_kg(scale_kg)} "
                f"by {_kg(diff)} (tolerance {_kg(tol)}).",
            ))
    return clarify + approval
