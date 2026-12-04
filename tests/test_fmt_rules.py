from decimal import Decimal as D

import pytest

from datetime import date

from saakshi.config import DEFAULT_RULES, RULE_ROWS, CropRule, Settings, rules_on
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
    assert "impact_inr" not in evaluate_flags(values(kg="5251"), D("5240"), S)[0].to_dict()  # a scale mismatch carries none
    assert evaluate_flags(values(kg="3815", rate="2500"), None, S)[0].impact_inr == "3242.75"  # exact to the paisa


# ------------------------------------------------------------------ moisture is a band, not one number
def moisture_flag(**kw):
    flags = evaluate_flags(values(**kw), None, S)
    assert [f.code for f in flags] == [FlagCode.ABOVE_MOISTURE_LIMIT] and flags[0].severity is Severity.APPROVAL
    return flags[0]


def test_wheat_moisture_up_to_the_limit_is_clean_over_it_shows_the_band_and_the_rupee_cut():
    assert evaluate_flags(values(moisture="12"), None, S) == []
    f = moisture_flag(moisture="12.5")  # 12 to 13: the usual cut is 1% of Rs 2,585 = Rs 25.85 a quintal; 52.4 quintals = Rs 1,354.54
    assert f.impact_inr == "1354.54" and "1% of the reference rate" in f.message and "\u20b925.85 per quintal" in f.message
    assert "up to 14%" in f.message and "illustrative, not verified" in f.message
    assert moisture_flag(moisture="13").impact_inr == "1354.54"  # 13 is still in the 1% band
    f2 = moisture_flag(moisture="13.5")  # 13 to 14: 2% = Rs 51.70 a quintal = Rs 2,709.08 on this sale
    assert f2.impact_inr == "2709.08" and "2% of the reference rate" in f2.message
    assert moisture_flag(moisture="14").impact_inr == "2709.08"  # 14 is the last accepted value


def test_wheat_moisture_over_14_is_a_reject_level_decision_for_the_supervisor_with_no_made_up_cut():
    f = moisture_flag(moisture="14.5")
    assert f.impact_inr is None and "normally rejected" in f.message and "whether to take this lot at all" in f.message
    assert "value cut" not in f.message
    assert moisture_flag(moisture="15").impact_inr is None


def test_a_crop_with_no_cut_table_keeps_the_single_limit_wording_and_a_reject_level_is_optional():
    f = moisture_flag(crop="paddy", moisture="17.5", rate="2441")
    assert f.message == "Moisture 17.5% is above the 17% limit." and f.impact_inr is None
    assert evaluate_flags(values(crop="paddy", moisture="17", rate="2441"), None, S) == []
    assert moisture_flag(crop="paddy", moisture="24", rate="2441").impact_inr is None  # no reject level known for paddy: still a supervisor


def test_paddy_rate_rules():
    p = DEFAULT_RULES["paddy"]
    assert p.reference_rate == D("2441") and p.moisture_limit == D("17") and p.season.startswith("KMS 2026-27") and p.verified and p.moisture_verified
    flags = evaluate_flags(values(crop="paddy", moisture="15", rate="2400", kg="5000"), None, S)
    assert [f.code for f in flags] == [FlagCode.BELOW_REFERENCE_RATE] and flags[0].impact_inr == "2050"  # 41 per quintal x 50 quintals
    assert evaluate_flags(values(crop="paddy", moisture="15", rate="2461"), None, S) == []  # Grade A price is above the common-grade reference
    assert [f.code for f in evaluate_flags(values(crop="paddy", moisture="15", rate="244"), None, S)] == [FlagCode.IMPLAUSIBLE_RATE]


def test_the_moisture_band_and_cut_helpers():
    w = DEFAULT_RULES["wheat"]
    assert [w.moisture_band(D(x)) for x in ("11", "12", "12.1", "14", "14.1")] == ["within", "within", "over_limit", "over_limit", "reject"]
    assert [w.moisture_cut_pct(D(x)) for x in ("12", "12.1", "13", "13.01", "14", "14.1")] == [None, D("1"), D("1"), D("2"), D("2"), None]
    assert DEFAULT_RULES["paddy"].moisture_band(D("30")) == "over_limit" and DEFAULT_RULES["paddy"].moisture_cut_pct(D("30")) is None


def test_bad_moisture_tables_are_refused_when_the_rule_is_built():
    base = dict(crop="x", season="s", reference_rate=D("100"), moisture_limit=D("12"), rate_source="t")
    CropRule(**base, moisture_reject=D("14"), moisture_cut_bands=((D("13"), D("1")), (D("14"), D("2"))))  # fine
    with pytest.raises(ValueError, match="above moisture_limit"):
        CropRule(**base, moisture_reject=D("12"))
    with pytest.raises(ValueError, match="rise"):
        CropRule(**base, moisture_cut_bands=((D("14"), D("2")), (D("13"), D("1"))))
    with pytest.raises(ValueError, match="start above the limit"):
        CropRule(**base, moisture_cut_bands=((D("12"), D("1")),))
    with pytest.raises(ValueError, match="percentage"):
        CropRule(**base, moisture_cut_bands=((D("13"), D("101")),))
    with pytest.raises(ValueError, match="goes past moisture_reject"):
        CropRule(**base, moisture_reject=D("14"), moisture_cut_bands=((D("15"), D("3")),))
    with pytest.raises(ValueError):
        CropRule(**base, effective_from="1st April")


