# Test results: the single run (4 Dec 2026)

One run of the test split, on the frozen build, with the settings fixed beforehand (`docs/FREEZE.md`). It was not repeated and no setting was changed once it had started.
The raw files are in `docs/test_run/`; this page is the reading of them.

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

Labels in `docs/EVIDENCE.md`: accuracy **NOT REPORTABLE** (number words unchecked), approvals **NO RESULT YET** (the ten-plus-two approval trials have not been run), speed **NO RESULT YET**.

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
3. Tap confirmation. The web page already has "Seller confirms (tap)" and "Operator confirms (tap)" buttons; the run used voice only, and a voice "yes" with no reply was the commonest failure in market noise.
4. Let the agent ask again after silence, and let the people repeat a reply (the simulated people say each reply once).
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
