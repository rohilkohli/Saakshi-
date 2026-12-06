# Freeze for the single test run (4 Dec 2026)

The test split is run **once**, on the code below. After this point nothing under `saakshi/` or `eval/` changed until the declared post-test v2 change of 5 Dec (listed with its reason at the end of this file); apart from that, only documents, the deck, the video and the status pages changed. Anything that
does change is listed here with its reason.

- **Frozen commit:** `724a2545a2b1f5e8a5c6b8d8b97b7bf2c3ecca10` on `main` ("docs: dev v2 and v3 results; the turn-taking defaults stay"). The code is unchanged since `0b4a1b2`; the commits after it add documents only.
- **Tag:** `eval-freeze-20261204` ("Frozen for the single test run") was created in the working copy. The session that made it could push branches but the push of the tag was refused (HTTP 403), so the tag is not on GitHub and this file is the record. To put it there, run on any machine with the repository: `git tag -a eval-freeze-20261204 724a2545a2b1f5e8a5c6b8d8b97b7bf2c3ecca10 -m "Frozen for the single test run"` then `git push origin eval-freeze-20261204`.
- **Settings of the Live session:** start-of-speech LOW, end-of-speech LOW, silence 700 ms, prefix padding 100 ms (dev v2 and v3 left the defaults in place, see `docs/DEV_RESULTS.md`). Model `gemini-3.8-live` through AI Studio; SDK `google-genai` 2.34.0; Python 3.13.
- **Tests at this commit:** 649 passed in the development environment and 621 in the deployed-SDK environment (which leaves out `tests/test_supervisor_agent.py`); browser checks 66 + 15, unchanged because `web/` and the server have not changed since `20f51ed`.
- **Rules table:** wheat RMS 2026-27 and 2027-28 and paddy KMS 2026-27 verified; wheat moisture 2026-27 unverified; season start dates assumed (`docs/RULES.md`).

## Hashes (sha256)

Frozen files:

```
7bbb6ac47381a1b353b7337ce430c1c9687efa7737b8f25e7e704333489532b2  saakshi/live_bridge.py
b27ae839fb4d2c7a9e8853475f15e62397049a2eef0bc1ec479b18e2f13f50a3  saakshi/prompts.py
7b3953d6127bc617d4b1cb0b38c87cab750c5ad139be08e59758ec998e718308  saakshi/rules.py
8bb0c31ac474fb34fbaade3a2cc09767bf835aefc83ca3510ac154844db8b860  saakshi/config.py
562cdda1775acc34743683ae1a11f666aecab791ed785f44aaa540c5a58fc3c4  saakshi/readback.py
b8858e650a004e5365264d7db7e9736eec03dd9f5cce45fc40967eb92300cb93  saakshi/numwords.py
e8ae74c2441726727a8fbd1b5977d9c0ba834723348e62051a66b554f72f50c2  saakshi/tools.py
```

System instructions as sent to the model:

```
closed_loop           033468f72322f4c9aee5e3386a4e827652f61cd8e81d3c7d2a9398dc046c091d
open_loop             1dcf79f17442c375b835e3c1f5192a9435ba83c7400880be969e1e8d18384cdf
open_loop_extra_turn  c72637bd298b64733e233e78be707256d043d4c4ed65e5efa839ac113b7cf1cb
```

## The run

```
python -m eval.runner run --split test --n 180 --out results/test.jsonl --max-usd 20 --concurrency 3 \
  --protocols closed_loop open_loop open_loop_extra_turn --noise-weights quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2
```

The run was started with one more option than the command above, `--save-audio results/test_audio`, which only writes the mixed input and the model's spoken output to disk for listening; it changes nothing the run does. 180 scenarios, 3 protocols, 540 runs. The 728 audio clips of the test scenarios were made ahead through Vertex AI from the scenario text alone (no result was seen or made); the run reads them from the cache.
The run's own manifest (`results/test.jsonl.manifest.json`) records the settings, the instruction hashes and the clip counts. Verdicts are printed by `eval.analyze` with the labels in `docs/EVAL_PROTOCOL.md`;
a result below a bar is reported as it is.

