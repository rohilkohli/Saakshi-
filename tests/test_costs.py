import pytest

from saakshi.costs import CostMeter
from saakshi.config import Pricing


def test_low_estimate_matches_published_prices():
    m = CostMeter()
    m.add_input(60)
    m.add_output(30)
    m.end_turn()
    e = m.estimate()
    # 60 s in = 1500 tokens at $3/M; 30 s out = 750 tokens at $12/M
    assert e["usd_low"] == pytest.approx(1500 * 3e-6 + 750 * 12e-6, abs=1e-6)
    assert e["input_seconds"] == 60 and e["output_seconds"] == 30 and e["turns"] == 1
    assert e["usd_high"] == e["usd_low"]  # one turn: nothing is re-billed


def test_context_rebilling_raises_the_high_estimate_turn_by_turn():
    m = CostMeter()
    for _ in range(4):
        m.add_input(10)
        m.add_output(5)
        m.end_turn()
    e = m.estimate()
    tps = 25
    billed_in = sum((k * 15 + 10) * tps for k in range(4))  # each turn re-bills all earlier audio, in and out
    assert e["usd_high"] == pytest.approx(billed_in * 3e-6 + 20 * tps * 12e-6, abs=1e-6)
    assert e["usd_high"] > e["usd_low"] and e["inr_high"] == pytest.approx(e["usd_high"] * 88, abs=0.01)


def test_prompt_tokens_count_once_in_low_and_every_turn_in_high():
    m = CostMeter(prompt_tokens=1000)
    for _ in range(3):
        m.add_input(1)
        m.end_turn()
    e = m.estimate()
    # 75 audio tokens at $3/M plus the 1,000 prompt tokens ONCE at the $0.75/M text rate
    assert e["usd_low"] == pytest.approx(75 * 3e-6 + 1000 * 0.75e-6, abs=1e-5)
    # high: prompt re-billed on all 3 turns (3,000 tokens) and earlier audio re-billed (25 + 50 + 75 = 150 tokens)
    assert e["usd_high"] == pytest.approx(150 * 3e-6 + 3000 * 0.75e-6, abs=1e-5)


def test_partial_turn_is_included_and_custom_pricing_applies():
    m = CostMeter(Pricing(audio_in_usd_per_m=1.0, audio_out_usd_per_m=2.0, tokens_per_audio_second=10.0, inr_per_usd=100.0))
    m.add_input(10)
    m.add_output(10)  # no end_turn yet
    e = m.estimate()
    assert e["usd_low"] == pytest.approx(100 * 1e-6 + 100 * 2e-6) and e["inr_low"] == pytest.approx(e["usd_low"] * 100, abs=0.01)
    assert CostMeter().estimate()["usd_low"] == 0


def test_a_typical_session_lands_in_the_range_stated_in_the_idea_submission():
    m = CostMeter(prompt_tokens=1500)
    for ins, outs in ((6, 1), (4, 9), (3, 2), (3, 6), (2, 3)):  # statement, read-back, confirm, confirm, announce
        m.add_input(ins + 10)  # the open mic also streams silence and noise while the model talks
        m.add_output(outs)
        m.end_turn()
    e = m.estimate()
    assert 0.001 < e["usd_low"] < 0.03 and e["usd_high"] < 0.11
