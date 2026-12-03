"""A review sheet for the Hindi and Punjabi words the app speaks, and the tool that loads a native speaker's answers back.

Why: the number words (0 to 99, hundred, thousand, lakh, "sade", "dedh"), the words around them in the read-back, the consent text and the
words a supervisor may type were all written without a native speaker. docs/EVAL_PROTOCOL.md says no Punjabi result is reportable until a
Punjabi speaker has checked them. This tool makes that check small and recordable.

    python -m eval.review_sheet export  --out docs/native_review     # writes numwords_review.csv and numwords_review.md
    python -m eval.review_sheet check   returned.csv                 # what was marked, what was left blank, what changes
    python -m eval.review_sheet apply   returned.csv --lang pa --reviewer "Name" --date 2026-12-05

The CSV has one row per item with the columns section, key, lang, stored, look_hardest, status, correction, comment. The reviewer writes
OK or FIX (or SKIP when they cannot judge) in `status`, and the right word in `correction` for a FIX. `apply` rewrites only the 0 to 99
number table of the chosen language in saakshi/numwords.py and records who checked it in saakshi/numwords_review.json. It refuses a sheet
that is incomplete, a correction that is not a single word, and a sheet made from different words than the code now has. Every other
section (units, labels, sentences, consent text, supervisor words) is listed by `check` as a manual edit, because those are free text.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Optional, Sequence

from saakshi import approval_challenge as ac
from saakshi import numwords as nw
from saakshi import readback as rb

COLUMNS = ["section", "key", "lang", "stored", "look_hardest", "status", "correction", "comment"]
STATUSES = ("OK", "FIX", "SKIP")
TABLE_NAMES = {"hi": "HI_0_99", "pa": "PA_0_99"}
ROOT = Path(__file__).resolve().parents[1]

# Rows to look at hardest: the forms that differ between regions, or that the author is least sure of. Everything is still to be checked.
LOOK_HARDEST: dict[str, set[int]] = {
    "hi": {79},  # the table has "उनासी"; the dictionary form is "उन्यासी"
    "pa": {25, 42, 44, 45, 75, 85, 92, 99} | set(range(51, 59)),
}
SAMPLES = [  # the same kinds of sale the read-back prints for a person to read aloud
    dict(seller_name="Gurmeet Singh", quintals=52, extra_kg=40, moisture_pct=11, rate_per_quintal=2585),
    dict(seller_name="Harpreet Kaur", quintals=38, extra_kg=15, moisture_pct=12.5, rate_per_quintal=2500),
    dict(seller_name="Rambir", quintals=50, extra_kg=5, moisture_pct=10, rate_per_quintal=2550),
    dict(seller_name="Mohan Lal", total_kg=500, moisture_pct=14.4, rate_per_quintal=2599),
    dict(seller_name="Balwinder", quintals=75, extra_kg=85, moisture_pct=9.5, rate_per_quintal=2610),
    dict(seller_name="Sukhdev", quintals=92, extra_kg=45, moisture_pct=13, rate_per_quintal=2599),
]


# ---------------------------------------------------------------------------------------------------------------- building the sheet
def script_lang(text: str) -> str:
    names = {unicodedata.name(ch, "") for ch in text if not ch.isascii()}
    if any("DEVANAGARI" in n for n in names):
        return "hi"
    if any("GURMUKHI" in n for n in names):
        return "pa"
    return "en"


def _row(section: str, key: str, lang: str, stored: str, hardest: bool = False) -> dict[str, str]:
    return {"section": section, "key": str(key), "lang": lang, "stored": stored.strip(), "look_hardest": "yes" if hardest else "",
            "status": "", "correction": "", "comment": ""}


class _Consent(HTMLParser):
    """Text of the three-language consent dialog in web/index.html, paragraph by paragraph."""

    def __init__(self) -> None:
        super().__init__()
        self.lang: Optional[str] = None
        self.in_dialog = False
        self.in_p = 0
        self.cur: list[str] = []
        self.out: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        a = dict(attrs)
        if tag == "dialog" and a.get("id") == "consent":
            self.in_dialog = True
        elif self.in_dialog and tag == "section" and a.get("lang"):
            self.lang = a["lang"]
        elif self.in_dialog and self.lang and tag == "p":
            self.in_p, self.cur = 1, []

    def handle_endtag(self, tag: str) -> None:
        if tag == "dialog":
            self.in_dialog = False
        elif tag == "section":
            self.lang = None
        elif tag == "p" and self.in_p and self.lang:
            text = " ".join("".join(self.cur).split())
            if text:
                self.out.setdefault(self.lang, []).append(text)
            self.in_p = 0

    def handle_data(self, data: str) -> None:
        if self.in_p:
            self.cur.append(data)


def consent_paragraphs(index_html: Path = ROOT / "web" / "index.html") -> dict[str, list[str]]:
    p = _Consent()
    p.feed(index_html.read_text(encoding="utf-8"))
    return p.out


def sample_sentences() -> list[tuple[str, dict[str, str]]]:
    from saakshi.engine import SaleEngine
    out = []
    for kw in SAMPLES:
        e = SaleEngine()
        sale = e.propose(**kw).sale
        out.append((str(kw["seller_name"]), rb.build_readback(sale, e.settings)["say"]))
    return out


def build_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for n in range(100):  # numbers first: the longest part and the one that can be applied automatically
        for lang in ("hi", "pa"):
            rows.append(_row("number", n, lang, nw.TABLES[lang][n], n in LOOK_HARDEST[lang]))
    for lang in ("hi", "pa"):
        for k, v in nw.UNITS[lang].items():
            rows.append(_row("unit", k, lang, v))
        for k, v in nw.HALF_SPECIAL[lang].items():
            rows.append(_row("special", f"half_{k}", lang, v))
        rows.append(_row("special", "point", lang, nw.POINT[lang]))
        rows.append(_row("special", "rupee_one", lang, nw.RUPEE[lang][0]))
        rows.append(_row("special", "rupee_many", lang, nw.RUPEE[lang][1]))
        rows.append(_row("special", "paise_one", lang, nw.PAISE[lang][0]))
        rows.append(_row("special", "paise_many", lang, nw.PAISE[lang][1]))
        for k, v in rb.TEXT[lang].items():
            rows.append(_row("label", k, lang, v))
        for crop, names in rb.CROPS.items():
            rows.append(_row("crop", crop, lang, names[lang]))
    for i, (who, say) in enumerate(sample_sentences(), 1):
        for lang, name in (("hi", "hindi"), ("pa", "punjabi")):
            rows.append(_row("sentence", f"S{i}", lang, say[name]))
    for lang, paras in consent_paragraphs().items():
        if lang in ("hi", "pa"):
            for i, p in enumerate(paras, 1):
                rows.append(_row("consent", f"p{i}", lang, p))
    for w in sorted(ac.APPROVE_WORDS):
        rows.append(_row("supervisor_word", f"approve:{w}", script_lang(w), w))
    for w in sorted(ac.DENY_WORDS):
        rows.append(_row("supervisor_word", f"deny:{w}", script_lang(w), w))
    return rows


def to_csv(rows: Sequence[dict[str, str]]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def to_markdown(rows: Sequence[dict[str, str]]) -> str:
    by = lambda sec: [r for r in rows if r["section"] == sec]  # noqa: E731
    L = [
        "# Hindi and Punjabi words: a check by a native speaker", "",
        "The words below are spoken by the voice agent or shown to sellers and supervisors. They were written without a native speaker, so "
        "each one needs a person who speaks the language to look at it. **A rupee amount read back wrongly is a wrong sale**, so the number "
        "words matter most.", "",
        "## What to do", "",
        "1. Work in the spreadsheet (`numwords_review.csv`; it opens in Google Sheets or Excel) or print this page and tick the boxes.",
        "2. For every row, write **OK** in the `status` column if the word is right and natural for a grain weighbridge. Write **FIX** and "
        "put the right word in `correction` if it is wrong or you would not hear it said. Write **SKIP** if you cannot judge it.",
        "3. In the number table, a correction must be **one word** (the code reads the table word by word).",
        "4. Rows marked ★ are the ones the author is least sure of, or that differ between regions. Look at them hardest.",
        "5. At the end, answer the questions in the last section. They matter as much as the table.", "",
        "Hindi is in Devanagari and Punjabi in Gurmukhi. Spoken forms matter more than spelling: say each word aloud.", "",
        "## 1. Numbers 0 to 99", "",
        "| n | Hindi | ☐ OK / fix | Punjabi | ☐ OK / fix |", "|---:|---|---|---|---|",
    ]
    nums: dict[str, dict[str, dict[str, str]]] = {}
    for r in by("number"):
        nums.setdefault(r["key"], {})[r["lang"]] = r
    for n in range(100):
        h, p = nums[str(n)]["hi"], nums[str(n)]["pa"]
        L.append(f"| {n} | {h['stored']}{' ★' if h['look_hardest'] else ''} | ☐ | {p['stored']}{' ★' if p['look_hardest'] else ''} | ☐ |")
    L += ["", "## 2. Words for hundreds, thousands, half and money", "", "| What | Hindi | ☐ OK / fix | Punjabi | ☐ OK / fix |", "|---|---|---|---|---|"]
    for sec in ("unit", "special"):
        keys = [r["key"] for r in by(sec) if r["lang"] == "hi"]
        for k in keys:
            h = next(r for r in by(sec) if r["key"] == k and r["lang"] == "hi")
            p = next((r for r in by(sec) if r["key"] == k and r["lang"] == "pa"), None)
            L.append(f"| {sec}: {k} | {h['stored']} | ☐ | {p['stored'] if p else ''} | ☐ |")
    L += ["", "## 3. Words around the numbers in the read-back", "", "| What | Hindi | ☐ OK / fix | Punjabi | ☐ OK / fix |", "|---|---|---|---|---|"]
    for sec in ("label", "crop"):
        for k in dict.fromkeys(r["key"] for r in by(sec)):
            h = next(r for r in by(sec) if r["key"] == k and r["lang"] == "hi")
            p = next(r for r in by(sec) if r["key"] == k and r["lang"] == "pa")
            L.append(f"| {k} | {h['stored'].replace('|', '/')} | ☐ | {p['stored'].replace('|', '/')} | ☐ |")
    L += ["", "## 4. Whole read-backs: read each one aloud", "",
          "Read each aloud as if to a seller. Do the numbers match what a person would say? Does anything sound unnatural? "
          "Mark OK, or write how you would say it.", ""]
    for i in range(1, len(SAMPLES) + 1):
        h = next(r for r in by("sentence") if r["key"] == f"S{i}" and r["lang"] == "hi")
        p = next(r for r in by("sentence") if r["key"] == f"S{i}" and r["lang"] == "pa")
        L += [f"**S{i}** ({SAMPLES[i - 1]['seller_name']})", "", f"- Hindi: {h['stored']}  ☐ OK", f"- Punjabi: {p['stored']}  ☐ OK", ""]
    L += ["## 5. The notice sellers see before they speak", "", "Is it correct, clear to a farmer, and polite? Mark each paragraph.", ""]
    for lang, title in (("hi", "Hindi"), ("pa", "Punjabi")):
        L.append(f"**{title}**")
        L.append("")
        for r in by("consent"):
            if r["lang"] == lang:
                L.append(f"- {r['key']}: {r['stored']}  ☐ OK")
        L.append("")
    L += ["## 6. Words a supervisor may type to approve or deny", "",
          "The supervisor assistant understands a request like \"approve SK-0007\" or \"deny SK-0007\". These are the words it counts as "
          "approve or deny. Cross out any that mean something else, and add the words supervisors really use.", ""]
    for verb in ("approve", "deny"):
        words = [r["stored"] for r in by("supervisor_word") if r["key"].startswith(verb + ":")]
        L.append(f"- **{verb}**: " + ", ".join(words))
    L += ["", "## 7. Questions", "",
          "1. How are 1¼, 1½, 2½, 3½ and ¾ said when someone gives a weight or a rate (सवा, डेढ़, ढाई, साढ़े तीन, पौने)? Which of them would you hear at a weighbridge?",
          "2. A rate of 2,585 rupees a quintal: how is it said aloud in the mandi? Is it \"दो हज़ार पाँच सौ पचासी\" or \"पच्चीस सौ पचासी\" (the second style, "
          "hundreds, is in the code but not used for the read-back)? Same question in Punjabi.",
          "3. Which words do sellers use for moisture (नमी, गीलापन, ਨਮੀ, ਸਿੱਲ੍ਹ), for the scale (काँटा, ਕੰਡਾ), and for \"rate\" (भाव, रेट, ਭਾਅ)?",
          "4. Which numbers do people usually say in English even when speaking Hindi or Punjabi?",
          "5. Anything that would confuse or offend a seller?", "",
          "Reviewer name: ____________________   Language: ☐ Hindi  ☐ Punjabi   Date: ____________", ""]
    return "\n".join(L)


def export(out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    rows = build_rows()
    paths = [out / "numwords_review.csv", out / "numwords_review.md"]
    paths[0].write_text(to_csv(rows), encoding="utf-8")
    paths[1].write_text(to_markdown(rows), encoding="utf-8")
    return paths


# ---------------------------------------------------------------------------------------------------------------- reading a returned sheet
def read_sheet(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"The sheet is missing the columns {missing}. Keep the header row of the exported file.")
        return [{c: (r.get(c) or "").strip() for c in COLUMNS} for r in reader]


def _status(r: dict[str, str]) -> str:
    return r["status"].strip().upper()


def check(rows: Sequence[dict[str, str]]) -> dict[str, Any]:
    """What was marked. Problems are rows that cannot be loaded: an unknown status, a FIX without a correction."""
    counts: dict[str, dict[str, int]] = {}
    problems: list[str] = []
    changes: list[dict[str, str]] = []
    for r in rows:
        key = f"{r['section']}/{r['lang']}"
        st = _status(r)
        c = counts.setdefault(key, {"OK": 0, "FIX": 0, "SKIP": 0, "blank": 0})
        if not st:
            c["blank"] += 1
            continue
        if st not in STATUSES:
            problems.append(f"{r['section']} {r['key']} ({r['lang']}): status '{r['status']}' is not OK, FIX or SKIP")
            continue
        c[st] += 1
        if st == "FIX":
            if not r["correction"]:
                problems.append(f"{r['section']} {r['key']} ({r['lang']}): FIX without a correction")
            else:
                changes.append(r)
    return {"counts": counts, "problems": problems, "changes": changes}


def _table_block(source: str, lang: str) -> re.Match[str]:
    m = re.search(rf"^{TABLE_NAMES[lang]} = \(\n(?P<body>.*?)\n\)\.split\(\)$", source, re.S | re.M)
    if m is None:
        raise ValueError(f"Could not find {TABLE_NAMES[lang]} in the source file.")
    return m


def _render_block(words: Sequence[str]) -> str:
    assert len(words) == 100
    lines = []
    for i in range(0, 100, 10):
        lines.append('    "' + " ".join(words[i:i + 10]) + (' "' if i + 10 < 100 else '"'))
    return "\n".join(lines)


def apply(rows: Sequence[dict[str, str]], lang: str, reviewer: str, date: str, source: Path, review_json: Path) -> dict[str, Any]:
    """Load a finished number table for one language. Raises ValueError (and writes nothing) unless the sheet is complete and current."""
    if lang not in TABLE_NAMES:
        raise ValueError("lang must be hi or pa")
    if not reviewer.strip() or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("Give the reviewer's name and the date as YYYY-MM-DD.")
    text = source.read_text(encoding="utf-8")
    m = _table_block(text, lang)
    current = re.findall(r'"([^"]*)"', m.group("body"))
    words = " ".join(current).split()
    if len(words) != 100:
        raise ValueError(f"The source table has {len(words)} words, not 100.")
    sheet = {int(r["key"]): r for r in rows if r["section"] == "number" and r["lang"] == lang and r["key"].isdigit()}
    if sorted(sheet) != list(range(100)):
        raise ValueError(f"The sheet does not have all 100 {lang} number rows.")
    new = list(words)
    fixed: list[tuple[int, str, str]] = []
    for n in range(100):
        r = sheet[n]
        if r["stored"] != words[n]:
            raise ValueError(f"The sheet is out of date: row {n} says '{r['stored']}' but the code now has '{words[n]}'. Export a fresh sheet.")
        st = _status(r)
        if st not in ("OK", "FIX"):
            raise ValueError(f"Row {n} is '{r['status']}'. Every one of the 100 rows must be OK or FIX before the table is loaded.")
        if st == "FIX":
            fix = r["correction"].strip()
            if not fix or len(fix.split()) != 1:
                raise ValueError(f"Row {n}: a correction must be exactly one word, got '{r['correction']}'.")
            new[n] = unicodedata.normalize("NFC", fix)
            fixed.append((n, words[n], new[n]))
    if len(set(new)) != len(new):
        dup = sorted({w for w in new if new.count(w) > 1})
        raise ValueError(f"Two numbers would have the same word: {dup}. A number word must be different for every number.")
    out = text[:m.start("body")] + _render_block(new) + text[m.end("body"):]
    source.write_text(out, encoding="utf-8")
    try:
        data = json.loads(review_json.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data[lang] = {"by": reviewer.strip(), "on": date, "scope": "numbers 0 to 99" + (f", {len(fixed)} corrected" if fixed else ", none corrected")}
    review_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"lang": lang, "fixed": fixed}


# ---------------------------------------------------------------------------------------------------------------- command line
def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Review sheet for the Hindi and Punjabi words.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="write the sheet")
    e.add_argument("--out", default=str(ROOT / "docs" / "native_review"))
    c = sub.add_parser("check", help="show what a returned sheet says")
    c.add_argument("sheet")
    a = sub.add_parser("apply", help="load a finished number table for one language")
    a.add_argument("sheet")
    a.add_argument("--lang", required=True, choices=["hi", "pa"])
    a.add_argument("--reviewer", required=True)
    a.add_argument("--date", required=True)
    a.add_argument("--source", default=str(Path(nw.__file__)))
    a.add_argument("--review-json", default=str(nw.REVIEW_FILE))
    ns = ap.parse_args(argv)
    if ns.cmd == "export":
        for p in export(Path(ns.out)):
            print(f"wrote {p}")
        return 0
    rows = read_sheet(Path(ns.sheet))
    if ns.cmd == "check":
        rep = check(rows)
        for k, v in sorted(rep["counts"].items()):
            print(f"{k:22} OK {v['OK']:3}  FIX {v['FIX']:3}  SKIP {v['SKIP']:3}  blank {v['blank']:3}")
        for r in rep["changes"]:
            where = "applied by `apply`" if r["section"] == "number" else "manual edit"
            print(f"{r['section']} {r['key']} ({r['lang']}): '{r['stored']}' -> '{r['correction']}'   [{where}]")
        for p in rep["problems"]:
            print("PROBLEM:", p)
        return 1 if rep["problems"] else 0
    try:
        res = apply(rows, ns.lang, ns.reviewer, ns.date, Path(ns.source), Path(ns.review_json))
    except ValueError as exc:
        print("Not applied:", exc, file=sys.stderr)
        return 2
    print(f"Loaded the {ns.lang} number table: {len(res['fixed'])} word(s) changed.")
    for n, old, new in res["fixed"]:
        print(f"  {n}: {old} -> {new}")
    print("Now run the tests, and edit by hand anything `check` listed as a manual edit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
