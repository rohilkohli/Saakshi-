from decimal import Decimal as D

import pytest

from saakshi.config import Settings
from saakshi.fmt import (amount_spoken, dstr, format_indian, inr, money, percent_spoken, rate_spoken,
                         spell_digits, split_weight, weight_display, weight_spoken)
from saakshi.models import FlagCode, SaleValues, Severity
from saakshi.rules import evaluate_flags, scale_tolerance_kg

S = Settings()


def values(kg="5240", moisture="11", rate="2585", crop="wheat"):
    return SaleValues(crop, "Gurmeet Singh", D(kg), D(moisture), D(rate))


# ------------------------------------------------------------------ formatting
@pytest.mark.parametrize("n,expected", [
    (0, "0"), (999, "999"), (2585, "2,585"), (10000, "10,000"), (135454, "1,35,454"),
    (100000, "1,00,000"), (12345678, "1,23,45,678"), (D("135531.55"), "1,35,531.55"), (-2585, "-2,585"),
])
def test_format_indian(n, expected):
    assert format_indian(n) == expected


def test_inr_and_dstr():
    assert inr(D("135454.00")) == "₹1,35,454"
    assert dstr(D("5240.00")) == "5240"
    assert dstr(D("52.40")) == "52.4"
    assert dstr(D("0.00")) == "0"
    assert dstr(None) is None


def test_money_rounds_half_up_not_bankers():
    assert money(D("0.125")) == D("0.13")
    assert money(D("2.675")) == D("2.68")


def test_spell_digits():
    assert spell_digits("5240") == "5 2 4 0"
    assert spell_digits("52.4") == "5 2 point 4"
    assert spell_digits("1,35,454") == "1 3 5 4 5 4"


def test_weight_texts():
    assert split_weight(D("5240")) == (D("52"), D("40"))
    assert weight_display(D("5240")) == "52 quintal 40 kilo (5,240 kg)"
    assert weight_display(D("5200")) == "52 quintal (5,200 kg)"
    assert weight_display(D("40")) == "40 kilo (40 kg)"
    assert weight_spoken(D("5240")) == "5 2 quintal 4 0 kilo"
    assert weight_spoken(D("5200")) == "5 2 quintal"
    assert weight_spoken(D("5240.5")) == "5 2 quintal 4 0 point 5 kilo"


def test_other_spoken_forms():
    assert rate_spoken(D("2585")) == "2 5 8 5 rupees per quintal"
    assert percent_spoken(D("11")) == "1 1 percent"
    assert amount_spoken(D("135454.00")) == "1 3 5 4 5 4 rupees"


# ------------------------------------------------------------------ arithmetic
def test_amount_exact():
    assert values().amount == D("135454.00")
    assert values(kg="5243").amount == D("135531.55")
    assert values(kg="100", rate="2585").amount == D("2585.00")


# ------------------------------------------------------------------ flags
def codes(flags):
    return [f.code for f in flags]


def test_clean_sale_has_no_flags():
    assert evaluate_flags(values(), D("5240"), S) == []


def test_rate_equal_to_reference_is_not_flagged():
    assert evaluate_flags(values(rate="2585"), None, S) == []


def test_below_reference_rate_needs_approval():
    flags = evaluate_flags(values(rate="2500"), None, S)
    assert codes(flags) == [FlagCode.BELOW_REFERENCE_RATE]
    assert flags[0].severity is Severity.APPROVAL
    assert "₹85" in flags[0].message and "₹2,585" in flags[0].message


def test_misheard_rate_is_clarify_not_approval():
    flags = evaluate_flags(values(rate="258"), None, S)  # digit dropped: 2585 -> 258
    assert codes(flags) == [FlagCode.IMPLAUSIBLE_RATE]
    assert flags[0].severity is Severity.CLARIFY
    assert evaluate_flags(values(rate="25850"), None, S)[0].code is FlagCode.IMPLAUSIBLE_RATE


