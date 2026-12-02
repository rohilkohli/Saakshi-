"""Configuration for the Saakshi prototype.

Every rule value here is an ILLUSTRATIVE DEFAULT. The wheat reference rate and moisture
limit come from news reports (see docs/BUILD_RESEARCH.md) and must be replaced with the
official notification before any real use. Rules are configuration, never logic.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class CropRule:
    """Reference values for one crop in one marketing season."""

    crop: str
    season: str
    reference_rate: Decimal  # Rs per quintal
    moisture_limit: Decimal  # percent
    rate_source: str
    verified: bool = False  # True only after checking the official notification

    def to_dict(self) -> dict[str, Any]:
        return {
            "crop": self.crop,
            "season": self.season,
            "reference_rate": str(self.reference_rate),
            "moisture_limit": str(self.moisture_limit),
            "rate_source": self.rate_source,
            "verified": self.verified,
        }

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "CropRule":
        return CropRule(
            crop=str(d["crop"]).lower(),
            season=str(d.get("season", "")),
            reference_rate=Decimal(str(d["reference_rate"])),
            moisture_limit=Decimal(str(d["moisture_limit"])),
            rate_source=str(d.get("rate_source", "")),
            verified=bool(d.get("verified", False)),
        )


def _style(value: Any) -> str:
    v = str(value).strip().lower()
    if v not in ("natural", "digits"):
        raise ValueError(f"readback_style must be 'natural' or 'digits', not {value!r}")
    return v


DEFAULT_RULES: dict[str, CropRule] = {
    "wheat": CropRule(
        crop="wheat",
        season="RMS 2026-27",
        reference_rate=Decimal("2585"),
        moisture_limit=Decimal("12"),
        rate_source=(
            "News reports of the Union Cabinet MSP decision (Rs 2,585 per quintal for 2026-27; "
            "Rs 2,610 announced for 2027-28). Moisture 12% is the standard limit; relaxations "
            "exist in some years. NOT checked against the official notification."
        ),
        verified=False,
    ),
}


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
        s = Settings.from_dict(json.loads(Path(p).read_text(encoding="utf-8"))) if p else Settings()
        style = os.environ.get("SAAKSHI_READBACK_STYLE")
        return replace(s, readback_style=_style(style)) if style else s

    def rule_for(self, crop: str) -> Optional[CropRule]:
        return self.rules.get(crop.lower())

    @property
    def crops(self) -> list[str]:
        return sorted(self.rules)
