"""Spoken number words in Hindi (Devanagari), Punjabi (Gurmukhi) and English, built from tables, not by the model.

The voice agent's read-back is made of these words ("पाँच सौ", "दो हज़ार पाँच सौ पचासी"), so the numbers it speaks are exactly the
record's: the model never forms a Hindi or Punjabi number itself, where mistakes in the irregular words for 70 to 99 would be easy. The
evaluation harness uses the same tables to synthesise test speech.

CAVEAT: the Hindi and Punjabi tables and the unit words were written from general knowledge and have NOT been checked by a native
speaker. Before a demo, have a Hindi and a Punjabi speaker read the sample read-backs (`python -m saakshi.readback`) aloud against the
numbers (docs/EVAL_PROTOCOL.md, "Audition the audio"). The tests only prove the tables are complete and compose as intended.
`python -m eval.review_sheet export` writes a sheet for the reviewer and `apply` loads the answers; who has checked what is in
`numwords_review.json` and is printed by `review_status()` (and at the top of every evaluation report).
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Optional, Union

HI_0_99 = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ "
    "दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस "
    "तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
    "चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास "
    "पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ "
    "साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर "
    "सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी "
    "अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी "
    "नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()

PA_0_99 = (
    "ਸਿਫ਼ਰ ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ "
    "ਦਸ ਗਿਆਰਾਂ ਬਾਰਾਂ ਤੇਰਾਂ ਚੌਦਾਂ ਪੰਦਰਾਂ ਸੋਲਾਂ ਸਤਾਰਾਂ ਅਠਾਰਾਂ ਉੱਨੀ "
    "ਵੀਹ ਇੱਕੀ ਬਾਈ ਤੇਈ ਚੌਵੀ ਪੱਚੀ ਛੱਬੀ ਸਤਾਈ ਅਠਾਈ ਉਨੱਤੀ "
    "ਤੀਹ ਇਕੱਤੀ ਬੱਤੀ ਤੇਤੀ ਚੌਂਤੀ ਪੈਂਤੀ ਛੱਤੀ ਸੈਂਤੀ ਅਠੱਤੀ ਉਨਤਾਲੀ "
    "ਚਾਲੀ ਇਕਤਾਲੀ ਬਿਆਲੀ ਤਰਤਾਲੀ ਚੌਆਲੀ ਪੈਂਤਾਲੀ ਛਿਆਲੀ ਸੰਤਾਲੀ ਅਠਤਾਲੀ ਉਨੰਜਾ "
    "ਪੰਜਾਹ ਇਕਵੰਜਾ ਬਵੰਜਾ ਤਰਵੰਜਾ ਚਵੰਜਾ ਪਚੰਜਾ ਛਪੰਜਾ ਸਤਵੰਜਾ ਅਠਵੰਜਾ ਉਣਾਹਠ "
    "ਸੱਠ ਇਕਾਹਠ ਬਾਹਠ ਤਰੇਹਠ ਚੌਂਹਠ ਪੈਂਹਠ ਛਿਆਹਠ ਸਤਾਹਠ ਅਠਾਹਠ ਉਣੱਤਰ "
    "ਸੱਤਰ ਇਕਹੱਤਰ ਬਹੱਤਰ ਤਿਹੱਤਰ ਚੁਹੱਤਰ ਪਚੱਤਰ ਛਿਹੱਤਰ ਸਤੱਤਰ ਅਠੱਤਰ ਉਣਾਸੀ "
    "ਅੱਸੀ ਇਕਾਸੀ ਬਿਆਸੀ ਤਰਾਸੀ ਚੁਰਾਸੀ ਪਚਾਸੀ ਛਿਆਸੀ ਸਤਾਸੀ ਅਠਾਸੀ ਉਨਾਨਵੇਂ "
    "ਨੱਬੇ ਇਕਾਨਵੇਂ ਬਾਨਵੇਂ ਤਰਾਨਵੇਂ ਚੁਰਾਨਵੇਂ ਪਚਾਨਵੇਂ ਛਿਆਨਵੇਂ ਸਤਾਨਵੇਂ ਅਠਾਨਵੇਂ ਨੜਿੰਨਵੇਂ"
).split()

EN_DIGITS = "zero one two three four five six seven eight nine".split()
EN_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
           "seventeen eighteen nineteen").split()
EN_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()

TABLES = {"hi": HI_0_99, "pa": PA_0_99}
UNITS = {
    "hi": {"hundred": "सौ", "thousand": "हज़ार", "lakh": "लाख", "crore": "करोड़", "half": "साढ़े", "point": "दशमलव"},
    "pa": {"hundred": "ਸੌ", "thousand": "ਹਜ਼ਾਰ", "lakh": "ਲੱਖ", "crore": "ਕਰੋੜ", "half": "ਸਾਢੇ", "point": "ਦਸ਼ਮਲਵ"},
    "en": {"hundred": "hundred", "thousand": "thousand", "lakh": "lakh", "crore": "crore", "half": "and a half", "point": "point"},
}
LANGS = ("hi", "pa", "en")
MAX_NUMBER = 10 ** 12 - 1
REVIEW_FILE = Path(__file__).with_name("numwords_review.json")


def review_status() -> dict[str, Optional[dict[str, str]]]:
    """Who has checked the Hindi and Punjabi words: {"hi": None | {"by", "on", "scope"}, "pa": ...}. None means nobody yet."""
    try:
        data = json.loads(REVIEW_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    out: dict[str, Optional[dict[str, str]]] = {}
    for lang in ("hi", "pa"):
        d = data.get(lang) if isinstance(data, dict) else None
        out[lang] = {k: str(d.get(k, "")) for k in ("by", "on", "scope")} if isinstance(d, dict) and d.get("by") else None
    return out


def review_line() -> str:
    """One plain sentence for reports: who checked the words, or that nobody has."""
    st = review_status()
    parts = [f"{name}: " + (f"checked by {v['by']} on {v['on']} ({v['scope']})" if v else "not checked by a native speaker")
             for name, v in (("Hindi", st["hi"]), ("Punjabi", st["pa"]))]
    return "Number words. " + "; ".join(parts) + "."

for _name, _t in TABLES.items():
    assert len(_t) == 100, f"{_name} table has {len(_t)} entries, expected 100"


def _en_below_100(n: int) -> str:
    if n < 20:
        return EN_ONES[n]
    tens, ones = divmod(n, 10)
    return EN_TENS[tens] + ("" if ones == 0 else " " + EN_ONES[ones])


def _below_100(n: int, lang: str) -> str:
    return _en_below_100(n) if lang == "en" else TABLES[lang][n]


def number_words(n: int, lang: str, style: str = "natural") -> str:
    """Words for a whole number 0..999,99,99,99,999 (Indian grouping: thousand, lakh, crore).

    style: "natural"   two thousand five hundred eighty-five
           "hundreds"  twenty-five hundred eighty-five (how rates are often said; 1,100..9,999 only)
           "digitwise" two five eight five
    """
    if lang not in LANGS:
        raise ValueError(f"unsupported language {lang!r}")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0 or n > MAX_NUMBER:
        raise ValueError(f"unsupported number {n!r}")
    u = UNITS[lang]
    if style == "digitwise":
        digit = (lambda d: EN_DIGITS[d]) if lang == "en" else (lambda d: TABLES[lang][d])
        return " ".join(digit(int(ch)) for ch in str(n))
    if style == "hundreds" and 1100 <= n <= 9999:
        hh, rest = divmod(n, 100)
        out = f"{_below_100(hh, lang)} {u['hundred']}"
        return out + (f" {_below_100(rest, lang)}" if rest else "")
    parts: list[str] = []
    crore, rem = divmod(n, 10_000_000)
    lakh, rem = divmod(rem, 100_000)
    thousand, rem = divmod(rem, 1000)
    hundred, rest = divmod(rem, 100)
    if crore:
        parts.append(f"{number_words(crore, lang)} {u['crore']}")  # the crore count can itself be in the hundreds or thousands
    if lakh:
        parts.append(f"{_below_100(lakh, lang)} {u['lakh']}")
    if thousand:
        parts.append(f"{_below_100(thousand, lang)} {u['thousand']}")
    if hundred:
        parts.append(f"{_below_100(hundred, lang)} {u['hundred']}")
    if rest or not parts:
        parts.append(_below_100(rest, lang))
    return " ".join(parts)


def decimal_words(value: float | int, lang: str) -> str:
    """Whole numbers, or numbers ending in .5 ('sade gyarah'), for the harness's moisture speech. Raises for other decimals."""
    twice = round(float(value) * 2)
    if abs(float(value) * 2 - twice) > 1e-9:
        raise ValueError("only whole numbers and .5 values are supported")
    whole, half = divmod(twice, 2)
    if not half:
        return number_words(int(whole), lang)
    u = UNITS[lang]
    if lang == "en":
        return f"{number_words(int(whole), 'en')} {u['half']}"
    return f"{u['half']} {number_words(int(whole), lang)}"


