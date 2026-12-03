"""Builds the read-back the voice agent speaks.

Style "natural" (the default): a ready-to-speak script in each of Hindi (Devanagari), Punjabi (Gurmukhi) and English, with every number
written the way people say it, "पाँच सौ", "दो हज़ार पाँच सौ पचासी", not "पाँच शून्य शून्य". The script is built here from tables, so the model
only has to speak it: it never forms a Hindi or Punjabi number word itself, and what is spoken is exactly the record.

Style "digits" (SAAKSHI_READBACK_STYLE=digits): every number as separate digits, which was the first design. In both styles the
digit-by-digit script is included for the moment someone asks to hear it that way ("ek ek karke").

CAVEAT: the wording below was not written by a native speaker. See saakshi/numwords.py; run `python -m saakshi.readback` to print
sample read-backs and have a Hindi and a Punjabi speaker check them.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from .config import Settings
from .fmt import amount_spoken, percent_spoken, rate_spoken, split_weight, weight_spoken
from .models import FlagCode, Sale
from .numwords import LANGS, number_words, rupee_words, spoken_decimal

LANG_NAMES = {"hi": "hindi", "pa": "punjabi", "en": "english"}

# Words around the numbers. {ref}, {limit} and {w} are filled with spoken numbers in the same language.
TEXT: dict[str, dict[str, str]] = {
    "hi": {
        "seller": "विक्रेता", "crop": "फसल", "weight": "वज़न", "moisture": "नमी", "rate": "भाव", "amount": "कुल रकम",
        "quintal": "क्विंटल", "kilo": "किलो", "percent": "प्रतिशत", "per_quintal": "प्रति क्विंटल", "stop": "।", "note": "ध्यान दें: ",
        "below_ref": "यह भाव सरकारी भाव {ref} से कम है। सुपरवाइज़र को मंज़ूरी देनी होगी।",
        "above_moist": "नमी तय सीमा {limit} से ज़्यादा है। सुपरवाइज़र को मंज़ूरी देनी होगी।",
        "scale": "कांटे पर वज़न {w} है। फ़र्क़ के लिए सुपरवाइज़र को मंज़ूरी देनी होगी।",
    },
    "pa": {
        "seller": "ਵੇਚਣ ਵਾਲਾ", "crop": "ਫ਼ਸਲ", "weight": "ਵਜ਼ਨ", "moisture": "ਨਮੀ", "rate": "ਭਾਅ", "amount": "ਕੁੱਲ ਰਕਮ",
        "quintal": "ਕੁਇੰਟਲ", "kilo": "ਕਿਲੋ", "percent": "ਫ਼ੀਸਦੀ", "per_quintal": "ਪ੍ਰਤੀ ਕੁਇੰਟਲ", "stop": "।", "note": "ਧਿਆਨ ਦਿਓ: ",
        "below_ref": "ਇਹ ਭਾਅ ਸਰਕਾਰੀ ਭਾਅ {ref} ਤੋਂ ਘੱਟ ਹੈ। ਸੁਪਰਵਾਈਜ਼ਰ ਦੀ ਮਨਜ਼ੂਰੀ ਲੈਣੀ ਪਵੇਗੀ।",
        "above_moist": "ਨਮੀ ਤੈਅ ਹੱਦ {limit} ਤੋਂ ਵੱਧ ਹੈ। ਸੁਪਰਵਾਈਜ਼ਰ ਦੀ ਮਨਜ਼ੂਰੀ ਲੈਣੀ ਪਵੇਗੀ।",
        "scale": "ਕੰਡੇ ਉੱਤੇ ਵਜ਼ਨ {w} ਹੈ। ਫ਼ਰਕ ਲਈ ਸੁਪਰਵਾਈਜ਼ਰ ਦੀ ਮਨਜ਼ੂਰੀ ਲੈਣੀ ਪਵੇਗੀ।",
    },
    "en": {
        "seller": "Seller", "crop": "Crop", "weight": "Weight", "moisture": "Moisture", "rate": "Rate", "amount": "Total amount",
        "quintal": "quintal", "kilo": "kilo", "percent": "percent", "per_quintal": "per quintal", "stop": ".", "note": "Note: ",
        "below_ref": "this rate is below the reference rate of {ref}. A supervisor must approve it.",
        "above_moist": "moisture is above the limit of {limit}. A supervisor must approve it.",
        "scale": "the scale shows {w}. A supervisor must approve the difference.",
    },
}
CROPS: dict[str, dict[str, str]] = {  # a crop that is not listed is spoken by its configured name
    "wheat": {"hi": "गेहूँ", "pa": "ਕਣਕ", "en": "wheat"},
    "paddy": {"hi": "धान", "pa": "ਝੋਨਾ", "en": "paddy"},
    "maize": {"hi": "मक्का", "pa": "ਮੱਕੀ", "en": "maize"},
    "mustard": {"hi": "सरसों", "pa": "ਸਰ੍ਹੋਂ", "en": "mustard"},
    "bajra": {"hi": "बाजरा", "pa": "ਬਾਜਰਾ", "en": "bajra"},
}


def _weight(kg: Decimal, lang: str) -> str:
    t = TEXT[lang]
    quintals, kilos = split_weight(kg)
    parts: list[str] = []
    if quintals:
        parts.append(f"{number_words(int(quintals), lang)} {t['quintal']}")
    if kilos or not quintals:
        parts.append(f"{spoken_decimal(kilos, lang)} {t['kilo']}")
    return " ".join(parts)


def _note(code: FlagCode, sale: Sale, settings: Settings, lang: str) -> str:
    t, rule = TEXT[lang], settings.rule_for(sale.values.crop)
    if code is FlagCode.BELOW_REFERENCE_RATE and rule is not None:
        body = t["below_ref"].format(ref=f"{rupee_words(rule.reference_rate, lang)} {t['per_quintal']}")
    elif code is FlagCode.ABOVE_MOISTURE_LIMIT and rule is not None:
        body = t["above_moist"].format(limit=f"{spoken_decimal(rule.moisture_limit, lang)} {t['percent']}")
    elif code is FlagCode.SCALE_MISMATCH and sale.scale_kg is not None:
        body = t["scale"].format(w=_weight(sale.scale_kg, lang))
    else:
        return ""
    return t["note"] + body


def natural_script(sale: Sale, settings: Settings, lang: str) -> str:
    """The whole read-back in one language, numbers as people say them."""
    t, v = TEXT[lang], sale.values
    crop = CROPS.get(v.crop, {}).get(lang, v.crop)
    stop = t["stop"]
    parts = [
        f"{t['seller']}: {v.seller_name}{stop}",
        f"{t['crop']}: {crop}{stop}",
        f"{t['weight']}: {_weight(v.total_kg, lang)}{stop}",
        f"{t['moisture']}: {spoken_decimal(v.moisture_pct, lang)} {t['percent']}{stop}",
        f"{t['rate']}: {rupee_words(v.rate_per_quintal, lang)} {t['per_quintal']}{stop}",
        f"{t['amount']}: {rupee_words(v.amount, lang)}{stop}",
    ]
    for f in sale.open_approval:
        note = _note(f.code, sale, settings, lang)
        if note:
            parts.append(note)
    return " ".join(parts)


def _digit_note(code: FlagCode, sale: Sale, settings: Settings) -> str:
    rule = settings.rule_for(sale.values.crop)
    if code is FlagCode.BELOW_REFERENCE_RATE and rule is not None:
        return (f"Note: this rate is below the reference rate of {rate_spoken(rule.reference_rate)}. "
                "A supervisor must approve it.")
    if code is FlagCode.ABOVE_MOISTURE_LIMIT and rule is not None:
        return (f"Note: moisture is above the limit of {percent_spoken(rule.moisture_limit)}. "
                "A supervisor must approve it.")
    if code is FlagCode.SCALE_MISMATCH and sale.scale_kg is not None:
        return f"Note: the scale shows {weight_spoken(sale.scale_kg)}. A supervisor must approve the difference."
    return ""


def digits_script(sale: Sale, settings: Settings) -> str:
    """Every number as separate digits, in English words around them; the agent says it in the listener's language."""
    v = sale.values
    lines = [
        f"Seller: {v.seller_name}.", f"Crop: {v.crop}.", f"Weight: {weight_spoken(v.total_kg)}.",
        f"Moisture: {percent_spoken(v.moisture_pct)}.", f"Rate: {rate_spoken(v.rate_per_quintal)}.",
        f"Amount: {amount_spoken(v.amount)}.",
    ]
    lines += [n for n in (_digit_note(f.code, sale, settings) for f in sale.open_approval) if n]
    return " ".join(lines)


