# Saakshi: project status

**As of 2 December 2026.** The hackathon prototype is due about **6 December 2026** (the event microsite says the prototype window is 30 Nov to 6 Dec; the real deadline will be on the prototype submission form, so check it). This file records everything done so far, what is still open, and what is **not** proven. It is written to be read cold: someone who has seen nothing else should understand the state of the project from this file alone.

---

## 1. In one minute

**What it is.** Saakshi (साक्षी, "witness") is a voice agent for grain purchase centres in North India. The weighbridge operator speaks a sale in Hindi, Punjabi or English (often mixed). The agent reads it back to the seller in the numbers people actually say ("paanch sau"), the seller and the operator each confirm, rules run in code, and any exception (rate below the reference rate, moisture above the limit, weight that disagrees with the scale) waits for a supervisor. Every change goes into a hash-chained audit log. The official form remains the legal record; Saakshi is a record aid.

**Where it stands.**
- The whole system is built, tested (391 automated tests, browser checks) and **running on Google Cloud** (Cloud Run, Vertex AI, Firestore).
- It has had its **first live voice sessions** (1 Dec): the Gemini Live model connected, called the tools correctly, and two sales went through voice confirmation and supervisor approval.
- The three things the organisers asked us to prove are **not yet proven**. Tooling for them exists; the real measurements have not been run.

**What comes next.** Prove (a) numeric accuracy in loud Hindi and Punjabi noise, (b) live supervisor approvals inside Gemini Enterprise, (c) two-party confirmation speed. A deep-research pass on 2 Dec produced a ranked, hour-by-hour plan for the four days left (section 7 and `docs/IMPROVEMENT_PLAN_2026-12-02.md`).

---

## 2. Status at a glance

| Area | Status | Notes |
|---|---|---|
| Idea, submission deck, shortlisting | **Done** | Idea shortlisted; feedback received (section 3) |
| Deterministic sale engine, rules, audit chain | **Done, tested** | Decimal arithmetic, state machine, idempotent tools |
| Gemini Live voice path | **Built, ran live once** | First sessions 1 Dec; accuracy, latency and cost under the protocol **not measured** |
| Natural spoken-number read-back (hi / pa / en) | **Built, deployed** | Fixed after the first live test; **not yet heard by a person again**; wording **not yet checked by a native speaker** |
| Web app (voice, receipt, supervisor panel, trace, metrics) | **Done, deployed** | Access code and supervisor key; browser checks pass |
| Spend guards (session, idle, daily caps) | **Done, deployed** | Real limits, not just alerts |
| Persistence in Firestore + single-writer fencing | **Done, deployed, verified live** | Survives restarts; checked against the real service |
| Supervisor approval in the web panel | **Done** | Used on 1 Dec by the owner |
| Supervisor ADK agent for Gemini Enterprise | **Built, tests pass, NOT deployed, NOT registered** | Biggest open item for claim (b) |
| Evaluation harness and protocol | **Built, plumbing-tested** | **No real model runs yet** (dev or test split) |
| 90% numeric accuracy in loud noise | **Not proven** | Needs dev run, freeze, test run, real volunteers |
| Live supervisor approvals in Gemini Enterprise | **Not proven** | Plus trial, app, probe agent, registration, 10 + 2 trials |
| Two-party confirmation speed | **Instrumented, no human data** | Per-sale timing is logged; needs real sessions |
| Deep research and improvement plan | **Done (2 Dec)** | Report and six note files in `docs/` |
| Demo video, submission pack, build-log post | **Not started** | After the proofs |

---

## 3. What the organisers asked us to prove

The shortlisting feedback asked the prototype to show:

1. **At least 90% numeric accuracy in loud Punjabi and Hindi mandi noise.**
   - *Have:* a scenario generator, a noise mixer, a synthetic-speaker pipeline, a runner that measures first-pass and final accuracy, Wilson intervals, and a protocol with the bars declared in advance (`docs/EVAL_PROTOCOL.md`).
   - *Missing:* every real run. Also real volunteers (including speech raised in noise, the Lombard effect), a native-speaker check of the Punjabi number words, and a cluster-aware pass rule (the research found that a plain interval falsely clears 90% in 5 to 12% of runs with 10 speakers).
   - *Honest status:* **not demonstrated**. No source gives a published figure for this model on Hindi or Punjabi numbers in noise, so only our own test can carry the claim. The honest result may be "not demonstrated": with about 120 loud synthetic sales, a system that truly scores 95% would pass the bar only about 44% of the time.

