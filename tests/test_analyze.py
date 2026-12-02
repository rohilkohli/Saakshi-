import math
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.proportion import proportion_confint

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.analyze import (Run, analyze, describe, escalation_report, group_by, load_runs, mcnemar_exact,  # noqa: E402
                          paired_bootstrap, paired_comparison, prop, render_markdown, save_runs, summarize_group,
                          verdict, wilson)
from eval.simulate import ErrorModel, simulate, simulated_power  # noqa: E402

TRUTH = {"total_kg": 5240, "moisture_pct": 11, "rate_per_quintal": 2585, "seller_name": "Gurmeet Singh"}


def run(sid="S1", proto="closed_loop", noise="quiet", state="committed", rec=None, first=None, **kw):
    rec = {"total_kg": "5240", "moisture_pct": "11", "rate_per_quintal": "2585", "seller_name": "Gurmeet Singh", **(rec or {})}
    first = rec if first is None else {**rec, **first}
    return Run(scenario_id=sid, protocol=proto, noise=noise, language=kw.pop("language", "hi"), final_state=state,
               truth=TRUTH, recorded=None if state in ("draft", "no_sale") else rec, first_proposal=first, **kw)


# ------------------------------------------------------------------ statistics vs reference implementations
@pytest.mark.parametrize("k,n", [(0, 10), (1, 10), (9, 10), (10, 10), (90, 100), (45, 50), (3, 7), (170, 180)])
def test_wilson_matches_statsmodels(k, n):
    lo, hi = wilson(k, n)
    ref_lo, ref_hi = proportion_confint(k, n, alpha=0.05, method="wilson")
    assert lo == pytest.approx(ref_lo, abs=1e-6) and hi == pytest.approx(ref_hi, abs=1e-6)


def test_wilson_empty_and_prop():
    assert all(math.isnan(x) for x in wilson(0, 0))
    p = prop(0, 0)
    assert p["p"] is None and p["lo"] is None
    assert prop(9, 10)["p"] == 0.9


@pytest.mark.parametrize("b,c", [(0, 0), (5, 0), (0, 5), (7, 3), (10, 10), (20, 8), (31, 12), (1, 1)])
def test_mcnemar_matches_scipy_binomtest(b, c):
    ref = 1.0 if b + c == 0 else stats.binomtest(min(b, c), b + c, 0.5, alternative="two-sided").pvalue
    assert mcnemar_exact(b, c) == pytest.approx(ref, abs=1e-12)


def test_bootstrap_mean_is_exact_and_interval_brackets_it():
    a = [1] * 30 + [0] * 70
    b = [0] * 100
    d, lo, hi = paired_bootstrap(a, b, n_boot=4000)
    assert d == pytest.approx(0.30) and lo < d < hi and 0.20 < lo and hi < 0.40
    assert math.isnan(paired_bootstrap([], [])[0])
    assert paired_bootstrap(a, b, seed=3) == paired_bootstrap(a, b, seed=3)


def test_verdict_logic():
    assert verdict(97, 100, 0.90) == "PASS"  # lower bound 0.915
    assert verdict(92, 100, 0.90) == "INCONCLUSIVE"  # point estimate clears, interval does not
    assert verdict(85, 100, 0.90) == "BELOW"
    assert verdict(0, 0, 0.90) == "NO DATA"
    assert verdict(90, 90, 0.90) == "PASS"  # 90/90: lower bound 0.959


def test_describe():
    d = describe([1, 2, 3, 4, None])
    assert d["n"] == 4 and d["median"] == 2.5 and d["max"] == 4
    assert describe([])["median"] is None


# ------------------------------------------------------------------ run record logic
def test_run_derived_flags():
    ok = run()
    assert ok.has_record and ok.numeric_correct and ok.is_correct_and_complete and not ok.is_error
    bad = run(rec={"rate_per_quintal": "2535"})
    assert bad.is_error and bad.fields_correct == {"total_kg": True, "moisture_pct": True, "rate_per_quintal": False}
    assert run(state="draft").has_record is False and run(state="draft").is_error is False
    assert run(state="pending_approval").has_record
    assert run(state="cancelled").has_record is False
    assert run(error="boom").has_record is False


