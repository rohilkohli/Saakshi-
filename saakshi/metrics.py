"""Aggregate facts about sales: counts, timing percentiles, committed value."""
from __future__ import annotations

import math
from collections import Counter
from decimal import Decimal
from typing import Any, Iterable, Optional

from .fmt import dstr
from .models import Sale, SaleState


def percentile(values: Iterable[float], q: float) -> Optional[float]:
    """Linear-interpolation percentile (q in 0..100); None for an empty list."""
    xs = sorted(float(v) for v in values)
    if not xs:
        return None
    if len(xs) == 1:
        return xs[0]
    k = (len(xs) - 1) * q / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return xs[int(k)]
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def describe(values: Iterable[Optional[float]]) -> dict[str, Any]:
    xs = [float(v) for v in values if v is not None]
    if not xs:
        return {"n": 0, "median": None, "p90": None, "mean": None, "min": None, "max": None}
    r = lambda x: None if x is None else round(x, 3)  # noqa: E731
    return {"n": len(xs), "median": r(percentile(xs, 50)), "p90": r(percentile(xs, 90)),
            "mean": r(sum(xs) / len(xs)), "min": r(min(xs)), "max": r(max(xs))}


def summarize(sales: list[Sale], now: float) -> dict[str, Any]:
    by_state = Counter(s.state.value for s in sales)
    committed = [s for s in sales if s.state is SaleState.COMMITTED]
    total = sum((s.amount for s in committed), Decimal(0))
    metrics = [s.metrics() for s in sales]
    confirmation_times_by_method: dict[str, list[float]] = {
        "voice+voice": [],
        "tap+tap": [],
        "mixed": [],
    }
    for metric in metrics:
        methods = metric["confirmation_methods"]
        duration = metric["confirmation_time_s"]
        if duration is None or not isinstance(methods, list) or len(methods) != 2:
            continue
        pair = tuple(sorted(methods))
        group = {
            ("voice", "voice"): "voice+voice",
            ("tap", "tap"): "tap+tap",
            ("tap", "voice"): "mixed",
        }.get(pair)
        if group is not None:
            confirmation_times_by_method[group].append(duration)
    return {
        "n_sales": len(sales),
        "by_state": dict(by_state),
        "flagged": sum(1 for s in sales if s.flags),
        "pending_approvals": by_state.get(SaleState.PENDING_APPROVAL.value, 0),
        "committed_amount": dstr(total),
        "corrections": sum(m["corrections"] for m in metrics),
        "rejections": sum(m["rejections"] for m in metrics),
        # Two-party confirmation speed (shortlisting feedback item c)
        "confirmation_time_s": describe(m["confirmation_time_s"] for m in metrics),
        "confirmation_time_by_method": {
            group: describe(values) for group, values in confirmation_times_by_method.items()
        },
        "first_confirm_after_readback_s": describe(m["first_confirm_after_readback_s"] for m in metrics),
        "second_confirm_gap_s": describe(m["second_confirm_gap_s"] for m in metrics),
        "total_confirmation_time_s": describe(m["total_confirmation_time_s"] for m in metrics),
        "approval_wait_s": describe(m["approval_wait_s"] for m in metrics),
        "as_of": now,
    }