# ---------------------------------------------------------------------- what the read-back needs
POINT = {"hi": "पॉइंट", "pa": "ਪੁਆਇੰਟ", "en": "point"}  # "point" is what people say for a decimal point in a mandi
HALF_SPECIAL = {  # Hindi and Punjabi have their own words for 0.5, 1.5 and 2.5; from 3.5 on it is "sade" + the number
    "hi": {0: "आधा", 1: "डेढ़", 2: "ढाई"},
    "pa": {0: "ਅੱਧਾ", 1: "ਡੇਢ", 2: "ਅਢਾਈ"},
    "en": {0: "half"},
}
RUPEE = {"hi": ("रुपया", "रुपये"), "pa": ("ਰੁਪਇਆ", "ਰੁਪਏ"), "en": ("rupee", "rupees")}
PAISE = {"hi": ("पैसा", "पैसे"), "pa": ("ਪੈਸਾ", "ਪੈਸੇ"), "en": ("paisa", "paise")}

Number = Union[int, str, Decimal]


def _digit_words(text: str, lang: str) -> str:
    """Each digit of `text` as its own word ('2585' -> 'दो पाँच आठ पाँच'); anything that is not a digit is skipped."""
    return " ".join((EN_DIGITS if lang == "en" else TABLES[lang])[int(ch)] for ch in text if ch.isdigit())