2. **Live supervisor approvals in Gemini Enterprise.**
   - *Have:* an ADK agent (`supervisor_agent/`) with `list_pending_approvals`, `get_sale`, `approve_sale`, `deny_sale` (with ADK's `require_confirmation`) and `daily_summary`; a REST API on the server with a separate supervisor key; self-approval is refused by the server; a ten-trial protocol (`docs/EVAL_PROTOCOL.md`, section 8).
   - *Missing:* the Gemini Enterprise app, deploying the agent to Agent Runtime, registering it, and recording the trials. Two facts that decide the demo are in no document: whether Gemini Enterprise passes the supervisor's identity to the agent, and whether it shows ADK's approval prompt. The plan tests both on day 1 and builds approval as two typed steps in chat that code checks.
   - *Honest status:* **not demonstrated**.

3. **Two-party confirmation speed.**
   - *Have:* the engine logs read-back start, each confirmation, and the second confirmation for every sale (`Sale.metrics()`); the page footer shows median and p90; confirmation by voice or by tap is recorded.
   - *Missing:* human sessions. No published benchmark exists for two-party voice confirmation time, so the plan reports a measured spread (median, 90th percentile, maximum), voice and tap apart.
   - *Honest status:* **instrumented, no human data**.

---

## 4. What has been built

### 4.1 Idea, submission and research (before the build)
- Research on which problem statement to take, then the idea itself: a spoken, two-party confirmation of a grain sale at the moment it is made, with an instant rule check and an audit trail. The motivating case: a reported dispute where a slip showed Rs 2,130 per quintal against Rs 2,300 on the official form.
- The idea submission deck (13 pages), the form answers, and the build-and-evaluation plan were written and submitted; the idea was **shortlisted**.
- Build research with primary-source checks of the Live API and Gemini Enterprise: `docs/BUILD_RESEARCH.md`.

### 4.2 The sale engine (`saakshi/engine.py`, `models.py`, `rules.py`, `tools.py`, `audit.py`)
- **Exact arithmetic.** Amounts and all rule checks use `Decimal`, outside the model. The model never calculates anything.
- **State machine.** `DRAFT`, `AWAITING_CONFIRMATION`, `PENDING_APPROVAL`, `COMMITTED`, `DENIED`, `CANCELLED`, `UNDONE`.
- **Two-party gate.** A sale commits only when the seller **and** the operator confirmed the **current version**. A correction voids earlier confirmations; a late "yes" to an old read-back is refused. There is **no commit tool**: commit happens inside the engine on the second confirmation.
- **Rules in code.** Below the reference rate (with the rupee impact on that sale), moisture above the limit, weight against the scale reading. Exceptions need a supervisor; the operator who took the sale cannot approve it.
- **Plausibility ("clarify") flags.** A value that looks like a mishearing (a dropped digit, moisture 0.75%) blocks the read-back and forces a re-check.
- **Idempotent tools.** `propose_receipt`, `correct_receipt`, `record_confirmation`, `cancel_receipt`, `undo_receipt`, `get_receipt_status`. A barge-in that cancels a tool call cannot create duplicates or a false "done".
- **60-second undo.** Every change is a hash-chained audit entry (tamper-evident; verified on request).
- **Three protocols from one engine** so the evaluation changes only the verification step: `closed_loop` (read-back and two-party confirmation), `open_loop` (single-pass), `open_loop_extra_turn` (a control).

### 4.3 The voice path (`saakshi/live_bridge.py`, `prompts.py`, `readback.py`, `numwords.py`)
- **Live bridge** to Gemini Live (`gemini-3.8-live` on Vertex AI). A three-level config ladder steps down to fewer optional fields if the server rejects one. After a cancelled tool call the bridge re-sends the authoritative state. The greeting failure is non-fatal. It records turn latencies, turn counts and a cost estimate per session.
- **Prompts** keep the model to its role: pass numbers as heard, never calculate, speak only what tools return, never claim "saved" unless the latest tool result says so, and never fill a field it has not heard.
- **Natural spoken-number read-back** (changed on 1 Dec after the first live test, see section 5). The read-back is a ready-made script in Hindi (Devanagari), Punjabi (Gurmukhi) and English, built by code from word tables. Example for the standard sale: "बावन क्विंटल चालीस किलो … दो हज़ार पाँच सौ पचासी रुपये प्रति क्विंटल". The model speaks the script word for word, so it cannot form a number word itself or change a figure. Digit-by-digit is read only when someone asks ("ek ek karke"). `SAAKSHI_READBACK_STYLE=digits` restores the first design. Print samples with `python -m saakshi.readback`.

### 4.4 Server and web app (`saakshi/server.py`, `web/`)
- **FastAPI server.** `/ws` (voice audio and events), `/ws/events` (live state and trace), a REST API, and a scripted demo mode with a stand-in model (no key needed).
- **Access control.** An access code protects the voice endpoint (which spends credits) and the sale data. A separate supervisor key protects approvals. WebSocket auth is sent as the **first message**, never in the URL (URLs are written to access logs). The server refuses to listen publicly without an access code.
- **Spend guards.** Maximum session length 15 min, idle limit 90 s in the code (the live revision `saakshi-00008-52g` still runs the old 5 min until it is redeployed), daily cap 120 min, counted per UTC day and kept across restarts. A hidden browser tab lets go of its connection (an open WebSocket makes Cloud Run bill the instance as always-on).
- **Browser client** (vanilla JavaScript, no build step). Voice session, receipt panel with the reference-rate line and rupee gap, read-back box (figures plus the Hindi and Punjabi scripts), tap-to-confirm fallback, supervisor panel (with help text for the key), workflow trace, metrics footer (confirmation time, turn latency, turns, cost estimate, audit chain, where records are kept), scripted demos.
- **Browser checks** (Playwright): 38 checks on the main page and 15 on the locked page, including the access banner, wrong and right codes, the supervisor-key flow, and no horizontal scroll at 390 px.

### 4.5 Persistence and integrity (`saakshi/store.py`)
- **Firestore** keeps sales, the audit chain, each voice session's measurements, and the daily voice-use counter. Writes are queued and written in the background so tool calls never wait.
- **Whole operations are stored together** (the audit entries an operation wrote plus the state of the sale it changed), so what is stored never disagrees with itself.
- **Restore on start.** The audit chain is verified before anything is loaded. A chain that fails verification is never loaded or extended (it is set aside and a new namespace starts). Committed receipts are checked against their audit entry. A sale left open by the previous process is cancelled on the record (`sale_cancelled`, actor `system`).
- **Single writer.** Cloud Run can run two instances side by side (it did, for 17 minutes, on 1 Dec). Each instance claims a lease document, and every batch it writes is conditional on that lease, so Firestore itself refuses the older instance's writes. The refused instance marks itself replaced, stops taking changes, shows "replaced: reload", and exits (with `SAAKSHI_EXIT_WHEN_REPLACED=1`). Tested with a fake client and against the real Firestore.

### 4.6 Supervisor path
- **Web panel**: approve or deny with a note, using the supervisor key.
- **ADK agent** (`supervisor_agent/agent.py`, model default `gemini-3.8-flash`): identity taken from `tool_context.user_id`, calls the server's REST API with the supervisor key. Loads with ADK's own loader and passes its tests. **Not deployed to Agent Runtime and not registered in Gemini Enterprise.**

### 4.7 Evaluation harness (`eval/`) and protocol (`docs/EVAL_PROTOCOL.md`)
- **Scenarios** (seeded): Hindi, Punjabi and Hinglish; rates and weights from realistic ranges; 70% clean, 10% each below-rate, over-moisture and scale-mismatch; 15% with a mid-sentence self-correction; rates spoken as natural numbers, in the "hundreds" style, or digit by digit. A unit test checks that the engine flags exactly the seeded violations.
- **Audio**: Gemini TTS voices for the speakers; procedural noise (quiet, market 10 dB, market 5 dB, TV 5 dB) mixed at a stated SNR on speech-active frames.
- **Runner**: real-time audio injection, a simulated seller that answers from the engine's state (with an optional miss rate), paired runs of the same audio under each protocol, a cost cap (`--max-usd`), resumable batches, a stand-in model with virtual time for plumbing tests.
- **Analysis**: Wilson intervals, exact McNemar test, paired bootstrap; verdicts PASS / INCONCLUSIVE / BELOW. Hypotheses declared before any result: **H1** closed loop reduces wrong committed records by at least 10 points against open loop; **H2** numeric accuracy per sale (all three numbers right) in three populations: quiet at least 95%, noisy at least 90%, loud at least 90%; **H3** median turn latency at most 2.0 s and cost per receipt at most Rs 9; **H4** every seeded violation escalated, at most 10% false escalations.
- **Read-back number fidelity** (replaced the earlier digit-only score): of the figures the record holds, the share the agent actually said, as numerals, number words or digits.
- **Status**: tested end to end against the stand-in model. **No dev or test run against the real model has been made.**

### 4.8 Google Cloud deployment (project `saakshi-920782`)
- **Cloud Run service `saakshi`**, region `us-central1`, one instance (min = max = 1), 1 CPU, 512 MiB, 60-minute request timeout, running as a dedicated service account. Live URL: https://saakshi-731134638234.us-central1.run.app (the page asks for the access code). Current revision: `saakshi-00008-52g`.
- **Vertex AI** for the model (no API key stored anywhere). **Firestore** (`(default)` database, `us-central1`). **Secret Manager** holds `saakshi-access-code` and `saakshi-supervisor-key` (read them in the console: Security, Secret Manager, the secret, Versions, View secret value; **never commit them**).
- **Billing**: linked, with a budget alert of Rs 5,000 (an alert only; the actual caps are the app's own spend guards).
- **Settings**: `SAAKSHI_BACKEND=vertex`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=us-central1`, `SAAKSHI_STORE=firestore`, `SAAKSHI_EXIT_WHEN_REPLACED=1`; the two secrets are mounted from Secret Manager.
- **Revisions on 1 Dec**: 1 to 4 deployed the first working version (in memory); 5 added Firestore and the spend guards; 6 added fencing, kept session records, supervisor-key help; 7 added session logging and fixed the zero-placeholder tool schema; 8 added the natural spoken-number read-back. Recipe: `docs/RUNBOOK.md`.

---

## 5. The first live test (1 December): what it showed and what we changed

Evidence read from Cloud Monitoring and the stored audit trail (not from memory):

- **Six** Gemini Live sessions reached `gemini-3.8-live`; four ended with HTTP 200 and two with 499 (the browser closed them). Four measured sessions lasted 24, 91, 110 and 110 seconds.
- Vertex counted **294,028 input tokens and 9,671 output tokens** in total. Input is far more than the audio alone, because the whole context is counted again every turn (Google's docs confirm this). That is roughly **US$1** if every input token were billed at the audio price.
- **Two sales were taken by voice** and went through two-party confirmation and supervisor approval: SK-0001 (Rs 4,125, both parties confirmed by voice) and SK-0002 (Rs 82,582.50, seller by voice, operator by tap). Both were approved by a supervisor in the web panel.

| Finding | What we did |
|---|---|
| The tool schema listed moisture and rate as *required*, so the model filled values it had not heard with `0` | Removed the required list; field text says "never 0 as a placeholder"; the prompt says the same; the engine reports exactly what is missing |
| The digit-by-digit read-back sounded unnatural ("paanch shunya shunya" for 500) | Rebuilt the read-back as natural spoken numbers from tables, per language, spoken verbatim; digits only on request; prompt rule that numbers are always said the natural way |
| Approve clicks failed with 401 (no supervisor key) | The panel now explains where the key is and remembers it for the tab |
| The model correctly refused/blocked a "yes" while a value still needed re-checking | Kept; this is the clarify-flag safety net working |
| Cloud Run ran two instances of the service side by side | Single-writer fencing (section 4.5) |
| In-memory state was lost on every redeploy or restart | Firestore persistence (section 4.5) |
| No log lines showed what a voice session did | Start and end lines with config level, turns, latencies, cost estimate |

---

## 6. Quality checks

- **391 automated tests pass** (engine, rules, statistics cross-checked against scipy and statsmodels, Live bridge against a fake session built from the SDK's own types, runner with virtual time, server REST and WebSockets, store with a fake Firestore, read-back, number words, supervisor agent).
- **Browser checks pass** (38 + 15), see 4.4.
- **Against the real service** (read-only or in throwaway namespaces, cleaned afterwards): Firestore write, restore and chain verification; single-writer fencing (8 of 8 checks); the live service restored the owner's two voice sales across revisions with the chain intact; health, config, spend-guard values, access control, scripted demos, impact and reference lines.
- **What none of this proves**: how the live model *speaks* the new read-back, speech accuracy in noise, real latency, real cost per receipt, Gemini Enterprise behaviour. The sandbox used to build this cannot open WebSockets, so live voice can only be tested by a person with a microphone.

---

## 7. Deep research on 2 December: the improvement plan

Six research strands were run and synthesised into one ranked plan: `docs/IMPROVEMENT_PLAN_2026-12-02.md` (the report) and `docs/research_notes/` (the six note files with sources). Every recommendation is labelled official, paper, community or inference. The hours are the researchers' estimates and were **not** tested against the code.

**Headline decisions**
1. Stop adding features; spend the roughly 36 working hours left proving the three claims.
2. **Start Gemini Enterprise today.** Test identity and the approval prompt before building. Build approval as two typed steps in chat that code checks; keep ADK's prompt only as an extra.
3. Claim accuracy **per sale** (all three numbers right); show first-pass and final side by side; fix the pass rule before the test run; allow for speaker clusters. Say "bar not demonstrated" if the interval does not clear it.
4. Keep the natural-number read-back.
5. Fix three Vertex risks before freezing the code: no mid-session `send_client_content`, pin the SDK, make the config fallback honest.
6. Real people in real noise are the validity check; synthetic voices are for scale.
7. Build no second live recogniser (test one offline if time allows). No diarization, no digit-by-digit default, no real SMS in these days.
8. Call the receipt a "witness record"; label every rule "illustrative" with source and date.

**The ten ranked moves (36 hours)**

| # | Move | Hours | Claim |
|---|---|---|---|
| 1 | Start Gemini Enterprise and probe it (trial, global app, probe agent, ask the organisers) | 4.0 | b |
| 2 | Fix the accuracy rule before the test run (dated deviation, cluster-aware interval, first-pass vs final, curve) | 3.5 | a |
| 3 | Match the Live session to Google's guidance (pin SDK, logging, honest ladder, remove mid-session text, cost caps) | 5.0 | a, c |
| 4 | Native Hindi and Punjabi speakers check the number words and scripts; round-trip tests | 1.5 | a |
| 5 | Typed two-step approval with identity checks, allowed-supervisor list, self-approval check, refusal test | 7.0 | b |
| 6 | Dev split, read every failure, apply decision rules, freeze | 2.0 | a |
| 7 | Live sessions with real people and loudspeaker noise (three pairs, 12 sales each) | 4.5 | a, c |
| 8 | Record the supervisor trials in Gemini Enterprise: 10 approvals and 2 refusals | 2.5 | b |
| 9 | Show confirmation speed as a spread (median, p90, maximum; voice and tap apart) | 2.0 | c |
| 10 | Run the frozen test split once, analyse, write each claim with its limits, pack the submission | 4.0 | all |

Day plan: probes on Wednesday 2 Dec, build and dev run Thursday to Friday, tests and recordings Saturday, packing Sunday 6 Dec, with a cut line if time runs short (skip the open-loop arm, record 5 approvals instead of 10, use two volunteer pairs). Details: the report.

---

## 8. Pending work

### A. Must do to support the three claims (see the ten moves above)
- [ ] Gemini Enterprise: billing alert, APIs, 30-day Plus trial, global app, probe agent (who is the user? does the approval prompt show? can it call our server and the model?).
- [ ] Deploy the supervisor agent to Agent Runtime (update in place with `--agent_engine_id`), register it, and build the typed two-step approval with a server-side single-use challenge.
- [ ] Record 10 approval trials and 2 refusal trials (operator self-approval refused; an instruction hidden in a seller name ignored).
- [ ] Dev run (about 24 scenarios, closed and open loop), read the failures, apply the decision rules, **freeze** (tag the code), then run the **test split once**.
- [ ] Real-people sessions with loudspeaker noise; measure accuracy and confirmation time together.
- [ ] Native-speaker check of the Hindi and Punjabi number words and read-back wording (an independent library disagreed with our Punjabi table on 34 of 100 words: a list to check, not proof of errors).
- [ ] Add a dated deviation to `docs/EVAL_PROTOCOL.md` and update `eval/analyze.py` for the cluster-aware interval, failures-allowed table, first-pass verdict and accuracy-versus-noise curve **before** the test run.

### B. Live-session fixes the research found
- [ ] **Pin the SDK**: `requirements-server.txt` asks for `google-genai>=2.34` (unpinned) while tests use 2.34.0, so the deployed image may run a newer SDK than the one tested (an inference to verify).
- [ ] Make the config ladder honest: never silently drop settings (for example tool behaviour), refuse to run the test split above level 0, and test `pa` against `pa-IN`.
- [ ] Stop mid-session `send_client_content` on Vertex (the greeting and state notes); Google's Vertex guidance restricts it and a confirmed bug pollutes transcripts.
- [~] Cost caps: **in the code, not deployed.** Idle limit is now 90 s (was 300 s). Compression (`SAAKSHI_COMPRESSION=1`, trigger 6,000 / target 3,000 tokens) and one Live session per sale (`SAAKSHI_END_AFTER_SALE_S`) are built and off by default until they have been tried live.

### C. Rules and data corrections
- [ ] Moisture is not a single limit. A Food Corporation of India letter for RMS 2024-25 (opened by the researchers) says 12% base, 12 to 14% accepted at a discount, above 14% rejected; no 2026 change to moisture was found. `saakshi/config.py` treats 12% as one limit.
- [ ] Add paddy (MSP for 2026-27: common Rs 2,441, Grade A Rs 2,461; moisture 17% is news-supported, not read in an official letter) and a dated rules table with sources.
- [ ] Wheat MSP confirmed from news reports of the Cabinet decisions (the PIB pages could not be opened): Rs 2,585 (RMS 2026-27) and Rs 2,610 (RMS 2027-28). The config is wheat-only and labelled 2026-27; the latest procurement season before the demo was paddy.

### D. Trust and compliance (lower priority, from the research)
- [ ] Consent and AI-disclosure screen in English, Hindi and Punjabi (no audio is stored; an in-memory transcript list exists).
- [ ] Public receipt-verification page with QR and hash proof, labelled "not the J-form"; mock SMS marked "not sent".
- [ ] Confirmation-speed view (p50, p90, maximum) with a typed-entry baseline.

### E. Packaging
- [ ] Demo video (outline in `docs/RUNBOOK.md`), submission pack, LinkedIn build log tagged `#BuildwithGemini`.
- [ ] Rotate the supervisor key before the demo, set `min_instances` only while recording, budget alert on, reminder to end the Gemini Enterprise trial before it bills.

### F. Deliberately not built now (and why)
Second live recogniser (no evidence it helps numbers; false alarms could outnumber catches), push-to-talk (only if the dev run shows false interruptions), speaker diarization (documented as unsupported for this model; weak for attributing a "yes"), real SMS or WhatsApp (needs DLT registration, 1 to 3 weeks), seller-phone confirmation (conflicts with "no smartphone for the farmer"), Workflow Builder approvals, A2A on Cloud Run (contingency only), self-hosted Indic ASR or Bhashini (proof-of-concept access only).

---

## 9. Known gaps, risks and things not verified

- **Live behaviour of the new read-back**: whether the model speaks the right language's script word for word, and whether it avoids turning words back into digits, is untested until someone speaks to it.
- **Gemini Enterprise specifics** (identity field, approval prompt rendering, trial quota, credit coverage): documented ambiguously; only a real session settles them.
- **Number words are unaudited**: the same tables write the test script, the read-back and the scorer, so one wrong entry could hide itself. Needs a native-speaker audit and an independent parser.
- **Numeric accuracy in noise**: no published figure; mandi noise level unmeasured (the nearest data point is a roadside average of 72.9 dB(A) at a Delhi mandi); Lombard-effect direction for this model unknown.
- **Cost per receipt**: about US$0.17 per two-minute session (upper bound) suggests the Rs 9 bar needs short, one-sale sessions with context compression. Check the real bill in Billing.
- **Credits**: not confirmed whether the hackathon credit covers Gemini Enterprise; free-trial subscriptions are not eligible for prepaid credits (Google release note, 5 Nov 2026).
- **Reference rates** come from news reports and are labelled illustrative and unverified; the official form is the legal record.
- **Sandbox limits**: this environment cannot open WebSockets, so all live voice testing needs a person.
- **Usage limits**: the account's 5-hour usage limit was hit twice on 2 Dec during research; plan heavy work around it.

## 10. Questions for the organisers (Hack2skill) and decisions for the owner

- Does the hackathon credit cover Gemini Enterprise (seats, Agent Runtime)? Is a trial acceptable?
- If registration in Gemini Enterprise is blocked, is a clearly labelled ADK Web demo of the same approvals acceptable?
- What is the exact prototype deadline and submission format (video length, repository link, write-up)?
- The submitted deck says numbers are read back "digit by digit"; the build now reads natural numbers and gives digits on request. The deck also says the client is a React app (the build is vanilla JavaScript), mentions Model Armor and optional LiveKit or Pipecat (not built), and an ADK agent on Agent Runtime registered in Gemini Enterprise (not yet). **Decide how to describe these in the final write-up.**
- **Repository:** https://github.com/rohilkohli/Saakshi- (public). It contains no secrets: the access code and supervisor key live only in Secret Manager. The live service URL and the Google Cloud project id do appear in the docs; the service itself needs the access code.

---

## 11. Timeline

- **26 to 27 Nov 2026**: hands-on session with the organisers' side, notes folded into the plan; problem-statement selection research (kept outside this repository).
- **By 30 Nov**: idea submission deck and form answers written; idea shortlisted; feedback received.
- **30 Nov to 1 Dec**: the whole prototype built offline (engine, bridge, server, client, evaluation harness, supervisor agent, docs) with tests.
- **1 Dec**: Google Cloud login, new project, billing and budget alert, first Cloud Run deployment on Vertex AI; WebSocket access redesign (code in the first message, not the URL); claims audit against the deck; H2 aligned to the deck's three populations; spend guards; Firestore persistence; single-writer fencing; first live voice sessions; zero-placeholder fix; natural spoken-number read-back (revision 8).
- **2 Dec**: deep research (six strands) and the improvement plan; this status file; the project pushed to GitHub.

---

## 12. How to run, test and deploy

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # soundfile needs libsndfile: apt install libsndfile1
pytest -q                                    # about a minute, offline
SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 python -m saakshi.server    # http://127.0.0.1:8080, no key needed
python -m saakshi.readback                   # print sample read-backs in the three languages
```

With a Gemini key: `GEMINI_API_KEY=... python -m saakshi.server`, or on Vertex: `SAAKSHI_BACKEND=vertex GOOGLE_CLOUD_PROJECT=... python -m saakshi.server`. Deploy recipe, secrets, Firestore, fencing, costs and troubleshooting: `docs/RUNBOOK.md`. First-day checks that need a real key or console: `docs/DAY1_CHECKLIST.md` (it now starts with what the first live sessions already showed). Evaluation commands and the declared protocol: `docs/EVAL_PROTOCOL.md`.

**Running locally against the same Google project takes over the real service's record.** Set `SAAKSHI_STORE_NAMESPACE=dev-yourname` for local runs.

## 13. Repository map

| Path | What |
|---|---|
| `saakshi/` | engine, models, rules, tools, prompts, read-back, number words, audit, store, Live bridge, server, stand-in model, costs, config |
| `web/` | browser client (vanilla JavaScript, no build step) |
| `eval/` | scenario generator, noise mixer, TTS synthesiser, runner, analysis, simulator, number-fidelity scorer |
| `supervisor_agent/` | Google ADK agent for Gemini Enterprise (`README.md` inside) |
| `tests/` | pytest suite (391 tests) and `tests/ui/` Playwright browser checks |
| `docs/` | `RUNBOOK.md`, `EVAL_PROTOCOL.md`, `DAY1_CHECKLIST.md`, `BUILD_RESEARCH.md`, `IMPROVEMENT_PLAN_2026-12-02.md`, `research_notes/` |
| `Dockerfile`, `requirements*.txt`, `.gcloudignore`, `NOTICE`, `third_party/` | deployment and attribution |

Size: about 4,300 lines of server code, 2,300 of evaluation code, 4,200 of tests, 700 of browser code.

## 14. Attribution and licence note

Portions of the browser audio code are adapted from Google's Apache-2.0 `plain-js-python-sdk-demo-app` (see `NOTICE` and `third_party/`). Choose a licence for the rest before publishing. This is a prototype for synthetic data; it is **not** a legal record and must not be used on real transactions.
