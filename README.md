# Saakshi (साक्षी): a voice witness for fair grain procurement

Prototype for the Hack2skill x Google Cloud **Build with Gemini** hackathon, PS 04 (Open Innovation: real-world voice AI). Team Cyber nex (solo entry).

A Gemini Live voice agent takes a grain sale from the weighbridge operator in Hindi, Punjabi or English, reads it back to the seller **in the numbers people actually say** ("paanch sau", "do hazaar paanch sau pachaasi"; digit by digit if asked), checks it against the reference rate **in code**, and issues a digital receipt (mock) only after **both** sides have confirmed. Rule exceptions (rate below the reference, moisture over the limit, weight that disagrees with the scale) go to a supervisor, who can decide in the web panel or in a Gemini Enterprise agent. Everything lands in a hash-chained audit log.

> **Status, 5 Dec 2026.** The code was **frozen** on 4 Dec at commit `724a254` for the single test run (`docs/FREEZE.md`); one declared change was made after it (below). The server runs on Cloud Run with Vertex AI and Firestore as revision `saakshi-00014-wgn`, built from `main` (`docs/RUNBOOK.md`); its page was revamped on 6 Dec (a simple front screen above the console, header links, a new look; web files and one corrected message in `saakshi/engine.py`, declared in `docs/FREEZE.md`). 668 automated tests pass (640 on the SDK versions the server image installs) and 106 browser checks pass. **The 90% bar for loud noise is not demonstrated, in either measurement.** The **single test run** (4 Dec, 540 runs on the frozen build, synthetic voices, generated noise, simulated people) is reported in [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) with the raw files in `docs/test_run/`: in the loud conditions 15 of 120 sales ended as a record with all three numbers right (12.5%, interval 6.9% to 21.5%): BELOW. Most of its failures were conversations that did not finish (a short "yes" drew no reply; TV-like babble was often not registered), not wrong numbers. **After it**, a second stage was declared in advance (`docs/EVAL_PROTOCOL.md`, section 11), tuned on development scenarios and measured **once on 180 new scenarios** on 5 Dec (`docs/test_run_v2/`): the agent asks again when nobody answers, and a person can tap a confirm button when a spoken yes is not picked up. Result: 74 of 119 loud-noise sales right (62.2%, interval 51.2% to 72.1%): still BELOW the bar. Market noise at 5 dB reached 54 of 60 (90.0%, interval 79.9% to 95.3%; 15 of those needed a tap); TV-like babble reached 20 of 59 (33.9%; 19 of the 20 needed a tap), and in 24 of the 59 the agent never understood the statement. Quiet speech worked both times (30 of 30; too few runs to call the 95% quiet bar met: INCONCLUSIVE). Records with a wrong number: 1 of 180 runs on 4 Dec, 3 of 180 on 5 Dec; without the read-back 20 of 179 sales held a wrong number against 1 of 179 with it (4 Dec). In 4 of the 180 runs on 5 Dec the agent recorded the operator's confirmation although only the seller had said yes. Latency (median 1.83 s) and cost (Rs 4.00 per receipt, upper estimate; Rs 1.99 on 4 Dec) met their bars; the bar that every seeded rule violation reaches a supervisor was not met (41 of 53 on 5 Dec, 22 of 54 on 4 Dec; none was committed without a supervisor). The Hindi and Punjabi number words have not been checked by a native speaker, so the evidence label for accuracy is **NOT REPORTABLE** (`docs/EVIDENCE.md`). The supervisor agent is deployed to Agent Runtime and registered in a Gemini Enterprise app; on 6 Dec a team member acting as supervisor typed **one approval and one denial** in its web app, both recorded in the audit chain (`docs/TEST_RESULTS.md`, last section), so typed approvals on that platform are shown **only on that small scale** (two of the ten planned trials). Two-party confirmation speed has not been timed with people (simulated speakers: median 39.8 s on 5 Dec and 29.3 s on 4 Dec, descriptive only). The evaluation tools (speaker-aware statistics, native-speaker review sheet) run on a laptop, not on the server. All data is synthetic. The official form remains the legal record.