def spoken_decimal(value: Number, lang: str) -> str:
    """A non-negative quantity the way it is said: 11 -> 'ग्यारह', 11.5 -> 'साढ़े ग्यारह', 11.25 -> 'ग्यारह पॉइंट दो पाँच'.

    Whole numbers use `number_words`. Halves use the local half-words. Any other decimal is the whole part, 'point', then each decimal
    digit on its own (as a moisture meter reads: 12.4 is 'twelve point four'). A figure too large for the tables is read digit by digit."""
    d = value if isinstance(value, Decimal) else Decimal(str(value))
    if d < 0:
        raise ValueError("negative quantity")
    whole = int(d)
    frac = d - whole
    try:
        if frac == 0:
            return number_words(whole, lang)
        if frac == Decimal("0.5"):
            special = HALF_SPECIAL[lang].get(whole)
            if special:
                return special
            if lang == "en":
                return f"{number_words(whole, 'en')} {UNITS['en']['half']}"
            return f"{UNITS[lang]['half']} {number_words(whole, lang)}"
        digits = format(frac.normalize(), "f").partition(".")[2]
        return f"{number_words(whole, lang)} {POINT[lang]} {_digit_words(digits, lang)}"
    except ValueError:  # beyond the tables: say the digits
        return _digit_words(format(d.normalize(), "f"), lang)


def rupee_words(amount: Number, lang: str) -> str:
    """An amount of money: 135454 -> 'एक लाख पैंतीस हज़ार चार सौ चौवन रुपये'; with paise: '... रुपये पचास पैसे'."""
    d = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    rupees = int(d)
    paise = int(((d - rupees) * 100).to_integral_value())
    one, many = RUPEE[lang]
    out = f"{number_words(rupees, lang)} {one if rupees == 1 else many}"
    if paise:
        pone, pmany = PAISE[lang]
        out += f" {number_words(paise, lang)} {pone if paise == 1 else pmany}"
    return out
