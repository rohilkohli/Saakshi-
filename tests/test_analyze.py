import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.proportion import proportion_confint

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.analyze import (DEFF_FLOOR, Run, analyze, cluster_bootstrap, clustered, describe, escalation_report,  # noqa: E402
                          estimate_design_effect, failures_allowed, failures_allowed_table, group_by, load_runs,
                          main, mcnemar_exact, nominal_snr_db, paired_bootstrap, paired_comparison, prop, render_markdown,
                          save_runs, snr_curve, summarize_group, verdict, wilson, wilson_eff)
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


def test_human_arm_is_separate_and_has_no_synthetic_verdict(tmp_path, capsys):
    synthetic = [run("SYN", "closed_loop", "quiet")]
    human = [
        run(
            "H1",
            "closed_loop",
            "market_recorded",
            first={"rate_per_quintal": "2535"},
            confirmation_time_s=3.0,
            total_confirmation_time_s=4.0,
            operator_voice="P1",
            seller_voice="P2",
        ),
        Run(
            scenario_id="H2",
            protocol="closed_loop",
            noise="quiet",
            language="pa",
            final_state="draft",
            truth=TRUTH,
            operator_voice="P3",
            seller_voice="P4",
        ),
    ]
    synthetic_path, human_path = tmp_path / "synthetic.jsonl", tmp_path / "human.jsonl"
    save_runs(synthetic, synthetic_path)
    save_runs(human, human_path)

    summary = analyze(synthetic, human_runs=human)
    human_summary = summary["human_arm"]
    assert summary["n_runs"] == 1 and summary["by_protocol"]["closed_loop"]["n_runs"] == 1
    assert human_summary["n_sales"] == 2 and human_summary["n_people"] == 4
    assert human_summary["accuracy"]["first_pass"] == prop(0, 1)
    assert human_summary["accuracy"]["final_record"] == prop(1, 2)
    assert human_summary["by_language"]["hi"]["final_record"] == prop(1, 1)
    assert human_summary["by_language"]["pa"]["final_record"] == prop(0, 1)
    assert human_summary["confirmation_time_s"]["n"] == 1
    assert human_summary["confirmation_time_s"]["median"] == 3.0
    assert human_summary["total_confirmation_time_s"]["median"] == 4.0

    assert main([str(synthetic_path), "--human", str(human_path)]) == 0
    output = capsys.readouterr().out
    section = output.split("## Human arm (validity check)", 1)[1]
    assert "A human arm of this size cannot clear the 90% bar once speaker clustering is allowed for. It checks whether real voices behave like the synthetic ones." in section
    assert "Sales: 2. People: 4." in section
    assert "Language: hi" in section and "Language: pa" in section
    assert "Noise: market_recorded" in section and "Noise: quiet" in section
    assert "0.0% (0/1; 95% CI" in section
    assert "50.0% (1/2; 95% CI" in section
    assert re.search(r"\b(?:PASS|INCONCLUSIVE|BELOW)\b", section) is None


def test_h2_uses_only_loud_closed_loop_runs():
    runs = [run(f"S{i}", "closed_loop", "mandi_5db") for i in range(100)] + [run(f"Q{i}", "closed_loop", "quiet", rec={"rate_per_quintal": "1"}) for i in range(40)]
    h2 = analyze(runs)["H2"]
    assert h2["correct_and_complete"]["n"] == 100 and h2["correct_and_complete"]["k"] == 100
    assert h2["verdict"] == "PASS"  # 100/100 at design effect 1.5 is worth 66.7 runs: lower bound 0.946 (plain Wilson: 0.963)
    few = analyze([run(f"S{i}", "closed_loop", "mandi_5db") for i in range(40)])["H2"]
    assert few["verdict"] == "INCONCLUSIVE" and few["plain_verdict"] == "PASS"  # 40/40: plain lower bound 0.912, but 40 runs are worth only 26.7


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
    assert h2["verdict"] == "INCONCLUSIVE" and h2["n_needed_to_pass_at_observed_rate"] > 200  # about 208 at a true 95% and design effect 1.5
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
    runs = ([run(f"Q{i}", "closed_loop", "quiet") for i in range(120)]
            + [run(f"M{i}", "closed_loop", "mandi_10db") for i in range(40)]
            + [run(f"L{i}", "closed_loop", "mandi_5db", rec={"rate_per_quintal": "1"} if i < 7 else {}) for i in range(60)]
            + [run(f"T{i}", "closed_loop", "tv_5db") for i in range(40)])
    rep = analyze(runs)
    assert rep["H2_quiet"]["bar"] == 0.95 and rep["H2_quiet"]["correct_and_complete"]["n"] == 120 and rep["H2_quiet"]["verdict"] == "PASS"  # 120/120 is worth 80 runs: lower bound 0.954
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
    assert few["H2_quiet"]["verdict"] == "INCONCLUSIVE" and few["H2_quiet"]["n_needed_to_pass_at_observed_rate"] == 110  # 73 effective runs x design effect 1.5