> **Project status:** see [`PROJECT_STATUS.md`](PROJECT_STATUS.md) for everything done so far, what is pending and what is not yet proven, and [`docs/IMPROVEMENT_PLAN_2026-12-02.md`](docs/IMPROVEMENT_PLAN_2026-12-02.md) for the ranked plan for the last days before the prototype deadline.

## Try it now, no key needed

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # soundfile needs libsndfile: apt install libsndfile1
pytest -q                                    # about a minute
SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 python -m saakshi.server
```

Open http://127.0.0.1:8080. Open "Scripted demos" and press **Rate misheard, seller corrects**: you watch the receipt, the read-back, the confirmations, the tool trace and the audit chain update live. **Below reference rate** shows the supervisor queue (approve it in the panel). "Start voice session" in this mode uses a scripted stand-in model that follows the real tool protocol (buttons play each speaker). Neither the demos nor the stand-in involve an AI model, and the page says so.

The receipt text is a preview; it is not sent to a seller. To enable public receipt checks, set `SAAKSHI_PUBLIC_URL` to the server's public `https://` base URL before starting the server. Receipts then include a verification link, the receipt panel shows a QR code, and the public page masks the seller name and verifies the audit chain. The witness record is not the official form. The public-page rate limit uses the direct peer address by default; only set `SAAKSHI_TRUSTED_PROXIES` to comma-separated proxy peer addresses when those proxies replace untrusted `X-Forwarded-For` headers.

The public `/facts` page shows the active rule settings, data handling, review status for number words, and evidence status.

## With a Gemini key (Day 1)

```bash
export GEMINI_API_KEY=...                    # AI Studio key; free tier first, see docs/RUNBOOK.md on credits
python -m saakshi.server                     # http://127.0.0.1:8080, use a headset
```

Press **Start voice session**, say a sale ("Gehun, Gurmeet Singh, bawan quintal chalis kilo, nami gyarah, rate do hazaar paanch sau pachaasi"), and answer the read-back. Vertex AI instead: `SAAKSHI_BACKEND=vertex GOOGLE_CLOUD_PROJECT=... python -m saakshi.server`.

## How it works

```mermaid
flowchart LR
  subgraph Browser
    MIC["Mic and speaker<br/>AudioWorklet, 30 ms chunks"]
    UI["Receipt, workflow trace,<br/>supervisor panel, metrics"]
  end
  subgraph Server["Saakshi server (FastAPI)"]
    BR["Live bridge<br/>tool plumbing, latency, cost"]
    ENG["Sale engine<br/>rules, state machine,<br/>audit chain"]
    API["REST + event stream"]
  end
  DB[("Firestore<br/>sales + audit chain")]
  ENG -->|"write-behind"| DB
  MIC <-->|"PCM 16 kHz in, 24 kHz out"| BR
  BR <-->|"Live API"| GEM[("Gemini 3.8 Live")]
  BR -->|"6 tools"| ENG
  ENG --> API --> UI
  SUP["ADK supervisor agent<br/>in Gemini Enterprise"] -->|"REST + key"| API
```

The model **never does arithmetic and never holds state**. It passes the numbers it heard to six tools (`propose_receipt`, `correct_receipt`, `record_confirmation`, `cancel_receipt`, `undo_receipt`, `get_receipt_status`) and says what the tool results tell it. The read-back it speaks is a ready-made script in Hindi, Punjabi and English, built by `saakshi/readback.py` from the word tables in `saakshi/numwords.py`, so the model never forms a number word itself and cannot change a figure. `SAAKSHI_READBACK_STYLE=digits` restores the first design (every digit on its own).

