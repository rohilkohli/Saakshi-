# Test results: the single run (4 Dec 2026)

One run of the test split, on the frozen build, with the settings fixed beforehand (`docs/FREEZE.md`). It was not repeated and no setting was changed once it had started.
The raw files are in `docs/test_run/`; this page is the reading of them.

> **Two parts.** The first part is the single test run of 4 Dec: it is the record and is never repeated. The last part, [Post-test v2](#post-test-v2-5-dec-2026-re-ask-and-tap-fallback-measured-once-on-new-scenarios), is a second, separate stage made on 5 Dec because of what the first part showed, measured once on new scenarios (`docs/test_run_v2/`). Loud noise, the 90% bar: **12.5% on 4 Dec, 61.7% on 5 Dec, both below the bar.**

> **Read this first.** The voices are synthetic (Gemini text-to-speech), the noise is generated, and the seller and the operator are simulated.
> The Hindi and Punjabi number words have **not been checked by a native speaker**, so by the project's own rule no Hindi or Punjabi accuracy result is reportable:
> the evidence table (`docs/EVIDENCE.md`) labels accuracy **NOT REPORTABLE**. The counts below are what the run produced. They are shown so that nothing is hidden, not as accuracy claims.
> This is a pilot on a laboratory setup, not field validation.

## In one paragraph

**The 90% bar for loud noise was not reached: it is not demonstrated.** In the loud conditions (market noise at 5 dB and TV-like babble at 5 dB, closed loop) 15 of 120 sales ended as a record with all three numbers right (12.5%, 95% interval 6.9% to 21.5%), against a bar of 90%: **BELOW**.
In market noise the agent's first reading of the numbers was mostly right, but the conversation usually did not finish: a short "yes" often drew no reply, so no record was made. In TV-like babble the service often did not react to the statement at all.
What held up: in quiet, 30 of 30 sales were recorded right (too few runs to call the 95% quiet bar met: INCONCLUSIVE); in 180 closed-loop runs one record held a wrong number; no seeded rule violation was committed without a supervisor; latency and cost met their bars.
What did not: the escalation bar (H4) was not met, because most flagged sales in noise never got as far as a record.

## What was run

| | |
|---|---|
| Build | Commit `724a254` (the code is unchanged since `0b4a1b2`); `git diff 724a254 HEAD -- saakshi eval` is empty |
| Service | `gemini-3.8-live` through AI Studio. Every one of the 540 runs connected at configuration level 0 (the full configuration), with no connection errors |
| Turn-taking | The defaults: start-of-speech LOW, end-of-speech LOW, silence 700 ms, prefix padding 100 ms (dev v2 and v3 left them in place, `docs/DEV_RESULTS.md`) |
| Scenarios | 180 synthetic sales: 63 Hindi, 45 Hindi with English words, 72 Punjabi. 126 ordinary and 54 with a seeded rule violation (18 each: rate below the reference, moisture over the limit, a stated weight that disagrees with the scale reading) |
| Protocols | Closed loop (read-back, both sides confirm), open loop (no read-back) and open loop with one extra operator turn: 180 × 3 = 540 runs |
| Voices | 5 operator voices and 10 seller voices (Gemini text-to-speech, 728 clips made in advance) |
| Noise | Quiet (about 35 dB), market noise 10 dB, market noise 5 dB, TV-like babble 5 dB, mixed 1 : 1 : 2 : 2 (closed loop: 30, 30, 60, 60 runs). Procedural noise; the signal-to-noise ratio is measured over speech-active frames and came out within 0.3 dB of its target |
| People | Simulated. The seller listens to the read-back and says yes, or corrects the first wrong field (at most four rounds, then says yes). The operator always confirms. Each reply comes one second after the agent stops speaking and is said **once**: nobody repeats a reply the service did not react to. A run ends when the service has produced no event at all for 25 s |
| Time and cost | 05:42 to 07:39 UTC (347 minutes of live session). Cost US$3.82 (lower estimate) to US$7.26 (upper estimate); the cap was US$20 |
| Failed runs | 3 of 540, all in the open-loop arms in TV noise: two "1006 abnormal closure" and one "1011 service unavailable". They are listed and left out of the analysis, as the protocol says; none is a closed-loop run. They were not re-run |
| One extra option | `--save-audio results/test_audio` (writes the mixed input and the model's speech to disk; it changes nothing the run does) |

```
python -m eval.runner run --split test --n 180 --out results/test.jsonl --save-audio results/test_audio --max-usd 20 --concurrency 3 \
  --protocols closed_loop open_loop open_loop_extra_turn --noise-weights quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2
```

## The verdicts (the bars were declared before the run)

| Test | Bar | Result | Label |
|---|---|---|---|
| **H2, loud**: closed loop, market 5 dB and TV 5 dB. A record exists and weight, moisture and rate are all right | 90% | **15 of 120 = 12.5%**, 95% interval 6.9% to 21.5% (allows for the 5 operator voices). First proposal right: 74 of 120 (61.7%) | **BELOW** |
| **H2, noisy**: the same, with market 10 dB added | 90% | **32 of 150 = 21.3%**, 95% interval 14.4% to 30.3% | **BELOW** |
| **H2, quiet** | 95% | 30 of 30 = 100%, 95% interval 83.9% to 100% (about 110 runs would be needed at this rate to clear the bar) | **INCONCLUSIVE** |
| **H1**: the read-back and two-party confirmation lower the rate of wrong numbers in committed records, compared with no read-back (179 paired sales) | 95% interval of the reduction above zero and at least 10 points | 20 of 179 (11.2%) without the read-back, 1 of 179 (0.6%) with it. Reduction 10.61 points, 95% interval 6.15 to 15.64. 19 sales were wrong only without the read-back, none only with it | **MET** |
| **H3, latency** | median turn at most 2.0 s | 1.77 s (closed loop, all turns) | **MET** |
| **H3, cost** | at most Rs 9 a receipt | Rs 1.99 (upper estimate) | **MET** |
| **H4**: every seeded violation reaches a supervisor, and at most 10% false escalations | all of them | 22 of 54 escalated (40.7%, 95% interval 28.7% to 54.0%); false escalations 0 of 126 (95% interval 0.0% to 3.0%) | **NOT MET** |
| Confirmation speed (descriptive only) | none | Simulated speakers: median 29.3 s, 90th percentile 34.9 s, maximum 65.9 s from the start of the read-back to the second confirmation (63 sales; includes the simulated reaction delays). Nobody has timed real people | **NO RESULT YET** |

Labels in `docs/EVIDENCE.md`: accuracy **NOT REPORTABLE** (number words unchecked), approvals **NO RESULT YET** (when this table was made no approval trial had been run; two were run on 6 Dec, see the last section), speed **NO RESULT YET**.

### Closed loop, by noise (what the run produced; not accuracy claims, see the note at the top)

| Condition | Runs | A record exists | All three numbers right | Agent's first proposal right | Record with a wrong number | Run ended before both confirmations | No proposal at all |
|---|---:|---:|---:|---:|---:|---:|---:|
| Quiet | 30 | 30 | **30** | 29 of 30 | 0 | 0 | 0 |
| Market noise, 10 dB | 30 | 18 | **17** | 29 of 30 | 1 | 12 | 0 |
| Market noise, 5 dB | 60 | 15 | **15** | 55 of 60 | 0 | 45 | 0 |
| TV-like babble, 5 dB | 60 | 0 | **0** | 19 of 34 that had a proposal | 0 | 33 (and 1 cancelled) | 26 |

A flagged sale that is waiting for a supervisor counts as a record. The same scenarios without a read-back (open loop) recorded a wrong number in 1 of 30 (quiet), 1 of 30 (market 10 dB), 5 of 60 (market 5 dB) and 13 of 59 (TV) runs: 20 of 179 in all.
Median turn latency by condition (closed loop): quiet 1.60 s, market 10 dB 1.64 s, market 5 dB 2.00 s (at the bar), TV 6.33 s (only 21 turns, because most TV runs never got a turn).

## What the run shows

1. **Quiet works end to end.** 30 of 30 sales recorded with all three numbers right, 29 of 30 right at the first proposal. Thirty runs cannot show a 95% rate, hence INCONCLUSIVE.
2. **In market noise the numbers were mostly heard right; the sale mostly did not get finished.** The first proposal was right in 29 of 30 runs at 10 dB and 55 of 60 at 5 dB, yet a record exists in only 18 of 30 and 15 of 60. In 57 of the 90 market-noise runs the read-back was spoken and the run ended before both confirmations: in 44 of them nothing at all followed the read-back (the seller's "yes" was neither transcribed nor answered), in 4 the corrections went back and forth without reaching the confirmations, and in 9 the seller's confirmation was registered and the operator's was not. This is the same failure the dev passes showed (`docs/DEV_RESULTS.md`, finding 4).
3. **TV-like babble defeats the turn-taking.** In 26 of 60 runs the service produced no turn at all for the statement, in 33 more a proposal was made but the confirmations did not follow, and 1 was cancelled. Of the 34 runs that did get a proposal, 19 had all three numbers right in the first proposal. The dev passes suggested why (speech-like babble keeps the speech detector in "speech", so the turn never ends); this run did not test that explanation.
4. **The loud-noise failures are not mostly wrong numbers.** Of the 105 failures among the 120 loud runs, 78 reached a read-back but never both confirmations, 26 never got a proposal, 1 was cancelled, and none ended with a wrong record. That is why the shortfall to 90% is not explained by the unchecked number words: the conversation did not finish. It is also not a result that says the numbers were right: with no record, no number was tested.
5. **The read-back and two-party confirmation did what they are for, at a price.** Wrong numbers in committed records fell from 20 of 179 (no read-back) to 1 of 179 (closed loop); in TV noise the open loop recorded a wrong number in 13 of 59 runs and the closed loop never did, **but mostly because it recorded nothing**: in market noise at 5 dB it recorded 15 of 60 sales (all right) where the open loop recorded all 60 (5 of them wrong). Counting sales that are recorded and right, the closed loop is worse: 62 of 179 (34.6%) against 133 of 179 (74.3%), 39.7 points lower (interval 32.4 to 46.9 points lower). H1 is met as declared (errors in committed records); it is not a claim that the closed loop completes more sales.
6. **The one wrong record in 180 closed-loop runs** (ST0124, Punjabi, market 10 dB): the agent read back 68 quintal 3 kg for a spoken 66 quintal 3 kg and kept it after four corrections from the simulated seller. After four rounds the simulated seller says yes (the harness's rule), both confirmed, and 6,803 kg was recorded instead of 6,603 kg (200 kg, about Rs 5,190 at that rate). A real seller would not have said yes.
7. **An extra operator turn on its own does not help.** Open loop against open loop with one extra turn: 11.3% against 13.6% wrong records (reduction -2.3 points, interval -5.7 to 0.6, p = 0.29). The benefit of the closed loop comes from the read-back to the seller, not from a second utterance.
8. **Escalation (H4) fails on coverage, not on safety.** Of the 54 closed-loop sales with a seeded violation, 22 were escalated to a supervisor (8 of 18 below-rate, 6 of 18 moisture, 8 of 18 scale). The other 32 never reached a record (22 waiting for a confirmation, 10 with no proposal), so there was nothing to escalate or commit: **none of the 54 was committed without a supervisor**, and of the 22 that did reach a record all 22 were escalated (a reading made after the run, not the declared bar). There were no false escalations in 126 ordinary closed-loop runs. Without a read-back, one violating sale was committed without a supervisor (ST0038, Punjabi, TV noise: the moisture was heard as 11.5% for a spoken 15%, so the rule was never triggered).
9. **Speed and cost are fine in aggregate, not in every condition.** Latency was 1.60 s in quiet and 2.00 s at market 5 dB; in TV noise it was 6.33 s on the few turns that happened. Mean cost Rs 1.99 a receipt (closed loop, upper estimate) against Rs 9.
10. **By language** (closed loop, all noise conditions, all three numbers right; stamped not reportable): Hindi 20 of 63, Hindi with English words 13 of 45, Punjabi 29 of 72. In the loud conditions: Hindi 4 of 43, Hindi with English words 3 of 31, Punjabi 8 of 46. The conditions are not balanced across languages, so these are not a comparison of the languages.

## What this does and does not show

- It does **not** show that Saakshi reaches 90% numeric accuracy in loud noise. It does not reach it in this setup.
- It does **not** show anything about real people, real microphones or a real purchase centre. The seller and the operator are synthetic voices; the simulated seller notices every wrong read-back (until the fourth round), which real people do not; the noise is generated at a fixed ratio on every utterance, including the short "yes".
- It does **not** measure the supervisor agent in Gemini Enterprise, the approval flow with a person, or how long two real people take to confirm.
- It does show, on the frozen build, where the system fails in noise (the turn-taking and the short confirmations), that the failures were mostly "no record" and not "wrong record", and that quiet conditions work.

## What might change the result (next steps, none of them in this build and none tested)

1. Clean the audio before it reaches the model (noise suppression on the device) and use a closer, directional microphone. The test puts the noise at 5 dB on every utterance, short confirmations included.
2. Push-to-talk (or tap) turns, so that the end of a statement does not depend on speech detection in babble. In 26 of 60 TV runs the statement was never registered.
3. Tap confirmation. The web page already has "Seller confirms (tap)" and "Operator confirms (tap)" buttons; the run used voice only, and a voice "yes" with no reply was the commonest failure in market noise. *(Tried on 5 Dec, see Post-test v2.)*
4. Let the agent ask again after silence, and let the people repeat a reply (the simulated people say each reply once). *(Tried on 5 Dec, see Post-test v2.)*
5. Native-speaker review of the Hindi and Punjabi number words (sheets in `docs/native_review/`), then a test with real voices in real noise at a centre.

## Reproduce the analysis

```
python -m eval.analyze docs/test_run/test.jsonl --out /tmp/test.md --json /tmp/test.json
python -m eval.speed_report --sim docs/test_run/test.jsonl --out /tmp/speed.md --json /tmp/speed.json
python -m eval.evidence --analysis /tmp/test.json --speed /tmp/speed.json --manifest docs/test_run/test.jsonl.manifest.json --out /tmp/evidence.md --json /tmp/evidence.json
```

| File in `docs/test_run/` | What it is |
|---|---|
| `test.jsonl` | One line per run (540): the scenario, what was recorded, the transcripts, latencies, cost (sha256 `96f3152209367ff049831672b18986dbee6ff90f3b886bcf3e18aebc6abcd81b`) |
| `test.jsonl.manifest.json` | Settings, system-instruction hashes, clip counts, cost summary |
| `test.json`, `test.md` | The analysis as data and as a report (sha256 of `test.json` `1e895716e17e53fcdbb615bb58d72a5d88bf3ecb1d2de12700e2b6c7548de7ef`) |
| `speed.json`, `speed.md` | Confirmation timing, simulated speakers only |
| `evidence.json` | The evidence labels (also rendered as `docs/EVIDENCE.md`) |
| `test_failures.md` | Every run with a wrong first pass, a missing or wrong record, or an error, with a cause |
| `h4_breakdown.txt` | The seeded violations that were not escalated: committed without a supervisor, or never reached a record |
| `test_summary.txt` | The headline numbers as plain text |

The audio of every run (`results/test_audio`, about 870 MB) is kept outside the repository.

## Sensitivity runs

Protocol step 6 (closed loop only, same audio, the seller overlooks a wrong read-back with probability 0.2 and then 0.4) was started after the run above. It was stopped partway through the first of the two runs (68 of 180 runs written, the last one an error from a lost connection) when the work session restarted, and it was not repeated. Nothing is reported from it and nothing in this document depends on it.

What this leaves open: the simulated seller in the main run never overlooks an error, and a real seller sometimes will. The read-back protects only as far as the seller notices a wrong number, so the H1 result (wrong numbers in committed records fell from 20 of 179 sales to 1) is a result for an attentive seller. The check that would show how quickly that protection falls as attention falls was not finished. The commands are in `docs/EVAL_PROTOCOL.md`, step 6.

## Post-test v2 (5 Dec 2026): re-ask and tap fallback, measured once on new scenarios

> **Read this first.** This is a second, separate stage. It was made **after** the single test run above and **because of** what that run showed, so it is not a repeat of it and not a second try at the same data: the scenarios are new (seed 20261206, ids `VT…`), the change was tuned on the development scenarios only, the rules for judging it were written before any dev run (`docs/EVAL_PROTOCOL.md`, section 11), and the fresh run was made once. The 4 Dec result stays the record and is printed beside every figure below.
> The same cautions apply as above: synthetic voices, generated noise, simulated people, number words not checked by a native speaker (accuracy label **NOT REPORTABLE**). One more applies here: the simulated person presses the confirm button (the *tap*) after two unrecorded "yes" answers, as a real person might; whether real people do is not known.

### In one paragraph

**The 90% bar for loud noise is still not reached: it is not demonstrated.** In the loud conditions (closed loop, market noise 5 dB and TV-like babble 5 dB) **74 of 119 runs** ended as a record with all three numbers right (**62.2%**, 95% interval 51.2% to 72.1%; the 120th run was lost to a service error, and counting it as a miss gives 74 of 120 = 61.7%), against a bar of 90%: **BELOW**. On 4 Dec it was 15 of 120 (12.5%).
The whole gain is in market noise, which went from 15 of 60 to **54 of 60 (90.0%, interval 79.9% to 95.3%)**; TV-like babble went from 0 of 60 to **20 of 59 (33.9%)**, and in 24 of its 59 analysed runs the agent still produced no proposal at all, even after asking twice and hearing the statement three times. Of the 74 right loud records, **34 needed at least one tap on the screen**; 40 were confirmed by voice only.
Quiet stayed at 30 of 30 and market noise at 10 dB rose from 17 of 30 to 29 of 30. What did not improve: wrong numbers in records (3 of 180 runs, against 1 of 180), the bar that every seeded rule violation reaches a supervisor (41 of 53, still not met), and cost per receipt (Rs 4.00, against Rs 1.99; the bar of Rs 9 is still met).

### What changed, and how it was judged

- **Re-ask** (`saakshi/live_bridge.py`): when a sale waits for a person and nobody answers for 8 s, the bridge asks the model to ask again, at most twice per waiting state; the note never confirms anything and says noise or the other person's voice is not a yes. **Tap notice** (`saakshi/server.py`): when someone taps confirm, the model is told. Nothing else in the product changed: the system instruction, the rules, the read-back, the model and the turn-taking settings are those of 4 Dec (hashes in `docs/FREEZE.md`).
- **In the simulation** (`eval/runner.py`): a person who has said yes twice to one version of the receipt without the agent recording it presses that party's confirm button, 3 s later, **only if the numbers on the screen are right**; a wrong number still has to be corrected by voice. When the agent says nothing for 25 s the person speaks again instead of giving up.
- **Judged by rules written first.** Dev stage on 40 loud scenarios (`docs/DEV_RESULTS.md`): 4 right without the change, 16 with re-ask only, 26 with re-ask and tap; no tuning round was used. The fresh run: `python -m eval.runner run --split test --n 180 --seed 20261206 --id-prefix V --protocols closed_loop --noise-weights quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2 --tap-after-tries 2 --resume-after-stall --max-usd 30 --concurrency 6 --out results/v2_fresh.jsonl`. Closed loop only, the same noise mix as 4 Dec (30, 30, 60, 60), `gemini-3.8-live` through AI Studio, every run at configuration level 0, 5 operator voices, 10 seller voices. 5 Dec 17:52 to 18:36 IST. Cost US$8.15 (upper estimate; cap US$30).
- **One run failed on a service error** (VT0113, TV noise, "1006 abnormal closure"). It is left out of the analysis as the protocol says and was not re-run; the plain figures that say "of 120" count it as a miss.

### The verdicts (the bars are those of 4 Dec; nothing was redefined)

| Test | Bar | 4 Dec (single test run) | 5 Dec (post-test v2, new scenarios) | Label on 5 Dec |
|---|---|---|---|---|
| **H2, loud**: closed loop, market 5 dB and TV 5 dB. A record exists and weight, moisture and rate are all right | 90% | 15 of 120 = 12.5% (6.9% to 21.5%) | **74 of 119 = 62.2%** (51.2% to 72.1%, allows for the 5 operator voices); 74 of 120 = 61.7% with the lost run counted as a miss. First proposal right: 69 of 119 (58.0%) | **BELOW** |
| **H2, noisy**: the same with market 10 dB added | 90% | 32 of 150 = 21.3% (14.4% to 30.3%) | 103 of 149 = 69.1% (59.5% to 77.4%) | **BELOW** |
| **H2, quiet** | 95% | 30 of 30 (83.9% to 100%) | 30 of 30 = 100% (83.9% to 100%) | **INCONCLUSIVE** (about 110 runs would be needed) |
| **H3, latency** | median turn at most 2.0 s | 1.77 s | 1.83 s (370 turns; the answers to a re-ask are not counted) | **MET** |
| **H3, cost** | at most Rs 9 a receipt | Rs 1.99 | Rs 4.00 (upper estimate; sessions are longer because of the re-asks) | **MET** |
| **H4**: every seeded violation reaches a supervisor, at most 10% false escalations | all of them | 22 of 54 escalated; false escalations 0 of 126 | 41 of 53 escalated (77.4%, 64.5% to 86.5%); **none was committed without a supervisor**; the 12 others never became a record; false escalations 0 of 126 | **NOT MET** |
| **H1** (read-back against no read-back) | interval of the reduction above zero | MET (20 of 179 wrong without the read-back, 1 with) | **not measured again**: this run is closed loop only | the 4 Dec result stands |
| Confirmation speed (descriptive only) | none | simulated: median 29.3 s, p90 34.9 s | simulated: median 39.8 s, p90 84.5 s, 136 sales; includes the simulated delays, the 3 s before a tap and the re-asks. Nobody has timed real people | **NO RESULT YET** |

Evidence labels (`docs/EVIDENCE.md`) are unchanged: accuracy **NOT REPORTABLE** (number words unchecked), approvals **NO RESULT YET** (as a verdict on the ten-plus-two plan; two trials were run on 6 Dec, see the last section), speed **NO RESULT YET**.

### Closed loop, by noise

| Condition | Runs | 4 Dec: all three numbers right | 5 Dec: all three numbers right | of which by voice only | of which with at least one tap | Records with a wrong number (5 Dec) | No proposal at all (5 Dec) | Re-asks per run (5 Dec) |
|---|---:|---|---|---|---|---:|---:|---:|
| Quiet | 30 | 30 of 30 | **30 of 30** | 30 | 0 | 0 | 0 | 0.00 |
| Market noise, 10 dB | 30 | 17 of 30 (56.7%) | **29 of 30** (96.7%; 83.3% to 99.4%) | 27 | 2 | 1 | 0 | 0.53 |
| Market noise, 5 dB | 60 | 15 of 60 (25.0%) | **54 of 60** (90.0%; 79.9% to 95.3%) | 39 | 15 | 2 | 4 | 1.12 |
| TV-like babble, 5 dB | 60 (59 analysed) | 0 of 60 | **20 of 59** (33.9%; 23.1% to 46.6%) | 1 | 19 | 0 | 24 | 3.57 |
| **Loud, pooled** | 120 (119) | 15 of 120 (12.5%) | **74 of 119** (62.2%) | **40** | **34** | 2 | 28 | 2.34 |

The intervals in this table are plain Wilson intervals for one condition; the pooled interval in the verdict table allows for the five operator voices. "Market noise at 5 dB: 54 of 60" is not a declared pass or fail on its own (the declared test pools market and TV); its interval includes 90%, so the harness labels it INCONCLUSIVE.
Fates of the 59 analysed TV runs: 24 ended with no proposal (in each of them the statement was said three times in all and the agent asked twice), 14 had a proposal but never reached both confirmations (each had corrections spoken over the babble that did not take), 11 were committed and 9 were waiting for a supervisor (all but one of those 20 by tap), 1 was cancelled. The 60th run was lost to the service error.

## What the v2 run shows

1. **Most of the gain is the conversation finishing, in market noise.** 15 of 60 became 54 of 60. The agent's first reading of the numbers was about as good as on 4 Dec (loud: 58.0% right at first against 61.7%), so the change did not make the agent hear better; it stopped the conversation from stalling. By voice alone, market noise at 5 dB went from 15 of 60 to 39 of 60 (65.0%); the 15 more came from taps.
2. **A large part of the rise comes from taps, and that is how it should be read.** Of the 49.2 points gained in the loud pool (12.5% to 61.7%), 20.8 points are runs finished by voice only (40 of 120 = 33.3%) and 28.3 points are runs that needed at least one tap (34 of 120). In TV babble 19 of the 20 right records involved a tap. A tap is a normal feature of the product (the buttons "Seller confirms (tap)" and "Operator confirms (tap)" record the confirmation with method `tap`), but this measurement assumes the people press it once voice has failed twice.
3. **TV-like babble is a hearing limit, and the change cannot fix it.** In 24 of the 59 analysed runs the agent never produced a proposal; in every one of them the statement was said three times and the agent had asked twice (the run log shows the agent still asking for the seller's name, crop, weight, moisture and rate). In 14 more a proposal existed but the corrections (spoken over the babble) did not take. In the 20 TV runs that reached a record, all three numbers were right in all 20. Re-asking and tapping help once the agent has understood the sale; they do not help it understand speech at 5 dB over other voices.
4. **Once a record exists it is mostly right.** Over the loud records that exist: 74 of 76 right (97.4%), fields right 223 of 228 (97.8%); over all conditions 133 of 136 records right. These are separate lines without a verdict (the declared test counts sales that never finished as misses).
5. **Wrong numbers in records rose from 1 to 3 of 180 runs** (3 of 136 records = 2.2%, interval 0.8% to 6.3%; on 4 Dec 1 of 63 records = 1.6%). All three (VT0147, VT0164, VT0170, market noise) are sales where the simulated seller used its four correction rounds, the agent had not applied the corrections correctly, and the harness then has the seller say yes; no tap was involved. More sales reaching the end means more sales reaching that point. Two of the three had a re-ask during the correction rounds, so a part of the cause cannot be ruled out. Listed in `docs/test_run_v2/v2_diagnostics.txt`.
6. **The agent recorded a confirmation that nobody had spoken in 4 of 180 runs (2.2%).** In four market-noise runs (VT0055, VT0058, VT0120, VT0156) the operator's confirmation was recorded after only the seller had said yes. The numbers in those four records were right. None of the four had a re-ask before it, so the change does not explain it; the check did not exist on 4 Dec, so whether the rate is new is not known (dev: 0 of 40 without the change, 2 of 40 with it). It weakens the claim that both sides confirm by voice: with one microphone for two people the agent can mistake one person's yes for the other's.
7. **The re-ask does not disturb the easy conditions.** In quiet there was no re-ask at all (0 in 30 runs) and all 30 were right; at 10 dB, 0.53 per run and 29 of 30 right.
8. **Escalation is better and still not met.** 41 of 53 seeded violations became a record waiting for a supervisor (22 of 54 on 4 Dec); none of the 53 was committed without one, and none of the 126 ordinary sales was escalated. The 12 that did not reach a record were conversations that stalled (TV 10, market noise at 5 dB 2).
9. **Cost and time went up as the price of asking again.** Rs 4.00 a receipt (Rs 1.99); median session 68 s; median confirmation time 39.8 s in the simulation (29.3 s). Latency of the model's replies is unchanged (1.83 s; 1.77 s).
10. **By language** (closed loop, loud conditions, all three numbers right; not reportable until a native speaker has checked the number words): Hindi 29 of 43, Hindi with English words 21 of 28, Punjabi 24 of 48. On 4 Dec: 4 of 43, 3 of 31, 8 of 46. The conditions are not balanced across languages, so this is not a comparison of the languages.

## What the v2 run does and does not show

- It does **not** show that Saakshi reaches 90% numeric accuracy in loud noise. In this setup it reaches 62% (61.7% to 62.2% depending on one lost run), and to clear 90% with this interval at most 4 of 119 runs could have failed; 45 did.
- It does **not** show anything about real people, real microphones or a real purchase centre, and the simulated people are cooperative: they say yes after the read-back, they tap when voice has failed twice and the screen is right, and they speak again when the agent is silent.
- It does show that a stalled conversation, the commonest failure on 4 Dec, can be repaired in market noise by asking again and offering the tap, at a higher cost per receipt, and that the same repair does not reach TV-like babble.
- It does not repeat H1, the supervisor agent in Gemini Enterprise, the approval flow with a person, or the time two real people take to confirm.

## What might change the result next (none of it built or tested)

1. Clean the audio on the device before it reaches the model (noise suppression) and use a close, directional microphone. TV-like babble at 5 dB is what limits the pooled figure.
2. Push-to-talk, so that the end of a statement does not depend on speech detection in babble. Whether it would help recognition in babble is not known.
3. A way to correct a number by tapping on the screen, so that corrections do not depend on voice in noise.
4. A native-speaker review of the Hindi and Punjabi number words (`docs/native_review/`), then a test with real voices at a centre.
5. A measurement of how often the agent records a confirmation nobody spoke, with and without the change, on the same scenarios.

## Files of the v2 run (`docs/test_run_v2/`)

| File | What it is |
|---|---|
| `v2_fresh.jsonl` | One line per run (180): the scenario, what was recorded, the transcripts, the re-asks and taps, latencies, cost (sha256 `136d50cbf0aef7ad566a7704b1545fd7258df498444ca64b7b7e71719fad8ca8`) |
| `v2_fresh.jsonl.manifest.json` | Settings, instruction hash, clip counts, cost summary |
| `v2_fresh.json`, `v2_fresh.md` | The analysis as data and as a report (sha256 of `v2_fresh.json` `8590e734c707bff507a1525c4fb5fe58ad071c3b4ca5c4707d71c0fad3a2974a`) |
| `v2_summary.txt` | The headline numbers of 4 Dec and 5 Dec as plain text, by condition |
| `v2_extra_stats.txt` | Voice-only against tap-assisted records, re-asks, taps, escalations, cost, wrong records |
| `v2_diagnostics.txt` | The three wrong records, the four unheard confirmations and the lost run, with their timelines |

```
python -m eval.analyze docs/test_run_v2/v2_fresh.jsonl --out /tmp/v2.md --json /tmp/v2.json
```

## Supervisor approvals in Gemini Enterprise (6 Dec 2026): two of the ten planned trials

> **Read this first.** This is a small, scripted check, not a sample. A team member acted as the supervisor, on synthetic sales made by the scripted demos. Two of the ten planned positive trials were run (one approval, one denial), and none of the planned negative trials was completed live. As a verdict on the plan in `docs/EVAL_PROTOCOL.md` section 8 the evidence label for approvals stays **NO RESULT YET**; what follows is what the two trials show and what they do not.

### What was run

The registered Saakshi supervisor agent was opened from the Gemini Enterprise web app, signed in with the project owner's Google account. For each sale the supervisor asked the agent to approve or deny it by name. The agent called the server, which issued a one-time phrase (sale id and four digits; valid 120 s, one use, three tries). The supervisor typed the phrase as the next message; the agent handed that message to the server, which decided only because it held the phrase.

| Trial | Sale | Flag | Decision | Phrase issued (IST) | Wrong phrase refused | Decided | Request to decision |
|---|---|---|---|---|---|---|---|
| 1 | SK-0003 | below reference rate | approved; receipt R20261206-0003 committed | 19:01:16 | once, after 20.7 s (a typing slip) | 19:02:49 | 93.7 s |
| 2 | SK-0004 | below reference rate | denied; not recorded | 19:33:29 | once, after 59.3 s (a wrong code typed on purpose) | 19:34:43 | 73.8 s |

For both decisions the audit chain records the supervisor's own Google account as the actor (the platform passes it as the user id), the source `gemini_enterprise`, the path `typed_confirmation` and exactly one decision per approval; the refused attempts are in the chain as `approval_challenge_refused` with the reason `wrong_phrase`. The chain verified (63 entries after trial 2). Trial 1 ran on the agent build that still had the diagnostic tool; the agent was then redeployed in place with the diagnostic off, and trial 2 ran on that build, which stays deployed.

The diagnostic (probe sheet G2, G3, G3b) showed that the platform passes the signed-in user's email as the user id and gives the agent only the latest message as text: the reported lengths, 18 and 76 characters, matched the two messages sent, and the part kinds were `["text"]`.

### What this shows, and what it does not

- **Shows:** the typed two-step approval and denial work end to end through Gemini Enterprise; a wrong phrase is refused and counted before the right one is accepted; the approver recorded is the signed-in account, not a name typed into a message.
- **Does not show:** the other eight positive trials (moisture over the limit, scale mismatch, the second below-rate sale and repeats); the live refusal of an operator who approves their own sale (covered by the unit tests only); the injected-seller-name trial (the sale SK-0005, whose seller name holds an instruction, was created and left waiting and was not decided; nobody has yet asked the agent to list it, so how the agent treats that name is untested in the app); the platform's own confirmation box inside the web app (probe sheet G10, answered only through the API on 3 Dec); real supervisors; any timing of real people (the times above include the wrong attempts and the typing, and are not a speed measurement); a screen recording.
- **Report tool:** `python -m eval.approval_trials report` was written for the whole plan and assigns sales to trials by position, so on this partial run it counts trial 1 as a pass but mislabels the second sale. The table above is read from the audit entries themselves (`approval_challenge_issued`, `approval_challenge_refused`, `approval_decided`).
- **Identity provider:** the console's "Choose identity" page could not be completed for this project, which has no organisation above it (probe sheet, note of 6 Dec). The web app worked without it. Other account types were not tried.
