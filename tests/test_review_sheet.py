"""The native-speaker review sheet: what it contains, what a returned sheet is checked for, and that loading it changes only what it should."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from eval import review_sheet as rs
from saakshi import numwords as nw

from test_analyze import run  # noqa: E402  (a helper that builds one evaluation run)
from eval.analyze import analyze, render_markdown  # noqa: E402

SOURCE = Path(nw.__file__)


def by(rows, section, lang=None):
    return [r for r in rows if r["section"] == section and (lang is None or r["lang"] == lang)]


def marked(rows, **fix):
    """The sheet as a reviewer returns it: every number OK, except the numbers given in `fix` (n -> correction)."""
    out = []
    for r in rows:
        r = dict(r)
        if r["section"] == "number":
            n = int(r["key"])
            r["status"], r["correction"] = ("FIX", fix[f"{r['lang']}{n}"]) if f"{r['lang']}{n}" in fix else ("OK", "")
        out.append(r)
    return out


@pytest.fixture
def work(tmp_path):
    """A scratch copy of the source file and the review file, so `apply` never touches the real ones."""
    src = tmp_path / "numwords.py"
    shutil.copy(SOURCE, src)
    review = tmp_path / "numwords_review.json"
    review.write_text('{\n  "hi": null,\n  "pa": null\n}\n', encoding="utf-8")
    return src, review


def table_of(src: Path, lang: str):
    spec = importlib.util.spec_from_file_location("numwords_copy", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.TABLES[lang])


# ------------------------------------------------------------------ the sheet
def test_the_sheet_holds_every_number_and_marks_the_doubtful_ones():
    rows = rs.build_rows()
    for lang in ("hi", "pa"):
        nums = by(rows, "number", lang)
        assert [r["key"] for r in nums] == [str(i) for i in range(100)] and [r["stored"] for r in nums] == list(nw.TABLES[lang])
    hard = {(r["lang"], int(r["key"])) for r in by(rows, "number") if r["look_hardest"]}
    assert ("pa", 25) in hard and ("pa", 55) in hard and ("hi", 79) in hard and ("pa", 26) not in hard
    assert all(r["status"] == "" and r["correction"] == "" for r in rows)


def test_the_sheet_covers_the_other_words_the_listener_hears_and_sees():
    rows = rs.build_rows()
    assert {r["key"] for r in by(rows, "unit", "pa")} == {"hundred", "thousand", "lakh", "crore", "half", "point"}
    assert {r["stored"] for r in by(rows, "special", "hi")} >= {"आधा", "डेढ़", "ढाई", "रुपये", "पैसे"}
    assert {"seller", "weight", "below_ref", "above_moist"} <= {r["key"] for r in by(rows, "label", "hi")}
    assert {r["key"] for r in by(rows, "crop", "pa")} == {"wheat", "paddy", "maize", "mustard", "bajra"}
    s = by(rows, "sentence")
    assert len(s) == 2 * len(rs.SAMPLES) and any("बावन क्विंटल चालीस किलो" in r["stored"] for r in s) and any("ਬਵੰਜਾ" in r["stored"] for r in s)
    consent = by(rows, "consent")
    assert {r["lang"] for r in consent} == {"hi", "pa"} and len(by(consent, "consent", "hi")) == 3
    assert any("एआई (AI) वॉइस एजेंट" in r["stored"] for r in consent)
    words = by(rows, "supervisor_word")
    assert {"approve:approve", "deny:deny"} <= {r["key"] for r in words}
    assert {r["lang"] for r in words} == {"en", "hi", "pa"}


def test_the_consent_text_is_read_from_the_page_not_copied():
    text = rs.consent_paragraphs()
    assert set(text) == {"hi", "pa", "en"} and all(len(v) == 3 for v in text.values())


def test_export_writes_a_csv_and_a_printable_page(tmp_path):
    csv_path, md_path = rs.export(tmp_path / "out")
    assert csv_path.exists() and md_path.exists()
    assert rs.read_sheet(csv_path) == rs.build_rows()  # nothing is lost or changed by the round trip
    md = md_path.read_text(encoding="utf-8")
    assert "## 1. Numbers 0 to 99" in md and "| 25 |" in md and "★" in md and "Reviewer name" in md and "## 7. Questions" in md
    assert md.count("| ☐ |") >= 200


def test_a_sheet_with_missing_columns_is_refused(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("key,stored,status\n1,x,OK\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing the columns"):
        rs.read_sheet(p)


# ------------------------------------------------------------------ check
def test_check_counts_blanks_and_flags_unusable_rows():
    rows = rs.build_rows()
    rows[0].update(status="ok")                                   # lower case is fine
    rows[1].update(status="FIX", correction="ਸਿਫ਼ਰ")
    rows[2].update(status="FIX")                                  # a fix with nothing to fix it with
    rows[3].update(status="maybe")
    rep = rs.check(rows)
    assert rep["counts"]["number/hi"]["OK"] == 1 and rep["counts"]["number/pa"]["FIX"] == 1 and rep["counts"]["number/hi"]["blank"] == 98
    assert len(rep["changes"]) == 1 and rep["changes"][0]["correction"] == "ਸਿਫ਼ਰ"
    assert any("FIX without a correction" in p for p in rep["problems"]) and any("'maybe'" in p for p in rep["problems"])


# ------------------------------------------------------------------ apply
def test_loading_a_sheet_with_no_corrections_changes_nothing_but_the_record_of_who_checked(work):
    src, review = work
    before = src.read_text(encoding="utf-8")
    res = rs.apply(marked(rs.build_rows()), "pa", "Test Reviewer", "2026-12-05", src, review)
    assert res["fixed"] == [] and src.read_text(encoding="utf-8") == before  # the table block is rewritten exactly as it was
    assert json.loads(review.read_text(encoding="utf-8"))["pa"] == {"by": "Test Reviewer", "on": "2026-12-05", "scope": "numbers 0 to 99, none corrected"}
    assert json.loads(review.read_text(encoding="utf-8"))["hi"] is None


def test_loading_a_correction_changes_exactly_that_word(work):
    src, review = work
    old = list(nw.TABLES["pa"])
    res = rs.apply(marked(rs.build_rows(), pa25="ਪੱਚੀਂ", pa99="ਨੜ੍ਹਿੰਨਵੇਂ"), "pa", "Test Reviewer", "2026-12-05", src, review)
    assert [(n, o, w) for n, o, w in res["fixed"]] == [(25, old[25], "ਪੱਚੀਂ"), (99, old[99], "ਨੜ੍ਹਿੰਨਵੇਂ")]
    new = table_of(src, "pa")
    assert len(new) == 100 and new[25] == "ਪੱਚੀਂ" and new[99] == "ਨੜ੍ਹਿੰਨਵੇਂ"
    assert [w for i, w in enumerate(new) if i not in (25, 99)] == [w for i, w in enumerate(old) if i not in (25, 99)]
    assert table_of(src, "hi") == list(nw.TABLES["hi"])  # the other language is untouched
    assert json.loads(review.read_text(encoding="utf-8"))["pa"]["scope"] == "numbers 0 to 99, 2 corrected"
    assert rs.check(marked(rs.build_rows(), pa25="x"))["problems"] == []  # (sanity: a one-word fix is a valid row)


@pytest.mark.parametrize("what", ["blank", "skip", "stale", "two_words", "duplicate", "no_reviewer", "bad_date"])
def test_a_sheet_that_cannot_be_trusted_is_refused_and_nothing_is_written(work, what):
    src, review = work
    before, review_before = src.read_text(encoding="utf-8"), review.read_text(encoding="utf-8")
    rows, who, date = marked(rs.build_rows()), "Test Reviewer", "2026-12-05"
    pa = [r for r in rows if r["section"] == "number" and r["lang"] == "pa"]
    if what == "blank":
        pa[7]["status"] = ""
    elif what == "skip":
        pa[7]["status"] = "SKIP"
    elif what == "stale":
        pa[7]["stored"] = "ਕੁਝ ਹੋਰ"
    elif what == "two_words":
        pa[7].update(status="FIX", correction="ਸੱਤ ਸੱਤ")
    elif what == "duplicate":
        pa[7].update(status="FIX", correction=pa[8]["stored"])
    elif what == "no_reviewer":
        who = "  "
    elif what == "bad_date":
        date = "5 Dec"
    with pytest.raises(ValueError):
        rs.apply(rows, "pa", who, date, src, review)
    assert src.read_text(encoding="utf-8") == before and review.read_text(encoding="utf-8") == review_before


def test_the_command_line_exports_checks_and_applies(work, tmp_path, capsys):
    src, review = work
    out = tmp_path / "sheet"
    assert rs.main(["export", "--out", str(out)]) == 0
    csv_path = out / "numwords_review.csv"
    assert rs.main(["check", str(csv_path)]) == 0 and "blank 100" in capsys.readouterr().out
    assert rs.main(["apply", str(csv_path), "--lang", "pa", "--reviewer", "R", "--date", "2026-12-05", "--source", str(src), "--review-json", str(review)]) == 2
    assert "Not applied" in capsys.readouterr().err  # an unmarked sheet is refused
    import csv as csvmod
    rows = marked(rs.read_sheet(csv_path), pa25="ਪੱਚੀਂ")
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csvmod.DictWriter(f, fieldnames=rs.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    assert rs.main(["apply", str(csv_path), "--lang", "pa", "--reviewer", "R", "--date", "2026-12-05", "--source", str(src), "--review-json", str(review)]) == 0
    assert "25: " in capsys.readouterr().out and table_of(src, "pa")[25] == "ਪੱਚੀਂ"


# ------------------------------------------------------------------ who has checked the words
def test_nobody_has_checked_the_real_tables_yet():
    """If this fails, someone loaded a review: update this test, docs/RULES-style notes and the status file together."""
    assert nw.review_status() == {"hi": None, "pa": None}
    assert "not checked by a native speaker" in nw.review_line() and nw.review_line().startswith("Number words.")


def test_the_review_status_reads_the_file_and_survives_a_broken_one(monkeypatch, tmp_path):
    f = tmp_path / "r.json"
    monkeypatch.setattr(nw, "REVIEW_FILE", f)
    assert nw.review_status() == {"hi": None, "pa": None}  # missing file
    f.write_text("not json", encoding="utf-8")
    assert nw.review_status() == {"hi": None, "pa": None}
    f.write_text(json.dumps({"hi": None, "pa": {"by": "A. Kaur", "on": "2026-12-05", "scope": "numbers 0 to 99, none corrected"}}), encoding="utf-8")
    st = nw.review_status()
    assert st["hi"] is None and st["pa"]["by"] == "A. Kaur"
    assert "Hindi: not checked" in nw.review_line() and "Punjabi: checked by A. Kaur on 2026-12-05" in nw.review_line()


def test_the_evaluation_report_says_whether_the_words_were_checked(monkeypatch, tmp_path):
    md = render_markdown(analyze([run()]))
    assert "not checked by a native speaker" in md and "Do not report Hindi or Punjabi results until a native speaker has checked the words" in md
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"hi": {"by": "R", "on": "2026-12-05", "scope": "x"}, "pa": {"by": "S", "on": "2026-12-05", "scope": "y"}}), encoding="utf-8")
    monkeypatch.setattr(nw, "REVIEW_FILE", f)
    md2 = render_markdown(analyze([run()]))
    assert "Do not report" not in md2 and "checked by S on 2026-12-05" in md2


def test_the_committed_sheet_is_up_to_date():
    """The sheet in docs/native_review/ is generated. If a word, label or the consent text changed, regenerate it
    (python -m eval.review_sheet export) and send the new one to the reviewer."""
    committed = rs.read_sheet(Path(__file__).resolve().parents[1] / "docs" / "native_review" / "numwords_review.csv")
    assert committed == rs.build_rows()
    md = (Path(__file__).resolve().parents[1] / "docs" / "native_review" / "numwords_review.md").read_text(encoding="utf-8")
    assert md == rs.to_markdown(rs.build_rows())