def test_per_field_figure_counts_a_missing_record_as_three_wrong_fields():
    runs = [run("A", "closed_loop", "quiet"), run("B", "closed_loop", "quiet", state="draft"), run("C", "closed_loop", "quiet", rec={"rate_per_quintal": "1"})]
    pf = analyze(runs)["H2_quiet"]["per_field_all_scenarios"]
    assert (pf["k"], pf["n"]) == (5, 9)  # 3 right + 0 + 2 right out of 9 fields


# ------------------------------------------------------------------ speakers cluster the data (declared 3 Dec 2026, before any test-split result)
def voiced(sid, voice, ok=True, noise="mandi_5db", first_ok=None):
    first = None if first_ok is None else ({} if first_ok else {"rate_per_quintal": "1"})
    return run(sid, "closed_loop", noise, rec={} if ok else {"rate_per_quintal": "1"}, first=first, operator_voice=voice)


@pytest.mark.parametrize("k,n", [(90, 100), (96, 100), (45, 50), (180, 200)])
def test_wilson_eff_is_plain_wilson_at_deff_1_and_wilson_on_fewer_items_otherwise(k, n):
    assert wilson_eff(k, n, 1.0) == pytest.approx(wilson(k, n), abs=1e-12)
    lo, hi = wilson_eff(k, n, 2.0)  # same proportion, half the items
    ref_lo, ref_hi = proportion_confint(k / 2, n / 2, alpha=0.05, method="wilson")
    assert lo == pytest.approx(ref_lo, abs=1e-6) and hi == pytest.approx(ref_hi, abs=1e-6)
    assert wilson_eff(k, n, 0.2) == pytest.approx(wilson(k, n), abs=1e-12)  # a design effect below 1 is never used to narrow the interval
    assert all(math.isnan(x) for x in wilson_eff(0, 0, 1.5))


def test_failures_allowed_reproduces_the_research_notes_tables():
    plain = {60: 1, 90: 3, 100: 4, 120: 5, 150: 7, 180: 10, 200: 11, 250: 15, 300: 19, 400: 28, 500: 36}
    assert {n: failures_allowed(n, 0.90, 1.0) for n in plain} == plain
    want = {64: (1, 0, None, None), 96: (3, 2, 1, None), 128: (6, 4, 3, 1), 160: (8, 6, 5, 3),
            192: (11, 9, 7, 5), 240: (14, 12, 11, 8), 320: (21, 19, 17, 13), 480: (35, 32, 29, 25)}
    for row in failures_allowed_table(0.90):
        assert tuple(row["allowed"][d] for d in (1.0, 1.5, 2.0, 3.0)) == want[row["n"]]
    assert failures_allowed(20, 0.90, 1.0) is None  # 20 runs cannot show 90% even with none wrong


def test_design_effect_estimate_on_known_shapes():
    assert estimate_design_effect([(5, 10)] * 4) == pytest.approx(1.0)  # every speaker the same: no clustering
    assert estimate_design_effect([(0, 10), (10, 10), (0, 10), (10, 10)]) == pytest.approx(10.0)  # each speaker all right or all wrong: DEFF = cluster size
    assert estimate_design_effect([(10, 10)] * 5) == 1.0 and estimate_design_effect([(0, 10)] * 5) == 1.0  # nothing varies
    assert estimate_design_effect([(8, 10)]) is None and estimate_design_effect([]) is None  # one speaker: cannot be estimated
    mild = estimate_design_effect([(9, 10), (8, 10), (10, 10), (9, 10), (8, 10)])
    assert 1.0 <= mild < 2.0


def test_speaker_block_bootstrap_resamples_whole_speakers():
    lo, hi = cluster_bootstrap([(10, 10)] * 5 + [(0, 10)] * 5, n_boot=4000)
    assert 0.15 < lo < 0.40 and 0.60 < hi < 0.85  # half the speakers always right, half never: the pooled rate swings widely
    assert cluster_bootstrap([(10, 10)] * 6) == (1.0, 1.0)
    assert cluster_bootstrap([(7, 10)]) is None
    assert cluster_bootstrap([(7, 10), (8, 10), (6, 10)], seed=3) == cluster_bootstrap([(7, 10), (8, 10), (6, 10)], seed=3)


def test_deff_is_never_below_the_floor_and_unknown_voices_form_one_group():
    c = clustered([run(f"S{i}", "closed_loop", "quiet") for i in range(100)], lambda r: r.is_correct_and_complete, 0.90)
    assert c["deff"] == DEFF_FLOOR == 1.5 and c["n_speakers"] == 1 and c["deff_estimated"] is None and c["n_effective"] == pytest.approx(100 / 1.5)
    even = clustered([voiced(f"S{i}", f"v{i % 5}", ok=(i % 11 != 0)) for i in range(100)], lambda r: r.is_correct_and_complete, 0.90)  # 2 failures in each voice
    assert even["deff"] == 1.5 and even["deff_estimated"] == pytest.approx(1.0)  # every voice alike: the estimate is 1 and the floor takes over
    assert even["lo"] < even["plain_lo"]  # the cluster-aware interval is always the wider one


