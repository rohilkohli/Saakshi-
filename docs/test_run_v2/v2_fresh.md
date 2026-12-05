# Saakshi evaluation report

Runs: 180 (1 failed and excluded). Protocols: closed_loop.

> Number words. Hindi: not checked by a native speaker; Punjabi: not checked by a native speaker. **Do not report Hindi or Punjabi results until a native speaker has checked the words** (docs/EVAL_PROTOCOL.md).

Failed-run reasons: APIError: 1006 None. abnormal closure [internal] x1

## Headline (pre-declared bars)

- **H2, numbers right in loud noise** (closed_loop, noise in ('mandi_5db', 'tv_5db'), all scenarios): 62.2% (74/119; 95% CI 51.2% to 72.1%) against a bar of 90%: **BELOW**.
  - interval allows for speakers: design effect 1.50 (estimated 1.00; never below 1.5), 5 speaker voice(s), worth about 79 independent runs. A plain interval that ignores speakers would say **BELOW**. Speaker-block bootstrap 95% CI 56.0% to 67.2%. Only 5 speaker voice(s): treat the interval as a rough guide and add voices or people.
  - hi: 67.4% (29/43; 95% CI 49.1% to 81.6%) **BELOW**
  - hinglish: 75.0% (21/28; 95% CI 52.3% to 89.1%) **BELOW**
  - pa: 50.0% (24/48; 95% CI 33.6% to 66.4%) **BELOW**
  - **first pass** (what the agent heard, before any read-back; no first proposal counts as wrong): 58.0% (69/119; 95% CI 47.0% to 68.2%) **BELOW**. Final and first pass are shown together so the bar cannot be read as hiding human correction.
  - failures: 45 of 119; at most 4 may fail for this interval to clear the bar (a plain interval would allow 5).
- **H2, noisy (market 10 dB, market 5 dB, TV 5 dB)**: 69.1% (103/149; 95% CI 59.5% to 77.4%) against a bar of 90%: **BELOW**.
  - interval allows for speakers: design effect 1.50 (estimated 1.00; never below 1.5), 5 speaker voice(s), worth about 99 independent runs. A plain interval that ignores speakers would say **BELOW**. Speaker-block bootstrap 95% CI 66.0% to 71.7%. Only 5 speaker voice(s): treat the interval as a rough guide and add voices or people.
  - first pass: 65.8% (98/149; 95% CI 56.0% to 74.4%) **BELOW**
