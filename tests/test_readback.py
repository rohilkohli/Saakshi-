"""The read-back is spoken the way people say numbers ("पाँच सौ"), built by our code so the model cannot change a figure."""
import re
from decimal import Decimal as D

import pytest

from conftest import GOOD
from eval.digits import number_fidelity
from saakshi.config import Settings
from saakshi.engine import SaleEngine
from saakshi.models import EngineResult
from saakshi.numwords import number_words, rupee_words, spoken_decimal
from saakshi import readback as rbmod
from saakshi.readback import CROPS, LANG_NAMES, TEXT, build_readback, expected_numbers

ZERO_WORDS = ("शून्य", "ਸਿਫ਼ਰ", "zero")


def sale_for(**over):
    e = SaleEngine()
    kw = {**GOOD, **over}
    return e, e.propose(**kw).sale


def test_the_users_example_500_is_paanch_sau_not_paanch_shunya_shunya():
    assert rupee_words(500, "hi") == "पाँच सौ रुपये"
    assert number_words(500, "hi") == "पाँच सौ" and number_words(500, "pa") == "ਪੰਜ ਸੌ" and number_words(500, "en") == "five hundred"
    e, sale = sale_for(total_kg=500, quintals=None, extra_kg=None, moisture_pct=10, rate_per_quintal=2500)
    for lang, text in build_readback(sale, e.settings)["say"].items():
        assert not any(z in text for z in ZERO_WORDS), (lang, text)  # no "shunya shunya" anywhere in a natural read-back
    hi = build_readback(sale, e.settings)["say"]["hindi"]
    assert "पाँच क्विंटल" in hi and "दस प्रतिशत" in hi and "दो हज़ार पाँच सौ रुपये प्रति क्विंटल" in hi and "बारह हज़ार पाँच सौ रुपये" in hi


def test_the_whole_script_for_the_standard_sale_in_each_language():
    e, sale = sale_for()
    say = build_readback(sale, e.settings)["say"]
    assert say["hindi"] == ("विक्रेता: Gurmeet Singh। फसल: गेहूँ। वज़न: बावन क्विंटल चालीस किलो। नमी: ग्यारह प्रतिशत। "
                            "भाव: दो हज़ार पाँच सौ पचासी रुपये प्रति क्विंटल। कुल रकम: एक लाख पैंतीस हज़ार चार सौ चौवन रुपये।")
    assert say["punjabi"] == ("ਵੇਚਣ ਵਾਲਾ: Gurmeet Singh। ਫ਼ਸਲ: ਕਣਕ। ਵਜ਼ਨ: ਬਵੰਜਾ ਕੁਇੰਟਲ ਚਾਲੀ ਕਿਲੋ। ਨਮੀ: ਗਿਆਰਾਂ ਫ਼ੀਸਦੀ। "
                              "ਭਾਅ: ਦੋ ਹਜ਼ਾਰ ਪੰਜ ਸੌ ਪਚਾਸੀ ਰੁਪਏ ਪ੍ਰਤੀ ਕੁਇੰਟਲ। ਕੁੱਲ ਰਕਮ: ਇੱਕ ਲੱਖ ਪੈਂਤੀ ਹਜ਼ਾਰ ਚਾਰ ਸੌ ਚਵੰਜਾ ਰੁਪਏ।")
    assert say["english"] == ("Seller: Gurmeet Singh. Crop: wheat. Weight: fifty two quintal forty kilo. Moisture: eleven percent. "
                              "Rate: two thousand five hundred eighty five rupees per quintal. "
                              "Total amount: one lakh thirty five thousand four hundred fifty four rupees.")


def test_what_the_page_shows_has_the_figures_and_the_digit_script_is_kept_for_when_it_is_asked_for():
    e, sale = sale_for()
    rb = build_readback(sale, e.settings)
    assert rb["lines"][:6] == ["Seller: Gurmeet Singh", "Crop: wheat", "Weight: 52 quintal 40 kilo (5,240 kg)", "Moisture: 11%",
                               "Rate: ₹2,585 per quintal", "Amount: ₹1,35,454"]
    assert rb["digits"] == ("Seller: Gurmeet Singh. Crop: wheat. Weight: 5 2 quintal 4 0 kilo. Moisture: 1 1 percent. "
                            "Rate: 2 5 8 5 rupees per quintal. Amount: 1 3 5 4 5 4 rupees.")
    assert rb["style"] == "natural" and sorted(rb["say"]) == ["english", "hindi", "punjabi"]


