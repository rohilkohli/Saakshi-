# Volunteer-session protocol

## Purpose and limits

This small human arm checks whether real voices behave like the synthetic speakers, especially when market noise is present. It is not a pass/fail test and cannot establish field validity or clear the 90% accuracy bar. Use the same sale cards, app workflow, noise labels, and scoring definitions for every pair.

All sale scenarios and seller identities on the cards are synthetic. Use only the printed card details; do not enter a real seller's information or a volunteer's name anywhere.

## Consent and privacy

Before a real session, show the consent dialog in [web/index.html](../web/index.html). Its Hindi and Punjabi wording is draft text that has not been checked by native speakers. Have a native speaker translate and check the explanation in the volunteer's language before asking for consent; do not use the draft wording as an approved translation.

Explain that the participant is speaking to an AI voice agent, not a person; live voice is sent to Google's Gemini service and Google's terms apply; the prototype does not save audio; and spoken words and sale details are retained as text on the page, in the sale record, and in the audit log. Use made-up names and numbers only. The official form remains the legal record. Do not record, request, or retain audio files. Keep the audit export, hidden key, and scoring sheet private and outside version control.

Only run real sessions with the approved live backend after consent and the required account/key setup. `SAAKSHI_FAKE_LIVE=1` and the scripted demos are for rehearsal, not for measuring volunteer accuracy.

## Prepare the kit and room

From the repository root, generate the cards and hidden answer key:

```powershell
python -m eval.human_cards --seed 20261203 --pairs 3 --sales 12 --out human_kit/
```

Print the operator pages in A4 portrait at 100% scale. Keep `human_kit/key.csv` from volunteers; it contains the answer key and seeded violations. Prepare a working copy of `human_kit/scores_template.csv` for the facilitator. Copy rows only for attempted sales that have an on-screen sale ID into `scores.csv`; include interrupted attempts rather than dropping them, and leave unattempted template rows out. Fill in the sale ID and remaining session fields. Do not import the blank template.

For each session, use a headset or lapel microphone. Play the recorded market-noise track from a loudspeaker. Measure the sound level in dB(A) with a phone sound-meter app at the microphone position, not beside the loudspeaker. Record the dB(A), phone model and app, microphone type, and microphone-to-speaker distance in the score row's `notes`, for example: `phone=Pixel 7; meter=Sound Meter; mic=lapel; distance=15 cm`. Use the `noise_label` for the track played.

## Run a pair

Assign the two people the anonymous IDs shown on their cards. The operator reads each card as written, saying the numbers naturally; the seller listens to the read-back and responds as they normally would. The operator then confirms the read-back. If either person hears an error, follow the app's correction flow and do not confirm the wrong version. Swap operator and seller after six sales, following the IDs on the cards and scoring sheet.

Record only the app's sale ID, confirmation method for each party (`voice` or `tap`), whether the app was restarted, the measured noise level, and the equipment details above. Do not put participant names, contact details, demographics, or free-text descriptions of what a participant said in `notes`. Mark `restarted=yes` if the app/session had to be restarted for that sale.

## Stop rule

Stop immediately if anyone is uncomfortable or asks to stop. Do not persuade them to continue. Do not start another sale for that person; follow the organizer's approved process for any text already written to the page, sale record, or audit log.

## Import and report

Export the complete audit while the server is still running. The importer verifies the audit chain and requires the `entries` count to equal `total`; a truncated export is not usable. Keep the hidden key separate from the volunteer-facing cards and use the exact sale IDs from the page.

```powershell
python -m eval.human_import --key human_kit/key.csv --scores scores.csv --audit human_kit/audit.json --out results/human.jsonl
python -m eval.analyze results/test.jsonl --human results/human.jsonl --out results/test-with-human.md
```

The human section is separate from the synthetic verdicts. It reports first-pass and final accuracy per sale with plain Wilson intervals, by language and noise label, plus confirmation-time spread. It has no verdict. State that the sample is too small to clear the 90% bar, and do not pool human runs into synthetic results or claim field validation. Follow the reporting rules in [docs/EVAL_PROTOCOL.md](EVAL_PROTOCOL.md), including the limits on Punjabi results until the number words have been reviewed.

## Offline rehearsal

This checks the page, audit export, importer, and report without a microphone, API key, or volunteer audio. The scripted demos are not human observations and must never be reported as such.

In PowerShell terminal 1, start the stand-in server:

```powershell
$env:SAAKSHI_FAKE_LIVE = "1"
$env:SAAKSHI_DEMO_OPEN = "1"
python -m saakshi.server
```

In terminal 2, generate a kit, then open `http://127.0.0.1:8080`. Expand **Scripted demos (no microphone or API key)**; run **Happy path**, wait for the receipt to be committed, then run **Rate misheard, seller corrects** and wait for its receipt. Confirm that the page's audit-chain status is intact. Export the complete audit using the raw response bytes so the JSON is not rewritten:

```powershell
python -c "import os, urllib.request; request=urllib.request.Request('http://127.0.0.1:8080/api/audit?limit=2000', headers={'X-Saakshi-Code': os.environ.get('SAAKSHI_ACCESS_CODE', '')}); open('human_kit/audit.json', 'wb').write(urllib.request.urlopen(request).read())"
```

Make `scores.csv` by copying the `P1-S001` and `P1-S002` rows from `scores_template.csv`; enter `SK-0001` and `SK-0002` as their sale IDs, `voice` for both confirmation methods, and `no` for `restarted`. The canned demo sale values are not generated from those cards, so the resulting accuracy figures are deliberately mismatched and must not be interpreted. Because these no-microphone demos have no measured noise, use `0` only as a rehearsal placeholder for `noise_dba` and write `rehearsal only; no microphone or noise measurement` in `notes`. Never use that placeholder for a real session.

Import those two rows as above. To exercise the report when no test-split file exists yet, create a clearly labelled simulated base file, then pass the imported rows only through `--human`:

```powershell
New-Item -ItemType Directory -Force results | Out-Null
python -m eval.simulate --n 12 --out results/rehearsal-synthetic.jsonl
python -m eval.analyze results/rehearsal-synthetic.jsonl --human results/human.jsonl --out results/rehearsal-report.md
```

The simulated base data and scripted demo rows are plumbing fixtures only. Do not use either in an evaluation claim. Stop the local server with Ctrl+C after the rehearsal.
