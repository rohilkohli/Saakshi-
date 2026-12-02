"""Score what the agent said when it read a receipt back.

The read-back is spoken as people say numbers ("बावन क्विंटल चालीस किलो"), so `number_fidelity` asks: of the figures the record
holds, how many did the agent say, whether as numerals, as number words in Hindi, Punjabi or English, or digit by digit? The older
`digit_fidelity` (did it say the digits one by one, in order) still serves the "digits" read-back style.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Iterable, Optional

from saakshi.numwords import LANGS, number_words, rupee_words, spoken_decimal

_DEVANAGARI = {chr(0x0966 + i): str(i) for i in range(10)}
_GURMUKHI = {chr(0x0A66 + i): str(i) for i in range(10)}
_ARABIC_INDIC = {chr(0x0660 + i): str(i) for i in range(10)}
_NUMERALS = {**_DEVANAGARI, **_GURMUKHI, **_ARABIC_INDIC}

_WORDS = {
    # English
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
    "eight": "8", "nine": "9",
    # Hindi, Devanagari
    "शून्य": "0", "ज़ीरो": "0", "जीरो": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पाँच": "5", "पांच": "5",
    "छह": "6", "छः": "6", "छे": "6", "छ": "6", "सात": "7", "आठ": "8", "नौ": "9",
    # Punjabi, Gurmukhi
    "ਸਿਫ਼ਰ": "0", "ਜ਼ੀਰੋ": "0", "ਇੱਕ": "1", "ਇਕ": "1", "ਦੋ": "2", "ਤਿੰਨ": "3", "ਚਾਰ": "4", "ਪੰਜ": "5", "ਛੇ": "6",
    "ਸੱਤ": "7", "ਅੱਠ": "8", "ਨੌਂ": "9", "ਨੌ": "9",
    # Romanised Hindi/Punjabi
    "shunya": "0", "sifar": "0", "ek": "1", "ik": "1", "do": "2", "teen": "3", "char": "4", "chaar": "4", "paanch": "5",
    "panch": "5", "punj": "5", "chhe": "6", "chhah": "6", "che": "6", "chah": "6", "saat": "7", "sat": "7", "satt": "7",
    "aath": "8", "ath": "8", "atth": "8", "nau": "9", "nao": "9", "nou": "9",
}
_TOKEN = re.compile(r"\d|[०-९੦-੯٠-٩]|[^\W\d_]+(?:[ऀ-ॿ਀-੿]*)|\S", re.UNICODE)


def _norm(tok: str) -> str:
    return unicodedata.normalize("NFC", tok).casefold()


def extract_digits(text: str) -> str:
    """Digits in order of appearance, from ASCII/Devanagari/Gurmukhi numerals and from digit WORDS."""
    out: list[str] = []
    for tok in re.findall(r"[0-9०-९੦-੯٠-٩]|[^\s\d,.;:!?।()\-]+", text):
        if len(tok) == 1 and (tok.isdigit() or tok in _NUMERALS):
            out.append(_NUMERALS.get(tok, tok))
            continue
        # a token like "2585" or "२५८५" stuck together
        if all(c.isdigit() for c in tok):
            out.extend(_NUMERALS.get(c, c) for c in tok)
            continue
        w = _WORDS.get(_norm(tok))
        if w is not None:
            out.append(w)
    return "".join(out)


def digit_fidelity(transcript: str, expected_digits: str) -> Optional[float]:
    """Similarity (0..1) between the digits the agent spoke and the digits it was told to read. None if nothing was expected."""
    exp = "".join(c for c in expected_digits if c.isdigit())
    if not exp:
        return None
    got = extract_digits(transcript)
    if not got:
        return 0.0
    return round(difflib.SequenceMatcher(None, exp, got).ratio(), 4)


# ---------------------------------------------------------------------- natural number words
_SEP = re.compile(r"[^\s,.;:!?।()\-]+")
_TRANSLATE = {ord(k): v for k, v in _NUMERALS.items()}


def _fold(text: str) -> str:
    """Spelling variants that carry no information: case, nukta, chandrabindu versus anusvara, hyphens."""
    t = unicodedata.normalize("NFC", text).casefold().replace("\u093c", "").replace("\u0a3c", "").replace("\u0901", "\u0902")
    return t.replace("\u0a01", "\u0a02")


def _words_text(text: str) -> str:
    return " " + " ".join(_SEP.findall(_fold(text))) + " "


def _numerals(text: str) -> set[Decimal]:
    t = _fold(text).translate(_TRANSLATE)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)  # 1,35,454 -> 135454
    out: set[Decimal] = set()
    for tok in re.findall(r"\d+(?:\.\d+)?", t):
        try:
            out.add(Decimal(tok).normalize())
        except InvalidOperation:  # pragma: no cover
            pass
    return out


def digit_runs(text: str) -> list[str]:
    """Runs of consecutive digits or digit words ('दो पाँच आठ पाँच' -> '2585'); any other word ends a run."""
    runs: list[str] = []
    cur: list[str] = []
    for tok in _SEP.findall(text):
        digits = [_NUMERALS.get(c, c) for c in tok] if all(c.isdigit() or c in _NUMERALS for c in tok) else None
        if digits is None:
            w = _WORDS.get(_norm(tok))
            digits = [w] if w is not None else None
        if digits is None:
            if cur:
                runs.append("".join(cur))
                cur = []
        else:
            cur.extend(digits)
    if cur:
        runs.append("".join(cur))
    return runs


def number_forms(n: Decimal) -> list[str]:
    """The words that say this number, in Hindi, Punjabi and English, as they are folded for comparison."""
    forms: set[str] = set()
    for lang in LANGS:
        if n == n.to_integral_value():
            i = int(n)
            forms.add(number_words(i, lang))
            if 1100 <= i <= 9999:
                forms.add(number_words(i, lang, "hundreds"))  # "pachchees sau pachaasi" is also how a rate is said
        else:
            forms.add(spoken_decimal(n, lang))
    return [_words_text(f) for f in forms]


def number_spoken(transcript: str, n: Decimal) -> bool:
    """Was this figure said: as a numeral, as a run of digits, or in words?"""
    n = n.normalize()
    if n in _numerals(transcript):
        return True
    if n == n.to_integral_value() and str(int(n)) in digit_runs(transcript):
        return True
    words = _words_text(transcript)
    return any(f in words for f in number_forms(n))


def number_fidelity(transcript: str, expected: Iterable[Decimal]) -> Optional[float]:
    """Share (0..1) of the expected figures the agent said. None if no figures were expected."""
    exp = list(expected)
    if not exp:
        return None
    return round(sum(number_spoken(transcript, n) for n in exp) / len(exp), 4)