| Guarantee | Where |
|---|---|
| Amount and all rule checks are exact (Decimal), outside the model | `saakshi/rules.py`, `saakshi/engine.py` |
| A sale commits only when the seller **and** the operator confirmed the **current version**; a correction voids earlier confirmations; a late "yes" to an old read-back is refused | `engine.record_confirmation` |
| A doubtful number (a dropped digit) blocks the read-back and forces a re-check | "clarify" flags |
| A rule exception cannot commit without a supervisor; the operator who took the sale cannot approve it | "approval" flags, `engine.approve` |
| A decision made through the supervisor chat agent needs a one-time phrase that the server issued and the supervisor types back (the agent has no way to supply it), so text inside a sale cannot approve it | `saakshi/approval_challenge.py`, `engine.request_decision` and `confirm_decision`, `supervisor_agent/` |
| A barge-in that cancels a tool call cannot create duplicates or false "done": calls are idempotent and the bridge re-sends the authoritative state | `live_bridge._push_state_note` |
| 60-second undo; every change is a hash-chained, tamper-evident audit entry | `engine.undo`, `saakshi/audit.py` |
| Sales and the audit chain survive a restart (Firestore, optional). What one operation changed is stored as one unit, never half; only one process at a time can write the record (a newer instance fences the older one). A stored chain that fails verification is never loaded or extended, and a sale left open by a restart is cancelled on the record | `saakshi/store.py`, `engine.restore_from_store` |
| Two-party confirmation time (read-back to second confirmation) is logged per sale | `Sale.metrics()` |
| Public deployments need an access code; approvals need a separate supervisor key | `saakshi/server.py` |

Two protocols come from one engine so the comparison changes only the verification step: `closed_loop` (read-back and two-party confirmation) and `open_loop` (commit as soon as the draft is clean, the single-pass baseline), plus `open_loop_extra_turn` as a control for "more turns, no confirmation".

## Repository map

| Path | What |
|---|---|
| `saakshi/` | engine, rules, tools, prompts, read-back, number words, audit, typed-approval text rules, metrics, Live bridge, server (with the public receipt and facts pages), stand-in model |
| `web/` | browser client (vanilla JS, no build step) |
| `eval/` | scenario generator, noise mixer, Gemini TTS synthesiser, runner, analysis, simulator, native-speaker review sheet, confirmation-speed report, volunteer-session kit, approval-trial recorder, evidence formatter, offline recogniser check, start-sensitivity screen |
| `supervisor_agent/` | Google ADK agent for Gemini Enterprise (`README.md` inside) |
| `tests/` | pytest suite; `tests/ui/` browser checks (Playwright) |
| `docs/` | `DAY1_CHECKLIST.md`, `RUNBOOK.md`, `EVAL_PROTOCOL.md`, `DEV_RESULTS.md`, `TEST_RESULTS.md` (with the raw files in `test_run/`), `FREEZE.md`, `RULES.md`, `BUILD_RESEARCH.md`, `IMPROVEMENT_PLAN_2026-12-02.md`, `CODING_AGENT_PROMPTS.md`, `OWNER_SIDE_PROMPTS.md`, `VOLUNTEER_PROTOCOL.md`, `GE_PROBE_SHEET.md`, `EVIDENCE.md`, `research_notes/`, `native_review/` |
| `scripts/` | `test_deployed_sdk.sh`: runs the tests on the SDK versions the server image installs; `deploy_supervisor_agent.sh` and `preflight_supervisor.py`: deploy kit and connection check for the supervisor agent |
| `Dockerfile`, `requirements*.txt`, `NOTICE`, `third_party/` | deployment and attribution |

## Evaluation (what the shortlisting asked for)

Prove numeric accuracy in loud Punjabi/Hindi market noise (bar: 90%), test live supervisor approvals, and track two-party confirmation speed. The harness makes paired scripted sales (Hindi, Punjabi, Hinglish; quiet, market and TV noise at stated SNRs; seeded rule violations; mid-sentence self-corrections), runs each under each protocol, and reports Wilson intervals, an exact McNemar test and verdicts against bars declared in advance.

