# Saakshi evidence report

| Claim | What was measured | n | Result | Verdict | Limits | Source files |
|---|---|---:|---|---|---|---|
| Accuracy | Final-record accuracy (all three numeric fields right) and first-pass accuracy. | n/a | No test-split accuracy result is available yet. | NO RESULT YET | Synthetic voices come from the same model family as the agent; synthetic speech has no Lombard effect; the simulated seller listens perfectly unless a miss rate is set. Microphone type and distance affect results, and noise levels are assumptions, not measured booth data. The human arm is too small to pass the bar. This is a pilot, not field validation. The official form remains the legal record. | analysis: results\test.json; manifest: results\test.jsonl.manifest.json |
| Approvals | Ten positive approval trials and two refusal trials. | n/a | No complete approval-trial counts are available yet. | NO RESULT YET | This is a finite scripted trial, not a population estimate. | approvals: approvals.json |
| Speed | Read-back start to second confirmation; simulated and human sessions kept separate. | n/a | No simulated or human confirmation-speed measurements are available yet. | NO RESULT YET | Simulated confirmation time includes the reaction delay and agent speaking time; it is not real-person speed. | speed: results\speed.json; human: results\human.json |

## Limits

Synthetic voices come from the same model family as the agent; synthetic speech has no Lombard effect; the simulated seller listens perfectly unless a miss rate is set. Microphone type and distance affect results, and noise levels are assumptions, not measured booth data. The human arm is too small to pass the bar. This is a pilot, not field validation. The official form remains the legal record.

## Provenance

- Git commit: `682b2d4207b02709727f49c132b508eb6bd0a567`
- Git describe: `682b2d4-dirty`
- System-instruction SHA-256: unknown

| Input | Status | SHA-256 | Size (bytes) | Modified (UTC) |
|---|---|---|---:|---|
| analysis: results\test.json | missing | n/a | n/a | n/a |
| speed: results\speed.json | missing | n/a | n/a | n/a |
| approvals: approvals.json | missing | n/a | n/a | n/a |
| human: results\human.json | missing | n/a | n/a | n/a |
| manifest: results\test.jsonl.manifest.json | missing | n/a | n/a | n/a |