**Done:** the run finished on 4 Dec 2026 at 07:39 UTC (05:42 to 07:39 UTC, 540 of 540, 3 failed runs, cost US$3.82 to 7.26). Results: `docs/TEST_RESULTS.md`; raw files: `docs/test_run/`. `git diff 724a2545a2b1f5e8a5c6b8d8b97b7bf2c3ecca10 HEAD -- saakshi eval` was empty when the run finished.

To check what has changed since: `git diff --stat 724a2545a2b1f5e8a5c6b8d8b97b7bf2c3ecca10 HEAD -- saakshi eval web tests` prints nothing except the files listed in the post-test v2 section below.

## After the single test run: post-test v2 (5 Dec 2026)

The freeze above covers the single test run, which is finished and stays the record (`docs/TEST_RESULTS.md`, first part). After it, one declared change was made, to see whether the main cause of the loud-noise misses (conversations that stalled, not wrong numbers) could be reduced. The change and the rules for judging it were written into `docs/EVAL_PROTOCOL.md` (section 11) **before** any run of it; it was tuned on the development scenarios only, and evaluated once on fresh scenarios (seed 20261206, ids `VT…`) that no earlier run used.

What changed since `724a254`, and nothing else under `saakshi/`, `eval/`, `web/` or `tests/` (the audit checks this list):

```
55581174d3f78028b314502d65dba9c03876e42fdcc4ccac3f2c3391712b36e2  saakshi/live_bridge.py   (re-ask: asks the model to ask again, at most twice, when a sale waits and nobody answers)
8a8e4b1d6756b245ac5a4fde3c43d50b286372de6dc02a7c21f5d0e337d0ed78  saakshi/server.py        (tells the model when a person taps confirm)
00791d2f9d35c501ad3d99176cbdb4a2cab5ebcbc6f2514eb95dc8bb80286f40  eval/runner.py           (simulated person taps after two unrecorded yes answers, only when the screen is right; speaks again after a silent agent)
8f69c6a60ec587e5fc37dc9490b973421567304f1640fbebf0a20480424f6ef1  web/app.js               (one trace line for a re-ask)
tests/test_live_stall.py, tests/test_runner_v2.py                                            (new tests)
```

Unchanged since the freeze, and checked again on 5 Dec: `saakshi/prompts.py`, `rules.py`, `config.py`, `readback.py`, `numwords.py`, `tools.py` (hashes as listed above) and the three system instructions (hashes as listed above). The sale engine, the rules and the read-back are the same code as in the single test run.

- **Build evaluated by the v2 run:** commit `ed3a06f2a0df1e0b8e4d9692263986a102cf5b8c`. The run: `python -m eval.runner run --split test --n 180 --seed 20261206 --id-prefix V --protocols closed_loop --noise-weights quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2 --tap-after-tries 2 --resume-after-stall --max-usd 30 --concurrency 6 --out results/v2_fresh.jsonl`.
- **Live settings** are those of the single test run (start-of-speech LOW, end-of-speech LOW, silence 700 ms, prefix padding 100 ms), plus the re-ask (8 s gap, at most 2 per waiting state).
- **Result of the v2 run:** loud noise 74 of 119 right (62.2%) against 90%: BELOW; see `docs/TEST_RESULTS.md` (Post-test v2) and `docs/test_run_v2/`.
- **The v1 record is not replaced.** `results/test.jsonl` (540 runs) is untouched and is quoted beside every v2 figure. The v2 run is labelled post-test everywhere.
- **Checks since the freeze:** `git diff --stat 724a2545a2b1f5e8a5c6b8d8b97b7bf2c3ecca10 HEAD -- saakshi eval web tests` lists exactly the files above.