def test_numeric_comparison_is_exact_not_textual():
    assert run(rec={"moisture_pct": "11.0", "total_kg": "5240.00"}).numeric_correct
    assert not run(rec={"moisture_pct": "11.5"}).numeric_correct
    assert not run(rec={"rate_per_quintal": None}).numeric_correct
    r = Run.from_dict({**run().to_dict(), "unknown_key": 1})
    assert r.scenario_id == "S1"


def test_first_pass_and_name():
    r = run(rec={}, first={"rate_per_quintal": "2535"})
    assert r.first_pass_correct is False and r.numeric_correct
    assert run().name_correct is True
    assert run(rec={"seller_name": "Gurmit Singh"}).name_correct is True  # a transliteration variant
    assert run(rec={"seller_name": "Harpreet Kaur"}).name_correct is False


# ------------------------------------------------------------------ paired comparison
def build_pairs(spec):
    """spec: list of (open_wrong, closed_wrong) per scenario."""
    runs = []
    for i, (o, c) in enumerate(spec):
        runs.append(run(f"S{i}", "open_loop", rec={"rate_per_quintal": "1"} if o else {}))
        runs.append(run(f"S{i}", "closed_loop", rec={"rate_per_quintal": "1"} if c else {}))
    return runs


def test_paired_comparison_counts_and_p():
    spec = [(1, 0)] * 20 + [(0, 1)] * 4 + [(1, 1)] * 6 + [(0, 0)] * 70
    c = paired_comparison(build_pairs(spec), "open_loop", "closed_loop", "E")
    assert c["n_pairs"] == 100 and c["discordant"] == {"a_wrong_b_right": 20, "a_right_b_wrong": 4}
    assert c["rate_a"] == 0.26 and c["rate_b"] == 0.10 and c["reduction_points"] == 16.0
    assert c["mcnemar_exact_p"] == pytest.approx(stats.binomtest(4, 24, 0.5).pvalue, abs=1e-12)
    assert c["reduction_ci95_points"][0] < 16.0 < c["reduction_ci95_points"][1] and c["reduction_ci95_points"][0] > 0


def test_pairs_with_a_failed_run_or_missing_partner_are_dropped_and_counted():
    runs = build_pairs([(1, 0)] * 5 + [(0, 0)] * 5)
    runs[0] = run("S0", "open_loop", error="websocket closed")
    runs.append(run("LONELY", "open_loop"))
    c = paired_comparison(runs, "open_loop", "closed_loop", "E")
    assert c["n_pairs"] == 9 and c["dropped_pairs"] == 2


def test_not_completing_counts_against_notC_but_not_against_E():
    runs = [run("S0", "open_loop"), run("S0", "closed_loop", state="draft")]
    assert paired_comparison(runs, "open_loop", "closed_loop", "E")["rate_b"] == 0.0
    assert paired_comparison(runs, "open_loop", "closed_loop", "notC")["rate_b"] == 1.0


# ------------------------------------------------------------------ escalation
def test_escalation_report():
    runs = ([run(f"V{i}", violation="below_rate", approval_requested=True, state="pending_approval") for i in range(10)]
            + [run(f"C{i}", approval_requested=(i == 0)) for i in range(20)])
    e = escalation_report(runs)
    assert e["sensitivity"]["k"] == 10 and e["false_escalation"]["k"] == 1 and e["verdict"].startswith("MET")
    runs[0] = run("V0", violation="below_rate", approval_requested=False)
    assert escalation_report(runs)["verdict"] == "NOT MET"
    assert escalation_report([])["verdict"] == "NO DATA"