def expected_numbers(sale: Sale) -> list[Decimal]:
    """The figures a faithful read-back of this sale has to contain: quintals, kilos, moisture, rate and the amount in whole rupees.
    The evaluation scores what the agent actually said against these."""
    v = sale.values
    quintals, kilos = split_weight(v.total_kg)
    out: list[Decimal] = []
    if quintals:
        out.append(quintals)
    if kilos or not quintals:
        out.append(kilos)
    out += [v.moisture_pct, Decimal(int(v.rate_per_quintal)), Decimal(int(v.amount))]
    return out


def build_readback(sale: Sale, settings: Settings) -> dict[str, Any]:
    """{"version", "style", "say": {"hindi", "punjabi", "english"}, "digits", "lines"}.

    `say` is what the agent speaks, word for word, in the language of the seller. `digits` is the digit-by-digit script for when
    someone asks for it. `lines` is for the screen: the same facts with figures."""
    d = sale.values.display()
    lines = [f"Seller: {d['seller']}", f"Crop: {d['crop']}", f"Weight: {d['weight']}", f"Moisture: {d['moisture']}",
             f"Rate: {d['rate']}", f"Amount: {d['amount']}"] + [f"Note: {f.message}" for f in sale.open_approval]
    digits = digits_script(sale, settings)
    style = getattr(settings, "readback_style", "natural")
    say: dict[str, str] = {}
    for lang in LANGS:
        try:
            say[LANG_NAMES[lang]] = natural_script(sale, settings, lang) if style == "natural" else digits
        except ValueError:  # a figure beyond the word tables (not reachable with the plausibility limits): say it digit by digit
            say[LANG_NAMES[lang]] = digits
    return {"version": sale.version, "style": style, "say": say, "digits": digits, "lines": lines}


def main() -> None:  # pragma: no cover - a tool for the native-speaker check
    """Print sample read-backs in the three languages, to be read aloud and compared with the figures."""
    from .engine import SaleEngine
    samples = [
        dict(seller_name="Gurmeet Singh", quintals=52, extra_kg=40, moisture_pct=11, rate_per_quintal=2585),
        dict(seller_name="Harpreet Kaur", quintals=38, extra_kg=15, moisture_pct=12.5, rate_per_quintal=2500),
        dict(seller_name="Rambir", quintals=50, extra_kg=5, moisture_pct=10, rate_per_quintal=2550),
        dict(seller_name="Mohan Lal", total_kg=500, moisture_pct=14.4, rate_per_quintal=2599),
    ]
    for kw in samples:
        e = SaleEngine()
        e.set_scale_reading(5000) if kw["seller_name"] == "Rambir" else None
        sale = e.propose(**kw).sale
        rb = build_readback(sale, e.settings)
        print("\n".join(rb["lines"]))
        for name, text in rb["say"].items():
            print(f"  [{name}] {text}")
        print()
    from .numwords import review_line
    print(review_line())


if __name__ == "__main__":  # pragma: no cover
    main()