def test_the_model_is_handed_a_script_per_language_and_told_to_speak_it_as_written():
    e = SaleEngine()
    r = e.propose(**GOOD)
    out = r.for_model()["readback"]
    assert sorted(out) == ["digit_by_digit_only_if_asked", "say_in_english", "say_in_hindi", "say_in_punjabi"]
    assert "word for word" in r.message and "do not spell digits" in r.message and "say_in_hindi" in r.message


def test_every_language_has_every_phrase_and_every_placeholder_fills_in():
    assert set(TEXT["hi"]) == set(TEXT["pa"]) == set(TEXT["en"])
    for lang, t in TEXT.items():
        for key, phrase in t.items():
            for ph in re.findall(r"{(\w+)}", phrase):
                assert ph in {"ref", "limit", "w"}, (lang, key, ph)
    assert all(set(c) == {"hi", "pa", "en"} for c in CROPS.values()) and set(LANG_NAMES) == {"hi", "pa", "en"}


def test_the_notes_for_a_supervisor_are_spoken_in_words_too():
    e = SaleEngine()
    e.set_scale_reading(4800)
    sale = e.propose(**{**GOOD, "rate_per_quintal": 2500, "moisture_pct": 12.5}).sale  # below the reference, over the limit, scale off
    say = build_readback(sale, e.settings)["say"]
    assert "यह भाव सरकारी भाव दो हज़ार पाँच सौ पचासी रुपये प्रति क्विंटल से कम है" in say["hindi"]
    assert "नमी तय सीमा बारह प्रतिशत से ज़्यादा है" in say["hindi"] and "कांटे पर वज़न अड़तालीस क्विंटल है" in say["hindi"]
    assert "ਇਹ ਭਾਅ ਸਰਕਾਰੀ ਭਾਅ ਦੋ ਹਜ਼ਾਰ ਪੰਜ ਸੌ ਪਚਾਸੀ ਰੁਪਏ ਪ੍ਰਤੀ ਕੁਇੰਟਲ ਤੋਂ ਘੱਟ ਹੈ" in say["punjabi"]
    assert "ਕੰਡੇ ਉੱਤੇ ਵਜ਼ਨ ਅਠਤਾਲੀ ਕੁਇੰਟਲ ਹੈ" in say["punjabi"]
    assert "the scale shows forty eight quintal" in say["english"] and say["english"].count("Note:") == 3
    clean = build_readback(sale_for()[1], Settings())["say"]["hindi"]
    assert "ध्यान दें" not in clean


def test_decimal_moisture_is_said_as_a_person_would():
    assert spoken_decimal(D("12.5"), "hi") == "साढ़े बारह" and spoken_decimal(D("12.5"), "pa") == "ਸਾਢੇ ਬਾਰਾਂ"
    assert spoken_decimal(D("14.4"), "hi") == "चौदह पॉइंट चार" and spoken_decimal(D("10.05"), "en") == "ten point zero five"
    assert spoken_decimal(D("1.5"), "hi") == "डेढ़" and spoken_decimal(D("2.5"), "hi") == "ढाई" and spoken_decimal(D("0.5"), "hi") == "आधा"
    e, sale = sale_for(moisture_pct=14.4)
    assert "नमी: चौदह पॉइंट चार प्रतिशत" in build_readback(sale, e.settings)["say"]["hindi"]


def test_paise_are_said_and_one_rupee_is_singular():
    assert rupee_words(D("82582.50"), "hi") == "बयासी हज़ार पाँच सौ बयासी रुपये पचास पैसे"
    assert rupee_words(D("82582.50"), "en") == "eighty two thousand five hundred eighty two rupees fifty paise"
    assert rupee_words(1, "hi") == "एक रुपया" and rupee_words(D("0.01"), "en") == "zero rupees one paisa"