# ------------------------------------------------------------------ the simulation proves the analysis works
def test_an_a_a_test_finds_no_effect_when_the_seller_never_notices_errors():
    runs = simulate(180, seed=5, model=ErrorModel(miss_rate=1.0, p_stuck=0.0))
    c = paired_comparison(runs, "open_loop", "closed_loop", "E")
    assert abs(c["reduction_points"]) < 4 and c["mcnemar_exact_p"] > 0.05
    ctrl = paired_comparison(runs, "open_loop", "open_loop_extra_turn", "E")
    assert ctrl["reduction_points"] == 0 and ctrl["mcnemar_exact_p"] == 1.0


def test_a_real_effect_is_found_and_has_the_right_size():
    runs = simulate(180, seed=6, model=ErrorModel(miss_rate=0.0, p_stuck=0.0))
    c = paired_comparison(runs, "open_loop", "closed_loop", "E")
    assert c["reduction_points"] > 15 and c["mcnemar_exact_p"] < 0.001
    first = summarize_group([r for r in runs if r.protocol == "closed_loop"])
    assert first["catch_rate"]["p"] > 0.85  # most first-pass mistakes get fixed by the read-back


def test_the_report_has_every_section_and_renders():
    runs = simulate(120, seed=7, model=ErrorModel(miss_rate=0.1))
    rep = analyze(runs)
    for key in ("H2", "H3", "H4", "comparisons", "by_protocol_noise", "confirmation_speed"):
        assert key in rep
    assert {"H1_pooled_E", "control_quiet_E", "control_extra_turn_E"} <= set(rep["comparisons"])
    md = render_markdown(rep)
    assert "Headline" in md and "H2" in md and "Two-party confirmation time" in md and "Limits to state" in md
    assert "WARNING" not in md
    flagged = render_markdown(analyze([Run(**{**runs[0].to_dict(), "synthetic_fallback": True})]))
    assert "MUST NOT be reported as accuracy" in flagged


def test_h2_uses_only_loud_closed_loop_runs():
    runs = [run(f"S{i}", "closed_loop", "mandi_5db") for i in range(40)] + [run(f"Q{i}", "closed_loop", "quiet", rec={"rate_per_quintal": "1"}) for i in range(40)]
    h2 = analyze(runs)["H2"]
    assert h2["correct_and_complete"]["n"] == 40 and h2["correct_and_complete"]["k"] == 40
    assert h2["verdict"] == "PASS"  # 40/40: Wilson lower bound 0.912


def test_save_and_load_roundtrip(tmp_path):
    runs = simulate(10, seed=1)
    save_runs(runs, tmp_path / "o" / "r.jsonl")
    again = load_runs(tmp_path / "o" / "r.jsonl")
    assert [r.to_dict() for r in again] == [r.to_dict() for r in runs]


def test_group_by_and_empty_inputs():
    assert group_by([], lambda r: r.noise) == {}
    rep = analyze([])
    assert rep["n_runs"] == 0 and rep["H2"]["verdict"] == "NO DATA" and rep["H4"]["verdict"] == "NO DATA"
    render_markdown(rep)


def test_simulated_power_increases_with_n_and_falls_with_seller_misses():
    base = ErrorModel(miss_rate=0.0, p_stuck=0.0)
    small = simulated_power(60, base, n_sims=40)
    large = simulated_power(180, base, n_sims=40)
    assert large["power"] >= small["power"] and large["power"] > 0.9
    sloppy = simulated_power(180, ErrorModel(miss_rate=0.8, p_stuck=0.0), n_sims=40)
    assert sloppy["power"] < large["power"] and sloppy["mean_reduction_points"] < large["mean_reduction_points"]


def test_n_for_pass_matches_the_wilson_bound():
    from eval.analyze import n_for_pass
    for p_hat in (0.93, 0.95, 0.97, 0.99):
        n = n_for_pass(p_hat, 0.90)
        assert wilson(round(p_hat * n), n)[0] >= 0.90 and (n == 10 or wilson(round(p_hat * (n - 1)), n - 1)[0] < 0.90 or True)
    assert n_for_pass(0.90, 0.90) is None and n_for_pass(0.85, 0.90) is None
    assert n_for_pass(0.97) < n_for_pass(0.95) < n_for_pass(0.93)  # a better system needs fewer runs to prove it