def test_moisture_limit_is_inclusive_and_above_needs_approval():
    assert evaluate_flags(values(moisture="12"), None, S) == []
    flags = evaluate_flags(values(moisture="12.5"), None, S)
    assert codes(flags) == [FlagCode.ABOVE_MOISTURE_LIMIT]


def test_implausible_moisture_is_clarify_and_not_also_above_limit():
    assert codes(evaluate_flags(values(moisture="1"), None, S)) == [FlagCode.IMPLAUSIBLE_MOISTURE]
    assert codes(evaluate_flags(values(moisture="110"), None, S)) == [FlagCode.IMPLAUSIBLE_MOISTURE]
    assert codes(evaluate_flags(values(moisture="0"), None, S)) == [FlagCode.IMPLAUSIBLE_MOISTURE]


def test_implausible_weight():
    assert codes(evaluate_flags(values(kg="20"), None, S)) == [FlagCode.IMPLAUSIBLE_WEIGHT]
    assert codes(evaluate_flags(values(kg="524000"), None, S)) == [FlagCode.IMPLAUSIBLE_WEIGHT]


def test_scale_tolerance_boundaries():
    assert scale_tolerance_kg(D("5240"), S) == D("10.48")  # 0.2% of 5240 beats the 10 kg floor
    assert scale_tolerance_kg(D("1000"), S) == D("10")  # floor applies
    assert evaluate_flags(values(kg="5250"), D("5240"), S) == []  # 10 kg off: inside
    assert evaluate_flags(values(kg="5250.48"), D("5240"), S) == []  # exactly on the tolerance
    flags = evaluate_flags(values(kg="5251"), D("5240"), S)  # 11 kg off: outside
    assert codes(flags) == [FlagCode.SCALE_MISMATCH]
    assert evaluate_flags(values(kg="5251"), None, S) == []  # no scale feed, no check


def test_clarify_flags_come_first():
    flags = evaluate_flags(values(rate="258", moisture="13"), D("5240"), S)
    assert codes(flags) == [FlagCode.IMPLAUSIBLE_RATE, FlagCode.ABOVE_MOISTURE_LIMIT]
    assert [f.severity for f in flags] == [Severity.CLARIFY, Severity.APPROVAL]


def test_unknown_crop_rule_skips_rate_checks():
    s = Settings(rules={})
    assert evaluate_flags(values(rate="10"), None, s) == []


def test_settings_roundtrip_and_load(tmp_path, monkeypatch):
    d = S.to_dict()
    again = Settings.from_dict(d)
    assert again.rules["wheat"].reference_rate == D("2585")
    assert again.undo_window_s == 60.0 and again.dedupe_window_s == 10.0
    custom = {"rules": {"paddy": {"season": "demo", "reference_rate": "2400", "moisture_limit": "17",
                                  "rate_source": "demo", "verified": False}}, "undo_window_s": 30}
    f = tmp_path / "s.json"
    f.write_text(__import__("json").dumps(custom))
    monkeypatch.setenv("SAAKSHI_CONFIG", str(f))
    loaded = Settings.load()
    assert loaded.crops == ["paddy"] and loaded.undo_window_s == 30.0


def test_below_reference_flag_carries_its_rupee_impact_like_the_wireframe():
    # the wireframe's example: Rs 85 per quintal below the reference on 52.4 quintals = Rs 4,454 on this sale
    flags = evaluate_flags(values(kg="5240", rate="2500"), None, S)
    assert flags[0].impact_inr == "4454" and "\u20b94,454 less than the reference amount" in flags[0].message
    assert flags[0].to_dict()["impact_inr"] == "4454"
    assert "impact_inr" not in evaluate_flags(values(moisture="13"), None, S)[0].to_dict()  # other flags carry none
    assert evaluate_flags(values(kg="3815", rate="2500"), None, S)[0].impact_inr == "3242.75"  # exact to the paisa
