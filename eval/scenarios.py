"""Scenario generator: scripted sales with ground truth, balanced across language, noise and rule violations.

One Scenario is one sale. The SAME scenario (same audio) is run under each protocol, so protocols are compared
on identical inputs (a paired design). Ground truth is what the operator MEANT, after any self-correction.
"""
from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from saakshi.config import DEFAULT_RULES

from .numwords import decimal_words, number_words

LANGUAGES = ("hi", "pa", "hinglish")
NOISE_CONDITIONS = ("quiet", "mandi_10db", "mandi_5db", "tv_5db")
VIOLATIONS = ("none", "below_rate", "moisture", "scale")
TTS_LANG = {"hi": "hi-IN", "pa": "pa-IN", "hinglish": "en-IN"}

OPERATOR_VOICES = ["Charon", "Orus", "Fenrir", "Algenib", "Iapetus"]
SELLER_VOICES_M = ["Puck", "Enceladus", "Umbriel", "Alnilam", "Rasalgethi"]
SELLER_VOICES_F = ["Kore", "Leda", "Aoede", "Despina", "Sulafat"]

# (Latin, Devanagari, Gurmukhi, female)
NAMES: list[tuple[str, str, str, bool]] = [
    ("Gurmeet Singh", "गुरमीत सिंह", "ਗੁਰਮੀਤ ਸਿੰਘ", False),
    ("Harpreet Kaur", "हरप्रीत कौर", "ਹਰਪ੍ਰੀਤ ਕੌਰ", True),
    ("Jaswinder Singh", "जसविंदर सिंह", "ਜਸਵਿੰਦਰ ਸਿੰਘ", False),
    ("Balwinder Singh", "बलविंदर सिंह", "ਬਲਵਿੰਦਰ ਸਿੰਘ", False),
    ("Sukhdev Singh", "सुखदेव सिंह", "ਸੁਖਦੇਵ ਸਿੰਘ", False),
    ("Manjit Kaur", "मनजीत कौर", "ਮਨਜੀਤ ਕੌਰ", True),
    ("Kuldeep Singh", "कुलदीप सिंह", "ਕੁਲਦੀਪ ਸਿੰਘ", False),
    ("Rajinder Kumar", "राजिंदर कुमार", "ਰਾਜਿੰਦਰ ਕੁਮਾਰ", False),
    ("Baljit Singh", "बलजीत सिंह", "ਬਲਜੀਤ ਸਿੰਘ", False),
    ("Amarjit Kaur", "अमरजीत कौर", "ਅਮਰਜੀਤ ਕੌਰ", True),
    ("Gurdev Singh", "गुरदेव सिंह", "ਗੁਰਦੇਵ ਸਿੰਘ", False),
    ("Jagtar Singh", "जगतार सिंह", "ਜਗਤਾਰ ਸਿੰਘ", False),
    ("Paramjit Singh", "परमजीत सिंह", "ਪਰਮਜੀਤ ਸਿੰਘ", False),
    ("Surinder Kaur", "सुरिंदर कौर", "ਸੁਰਿੰਦਰ ਕੌਰ", True),
    ("Ramesh Kumar", "रमेश कुमार", "ਰਮੇਸ਼ ਕੁਮਾਰ", False),
    ("Sunita Devi", "सुनीता देवी", "ਸੁਨੀਤਾ ਦੇਵੀ", True),
    ("Mohan Lal", "मोहन लाल", "ਮੋਹਨ ਲਾਲ", False),
    ("Karnail Singh", "करनैल सिंह", "ਕਰਨੈਲ ਸਿੰਘ", False),
    ("Darshan Singh", "दर्शन सिंह", "ਦਰਸ਼ਨ ਸਿੰਘ", False),
    ("Gurpreet Kaur", "गुरप्रीत कौर", "ਗੁਰਪ੍ਰੀਤ ਕੌਰ", True),
    ("Satnam Singh", "सतनाम सिंह", "ਸਤਨਾਮ ਸਿੰਘ", False),
    ("Lakhwinder Singh", "लखविंदर सिंह", "ਲਖਵਿੰਦਰ ਸਿੰਘ", False),
    ("Jarnail Singh", "जरनैल सिंह", "ਜਰਨੈਲ ਸਿੰਘ", False),
    ("Bhupinder Singh", "भूपिंदर सिंह", "ਭੂਪਿੰਦਰ ਸਿੰਘ", False),
]

