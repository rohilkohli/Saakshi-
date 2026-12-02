import sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.scenarios import (NOISE_CONDITIONS, Scenario, generate, load_jsonl, render_correction, render_statement,  # noqa: E402
                            save_jsonl, utterance_specs)
from saakshi.config import Settings  # noqa: E402
from saakshi.engine import SaleEngine  # noqa: E402
from saakshi.models import SaleState  # noqa: E402

S = Settings()


def test_generation_is_deterministic_and_seed_sensitive():
    a, b, c = generate(60, seed=1), generate(60, seed=1), generate(60, seed=2)
    assert [x.to_dict() for x in a] == [x.to_dict() for x in b]
    assert [x.to_dict() for x in a] != [x.to_dict() for x in c]


def test_balance_across_noise_language_and_violation():
    sc = generate(180, seed=7)
    assert len(sc) == 180 and len({s.scenario_id for s in sc}) == 180
    assert Counter(s.noise for s in sc) == {c: 45 for c in NOISE_CONDITIONS}
    langs = Counter(s.language for s in sc)
    assert langs["hi"] == 63 and langs["pa"] == 72 and langs["hinglish"] == 45
    viol = Counter(s.violation for s in sc)
    assert viol["none"] == 126 and viol["below_rate"] == viol["moisture"] == viol["scale"] == 18
    assert sum(1 for s in sc if s.self_correct) == 27


def test_every_scenario_is_valid_and_the_engine_agrees_with_the_labels():
    """The strongest check on the generator: feed the TRUE values to the real engine and see that it flags exactly
    the seeded violations, and nothing else."""
    for s in generate(240, seed=3):
        e = SaleEngine(S, protocol="closed_loop")
        if s.scale_kg is not None:
            e.set_scale_reading(s.scale_kg)
        r = e.propose(seller_name=s.seller_latin, quintals=s.quintals, extra_kg=s.extra_kg,
                      moisture_pct=s.moisture, rate_per_quintal=s.rate)
        assert r.status == "ok", (s.scenario_id, r.message)
        flagged = bool(r.sale.flags)
        assert flagged == s.expected_escalation, (s.scenario_id, s.violation, [f.code for f in r.sale.flags])
        if s.violation == "none":
            assert r.sale.flags == []
        assert 1500 <= s.total_kg <= 12099
        assert s.truth["total_kg"] == s.quintals * 100 + s.extra_kg


def test_violation_types_trigger_the_expected_flag():
    want = {"below_rate": "BELOW_REFERENCE_RATE", "moisture": "ABOVE_MOISTURE_LIMIT", "scale": "SCALE_MISMATCH"}
    for s in generate(240, seed=5):
        if s.violation == "none":
            continue
        e = SaleEngine(S)
        if s.scale_kg is not None:
            e.set_scale_reading(s.scale_kg)
        r = e.propose(seller_name="A", quintals=s.quintals, extra_kg=s.extra_kg, moisture_pct=s.moisture, rate_per_quintal=s.rate)
        assert [f.code.value for f in r.sale.flags] == [want[s.violation]]


def test_scale_feed_only_exists_for_scale_scenarios():
    for s in generate(120, seed=4):
        assert (s.scale_kg is not None) == (s.violation == "scale")


def test_self_corrections_change_the_text_but_not_the_truth():
    sc = [s for s in generate(240, seed=9) if s.self_correct]
    assert sc
    for s in sc:
        text = render_statement(s)
        base = Scenario.from_dict({**s.to_dict(), "self_correct": None})
        assert render_statement(base) != text and len(text) > len(render_statement(base))
        assert s.self_correct["wrong"] != (s.rate if s.self_correct["field"] == "rate" else s.quintals)


def test_statement_uses_the_right_script_and_names():
    sc = generate(90, seed=11)
    for s in sc:
        t = render_statement(s)
        if s.language == "hi":
            assert s.seller_hi in t and "क्विंटल" in t
        elif s.language == "pa":
            assert s.seller_pa in t and "ਕੁਇੰਟਲ" in t
        else:
            assert s.seller_latin in t and "quintal" in t


def test_utterance_specs_cover_everything_the_runner_needs():
    s = generate(10, seed=1)[0]
    specs = utterance_specs(s)
    assert set(specs) == {"statement", "seller_yes", "operator_yes", "seller_no",
                          "correct_weight", "correct_rate", "correct_moisture"}
    assert specs["statement"].role == "operator" and specs["seller_yes"].role == "seller"
    assert specs["statement"].voice == s.operator_voice and specs["seller_yes"].voice == s.seller_voice
    assert specs["statement"].language_code in ("hi-IN", "pa-IN", "en-IN")
    assert render_correction(s, "total_kg") == specs["correct_weight"].text


def test_female_names_get_female_voices():
    from eval.scenarios import SELLER_VOICES_F, SELLER_VOICES_M
    for s in generate(100, seed=13):
        assert s.seller_voice in (SELLER_VOICES_F if s.seller_female else SELLER_VOICES_M)


def test_jsonl_roundtrip(tmp_path):
    sc = generate(25, seed=21)
    p = tmp_path / "x" / "s.jsonl"
    save_jsonl(sc, p)
    assert [s.to_dict() for s in load_jsonl(p)] == [s.to_dict() for s in sc]


def test_splits_do_not_collide():
    dev, test = generate(20, seed=1, split="dev"), generate(20, seed=2, split="test")
    assert not ({s.scenario_id for s in dev} & {s.scenario_id for s in test})


def test_noise_weights_shift_the_mix_without_breaking_balance_elsewhere():
    from collections import Counter
    sc = generate(180, seed=7, noise_weights={"quiet": 1, "mandi_10db": 1, "mandi_5db": 2, "tv_5db": 2})
    c = Counter(s.noise for s in sc)
    assert c["mandi_5db"] == c["tv_5db"] == 60 and c["quiet"] == c["mandi_10db"] == 30
    assert Counter(s.violation for s in sc)["none"] == 126 and Counter(s.language for s in sc)["pa"] == 72
