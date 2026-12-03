"""Simulate evaluation outcomes from an assumed error model. This does NOT touch audio or Gemini.

Two uses: (1) prove the analysis code recovers a known effect and reports no effect when there is none (A/A test);
(2) plan the sample size once the dev split has given real first-pass error rates.
The numbers it produces say nothing about the real system. Never report them as results.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np

from .analyze import NUMERIC_FIELDS, Run, analyze, paired_comparison, render_markdown, save_runs
from .scenarios import Scenario, generate

# per noise condition, probability that ONE numeric field is misheard on the first pass (assumed, not measured)
DEFAULT_P_FIELD = {"quiet": 0.01, "mandi_10db": 0.04, "mandi_5db": 0.09, "tv_5db": 0.13}
RELEVANT_FIELD = {"below_rate": "rate_per_quintal", "moisture": "moisture_pct", "scale": "total_kg"}


@dataclass
class ErrorModel:
    p_field: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_P_FIELD))
    p_selfcorrect_extra: float = 0.08  # extra chance the self-corrected field is wrong
    p_correction_wrong: float = 0.10  # a seller's spoken correction is itself misheard
    miss_rate: float = 0.0  # the seller fails to notice a wrong read-back
    max_rounds: int = 3
    p_stuck: float = 0.02  # the dialogue never completes
    p_flag_hidden_by_error: float = 0.5  # a misheard relevant field hides the violation
    p_false_flag_from_error: float = 0.3
    reaction_s: float = 1.2
    readback_s: float = 9.0


def _wrong(value: float, rng: np.random.Generator) -> float:
    return value + float(rng.choice([-1, 1]) * rng.choice([1, 10, 50, 100, 500]))


def _values(sc: Scenario) -> dict:
    return {"total_kg": sc.total_kg, "moisture_pct": sc.moisture, "rate_per_quintal": sc.rate, "seller_name": sc.seller_latin}


def simulate_scenario(sc: Scenario, model: ErrorModel, protocols: Sequence[str], seed: int) -> list[Run]:
    rng = np.random.default_rng(seed)
    p = model.p_field[sc.noise]
    heard_wrong = {f: bool(rng.random() < p + (model.p_selfcorrect_extra if _selfcorrected(sc, f) else 0.0)) for f in NUMERIC_FIELDS}
    wrong_values = {f: _wrong(float(_values(sc)[f]), rng) for f in NUMERIC_FIELDS}
    stuck = bool(rng.random() < model.p_stuck)
    miss_draws = rng.random(model.max_rounds + 1)
    corr_draws = rng.random((model.max_rounds + 1, len(NUMERIC_FIELDS)))
    lat = rng.lognormal(mean=np.log(1.4), sigma=0.3, size=64)
    flag_hide, false_flag = rng.random(), rng.random()
    out: list[Run] = []
    for proto in protocols:
        rec = dict(_values(sc))
        first = dict(rec)
        for f in NUMERIC_FIELDS:
            if heard_wrong[f]:
                rec[f] = wrong_values[f]
        first = dict(rec)
        versions, corrections, rejections, conf_t, total_t, turns = 1, 0, 0, None, None, 2
        if proto == "closed_loop" and not stuck:
            wrong = [f for f in NUMERIC_FIELDS if rec[f] != _values(sc)[f]]
            rounds, elapsed = 0, 0.0
            while True:
                elapsed += model.readback_s + 2 * model.reaction_s
                noticed = bool(wrong) and miss_draws[rounds] >= model.miss_rate
                if not wrong or not noticed or rounds >= model.max_rounds:
                    conf_t = model.readback_s + 2 * model.reaction_s
                    total_t = elapsed
                    break
                f = wrong[0]
                rejections += 1
                rounds += 1
                versions += 1
                corrections += 1
                idx = NUMERIC_FIELDS.index(f)
                if corr_draws[rounds, idx] >= model.p_correction_wrong:
                    rec[f] = _values(sc)[f]
                wrong = [g for g in NUMERIC_FIELDS if rec[g] != _values(sc)[g]]
            turns = 4 + 2 * corrections
        wrong_now = [f for f in NUMERIC_FIELDS if rec[f] != _values(sc)[f]]
        relevant = RELEVANT_FIELD.get(sc.violation)
        escalated = False
        if sc.violation != "none":
            escalated = not (relevant in wrong_now and flag_hide < model.p_flag_hidden_by_error)
        elif wrong_now and false_flag < model.p_false_flag_from_error:
            escalated = True
        state = "draft" if stuck else ("pending_approval" if escalated else "committed")
        lats = [float(x) for x in lat[:turns]]
        sess = float(sum(lats) + (conf_t or 0) + 10)
        out.append(Run(
            scenario_id=sc.scenario_id, protocol=proto, noise=sc.noise, language=sc.language, split=sc.split,
            number_style=sc.number_style, violation=sc.violation, self_correct=sc.self_correct is not None,
            operator_voice=sc.operator_voice, seller_voice=sc.seller_voice,
            final_state=state, truth=sc.truth, approval_requested=escalated and not stuck,
            recorded=None if stuck else {**rec, "seller_name": sc.seller_latin},
            first_proposal=None if stuck else {**first, "seller_name": sc.seller_latin},
            n_versions=versions, corrections=corrections, rejections=rejections,
            confirmation_time_s=conf_t, total_confirmation_time_s=total_t, turn_latencies_s=lats, session_s=sess,
            audio_in_s=sess, audio_out_s=sess * 0.45, cost_usd_low=sess * 0.0045 / 60 + sess * 0.45 * 0.018 / 60,
            cost_usd_high=2.2 * (sess * 0.0045 / 60 + sess * 0.45 * 0.018 / 60), n_tool_calls=turns // 2,
            seller_miss_rate=model.miss_rate,
        ))
    return out


def _selfcorrected(sc: Scenario, f: str) -> bool:
    if not sc.self_correct:
        return False
    return (sc.self_correct["field"] == "rate" and f == "rate_per_quintal") or (sc.self_correct["field"] == "quintals" and f == "total_kg")


def simulate(n: int = 180, seed: int = 1, model: Optional[ErrorModel] = None,
             protocols: Sequence[str] = ("open_loop", "open_loop_extra_turn", "closed_loop")) -> list[Run]:
    model = model or ErrorModel()
    runs: list[Run] = []
    for i, sc in enumerate(generate(n, seed=seed)):
        runs += simulate_scenario(sc, model, protocols, seed=seed * 7919 + i)
    return runs


def simulated_power(n: int, model: ErrorModel, n_sims: int = 200, alpha: float = 0.05, seed: int = 100) -> dict:
    """Share of simulated experiments in which exact McNemar finds closed loop significantly better on E."""
    hits, reductions = 0, []
    for s in range(n_sims):
        runs = simulate(n, seed=seed + s, model=model, protocols=("open_loop", "closed_loop"))
        c = paired_comparison(runs, "open_loop", "closed_loop", "E")
        reductions.append(c["reduction_points"])
        if c["mcnemar_exact_p"] is not None and c["mcnemar_exact_p"] < alpha and c["reduction_points"] > 0:
            hits += 1
    return {"n": n, "n_sims": n_sims, "power": hits / n_sims, "mean_reduction_points": float(np.mean(reductions)),
            "miss_rate": model.miss_rate}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Simulate outcomes from an assumed error model (NOT real results).")
    ap.add_argument("--n", type=int, default=180)
    ap.add_argument("--miss", type=float, default=0.0, help="seller miss rate")
    ap.add_argument("--out", help="write simulated runs (jsonl)")
    ap.add_argument("--power", action="store_true", help="print simulated power instead of a report")
    ap.add_argument("--p-field", help="first-pass error per numeric field by condition, e.g. quiet=0.01,mandi_5db=0.06 (merged over the defaults)")
    ns = ap.parse_args(argv)
    model = ErrorModel(miss_rate=ns.miss)
    if ns.p_field:
        model.p_field.update({k.strip(): float(v) for k, v in (kv.split("=") for kv in ns.p_field.split(","))})
    if ns.power:
        print(json.dumps(simulated_power(ns.n, model), indent=2))
        return 0
    runs = simulate(ns.n, model=model)
    if ns.out:
        save_runs(runs, ns.out)
    print("SIMULATED DATA: this exercises the analysis code only.\n")
    print(render_markdown(analyze(runs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