def test_a_weight_with_no_whole_quintals_or_no_kilos_is_said_right():
    e2 = SaleEngine(Settings(weight_min_kg=D(10)))  # a 40 kg sale is below the usual plausibility floor
    sale = e2.propose(**{**GOOD, "total_kg": 40, "quintals": None, "extra_kg": None}).sale
    assert "वज़न: चालीस किलो।" in build_readback(sale, e2.settings)["say"]["hindi"]
    e3, sale3 = sale_for(quintals=52, extra_kg=0)
    assert "वज़न: बावन क्विंटल।" in build_readback(sale3, e3.settings)["say"]["hindi"]


def test_an_unlisted_crop_is_spoken_by_its_configured_name():
    from saakshi.config import CropRule
    rules = {"sorghum": CropRule("sorghum", "RMS", D("3000"), D("12"), "test")}
    e = SaleEngine(Settings(rules=rules))
    sale = e.propose(**{**GOOD, "crop": "sorghum", "rate_per_quintal": 3000}).sale
    assert "फसल: sorghum।" in build_readback(sale, e.settings)["say"]["hindi"]


def test_the_digit_style_gives_the_old_behaviour_in_every_language():
    e = SaleEngine(Settings(readback_style="digits"))
    sale = e.propose(**GOOD).sale
    rb = build_readback(sale, e.settings)
    assert rb["style"] == "digits" and rb["say"]["hindi"] == rb["say"]["punjabi"] == rb["say"]["english"] == rb["digits"]
    assert "Rate: 2 5 8 5 rupees per quintal" in rb["digits"]


def test_the_style_comes_from_settings_or_the_environment_and_rejects_nonsense(monkeypatch):
    assert Settings().readback_style == "natural" and Settings.from_dict({"readback_style": "DIGITS"}).readback_style == "digits"
    with pytest.raises(ValueError, match="natural"):
        Settings.from_dict({"readback_style": "poetry"})
    monkeypatch.setenv("SAAKSHI_READBACK_STYLE", "digits")
    assert Settings.load().readback_style == "digits"
    monkeypatch.setenv("SAAKSHI_READBACK_STYLE", "natural")
    assert Settings.load().readback_style == "natural" and Settings().to_dict()["readback_style"] == "natural"


def test_a_figure_beyond_the_word_tables_falls_back_to_digits_instead_of_failing(monkeypatch):
    e = SaleEngine(Settings(weight_max_kg=D("10000000000000"), rate_max_factor=D("1000000000")))
    sale = e.propose(**{**GOOD, "quintals": None, "extra_kg": None, "total_kg": 900_000_000, "rate_per_quintal": 900_000_000}).sale
    rb = build_readback(sale, e.settings)
    assert rb["say"]["hindi"] == rb["digits"]  # an amount of 8.1e15 rupees cannot be said with the tables, so it is read as digits


def test_expected_numbers_and_the_scorer_agree_with_every_script():
    for kw in ({}, {"quintals": 5, "extra_kg": 0, "rate_per_quintal": 2600}, {"quintals": 0, "extra_kg": 75}, {"moisture_pct": 11.5},
               {"quintals": 99, "extra_kg": 99, "rate_per_quintal": 2999, "moisture_pct": 9}):
        e = SaleEngine(Settings(weight_min_kg=D(10)))
        res = e.propose(**{**GOOD, **kw})
        sale = res.sale
        exp = expected_numbers(sale)
        for name, text in build_readback(sale, e.settings)["say"].items():
            assert number_fidelity(text, exp) == 1.0, (kw, name, text)
    assert expected_numbers(SaleEngine().propose(**GOOD).sale) == [D(52), D(40), D(11), D(2585), D(135454)]


def test_the_sample_printer_runs(capsys):
    rbmod.main()
    out = capsys.readouterr().out
    assert "बावन क्विंटल चालीस किलो" in out and "[punjabi]" in out and "Rate: ₹2,585 per quintal" in out
