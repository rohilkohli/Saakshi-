"""Configuration for the Saakshi prototype.

The reference rates were read in the Press Information Bureau releases of the Cabinet decisions, and the paddy moisture limit in
the DFPD letter of 17.08.2026. The wheat moisture rule comes from the RMS 2024-25 specification (the 2026-27 letter was not found)
and is still an ILLUSTRATIVE DEFAULT. docs/RULES.md and docs/research_notes/rules_verification_2026-12-03.md say what was read, when,
and what was not. Replace anything marked unverified with the official notification before any real use. Rules are configuration,
never logic.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional


@dataclass(frozen=True)
class CropRule:
    """Reference values for one crop in one marketing season."""

    crop: str
    season: str
    reference_rate: Decimal  # Rs per quintal
    moisture_limit: Decimal  # percent: the base limit. Up to and including this the grain is taken at the full rate.
    rate_source: str
    verified: bool = False  # True only after checking the official notification
    # Moisture is a band, not one number (added 3 Dec 2026). All optional, so rules saved before this still load.
    moisture_reject: Optional[Decimal] = None  # above this the lot is normally rejected (wheat: 14); None = no reject level known
    moisture_cut_bands: tuple[tuple[Decimal, Decimal], ...] = ()  # ((up to this moisture %, value cut as % of the reference rate), ...), rising
    moisture_source: str = ""
    moisture_verified: bool = False
    effective_from: str = ""  # ISO date the rate starts to apply ("" = always)
    notified_on: str = ""  # ISO date of the Cabinet / department decision

    def __post_init__(self) -> None:
        for name in ("effective_from", "notified_on"):
            v = getattr(self, name)
            if v:
                date.fromisoformat(v)  # a bad date must fail when the rule is built, not when it is shown
        if self.moisture_reject is not None and self.moisture_reject <= self.moisture_limit:
            raise ValueError(f"{self.crop}: moisture_reject ({self.moisture_reject}) must be above moisture_limit ({self.moisture_limit})")
        last = self.moisture_limit
        for up_to, cut in self.moisture_cut_bands:
            if up_to <= last:
                raise ValueError(f"{self.crop}: moisture_cut_bands must start above the limit and rise ({up_to} is not above {last})")
            if not (Decimal(0) <= cut <= Decimal(100)):
                raise ValueError(f"{self.crop}: a moisture value cut is a percentage between 0 and 100, not {cut}")
            last = up_to
        if self.moisture_reject is not None and last > self.moisture_reject:
            raise ValueError(f"{self.crop}: a moisture_cut_bands entry ({last}) goes past moisture_reject ({self.moisture_reject})")

    def moisture_band(self, moisture: Decimal) -> str:
        """'within' (at or under the limit), 'over_limit' (above it, and not above the reject level if there is one) or 'reject'."""
        if moisture <= self.moisture_limit:
            return "within"
        if self.moisture_reject is not None and moisture > self.moisture_reject:
            return "reject"
        return "over_limit"

    def moisture_cut_pct(self, moisture: Decimal) -> Optional[Decimal]:
        """The usual value cut, in percent of the reference rate, for a moisture in the over-limit band; None if no cut table is configured."""
        if self.moisture_band(moisture) != "over_limit" or not self.moisture_cut_bands:
            return None
        for up_to, cut in self.moisture_cut_bands:
            if moisture <= up_to:
                return cut
        return self.moisture_cut_bands[-1][1]

    def to_dict(self) -> dict[str, Any]:
        return {
            "crop": self.crop,
            "season": self.season,
            "reference_rate": str(self.reference_rate),
            "moisture_limit": str(self.moisture_limit),
            "rate_source": self.rate_source,
            "verified": self.verified,
            "moisture_reject": None if self.moisture_reject is None else str(self.moisture_reject),
            "moisture_cut_bands": [[str(a), str(b)] for a, b in self.moisture_cut_bands],
            "moisture_source": self.moisture_source,
            "moisture_verified": self.moisture_verified,
            "effective_from": self.effective_from,
            "notified_on": self.notified_on,
        }

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "CropRule":
        reject = d.get("moisture_reject")
        return CropRule(
            crop=str(d["crop"]).lower(),
            season=str(d.get("season", "")),
            reference_rate=Decimal(str(d["reference_rate"])),
            moisture_limit=Decimal(str(d["moisture_limit"])),
            rate_source=str(d.get("rate_source", "")),
            verified=bool(d.get("verified", False)),
            moisture_reject=None if reject in (None, "") else Decimal(str(reject)),
            moisture_cut_bands=tuple((Decimal(str(a)), Decimal(str(b))) for a, b in d.get("moisture_cut_bands", ())),
            moisture_source=str(d.get("moisture_source", "")),
            moisture_verified=bool(d.get("moisture_verified", False)),
            effective_from=str(d.get("effective_from", "") or ""),
            notified_on=str(d.get("notified_on", "") or ""),
        )


def _style(value: Any) -> str:
    v = str(value).strip().lower()
    if v not in ("natural", "digits"):
        raise ValueError(f"readback_style must be 'natural' or 'digits', not {value!r}")
    return v


# Wheat moisture (uniform specification for RMS 2024-25, the latest one opened; the 2026-27 letter was not found). Read on 3 Dec 2026 in
# the FCI circular forwarding DFPD letter 8-1/2022-S&I of 15.02.2024 (p. 5: over 12% and up to 14% discounted, over 14% rejected) and in
# the DFPD Handbook of Quality Control V24.01 (printed pp. 13-14: value cut of 1% of the MSP over 12% and up to 13%, 2% over 12% and up
# to 14%, over 14% rejected). The handbook's second band overlaps the first; this table reads it as over 13% and up to 14%.
_WHEAT_MOISTURE_SOURCE = (
    "Wheat specification for RMS 2024-25, read on 3 Dec 2026 in the FCI circular forwarding DFPD letter 8-1/2022-S&I of 15.02.2024 and in the "
    "DFPD Handbook of Quality Control V24.01 (printed pp. 13-14): moisture up to 12% accepted; a value cut of 1% of the MSP over 12% and up "
    "to 13%, 2% up to 14%; over 14% rejected. The handbook words the 2% band as 'over 12% and up to 14%', which overlaps the 1% band; this "
    "table reads it as over 13% and up to 14%. The RMS 2026-27 letter was not found, so this is not verified for 2026-27. Illustrative."
)

# Every known rate row, with the day it starts. rules_on(day) picks the row in force. To add a season, add a row; nothing else changes.
RULE_ROWS: tuple[CropRule, ...] = (
    CropRule(
        crop="wheat", season="RMS 2026-27", reference_rate=Decimal("2585"), moisture_limit=Decimal("12"),
        rate_source=(
            "PIB release 'Cabinet approves Minimum Support Prices (MSP) for Rabi Crops for Marketing Season 2026-27' (PRID 2173566, posted "
            "1 Oct 2025), read on 3 Dec 2026: wheat MSP Rs 2,585 per quintal (previous Rs 2,425, up Rs 160). The release does not give the "
            "date the season starts; effective_from is the assumed start of the marketing season."
        ),
        verified=True, moisture_reject=Decimal("14"), moisture_cut_bands=((Decimal("13"), Decimal("1")), (Decimal("14"), Decimal("2"))),
        moisture_source=_WHEAT_MOISTURE_SOURCE, moisture_verified=False, effective_from="2026-04-01", notified_on="2025-10-01",
    ),
    CropRule(
        crop="wheat", season="RMS 2027-28", reference_rate=Decimal("2610"), moisture_limit=Decimal("12"),
        rate_source=(
            "PIB release 'Cabinet approves Minimum Support Prices (MSP) for Rabi Crops for Marketing Season 2027-28' (PRID 2316941, posted "
            "30 Sep 2026), read on 3 Dec 2026: wheat MSP Rs 2,610 per quintal (previous Rs 2,585, up Rs 25). The release does not give the "
            "date the season starts; effective_from is the assumed start of the marketing season."
        ),
        verified=True, moisture_reject=Decimal("14"), moisture_cut_bands=((Decimal("13"), Decimal("1")), (Decimal("14"), Decimal("2"))),
        moisture_source=_WHEAT_MOISTURE_SOURCE, moisture_verified=False, effective_from="2027-04-01", notified_on="2026-09-30",
    ),
    CropRule(
        crop="paddy", season="KMS 2026-27 (common)", reference_rate=Decimal("2441"), moisture_limit=Decimal("17"),
        rate_source=(
            "PIB release 'Cabinet approves Minimum Support Prices (MSP) for Kharif Crops for Marketing Season 2026-27' (PRID 2260617, posted "
            "13 May 2026), read on 3 Dec 2026: paddy MSP, common grade Rs 2,441 per quintal (previous Rs 2,369, up Rs 72); Grade A Rs 2,461, "
            "which this prototype does not model. The release does not give the date the season starts; effective_from is the assumed start "
            "of the marketing season."
        ),
        verified=True,
        moisture_source=(
            "DFPD letter F. No. 8-1/2022-S&I (E-381310) of 17.08.2026, 'Uniform specification of all varieties of paddy (Kharif Marketing "
            "Season 2026-2027)', item 5: moisture content 17.0 (maximum). Read on 3 Dec 2026 in the copy sent out by the Odisha Food Supplies "
            "and Consumer Welfare Department (page 6 of its PDF). The schedule gives no value cut and no reject level for paddy, so any "
            "moisture over 17% goes to a supervisor."
        ),
        moisture_verified=True, effective_from="2026-10-01", notified_on="2026-05-13",
    ),
)

RULES_PINNED_ON = date(2026, 12, 1)  # the day the built-in defaults are pinned to, so tests and evaluation do not change with the calendar


def rules_on(day: date, rows: Iterable[CropRule] = RULE_ROWS) -> dict[str, CropRule]:
    """For each crop, the row in force on `day`: the latest row that has started. A crop whose rows all start later gets its earliest row."""
    ordered = sorted(rows, key=lambda r: r.effective_from or "0000-01-01")
    chosen: dict[str, CropRule] = {}
    for r in ordered:
        if not r.effective_from or date.fromisoformat(r.effective_from) <= day:
            chosen[r.crop] = r
    for r in ordered:
        chosen.setdefault(r.crop, r)
    return chosen


DEFAULT_RULES: dict[str, CropRule] = rules_on(RULES_PINNED_ON)


@dataclass(frozen=True)
class Pricing:
    """Published Gemini 3.8 Live audio prices used by the cost meter (USD per million tokens)."""

    audio_in_usd_per_m: float = 3.0
    audio_out_usd_per_m: float = 12.0
    text_in_usd_per_m: float = 0.75  # system prompt and tool declarations (pricing page, 1 Dec 2026)
    text_out_usd_per_m: float = 4.50  # NOT used yet: output price includes thinking tokens, which the meter cannot see
    tokens_per_audio_second: float = 25.0
    inr_per_usd: float = 88.0  # assumption, not a quote


@dataclass(frozen=True)
class Settings:
    rules: Mapping[str, CropRule] = field(default_factory=lambda: dict(DEFAULT_RULES))
    # Scale cross-check: flag when |spoken - scale| > max(abs, pct% of scale)
    scale_tolerance_abs_kg: Decimal = Decimal("10")
    scale_tolerance_pct: Decimal = Decimal("0.2")
    # Plausibility ranges. Outside them the value is treated as a likely mishearing and the
    # operator must re-check it before any read-back (a "clarify" flag, not an approval).
    weight_min_kg: Decimal = Decimal("50")
    weight_max_kg: Decimal = Decimal("30000")
    rate_min_factor: Decimal = Decimal("0.5")  # fraction of the reference rate
    rate_max_factor: Decimal = Decimal("2.0")
    moisture_min_pct: Decimal = Decimal("3")
    moisture_max_pct: Decimal = Decimal("40")
    undo_window_s: float = 60.0
    # A repeat of identical values this soon after a sale is treated as the same sale (a retry
    # after an interrupted tool call), not a second truck.
    dedupe_window_s: float = 10.0
    id_prefix: str = "SK"
    # How the agent reads a receipt back: "natural" (numbers as people say them, "paanch sau") or "digits" (every digit on its own).
    readback_style: str = "natural"
    pricing: Pricing = field(default_factory=Pricing)

    # ------------------------------------------------------------------ io
    def to_dict(self) -> dict[str, Any]:
        return {
            "rules": {k: v.to_dict() for k, v in self.rules.items()},
            "scale_tolerance_abs_kg": str(self.scale_tolerance_abs_kg),
            "scale_tolerance_pct": str(self.scale_tolerance_pct),
            "weight_min_kg": str(self.weight_min_kg),
            "weight_max_kg": str(self.weight_max_kg),
            "rate_min_factor": str(self.rate_min_factor),
            "rate_max_factor": str(self.rate_max_factor),
            "moisture_min_pct": str(self.moisture_min_pct),
            "moisture_max_pct": str(self.moisture_max_pct),
            "undo_window_s": self.undo_window_s,
            "dedupe_window_s": self.dedupe_window_s,
            "id_prefix": self.id_prefix,
            "readback_style": self.readback_style,
        }

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "Settings":
        base = Settings()
        kw: dict[str, Any] = {}
        if "rules" in d:
            kw["rules"] = {k.lower(): CropRule.from_dict({"crop": k, **v}) for k, v in d["rules"].items()}
        for name in (
            "scale_tolerance_abs_kg", "scale_tolerance_pct", "weight_min_kg", "weight_max_kg",
            "rate_min_factor", "rate_max_factor", "moisture_min_pct", "moisture_max_pct",
        ):
            if name in d:
                kw[name] = Decimal(str(d[name]))
        for name in ("undo_window_s", "dedupe_window_s"):
            if name in d:
                kw[name] = float(d[name])
        if "id_prefix" in d:
            kw["id_prefix"] = str(d["id_prefix"])
        if "readback_style" in d:
            kw["readback_style"] = _style(d["readback_style"])
        return Settings(**{**{f: getattr(base, f) for f in base.__dataclass_fields__}, **kw})

    @staticmethod
    def load(path: Optional[str | os.PathLike[str]] = None) -> "Settings":
        """Load JSON settings from `path` or $SAAKSHI_CONFIG, else the defaults."""
        p = path or os.environ.get("SAAKSHI_CONFIG")
        raw = json.loads(Path(p).read_text(encoding="utf-8")) if p else {}
        s = Settings.from_dict(raw) if p else Settings()
        day = os.environ.get("SAAKSHI_RULES_DATE")  # e.g. 2027-04-01 to switch to the rates that start then; a config file's own rules win
        if day and "rules" not in raw:
            s = replace(s, rules=rules_on(date.fromisoformat(day)))
        style = os.environ.get("SAAKSHI_READBACK_STYLE")
        return replace(s, readback_style=_style(style)) if style else s

    def rule_for(self, crop: str) -> Optional[CropRule]:
        return self.rules.get(crop.lower())

    @property
    def crops(self) -> list[str]:
        return sorted(self.rules)
