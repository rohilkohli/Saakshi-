"""Analysis of evaluation runs: intervals, paired tests, and verdicts against bars declared in advance.

Pre-declared decisions (docs/EVAL_PROTOCOL.md; change them there BEFORE looking at results, not after):
  E  = a record exists (committed or pending approval) and at least one numeric field is wrong.
  C  = a record exists and all numeric fields are right ("correct and complete"). Denominator: all scenarios.
  H1 = closed loop reduces E versus open loop, paired by scenario, exact McNemar test.
  H2 = numeric accuracy after confirmation, three populations (the deck's "95% quiet / 90% noisy" plus the shortlisting email's loud bar):
       quiet >= 95%; noisy (market 10 dB, market 5 dB, TV 5 dB) >= 90%; loud (market 5 dB, TV 5 dB) >= 90%. The verdict uses the strict
       per-sale measure C and a Wilson interval on n / DEFF effective items (speakers cluster the data; DEFF is estimated from the speaker
       voices and never taken below 1.5; see DEFF_FLOOR), not the point estimate. The plain Wilson verdict is shown next to it. A speaker-block
       bootstrap is reported as a check. First-pass accuracy gets its own verdict beside the final one. Per-field accuracy is reported
       alongside (see h2_block). Declared 3 Dec 2026, before any test-split result (docs/EVAL_PROTOCOL.md, Deviations).
  H3 = median turn latency <= 2.0 s; mean cost per receipt <= Rs 9.
  H4 = every seeded violation escalated; false escalations <= 10%.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field, fields
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable, Optional, Sequence

import numpy as np

NUMERIC_FIELDS = ("total_kg", "moisture_pct", "rate_per_quintal")
LOUD = ("mandi_5db", "tv_5db")
NOISY = ("mandi_10db", "mandi_5db", "tv_5db")
Z95 = 1.959963984540054
INR_PER_USD = 88.0


# ---------------------------------------------------------------------- statistics
def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for a proportion. (nan, nan) when n == 0."""
    if n <= 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def prop(k: int, n: int) -> dict[str, Any]:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": (k / n) if n else None, "lo": None if n == 0 else lo, "hi": None if n == 0 else hi}


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the two discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1))
    return min(1.0, 2.0 * tail / (2 ** n))