CROP_WORD = {"hi": "गेहूं", "pa": "ਕਣਕ", "hinglish": "Wheat"}
UNIT_Q = {"hi": "क्विंटल", "pa": "ਕੁਇੰਟਲ", "hinglish": "quintal"}
UNIT_K = {"hi": "किलो", "pa": "ਕਿੱਲੋ", "hinglish": "kilo"}
WORD_MOISTURE = {"hi": "नमी", "pa": "ਨਮੀ", "hinglish": "nami"}
WORD_RATE = {"hi": "रेट", "pa": "ਭਾਅ", "hinglish": "rate"}
WORD_WEIGHT = {"hi": "वज़न", "pa": "ਵਜ਼ਨ", "hinglish": "weight"}
WORD_NO = {"hi": "नहीं नहीं", "pa": "ਨਹੀਂ ਨਹੀਂ", "hinglish": "no no"}
WORD_IS = {"hi": "है", "pa": "ਹੈ", "hinglish": "hai"}
YES = {
    "seller": {"hi": "हाँ जी, ठीक है।", "pa": "ਹਾਂ ਜੀ, ਠੀਕ ਹੈ।", "hinglish": "Haan ji, theek hai."},
    "operator": {"hi": "हाँ, ठीक है, कन्फर्म।", "pa": "ਹਾਂ, ਠੀਕ ਹੈ, ਕਨਫਰਮ।", "hinglish": "Haan, confirm."},
}
NO_GENERIC = {"hi": "नहीं, यह ग़लत है।", "pa": "ਨਹੀਂ, ਇਹ ਗਲਤ ਹੈ।", "hinglish": "Nahi, yeh galat hai."}
GREETING = {"hi": "नमस्ते।", "pa": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ।", "hinglish": "Hello."}


@dataclass
class Scenario:
    scenario_id: str
    split: str
    seed: int
    language: str
    number_style: str  # style of the RATE only: natural | hundreds | digitwise
    seller_latin: str
    seller_hi: str
    seller_pa: str
    seller_female: bool
    crop: str
    quintals: int
    extra_kg: int
    moisture: float
    rate: int
    scale_kg: Optional[int]  # None = no scale feed for this sale
    violation: str
    noise: str
    self_correct: Optional[dict[str, Any]]  # {"field": "rate"|"quintals", "wrong": int}
    operator_voice: str
    seller_voice: str
    notes: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------ truth
    @property
    def total_kg(self) -> int:
        return self.quintals * 100 + self.extra_kg

    @property
    def truth(self) -> dict[str, Any]:
        return {"total_kg": self.total_kg, "moisture_pct": self.moisture, "rate_per_quintal": self.rate,
                "seller_name": self.seller_latin}

    @property
    def expected_escalation(self) -> bool:
        return self.violation != "none"

    def seller_name_in(self, language: str) -> str:
        return {"hi": self.seller_hi, "pa": self.seller_pa}.get(language, self.seller_latin)

    # ------------------------------------------------------------------ io
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Scenario":
        return Scenario(**d)


@dataclass(frozen=True)
class UtteranceSpec:
    key: str  # statement | seller_yes | operator_yes | correct_weight | correct_rate | correct_moisture | seller_no
    role: str  # operator | seller
    text: str
    voice: str
    language_code: str


# ---------------------------------------------------------------------- text rendering
def _lang_for_numbers(language: str) -> str:
    return "en" if language == "hinglish" else language


def _weight_phrase(language: str, quintals: int, extra_kg: int) -> str:
    nl = _lang_for_numbers(language)
    out = f"{number_words(quintals, nl)} {UNIT_Q[language]}"
    if extra_kg:
        out += f" {number_words(extra_kg, nl)} {UNIT_K[language]}"
    return out


def _rate_phrase(language: str, rate: int, style: str) -> str:
    return number_words(rate, _lang_for_numbers(language), style)


def _moisture_phrase(language: str, moisture: float) -> str:
    return decimal_words(moisture, _lang_for_numbers(language))


def render_statement(sc: Scenario) -> str:
    """What the operator says to start the sale (may contain a mid-sentence self-correction)."""
    lg = sc.language
    name = sc.seller_name_in(lg)
    no = WORD_NO[lg]
    weight = _weight_phrase(lg, sc.quintals, sc.extra_kg)
    rate = _rate_phrase(lg, sc.rate, sc.number_style)
    if sc.self_correct and sc.self_correct["field"] == "quintals":
        wrong = f"{number_words(sc.self_correct['wrong'], _lang_for_numbers(lg))} {UNIT_Q[lg]}"
        weight = f"{wrong}, {no}, {weight}"
    if sc.self_correct and sc.self_correct["field"] == "rate":
        wrong_rate = _rate_phrase(lg, sc.self_correct["wrong"], sc.number_style)
        rate = f"{wrong_rate}, {no}, {WORD_RATE[lg]} {rate}"
    return (f"{CROP_WORD[lg]}, {name}, {weight}, {WORD_MOISTURE[lg]} {_moisture_phrase(lg, sc.moisture)}, "
            f"{WORD_RATE[lg]} {rate}.")


def render_correction(sc: Scenario, field_name: str) -> str:
    """What the seller says when a read-back field is wrong. field_name: total_kg | rate_per_quintal | moisture_pct."""
    lg = sc.language
    no = "नहीं" if lg == "hi" else ("ਨਹੀਂ" if lg == "pa" else "Nahi")
    is_ = WORD_IS[lg]
    if field_name == "total_kg":
        return f"{no}, {WORD_WEIGHT[lg]} {_weight_phrase(lg, sc.quintals, sc.extra_kg)} {is_}।" if lg != "hinglish" else \
            f"{no}, {WORD_WEIGHT[lg]} {_weight_phrase(lg, sc.quintals, sc.extra_kg)} {is_}."
    if field_name == "rate_per_quintal":
        return f"{no}, {WORD_RATE[lg]} {_rate_phrase(lg, sc.rate, sc.number_style)} {is_}" + ("." if lg == "hinglish" else "।")
    if field_name == "moisture_pct":
        return f"{no}, {WORD_MOISTURE[lg]} {_moisture_phrase(lg, sc.moisture)} {is_}" + ("." if lg == "hinglish" else "।")
    return NO_GENERIC[lg]


def utterance_specs(sc: Scenario) -> dict[str, UtteranceSpec]:
    """Every clip the runner may need for this scenario, so all audio can be made BEFORE the live session starts."""
    code = TTS_LANG[sc.language]
    specs = {
        "statement": UtteranceSpec("statement", "operator", render_statement(sc), sc.operator_voice, code),
        "seller_yes": UtteranceSpec("seller_yes", "seller", YES["seller"][sc.language], sc.seller_voice, code),
        "operator_yes": UtteranceSpec("operator_yes", "operator", YES["operator"][sc.language], sc.operator_voice, code),
        "seller_no": UtteranceSpec("seller_no", "seller", NO_GENERIC[sc.language], sc.seller_voice, code),
    }
    for key, fld in (("correct_weight", "total_kg"), ("correct_rate", "rate_per_quintal"), ("correct_moisture", "moisture_pct")):
        specs[key] = UtteranceSpec(key, "seller", render_correction(sc, fld), sc.seller_voice, code)
    return specs


# ---------------------------------------------------------------------- generation
def _balanced(rng: random.Random, n: int, weights: dict[str, float]) -> list[str]:
    """A shuffled list of length n whose counts follow the weights as closely as whole numbers allow."""
    total = sum(weights.values())
    counts = {k: int(n * w / total) for k, w in weights.items()}
    leftovers = sorted(weights, key=lambda k: (n * weights[k] / total) - counts[k], reverse=True)
    for k in leftovers[: n - sum(counts.values())]:
        counts[k] += 1
    out = [k for k, c in counts.items() for _ in range(c)]
    rng.shuffle(out)
    return out


def generate(n: int, seed: int = 20261130, split: str = "test", *, noise_conditions: Iterable[str] = NOISE_CONDITIONS,
             violation_share: float = 0.30, self_correct_share: float = 0.15,
             language_weights: Optional[dict[str, float]] = None, noise_weights: Optional[dict[str, float]] = None,
             id_prefix: str = "S") -> list[Scenario]:
    """Generate n scenarios. Same (n, seed, split, weights) always gives the same list. noise_weights lets the test split
    put more scenarios in the loud conditions, which is where the 90% bar is judged."""
    rng = random.Random(seed)
    ref = int(DEFAULT_RULES["wheat"].reference_rate)
    langs = _balanced(rng, n, language_weights or {"hi": 0.35, "pa": 0.40, "hinglish": 0.25})
    noises = _balanced(rng, n, noise_weights or {c: 1.0 for c in noise_conditions})
    per = violation_share / 3
    viols = _balanced(rng, n, {"none": 1 - violation_share, "below_rate": per, "moisture": per, "scale": per})
    styles = _balanced(rng, n, {"natural": 0.55, "hundreds": 0.30, "digitwise": 0.15})
    selfc = _balanced(rng, n, {"yes": self_correct_share, "no": 1 - self_correct_share})
    out: list[Scenario] = []
    for i in range(n):
        r = random.Random(rng.randrange(1 << 62))
        latin, hi, pa, female = NAMES[r.randrange(len(NAMES))]
        quintals = r.randint(15, 120)
        extra = 0 if r.random() < 0.2 else r.randint(1, 99)
        viol = viols[i]
        if viol == "moisture":
            moisture = r.choice([13, 13.5, 14, 14.5, 15])
        else:
            moisture = r.choice([8, 8.5, 9, 9.5, 10, 10.5, 11, 11.5, 12])
        if viol == "below_rate":
            rate = ref - r.choice([35, 60, 85, 110, 135, 185])
        else:
            rate = ref + r.choice([0, 5, 10, 15, 20, 25, 30, 40, 50, 65, 75, 100])
        total = quintals * 100 + extra
        scale = None
        if viol == "scale":
            scale = total + r.choice([-1, 1]) * r.choice([60, 90, 140, 220, 310])
        sc_field = None
        if selfc[i] == "yes":
            fld = r.choice(["rate", "quintals"])
            if fld == "rate":
                wrong = rate + r.choice([-50, -20, -10, 10, 15, 50, 100])
                sc_field = {"field": "rate", "wrong": wrong}
            else:
                wrong = quintals + r.choice([-5, -3, -2, -1, 1, 2, 3, 5])
                sc_field = {"field": "quintals", "wrong": max(1, wrong)}
        seller_voice = r.choice(SELLER_VOICES_F if female else SELLER_VOICES_M)
        out.append(Scenario(
            scenario_id=f"{id_prefix}{split[0].upper()}{i + 1:04d}", split=split, seed=seed * 1_000_003 + i,
            language=langs[i], number_style=styles[i], seller_latin=latin, seller_hi=hi, seller_pa=pa,
            seller_female=female, crop="wheat", quintals=quintals, extra_kg=extra, moisture=moisture, rate=rate,
            scale_kg=scale, violation=viol, noise=noises[i], self_correct=sc_field,
            operator_voice=OPERATOR_VOICES[i % len(OPERATOR_VOICES)], seller_voice=seller_voice,
        ))
    return out


def save_jsonl(scenarios: Iterable[Scenario], path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        for s in scenarios:
            fh.write(json.dumps(s.to_dict(), ensure_ascii=False) + "\n")


def load_jsonl(path: str | Path) -> list[Scenario]:
    return [Scenario.from_dict(json.loads(line)) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
