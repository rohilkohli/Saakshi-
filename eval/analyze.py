"""Analysis of evaluation runs: intervals, paired tests, and verdicts against bars declared in advance.

Pre-declared decisions (docs/EVAL_PROTOCOL.md; change them there BEFORE looking at results, not after):
  E  = a record exists (committed or pending approval) and at least one numeric field is wrong.
  C  = a record exists and all numeric fields are right ("correct and complete"). Denominator: all scenarios.
  H1 = closed loop reduces E versus open loop, paired by scenario, exact McNemar test.
  H2 = numeric accuracy after confirmation, three populations (the deck's "95% quiet / 90% noisy" plus the shortlisting email's loud bar):
       quiet >= 95%; noisy (market 10 dB, market 5 dB, TV 5 dB) >= 90%; loud (market 5 dB, TV 5 dB) >= 90%. The verdict uses the strict
       per-sale measure C and the Wilson interval, not the point estimate. Per-field accuracy is reported alongside (see h2_block).
  H3 = median turn latency <= 2.0 s; mean cost per receipt <= Rs 9.
  H4 = every seeded violation escalated; false escalations <= 10%.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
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


def n_for_pass(p_hat: float, bar: float = 0.90, max_n: int = 5000) -> Optional[int]:
    """Smallest sample size at which a true rate of p_hat would give a Wilson lower bound at or above the bar. Use it to decide how
    many loud-noise runs are worth paying for. None if it cannot be reached (p_hat at or below the bar)."""
    if p_hat <= bar:
        return None
    for n in range(10, max_n + 1):
        if wilson(round(p_hat * n), n)[0] >= bar:
            return n
    return None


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
    k = sum(r.is_correct_and_complete for r in runs)
    kf = sum(sum(1 for ok in r.fields_correct.values() if ok) for r in runs)  # a run with no record has 0 of 3 fields right
    first = [r for r in runs if r.first_pass_correct is not None]
    return {
        "bar": bar, "population": population,
        "correct_and_complete": prop(k, n), "verdict": verdict(k, n, bar),
        "per_field_all_scenarios": prop(kf, 3 * n),
        "by_language": {lg: {**prop(sum(r.is_correct_and_complete for r in g), len(g)),
                             "verdict": verdict(sum(r.is_correct_and_complete for r in g), len(g), bar)}
                        for lg, g in sorted(group_by(runs, lambda r: r.language).items())},
        "first_pass_correct": prop(sum(bool(r.first_pass_correct) for r in first), len(first)),
        "n_needed_to_pass_at_observed_rate": n_for_pass(k / n, bar) if n else None,
    }


def analyze(runs: Sequence[Run], *, closed: str = "closed_loop", open_: str = "open_loop",
            control: str = "open_loop_extra_turn") -> dict[str, Any]:
    good = [r for r in runs if r.error is None]
    errors = [r for r in runs if r.error is not None]
    rep: dict[str, Any] = {
        "n_runs": len(runs), "n_error_runs": len(errors),
        "errors": _count((r.error or "")[:80] for r in errors),
        "synthetic_fallback": any(r.synthetic_fallback for r in runs),
        "protocols": sorted({r.protocol for r in runs}),
    }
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


def render_markdown(rep: dict[str, Any]) -> str:
    L: list[str] = ["# Saakshi evaluation report", ""]
    if rep.get("synthetic_fallback"):
        L += ["> **WARNING: some or all audio came from the offline stand-in, not Gemini TTS. These numbers test the plumbing only "
              "and MUST NOT be reported as accuracy.**", ""]
    L += [f"Runs: {rep['n_runs']} ({rep['n_error_runs']} failed and excluded). Protocols: {', '.join(rep['protocols'])}.", ""]
    if rep["n_error_runs"]:
        L += ["Failed-run reasons: " + "; ".join(f"{k or '?'} x{v}" for k, v in rep["errors"].items()), ""]

    L += ["## Headline (pre-declared bars)", ""]
    h2 = rep["H2"]
    L += [f"- **H2, numbers right in loud noise** ({h2['population']}): {_pp(h2['correct_and_complete'])} against a bar of 90%: "
          f"**{h2['verdict']}**."]
    for lg, v in h2["by_language"].items():
        L.append(f"  - {lg}: {_pp(v)} **{v['verdict']}**")
    L.append(f"  - first-pass (before read-back) numbers right: {_pp(h2['first_pass_correct'])}")
    if h2["verdict"] == "INCONCLUSIVE" and h2.get("n_needed_to_pass_at_observed_rate"):
        L.append(f"  - at this observed rate, about {h2['n_needed_to_pass_at_observed_rate']} loud-noise runs would be needed for the interval to clear 90%")
    for key, label, bar in (("H2_noisy", "H2, noisy (market 10 dB, market 5 dB, TV 5 dB)", "90%"), ("H2_quiet", "H2, quiet", "95%")):
        blk = rep[key]
        extra = ""
        if blk["verdict"] == "INCONCLUSIVE" and blk.get("n_needed_to_pass_at_observed_rate"):
            extra = f" (about {blk['n_needed_to_pass_at_observed_rate']} runs would be needed at this rate)"
        L.append(f"- **{label}**: {_pp(blk['correct_and_complete'])} against a bar of {bar}: **{blk['verdict']}**{extra}.")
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
    return "\n".join(L)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Analyse Saakshi evaluation runs (JSONL).")
    ap.add_argument("runs", help="results .jsonl")
    ap.add_argument("--out", help="write the markdown report here")
    ap.add_argument("--json", help="write the full report as JSON here")
    ns = ap.parse_args(argv)
    rep = analyze(load_runs(ns.runs))
    md = render_markdown(rep)
    if ns.out:
        Path(ns.out).write_text(md, encoding="utf-8")
    if ns.json:
        Path(ns.json).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