def test_rules_saved_before_the_bands_existed_still_load_and_new_ones_round_trip():
    old = {"crop": "wheat", "season": "RMS 2026-27", "reference_rate": "2585", "moisture_limit": "12", "rate_source": "x", "verified": False}
    r = CropRule.from_dict(old)
    assert r.moisture_reject is None and r.moisture_cut_bands == () and r.effective_from == "" and not r.moisture_verified
    w = DEFAULT_RULES["wheat"]
    again = CropRule.from_dict(w.to_dict())
    assert again == w and again.moisture_cut_bands == ((D("13"), D("1")), (D("14"), D("2")))
    assert Settings.from_dict(S.to_dict()).rules == S.rules


def test_rules_are_a_dated_table_and_the_defaults_are_pinned_to_the_demo_month():
    assert {(r.crop, r.season, str(r.reference_rate)) for r in RULE_ROWS} == {
        ("wheat", "RMS 2026-27", "2585"), ("wheat", "RMS 2027-28", "2610"), ("paddy", "KMS 2026-27 (common)", "2441")}
    # Read on 3 Dec 2026 (docs/research_notes/rules_verification_2026-12-03.md): the three rates and the paddy limit are official; wheat moisture is not.
    assert [(r.crop, r.season, r.verified, r.moisture_verified) for r in RULE_ROWS] == [
        ("wheat", "RMS 2026-27", True, False), ("wheat", "RMS 2027-28", True, False), ("paddy", "KMS 2026-27 (common)", True, True)]
    assert all(r.rate_source and r.moisture_source and r.notified_on and r.effective_from for r in RULE_ROWS)
    assert sorted(DEFAULT_RULES) == ["paddy", "wheat"] and DEFAULT_RULES["wheat"].reference_rate == D("2585")
    assert rules_on(date(2026, 12, 1))["wheat"].reference_rate == D("2585") and rules_on(date(2027, 3, 31))["wheat"].reference_rate == D("2585")
    assert rules_on(date(2027, 4, 1))["wheat"].reference_rate == D("2610") and rules_on(date(2027, 4, 1))["paddy"].reference_rate == D("2441")
    assert rules_on(date(2020, 1, 1))["wheat"].season == "RMS 2026-27"  # before any row starts: the earliest row, never nothing


def test_the_rules_date_can_be_set_in_the_environment_but_a_config_files_own_rules_win(tmp_path, monkeypatch):
    monkeypatch.setenv("SAAKSHI_RULES_DATE", "2027-04-02")
    assert Settings.load().rules["wheat"].reference_rate == D("2610")
    monkeypatch.delenv("SAAKSHI_RULES_DATE")
    assert Settings.load().rules["wheat"].reference_rate == D("2585")
    f = tmp_path / "s.json"
    f.write_text(__import__("json").dumps({"rules": {"maize": {"season": "x", "reference_rate": "2000", "moisture_limit": "14", "rate_source": "demo"}}}))
    monkeypatch.setenv("SAAKSHI_CONFIG", str(f))
    monkeypatch.setenv("SAAKSHI_RULES_DATE", "2027-04-02")
    assert Settings.load().crops == ["maize"]
    monkeypatch.setenv("SAAKSHI_RULES_DATE", "next spring")
    monkeypatch.delenv("SAAKSHI_CONFIG")
    with pytest.raises(ValueError):
        Settings.load()


def test_the_receipt_carries_the_band_the_cut_and_where_the_numbers_came_from():
    from saakshi.engine import SaleEngine
    e = SaleEngine(Settings())
    sale = e.propose(seller_name="Gurmeet Singh", crop="wheat", total_kg=5240, moisture_pct=13.5, rate_per_quintal=2585).sale
    ref = e.sales()[0]["reference"]
    assert ref["moisture_band"] == "over_limit" and ref["moisture_cut_pct"] == "2" and ref["moisture_cut_on_sale"] == "2709.08"
    assert ref["moisture_cut_on_sale_display"] == "\u20b92,709.08" and ref["moisture_reject"] == "14" and ref["moisture_verified"] is False
    assert ref["notified_on"] == "2025-10-01" and "Cabinet" in ref["source"] and "DFPD" in ref["moisture_source"]
    e2 = SaleEngine(Settings())  # a sale is still open on the first engine, so use a fresh one for the paddy sale
    e2.propose(seller_name="Amrik Singh", crop="paddy", total_kg=4000, moisture_pct=16, rate_per_quintal=2441)
    ref2 = e2.sales()[0]["reference"]
    assert ref2["moisture_band"] == "within" and ref2["moisture_cut_pct"] is None and ref2["moisture_reject"] is None


def test_the_system_instruction_and_tools_now_know_both_crops():
    from saakshi.models import Protocol
    from saakshi.prompts import build_system_instruction
    assert "Supported crops: paddy, wheat." in build_system_instruction(Protocol.CLOSED_LOOP)
