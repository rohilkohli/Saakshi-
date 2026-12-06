# Saakshi: project status

**As of 5 December 2026, about 19:30 IST (the post-test v2 evaluation finished at 18:36 IST; the single test run of 4 Dec finished at 13:09 IST).** The prototype form closes on **Sunday 6 December 2026, 11:59 PM IST** (the plan is to submit by 6 PM). This file records everything done so far, what is still open, and what is **not** proven. It is written to be read cold: someone who has seen nothing else should understand the state of the project from this file alone. Sections 1 to 4, 6, 7b and 8 to 13 were brought up to date on 4 December, after the dev passes, the freeze and the deploy of the frozen build. Sections 5, 7 and 7a are dated records and were not rewritten. On 5 December sections 1, 2, 6, 7c (new), 8, 9, 11 and 13 were brought up to date after the post-test v2 stage.

---

## 1. In one minute

**What it is.** Saakshi (साक्षी, "witness") is a voice agent for grain purchase centres in North India. The weighbridge operator speaks a sale in Hindi, Punjabi or English (often mixed). The agent reads it back to the seller in the numbers people actually say ("paanch sau"), the seller and the operator each confirm, rules run in code, and any exception (rate below the reference rate, moisture above the limit, weight that disagrees with the scale) waits for a supervisor. Every change goes into a hash-chained audit log. The official form remains the legal record; Saakshi is a record aid.

**Where it stands (5 Dec).**
- The whole system is built and tested: 668 automated tests in the development environment, 640 on the SDK version the server image installs, 81 browser checks. The code was **frozen** on 4 Dec at commit `724a254` for the single test run (`docs/FREEZE.md`); one declared change followed it on 5 Dec (the re-ask and the tap notice, section 7c), evaluated build `ed3a06f`. The server **runs on Google Cloud** (Cloud Run, Vertex AI, Firestore) as revision `saakshi-00012-lxl`, built from `main` with that change; revision `saakshi-00011-5g8` (the frozen build) is the rollback. It carries everything in section 4, including the pages merged on 3 Dec (public receipt page, facts page, confirmation-speed view). The supervisor agent for Gemini Enterprise is **deployed to Agent Runtime and registered** in a Gemini Enterprise app (3 Dec, state ENABLED) with its diagnostic switched on; **nobody has run it inside the app yet**.
- It has had live voice sessions (1 Dec by the owner; 4 Dec recorded for the demo video), **seven synthetic dev passes** (section 7b), the **single test run** (540 runs, 4 Dec 11:12 to 13:09 IST, on the frozen build; results in section 7b and `docs/TEST_RESULTS.md`) and a **post-test v2 evaluation** (180 runs on new scenarios, 5 Dec 17:52 to 18:36 IST; section 7c and `docs/TEST_RESULTS.md`, Post-test v2).
- The three things the organisers asked us to prove are **not yet demonstrated**. (a) Accuracy in noise: **not demonstrated**. In the single test run quiet speech gave 30 of 30 sales recorded with all three numbers right (too few runs to call the 95% quiet bar met: INCONCLUSIVE), but the loud conditions (market 5 dB, TV 5 dB) gave 15 of 120 (12.5%, interval 6.9% to 21.5%) against the 90% bar: BELOW. Most failures were conversations that did not finish (a short "yes" drew no reply; TV-like babble was often not registered), not wrong numbers. After a declared change (ask again when nobody answers; a person can tap confirm), measured once on new scenarios on 5 Dec, the loud pool gave 74 of 119 (62.2%, interval 51.2% to 72.1%): still BELOW. Market noise at 5 dB reached 54 of 60 (90.0%; 15 of those needed a tap), TV-like babble 20 of 59 (33.9%; 19 of the 20 needed a tap; in 24 runs the statement was never understood). Synthetic voices, and the Hindi and Punjabi number words are unchecked, so the evidence label for accuracy is NOT REPORTABLE (`docs/TEST_RESULTS.md`). (b) Supervisor approvals inside Gemini Enterprise: **partly shown**. On 6 Dec a team member acting as supervisor typed one approval and one denial in the web app; the audit chain records their own account, the source `gemini_enterprise` and the typed confirmation. That is two of the ten planned trials; the other eight and the two refusal trials were not run (`docs/TEST_RESULTS.md`, last section). (c) Confirmation speed with real people: not timed.

**What comes next.** The deck, the demo video's last two cards, the three posts and the Prototype Brief were brought to the 5 Dec numbers on 5 Dec (every loud-noise figure is printed with both dates, 15 of 120 and 74 of 119, and says the 90% bar is not met); the owner runs the Gemini Enterprise check and the approval trials (section 8), sends the native-speaker sheets, publishes the posts and submits the form; a pre-submission audit runs before the form is sent. The optional sensitivity runs (seller overlooks errors 20% and 40% of the time) were stopped partway by a session restart and are not reported. The older plan from 2 Dec is in section 7 and `docs/IMPROVEMENT_PLAN_2026-12-02.md`.

---

## 2. Status at a glance

