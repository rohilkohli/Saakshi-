# Saakshi evaluation report

Runs: 540 (3 failed and excluded). Protocols: closed_loop, open_loop, open_loop_extra_turn.

> Number words. Hindi: not checked by a native speaker; Punjabi: not checked by a native speaker. **Do not report Hindi or Punjabi results until a native speaker has checked the words** (docs/EVAL_PROTOCOL.md).

Failed-run reasons: APIError: 1006 None. abnormal closure [internal] x2; APIError: 1011 None. The service is currently unavailable. x1

## Headline (pre-declared bars)

- **H2, numbers right in loud noise** (closed_loop, noise in ('mandi_5db', 'tv_5db'), all scenarios): 12.5% (15/120; 95% CI 6.9% to 21.5%) against a bar of 90%: **BELOW**.
  - interval allows for speakers: design effect 1.50 (estimated 1.00; never below 1.5), 5 speaker voice(s), worth about 80 independent runs. A plain interval that ignores speakers would say **BELOW**. Speaker-block bootstrap 95% CI 7.3% to 16.8%. Only 5 speaker voice(s): treat the interval as a rough guide and add voices or people.
  - hi: 9.3% (4/43; 95% CI 3.0% to 25.2%) **BELOW**
  - hinglish: 9.7% (3/31; 95% CI 2.7% to 29.3%) **BELOW**
  - pa: 17.4% (8/46; 95% CI 7.9% to 34.2%) **BELOW**
  - **first pass** (what the agent heard, before any read-back; no first proposal counts as wrong): 61.7% (74/120; 95% CI 50.7% to 71.6%) **BELOW**. Final and first pass are shown together so the bar cannot be read as hiding human correction.
  - failures: 105 of 120; at most 4 may fail for this interval to clear the bar (a plain interval would allow 5).
- **H2, noisy (market 10 dB, market 5 dB, TV 5 dB)**: 21.3% (32/150; 95% CI 14.4% to 30.3%) against a bar of 90%: **BELOW**.
  - interval allows for speakers: design effect 1.50 (estimated 1.00; never below 1.5), 5 speaker voice(s), worth about 100 independent runs. A plain interval that ignores speakers would say **BELOW**. Speaker-block bootstrap 95% CI 15.3% to 25.6%. Only 5 speaker voice(s): treat the interval as a rough guide and add voices or people.
  - first pass: 68.7% (103/150; 95% CI 59.0% to 76.9%) **BELOW**