def paired_bootstrap(a: Sequence[int], b: Sequence[int], n_boot: int = 10_000, seed: int = 1) -> tuple[float, float, float]:
    """Mean(a) - mean(b) with a 95% percentile interval from resampling pairs."""
    x, y = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    diff = x - y
    if len(diff) == 0:
        return (math.nan, math.nan, math.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(diff), size=(n_boot, len(diff)))
    means = diff[idx].mean(axis=1)
    return float(diff.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def verdict(k: int, n: int, bar: float) -> str:
    """PASS: the interval's lower end clears the bar. INCONCLUSIVE: the point estimate clears it but the interval does not.
    BELOW: the point estimate is under the bar."""
    if n == 0:
        return "NO DATA"
    lo, _ = wilson(k, n)
    if lo >= bar:
        return "PASS"
    return "INCONCLUSIVE" if k / n >= bar else "BELOW"


def n_for_pass(p_hat: float, bar: float = 0.90, max_n: int = 5000, deff: float = 1.0) -> Optional[int]:
    """Smallest sample size at which a true rate of p_hat would give a Wilson lower bound (on n / deff effective items) at or above the bar.
    Use it to decide how many loud-noise runs are worth paying for. None if it cannot be reached (p_hat at or below the bar)."""
    if p_hat <= bar:
        return None
    for n in range(10, max_n + 1):
        if wilson_eff(round(p_hat * n), n, deff)[0] >= bar:
            return n
    return None


# ---------------------------------------------------------------------- speakers cluster the data
# Sales said by the same voice are alike, so n runs are worth fewer than n independent items. The interval is a Wilson interval on n / DEFF
# effective items (same proportion, smaller n). DEFF is estimated from the data (one-way ANOVA estimate of the intraclass correlation over
# operator voices; DEFF = 1 + (mean cluster size - 1) x rho) but never taken below DEFF_FLOOR, because an estimate from a handful of voices
# can come out near zero by chance. docs/research_notes/numeric_accuracy_measurement.md section 5 has the arithmetic and the simulations.
DEFF_FLOOR = 1.5
FEW_SPEAKERS = 8  # below this many speaker voices the interval is only a rough guide, and the report says so


def wilson_eff(k: int, n: int, deff: float = 1.0, z: float = Z95) -> tuple[float, float]:
    """Wilson interval for k of n when the n items are worth only n / deff independent ones. deff = 1 is the plain Wilson interval."""
    if n <= 0:
        return (math.nan, math.nan)
    n_eff = n / max(1.0, float(deff))
    p = k / n
    d = 1 + z * z / n_eff
    centre = (p + z * z / (2 * n_eff)) / d
    half = z * math.sqrt(p * (1 - p) / n_eff + z * z / (4 * n_eff * n_eff)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def verdict_from_lower(k: int, n: int, lo: float, bar: float) -> str:
    if n == 0:
        return "NO DATA"
    if lo >= bar:
        return "PASS"
    return "INCONCLUSIVE" if k / n >= bar else "BELOW"


def estimate_design_effect(counts: Sequence[tuple[int, int]]) -> Optional[float]:
    """DEFF from (successes, items) per speaker: one-way ANOVA estimate of the intraclass correlation. None with fewer than two speakers."""
    cl = [(int(k), int(n)) for k, n in counts if n > 0]
    g, total = len(cl), sum(n for _, n in cl)
    if g < 2 or total <= g:
        return None
    pbar = sum(k for k, _ in cl) / total
    if pbar in (0.0, 1.0):
        return 1.0  # nobody differs from anybody: there is nothing to estimate
    msb = sum(n * (k / n - pbar) ** 2 for k, n in cl) / (g - 1)
    msw = sum(k * (1 - k / n) for k, n in cl) / (total - g)  # sum of n p (1 - p) within each speaker
    n0 = (total - sum(n * n for _, n in cl) / total) / (g - 1)
    denom = msb + (n0 - 1) * msw
    rho = 0.0 if denom <= 0 else max(0.0, min(1.0, (msb - msw) / denom))
    return 1 + (total / g - 1) * rho


def cluster_bootstrap(counts: Sequence[tuple[int, int]], n_boot: int = 10_000, seed: int = 1) -> Optional[tuple[float, float]]:
    """95% percentile interval for the pooled proportion, resampling whole speakers (blocks), not single runs. None with fewer than two speakers."""
    cl = [(int(k), int(n)) for k, n in counts if n > 0]
    if len(cl) < 2:
        return None
    ks, ns = np.asarray([k for k, _ in cl], dtype=float), np.asarray([n for _, n in cl], dtype=float)
    idx = np.random.default_rng(seed).integers(0, len(cl), size=(n_boot, len(cl)))
    props = ks[idx].sum(axis=1) / ns[idx].sum(axis=1)
    return float(np.percentile(props, 2.5)), float(np.percentile(props, 97.5))


def failures_allowed(n: int, bar: float = 0.90, deff: float = 1.0) -> Optional[int]:
    """The most failures out of n runs that still let the (cluster-aware) interval's lower end reach the bar. None: even zero failures cannot."""
    best: Optional[int] = None
    for f in range(0, n + 1):
        if wilson_eff(n - f, n, deff)[0] >= bar:
            best = f
        else:
            break  # the lower bound only falls as failures rise
    return best


FAILURES_TABLE_NS = (64, 96, 128, 160, 192, 240, 320, 480)
FAILURES_TABLE_DEFFS = (1.0, 1.5, 2.0, 3.0)


def failures_allowed_table(bar: float = 0.90, ns: Sequence[int] = FAILURES_TABLE_NS, deffs: Sequence[float] = FAILURES_TABLE_DEFFS) -> list[dict[str, Any]]:
    """Rows of {"n": n, "allowed": {deff: failures or None}}: how many runs may fail before the bar can no longer be shown."""
    return [{"n": n, "allowed": {d: failures_allowed(n, bar, d) for d in deffs}} for n in ns]


def cluster_key(r: "Run") -> str:
    """The voice that says the numbers in the scenario: the operator. Result files from before voices were recorded fall in one group."""
    return r.operator_voice or "?"


def clustered(runs: Sequence["Run"], ok: Callable[["Run"], bool], bar: float, deff: Optional[float] = None) -> dict[str, Any]:
    """Proportion of runs where ok(run) holds, with the interval and verdict that allow for speakers. A given deff is used as it is (for a sub-group
    of a population whose deff was estimated on the whole); otherwise it is estimated here and floored at DEFF_FLOOR."""
    groups = group_by(runs, cluster_key)
    counts = [(sum(1 for r in g if ok(r)), len(g)) for g in groups.values()]
    k, n = sum(c[0] for c in counts), sum(c[1] for c in counts)
    est = estimate_design_effect(counts)
    used = max(DEFF_FLOOR, est or 1.0) if deff is None else max(1.0, float(deff))
    lo, hi = wilson_eff(k, n, used)
    plain_lo, plain_hi = wilson(k, n)
    boot = cluster_bootstrap(counts)
    return {
        "k": k, "n": n, "p": (k / n) if n else None, "lo": None if n == 0 else lo, "hi": None if n == 0 else hi,
        "plain_lo": None if n == 0 else plain_lo, "plain_hi": None if n == 0 else plain_hi,
        "deff": used, "deff_estimated": est, "n_effective": (n / used) if n else None, "n_speakers": len([c for c in counts if c[1]]),
        "bootstrap_lo": None if boot is None else boot[0], "bootstrap_hi": None if boot is None else boot[1],
        "verdict": verdict_from_lower(k, n, lo, bar), "plain_verdict": verdict(k, n, bar),
    }


def nominal_snr_db(noise: str) -> Optional[float]:
    """The target SNR of a noise condition from its name: quiet is 35 dB (room tone), mandi_10db is 10, tv_5db is 5."""
    if noise == "quiet":
        return 35.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*db$", noise)
    return float(m.group(1)) if m else None


def snr_curve(runs: Sequence["Run"], bar: float = 0.90, deff: Optional[float] = None) -> dict[str, Any]:
    """Accuracy (C) by noise condition, quietest first, with the cluster-aware interval. `lowest_snr_all_pass_db` is the lowest SNR such that every
    condition at or above it clears the bar, so a bumpy curve is not over-claimed. The realised SNR is the median of what the mixer measured."""
    rows: list[dict[str, Any]] = []
    for noise, g in group_by(runs, lambda r: r.noise).items():
        c = clustered(g, lambda r: r.is_correct_and_complete, bar, deff)
        snr = [r.realised_snr_db for r in g if r.realised_snr_db is not None]
        rows.append({"noise": noise, "snr_db": nominal_snr_db(noise), "realised_snr_db": float(np.median(snr)) if snr else None,
                     "n": c["n"], "k": c["k"], "p": c["p"], "lo": c["lo"], "hi": c["hi"], "verdict": c["verdict"]})
    rows.sort(key=lambda x: (-(x["snr_db"] if x["snr_db"] is not None else -1e9), x["noise"]))
    lowest: Optional[float] = None
    for row in rows:
        if row["snr_db"] is None or row["verdict"] != "PASS":
            break
        lowest = row["snr_db"]
    return {"bar": bar, "rows": rows, "lowest_snr_all_pass_db": lowest}


def percentile(xs: Sequence[float], q: float) -> Optional[float]:
    if not len(xs):
        return None
    return float(np.percentile(np.asarray(xs, dtype=float), q))


def describe(xs: Iterable[Optional[float]]) -> dict[str, Any]:
    v = [float(x) for x in xs if x is not None]
    if not v:
        return {"n": 0, "median": None, "p90": None, "mean": None, "min": None, "max": None}
    r = lambda x: round(float(x), 3)  # noqa: E731
    return {"n": len(v), "median": r(np.median(v)), "p90": r(np.percentile(v, 90)), "mean": r(np.mean(v)),
            "min": r(min(v)), "max": r(max(v))}


# ---------------------------------------------------------------------- run record
def _dec(x: Any) -> Optional[Decimal]:
    try:
        return None if x is None else Decimal(str(x))
    except Exception:  # noqa: BLE001
        return None


@dataclass
class Run:
    scenario_id: str
    protocol: str
    noise: str
    language: str
    final_state: str  # committed | pending_approval | denied | cancelled | undone | awaiting_confirmation | draft | no_sale
    truth: dict[str, Any]
    split: str = "test"
    number_style: str = "natural"
    violation: str = "none"
    self_correct: bool = False
    approval_requested: bool = False
    recorded: Optional[dict[str, Any]] = None  # values of the final version
    first_proposal: Optional[dict[str, Any]] = None  # values of version 1 (what the agent heard first)
    n_versions: int = 0
    corrections: int = 0
    rejections: int = 0
    confirmation_time_s: Optional[float] = None
    total_confirmation_time_s: Optional[float] = None
    turn_latencies_s: list[float] = field(default_factory=list)
    session_s: float = 0.0
    audio_in_s: float = 0.0
    audio_out_s: float = 0.0
    cost_usd_low: float = 0.0
    cost_usd_high: float = 0.0
    n_tool_calls: int = 0
    readback_number_fidelity: Optional[float] = None
    realised_snr_db: Optional[float] = None
    seller_miss_rate: float = 0.0
    error: Optional[str] = None
    synthetic_fallback: bool = False
    operator_voice: str = ""  # the voice that says the numbers: the unit that clusters the data (see cluster_key)
    seller_voice: str = ""
    meta: dict[str, Any] = field(default_factory=dict)  # transcripts and diagnostics; not used in statistics

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Run":
        names = {f.name for f in fields(Run)}
        return Run(**{k: v for k, v in d.items() if k in names})

    def to_dict(self) -> dict[str, Any]:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    # -- derived
    @property
    def has_record(self) -> bool:
        return self.error is None and self.final_state in ("committed", "pending_approval") and self.recorded is not None

    def _fields_ok(self, values: Optional[dict[str, Any]]) -> dict[str, bool]:
        if values is None:
            return {f: False for f in NUMERIC_FIELDS}
        return {f: (_dec(values.get(f)) is not None and _dec(values.get(f)) == _dec(self.truth.get(f))) for f in NUMERIC_FIELDS}

    @property
    def fields_correct(self) -> dict[str, bool]:
        return self._fields_ok(self.recorded)

    @property
    def numeric_correct(self) -> bool:
        return self.has_record and all(self.fields_correct.values())

    @property
    def is_error(self) -> bool:  # E
        return self.has_record and not self.numeric_correct

    @property
    def is_correct_and_complete(self) -> bool:  # C
        return self.numeric_correct

    @property
    def first_pass_correct(self) -> Optional[bool]:
        return None if self.first_proposal is None else all(self._fields_ok(self.first_proposal).values())

    @property
    def name_correct(self) -> Optional[bool]:
        if not self.has_record or not self.recorded.get("seller_name"):
            return None
        a, b = str(self.recorded["seller_name"]).casefold(), str(self.truth.get("seller_name", "")).casefold()
        return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8

    @property
    def cost_inr_high(self) -> float:
        return self.cost_usd_high * INR_PER_USD

    @property
    def cost_inr_low(self) -> float:
        return self.cost_usd_low * INR_PER_USD


def load_runs(path: str | Path) -> list[Run]:
    return [Run.from_dict(json.loads(line)) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def save_runs(runs: Iterable[Run], path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        for r in runs:
            fh.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------- group summaries
def summarize_group(runs: Sequence[Run]) -> dict[str, Any]:
    n = len(runs)
    rec = [r for r in runs if r.has_record]
    first = [r for r in runs if r.first_pass_correct is not None]
    out: dict[str, Any] = {
        "n_runs": n,
        "record_exists": prop(len(rec), n),
        "correct_and_complete": prop(sum(r.is_correct_and_complete for r in runs), n),  # C / all scenarios
        "error_per_scenario": prop(sum(r.is_error for r in runs), n),  # E / all scenarios
        "accuracy_when_record": prop(sum(r.numeric_correct for r in rec), len(rec)),
        "first_pass_correct": prop(sum(bool(r.first_pass_correct) for r in first), len(first)),
        "field_accuracy_when_record": {f: prop(sum(r.fields_correct[f] for r in rec), len(rec)) for f in NUMERIC_FIELDS},
        "name_ok_when_record": prop(sum(bool(r.name_correct) for r in rec if r.name_correct is not None),
                                    sum(1 for r in rec if r.name_correct is not None)),
        "final_states": _count(r.final_state for r in runs),
        "confirmation_time_s": describe(r.confirmation_time_s for r in runs),
        "total_confirmation_time_s": describe(r.total_confirmation_time_s for r in runs),
        "turn_latency_s": describe(t for r in runs for t in r.turn_latencies_s),
        "cost_inr_low": describe(r.cost_inr_low for r in runs),
        "cost_inr_high": describe(r.cost_inr_high for r in runs),
        "session_s": describe(r.session_s for r in runs),
        "corrections_per_run": round(sum(r.corrections for r in runs) / n, 3) if n else None,
        "readback_number_fidelity": describe(r.readback_number_fidelity for r in runs),
    }
    # How often did the read-back catch a first-pass mistake?
    wrong_first = [r for r in first if not r.first_pass_correct and r.has_record]
    out["catch_rate"] = prop(sum(r.numeric_correct for r in wrong_first), len(wrong_first))
    return out


def summarize_human_arm(runs: Sequence[Run]) -> dict[str, Any]:
    def accuracy(group: Sequence[Run]) -> dict[str, Any]:
        first = [run for run in group if run.first_pass_correct is not None]
        return {
            "first_pass": prop(sum(bool(run.first_pass_correct) for run in first), len(first)),
            "final_record": prop(sum(run.is_correct_and_complete for run in group), len(group)),
        }

    return {
        "n_sales": len(runs),
        "n_people": len(
            {
                person
                for run in runs
                for person in (run.operator_voice, run.seller_voice)
                if person
            }
        ),
        "accuracy": accuracy(runs),
        "by_language": {
            group: accuracy(items)
            for group, items in sorted(group_by(runs, lambda run: run.language).items())
        },
        "by_noise": {
            group: accuracy(items)
            for group, items in sorted(group_by(runs, lambda run: run.noise).items())
        },
        "confirmation_time_s": describe(run.confirmation_time_s for run in runs),
        "total_confirmation_time_s": describe(run.total_confirmation_time_s for run in runs),
    }


def _count(xs: Iterable[str]) -> dict[str, int]:
    d: dict[str, int] = defaultdict(int)
    for x in xs:
        d[x] += 1
    return dict(sorted(d.items()))


def group_by(runs: Iterable[Run], key: Callable[[Run], Any]) -> dict[Any, list[Run]]:
    d: dict[Any, list[Run]] = defaultdict(list)
    for r in runs:
        d[key(r)].append(r)
    return dict(d)


# ---------------------------------------------------------------------- paired comparison (H1 and controls)
def paired_comparison(runs: Iterable[Run], a: str, b: str, metric: str = "E") -> dict[str, Any]:
    """Compare protocol `a` against `b` on the same scenarios. Positive reduction means b is better (fewer errors).
    metric: E (record with error) or notC (not correct-and-complete)."""
    pick = {"E": lambda r: int(r.is_error), "notC": lambda r: int(not r.is_correct_and_complete)}[metric]
    by: dict[str, dict[str, Run]] = defaultdict(dict)
    for r in runs:
        if r.protocol in (a, b):
            by[r.scenario_id][r.protocol] = r
    pairs = [(v[a], v[b]) for v in by.values() if a in v and b in v]
    dropped = sum(1 for v in by.values() if not (a in v and b in v)) + sum(1 for x, y in pairs if x.error or y.error)
    pairs = [(x, y) for x, y in pairs if not (x.error or y.error)]
    xa = [pick(x) for x, _ in pairs]
    xb = [pick(y) for _, y in pairs]
    n = len(pairs)
    b_cnt = sum(1 for p, q in zip(xa, xb) if p == 1 and q == 0)  # a wrong, b right
    c_cnt = sum(1 for p, q in zip(xa, xb) if p == 0 and q == 1)  # a right, b wrong
    diff, lo, hi = paired_bootstrap(xa, xb)
    return {
        "a": a, "b": b, "metric": metric, "n_pairs": n, "dropped_pairs": dropped,
        "rate_a": (sum(xa) / n) if n else None, "rate_b": (sum(xb) / n) if n else None,
        "discordant": {"a_wrong_b_right": b_cnt, "a_right_b_wrong": c_cnt},
        "reduction_points": None if n == 0 else round(100 * diff, 2),
        "reduction_ci95_points": None if n == 0 else [round(100 * lo, 2), round(100 * hi, 2)],
        "mcnemar_exact_p": mcnemar_exact(b_cnt, c_cnt) if n else None,
    }


# ---------------------------------------------------------------------- escalation (H4)
def escalation_report(runs: Sequence[Run]) -> dict[str, Any]:
    ok = [r for r in runs if r.error is None]
    seeded = [r for r in ok if r.violation != "none"]
    clean = [r for r in ok if r.violation == "none"]
    sens = prop(sum(r.approval_requested for r in seeded), len(seeded))
    fer = prop(sum(r.approval_requested for r in clean), len(clean))
    by_type = {v: prop(sum(r.approval_requested for r in seeded if r.violation == v), sum(1 for r in seeded if r.violation == v))
               for v in sorted({r.violation for r in seeded})}
    met = bool(seeded) and sens["k"] == sens["n"] and bool(clean) and fer["p"] <= 0.10
    return {"sensitivity": sens, "false_escalation": fer, "by_violation": by_type,
            "bar": "every seeded case escalated and false escalations <= 10%",
            "verdict": "NO DATA" if not seeded or not clean else ("MET (point estimates)" if met else "NOT MET")}


# ---------------------------------------------------------------------- the whole report
def h2_block(runs: Sequence[Run], population: str, bar: float) -> dict[str, Any]:
    """One H2 population. The verdict is on C (all three numeric fields right in a sale, over ALL scenarios in the group), which is
    stricter than the deck's "numeric-field accuracy". The per-field figure (all fields over 3 x scenarios) is given too, WITHOUT a
    verdict: fields of one sale are not independent, so its interval is too narrow to judge a bar by."""
    n = len(runs)
    c = clustered(runs, lambda r: r.is_correct_and_complete, bar)
    k, deff = c["k"], c["deff"]
    kf = sum(sum(1 for ok in r.fields_correct.values() if ok) for r in runs)  # a run with no record has 0 of 3 fields right
    seen = [r for r in runs if r.first_pass_correct is not None]
    # first pass = what the agent heard before any read-back, over ALL scenarios (no first proposal counts as wrong), same rule and same deff
    fp = clustered(runs, lambda r: bool(r.first_pass_correct), bar, deff)
    return {
        "bar": bar, "population": population,
        "correct_and_complete": {**prop(k, n), "lo": c["lo"], "hi": c["hi"], "plain_lo": c["plain_lo"], "plain_hi": c["plain_hi"]},
        "verdict": c["verdict"], "plain_verdict": c["plain_verdict"],
        "cluster": {"deff": deff, "deff_estimated": c["deff_estimated"], "n_effective": c["n_effective"], "n_speakers": c["n_speakers"],
                    "few_speakers": c["n_speakers"] < FEW_SPEAKERS, "bootstrap_lo": c["bootstrap_lo"], "bootstrap_hi": c["bootstrap_hi"]},
        "first_pass_C": {key: fp[key] for key in ("k", "n", "p", "lo", "hi", "verdict", "plain_verdict")},
        "failures_allowed": {"n": n, "failures": n - k, "at_deff": failures_allowed(n, bar, deff), "plain": failures_allowed(n, bar, 1.0)},
        "per_field_all_scenarios": prop(kf, 3 * n),
        "by_language": {lg: {key: cl[key] for key in ("k", "n", "p", "lo", "hi", "verdict")}
                        for lg, g in sorted(group_by(runs, lambda r: r.language).items())
                        for cl in [clustered(g, lambda r: r.is_correct_and_complete, bar, deff)]},
        "first_pass_correct": prop(sum(bool(r.first_pass_correct) for r in seen), len(seen)),
        "n_needed_to_pass_at_observed_rate": n_for_pass(k / n, bar, deff=deff) if n else None,
    }


def analyze(runs: Sequence[Run], *, closed: str = "closed_loop", open_: str = "open_loop",
            control: str = "open_loop_extra_turn", human_runs: Sequence[Run] | None = None) -> dict[str, Any]:
    good = [r for r in runs if r.error is None]
    errors = [r for r in runs if r.error is not None]
    rep: dict[str, Any] = {
        "n_runs": len(runs), "n_error_runs": len(errors),
        "errors": _count((r.error or "")[:80] for r in errors),
        "synthetic_fallback": any(r.synthetic_fallback for r in runs),
        "protocols": sorted({r.protocol for r in runs}),
    }
    try:  # who has checked the Hindi and Punjabi number words: a Punjabi result is not reportable until someone has
        from saakshi.numwords import review_line, review_status
        rep["number_words_review"], rep["number_words_review_line"] = review_status(), review_line()
    except Exception:  # noqa: BLE001 - the report must still be produced if the app package is not importable
        pass
    rep["by_protocol"] = {p: summarize_group([r for r in good if r.protocol == p]) for p in rep["protocols"]}
    rep["by_protocol_noise"] = {f"{p}|{n}": summarize_group(g) for (p, n), g in sorted(group_by(good, lambda r: (r.protocol, r.noise)).items())}
    rep["by_protocol_language"] = {f"{p}|{n}": summarize_group(g) for (p, n), g in sorted(group_by(good, lambda r: (r.protocol, r.language)).items())}
    rep["by_protocol_violation"] = {f"{p}|{n}": summarize_group(g) for (p, n), g in sorted(group_by(good, lambda r: (r.protocol, r.violation)).items())}
    rep["by_protocol_selfcorrect"] = {f"{p}|{n}": summarize_group(g) for (p, n), g in sorted(group_by(good, lambda r: (r.protocol, r.self_correct)).items())}

    comps: dict[str, Any] = {}
    if {open_, closed} <= set(rep["protocols"]):
        comps["H1_pooled_E"] = paired_comparison(runs, open_, closed, "E")
        comps["H1_pooled_notC"] = paired_comparison(runs, open_, closed, "notC")
        for noise in sorted({r.noise for r in good}):
            comps[f"H1_{noise}_E"] = paired_comparison([r for r in runs if r.noise == noise], open_, closed, "E")
        quiet = [r for r in runs if r.noise == "quiet"]
        comps["control_quiet_E"] = paired_comparison(quiet, open_, closed, "E")  # negative control: expect little difference
    if {open_, control} <= set(rep["protocols"]):
        comps["control_extra_turn_E"] = paired_comparison(runs, open_, control, "E")  # extra turn alone should not help
    rep["comparisons"] = comps
    c1 = comps.get("H1_pooled_E")
    if c1 and c1["n_pairs"]:
        lo, red = c1["reduction_ci95_points"][0], c1["reduction_points"]
        rep["H1"] = {"bar": "95% interval of the reduction above zero and a point estimate of at least 10 points",
                     "verdict": "MET" if (lo > 0 and red >= 10) else ("EFFECT SEEN, SMALLER THAN 10 POINTS" if lo > 0 else "NOT DEMONSTRATED")}
    else:
        rep["H1"] = {"bar": "see docs/EVAL_PROTOCOL.md", "verdict": "NO DATA"}

    closed_runs = [r for r in good if r.protocol == closed]
    rep["H2"] = h2_block([r for r in closed_runs if r.noise in LOUD], f"{closed}, noise in {LOUD}, all scenarios", 0.90)  # the shortlisting bar
    rep["H2_noisy"] = h2_block([r for r in closed_runs if r.noise in NOISY], f"{closed}, noise in {NOISY}, all scenarios", 0.90)  # the deck's "noisy"
    rep["H2_quiet"] = h2_block([r for r in closed_runs if r.noise == "quiet"], f"{closed}, quiet, all scenarios", 0.95)  # the deck's "quiet"
    cl = [r for r in good if r.protocol == closed]
    rep["failures_allowed_table"] = {"bar": 0.90, "deffs": [str(d) for d in FAILURES_TABLE_DEFFS],
                                     "rows": [{"n": row["n"], "allowed": {str(d): v for d, v in row["allowed"].items()}} for row in failures_allowed_table(0.90)]}
    rep["snr_curve"] = snr_curve(cl, 0.90, clustered(cl, lambda r: r.is_correct_and_complete, 0.90)["deff"] if cl else None)
    lat = [t for r in cl for t in r.turn_latencies_s]
    med_lat = percentile(lat, 50)
    mean_cost = (sum(r.cost_inr_high for r in cl) / len(cl)) if cl else None
    rep["H3"] = {
        "latency_median_s": med_lat, "latency_bar_s": 2.0,
        "latency_verdict": "NO DATA" if med_lat is None else ("MET" if med_lat <= 2.0 else "NOT MET"),
        "cost_inr_mean_high_estimate": mean_cost, "cost_bar_inr": 9.0,
        "cost_verdict": "NO DATA" if mean_cost is None else ("MET" if mean_cost <= 9.0 else "NOT MET"),
        "note": "cost uses the upper estimate (context re-billed each turn); see docs/EVAL_PROTOCOL.md",
    }
    rep["H4"] = escalation_report([r for r in runs if r.protocol == closed])
    rep["confirmation_speed"] = {
        "closed_loop_confirmation_time_s": rep["by_protocol"].get(closed, {}).get("confirmation_time_s"),
        "closed_loop_total_confirmation_time_s": rep["by_protocol"].get(closed, {}).get("total_confirmation_time_s"),
        "caveat": "With simulated speakers this includes the simulated reaction delay; real timing needs human sessions.",
    }
    if human_runs is not None:
        rep["human_arm"] = summarize_human_arm(human_runs)
    return rep


# ---------------------------------------------------------------------- markdown
def _pct(p: Optional[float]) -> str:
    return "n/a" if p is None or (isinstance(p, float) and math.isnan(p)) else f"{100 * p:.1f}%"


def _pp(d: dict[str, Any]) -> str:
    if not d or d.get("n") in (0, None):
        return "n/a (n=0)"
    return f"{_pct(d['p'])} ({d['k']}/{d['n']}; 95% CI {_pct(d['lo'])} to {_pct(d['hi'])})"


def _t(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def _cluster_line(blk: dict[str, Any]) -> str:
    c = blk["cluster"]
    if blk["correct_and_complete"]["n"] == 0:
        return "no runs in this group"
    est = "not estimable" if c["deff_estimated"] is None else f"estimated {c['deff_estimated']:.2f}"
    txt = (f"interval allows for speakers: design effect {c['deff']:.2f} ({est}; never below {DEFF_FLOOR}), {c['n_speakers']} speaker voice(s), "
           f"worth about {c['n_effective']:.0f} independent runs. A plain interval that ignores speakers would say **{blk['plain_verdict']}**.")
    if c["bootstrap_lo"] is not None:
        txt += f" Speaker-block bootstrap 95% CI {_pct(c['bootstrap_lo'])} to {_pct(c['bootstrap_hi'])}."
    if c["few_speakers"]:
        txt += f" Only {c['n_speakers']} speaker voice(s): treat the interval as a rough guide and add voices or people."
    return txt


def _render_human_arm(human: dict[str, Any]) -> list[str]:
    lines = [
        "",
        "## Human arm (validity check)",
        "",
        f"Sales: {human['n_sales']}. People: {human['n_people']}.",
        "",
        "| Group | Sales | First-pass accuracy | Final-record accuracy |",
        "|---|---:|---|---|",
    ]

    def append_row(label: str, values: dict[str, Any]) -> None:
        first, final = values["first_pass"], values["final_record"]
        lines.append(f"| {label} | {final['n']} | {_pp(first)} | {_pp(final)} |")

    append_row("All", human["accuracy"])
    for language, values in human["by_language"].items():
        append_row(f"Language: {language}", values)
    for noise, values in human["by_noise"].items():
        append_row(f"Noise: {noise}", values)

    lines.extend(
        [
            "",
            "| Confirmation-time measure | n | Median (s) | p90 (s) | Maximum (s) |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for label, key in (
        ("Current version", "confirmation_time_s"),
        ("Including earlier rounds", "total_confirmation_time_s"),
    ):
        spread = human[key]
        lines.append(
            f"| {label} | {spread['n']} | {_t(spread['median'])} | "
            f"{_t(spread['p90'])} | {_t(spread['max'])} |"
        )
    lines.extend(
        [
            "",
            "A human arm of this size cannot clear the 90% bar once speaker clustering is allowed for. "
            "It checks whether real voices behave like the synthetic ones.",
        ]
    )
    return lines


def render_markdown(rep: dict[str, Any]) -> str:
    L: list[str] = ["# Saakshi evaluation report", ""]
    if rep.get("synthetic_fallback"):
        L += ["> **WARNING: some or all audio came from the offline stand-in, not Gemini TTS. These numbers test the plumbing only "
              "and MUST NOT be reported as accuracy.**", ""]
    L += [f"Runs: {rep['n_runs']} ({rep['n_error_runs']} failed and excluded). Protocols: {', '.join(rep['protocols'])}.", ""]
    nwr = rep.get("number_words_review")
    if nwr:
        unchecked = [n for n, v in (("Hindi", nwr["hi"]), ("Punjabi", nwr["pa"])) if not v]
        L += [("> " if unchecked else "") + rep["number_words_review_line"]
              + (f" **Do not report {' or '.join(unchecked)} results until a native speaker has checked the words** (docs/EVAL_PROTOCOL.md)." if unchecked else ""), ""]
    if rep["n_error_runs"]:
        L += ["Failed-run reasons: " + "; ".join(f"{k or '?'} x{v}" for k, v in rep["errors"].items()), ""]

    L += ["## Headline (pre-declared bars)", ""]
    h2 = rep["H2"]
    L += [f"- **H2, numbers right in loud noise** ({h2['population']}): {_pp(h2['correct_and_complete'])} against a bar of 90%: "
          f"**{h2['verdict']}**."]
    L.append("  - " + _cluster_line(h2))
    for lg, v in h2["by_language"].items():
        L.append(f"  - {lg}: {_pp(v)} **{v['verdict']}**")
    L.append(f"  - **first pass** (what the agent heard, before any read-back; no first proposal counts as wrong): {_pp(h2['first_pass_C'])} "
             f"**{h2['first_pass_C']['verdict']}**. Final and first pass are shown together so the bar cannot be read as hiding human correction.")
    fa = h2["failures_allowed"]
    L.append(f"  - failures: {fa['failures']} of {fa['n']}; at most {'none can' if fa['at_deff'] is None else fa['at_deff']} may fail for this interval to clear "
             f"the bar (a plain interval would allow {'none' if fa['plain'] is None else fa['plain']}).")
    if h2["verdict"] == "INCONCLUSIVE" and h2.get("n_needed_to_pass_at_observed_rate"):
        L.append(f"  - at this observed rate, about {h2['n_needed_to_pass_at_observed_rate']} loud-noise runs would be needed for the interval to clear 90%")
    for key, label, bar in (("H2_noisy", "H2, noisy (market 10 dB, market 5 dB, TV 5 dB)", "90%"), ("H2_quiet", "H2, quiet", "95%")):
        blk = rep[key]
        extra = ""
        if blk["verdict"] == "INCONCLUSIVE" and blk.get("n_needed_to_pass_at_observed_rate"):
            extra = f" (about {blk['n_needed_to_pass_at_observed_rate']} runs would be needed at this rate)"
        L.append(f"- **{label}**: {_pp(blk['correct_and_complete'])} against a bar of {bar}: **{blk['verdict']}**{extra}.")
        L.append("  - " + _cluster_line(blk))
        L.append(f"  - first pass: {_pp(blk['first_pass_C'])} **{blk['first_pass_C']['verdict']}**")
    pf = rep["H2_quiet"]["per_field_all_scenarios"], rep["H2_noisy"]["per_field_all_scenarios"], h2["per_field_all_scenarios"]
    L.append("  - per-field accuracy (the deck's wording; fields of one sale are not independent, so these intervals are too narrow to judge a bar by): "
             f"quiet {_pp(pf[0])}; noisy {_pp(pf[1])}; loud {_pp(pf[2])}")
    for key in ("H1_pooled_E", "H1_pooled_notC"):
        c = rep["comparisons"].get(key)
        if c:
            what = "committed-record errors" if c["metric"] == "E" else "not correct-and-complete"
            verdict_txt = f" **{rep['H1']['verdict']}**." if key == "H1_pooled_E" else ""
            L.append(f"- **H1, {what}**, {c['a']} vs {c['b']}: {_pct(c['rate_a'])} vs {_pct(c['rate_b'])}; reduction "
                     f"{c['reduction_points']} points (95% CI {c['reduction_ci95_points']}); discordant pairs {c['discordant']}; "
                     f"exact McNemar p = {c['mcnemar_exact_p']:.4f}; {c['n_pairs']} pairs ({c['dropped_pairs']} dropped).{verdict_txt}")
    h3 = rep["H3"]
    L.append(f"- **H3**: median turn latency {_t(h3['latency_median_s'])} s (bar 2.0 s): **{h3['latency_verdict']}**; "
             f"mean cost Rs {_t(h3['cost_inr_mean_high_estimate'])} per receipt, upper estimate (bar Rs 9): **{h3['cost_verdict']}**.")
    h4 = rep["H4"]
    L.append(f"- **H4**: seeded violations escalated {_pp(h4['sensitivity'])}; false escalations {_pp(h4['false_escalation'])}: "
             f"**{h4['verdict']}**.")
    cs = rep["confirmation_speed"]["closed_loop_confirmation_time_s"] or {}
    L.append(f"- **Two-party confirmation time** (read-back start to second confirmation): median {_t(cs.get('median'))} s, "
             f"p90 {_t(cs.get('p90'))} s, n={cs.get('n', 0)}. {rep['confirmation_speed']['caveat']}")
    L += ["", "## Controls", ""]
    for key in ("control_quiet_E", "control_extra_turn_E"):
        c = rep["comparisons"].get(key)
        if c:
            L.append(f"- `{key}` ({c['a']} vs {c['b']}): {_pct(c['rate_a'])} vs {_pct(c['rate_b'])}, reduction {c['reduction_points']} points "
                     f"(CI {c['reduction_ci95_points']}), p = {c['mcnemar_exact_p']:.4f}, n = {c['n_pairs']}.")
    L += ["", "## By protocol and noise", "",
          "| protocol | noise | runs | correct and complete | errors | first pass right | median turn latency s | median confirm s |",
          "|---|---|---|---|---|---|---|---|"]
    for k, s in rep["by_protocol_noise"].items():
        p, n = k.split("|")
        L.append(f"| {p} | {n} | {s['n_runs']} | {_pp(s['correct_and_complete'])} | {_pp(s['error_per_scenario'])} | "
                 f"{_pp(s['first_pass_correct'])} | {_t(s['turn_latency_s']['median'])} | {_t(s['confirmation_time_s']['median'])} |")
    sc_rows = rep["snr_curve"]["rows"]
    if sc_rows:
        low = rep["snr_curve"]["lowest_snr_all_pass_db"]
        L += ["", "## Accuracy against noise (closed loop, correct and complete)", "",
              "Quietest first. The interval allows for speakers. SNR is over speech-active frames; the realised figure is the median the mixer measured.", "",
              "| noise | target SNR dB | realised SNR dB | runs | correct and complete | clears 90%? |", "|---|---|---|---|---|---|"]
        for row in sc_rows:
            L.append(f"| {row['noise']} | {'n/a' if row['snr_db'] is None else f'{row['snr_db']:g}'} | "
                     f"{'n/a' if row['realised_snr_db'] is None else f'{row['realised_snr_db']:.1f}'} | {row['n']} | "
                     f"{_pp({'k': row['k'], 'n': row['n'], 'p': row['p'], 'lo': row['lo'], 'hi': row['hi']})} | {row['verdict']} |")
        L.append("")
        L.append("Lowest SNR at which every condition at or above it clears 90%: "
                 + ("none" if low is None else f"{low:g} dB") + ". (Whole-clip and A-weighted SNR are not the same thing; this is the harness's active-frame SNR.)")
    ft = rep["failures_allowed_table"]
    L += ["", "## How many runs can fail", "",
          f"Raw runs in a group against the most failures that still let the interval clear {int(100 * ft['bar'])}%, at each design effect. "
          "Plan the run size from this table before the test run.", "",
          "| runs | " + " | ".join(f"DEFF {d}" for d in ft["deffs"]) + " |", "|---|" + "---|" * len(ft["deffs"])]
    for row in ft["rows"]:
        L.append(f"| {row['n']} | " + " | ".join("cannot" if row["allowed"][d] is None else str(row["allowed"][d]) for d in ft["deffs"]) + " |")
    for title, key in (("language", "by_protocol_language"), ("violation type", "by_protocol_violation"),
                       ("operator self-correction", "by_protocol_selfcorrect")):
        L += ["", f"## By protocol and {title}", "", "| protocol | group | runs | correct and complete | errors | first pass right |", "|---|---|---|---|---|---|"]
        for k, s in rep[key].items():
            p, g = k.split("|")
            L.append(f"| {p} | {g} | {s['n_runs']} | {_pp(s['correct_and_complete'])} | {_pp(s['error_per_scenario'])} | {_pp(s['first_pass_correct'])} |")
    L += ["", "## Read-back catch rate (closed loop)", ""]
    for p, s in rep["by_protocol"].items():
        if p == "closed_loop":
            L.append(f"- Of runs where the first proposal had a wrong number, the final record was right in {_pp(s['catch_rate'])}.")
    L += ["", "## Limits to state with these numbers", "",
          "- Speakers are synthetic (Gemini TTS) and the noise is procedural unless a recorded track was supplied; this is a pilot, not field validation.",
          "- The simulated seller notices every wrong read-back unless a miss rate is set; real people miss errors. See the miss-rate sensitivity runs.",
          "- Confirmation time with simulated speakers includes the simulated reaction delay.",
          "- Numeric accuracy is measured on the recorded numeric fields of the final record, not on transcripts.", ""]
    if "human_arm" in rep:
        L.extend(_render_human_arm(rep["human_arm"]))
    return "\n".join(L)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Analyse Saakshi evaluation runs (JSONL).")
    ap.add_argument("runs", help="results .jsonl")
    ap.add_argument("--human", help="optional human-arm runs .jsonl")
    ap.add_argument("--out", help="write the markdown report here")
    ap.add_argument("--json", help="write the full report as JSON here")
    ns = ap.parse_args(argv)
    rep = analyze(load_runs(ns.runs), human_runs=load_runs(ns.human) if ns.human else None)
    md = render_markdown(rep)
    if ns.out:
        Path(ns.out).write_text(md, encoding="utf-8")
    if ns.json:
        Path(ns.json).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