- **H2, quiet**: 100.0% (30/30; 95% CI 83.9% to 100.0%) against a bar of 95%: **INCONCLUSIVE** (about 110 runs would be needed at this rate).
  - interval allows for speakers: design effect 1.50 (estimated 1.00; never below 1.5), 5 speaker voice(s), worth about 20 independent runs. A plain interval that ignores speakers would say **INCONCLUSIVE**. Speaker-block bootstrap 95% CI 100.0% to 100.0%. Only 5 speaker voice(s): treat the interval as a rough guide and add voices or people.
  - first pass: 96.7% (29/30; 95% CI 78.7% to 99.6%) **INCONCLUSIVE**
  - per-field accuracy (the deck's wording; fields of one sale are not independent, so these intervals are too narrow to judge a bar by): quiet 100.0% (90/90; 95% CI 95.9% to 100.0%); noisy 73.2% (327/447; 95% CI 68.9% to 77.1%); loud 66.7% (238/357; 95% CI 61.6% to 71.4%)
- **H3**: median turn latency 1.83 s (bar 2.0 s): **MET**; mean cost Rs 4.00 per receipt, upper estimate (bar Rs 9): **MET**.
- **H4**: seeded violations escalated 77.4% (41/53; 95% CI 64.5% to 86.5%); false escalations 0.0% (0/126; 95% CI 0.0% to 3.0%): **NOT MET**.
- **Two-party confirmation time** (read-back start to second confirmation): median 39.82 s, p90 84.50 s, n=136. With simulated speakers this includes the simulated reaction delay; real timing needs human sessions.

## Controls


## By protocol and noise

| protocol | noise | runs | correct and complete | errors | first pass right | median turn latency s | median confirm s |
|---|---|---|---|---|---|---|---|
| closed_loop | mandi_10db | 30 | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 3.3% (1/30; 95% CI 0.6% to 16.7%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.76 | 35.62 |
| closed_loop | mandi_5db | 60 | 90.0% (54/60; 95% CI 79.9% to 95.3%) | 3.3% (2/60; 95% CI 0.9% to 11.4%) | 87.5% (49/56; 95% CI 76.4% to 93.8%) | 1.99 | 43.11 |
| closed_loop | quiet | 30 | 100.0% (30/30; 95% CI 88.6% to 100.0%) | 0.0% (0/30; 95% CI 0.0% to 11.4%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.60 | 28.36 |
| closed_loop | tv_5db | 59 | 33.9% (20/59; 95% CI 23.1% to 46.6%) | 0.0% (0/59; 95% CI 0.0% to 6.1%) | 57.1% (20/35; 95% CI 40.9% to 72.0%) | 7.33 | 87.89 |

## Accuracy against noise (closed loop, correct and complete)

Quietest first. The interval allows for speakers. SNR is over speech-active frames; the realised figure is the median the mixer measured.

| noise | target SNR dB | realised SNR dB | runs | correct and complete | clears 90%? |
|---|---|---|---|---|---|
| quiet | 35 | 35.6 | 30 | 100.0% (30/30; 95% CI 83.9% to 100.0%) | INCONCLUSIVE |
| mandi_10db | 10 | 10.1 | 30 | 96.7% (29/30; 95% CI 78.7% to 99.6%) | INCONCLUSIVE |
| mandi_5db | 5 | 5.0 | 60 | 90.0% (54/60; 95% CI 76.9% to 96.0%) | INCONCLUSIVE |
| tv_5db | 5 | 5.0 | 59 | 33.9% (20/59; 95% CI 21.1% to 49.5%) | BELOW |

Lowest SNR at which every condition at or above it clears 90%: none. (Whole-clip and A-weighted SNR are not the same thing; this is the harness's active-frame SNR.)

## How many runs can fail

Raw runs in a group against the most failures that still let the interval clear 90%, at each design effect. Plan the run size from this table before the test run.

| runs | DEFF 1.0 | DEFF 1.5 | DEFF 2.0 | DEFF 3.0 |
|---|---|---|---|---|
| 64 | 1 | 0 | cannot | cannot |
| 96 | 3 | 2 | 1 | cannot |
| 128 | 6 | 4 | 3 | 1 |
| 160 | 8 | 6 | 5 | 3 |
| 192 | 11 | 9 | 7 | 5 |
| 240 | 14 | 12 | 11 | 8 |
| 320 | 21 | 19 | 17 | 13 |
| 480 | 35 | 32 | 29 | 25 |

## By protocol and language

| protocol | group | runs | correct and complete | errors | first pass right |
|---|---|---|---|---|---|
| closed_loop | hi | 63 | 77.8% (49/63; 95% CI 66.1% to 86.3%) | 0.0% (0/63; 95% CI 0.0% to 5.7%) | 94.2% (49/52; 95% CI 84.4% to 98.0%) |
| closed_loop | hinglish | 45 | 84.4% (38/45; 95% CI 71.2% to 92.3%) | 0.0% (0/45; 95% CI 0.0% to 7.9%) | 85.4% (35/41; 95% CI 71.6% to 93.1%) |
| closed_loop | pa | 71 | 64.8% (46/71; 95% CI 53.2% to 74.9%) | 4.2% (3/71; 95% CI 1.4% to 11.7%) | 74.1% (43/58; 95% CI 61.6% to 83.7%) |

## By protocol and violation type

| protocol | group | runs | correct and complete | errors | first pass right |
|---|---|---|---|---|---|
| closed_loop | below_rate | 18 | 61.1% (11/18; 95% CI 38.6% to 79.7%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 91.7% (11/12; 95% CI 64.6% to 98.5%) |
| closed_loop | moisture | 17 | 76.5% (13/17; 95% CI 52.7% to 90.4%) | 5.9% (1/17; 95% CI 1.0% to 27.0%) | 81.2% (13/16; 95% CI 57.0% to 93.4%) |
| closed_loop | none | 126 | 73.8% (93/126; 95% CI 65.5% to 80.7%) | 1.6% (2/126; 95% CI 0.4% to 5.6%) | 84.0% (89/106; 95% CI 75.8% to 89.7%) |
| closed_loop | scale | 18 | 88.9% (16/18; 95% CI 67.2% to 96.9%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 82.4% (14/17; 95% CI 59.0% to 93.8%) |

## By protocol and operator self-correction

| protocol | group | runs | correct and complete | errors | first pass right |
|---|---|---|---|---|---|
| closed_loop | False | 152 | 73.7% (112/152; 95% CI 66.2% to 80.0%) | 1.3% (2/152; 95% CI 0.4% to 4.7%) | 84.9% (107/126; 95% CI 77.6% to 90.1%) |
| closed_loop | True | 27 | 77.8% (21/27; 95% CI 59.2% to 89.4%) | 3.7% (1/27; 95% CI 0.7% to 18.3%) | 80.0% (20/25; 95% CI 60.9% to 91.1%) |

## Read-back catch rate (closed loop)

- Of runs where the first proposal had a wrong number, the final record was right in 72.7% (8/11; 95% CI 43.4% to 90.3%).

## Limits to state with these numbers

- Speakers are synthetic (Gemini TTS) and the noise is procedural unless a recorded track was supplied; this is a pilot, not field validation.
- The simulated seller notices every wrong read-back unless a miss rate is set; real people miss errors. See the miss-rate sensitivity runs.
- Confirmation time with simulated speakers includes the simulated reaction delay.
- Numeric accuracy is measured on the recorded numeric fields of the final record, not on transcripts.