- **H2, quiet**: 100.0% (30/30; 95% CI 83.9% to 100.0%) against a bar of 95%: **INCONCLUSIVE** (about 110 runs would be needed at this rate).
  - interval allows for speakers: design effect 1.50 (estimated 1.00; never below 1.5), 5 speaker voice(s), worth about 20 independent runs. A plain interval that ignores speakers would say **INCONCLUSIVE**. Speaker-block bootstrap 95% CI 100.0% to 100.0%. Only 5 speaker voice(s): treat the interval as a rough guide and add voices or people.
  - first pass: 96.7% (29/30; 95% CI 78.7% to 99.6%) **INCONCLUSIVE**
  - per-field accuracy (the deck's wording; fields of one sale are not independent, so these intervals are too narrow to judge a bar by): quiet 100.0% (90/90; 95% CI 95.9% to 100.0%); noisy 73.3% (330/450; 95% CI 69.1% to 77.2%); loud 66.9% (241/360; 95% CI 61.9% to 71.6%)
- **H1, committed-record errors**, open_loop vs closed_loop: 11.2% vs 0.6%; reduction 10.61 points (95% CI [6.15, 15.64]); discordant pairs {'a_wrong_b_right': 19, 'a_right_b_wrong': 0}; exact McNemar p = 0.0000; 179 pairs (1 dropped). **MET**.
- **H1, not correct-and-complete**, open_loop vs closed_loop: 25.7% vs 65.4%; reduction -39.66 points (95% CI [-46.93, -32.4]); discordant pairs {'a_wrong_b_right': 2, 'a_right_b_wrong': 73}; exact McNemar p = 0.0000; 179 pairs (1 dropped).
- **H3**: median turn latency 1.77 s (bar 2.0 s): **MET**; mean cost Rs 1.99 per receipt, upper estimate (bar Rs 9): **MET**.
- **H4**: seeded violations escalated 40.7% (22/54; 95% CI 28.7% to 54.0%); false escalations 0.0% (0/126; 95% CI 0.0% to 3.0%): **NOT MET**.
- **Two-party confirmation time** (read-back start to second confirmation): median 29.29 s, p90 34.86 s, n=63. With simulated speakers this includes the simulated reaction delay; real timing needs human sessions.

## Controls

- `control_quiet_E` (open_loop vs closed_loop): 3.3% vs 0.0%, reduction 3.33 points (CI [0.0, 10.0]), p = 1.0000, n = 30.
- `control_extra_turn_E` (open_loop vs open_loop_extra_turn): 11.3% vs 13.6%, reduction -2.26 points (CI [-5.65, 0.56]), p = 0.2891, n = 177.

## By protocol and noise

| protocol | noise | runs | correct and complete | errors | first pass right | median turn latency s | median confirm s |
|---|---|---|---|---|---|---|---|
| closed_loop | mandi_10db | 30 | 56.7% (17/30; 95% CI 39.2% to 72.6%) | 3.3% (1/30; 95% CI 0.6% to 16.7%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.64 | 29.41 |
| closed_loop | mandi_5db | 60 | 25.0% (15/60; 95% CI 15.8% to 37.2%) | 0.0% (0/60; 95% CI 0.0% to 6.0%) | 91.7% (55/60; 95% CI 81.9% to 96.4%) | 2.00 | 29.85 |
| closed_loop | quiet | 30 | 100.0% (30/30; 95% CI 88.6% to 100.0%) | 0.0% (0/30; 95% CI 0.0% to 11.4%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.60 | 29.08 |
| closed_loop | tv_5db | 60 | 0.0% (0/60; 95% CI 0.0% to 6.0%) | 0.0% (0/60; 95% CI 0.0% to 6.0%) | 55.9% (19/34; 95% CI 39.5% to 71.1%) | 6.33 | n/a |
| open_loop | mandi_10db | 30 | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 3.3% (1/30; 95% CI 0.6% to 16.7%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.83 | n/a |
| open_loop | mandi_5db | 60 | 91.7% (55/60; 95% CI 81.9% to 96.4%) | 8.3% (5/60; 95% CI 3.6% to 18.1%) | 91.7% (55/60; 95% CI 81.9% to 96.4%) | 2.13 | n/a |
| open_loop | quiet | 30 | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 3.3% (1/30; 95% CI 0.6% to 16.7%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.99 | n/a |
| open_loop | tv_5db | 59 | 33.9% (20/59; 95% CI 23.1% to 46.6%) | 22.0% (13/59; 95% CI 13.4% to 34.1%) | 60.6% (20/33; 95% CI 43.7% to 75.3%) | 4.35 | n/a |
| open_loop_extra_turn | mandi_10db | 30 | 93.3% (28/30; 95% CI 78.7% to 98.2%) | 6.7% (2/30; 95% CI 1.8% to 21.3%) | 93.3% (28/30; 95% CI 78.7% to 98.2%) | 1.44 | n/a |
| open_loop_extra_turn | mandi_5db | 60 | 93.3% (56/60; 95% CI 84.1% to 97.4%) | 6.7% (4/60; 95% CI 2.6% to 15.9%) | 93.3% (56/60; 95% CI 84.1% to 97.4%) | 1.97 | n/a |
| open_loop_extra_turn | quiet | 30 | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 3.3% (1/30; 95% CI 0.6% to 16.7%) | 96.7% (29/30; 95% CI 83.3% to 99.4%) | 1.36 | n/a |
| open_loop_extra_turn | tv_5db | 58 | 27.6% (16/58; 95% CI 17.8% to 40.2%) | 29.3% (17/58; 95% CI 19.2% to 42.0%) | 47.1% (16/34; 95% CI 31.5% to 63.3%) | 5.95 | n/a |

## Accuracy against noise (closed loop, correct and complete)

Quietest first. The interval allows for speakers. SNR is over speech-active frames; the realised figure is the median the mixer measured.

| noise | target SNR dB | realised SNR dB | runs | correct and complete | clears 90%? |
|---|---|---|---|---|---|
| quiet | 35 | 34.7 | 30 | 100.0% (30/30; 95% CI 83.9% to 100.0%) | INCONCLUSIVE |
| mandi_10db | 10 | 10.0 | 30 | 56.7% (17/30; 95% CI 35.7% to 75.5%) | BELOW |
| mandi_5db | 5 | 5.0 | 60 | 25.0% (15/60; 95% CI 14.2% to 40.2%) | BELOW |
| tv_5db | 5 | 4.9 | 60 | 0.0% (0/60; 95% CI 0.0% to 8.8%) | BELOW |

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
| closed_loop | hi | 63 | 31.7% (20/63; 95% CI 21.6% to 44.0%) | 0.0% (0/63; 95% CI 0.0% to 5.7%) | 94.6% (53/56; 95% CI 85.4% to 98.2%) |
| closed_loop | hinglish | 45 | 28.9% (13/45; 95% CI 17.7% to 43.4%) | 0.0% (0/45; 95% CI 0.0% to 7.9%) | 86.1% (31/36; 95% CI 71.3% to 93.9%) |
| closed_loop | pa | 72 | 40.3% (29/72; 95% CI 29.7% to 51.8%) | 1.4% (1/72; 95% CI 0.2% to 7.5%) | 77.4% (48/62; 95% CI 65.6% to 86.0%) |
| open_loop | hi | 63 | 84.1% (53/63; 95% CI 73.2% to 91.1%) | 4.8% (3/63; 95% CI 1.6% to 13.1%) | 94.6% (53/56; 95% CI 85.4% to 98.2%) |
| open_loop | hinglish | 44 | 70.5% (31/44; 95% CI 55.8% to 81.8%) | 11.4% (5/44; 95% CI 5.0% to 24.0%) | 86.1% (31/36; 95% CI 71.3% to 93.9%) |
| open_loop | pa | 72 | 68.1% (49/72; 95% CI 56.6% to 77.7%) | 16.7% (12/72; 95% CI 9.8% to 26.9%) | 80.3% (49/61; 95% CI 68.7% to 88.4%) |
| open_loop_extra_turn | hi | 63 | 81.0% (51/63; 95% CI 69.6% to 88.8%) | 7.9% (5/63; 95% CI 3.4% to 17.3%) | 91.1% (51/56; 95% CI 80.7% to 96.1%) |
| open_loop_extra_turn | hinglish | 43 | 69.8% (30/43; 95% CI 54.9% to 81.4%) | 16.3% (7/43; 95% CI 8.1% to 30.0%) | 78.9% (30/38; 95% CI 63.7% to 88.9%) |
| open_loop_extra_turn | pa | 72 | 66.7% (48/72; 95% CI 55.2% to 76.5%) | 16.7% (12/72; 95% CI 9.8% to 26.9%) | 80.0% (48/60; 95% CI 68.2% to 88.2%) |

## By protocol and violation type

| protocol | group | runs | correct and complete | errors | first pass right |
|---|---|---|---|---|---|
| closed_loop | below_rate | 18 | 44.4% (8/18; 95% CI 24.6% to 66.3%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 100.0% (14/14; 95% CI 78.5% to 100.0%) |
| closed_loop | moisture | 18 | 33.3% (6/18; 95% CI 16.3% to 56.3%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 85.7% (12/14; 95% CI 60.1% to 96.0%) |
| closed_loop | none | 126 | 31.7% (40/126; 95% CI 24.3% to 40.3%) | 0.8% (1/126; 95% CI 0.1% to 4.4%) | 84.5% (93/110; 95% CI 76.6% to 90.1%) |
| closed_loop | scale | 18 | 44.4% (8/18; 95% CI 24.6% to 66.3%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 81.2% (13/16; 95% CI 57.0% to 93.4%) |
| open_loop | below_rate | 18 | 72.2% (13/18; 95% CI 49.1% to 87.5%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 100.0% (13/13; 95% CI 77.2% to 100.0%) |
| open_loop | moisture | 18 | 72.2% (13/18; 95% CI 49.1% to 87.5%) | 11.1% (2/18; 95% CI 3.1% to 32.8%) | 86.7% (13/15; 95% CI 62.1% to 96.3%) |
| open_loop | none | 125 | 75.2% (94/125; 95% CI 67.0% to 81.9%) | 12.0% (15/125; 95% CI 7.4% to 18.9%) | 86.2% (94/109; 95% CI 78.5% to 91.5%) |
| open_loop | scale | 18 | 72.2% (13/18; 95% CI 49.1% to 87.5%) | 16.7% (3/18; 95% CI 5.8% to 39.2%) | 81.2% (13/16; 95% CI 57.0% to 93.4%) |
| open_loop_extra_turn | below_rate | 18 | 77.8% (14/18; 95% CI 54.8% to 91.0%) | 0.0% (0/18; 95% CI 0.0% to 17.6%) | 100.0% (14/14; 95% CI 78.5% to 100.0%) |
| open_loop_extra_turn | moisture | 18 | 72.2% (13/18; 95% CI 49.1% to 87.5%) | 11.1% (2/18; 95% CI 3.1% to 32.8%) | 86.7% (13/15; 95% CI 62.1% to 96.3%) |
| open_loop_extra_turn | none | 124 | 71.8% (89/124; 95% CI 63.3% to 78.9%) | 16.1% (20/124; 95% CI 10.7% to 23.6%) | 81.7% (89/109; 95% CI 73.4% to 87.8%) |
| open_loop_extra_turn | scale | 18 | 72.2% (13/18; 95% CI 49.1% to 87.5%) | 11.1% (2/18; 95% CI 3.1% to 32.8%) | 81.2% (13/16; 95% CI 57.0% to 93.4%) |

## By protocol and operator self-correction

| protocol | group | runs | correct and complete | errors | first pass right |
|---|---|---|---|---|---|
| closed_loop | False | 153 | 33.3% (51/153; 95% CI 26.4% to 41.1%) | 0.7% (1/153; 95% CI 0.1% to 3.6%) | 85.3% (110/129; 95% CI 78.1% to 90.4%) |
| closed_loop | True | 27 | 40.7% (11/27; 95% CI 24.5% to 59.3%) | 0.0% (0/27; 95% CI 0.0% to 12.5%) | 88.0% (22/25; 95% CI 70.0% to 95.8%) |
| open_loop | False | 152 | 73.0% (111/152; 95% CI 65.5% to 79.4%) | 11.8% (18/152; 95% CI 7.6% to 17.9%) | 86.0% (111/129; 95% CI 79.0% to 91.0%) |
| open_loop | True | 27 | 81.5% (22/27; 95% CI 63.3% to 91.8%) | 7.4% (2/27; 95% CI 2.1% to 23.4%) | 91.7% (22/24; 95% CI 74.2% to 97.7%) |
| open_loop_extra_turn | False | 151 | 72.2% (109/151; 95% CI 64.6% to 78.7%) | 12.6% (19/151; 95% CI 8.2% to 18.8%) | 84.5% (109/129; 95% CI 77.3% to 89.7%) |
| open_loop_extra_turn | True | 27 | 74.1% (20/27; 95% CI 55.3% to 86.8%) | 18.5% (5/27; 95% CI 8.2% to 36.7%) | 80.0% (20/25; 95% CI 60.9% to 91.1%) |

## Read-back catch rate (closed loop)

- Of runs where the first proposal had a wrong number, the final record was right in 66.7% (2/3; 95% CI 20.8% to 93.9%).

## Limits to state with these numbers

- Speakers are synthetic (Gemini TTS) and the noise is procedural unless a recorded track was supplied; this is a pilot, not field validation.
- The simulated seller notices every wrong read-back unless a miss rate is set; real people miss errors. See the miss-rate sensitivity runs.
- Confirmation time with simulated speakers includes the simulated reaction delay.
- Numeric accuracy is measured on the recorded numeric fields of the final record, not on transcripts.