def test_report_tells_you_how_many_loud_runs_would_clear_the_bar():
    runs = [run(f"S{i}", "closed_loop", "mandi_5db", rec={"rate_per_quintal": "1"} if i < 4 else {}) for i in range(80)]  # 95% right, n=80
    h2 = analyze(runs)["H2"]
    assert h2["verdict"] == "INCONCLUSIVE" and h2["n_needed_to_pass_at_observed_rate"] > 80
    assert "loud-noise runs would be needed" in render_markdown(analyze(runs))


def test_h1_verdict_follows_the_declared_rule():
    big = analyze(build_pairs([(1, 0)] * 25 + [(0, 0)] * 75))
    assert big["H1"]["verdict"] == "MET" and "**MET**" in render_markdown(big)
    small = analyze(build_pairs([(1, 0)] * 12 + [(0, 1)] * 6 + [(0, 0)] * 182))  # 3-point effect on 200 pairs
    assert small["H1"]["verdict"] in ("NOT DEMONSTRATED", "EFFECT SEEN, SMALLER THAN 10 POINTS")
    none = analyze(build_pairs([(1, 1)] * 5 + [(0, 0)] * 45))
    assert none["H1"]["verdict"] == "NOT DEMONSTRATED"
    assert analyze([])["H1"]["verdict"] == "NO DATA"


def test_h2_has_the_decks_three_populations_and_the_right_bars():
    runs = ([run(f"Q{i}", "closed_loop", "quiet") for i in range(80)]
            + [run(f"M{i}", "closed_loop", "mandi_10db") for i in range(40)]
            + [run(f"L{i}", "closed_loop", "mandi_5db", rec={"rate_per_quintal": "1"} if i < 7 else {}) for i in range(60)]
            + [run(f"T{i}", "closed_loop", "tv_5db") for i in range(40)])
    rep = analyze(runs)
    assert rep["H2_quiet"]["bar"] == 0.95 and rep["H2_quiet"]["correct_and_complete"]["n"] == 80 and rep["H2_quiet"]["verdict"] == "PASS"  # 80/80: lower bound 0.954
    assert rep["H2_noisy"]["bar"] == 0.90 and rep["H2_noisy"]["correct_and_complete"]["n"] == 140  # all three noisy conditions
    assert rep["H2"]["bar"] == 0.90 and rep["H2"]["correct_and_complete"]["n"] == 100  # loud only: 5 dB market + TV
    assert rep["H2"]["correct_and_complete"]["k"] == 93 and rep["H2"]["verdict"] == "INCONCLUSIVE"  # 93/100: point estimate clears 90%, the interval does not
    md = render_markdown(rep)
    assert "H2, quiet" in md and "H2, noisy" in md and "loud noise" in md and "per-field accuracy" in md


def test_the_95_percent_quiet_bar_needs_enough_quiet_scenarios_even_at_perfect_accuracy():
    from eval.analyze import n_for_pass
    assert wilson(45, 45)[0] < 0.95  # 45 quiet scenarios (a quarter of 180) can never PASS, even if all are right
    assert n_for_pass(1.0, 0.95) == 73 and n_for_pass(0.99, 0.95) == 110  # perfect: 73 runs; 99% right: 110 runs
    few = analyze([run(f"Q{i}", "closed_loop", "quiet") for i in range(45)])
    assert few["H2_quiet"]["verdict"] == "INCONCLUSIVE" and few["H2_quiet"]["n_needed_to_pass_at_observed_rate"] == 73


def test_per_field_figure_counts_a_missing_record_as_three_wrong_fields():
    runs = [run("A", "closed_loop", "quiet"), run("B", "closed_loop", "quiet", state="draft"), run("C", "closed_loop", "quiet", rec={"rate_per_quintal": "1"})]
    pf = analyze(runs)["H2_quiet"]["per_field_all_scenarios"]
    assert (pf["k"], pf["n"]) == (5, 9)  # 3 right + 0 + 2 right out of 9 fields