| Area | Status | Notes |
|---|---|---|
| Idea, submission deck, shortlisting | **Done** | Idea shortlisted; feedback received (section 3) |
| Deterministic sale engine, rules, audit chain | **Done, tested** | Decimal arithmetic, state machine, idempotent tools. Moisture bands and a paddy rule added 3 Dec; the three rates and the paddy moisture limit were checked against official documents on 3 Dec, the wheat moisture rule is not verified for 2026-27 |
| Gemini Live voice path | **Built, tested live; accuracy measured on synthetic voices only** | The single test run (4 Dec, section 7b, `docs/TEST_RESULTS.md`): quiet 30 of 30 recorded right (INCONCLUSIVE against the 95% bar: too few runs); loud noise far below the 90% bar; the closed loop recorded a wrong number in 1 of 180 runs (20 of 179 without a read-back); latency and cost met their bars (median turn 1.77 s, Rs 1.99 per receipt, upper estimate). Post-test v2 (5 Dec, section 7c): the agent asks again after 8 s of silence (twice at most), a person can tap confirm; loud pool 74 of 119 right (62.2%), still below the bar; 3 of 180 runs with a wrong number; Rs 4.00 per receipt |
| Natural spoken-number read-back (hi / pa / en) | **Built, deployed, heard in dev runs** | After the 4 Dec prompt change 14 of 19 read-backs were in the language spoken (script's rough check); **wording not yet checked by a native speaker** |
| Native-speaker check of the Hindi and Punjabi words | **Tooling done, nobody has checked** | Review sheet, loader and status gate (3 Dec); needs a Hindi and a Punjabi speaker |
| Web app (voice, receipt, supervisor panel, trace, metrics) | **Done; 3 Dec version deployed** | Access code and supervisor key; browser checks pass. Consent and voice-AI notice added 3 Dec (deployed) |
| Spend guards (session, idle, daily caps) | **Done, deployed** | Real limits, not just alerts. Idle limit 90 s (live since 3 Dec); optional compression and optional end-after-sale are in the code and off |
| Persistence in Firestore + single-writer fencing | **Done, deployed, verified live** | Survives restarts; checked against the real service |
| Supervisor approval in the web panel | **Done** | Used on 1 Dec by the owner |
| Supervisor ADK agent for Gemini Enterprise | **Deployed to Agent Runtime and registered (3 Dec, ENABLED); never run inside the app** | Called through the Agent Runtime API it called `list_pending_approvals` on the live server (nothing was pending) and chose the right tool; the platform's own confirmation box and the identity it passes are still to be seen by the owner (section 8). Biggest open item for claim (b) |
| Evaluation harness and protocol | **Built; dev passes done; single test run done; post-test v2 evaluation done** | `docs/TEST_RESULTS.md`, `docs/test_run/` (the single run) and `docs/test_run_v2/` (the 5 Dec evaluation), `docs/DEV_RESULTS.md` (seven passes, rules written before they ran), `docs/FREEZE.md` (the freeze), `docs/EVAL_PROTOCOL.md` (bars and deviations), `docs/EVIDENCE.md` (labels) |
| 90% numeric accuracy in loud noise | **Not demonstrated (BELOW the bar, in both measurements)** | Single test run (4 Dec): 15 of 120 loud runs (12.5%, interval 6.9% to 21.5%) ended as a record with all three numbers right; market 10 dB 17 of 30, market 5 dB 15 of 60, TV 5 dB 0 of 60, quiet 30 of 30 (INCONCLUSIVE against the 95% quiet bar). Post-test v2 on new scenarios (5 Dec): 74 of 119 (62.2%, interval 51.2% to 72.1%); market 10 dB 29 of 30, market 5 dB 54 of 60 (90.0%), TV 5 dB 20 of 59 (33.9%), quiet 30 of 30; 34 of the 74 right loud records needed a tap. The evidence label for accuracy is NOT REPORTABLE until a native speaker has checked the Hindi and Punjabi number words |
| Live supervisor approvals in Gemini Enterprise | **Partly shown (2 of 10 planned trials)** | 6 Dec: one approval and one denial typed in the web app by a team member acting as supervisor, both in the audit chain with their own account and the source `gemini_enterprise`; eight positive trials and the two refusal trials not run (section 8; `docs/TEST_RESULTS.md`) |
| Two-party confirmation speed | **Not measured with people** | Per-sale timing is logged and the spread view is deployed (section 4.10); the evaluation reports the system's turn latency on synthetic voices only (simulated speakers: median 29.3 s from read-back to second confirmation, 90th percentile 34.9 s, which includes simulated reaction delays; label NO RESULT YET); nobody has been timed |
| Deep research and improvement plan | **Done (2 Dec)** | Report and six note files in `docs/` |
| Software fixes from the plan | **Done (3 Dec); the server changes are deployed** | Section 7a |
| Prompts for coding agents | **Done (3 Dec); nine of the 14 tasks are built and merged** | `docs/CODING_AGENT_PROMPTS.md`, section 4.10 |
| Prompts for the owner-side work (cloud set-up, evidence runs, reviews, submission pack) | **Done (3 Dec)** | `docs/OWNER_SIDE_PROMPTS.md` |
| Tools and pages merged on 3 Dec (receipt page, facts page, speed view, volunteer kit, trial recorder, evidence formatter, deploy kit) | **Merged, tested offline, deployed with the frozen build** | The pages are live; the volunteer kit, the trial recorder and the deploy kit have not been used with people or on the platform |
| Demo video, deck, submission pack, posts | **Drafts exist; being updated to the 5 Dec numbers** | Video (scripted and live segments recorded from the deployed frozen build), deck, three posts and form text are in `results/` (not in the repository); they carry both measurements, 4 Dec and 5 Dec |

---

## 3. What the organisers asked us to prove

The shortlisting feedback asked the prototype to show:

1. **At least 90% numeric accuracy in loud Punjabi and Hindi mandi noise.**
   - *Have:* a scenario generator, a noise mixer, a synthetic-speaker pipeline, a runner that measures first-pass and final accuracy (and refuses a test run at a reduced Live config), and a protocol with the bars declared in advance (`docs/EVAL_PROTOCOL.md`). Since 3 Dec the pass rule allows for speakers: the verdict uses an interval on N divided by a design effect (never below 1.5, estimated from the operator voices), because a plain interval falsely clears 90% in 5 to 12% of runs with 10 speakers. The first-pass result gets its own verdict, and every report has a failures-allowed table and an accuracy-against-noise curve. All declared as dated deviations before any real result.
   - *Missing:* a real-people check. The dev passes (4 Dec, synthetic voices) and the single test run are the evidence we have; real volunteers (including speech raised in noise, the Lombard effect) and a native-speaker check of the Hindi and Punjabi number words (the review sheet and its loader exist in `docs/native_review/`; nobody has used them) are not done.
   - *Honest status:* **not demonstrated**. No source gives a published figure for this model on Hindi or Punjabi numbers in noise, so only our own test can carry the claim. The honest result may be "not demonstrated": with about 120 loud synthetic sales, a system that truly scores 95% would pass the bar only about 44% of the time.

2. **Live supervisor approvals in Gemini Enterprise.**
   - *Have:* an ADK agent (`supervisor_agent/`) whose approvals take two typed steps that code checks (built 3 Dec). `request_approval` or `request_denial` decides nothing and returns a one-time phrase from the server (for example `APPROVE SK-0007 4821`); `confirm_decision` applies the decision only if the supervisor's own next message holds that phrase (same supervisor, same sale version, within two minutes, once). The agent has no parameter for the phrase, so text inside a sale cannot approve it. Also `list_pending_approvals`, `get_sale`, `daily_summary`, a diagnostic tool for the live probe (`SAAKSHI_PROBE=1`), and the older one-step tools with ADK's `require_confirmation` as `SAAKSHI_CONFIRM_MODE=platform`. A REST API on the server with a separate supervisor key; self-approval refused by the server; a ten-trial protocol (`docs/EVAL_PROTOCOL.md`, section 8). Tested offline only.
   - *Missing:* the platform behaviour. The app and the registered agent exist (3 Dec). Two facts that decide the demo are in no document and are **still unknown**: whether Gemini Enterprise passes the supervisor's identity to the agent, and whether the agent's `user_content` holds only the supervisor's latest message (the typed check is safe only if it does). The owner's probe answers both (section 8); platform mode is the fallback. Then the trials (ten approvals and two refusals) have to be recorded.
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
- **Dated rule rows** (3 Dec; `RULE_ROWS` in `saakshi/config.py`, explained in `docs/RULES.md`): wheat RMS 2026-27 Rs 2,585, wheat RMS 2027-28 Rs 2,610 (from 1 Apr 2027, picked with `SAAKSHI_RULES_DATE`), paddy KMS 2026-27 common grade Rs 2,441. Moisture is a band: for wheat, up to 12% full rate, over 12 to 14% a value cut (1% up to 13% and 2% up to 14%, read in the DFPD quality-control handbook for RMS 2024-25), over 14% rejected; paddy limit 17%, read in the DFPD letter of 17 Aug 2026, which lists no cut table. Anything over the moisture limit still goes to a supervisor, and the flag shows the band and the rupee cut. **The three rates and the paddy moisture limit are marked verified (read in official documents on 3 Dec, see `docs/research_notes/rules_verification_2026-12-03.md`); the wheat moisture rule is not verified for 2026-27, and the season start dates are assumptions.** Paddy Grade A (Rs 2,461) is not modelled.

### 4.3 The voice path (`saakshi/live_bridge.py`, `prompts.py`, `readback.py`, `numwords.py`)
- **Live bridge** to Gemini Live (`gemini-3.8-live` on Vertex AI). A three-level config ladder steps down to fewer optional fields if the server rejects one; since 3 Dec it says what was left out (warning log, setup event, session summary) and records the SDK version, and the evaluation runner refuses a test-split run that connected at a reduced level. After a cancelled tool call the bridge re-sends the authoritative state. The greeting failure is non-fatal. It records turn latencies, turn counts and a cost estimate per session. `SAAKSHI_MIDSESSION_TEXT` (`client_content`, the default and the old behaviour; `realtime_text`; `off`) controls the greeting and state notes that Google's Vertex guidance limits to starting history; the default stays until a live check (`docs/DAY1_CHECKLIST.md`, 3b) shows which setting leaves fewer polluted transcripts. The server image pins `google-genai==3.6.1` and the other server packages exactly (`requirements-server.txt`), and `scripts/test_deployed_sdk.sh` runs the suite on those versions.
- **Prompts** keep the model to its role: pass numbers as heard, never calculate, speak only what tools return, never claim "saved" unless the latest tool result says so, and never fill a field it has not heard.
- **Natural spoken-number read-back** (changed on 1 Dec after the first live test, see section 5). The read-back is a ready-made script in Hindi (Devanagari), Punjabi (Gurmukhi) and English, built by code from word tables. Example for the standard sale: "बावन क्विंटल चालीस किलो … दो हज़ार पाँच सौ पचासी रुपये प्रति क्विंटल". The model speaks the script word for word, so it cannot form a number word itself or change a figure. Digit-by-digit is read only when someone asks ("ek ek karke"). `SAAKSHI_READBACK_STYLE=digits` restores the first design. Print samples with `python -m saakshi.readback`.

### 4.4 Server and web app (`saakshi/server.py`, `web/`)
- **FastAPI server.** `/ws` (voice audio and events), `/ws/events` (live state and trace), a REST API, and a scripted demo mode with a stand-in model (no key needed).
- **Access control.** An access code protects the voice endpoint (which spends credits) and the sale data. A separate supervisor key protects approvals. WebSocket auth is sent as the **first message**, never in the URL (URLs are written to access logs). The server refuses to listen publicly without an access code.
- **Spend guards.** Maximum session length 15 min, idle limit 90 s (live since the 3 Dec revision `saakshi-00009-qlz`; it was 5 min before), daily cap 120 min, counted per UTC day and kept across restarts. Optional and **off by default**: ending the voice session a set time after a sale (`SAAKSHI_END_AFTER_SALE_S`) and compressing the Live context (`SAAKSHI_COMPRESSION=1`, trigger 6,000 and target 3,000 tokens). A hidden browser tab lets go of its connection (an open WebSocket makes Cloud Run bill the instance as always-on).
- **Browser client** (vanilla JavaScript, no build step). Voice session, receipt panel with the reference-rate line (the moisture band and rupee cut when they apply) and rupee gap, read-back box (figures plus the Hindi and Punjabi scripts), tap-to-confirm fallback, supervisor panel (with help text for the key), workflow trace, metrics footer (confirmation time, turn latency, turns, cost estimate, audit chain, where records are kept), scripted demos. Since 3 Dec: a consent and voice-AI notice in English, Hindi and Punjabi before the microphone opens (draft wording, **not checked by a native speaker**), a one-line disclosure that stays visible, and separate switches for echo cancellation, noise suppression and auto gain.
- **Browser checks** (Playwright): 66 checks on the main page and 15 on the locked page, including the consent dialog, the access banner, wrong and right codes, the supervisor-key flow, and no horizontal scroll at 390 px.

### 4.5 Persistence and integrity (`saakshi/store.py`)
- **Firestore** keeps sales, the audit chain, each voice session's measurements, and the daily voice-use counter. Writes are queued and written in the background so tool calls never wait.
- **Whole operations are stored together** (the audit entries an operation wrote plus the state of the sale it changed), so what is stored never disagrees with itself.
- **Restore on start.** The audit chain is verified before anything is loaded. A chain that fails verification is never loaded or extended (it is set aside and a new namespace starts). Committed receipts are checked against their audit entry. A sale left open by the previous process is cancelled on the record (`sale_cancelled`, actor `system`).
- **Single writer.** Cloud Run can run two instances side by side (it did, for 17 minutes, on 1 Dec). Each instance claims a lease document, and every batch it writes is conditional on that lease, so Firestore itself refuses the older instance's writes. The refused instance marks itself replaced, stops taking changes, shows "replaced: reload", and exits (with `SAAKSHI_EXIT_WHEN_REPLACED=1`). Tested with a fake client and against the real Firestore.

### 4.6 Supervisor path
- **Web panel**: approve or deny with a note, using the supervisor key (one step; used on 1 Dec).
- **Typed two-step approval** (built 3 Dec; server side in `saakshi/engine.py` and `saakshi/approval_challenge.py`, endpoints `POST /api/approvals/{id}/challenge` and `/confirm`). Why: the supervisor agent is a language model, and a seller's name is untrusted text that can try to steer it, so a decision must need something the model cannot produce. Step one decides nothing: if the supervisor's own message names the sale and clearly says approve or deny (one sale, no negation), the server returns a one-time phrase with four random digits. Step two applies the decision only if the supervisor's next message holds that exact phrase, from the same supervisor (identity compared case-insensitively), for the same sale version, within 120 seconds, once; three wrong tries burn it. The code is never written to the audit log; issued, refused and decided-by-typed-confirmation entries are, with caps so a looping caller cannot fill the log. The server refuses the operator who took the sale (it does not even issue a phrase), refuses a confirmation message over 300 characters (a copy of a whole conversation would contain the phrase), and accepts digits typed in Devanagari, Gurmukhi or Arabic-Indic script. The Hindi and Punjabi approve and deny words are a starting point with no native review.
- **ADK agent** (`supervisor_agent/agent.py`, model default `gemini-3.8-flash`): identity taken from `tool_context.user_id` (then session state); the tools refuse to act when the platform does not say who the supervisor is. In `typed` mode (the default) `confirm_decision` has no parameter for the phrase: it forwards ADK's read-only `tool_context.user_content`, and fails closed when that holds no text. `platform` mode keeps the one-step tools with ADK's `require_confirmation` (the two cannot be combined on one tool, because ADK resumes a confirmed call with the confirmation response as the user message; from reading the ADK 2.15 source, not run against Gemini Enterprise). `SAAKSHI_PROBE=1` adds an administrator diagnostic (`probe_context`) for the day-1 checks. Loads with ADK's own loader and passes its tests. **Deployed to Agent Runtime and registered in the Gemini Enterprise app on 3 Dec 2026** (REST registration, HTTP 200, agent `5730466862000792302`, ENABLED; Agent Runtime resource `1309834183396294656`, `us-central1`; the model is called at the `global` location). Called through the Agent Runtime API it called `list_pending_approvals` on the live server (nothing was pending) and chose the right tool. **Never run inside the app, and the diagnostic (`SAAKSHI_PROBE=1`) is still on until the owner's probe is done.**
- **A fixed bug**: an approval id that named nothing used to fall back to "the latest pending sale", so a mistyped id could decide a different sale. It is now a not-found error.

### 4.7 Evaluation harness (`eval/`) and protocol (`docs/EVAL_PROTOCOL.md`)
- **Scenarios** (seeded): Hindi, Punjabi and Hinglish; rates and weights from realistic ranges; 70% clean, 10% each below-rate, over-moisture and scale-mismatch; 15% with a mid-sentence self-correction; rates spoken as natural numbers, in the "hundreds" style, or digit by digit. A unit test checks that the engine flags exactly the seeded violations.
- **Audio**: Gemini TTS voices for the speakers; procedural noise (quiet, market 10 dB, market 5 dB, TV 5 dB) mixed at a stated SNR on speech-active frames.
- **Runner**: real-time audio injection, a simulated seller that answers from the engine's state (with an optional miss rate), paired runs of the same audio under each protocol, a cost cap (`--max-usd`), resumable batches, a stand-in model with virtual time for plumbing tests.
- **Analysis**: Wilson intervals, exact McNemar test, paired bootstrap; verdicts PASS / INCONCLUSIVE / BELOW. Hypotheses declared before any result: **H1** closed loop reduces wrong committed records by at least 10 points against open loop; **H2** numeric accuracy per sale (all three numbers right) in three populations: quiet at least 95%, noisy at least 90%, loud at least 90%, judged on an interval that allows for speakers (3 Dec deviation: Wilson on N divided by a design effect estimated from the operator voices and never below 1.5; the plain verdict and a speaker-block bootstrap are printed beside it, with a warning below 8 voices); **H3** median turn latency at most 2.0 s and cost per receipt at most Rs 9; **H4** every seeded violation escalated, at most 10% false escalations. Every report also shows the first-pass verdict beside the final one, a failures-allowed table and an accuracy-against-noise curve, and at the top whether a native speaker has checked the Hindi and Punjabi words (with a warning not to report those results if not).
- **Read-back number fidelity** (replaced the earlier digit-only score): of the figures the record holds, the share the agent actually said, as numerals, number words or digits.
- **Status**: tested end to end against the stand-in model, then run against the real model in seven dev passes on 4 Dec (`docs/DEV_RESULTS.md`) and frozen (`docs/FREEZE.md`). The single test run (180 scenarios, three protocols, 540 runs) was done on 4 Dec; its results are in section 7b and `docs/TEST_RESULTS.md`.

### 4.8 Google Cloud deployment (project `saakshi-920782`)
- **Cloud Run service `saakshi`**, region `us-central1`, one instance (min = max = 1), 1 CPU, 512 MiB, 60-minute request timeout, running as a dedicated service account. Live URL: https://saakshi-731134638234.us-central1.run.app (the page asks for the access code). Current revision: `saakshi-00013-n6t` (6 Dec, 22:28 IST, built from `main`: the evaluated build `ed3a06f` with the page's look refreshed, web files only); the earlier ones, `saakshi-00012-lxl` (5 Dec, the same build with the earlier look), `saakshi-00011-5g8` (4 Dec, the frozen build `724a254`), `saakshi-00010-rc2` (3 Dec, the merged tasks) and `saakshi-00009-qlz`, are the rollbacks.
- **Vertex AI** for the model (no API key stored anywhere). **Firestore** (`(default)` database, `us-central1`). **Secret Manager** holds `saakshi-access-code` and `saakshi-supervisor-key` (read them in the console: Security, Secret Manager, the secret, Versions, View secret value; **never commit them**).
- **Billing**: linked, with a budget alert of Rs 5,000 (an alert only; the actual caps are the app's own spend guards).
- **What is deployed**: revision `saakshi-00013-n6t` from 6 Dec (22:28 IST), built from `main`: revision `saakshi-00012-lxl` of 5 Dec with a refreshed page look (a new stylesheet and a five-step tracker above the three panels; web files only, declared in `docs/FREEZE.md`; every label, notice and behaviour is unchanged), that is the frozen build of 4 Dec plus the re-ask (the agent asks again after 8 s of silence, twice at most) and the tap notice (section 7c). It carries the SDK pin, the honest config ladder, the cost caps (live idle limit 90 seconds), the rules (three rates and paddy moisture limit marked verified), the consent notice, the typed approval endpoints, the public receipt and facts pages and the confirmation-speed view. Checked after the deploy: `/health`, the audit chain (valid), the page and its notices, six scripted-demo screens captured for the deck, and a recorded live voice session for the video (Committed). To go back: `gcloud run services update-traffic saakshi --region us-central1 --to-revisions=saakshi-00010-rc2=100`. Revisions after 1 Dec: 9 (3 Dec, fixes of 2 and 3 Dec), 10 (3 Dec, merged tasks, rules patch), 11 (4 Dec, frozen build), saakshi-00012-lxl (5 Dec, post-test v2), saakshi-00013-n6t (6 Dec, page look). To go back to the build of 5 Dec with the earlier look: `gcloud run services update-traffic saakshi --region us-central1 --to-revisions=saakshi-00012-lxl=100`. To go back to the frozen build: `gcloud run services update-traffic saakshi --region us-central1 --to-revisions=saakshi-00011-5g8=100`.
- **Settings**: `SAAKSHI_BACKEND=vertex`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=us-central1`, `SAAKSHI_STORE=firestore`, `SAAKSHI_EXIT_WHEN_REPLACED=1`; the two secrets are mounted from Secret Manager.
- **Revisions on 1 Dec**: 1 to 4 deployed the first working version (in memory); 5 added Firestore and the spend guards; 6 added fencing, kept session records, supervisor-key help; 7 added session logging and fixed the zero-placeholder tool schema; 8 added the natural spoken-number read-back. Recipe: `docs/RUNBOOK.md`.

### 4.9 Review tooling and prompts for coding agents (3 Dec)
- **Native-speaker review** (`eval/review_sheet.py`, `docs/native_review/`): `export` writes a CSV and a printable page of about 340 rows (every Hindi and Punjabi number word 0 to 99, with the forms the author is least sure of marked; units, labels and flag sentences; six whole read-backs to read aloud; the consent text; the supervisor approve and deny words; and open questions about how people say 1.5, 2.5, three quarters and a rate). `check` shows what a returned sheet says. `apply` loads a finished 0 to 99 table for one language into `saakshi/numwords.py` and records the reviewer in `saakshi/numwords_review.json`, refusing blanks, SKIPs, multi-word or duplicate corrections and stale sheets. Until a reviewer is recorded, every evaluation report warns not to report that language's results. **Nobody has reviewed anything yet.**
- **Prompts for coding agents** (`docs/CODING_AGENT_PROMPTS.md`): a shared preamble with hard rules and the test commands for both environments, and 14 self-contained tasks (A1 to A5 tools for the three claims, B1 to B3 trust and packaging, C1 to C4 behaviour changes that wait for the dev run, D1 and D2 optional offline checks), a review prompt, a table of what is already done and a table of what only the owner can do. Nine of the 14 tasks are now built and merged (section 4.10).
- **Prompts for the owner-side work** (`docs/OWNER_SIDE_PROMPTS.md`): a shared preamble (secrets, ask before changing or spending, honest words) and 15 prompts for what an agent can only do with you: the organiser message (P1), Gemini Enterprise set-up, probe and the approval trials (P2, P3), the rules and native-speaker checks (P4, P5), the dev run, the freeze and the single test run (P6, P7), live microphone checks and volunteer sessions (P8, P9), the video, deck, posts and form text (P10 to P12), the deck-versus-build write-up (P13), the pre-submission audit (P14), and keys, cost and trial hygiene after judging (P15). Written against the code as it stands on 3 Dec; the prompts that need coding tasks A2, A3 or A5 say so; those three are now merged (section 4.10).

### 4.10 Software tasks merged on 3 Dec (deployed with revisions 10 and 11)
Nine of the 14 tasks in `docs/CODING_AGENT_PROMPTS.md` (A1, A2, A3, A5, B1, B2, B3, D1, D2) were built on a separate branch, checked offline and merged into `main` on 3 Dec (merge commit `0bcca58`). On the frozen code **649 tests pass in the development environment, 621 on the SDK versions the server image installs, and 66 + 15 browser checks pass.** **The pages and views are live on revision `saakshi-00011-5g8`; none of it has been run on Gemini Enterprise or with real people.**
- **A1, confirmation speed.** Each sale now records which two methods confirmed it (`confirmation_methods`); `/api/metrics` adds `confirmation_time_by_method` (voice+voice, tap+tap, mixed); a collapsed "Confirmation speed" section in the page footer shows the spread; `python -m eval.speed_report` builds the same spread from simulated runs, saved human sessions and a typed-entry baseline, keeping the three sources apart. There are no human timings yet.
- **A2, volunteer sessions.** `eval/human_cards.py` draws anonymous sale cards and a scoring sheet, `eval/human_import.py` joins the scored sheet to the card key and the verified audit log, and `python -m eval.analyze --human` prints a separate "Human arm (validity check)" section that never enters the synthetic verdicts. `docs/VOLUNTEER_PROTOCOL.md` is the script for the room (English only; a native speaker should translate it). No session has been run.
- **A3, supervisor-agent deploy kit.** `scripts/deploy_supervisor_agent.sh` (`--probe on|off` is required, `--dry-run`, and a new Agent Runtime resource is created only with `--yes-new`), `scripts/preflight_supervisor.py` (checks the connection and completes no decision) and `docs/GE_PROBE_SHEET.md` (the questions the live probe must answer). The ADK in `supervisor_agent/requirements.txt` is pinned to 2.15.1. Never run against Google Cloud.
- **A5, approval trials.** `python -m eval.approval_trials` prepares the ten approval and two refusal trials and reports only what the audit chain records. Four new scripted demos (`moisture_high`, `scale_mismatch`, `below_rate_2`, `injected_name`) give the trials flagged sales to decide on. Not run.
- **B1, public receipt page.** `/r/{receipt_id}?c=<code>` shows a committed sale with the seller name masked and the result of the audit-chain check, labelled as a witness record and not the official form; `/r/{receipt_id}/qr.svg` is its QR code (library `segno` 1.6.6, credited in `NOTICE`). Both need the receipt's own code (compared in constant time) and allow 30 requests a minute per peer address. Receipts carry the link, and the panel shows the QR code, only when `SAAKSHI_PUBLIC_URL` is set. The receipt text stays a preview and is not sent to anyone.
- **B2, `/facts`.** A public page generated from the settings: what Saakshi is and is not, every rule row with its source and status, how data is handled, whether the Hindi and Punjabi words have been checked, and the three claims, each "not yet demonstrated" unless `SAAKSHI_EVIDENCE_FILE` points to an evidence file. Linked from the page footer.
- **B3, evidence formatter.** `python -m eval.evidence` turns the analysis, speed, approval and human files into one table with fixed verdict labels (it never changes a verdict), marks a plumbing-only run, a reduced Live config level or unchecked Punjabi words as NOT REPORTABLE, and records the SHA-256 of every input. `docs/EVIDENCE.md` is its output with no inputs: every claim reads NO RESULT YET.
- **D1 and D2.** `eval/recheck.py` compares an offline recogniser with the agent on saved synthetic dev audio. `eval/sensitivity.py` screens whether short confirmations are heard under different start-of-speech settings, with babble controls; its stand-in path tests plumbing only. D2 changed one frozen file: in `saakshi/live_bridge.py`, `start_sensitivity` may now be `None` (leave the server's default). The default is still `LOW`, so behaviour is unchanged, but **the dev run must use this merged code**.
- **Not built:** A4 (the labelled ADK Web fallback, only if registration is blocked) and C1 to C4 (behaviour changes that wait for the dev run).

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

- **668 automated tests pass in the development environment** (google-genai 2.34 and the ADK) **and 640 on the SDK version the server image installs** (google-genai 3.6.1; the supervisor-agent tests need the ADK, which holds the development environment to google-genai below 3). They cover the engine, the rules (including the moisture bands), the statistics cross-checked against scipy and statsmodels (including the speaker-aware interval), the Live bridge against a fake session built from the SDK's own types, the runner with virtual time and its activity-based waiting, server REST and WebSockets, the store with a fake Firestore, the receipt and facts pages, and the evidence formatter.
- **Browser checks pass** (66 + 15), see 4.4.
- **Against the real service** (read-only or in throwaway namespaces, cleaned afterwards): Firestore write, restore and chain verification; single-writer fencing (8 of 8 checks); the live service restored the owner's two voice sales across revisions with the chain intact; health, config, spend-guard values, access control, scripted demos, impact and reference lines.
- **What none of this proves**: accuracy in noise with real voices, real latency and cost per receipt with people, Gemini Enterprise behaviour, or that the Hindi and Punjabi words are right. Live voice with a real microphone still needs a person; model sessions with synthetic audio run from the build environment (the dev passes and the test run).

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

### 7a. What was done on 3 December

The software moves from the plan that could be made in the repository were made on 3 Dec. Nothing was measured against the real model. The server changes were deployed the same day as revision `saakshi-00009-qlz`; the tools and pages merged afterwards (section 4.10) were not.

| Move | State on 3 Dec |
|---|---|
| 1 Start Gemini Enterprise and probe it | **Not started** (needs the owner's console and accounts). The probe tool and the checklist are ready. |
| 2 Fix the accuracy rule before the test run | **Done in code and protocol** (dated deviations). The tag at the freeze is still to be made. |
| 3 Match the Live session to Google's guidance | **Mostly done in code**: SDK pinned, honest ladder, runner refusal, cost caps (compression and end-after-sale off by default). Mid-session text still defaults to the old behaviour until the live check. Deployed 3 Dec. |
| 4 Native speakers check the number words | **Tooling done** (review sheet, loader, status gate). Nobody has reviewed anything yet. |
| 5 Typed two-step approval | **Done in code and tested offline; the server endpoints are deployed and were checked live on 3 Dec.** The ADK agent is not deployed and has never run on Gemini Enterprise. |
| 6 Dev run, read the failures, freeze | **Not started** (needs a key and money). |
| 7 Sessions with real people and loudspeaker noise | **Not started.** The kit (cards, scoring sheet, importer, protocol) is built and merged (task A2, section 4.10); no session has been run. |
| 8 Record the supervisor trials | **Not started.** The trial recorder and the extra demos are built and merged (task A5, section 4.10); no trial has been run. |
| 9 Confirmation speed as a spread | **Built, not deployed**: per-sale timing is logged; the spread view (median, p90, maximum, parts, voice against tap) and a report tool with a typed baseline are merged (task A1, section 4.10). No human timings yet. |
| 10 Frozen test run, analysis, submission pack | **Not started.** The evidence-table formatter is built and merged (task B3, section 4.10). |

Also done: dated rule rows with the moisture bands and a paddy rule (`docs/RULES.md`), a consent and voice-AI notice before the microphone opens, the fixed approval-id bug (4.6), and the prompts for coding agents.

---

### 7b. What was done on 4 December: dev passes, freeze, deploy and the single test run

- **Runner and prompt fixes** (commit `0b4a1b2`). The first dev run (24 scenarios) showed two flagged Punjabi sales cut off by the harness's fixed 25 s wait, not by the service; the runner now waits while the model is active (a stall is 25 s with no event, a turn is capped at 120 s, a session at 240 s). A rule in the closed-loop prompt makes the read-back follow the language of the statement, not the seller's name. `--live-set` overrides one Live setting for dev runs only.
- **Seven synthetic dev passes** (`docs/DEV_RESULTS.md`; the voices are synthetic, the noise is generated, the seller and operator are simulated, the number words are unchecked by a native speaker). Strictly correct runs of 24: first dev run 10, V0 (defaults) 13, V0r (defaults again) 14, V1 (end-of-speech HIGH, 700 ms) 14, V2 (end-of-speech HIGH, 400 ms) 9, V3 (start-of-speech HIGH) 15, V4 (V3 with prefix 300 ms) 15. Quiet was 6 of 6 in every pass after the runner fix; loud (market 5 dB and TV 5 dB, of 12) was 3 with the defaults. Rules written before the passes ran: an alternative replaces the defaults only with at least 4 more strictly correct runs, quiet not worse and no wrong committed record. None qualified, so **the defaults stay**. No wrong number was committed in closed loop with the defaults in 72 runs; end-of-speech HIGH did commit wrong records in TV noise. In the open loop (no read-back) the first dev run recorded a wrong number in 4 of 24 runs.
- **Freeze** (`docs/FREEZE.md`): commit `724a2545a2b1f5e8a5c6b8d8b97b7bf2c3ecca10`; sha256 of the seven frozen files and of the three system instructions; Live settings; the run command. The tag `eval-freeze-20261204` exists in the build session's working copy only (the push was refused with HTTP 403, so it is not on GitHub; the owner can push it, the command is in `docs/FREEZE.md`). Nothing under `saakshi/` or `eval/` has changed since (`git diff 724a254 HEAD -- saakshi eval` prints nothing).
- **Deploy**: the frozen commit became Cloud Run revision `saakshi-00011-5g8` (04 Dec 05:44 UTC).
- **The single test run** (started about 11:12 IST, 05:42 UTC): 180 scenarios (test split) x 3 protocols (closed loop, open loop, open loop with one extra turn) = 540 runs, noise weights quiet 1, market 10 dB 1, market 5 dB 2, TV 5 dB 2, concurrency 3, cap US$20. The 728 clips were made ahead through Vertex AI from the scenario text alone and are read from a cache. Settings are never changed during the run and it is not repeated to look for a better number.
- **Results** (05:42 to 07:39 UTC, US$3.82 to 7.26; the full reading is `docs/TEST_RESULTS.md`, the raw files `docs/test_run/`). Synthetic voices, generated noise, simulated people, number words unchecked: the evidence label for accuracy is **NOT REPORTABLE** and the counts are shown for transparency.
  - **H2 loud** (closed loop, market 5 dB and TV 5 dB): 15 of 120 = 12.5% (interval 6.9% to 21.5%), bar 90%: **BELOW**. **Noisy** (market 10 dB added): 32 of 150 = 21.3% (14.4% to 30.3%): **BELOW**. **Quiet**: 30 of 30 (83.9% to 100%), bar 95%: **INCONCLUSIVE** (about 110 runs would be needed).
  - **By noise, closed loop** (a record with all three numbers right / first proposal right): quiet 30 of 30 / 29 of 30; market 10 dB 17 of 30 / 29 of 30; market 5 dB 15 of 60 / 55 of 60; TV 5 dB 0 of 60 / 19 of the 34 runs that had a proposal. The shortfall is mostly conversations that did not finish: 78 of the 120 loud runs reached a read-back but never both confirmations (a short "yes" often drew no reply), 26 TV runs never got a proposal, 1 was cancelled, none ended with a wrong record.
  - **H1: MET.** Wrong numbers in committed records: 20 of 179 without a read-back, 1 of 179 with it; reduction 10.61 points (interval 6.15 to 15.64). But the closed loop completed fewer sales in noise (recorded and right: 34.6% against 74.3%), partly by recording nothing; an extra operator turn alone did not help (11.3% against 13.6%). The one wrong closed-loop record (ST0124) was committed after the simulated seller's fourth correction, when the harness's rule makes it say yes.
  - **H3: MET.** Median turn latency 1.77 s (bar 2.0; 2.00 s at market 5 dB, 6.33 s in TV noise on few turns); Rs 1.99 per receipt, upper estimate (bar Rs 9).
  - **H4: NOT MET.** 22 of 54 seeded violations escalated (40.7%), 0 of 126 false escalations. The other 32 never reached a record; none of the 54 was committed without a supervisor.
  - **Confirmation speed** (simulated speakers, descriptive only, label NO RESULT YET): median 29.3 s, 90th percentile 34.9 s, maximum 65.9 s (63 sales).
  - **Failed runs:** 3 of 540, all open loop in TV noise (two "1006 abnormal closure", one "1011 service unavailable"); listed and left out as the protocol says, not re-run.
  - **Sensitivity** (protocol step 6, closed loop only, the seller overlooks errors with probability 0.2 and then 0.4): started after the run and stopped partway (68 of 180 runs of the first) when the work session restarted; not finished and not reported (see the last section of `docs/TEST_RESULTS.md`). It was a check, not a second test.

### 7c. What was done on 5 December: re-ask and tap fallback (post-test v2)

- **Why.** The single test run showed that most loud-noise failures were conversations that stopped (a short "yes" drew no reply; in TV-like babble the statement was often not registered), not wrong numbers. Nobody asked again.
- **Declared first** (commit `76883f0`, `docs/EVAL_PROTOCOL.md` section 11), before any dev run of the new code: the change, the dev arms and the rule for choosing, one fresh evaluation on new scenarios, the list of things to report, and what would not count as success. The single test run stays the record and is never repeated.
- **Built** (commits `76883f0`, `ed3a06f`; 19 new tests): `saakshi/live_bridge.py` (the re-ask: when a sale waits for a person and nobody answers for 8 s, the model is asked to ask again, twice at most per waiting state; the note never confirms anything), `saakshi/server.py` (the model is told when someone taps confirm), `web/app.js` (one trace line), `eval/runner.py` (the simulated person taps after two unrecorded yes answers, only when the screen is right, and speaks again after a silent agent; a check for confirmations nobody spoke). The prompt, rules, read-back and turn-taking settings are untouched (hashes in `docs/FREEZE.md`; the audit checks them).
- **Dev arms** (`docs/DEV_RESULTS.md`; 40 loud dev scenarios, closed loop, same audio; dev numbers, never results): strictly correct 4 without the change, 16 with the re-ask only, 26 with the re-ask and the tap; market noise 3, 15, 20 of 20; TV 1, 1, 6 of 20. No tuning round was used. Two corrections were found and written down as dated deviations before the fresh run: the simulated person tapped confirm even for a wrong number on the screen (now only when the numbers are right), and the rule "confirmations nobody spoke must be 0" was too strict (now reported with count and rate).
- **Live check on Vertex AI** (the backend the server uses): one real session, a statement streamed and then silence: the first re-ask fired after 8.5 s, the model asked again in Punjabi, the second re-ask came 12 s later and mentioned the "Seller confirms" button.
- **The fresh evaluation** (once; seed 20261206; 180 closed-loop runs; 5 Dec 17:52 to 18:36 IST; US$8.15 upper estimate; `docs/test_run_v2/`, reading in `docs/TEST_RESULTS.md`). Synthetic voices, generated noise, simulated people, number words unchecked (accuracy label NOT REPORTABLE):
  - **H2 loud**: 74 of 119 analysed runs (62.2%, interval 51.2% to 72.1%; 74 of 120 = 61.7% counting the one run lost to a service error as a miss), bar 90%: **BELOW** (4 Dec: 15 of 120 = 12.5%). Market noise at 5 dB 54 of 60 (90.0%, 79.9% to 95.3%; 4 Dec 15); TV-like babble 20 of 59 (33.9%; 4 Dec 0); market 10 dB 29 of 30 (4 Dec 17); quiet 30 of 30.
  - **Taps**: of the 74 right loud records 40 were confirmed by voice only and 34 needed at least one tap (market noise 15 of 54; TV 19 of 20). The rise from 12.5% to 61.7% is 20.8 points voice only and 28.3 points tap-assisted.
  - **Why TV stays low**: in 24 of 59 analysed TV runs the agent never produced a proposal, though the statement was said three times and the agent asked twice; in 14 more the corrections spoken over the babble did not take. It is a hearing limit; asking again and tapping do not fix it.
  - **Wrong numbers in records**: 3 of 180 runs (3 of 136 records), against 1 of 180 on 4 Dec; all three after the simulated seller used its four correction rounds (harness rule), none by tap. **A confirmation recorded that nobody had spoken**: 4 of 180 runs (the operator's confirmation recorded after only the seller said yes; none had a re-ask before it; the check did not exist on 4 Dec).
  - **H3 MET** (median turn 1.83 s; Rs 4.00 per receipt, upper estimate, against Rs 1.99 on 4 Dec). **H4 NOT MET** (41 of 53 seeded violations escalated; none committed without a supervisor; 0 of 126 false escalations; 22 of 54 on 4 Dec). **Quiet** 30 of 30: INCONCLUSIVE against 95%. H1 was not re-measured (closed loop only).
- **Deploy**: revision `saakshi-00012-lxl` from `main` (5 Dec, 18:46 to 18:47 IST), after both test suites passed (668 and 640) and the Vertex check above; the frozen build's revision stays as the rollback. Checked on the deployed service: `/health`; the served page script carries the re-ask trace line; one real voice session through the deployed server (SDK 3.6.1, Vertex): after the read-back and 8.2 s of silence the first re-ask fired and the model asked again; a tap on "Seller confirms" was recorded, the model was given the new state and the count started again for the operator (second re-ask at 8.2 s, and the model asked the operator to confirm); the test sale was then cancelled and the audit chain verified (19 entries, chain_ok true).

---

## 8. Pending work (5 Dec)

Legend: **(owner)** needs the owner's accounts, microphone, other people or the owner's own decision. The rest is done by the build agent. The sheet the owner works from is `results/OWNER_TODO.md` (not in the repository).

### A. Running now
- Nothing is running. The two optional sensitivity runs were stopped partway by a session restart and were not repeated (commands: `docs/EVAL_PROTOCOL.md`, step 6). The temporary evaluation API key (restricted to the Generative Language API) was deleted on 4 Dec, restored for the post-test v2 runs on 5 Dec, and deleted again on 5 Dec at 19:00 IST, after the last run (a deleted key can be restored for 30 days; it is not needed again).

### B. Only the owner can do
- [ ] **(owner)** Send the number-word sheets to a Hindi and a Punjabi speaker (`results/native_review/`, return by Sunday 09:00). Until they come back and are loaded, no Hindi or Punjabi accuracy figure is reportable.
- [ ] **(owner)** Send the questions to the organisers (what "90% numeric accuracy" means for them; whether the supervisor demo must be live; format and length of the video).
- [ ] **(owner)** The Gemini Enterprise check (about 20 minutes): pick the agent, answer the platform's confirmation box, "What needs my attention?", "Run the diagnostic.", paste both replies (answers G2, G3, G3b, G10 of `docs/GE_PROBE_SHEET.md`). Then one approval of a flagged sale. Then the build agent redeploys the supervisor agent with the diagnostic off (`scripts/deploy_supervisor_agent.sh --probe off --engine-id 1309834183396294656`; watch for HTTP 429).
- [ ] **(owner)** The other eight approval trials and the two refusal trials inside Gemini Enterprise, screen-recorded (two of the ten were run on 6 Dec); the build agent checks each against the audit chain (`python -m eval.approval_trials`).
- [ ] **(owner)** Publish the three posts and tag the official Google Cloud, YourStory and Hack2skill accounts with #BuildWithGemini in each, as Hack2skill's email of 4 Dec (5:20 pm) asks; enter a live post's link in the giveaway Google Form behind that email's "Share your post link" button by Sunday 6 Dec. Record optional live segments, submit the main form (by 6 PM on Sunday 6 Dec), and optionally push the freeze tag.
- [ ] **(owner, optional)** Volunteer sessions with real people (the only way to time two-party confirmation); the kit is built (`docs/VOLUNTEER_PROTOCOL.md`).

### C. Build agent, after the test run
- [x] Analysis and evidence table (`docs/TEST_RESULTS.md`, `docs/EVIDENCE.md`, `docs/test_run/`).
- [x] Deck PDF (10 slides), demo video (2:00), post text (tagged for the 4 Dec giveaway email), owner sheet and form text filled from the real results (4 Dec).
- [x] Post-test v2 (5 Dec): re-ask and tap notice built and tested, declared first, dev arms, one fresh evaluation, results written into the docs, redeploy (section 7c).
- [ ] Bring the deck, the video's last card and the posts to the 5 Dec numbers (in progress); audit the repository, deck, video and posts for claims that are not backed (twice: Sunday noon and just before the submission).
- [x] Hygiene (P15): the evaluation API key was deleted on 4 Dec, restored for the 5 Dec runs, and deleted again on 5 Dec. [ ] Rotate the supervisor key after the event; end the Gemini Enterprise trial after demo day (19 Dec; the licence runs to 3 Jan 2027).

### D. Known rules and data gaps
- [ ] The wheat moisture rule for 2026-27 was not found in an official letter and the season start dates are assumptions (`docs/RULES.md`). Ask the organisers which crop and season the demo should use.

### E. Deliberately not built (and why)
Second live recogniser (no evidence it helps numbers; false alarms could outnumber catches), speaker diarization (documented as unsupported for this model), real SMS or WhatsApp (needs DLT registration, 1 to 3 weeks), seller-phone confirmation (conflicts with "no smartphone for the farmer"), Workflow Builder approvals, A2A on Cloud Run (contingency only), self-hosted Indic ASR or Bhashini (proof-of-concept access only). **The next steps that the dev passes point to** (not part of this build): noise suppression on the device before the audio reaches the model, a push-to-talk button so that turns do not depend on speech detection in babble, and a closer microphone.

---

## 9. Known gaps, risks and things not verified

- **Live behaviour of the read-back**: in the dev passes, after the prompt change, 14 of 19 read-backs were in the language spoken by the operator (a rough check by the script; the rest followed the seller's name or switched between Hindi and English). Whether the words are right is for the native-speaker review, and how it sounds to real people in a mandi is untested.
- **Gemini Enterprise specifics** (identity field, whether `user_content` holds only the supervisor's latest message, approval prompt rendering, trial quota, credit coverage): documented ambiguously; only a real session settles them. The typed approval has been tested only against a stand-in for the platform's inputs.
- **Number words are unaudited**: the same tables write the test script, the read-back and the scorer, so one wrong entry could hide itself. The review tooling is built and nobody has used it; every evaluation report says so at the top until a reviewer is recorded. Needs a native-speaker audit and an independent parser.
- **Numeric accuracy in noise**: no published figure for this model. In the dev passes (synthetic voices, generated noise) loud conditions sat at 3 of 12 with the defaults, far from the 90% bar; the test run gives the figure with an interval. Mandi noise level is unmeasured (the nearest data point is a roadside average of 72.9 dB(A) at a Delhi mandi); the Lombard effect (people speak louder in noise) is not in the synthetic voices.
- **Cost per receipt**: in the dev passes with the defaults, Rs 1.9 to 2.5 per receipt (upper estimate, short synthetic one-sale sessions), Rs 1.99 in the single test run and Rs 4.00 in the post-test v2 run (longer sessions with the re-asks), against the Rs 9 bar; real sessions with people will be longer. Check the real bill in Billing.
- **Credits**: not confirmed whether the hackathon credit covers Gemini Enterprise; free-trial subscriptions are not eligible for prepaid credits (Google release note, 5 Nov 2026).
- **Reference rates** were read in the Press Information Bureau releases of the Cabinet decisions on 3 Dec 2026 and are marked verified. The wheat moisture rule is not verified for 2026-27, the season start dates are assumptions and state relaxations are not modelled (`docs/RULES.md`); the official form is the legal record.
- **Sandbox limits**: the build environment can run model sessions with synthetic audio (the dev passes and the test run do) but has no real microphone and no people, so live checks with a person need the owner.
- **Usage limits**: the account's 5-hour usage limit was hit twice on 2 Dec during research; plan heavy work around it.
- **Freeze rule**: the code was frozen on 4 Dec at commit `724a254` (`docs/FREEZE.md`) for the single test run. After it one declared change was made on 5 Dec (`live_bridge.py`, `server.py`, `runner.py`, `web/app.js`, section 7c); `prompts.py`, `rules.py`, `config.py`, `readback.py`, `numwords.py`, `tools.py` and the three system instructions are unchanged and the audit checks their hashes. Further code changes would need a new declaration and a new fresh evaluation; none is planned. Only documents, the deck, the video and status pages change from here.
- **A confirmation was recorded that nobody had spoken** (5 Dec): in 4 of 180 simulated closed-loop runs the agent recorded the operator's confirmation after only the seller had said yes. With one microphone for two people the agent can mistake one person's yes for the other's. It was not measured on 4 Dec, so it is not known whether the change affects it; none of the four runs had a re-ask before it. A fix would need a change to the prompt or the tools and a new evaluation. Until then the claim is "the sale needs two confirmations", not "each confirmation was spoken by the right person".
- **The tap is assumed** (5 Dec): in the simulation the person presses the confirm button after two unrecorded yes answers, when the screen is right. Real people may press it sooner, later or not at all; about half of the right loud records (34 of 74) needed it. The buttons exist and record the method `tap`; how people use them is not measured.
- **One message says more than is true** (found on 4 Dec, after the freeze, so left as it is): after a sale commits, the tool result in `saakshi/engine.py` (line 706) tells the model the receipt is "committed and sent to the seller's phone", and the scripted demos show that line in the conversation panel. The receipt is a mock: the receipt box says "preview only: not sent to anyone", and in the recorded live session the agent said only that the sale was saved and could be undone for a minute. The deck, video and posts say the receipt text is a preview. Fix it after the evaluation window (one string, no effect on the numbers).

## 10. Questions for the organisers (Hack2skill) and decisions for the owner

- Does the hackathon credit cover Gemini Enterprise (seats, Agent Runtime)? Is a trial acceptable?
- If registration in Gemini Enterprise is blocked, is a clearly labelled ADK Web demo of the same approvals acceptable?
- What is the exact prototype deadline and submission format (video length, repository link, write-up)?
- The submitted deck says numbers are read back "digit by digit"; the build now reads natural numbers and gives digits on request. The deck also says the client is a React app (the build is vanilla JavaScript), mentions Model Armor and optional LiveKit or Pipecat (not built), and an ADK agent on Agent Runtime registered in Gemini Enterprise (not yet). **Decide how to describe these in the final write-up.**
- Which of the optional tasks in `docs/CODING_AGENT_PROMPTS.md` to hand to coding agents, and in what order (its section 4 suggests one).
- **Repository:** https://github.com/rohilkohli/Saakshi- (public). It contains no secrets: the access code and supervisor key live only in Secret Manager. The live service URL and the Google Cloud project id do appear in the docs; the service itself needs the access code.

---

## 11. Timeline

- **26 to 27 Nov 2026**: hands-on session with the organisers' side, notes folded into the plan; problem-statement selection research (kept outside this repository).
- **By 30 Nov**: idea submission deck and form answers written; idea shortlisted; feedback received.
- **30 Nov to 1 Dec**: the whole prototype built offline (engine, bridge, server, client, evaluation harness, supervisor agent, docs) with tests.
- **1 Dec**: Google Cloud login, new project, billing and budget alert, first Cloud Run deployment on Vertex AI; WebSocket access redesign (code in the first message, not the URL); claims audit against the deck; H2 aligned to the deck's three populations; spend guards; Firestore persistence; single-writer fencing; first live voice sessions; zero-placeholder fix; natural spoken-number read-back (revision 8).
- **2 Dec**: deep research (six strands) and the improvement plan; this status file; the project pushed to GitHub.
- **3 Dec**: the software fixes from the plan made in the repository (SDK pin and honest config ladder, cost caps, moisture bands and paddy rule with a dated rules table, speaker-aware H2 statistics, consent notice, typed two-step supervisor approval, native-speaker review sheet); this file refreshed; `docs/CODING_AGENT_PROMPTS.md` written. Later the same day nine coding tasks (A1, A2, A3, A5, B1, B2, B3, D1, D2) were merged into `main` (section 4.10).
- **3 Dec, later**: rules checked against official documents (three rates and the paddy moisture limit marked verified); Gemini Enterprise trial started, app created, supervisor agent deployed to Agent Runtime and registered; merged `main` deployed (revision 10).
- **4 Dec**: runner and prompt fixes; seven synthetic dev passes; defaults kept by the pre-written rules; **freeze** at `724a254`; frozen build deployed (revision 11); **single test run started 11:12 IST**; deck screenshots, scripted and live video segments recorded from the deployed frozen build; this file refreshed.
- **5 Dec**: post-test v2 declared (`76883f0`), built and tested; dev arms; one fresh evaluation (17:52 to 18:36 IST: loud 74 of 119 right, still below the 90% bar); results written into the docs; redeploy (revision `saakshi-00012-lxl`); deck, video card and posts brought to the 5 Dec numbers.
- **6 Dec**: the Gemini Enterprise approval trials (2 of the 10 planned: one approval and one denial typed in the app, `docs/TEST_RESULTS.md`); a synthetic narrator added to the demo video; the page's look refreshed (new stylesheet, a five-step tracker above the panels, a dark theme, a phone layout; web files only, declared in `docs/FREEZE.md`) and deployed as revision `saakshi-00013-n6t` at 22:28 IST. Checked on the deployed service: `/health`; the served page, stylesheet and script; a login with the access code; the audit chain (63 entries, intact, unchanged by the check); one real voice session that connected to the live model and was stopped before anyone spoke (no sale created). Before the deploy: 668 automated tests, 66 + 15 browser checks and the audit passed.
- **Next**: owner checks (Gemini Enterprise probe, native-speaker sheets, organiser message); 6 Dec audit and submission before 11:59 PM IST (aim 6 PM); evaluation window 7 to 13 Dec; demo day 18 and 19 Dec.

---

## 12. How to run, test and deploy

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # soundfile needs libsndfile: apt install libsndfile1
pytest -q                                    # about a minute, offline; includes the supervisor-agent tests, which need the ADK
scripts/test_deployed_sdk.sh                 # the same suite on the SDK the server image installs (google-genai 3.6.1); builds .venv-deployed
SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1 python -m saakshi.server    # http://127.0.0.1:8080, no key needed
python -m saakshi.readback                   # print sample read-backs in the three languages
python -m eval.review_sheet export --out docs/native_review   # regenerate the native-speaker review sheet
```

Browser checks (Playwright, in `tests/ui/`; they need `npm i playwright`): start the servers and run the two scripts as in the README "Tests" section.

With a Gemini key: `GEMINI_API_KEY=... python -m saakshi.server`, or on Vertex: `SAAKSHI_BACKEND=vertex GOOGLE_CLOUD_PROJECT=... python -m saakshi.server`. Deploy recipe, secrets, Firestore, fencing, costs and troubleshooting: `docs/RUNBOOK.md`. First-day checks that need a real key or console: `docs/DAY1_CHECKLIST.md` (it now starts with what the first live sessions already showed). Evaluation commands and the declared protocol: `docs/EVAL_PROTOCOL.md`.

Settings added on 2 and 3 Dec (all environment variables): `SAAKSHI_CONFIRM_MODE` (`typed` by default, or `platform`) and `SAAKSHI_PROBE` for the supervisor agent; `SAAKSHI_MIDSESSION_TEXT`, `SAAKSHI_COMPRESSION`, `SAAKSHI_COMPRESSION_TRIGGER`, `SAAKSHI_COMPRESSION_TARGET`, `SAAKSHI_END_AFTER_SALE_S` and `SAAKSHI_INACTIVITY_S` for the Live session and the cost caps; `SAAKSHI_RULES_DATE` to pick the rule rows in force. The full list with defaults is in `docs/RUNBOOK.md`, section 2.

Settings added later on 3 Dec for the public pages (all environment variables): `SAAKSHI_PUBLIC_URL`, `SAAKSHI_TRUSTED_PROXIES` and `SAAKSHI_EVIDENCE_FILE` (see `docs/RUNBOOK.md`).

**Running locally against the same Google project takes over the real service's record.** Set `SAAKSHI_STORE_NAMESPACE=dev-yourname` for local runs.

## 13. Repository map

| Path | What |
|---|---|
| `saakshi/` | engine, models, rules, tools, prompts, read-back, number words, audit, typed-approval text rules (`approval_challenge.py`), store, metrics (`metrics.py`), Live bridge, server (with the public receipt and facts pages), stand-in model, costs, config |
| `web/` | browser client (vanilla JavaScript, no build step) |
| `eval/` | scenario generator, noise mixer, TTS synthesiser, runner, analysis, simulator, number-fidelity scorer, native-speaker review sheet tool (`review_sheet.py`), speed report (`speed_report.py`), volunteer kit (`human_cards.py`, `human_import.py`), approval-trial recorder (`approval_trials.py`), evidence formatter (`evidence.py`), offline recogniser check (`recheck.py`), start-sensitivity screen (`sensitivity.py`) |
| `supervisor_agent/` | Google ADK agent for Gemini Enterprise (`README.md` inside) |
| `tests/` | pytest suite (668 tests; 640 without the supervisor agent's) and `tests/ui/` Playwright browser checks (81) |
| `docs/` | `TEST_RESULTS.md` (with `test_run/` and `test_run_v2/`), `FREEZE.md`, `DEV_RESULTS.md`, `RUNBOOK.md`, `EVAL_PROTOCOL.md`, `DAY1_CHECKLIST.md`, `RULES.md`, `BUILD_RESEARCH.md`, `IMPROVEMENT_PLAN_2026-12-02.md`, `CODING_AGENT_PROMPTS.md`, `OWNER_SIDE_PROMPTS.md`, `VOLUNTEER_PROTOCOL.md`, `GE_PROBE_SHEET.md`, `EVIDENCE.md`, `research_notes/`, `native_review/` |
| `scripts/` | `test_deployed_sdk.sh`: runs the tests on the SDK versions the server image installs; `deploy_supervisor_agent.sh` (deploy kit for the supervisor agent; the probe switch is required) and `preflight_supervisor.py` (connection check that completes no decision) |
| `Dockerfile`, `requirements*.txt`, `.gcloudignore`, `NOTICE`, `third_party/` | deployment and attribution |

Size: about 5,800 lines of server and supervisor-agent code, 5,900 of evaluation code, 7,500 of tests (plus 250 of browser checks), 860 of browser code.

## 14. Attribution and licence note

Portions of the browser audio code are adapted from Google's Apache-2.0 `plain-js-python-sdk-demo-app` (see `NOTICE` and `third_party/`). Choose a licence for the rest before publishing. This is a prototype for synthetic data; it is **not** a legal record and must not be used on real transactions.
