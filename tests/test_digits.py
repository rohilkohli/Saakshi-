import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.digits import digit_fidelity, extract_digits  # noqa: E402


@pytest.mark.parametrize("text,expected", [
    ("2 5 8 5", "2585"),
    ("rate 2585 rupees", "2585"),
    ("दो पाँच आठ पाँच", "2585"),
    ("ਦੋ ਪੰਜ ਅੱਠ ਪੰਜ", "2585"),
    ("do paanch aath paanch", "2585"),
    ("two five eight five", "2585"),
    ("२ ५ ८ ५", "2585"),
    ("੨੫੮੫", "2585"),
    ("Seller Gurmeet Singh. Weight 5 2 quintal 4 0 kilo, moisture 1 1 percent.", "5240" + "11"),
    ("zero, one; two. तीन।", "0123"),
    ("बावन क्विंटल चालीस किलो", ""),  # natural number words are not digits
    ("", ""),
])
def test_extract_digits(text, expected):
    assert extract_digits(text) == expected


def test_digit_fidelity_rewards_exact_digit_by_digit_speech():
    exp = "5 2 4 0 1 1 2 5 8 5 1 3 5 4 5 4"
    perfect = "Weight five two, four zero. Moisture one one. Rate two five eight five. Amount one three five four five four."
    assert digit_fidelity(perfect, exp) == 1.0
    one_wrong = perfect.replace("two five eight five", "two five three five")
    assert 0.9 < digit_fidelity(one_wrong, exp) < 1.0
    assert digit_fidelity("bawan quintal chalis kilo", exp) == 0.0  # numbers spoken as words: no digits at all
    assert digit_fidelity("anything", "") is None


def test_dropped_digit_is_penalised_but_not_catastrophic():
    exp = "2585"
    assert digit_fidelity("2 5 8", exp) == pytest.approx(2 * 3 / 7, abs=1e-3)


def test_number_fidelity_accepts_numerals_words_and_digits_and_catches_a_wrong_figure():
    from decimal import Decimal as D
    from eval.digits import number_fidelity
    exp = [D(52), D(40), D(11), D(2585), D(135454)]
    hindi = ("वज़न: बावन क्विंटल चालीस किलो। नमी: ग्यारह प्रतिशत। भाव: दो हज़ार पाँच सौ पचासी रुपये प्रति क्विंटल। "
             "कुल रकम: एक लाख पैंतीस हज़ार चार सौ चौवन रुपये।")
    assert number_fidelity(hindi, exp) == 1.0
    assert number_fidelity("52 quintal 40 kilo, nami 11, rate 2,585, total 1,35,454", exp) == 1.0
    assert number_fidelity("5 2 quintal 4 0 kilo 1 1 percent 2 5 8 5 rupees 1 3 5 4 5 4 rupees", exp) == 1.0
    assert number_fidelity("fifty-two quintal forty kilo eleven percent two thousand five hundred eighty-five "
                           "one lakh thirty-five thousand four hundred fifty-four", exp) == 1.0
    assert number_fidelity(hindi.replace("पचासी", "पैंतीस"), exp) == 0.8  # the rate was said wrong
    assert number_fidelity(hindi.replace("पाँच", "पांच").replace("हज़ार", "हजार"), exp) == 1.0  # spelling variants are not errors
    assert number_fidelity("पच्चीस सौ पचासी", [D(2585)]) == 1.0  # a rate said the way rates are said
    assert number_fidelity("साढ़े ग्यारह प्रतिशत", [D("11.5")]) == 1.0 and number_fidelity("twelve percent", [D("11.5")]) == 0.0
    assert number_fidelity("anything", []) is None and number_fidelity("", [D(5)]) == 0.0
