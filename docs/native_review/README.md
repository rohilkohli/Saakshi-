# Native-speaker review of the Hindi and Punjabi words

Every Hindi and Punjabi number word, the words around them in the read-back, the sellers' consent notice and the words a supervisor may type were written without a native speaker. A wrong word in a read-back is a wrong rupee amount said aloud to a seller, and the evaluation protocol says no Punjabi result is reportable until a Punjabi speaker has checked them.

## What to send

- `numwords_review.csv`: for a spreadsheet (Google Sheets or Excel). One row per word or sentence. The reviewer fills `status` (OK, FIX or SKIP) and, for a FIX, `correction` (one word in the number table).
- `numwords_review.md`: the same content as a printable page with boxes to tick, and the questions at the end that matter as much as the table (how people actually say 1½, 2½, ¾, how a rate is said aloud, which words sellers use).

Send the Hindi part to a Hindi speaker and the Punjabi part to a Punjabi speaker. One reviewer can do either. About 340 rows; the numbers table is most of it.

## What to do with the answer

```bash
python -m eval.review_sheet check returned.csv
python -m eval.review_sheet apply returned.csv --lang pa --reviewer "Their name" --date 2026-12-05
```

`check` lists what was marked, what was left blank, and every correction (and says which ones `apply` can load and which are manual edits). `apply` loads the 0 to 99 number table of one language: it refuses a sheet with any blank or SKIP number row, a correction that is not one word, a correction that duplicates another number's word, and a sheet made from words the code no longer has (export again). It rewrites only that table in `saakshi/numwords.py` and records the reviewer in `saakshi/numwords_review.json`, which every evaluation report prints at the top.

Units, labels, sentences, consent text and supervisor words are free text: edit them by hand where `check` says (`saakshi/numwords.py` for units and half-words, `saakshi/readback.py` for the labels and flag sentences, `web/index.html` for the consent dialog, `saakshi/approval_challenge.py` for the supervisor words), then run the tests. Two tests in `tests/test_review_sheet.py` assume that nobody has been recorded as a reviewer and fail once a real review is loaded (found by rehearsing the load on a copy): `test_nobody_has_checked_the_real_tables_yet` asserts the empty status, and `test_the_evaluation_report_says_whether_the_words_were_checked` reads the real status file in its first assertion (point `nw.REVIEW_FILE` at a missing file before that assertion, as its second half already does with a temporary file). Update both with the status file when you load a real review.

The sheet is generated from the code, so regenerate it (`python -m eval.review_sheet export`) rather than editing it, and send the new file if any word has changed since.
