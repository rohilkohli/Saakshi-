# Dev results (4 Dec 2026)

Seven closed-loop passes over the **24 dev scenarios** (the first dev run also had an open-loop arm), all before the single test run. They were made to find faults and to settle the turn-taking settings, **not to make claims**:
the voices are synthetic (Gemini text-to-speech), the noise is generated, the seller and operator are simulated, and the Hindi and Punjabi number words have not been checked by a native speaker.
Nothing here is a result on the test split; that single run was made afterwards and is in `TEST_RESULTS.md`. The raw files (`results/dev*.jsonl` with their manifests) are not in the repository; this page is the record.

## What was run

| Pass | Setting | Strictly correct (of 24) | Loud: market 5 dB and TV 5 dB (of 12) | Market 10 dB (of 6) | Quiet (of 6) | Wrong records | Agent speech cut off | Cost, upper estimate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| First dev run | defaults, before the two fixes below | 10 | 3 | 3 | 4 | 0 | 6 | US$0.53 |
| V0 | defaults | 13 | 3 | 4 | 6 | 0 | 10 | US$0.67 |
| V0r | defaults, run again | 14 | 3 | 5 | 6 | 0 | 4 | US$0.63 |
| V1 | end-of-speech HIGH, 700 ms | 14 | 3 | 5 | 6 | 3 | 57 | US$1.25 |
| V2 | end-of-speech HIGH, 400 ms | 9 | 1 | 2 | 6 | 3 | 87 | US$1.16 |
| V3 | start-of-speech HIGH | 15 | 4 | 5 | 6 | 0 | 101 | US$1.26 |
| V4 | start-of-speech HIGH, prefix 300 ms | 15 | 3 | 6 | 6 | 0 | 127 | US$1.77 |

*Strictly correct* means a record exists and weight, moisture and rate are all right; a flagged sale that is waiting for a supervisor counts, a sale that never reached a record does not.
*Wrong records* are runs that ended with a record holding a wrong number. *Agent speech cut off* counts the times the service decided someone had started speaking over the agent (noise included).
The defaults are start-of-speech LOW, end-of-speech LOW, silence 700 ms, prefix 100 ms.

## What was decided, and by which rule

