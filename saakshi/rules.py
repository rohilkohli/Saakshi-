"""Deterministic rules. Pure functions: values in, flags out. The language model never does this."""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .config import CropRule, Settings
from .fmt import dstr, format_indian, inr, money
from .models import Flag, FlagCode, SaleValues, Severity


def scale_tolerance_kg(scale_kg: Decimal, settings: Settings) -> Decimal:
    return max(settings.scale_tolerance_abs_kg, scale_kg * settings.scale_tolerance_pct / Decimal(100))


def _kg(d: Decimal) -> str:
    return f"{format_indian(d)} kg"


def moisture_cut(values: SaleValues, rule: CropRule) -> Optional[tuple[Decimal, Decimal, Decimal]]:
    """(cut %, rupees per quintal, rupees on this sale) for a moisture in the over-limit band, if the rule has a cut table. One place, so the
    flag, the receipt and the supervisor see the same figure."""
    pct = rule.moisture_cut_pct(values.moisture_pct)
    if pct is None:
        return None
    per_quintal = money(rule.reference_rate * pct / Decimal(100))
    return pct, per_quintal, money(per_quintal * values.total_kg / Decimal(100))


def _moisture_flag(values: SaleValues, rule: CropRule) -> Optional[Flag]:
    band = rule.moisture_band(values.moisture_pct)
    if band == "within":
        return None
    m, limit = dstr(values.moisture_pct), dstr(rule.moisture_limit)
    if band == "reject":
        return Flag(
            FlagCode.ABOVE_MOISTURE_LIMIT, Severity.APPROVAL,
            f"Moisture {m}% is above {dstr(rule.moisture_reject)}%, the level over which {rule.crop} is normally rejected "
            f"(base limit {limit}%). A supervisor must decide whether to take this lot at all.",
        )
    cut = moisture_cut(values, rule)
    if cut is None:
        return Flag(FlagCode.ABOVE_MOISTURE_LIMIT, Severity.APPROVAL, f"Moisture {m}% is above the {limit}% limit.")
    pct, per_quintal, on_sale = cut
    upto = f" up to {dstr(rule.moisture_reject)}%" if rule.moisture_reject is not None else ""
    return Flag(
        FlagCode.ABOVE_MOISTURE_LIMIT, Severity.APPROVAL,
        f"Moisture {m}% is above the {limit}% limit, in the band{upto} that is taken with a value cut. The usual cut for this band is "
        f"{dstr(pct)}% of the reference rate: {inr(per_quintal)} per quintal, {inr(on_sale)} on this sale"
        f"{'' if rule.moisture_verified else ' (illustrative, not verified)'}.",
        impact_inr=dstr(on_sale),
    )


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
        if settings.moisture_min_pct <= values.moisture_pct <= settings.moisture_max_pct:
            moisture_flag = _moisture_flag(values, rule)
            if moisture_flag is not None:
                approval.append(moisture_flag)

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
