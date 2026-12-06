# Saakshi evidence report

> This table was generated from the single test run of 4 Dec (`docs/test_run/`). The post-test v2 evaluation of 5 Dec (`docs/test_run_v2/`, reading in `docs/TEST_RESULTS.md`) carries the same labels: accuracy **NOT REPORTABLE** (number words unchecked), approvals **NO RESULT YET** (as a verdict on the ten-plus-two plan; two trials were run on 6 Dec, see the last section of `docs/TEST_RESULTS.md`), speed **NO RESULT YET**.

> **WARNING:** Hindi results are not reportable until the words have been checked. Punjabi results are not reportable until the words have been checked.

| Claim | What was measured | n | Result | Verdict | Limits | Source files |
|---|---|---:|---|---|---|---|
| Accuracy | Final-record accuracy (all three numeric fields right) and first-pass accuracy. | n/a | Hindi results are not reportable until the words have been checked. Punjabi results are not reportable until the words have been checked. | NOT REPORTABLE | Synthetic voices come from the same model family as the agent; synthetic speech has no Lombard effect; the simulated seller listens perfectly unless a miss rate is set. Microphone type and distance affect results, and noise levels are assumptions, not measured booth data. The human arm is too small to pass the bar. This is a pilot, not field validation. The official form remains the legal record. | analysis: docs/test_run/test.json; manifest: docs/test_run/test.jsonl.manifest.json |
| Approvals | Ten positive approval trials and two refusal trials. | n/a | No complete approval-trial counts are available yet. | NO RESULT YET | This is a finite scripted trial, not a population estimate. | No input file supplied |
| Speed | Read-back start to second confirmation; simulated and human sessions kept separate. | simulated n=63 | Descriptive timing only; no accuracy judgment is made. Simulated: median 29.294 s, p90 34.863 s, maximum 65.898 s, n=63. Human: n/a. | NO RESULT YET | Simulated confirmation time includes the reaction delay and agent speaking time; it is not real-person speed. | speed: docs/test_run/speed.json |

## Limits

Synthetic voices come from the same model family as the agent; synthetic speech has no Lombard effect; the simulated seller listens perfectly unless a miss rate is set. Microphone type and distance affect results, and noise levels are assumptions, not measured booth data. The human arm is too small to pass the bar. This is a pilot, not field validation. The official form remains the legal record.

## Provenance

- Git commit: `9a0d88e35e841b9c80d08321a81f43615f943a0d`
- Git describe: `eval-freeze-20261204-3-g9a0d88e`
- System-instruction SHA-256 (closed_loop): `033468f72322f4c9aee5e3386a4e827652f61cd8e81d3c7d2a9398dc046c091d`
- System-instruction SHA-256 (open_loop): `1dcf79f17442c375b835e3c1f5192a9435ba83c7400880be969e1e8d18384cdf`
- System-instruction SHA-256 (open_loop_extra_turn): `c72637bd298b64733e233e78be707256d043d4c4ed65e5efa839ac113b7cf1cb`

| Input | Status | SHA-256 | Size (bytes) | Modified (UTC) |
|---|---|---|---:|---|
| analysis: docs/test_run/test.json | available | 1e895716e17e53fcdbb615bb58d72a5d88bf3ecb1d2de12700e2b6c7548de7ef | 142745 | 2026-12-04T07:41:24.372131+00:00 |
| speed: docs/test_run/speed.json | available | 74dd1e34ecaab4a07e331aabd5616b1d0547ebe5b2bb9caa40fb2149867a436e | 2106 | 2026-12-04T07:41:24.375249+00:00 |
| approvals: not supplied | not supplied | n/a | n/a | n/a |
| human: not supplied | not supplied | n/a | n/a | n/a |
| manifest: docs/test_run/test.jsonl.manifest.json | available | 2f1ed3d865231c2facfd85c72b9c71ad63f7d31dd8ab6833a40acbf39041666a | 4189 | 2026-12-04T07:41:24.370553+00:00 |