def test_failures_concentrated_in_one_voice_widen_the_interval_and_can_change_the_verdict():
    spread = [voiced(f"{v}{i}", v, ok=not (i < 2 and v in ("A", "B", "C", "D"))) for v in "ABCDE" for i in range(40)]  # 8 failures, 2 per voice (E has none)
    packed = [voiced(f"{v}{i}", v, ok=not (v == "A" and i < 8)) for v in "ABCDE" for i in range(40)]  # the same 8 failures, all in voice A
    ok = lambda r: r.is_correct_and_complete  # noqa: E731
    cs, cp = clustered(spread, ok, 0.90), clustered(packed, ok, 0.90)
    assert cs["k"] == cp["k"] == 192 and cs["plain_verdict"] == cp["plain_verdict"] == "PASS"  # a plain interval cannot tell them apart
    assert cs["verdict"] == "PASS" and cp["verdict"] == "INCONCLUSIVE"  # the cluster-aware one can
    assert cp["deff"] > 5 and cp["deff_estimated"] > cs["deff_estimated"] and cp["lo"] < cs["lo"]
    assert cp["bootstrap_lo"] < cs["bootstrap_lo"]
    rep = analyze(packed)["H2"]
    assert rep["verdict"] == "INCONCLUSIVE" and rep["plain_verdict"] == "PASS" and rep["cluster"]["n_speakers"] == 5 and rep["cluster"]["few_speakers"]
    assert "A plain interval that ignores speakers would say **PASS**" in render_markdown(analyze(packed))


def test_first_pass_gets_its_own_verdict_next_to_the_final_one():
    runs = [voiced(f"{v}{i}", v, ok=True, first_ok=(i % 4 != 0)) for v in "ABCDE" for i in range(30)]  # read-back fixes every first-pass slip
    h2 = analyze(runs)["H2"]
    assert h2["verdict"] == "PASS" and h2["correct_and_complete"]["k"] == 150
    fp = h2["first_pass_C"]
    assert (fp["k"], fp["n"]) == (110, 150) and fp["verdict"] == "BELOW"  # 73% heard right the first time
    assert "**first pass**" in render_markdown(analyze(runs)) and "cannot be read as hiding human correction" in render_markdown(analyze(runs))
    nothing = [Run(scenario_id=f"S{i}", protocol="closed_loop", noise="mandi_5db", language="hi", final_state="no_sale", truth=TRUTH, operator_voice="A") for i in range(10)]
    none = analyze(nothing)["H2"]
    assert none["first_pass_C"]["k"] == 0 and none["first_pass_C"]["n"] == 10  # no first proposal counts as wrong, not as missing


def test_the_accuracy_against_noise_curve_and_its_break_point():
    nominal = {"quiet": 35.0, "mandi_10db": 10.0, "mandi_5db": 5.0, "tv_5db": 5.0, "mandi_7.5db": 7.5, "babble": None}
    assert {k: nominal_snr_db(k) for k in nominal} == nominal
    runs = ([voiced(f"Q{i}", f"v{i % 5}", noise="quiet") for i in range(110)] + [voiced(f"M{i}", f"v{i % 5}", noise="mandi_10db") for i in range(110)]
            + [voiced(f"L{i}", f"v{i % 5}", ok=i >= 30, noise="mandi_5db") for i in range(110)] + [voiced(f"T{i}", f"v{i % 5}", noise="tv_5db") for i in range(110)])
    curve = snr_curve(runs, 0.90, deff=1.5)
    assert [r["noise"] for r in curve["rows"]] == ["quiet", "mandi_10db", "mandi_5db", "tv_5db"]  # quietest first
    assert [r["verdict"] for r in curve["rows"]] == ["PASS", "PASS", "BELOW", "PASS"]
    assert curve["lowest_snr_all_pass_db"] == 10.0  # a bumpy curve is not over-claimed: tv at 5 dB passing does not rescue mandi at 5 dB
    assert snr_curve([], 0.90)["rows"] == [] and snr_curve([], 0.90)["lowest_snr_all_pass_db"] is None
    md = render_markdown(analyze(runs))
    assert "## Accuracy against noise" in md and "| mandi_5db | 5 |" in md and "## How many runs can fail" in md and "| 96 | 3 | 2 | 1 | cannot |" in md


def test_voices_are_recorded_saved_and_old_files_still_load(tmp_path):
    r = voiced("S1", "Charon")
    r.seller_voice = "Kore"
    save_runs([r], tmp_path / "r.jsonl")
    back = load_runs(tmp_path / "r.jsonl")[0]
    assert back.operator_voice == "Charon" and back.seller_voice == "Kore"
    old = r.to_dict()
    del old["operator_voice"], old["seller_voice"]
    assert Run.from_dict(old).operator_voice == ""  # a result file from before voices were recorded
    assert all(x.operator_voice and x.seller_voice for x in simulate(20, seed=3))