- **6 Dec 2026, supervisor agent only (not part of any evaluated build).** `supervisor_agent/agent.py` now accepts `SAAKSHI_PROBE=on` and `off`, the words that `scripts/deploy_supervisor_agent.sh --probe on|off` writes; before this a deploy with `--probe on` left the diagnostic tool out, because the agent read only `1` or `true`. `tests/test_supervisor_agent.py` gains the checks for it inside an existing test (the test count is unchanged). The voice agent, the engine, the rules, the read-back and the web page are untouched, so the `git diff --stat 724a254 HEAD -- saakshi eval web tests` list above gains `tests/test_supervisor_agent.py` (and, see the next note, `tests/test_server.py`). After the owner's first approval in Gemini Enterprise the same agent was redeployed in place with `--probe off` (the diagnostic tool removed, nothing else changed); the first approval trial ran with the diagnostic present, the second without it.

- **6 Dec 2026, one test assertion made exact (tests only).** In `tests/test_server.py`, `test_typed_decision_over_http_decides_only_after_the_phrase` checked that the four-digit approval code is nowhere in the sale's audit entries by searching their whole text, which includes the hash digests and the timestamps. A four-digit number can appear in those by chance: in 150 repeated runs it did 7 times (4.7%), and only in the `hash`, `prev_hash` and `ts` fields, never in what an entry says. The assertion now searches the entries without those three fields. No code under `saakshi/`, `eval/` or `web/` changed; the `git diff --stat` list above gains `tests/test_server.py`.

- **6 Dec 2026, the page revamped (web files, one declared string in `saakshi/engine.py`, one new browser test; no rule, tool, threshold or measured number changed).** First `web/styles.css` was rewritten (colours, spacing, the dark theme, receipt and chat styling), `web/index.html` gained a step tracker, a brand mark and favicon and one-line panel subtitles, and `web/app.js` gained display hooks (`data-state` on the receipt and on the microphone state) and the code that fills the tracker from the sale on screen (revision `saakshi-00013-n6t`). Then the page was revamped again (revision `saakshi-00014-wgn`): `web/index.html` gained header links (Try it, Operator console, Facts and sources), a simple front screen above the existing layout (a large 'Start voice session' button that drives the same voice session as the console button, three scripted sales, a live caption of the latest line, the five-step tracker, a card with the sale on screen, a line saying what happens next, and the two tap-confirm buttons while a sale awaits confirmation) and a header ('Operator console') above the three panels. The three panels are unchanged: every element id, label and disclosure text is kept, and the consent text that `eval/review_sheet.py` reads from the page is untouched. `web/app.js` gained the code behind the front screen; it calls the same endpoints as the console buttons (`/api/demo/<name>`, `/api/sales/<id>/confirm`) and the same `toggleVoice()`, so it sends nothing new and decides nothing. The new file `tests/ui/check_front.js` (25 checks) covers it. One string in `saakshi/engine.py` changed: the message the engine returns after a sale commits said the receipt was 'sent to the seller's phone', which is untrue for this prototype (the receipt text is a preview; `PROJECT_STATUS.md` had left the fix for after the evaluation). It now says the text is ready for the seller and that the prototype does not send it. It changes only what the model is told after a sale is already recorded, so it cannot change which numbers were recorded; no evaluation was re-run, and the 4 and 5 Dec measurements were taken with the old wording. The 668 automated tests, the 66 + 25 + 15 browser checks and the audit pass. The evaluation never loaded the page (it drives the server over the websocket), so every measurement on record is unaffected by the page changes. The video's live part was recorded on 4 Dec with the old styling; the three panels, their labels and the behaviour are the same. The `git diff --stat 724a254 HEAD -- saakshi eval web tests` list above gains `web/index.html`, `web/styles.css`, `saakshi/engine.py` and `tests/ui/check_front.js`.
