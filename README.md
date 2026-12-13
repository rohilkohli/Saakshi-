<p align="center">
  <img src="docs/img/banner.jpg" alt="Saakshi (साक्षी): a voice witness for fair grain procurement. A Gemini Live voice agent for grain-purchase weighbridges, in Hindi, Punjabi and English." width="100%">
</p>

<div align="center">

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![Gemini Live](https://img.shields.io/badge/Gemini_Live-voice_agent-4285F4?logo=googlegemini&logoColor=white)](#how-a-sale-works)
[![Cloud Run](https://img.shields.io/badge/Cloud_Run-deployed-4285F4?logo=googlecloud&logoColor=white)](docs/RUNBOOK.md)
[![Firestore](https://img.shields.io/badge/Firestore-audit_chain-FFA000?logo=firebase&logoColor=white)](saakshi/store.py)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](saakshi/server.py)

[![668 tests passed](https://img.shields.io/badge/tests-668_passed-188038)](#tests)
[![106 browser checks](https://img.shields.io/badge/browser_checks-106-188038)](#tests)
[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache_2.0-blue)](LICENSE)
[![Synthetic data](https://img.shields.io/badge/data-synthetic-C26401)](#scope-of-the-evidence)

**[▶ Watch the demo](https://youtu.be/SOQSW7pTBoI)** &nbsp;·&nbsp; **[Live prototype](https://saakshi-731134638234.us-central1.run.app)** &nbsp;·&nbsp; **[Test report](docs/TEST_RESULTS.md)** &nbsp;·&nbsp; **[Runbook](docs/RUNBOOK.md)** &nbsp;·&nbsp; **[Project status](PROJECT_STATUS.md)**

<sub>The live prototype asks for an access code, supplied with the hackathon submission. A local run needs no key and no microphone: see [Quick start](#quick-start).</sub>

<sub>Jump to: [Why](#why-this-exists) · [How a sale works](#how-a-sale-works) · [Trust by design](#trust-by-design) · [Supervisor approval](#supervisor-approval-in-gemini-enterprise) · [Results](#results) · [Architecture](#architecture) · [Quick start](#quick-start) · [Docs](#documentation)</sub>

</div>

> [!IMPORTANT]
> **Prototype, synthetic data.** The receipt is a mock: nothing is sent to a seller, and the official form remains the legal record. Made by Team Cyber nex for the Hack2skill × Google Cloud **Build with Gemini** hackathon, PS 04 (Open Innovation: real-world voice AI).

## Why this exists

At a grain purchase centre the sale slip is controlled by one side, and a mismatch with the official form can go unnoticed until payment. One reported case: ₹2,130 a quintal on the slip against ₹2,300 on the official form, ₹22,100 short on 130 quintals (The Tribune, Nov 2024).

**Saakshi** (साक्षी, "witness") puts a neutral voice between the weighbridge operator and the seller. The operator says the sale out loud in Hindi, Punjabi or English. Saakshi reads it back to the seller **in the numbers people actually say** ("paanch sau", "do hazaar paanch sau pachaasi"; digit by digit if asked), checks it against the reference rate **in code**, and records it only after **both** people have confirmed.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/flow-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/img/flow-light.svg">
    <img src="docs/img/flow-light.svg" alt="The five steps of a sale: 1 the operator speaks the sale in Hindi, Punjabi or English; 2 it is read back to the seller in the numbers people say; 3 the seller confirms the current version; 4 the operator confirms; 5 it is recorded as a mock receipt with a 60 second undo. A rule exception goes to a supervisor first, who decides in the web panel or with a typed, one-time phrase." width="900">
  </picture>
</p>

- **It listens the way people talk.** A Gemini Live agent turns the spoken sale (Hindi, Punjabi, English or a mix) into a draft receipt through six tools.
- **It checks in code, not in the model.** Amount, reference rate, moisture limit and scale weight are checked with exact arithmetic. The model never does a sum and never holds the record.
- **It waits for both people.** A sale commits only when the seller **and** the operator confirmed the **current** version. A rule exception waits for a supervisor, every step lands in a hash-chained audit log, and a committed receipt can be undone for 60 seconds.

## At a glance

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/glance-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/img/glance-light.svg">
    <img src="docs/img/glance-light.svg" alt="Five key numbers. Wrong numbers in the record fell from 11.2% to 0.6% with the read-back (20 to 1 of 179 sales): met. Median turn latency 1.83 s, bar at most 2.0 s: met. Cost 4.00 rupees per receipt, upper estimate, bar at most 9 rupees: met. 90.0% right in market noise at 5 dB, 54 of 60, 39 by voice alone: inconclusive on its own. 62.2% right with TV-like babble in the mix, 74 of 119, bar 90%: below the bar." width="900">
  </picture>
</p>

<sub>Closed-loop tests with synthetic voices, generated noise and simulated people, 4 and 5 Dec 2026. Every figure is from [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md); the full scoreboard, with each bar, is in [Results](#results).</sub>

## See it

<p align="center">
  <a href="https://youtu.be/SOQSW7pTBoI"><img src="docs/img/demo-poster.jpg" alt="Watch the Saakshi demo video on YouTube: a sale is spoken in Hindi, read back, confirmed by both people and recorded." width="820"></a>
</p>

<table>
<tr>
<td width="50%" valign="top"><img src="docs/img/front-screen.jpg" alt="The Saakshi front screen: a five-step tracker, a receipt for a sale below the reference rate, and a note that a supervisor must decide."><br><sub><b>Front screen.</b> A scripted sale below the reference rate waits for a supervisor (stand-in model, no key needed).</sub></td>
<td width="50%" valign="top"><img src="docs/img/operator-console.jpg" alt="The operator console: conversation, receipt with the amount computed by the system, supervisor queue and workflow trace."><br><sub><b>Operator console.</b> Conversation, receipt, supervisor queue, workflow trace and audit chain on one page.</sub></td>
</tr>
</table>

## How a sale works

The sequence is the scripted demo **Rate misheard, seller corrects**: the agent hears ₹2,535 where the operator said ₹2,585, and the seller catches it at the read-back.

```mermaid
sequenceDiagram
  autonumber
  actor OP as Operator
  actor SE as Seller
  participant AG as Voice agent<br/>(Gemini Live)
  participant EN as Sale engine<br/>(code)
  actor SU as Supervisor

  OP->>AG: "Gehun, Gurmeet Singh, bawan quintal chalis kilo,<br/>nami gyarah, rate do hazaar paanch sau pachaasi"
  AG->>EN: propose_receipt(rate heard as 2,535)
  EN-->>AG: version 1, amount computed in code, read-back script
  AG->>SE: reads the sale back in spoken numbers
  SE->>AG: "No, the rate is do hazaar paanch sau pachaasi"
  AG->>EN: correct_receipt(rate 2,585)
  EN-->>AG: version 2, earlier confirmations void, new read-back
  AG->>SE: reads version 2 back
  SE->>AG: "Haan ji, theek hai"
  AG->>EN: record_confirmation(seller, version 2)
  OP->>AG: "Confirm"
  AG->>EN: record_confirmation(operator, version 2)
  alt no rule flag
    EN-->>AG: committed, receipt text ready, undo open for 60 s
  else rate below reference, moisture over the limit, or scale mismatch
    EN-->>SU: waiting for a supervisor
    SU->>EN: approves or denies, in the web panel or by typed phrase
    EN-->>AG: committed or denied, written to the audit chain
  end
```

The model passes what it heard to six tools (`propose_receipt`, `correct_receipt`, `record_confirmation`, `cancel_receipt`, `undo_receipt`, `get_receipt_status`) and says what the tool results tell it. The read-back it speaks is a ready-made script in Hindi, Punjabi and English, built by `saakshi/readback.py` from the word tables in `saakshi/numwords.py`, so the model never forms a number word itself and cannot change a figure. `SAAKSHI_READBACK_STYLE=digits` restores the first design (every digit on its own).

## Trust by design

<table>
<tr>
<th width="50%">The model may not</th>
<th width="50%">The code guarantees</th>
</tr>
<tr><td>do arithmetic</td><td>the amount and every rule check are exact (<code>Decimal</code>) and run outside the model</td></tr>
<tr><td>hold the record</td><td>the sale engine owns the state; Firestore keeps sales and the audit chain across restarts</td></tr>
<tr><td>commit a sale</td><td>a sale commits only when the seller and the operator confirmed the current version</td></tr>
<tr><td>guess a number</td><td>a doubtful number (a dropped digit) blocks the read-back and forces a re-check</td></tr>
<tr><td>approve its own exception</td><td>a rule exception cannot commit without a supervisor, and in the chat agent that decision needs a typed, one-time phrase</td></tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/states-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/img/states-light.svg">
    <img src="docs/img/states-light.svg" alt="State machine of a sale. A new sale is a Draft when a value looks like a mishearing, or Awaiting confirmation when the values are plausible. A correction clears the doubt in a Draft, and in Awaiting confirmation a correction makes a new version. When both people confirm the current version the sale is Committed, or Pending approval if a rule flag is open. A supervisor approves a pending sale, which becomes Committed, or denies it, which becomes Denied. A committed sale can be undone within 60 seconds. A Draft, Awaiting or Pending sale can be cancelled." width="900">
  </picture>
</p>

A sale moves through a small state machine, and only these transitions exist. A correction creates a new version and voids earlier confirmations, so a late "yes" to an old read-back is refused.

<details>
<summary><b>Every guarantee, and where it lives in the code</b></summary>

<br>

| Guarantee | Where |
|---|---|
| Amount and all rule checks are exact (Decimal), outside the model | `saakshi/rules.py`, `saakshi/engine.py` |
| A sale commits only when the seller **and** the operator confirmed the **current version**; a correction voids earlier confirmations; a late "yes" to an old read-back is refused | `engine.record_confirmation` |
| A doubtful number (a dropped digit) blocks the read-back and forces a re-check | "clarify" flags |
| A rule exception cannot commit without a supervisor; the operator who took the sale cannot approve it | "approval" flags, `engine.approve` |
| A decision made through the supervisor chat agent needs a one-time phrase that the server issued and the supervisor types back (the agent has no way to supply it), so text inside a sale cannot approve it | `saakshi/approval_challenge.py`, `engine.request_decision` and `confirm_decision`, `supervisor_agent/` |
| A barge-in that cancels a tool call cannot create duplicates or a false "done": calls are idempotent and the bridge re-sends the authoritative state | `live_bridge._push_state_note` |
| 60-second undo; every change is a hash-chained, tamper-evident audit entry | `engine.undo`, `saakshi/audit.py` |
| Sales and the audit chain survive a restart (Firestore, optional). What one operation changed is stored as one unit, never half; only one process at a time can write the record (a newer instance fences the older one). A stored chain that fails verification is never loaded or extended, and a sale left open by a restart is cancelled on the record | `saakshi/store.py`, `engine.restore_from_store` |
| Two-party confirmation time (read-back to second confirmation) is logged per sale | `Sale.metrics()` |
| Public deployments need an access code; approvals need a separate supervisor key | `saakshi/server.py` |

</details>

Two protocols come from one engine, so a comparison changes only the verification step: `closed_loop` (read-back and two-party confirmation) and `open_loop` (commit as soon as the draft is clean, the single-pass baseline), plus `open_loop_extra_turn` as a control for "more turns, no confirmation".

## Supervisor approval in Gemini Enterprise

A supervisor can decide in the web panel (with the supervisor key) or talk to an [ADK agent](supervisor_agent/README.md) registered in a Gemini Enterprise app. The agent lists the sales that wait, and a decision takes two steps that the model cannot complete on its own:

```mermaid
sequenceDiagram
  autonumber
  actor SU as Supervisor
  participant GE as Supervisor agent<br/>(ADK, Gemini Enterprise)
  participant SV as Saakshi server

  SU->>GE: "What is waiting?"
  GE->>SV: list_pending_approvals
  SV-->>GE: SK-0003, rate below the reference, rupees at stake
  SU->>GE: "Approve SK-0003"
  GE->>SV: request_approval (decides nothing)
  SV-->>GE: one-time phrase, for example APPROVE SK-0003 4821
  GE-->>SU: shows the phrase
  SU->>GE: types APPROVE SK-0003 4821
  GE->>SV: confirm_decision with the supervisor's own message
  SV-->>GE: approved, audit entry under the supervisor's own account
```

- The phrase is issued by the server for one sale and one action. It is valid for 120 seconds, works once, and three wrong tries burn it. `confirm_decision` has no parameter for it: the server reads it from the supervisor's own next message.
- The operator who took the sale is refused (and is not even issued a phrase). The tools refuse to act when the platform does not say who the supervisor is.
- A seller's name is untrusted input. A name that contains an instruction cannot approve anything; the scripted demo **Untrusted seller name → supervisor** shows it.
- Each decision is logged with the supervisor's identity, the channel and how it was confirmed (`via: typed_confirmation`).
- **Tested in the app on 6 Dec 2026:** one approval and one denial, typed in the Gemini Enterprise web app. A wrong phrase was refused first each time, and the audit chain verified afterwards (two of the ten positive trials planned; see the last section of [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md)).
- Limit: a supervisor who types the phrase without reading what it approves.

## Results

Every result is from closed-loop runs with **synthetic voices (Gemini TTS), generated noise at stated signal-to-noise ratios and simulated people**; the bars were written down before each run. The harness reports Wilson intervals, an exact McNemar test and verdicts against those bars.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/results-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/img/results-light.svg">
    <img src="docs/img/results-light.svg" alt="Bar chart of sales recorded with all three numbers right. Quiet 100% on both days. Market noise 10 dB: 56.7% on 4 Dec, 96.7% on 5 Dec. Market noise 5 dB: 25.0% and 90.0%. TV-like babble 5 dB: 0.0% and 33.9%. Loud, pooled: 12.5% and 62.2%, against a bar of 90%." width="900">
  </picture>
</p>

| What was asked | Bar | Measured | Status |
|---|---|---|---|
| **Read-back lowers wrong numbers in records** (H1) | interval of the reduction above zero, at least 10 points | 20 of 179 sales (11.2%) without the read-back, 1 of 179 (0.6%) with it; reduction 10.6 points (6.2 to 15.6) | ✅ Met (4 Dec) |
| **Numeric accuracy in loud noise** (H2: market and TV-like babble at 5 dB) | 90% | 15 of 120 (12.5%) on 4 Dec → **74 of 119 (62.2%)**, interval 51.2% to 72.1%, on 5 Dec | 🟠 Below the bar |
| ↳ market noise at 5 dB alone | none of its own | 15 of 60 → **54 of 60 (90.0%)**, interval 79.9% to 95.3%; 39 by voice alone, 15 with a tap | ⚪ Inconclusive on its own |
| ↳ TV-like babble at 5 dB alone | none of its own | 0 of 60 → 20 of 59 (33.9%); 19 of the 20 with a tap | ➖ Reported, no verdict |
| **Accuracy in a quiet room** (H2) | 95% | 30 of 30 on both days (83.9% to 100%) | ⚪ Inconclusive: about 110 runs would be needed |
| **Latency** (H3) | median turn at most 2.0 s | 1.77 s (4 Dec) · 1.83 s (5 Dec, 370 turns) | ✅ Met |
| **Cost** (H3) | at most ₹9 per receipt | ₹1.99 (4 Dec) · ₹4.00 (5 Dec), upper estimates | ✅ Met |
| **Every seeded rule violation reaches a supervisor** (H4) | all of them, at most 10% false escalations | 22 of 54 → 41 of 53 (77.4%); none committed without a supervisor; false escalations 0 of 126 | 🟠 Below the bar |
| **Live supervisor approvals in Gemini Enterprise** | ten positive and two refusal trials planned | one approval and one denial typed in the app (6 Dec); the wrong phrase was refused first each time | ➖ Small scale: 2 of the 10 positive trials |
| **Two-party confirmation speed** | descriptive | median 39.8 s, 90th percentile 84.5 s over 136 simulated sales (5 Dec); median 29.3 s over 63 on 4 Dec | ➖ Descriptive, simulated speakers |

<details>
<summary><b>How to read these numbers</b></summary>

<br>

- **Two runs.** On 4 Dec the code was frozen at commit `724a254` and the test split (540 runs) was run once. On 5 Dec a second stage, declared in advance in [`docs/EVAL_PROTOCOL.md`](docs/EVAL_PROTOCOL.md) (section 11), was tuned on development scenarios and measured **once on 180 fresh scenarios**: the agent asks again when nobody answers, and a person can tap a confirm button when a spoken yes is not picked up. The 4 Dec result stays the record and is printed beside every 5 Dec figure.
- **Taps count.** Of the 74 right loud-noise records on 5 Dec, 40 were confirmed by voice alone and 34 needed at least one tap. A tap is a normal feature of the product (the confirm buttons record the confirmation with method `tap`), but the simulation assumes people press it once voice has failed twice.
- **TV-like babble is the gap.** In 24 of its 59 analysed runs the agent never produced a proposal, even after asking twice and hearing the statement three times. Once a record exists it is mostly right: 74 of 76 loud records had all three numbers right.
- **Integrity findings are reported, not hidden.** Records with a wrong number: 1 of 180 runs on 4 Dec, 3 of 180 on 5 Dec. In 4 of the 180 runs on 5 Dec the agent recorded an operator confirmation that nobody had spoken (the numbers in those records were right). Details: [`docs/test_run_v2/v2_diagnostics.txt`](docs/test_run_v2/v2_diagnostics.txt).
- **By language** the figures are not published, because the Hindi and Punjabi number words have not been checked by a native speaker (evidence label **NOT REPORTABLE**, [`docs/EVIDENCE.md`](docs/EVIDENCE.md)).
- The full write-up, with every table and the raw files, is [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md); raw runs are in [`docs/test_run/`](docs/test_run/) and [`docs/test_run_v2/`](docs/test_run_v2/).

</details>

<details>
<summary><b>Status and integrity of this repository</b></summary>

<br>

- The code was **frozen on 4 Dec 2026** at commit `724a254` for the single test run ([`docs/FREEZE.md`](docs/FREEZE.md)). Later changes under `saakshi/`, `eval/`, `web/` and `tests/` are listed there with their reasons: the re-ask and tap fallback (5 Dec), and the page revamp with one corrected message in `saakshi/engine.py` (6 Dec).
- The deployed server is Cloud Run revision `saakshi-00014-wgn`, built from `main`, with Vertex AI and Firestore ([`docs/RUNBOOK.md`](docs/RUNBOOK.md)).
- 668 automated tests pass (640 on the SDK versions the server image installs) and 106 browser checks pass.
- The evaluation tools (speaker-aware statistics, native-speaker review sheet) run on a laptop, not on the server.

</details>

## Architecture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/img/architecture-light.svg">
    <img src="docs/img/architecture-light.svg" alt="Architecture. The browser streams microphone audio to the Live bridge in the Saakshi server and plays the reply. The Live bridge talks to Gemini Live and passes six tool calls to the sale engine, which holds the rules, the state machine and the audit chain, and writes behind to Firestore. A REST and event stream feeds the receipt, workflow trace and supervisor panel in the browser. The supervisor agent in Gemini Enterprise reaches the same REST interface with a supervisor key." width="900">
  </picture>
</p>

| Layer | What it uses |
|---|---|
| Voice | Gemini Live (`gemini-3.8-live`); PCM 16 kHz in and 24 kHz out in 30 ms chunks; browser microphone with echo cancellation, noise suppression and gain control |
| Server | Python, FastAPI and WebSockets; the sale engine, rules, read-back and audit chain are plain Python |
| Storage | Firestore, optional (`SAAKSHI_STORE=firestore`): sales and the audit chain, written behind, with single-writer fencing |
| Hosting | Cloud Run (one instance), Vertex AI backend, secrets in Secret Manager |
| Supervisor | Google ADK agent on Agent Runtime, registered in a Gemini Enterprise app |
| Client | Vanilla JavaScript, no build step |

## Quick start

### Try it now, no key needed

```bash
git clone https://github.com/rohilkohli/Saakshi-.git && cd Saakshi-
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # soundfile needs libsndfile: apt install libsndfile1
pytest -q                                    # about a minute, offline
SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 python -m saakshi.server
```

Open <http://127.0.0.1:8080> and press **Rate misheard, seller corrects**: you watch the receipt, the read-back, the confirmations, the tool trace and the audit chain update live. The other scripted demos are **Happy path**, **Below reference rate → supervisor** (approve it in the panel), **Doubtful digit re-asked**, **High moisture → supervisor**, **Scale mismatch → supervisor**, **Another below-rate sale → supervisor** and **Untrusted seller name → supervisor**. "Start voice session" in this mode uses a scripted stand-in model that follows the real tool protocol (buttons play each speaker). Neither the demos nor the stand-in involve an AI model, and the page says so.

### With a Gemini key

```bash
export GEMINI_API_KEY=...                    # AI Studio key; free tier first, see docs/RUNBOOK.md on credits
python -m saakshi.server                     # http://127.0.0.1:8080, use a headset
```

Press **Start voice session**, say a sale ("Gehun, Gurmeet Singh, bawan quintal chalis kilo, nami gyarah, rate do hazaar paanch sau pachaasi") and answer the read-back. Vertex AI instead: `SAAKSHI_BACKEND=vertex GOOGLE_CLOUD_PROJECT=... python -m saakshi.server`. To deploy to Cloud Run, see [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

<details>
<summary><b>Public receipts, the facts page and proxy settings</b></summary>

<br>

The receipt text is a preview; it is not sent to a seller. To enable public receipt checks, set `SAAKSHI_PUBLIC_URL` to the server's public `https://` base URL before starting the server. Receipts then include a verification link, the receipt panel shows a QR code, and the public page masks the seller name and verifies the audit chain. The witness record is not the official form. The public-page rate limit uses the direct peer address by default; only set `SAAKSHI_TRUSTED_PROXIES` to comma-separated proxy peer addresses when those proxies replace untrusted `X-Forwarded-For` headers.

The public `/facts` page shows the active rule settings, data handling, review status for number words, and evidence status.

</details>

## Tests

`pytest -q` runs the whole suite offline (about a minute; 668 tests). It covers the engine and rules, the statistics (cross-checked against scipy and statsmodels), the Live bridge (against a fake session built from the SDK's own message types), the runner (deterministic virtual time), the server (REST, websockets, access control), the typed supervisor approval, the review sheet and the supervisor agent (against the real app in memory). The ADK holds the development environment to `google-genai` 2.34, but the server image installs 3.6.1, so `scripts/test_deployed_sdk.sh` runs 640 tests on those versions (it skips the supervisor-agent file, which needs the ADK).

`tests/ui/` drives the real page in Chromium (106 checks).

<details>
<summary><b>Run the browser checks</b></summary>

<br>

Run `npm i playwright`, `mkdir -p /tmp/out`, then:

```bash
PORT=8099 SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 SAAKSHI_PUBLIC_URL=http://127.0.0.1:8099 python -m saakshi.server &
SAAKSHI_URL=http://127.0.0.1:8099 node tests/ui/check.js /tmp/out                 # the main page (66 checks)
SAAKSHI_URL=http://127.0.0.1:8099 node tests/ui/check_front.js                    # the front screen (25 checks)
PORT=8098 SAAKSHI_FAKE_LIVE=1 SAAKSHI_ACCESS_CODE=letmein SAAKSHI_SUPERVISOR_KEY=devkey python -m saakshi.server &
PORT=8097 SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 python -m saakshi.server &
SAAKSHI_LOCKED_URL=http://127.0.0.1:8098 SAAKSHI_OPEN_URL=http://127.0.0.1:8097 node tests/ui/check_locked.js   # access code and supervisor key (15 checks)
```

</details>

## Evaluate it yourself

The harness makes paired scripted sales (Hindi, Punjabi, Hinglish; quiet, market and TV noise at stated SNRs; seeded rule violations; mid-sentence self-corrections), runs each under each protocol, and reports Wilson intervals, an exact McNemar test and verdicts against bars declared in advance.

```bash
python -m eval.runner plan --n 180 --protocols closed_loop open_loop open_loop_extra_turn   # counts and a cost estimate, calls nothing
python -m eval.synth audition --n 20                         # clips for a native speaker to check before you trust any Punjabi number
python -m eval.review_sheet export --out docs/native_review  # the word sheet a Hindi and a Punjabi speaker fill in (see docs/native_review/README.md)
python -m eval.runner run --split dev --n 24 --out results/dev.jsonl --max-usd 5            # needs a key
python -m eval.analyze results/dev.jsonl --out results/dev.md
```

Rehearse the whole pipeline without a key using `--fake-model --virtual-time` (about 25 s for 72 runs); the report then carries a banner saying it tests plumbing only. Read [`docs/EVAL_PROTOCOL.md`](docs/EVAL_PROTOCOL.md) before the test split: tune on `dev`, freeze, run `test` once. That is what was done: the dev passes are in [`docs/DEV_RESULTS.md`](docs/DEV_RESULTS.md), the freeze (commit, file hashes, settings, the exact command) in [`docs/FREEZE.md`](docs/FREEZE.md).

## Repository map

<details>
<summary><b>What is where</b></summary>

<br>

| Path | What |
|---|---|
| `saakshi/` | engine, rules, tools, prompts, read-back, number words, audit, typed-approval text rules, metrics, Live bridge, server (with the public receipt and facts pages), stand-in model |
| `web/` | browser client (vanilla JS, no build step) |
| `eval/` | scenario generator, noise mixer, Gemini TTS synthesiser, runner, analysis, simulator, native-speaker review sheet, confirmation-speed report, volunteer-session kit, approval-trial recorder, evidence formatter, offline recogniser check, start-sensitivity screen |
| `supervisor_agent/` | Google ADK agent for Gemini Enterprise ([`README.md`](supervisor_agent/README.md) inside) |
| `tests/` | pytest suite; `tests/ui/` browser checks (Playwright) |
| `docs/` | evaluation, rules, runbook and research (see [Documentation](#documentation)); `docs/img/` holds the pictures used on this page |
| `scripts/` | `test_deployed_sdk.sh`: runs the tests on the SDK versions the server image installs; `deploy_supervisor_agent.sh` and `preflight_supervisor.py`: deploy kit and connection check for the supervisor agent |
| `misc/` | working papers kept for the record: the 2 Dec plan, background research notes and task prompts ([`README.md`](misc/README.md) inside) |
| `Dockerfile`, `requirements*.txt` | deployment |
| `LICENSE`, `NOTICE`, `third_party/` | the Apache-2.0 licence and attribution |

</details>

## Documentation

| Read | To learn |
|---|---|
| [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) | the single test run (4 Dec), the post-test v2 run (5 Dec) and the Gemini Enterprise approvals (6 Dec), with raw files |
| [`docs/EVAL_PROTOCOL.md`](docs/EVAL_PROTOCOL.md) | hypotheses, bars, statistics, and the v2 stage declared before it was run |
| [`docs/FREEZE.md`](docs/FREEZE.md) | what was frozen on 4 Dec (commit, hashes, settings) and every declared change since |
| [`docs/EVIDENCE.md`](docs/EVIDENCE.md) | the evidence labels (accuracy, approvals, speed) and what each one needs |
| [`docs/DEV_RESULTS.md`](docs/DEV_RESULTS.md) | the development passes used to tune before the freeze |
| [`docs/RULES.md`](docs/RULES.md) | reference rates and moisture rules, with their sources |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | deploy, secrets, rollback and the demo script |
| [`docs/DAY1_CHECKLIST.md`](docs/DAY1_CHECKLIST.md) | the checks that need a person or a console |
| [`docs/native_review/`](docs/native_review/README.md) | the Hindi and Punjabi number-word sheet for native speakers |
| [`supervisor_agent/README.md`](supervisor_agent/README.md) | the ADK supervisor agent and how its typed approval is protected |
| [`PROJECT_STATUS.md`](PROJECT_STATUS.md) | the running log of what was built, decided and measured |
| [`docs/BUILD_RESEARCH.md`](docs/BUILD_RESEARCH.md), [`docs/research_notes/`](docs/research_notes/) | the research behind the build, the statistics and the rules |
| [`misc/`](misc/README.md) | working papers kept for the record: the 2 Dec improvement plan, background research notes and the task prompts |

## Scope of the evidence

**Checked here:** all the logic above; the SDK message and config shapes (built from the installed `google-genai` 2.34 types; the suite also passes on 3.6.1, the version the server image installs); the ADK agent loads with ADK's own loader and its typed two-step approval works against the real app in memory; the browser UI in Chromium; the Firestore store against the real service (write, restore, chain check, voice-use counter); the deployed server (page, access control, scripted demos, a recorded live voice session, the audit chain); and typed approvals inside the Gemini Enterprise app, on a small scale.

**What the measured numbers describe:** synthetic voices, generated noise and simulated people. The simulated people are cooperative: they say yes after the read-back, tap when voice has failed twice, and speak again when the agent is silent.

**Outside what these tests cover:**

- numeric accuracy with real voices, real microphones and a real purchase centre;
- a native-speaker check of the Hindi and Punjabi number words (until it is done, accuracy is labelled NOT REPORTABLE);
- the time two real people take to confirm a sale (the speeds above are from simulated speakers).

The three reference rates in `saakshi/config.py` and the paddy moisture limit were read in official documents on 3 Dec 2026 ([`docs/RULES.md`](docs/RULES.md), [`docs/research_notes/rules_verification_2026-12-03.md`](docs/research_notes/rules_verification_2026-12-03.md)). The wheat moisture rule comes from the RMS 2024-25 specification and is not verified for 2026-27.

## Licence and attribution

Saakshi is released under the [Apache License 2.0](LICENSE). Copyright 2026 Team Cyber nex. It is a prototype for synthetic data, provided "as is": it is not a legal record and is not meant for real transactions.

Portions are adapted from Google's Apache-2.0 [`plain-js-python-sdk-demo-app`](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/gemini/multimodal-live-api/native-audio-websocket-demo-apps/plain-js-python-sdk-demo-app) and stay under that licence; see [`NOTICE`](NOTICE) and [`third_party/LICENSE-APACHE-2.0`](third_party/LICENSE-APACHE-2.0). The public receipt QR code uses [Segno](https://github.com/heuer/segno) (BSD-3-Clause), installed as a dependency.

<p align="center">
  <sub>Saakshi means "witness". Prototype by Team Cyber nex for the Hack2skill × Google Cloud <b>Build with Gemini</b> hackathon.</sub>
</p>