```bash
python -m eval.runner plan --n 180 --protocols closed_loop open_loop open_loop_extra_turn   # counts and a cost estimate, calls nothing
python -m eval.synth audition --n 20                         # clips for a native speaker to check before you trust any Punjabi number
python -m eval.review_sheet export --out docs/native_review  # the word sheet a Hindi and a Punjabi speaker fill in (see docs/native_review/README.md)
python -m eval.runner run --split dev --n 24 --out results/dev.jsonl --max-usd 5            # needs a key
python -m eval.analyze results/dev.jsonl --out results/dev.md
```

Rehearse the whole pipeline without a key using `--fake-model --virtual-time` (about 25 s for 72 runs); the report then carries a banner saying it tests plumbing only. Read `docs/EVAL_PROTOCOL.md` before the test split: tune on `dev`, freeze, run `test` once. That is what was done: the dev passes are in `docs/DEV_RESULTS.md`, the freeze (commit, file hashes, settings, the exact command) in `docs/FREEZE.md`.

## Tests

`pytest -q` runs the whole suite offline (about a minute and a half; 668 tests on 5 Dec). It covers the engine and rules, the statistics (cross-checked against scipy and statsmodels), the Live bridge (against a fake session built from the SDK's own message types), the runner (deterministic virtual time), the server (REST, websockets, access control), the typed supervisor approval, the review sheet and the supervisor agent (against the real app in memory). The ADK holds this environment to `google-genai` 2.34, but the server image installs 3.6.1, so also run `scripts/test_deployed_sdk.sh` (640 tests on those versions; it skips the supervisor-agent file, which needs the ADK).

`tests/ui/` drives the real page in Chromium (106 checks). Run `npm i playwright`, `mkdir -p /tmp/out`, then:

```bash
PORT=8099 SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 SAAKSHI_PUBLIC_URL=http://127.0.0.1:8099 python -m saakshi.server &
SAAKSHI_URL=http://127.0.0.1:8099 node tests/ui/check.js /tmp/out                 # the main page (66 checks)
SAAKSHI_URL=http://127.0.0.1:8099 node tests/ui/check_front.js                    # the front screen (25 checks)
PORT=8098 SAAKSHI_FAKE_LIVE=1 SAAKSHI_ACCESS_CODE=letmein SAAKSHI_SUPERVISOR_KEY=devkey python -m saakshi.server &
PORT=8097 SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 python -m saakshi.server &
SAAKSHI_LOCKED_URL=http://127.0.0.1:8098 SAAKSHI_OPEN_URL=http://127.0.0.1:8097 node tests/ui/check_locked.js   # access code and supervisor key (15 checks)
```

## What is and is not verified

Verified here: all logic above, the SDK message and config shapes (built from the installed `google-genai` 2.34 types; the suite also passes on 3.6.1, the version the server image installs), the ADK agent loads with ADK's own loader and its typed two-step approval works against the real app in memory, the browser UI in Chromium, the Firestore store against the real service (write, restore, chain check, voice-use counter), and the deployed server (page, access control, scripted demos, a recorded live voice session, the audit chain). **Measured on synthetic data only:** seven dev passes (`docs/DEV_RESULTS.md`) and the single test run (`docs/TEST_RESULTS.md`). **Not demonstrated, needs a person or a console:** numeric accuracy in loud noise with real voices, whether Gemini Enterprise passes the supervisor's identity and only the supervisor's latest message to the agent (the typed approval depends on both) and whether it shows ADK's confirmation prompt, approvals typed inside the app, two-party confirmation time with real people, whether the Hindi and Punjabi words are right (nobody has checked them), and real-microphone behaviour in a mandi. See `docs/DAY1_CHECKLIST.md`.

## Licence and attribution

Portions are adapted from Google's Apache-2.0 `plain-js-python-sdk-demo-app`; see `NOTICE`. Choose a licence for the rest before publishing. The three reference rates in `saakshi/config.py` and the paddy moisture limit were read in official documents on 3 Dec 2026 (`docs/RULES.md`, `docs/research_notes/rules_verification_2026-12-03.md`); the wheat moisture rule comes from the RMS 2024-25 specification and is not verified for 2026-27.