Each rule was written down before the passes it governs ran (in working notes; this page and the protocol's Deviations list record them now).

- **Dev v2 (V0, V1, V2):** V1 or V2 would replace the defaults only with at least 4 more strictly correct runs than V0, the 6 quiet runs not worse, and no wrong committed number. V1 had 1 more and committed 3 wrong records in TV noise; V2 had 4 fewer and 3 wrong records. Neither qualified.
- **Dev v3 (V0r, V3, V4):** V3 or V4 would replace the defaults only with at least 4 more than the better of V0 and V0r (so 18), quiet still 6 of 6 and no wrong record. Both had 15. Neither qualified.
- **The defaults stay** and are what the frozen build uses. The two passes with identical settings (V0 and V0r) differ by one run, so differences of one or two runs between settings are noise at this size.

## What the passes show

1. **Quiet works.** 6 of 6 in every pass after the runner fix. The first dev run had 4 of 6: two flagged Punjabi sales (24 s of read-back each) were cut off by the harness's fixed 25 s wait, not by the service (see the Deviations list in `EVAL_PROTOCOL.md`).
2. **TV at 5 dB does not work.** 0 of 6 with the defaults in both passes (and in V3 and V4). Either the statement is never registered (3 or 4 of 6 runs end with no proposal: the speech-like babble keeps the speech detector in "speech", so the turn never ends) or digits are misheard and the correction loop does not settle within four rounds. 5 of the 6 TV scenarios failed in all six passes of dev v2 and v3.
3. **Market noise is in between and unsteady.** 4 or 5 of 6 at 10 dB, 3 of 6 at 5 dB. Individual scenarios flip between identical passes (SD0002, SD0011, SD0012, SD0022, SD0024 each went both ways), which is why one pass of 24 says little.
4. **The commonest failure in market noise is a short "haan" that draws no reply.** In 4 of V0's 8 unfinished runs the seller's or the operator's "yes" was played and the service did not react to it. Start-of-speech HIGH fixes some of these (V3 and V4 leave 1 run each waiting for a confirmation, against 8 and 5 for V0 and V0r) but turns the noise itself into speech: the agent is cut off 101 and 127 times in 24 runs against 4 and 10, three runs per pass end cancelled, and the cost doubles. That is not a trade worth making in a mandi, so it was not adopted.
5. **No wrong number was committed in closed loop with the default settings:** 0 wrong records in the 72 closed-loop runs of the three passes with defaults (the first dev run, V0 and V0r: the same 24 scenarios three times). In the first dev run the open loop (no read-back) recorded a wrong number in 4 of 24 runs. End-of-speech HIGH (V1, V2) did end with wrong numbers in TV noise: the agent changed the receipt 3 to 8 times in those runs (more often than the four corrections the simulated people make before they give up and accept what is on the screen, as a tired seller would), and the final version was far from what was said (for example 23,500 kg for 5,989). A read-back only protects while the people listening keep catching what is wrong.
6. **Seeded violations that produced a record were all escalated** (V0 4 of 4, V0r 5 of 5). The ones that were not escalated (the escalation check reads 4 of 7 and 5 of 7, and does not meet its bar of every case) are sales that never reached a record: two TV runs where the statement was never registered, and in V0 one unfinished run. No violating sale was committed unflagged in any closed-loop pass with defaults.
7. **Speed and cost met their bars on dev with the defaults:** median turn latency 1.7 to 1.9 s against 2.0 s, mean cost Rs 1.9 to 2.5 per receipt (upper estimate) against Rs 9.
8. **Read-back language** (a rough check by the script of the read-back text). Before the prompt change 12 of 18 read-backs were in the language spoken, the others following the seller's name (a Hindi sentence about a Singh read back in Punjabi). After it, 14 of 19: the name-driven slips are gone, and a few Punjabi statements are read back in Hindi and a few Hindi-with-English ones in English. Whether the language is right is for the native-speaker review.

## What this means for the test run

The bars for loud and noisy conditions (90%) are far from where the dev passes sit (25 to 40%). The test run will say so with a proper interval; a result BELOW the bar is a valid outcome and will be reported as it is.
What would have to change to reach those bars is not a setting: a front end that cleans the audio before it reaches the model (noise suppression on the device, a push-to-talk button so that turns do not depend on speech detection in babble), and a closer microphone. Those are the next steps, not part of this build.

## Post-test v2: re-ask and tap fallback (5 Dec 2026, dev only)

The same 40 loud dev scenarios (20 market 5 dB, 20 TV 5 dB), closed loop, same audio and noise, three arms (`docs/EVAL_PROTOCOL.md` section 11). Dev numbers are for choosing, never results.

| Arm | What changed | Strictly correct | Market 5 dB | TV 5 dB | Runs with a record | Wrong records | Runs with a tap | Upper cost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B0 | the 4 Dec behaviour | 4 of 40 | 3 of 20 | 1 of 20 | 4 | 0 | 0 | US$0.97 |
| B1 | re-ask after 8 s of no answer (twice at most) | 16 of 40 | 15 of 20 | 1 of 20 | 19 | 3 | 0 | US$2.58 |
| B2 | re-ask, then the person taps after two spoken yes answers, and speaks again after a silent agent | 26 of 40 | 20 of 20 | 6 of 20 | 30 | 4 | 20 | US$2.85 |

Reading: the baseline reproduces the 4 Dec picture (10%), because the conversation stops at the confirmation step: 26 of its 40 runs ended waiting for a confirmation. The re-ask alone rescues market noise most of the time (3 to 15 of 20) and does almost nothing for TV chatter (1 of 20): there the statement is often never recognised, and the recognised ones carry wrong numbers. The tap fallback completes the rest of the market-noise sales (20 of 20) and some TV ones (6 of 20). **Twenty of the 40 B2 runs needed at least one tap**, so most completed sales in loud noise were not confirmed by voice alone. Five TV runs ended with no proposal at all after three attempts and two nudges (no transcript of the operator's statement), and 4 records held a wrong number (taps on a wrong screen value, now ruled out in the runner). One B1 run hit the harness's 300 s wall-time limit.
Confirmations recorded for a party who had not said yes: B0 0 of 40 runs, B1 1, B2 2. None followed a nudge (the model recorded a second yes from the seller as the operator's, or took a correction as a seller's yes); they are the single-microphone problem, not a new one, and are counted in the fresh evaluation.
The arithmetic that matters for the 90% bar: pooled loud noise is market 5 dB plus TV 5 dB in equal numbers, so with market noise near the top the pooled figure cannot exceed about 50% plus half the TV rate. TV at 30% leaves the pooled figure near 65%.

