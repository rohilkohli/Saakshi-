import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.numwords import HI_0_99, PA_0_99, decimal_words, number_words  # noqa: E402


def test_tables_have_100_unique_entries():
    assert len(HI_0_99) == len(PA_0_99) == 100
    assert len(set(HI_0_99)) == 100 and len(set(PA_0_99)) == 100


@pytest.mark.parametrize("n,hi,pa", [
    (0, "शून्य", "ਸਿਫ਼ਰ"), (11, "ग्यारह", "ਗਿਆਰਾਂ"), (40, "चालीस", "ਚਾਲੀ"), (52, "बावन", "ਬਵੰਜਾ"),
    (85, "पचासी", "ਪਚਾਸੀ"), (99, "निन्यानवे", "ਨੜਿੰਨਵੇਂ"),
])
def test_known_words(n, hi, pa):
    assert number_words(n, "hi") == hi and number_words(n, "pa") == pa


def test_composition_natural():
    assert number_words(2585, "hi") == "दो हज़ार पाँच सौ पचासी"
    assert number_words(2585, "pa") == "ਦੋ ਹਜ਼ਾਰ ਪੰਜ ਸੌ ਪਚਾਸੀ"
    assert number_words(2585, "en") == "two thousand five hundred eighty five"
    assert number_words(2000, "hi") == "दो हज़ार"
    assert number_words(135454, "en") == "one lakh thirty five thousand four hundred fifty four"
    assert number_words(100, "hi") == "एक सौ"


def test_hundreds_and_digitwise_styles():
    assert number_words(2585, "hi", "hundreds") == "पच्चीस सौ पचासी"
    assert number_words(2600, "pa", "hundreds") == "ਛੱਬੀ ਸੌ"
    assert number_words(2585, "hi", "digitwise") == "दो पाँच आठ पाँच"
    assert number_words(2585, "en", "digitwise") == "two five eight five"
    assert number_words(850, "hi", "hundreds") == "आठ सौ पचास"  # outside 1,100..9,999: falls back to natural


def test_moisture_words():
    assert decimal_words(11, "hi") == "ग्यारह"
    assert decimal_words(11.5, "hi") == "साढ़े ग्यारह"
    assert decimal_words(11.5, "pa") == "ਸਾਢੇ ਗਿਆਰਾਂ"
    assert decimal_words(11.5, "en") == "eleven and a half"
    with pytest.raises(ValueError):
        decimal_words(11.3, "hi")


def test_rejects_bad_input():
    for bad in (-1, 10 ** 12, 1.5):
        with pytest.raises(ValueError):
            number_words(bad, "hi")
    with pytest.raises(ValueError):
        number_words(5, "ta")


def test_crore_and_big_numbers_compose_in_indian_grouping():
    from saakshi.numwords import number_words as nw
    assert nw(10_000_000, "hi") == "एक करोड़" and nw(10_000_000, "pa") == "ਇੱਕ ਕਰੋੜ" and nw(10_000_000, "en") == "one crore"
    assert nw(123_456_789, "hi") == "बारह करोड़ चौंतीस लाख छप्पन हज़ार सात सौ नवासी"
    assert nw(1_000_000, "en") == "ten lakh" and nw(100_000, "hi") == "एक लाख"
    assert nw(999_999_999_999, "en") == ("ninety nine thousand nine hundred ninety nine crore ninety nine lakh "
                                         "ninety nine thousand nine hundred ninety nine")  # 99,999 crore and 99,99,999


def test_round_numbers_never_use_the_word_for_zero():
    from saakshi.numwords import number_words as nw
    for n in (10, 100, 500, 1000, 2500, 5000, 10_000, 100_000, 1_000_000):
        for lang in ("hi", "pa", "en"):
            assert not any(z in nw(n, lang) for z in ("शून्य", "ਸਿਫ਼ਰ", "zero")), (n, lang)


def test_every_number_up_to_9999_is_built_and_distinct_per_language():
    from saakshi.numwords import number_words as nw
    for lang in ("hi", "pa", "en"):
        words = [nw(n, lang) for n in range(0, 10_000)]
        assert len(set(words)) == len(words)  # no two numbers share words; nothing raised
