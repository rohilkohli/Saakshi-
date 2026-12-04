# Saakshi: project status

**As of 3 December 2026.** The hackathon prototype is due about **6 December 2026** (the event microsite says the prototype window is 30 Nov to 6 Dec; the real deadline will be on the prototype submission form, so check it). This file records everything done so far, what is still open, and what is **not** proven. It is written to be read cold: someone who has seen nothing else should understand the state of the project from this file alone. Sections 1 to 4 and 6 to 13 were brought up to date on 3 December, after the software fixes that came out of the 2 December research.

---

## 1. In one minute

**What it is.** Saakshi (साक्षी, "witness") is a voice agent for grain purchase centres in North India. The weighbridge operator speaks a sale in Hindi, Punjabi or English (often mixed). The agent reads it back to the seller in the numbers people actually say ("paanch sau"), the seller and the operator each confirm, rules run in code, and any exception (rate below the reference rate, moisture above the limit, weight that disagrees with the scale) waits for a supervisor. Every change goes into a hash-chained audit log. The official form remains the legal record; Saakshi is a record aid.

**Where it stands.**
- The whole system is built and tested (645 automated tests in the development environment, 617 on the SDK version the server image installs, 81 browser checks). The server **runs on Google Cloud** (Cloud Run, Vertex AI, Firestore); the 3 Dec revision `saakshi-00009-qlz` carries the fixes of 2 and 3 Dec (section 7a). The tools and pages merged later on 3 Dec (section 4.10: public receipt page, facts page, confirmation-speed view, volunteer kit and more) are in the repository but **not deployed**. The supervisor agent for Gemini Enterprise is **not deployed**.
- It has had its **first live voice sessions** (1 Dec): the Gemini Live model connected, called the tools correctly, and two sales went through voice confirmation and supervisor approval.
- The three things the organisers asked us to prove are **not yet proven**. Tooling for them exists; the real measurements have not been run.

**What comes next.** Prove (a) numeric accuracy in loud Hindi and Punjabi noise, (b) live supervisor approvals inside Gemini Enterprise, (c) two-party confirmation speed. A deep-research pass on 2 Dec produced a ranked, hour-by-hour plan for the four days left (section 7 and `docs/IMPROVEMENT_PLAN_2026-12-02.md`). What is left is mostly live work that only the owner can do (section 8, and the table in `docs/CODING_AGENT_PROMPTS.md`), plus optional tools that a coding agent can build from the ready-made prompts in that file.

---

## 2. Status at a glance

| Area | Status | Notes |
|---|---|---|
| Idea, submission deck, shortlisting | **Done** | Idea shortlisted; feedback received (section 3) |
| Deterministic sale engine, rules, audit chain | **Done, tested** | Decimal arithmetic, state machine, idempotent tools. Moisture bands and a paddy rule added 3 Dec; the three rates and the paddy moisture limit were checked against official documents on 3 Dec, the wheat moisture rule is not verified for 2026-27 |
| Gemini Live voice path | **Built, ran live once** | First sessions 1 Dec; SDK now pinned and config fallbacks reported honestly (3 Dec, deployed); accuracy, latency and cost under the protocol **not measured** |
| Natural spoken-number read-back (hi / pa / en) | **Built, deployed** | Fixed after the first live test; **not yet heard by a person again**; wording **not yet checked by a native speaker** |
| Native-speaker check of the Hindi and Punjabi words | **Tooling done, nobody has checked** | Review sheet, loader and status gate (3 Dec); needs a Hindi and a Punjabi speaker |
| Web app (voice, receipt, supervisor panel, trace, metrics) | **Done; 3 Dec version deployed** | Access code and supervisor key; browser checks pass. Consent and voice-AI notice added 3 Dec (deployed) |
| Spend guards (session, idle, daily caps) | **Done, deployed** | Real limits, not just alerts. Idle limit 90 s (live since 3 Dec); optional compression and optional end-after-sale are in the code and off |
| Persistence in Firestore + single-writer fencing | **Done, deployed, verified live** | Survives restarts; checked against the real service |
| Supervisor approval in the web panel | **Done** | Used on 1 Dec by the owner |
| Supervisor ADK agent for Gemini Enterprise | **Typed two-step approval built, tests pass; NOT deployed, NOT registered, never run on the platform** | Biggest open item for claim (b) |
| Evaluation harness and protocol | **Built, plumbing-tested** | Speaker-aware verdicts added 3 Dec. **No real model runs yet** (dev or test split) |
| 90% numeric accuracy in loud noise | **Not proven** | Needs dev run, freeze, test run, real volunteers |
| Live supervisor approvals in Gemini Enterprise | **Not proven** | Plus trial, app, probe agent, registration, 10 + 2 trials |
| Two-party confirmation speed | **Spread view built, not deployed; no human data** | Per-sale timing is logged. The view (median, p90, maximum, the two parts, voice against tap) and a report tool are in the repository (section 4.10); nobody has been timed |
| Deep research and improvement plan | **Done (2 Dec)** | Report and six note files in `docs/` |
| Software fixes from the plan | **Done (3 Dec); the server changes are deployed** | Section 7a |
| Prompts for coding agents | **Done (3 Dec); nine of the 14 tasks are built and merged** | `docs/CODING_AGENT_PROMPTS.md`, section 4.10 |
| Prompts for the owner-side work (cloud set-up, evidence runs, reviews, submission pack) | **Done (3 Dec)** | `docs/OWNER_SIDE_PROMPTS.md` |
| Tools and pages merged after the 3 Dec deploy (receipt page, facts page, speed view, volunteer kit, trial recorder, evidence formatter, deploy kit) | **Merged and tested offline; NOT deployed; never run with real people, the real model or Gemini Enterprise** | Section 4.10 |
| Demo video, submission pack, build-log post | **Not started** | After the proofs |

---

## 3. What the organisers asked us to prove

The shortlisting feedback asked the prototype to show:

1. **At least 90% numeric accuracy in loud Punjabi and Hindi mandi noise.**
   - *Have:* a scenario generator, a noise mixer, a synthetic-speaker pipeline, a runner that measures first-pass and final accuracy (and refuses a test run at a reduced Live config), and a protocol with the bars declared in advance (`docs/EVAL_PROTOCOL.md`). Since 3 Dec the pass rule allows for speakers: the verdict uses an interval on N divided by a design effect (never below 1.5, estimated from the operator voices), because a plain interval falsely clears 90% in 5 to 12% of runs with 10 speakers. The first-pass result gets its own verdict, and every report has a failures-allowed table and an accuracy-against-noise curve. All declared as dated deviations before any real result.
   - *Missing:* every real run. Also real volunteers (including speech raised in noise, the Lombard effect) and a native-speaker check of the Hindi and Punjabi number words (the review sheet and its loader exist in `docs/native_review/`, but nobody has used them).
   - *Honest status:* **not demonstrated**. No source gives a published figure for this model on Hindi or Punjabi numbers in noise, so only our own test can carry the claim. The honest result may be "not demonstrated": with about 120 loud synthetic sales, a system that truly scores 95% would pass the bar only about 44% of the time.

2. **Live supervisor approvals in Gemini Enterprise.**
   - *Have:* an ADK agent (`supervisor_agent/`) whose approvals take two typed steps that code checks (built 3 Dec). `request_approval` or `request_denial` decides nothing and returns a one-time phrase from the server (for example `APPROVE SK-0007 4821`); `confirm_decision` applies the decision only if the supervisor's own next message holds that phrase (same supervisor, same sale version, within two minutes, once). The agent has no parameter for the phrase, so text inside a sale cannot approve it. Also `list_pending_approvals`, `get_sale`, `daily_summary`, a diagnostic tool for the live probe (`SAAKSHI_PROBE=1`), and the older one-step tools with ADK's `require_confirmation` as `SAAKSHI_CONFIRM_MODE=platform`. A REST API on the server with a separate supervisor key; self-approval refused by the server; a ten-trial protocol (`docs/EVAL_PROTOCOL.md`, section 8). Tested offline only.
   - *Missing:* the Gemini Enterprise app, deploying the agent to Agent Runtime, registering it, and recording the trials. Two facts that decide the demo are in no document and are **still unknown**: whether Gemini Enterprise passes the supervisor's identity to the agent, and whether the agent's `user_content` holds only the supervisor's latest message (the typed check is safe only if it does). The probe tool answers both on day 1; platform mode is the fallback.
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
- **ADK agent** (`supervisor_agent/agent.py`, model default `gemini-3.8-flash`): identity taken from `tool_context.user_id` (then session state); the tools refuse to act when the platform does not say who the supervisor is. In `typed` mode (the default) `confirm_decision` has no parameter for the phrase: it forwards ADK's read-only `tool_context.user_content`, and fails closed when that holds no text. `platform` mode keeps the one-step tools with ADK's `require_confirmation` (the two cannot be combined on one tool, because ADK resumes a confirmed call with the confirmation response as the user message; from reading the ADK 2.15 source, not run against Gemini Enterprise). `SAAKSHI_PROBE=1` adds an administrator diagnostic (`probe_context`) for the day-1 checks. Loads with ADK's own loader and passes its tests. **Not deployed to Agent Runtime, not registered in Gemini Enterprise, and never run there.**
- **A fixed bug**: an approval id that named nothing used to fall back to "the latest pending sale", so a mistyped id could decide a different sale. It is now a not-found error.

### 4.7 Evaluation harness (`eval/`) and protocol (`docs/EVAL_PROTOCOL.md`)
- **Scenarios** (seeded): Hindi, Punjabi and Hinglish; rates and weights from realistic ranges; 70% clean, 10% each below-rate, over-moisture and scale-mismatch; 15% with a mid-sentence self-correction; rates spoken as natural numbers, in the "hundreds" style, or digit by digit. A unit test checks that the engine flags exactly the seeded violations.
- **Audio**: Gemini TTS voices for the speakers; procedural noise (quiet, market 10 dB, market 5 dB, TV 5 dB) mixed at a stated SNR on speech-active frames.
- **Runner**: real-time audio injection, a simulated seller that answers from the engine's state (with an optional miss rate), paired runs of the same audio under each protocol, a cost cap (`--max-usd`), resumable batches, a stand-in model with virtual time for plumbing tests.
- **Analysis**: Wilson intervals, exact McNemar test, paired bootstrap; verdicts PASS / INCONCLUSIVE / BELOW. Hypotheses declared before any result: **H1** closed loop reduces wrong committed records by at least 10 points against open loop; **H2** numeric accuracy per sale (all three numbers right) in three populations: quiet at least 95%, noisy at least 90%, loud at least 90%, judged on an interval that allows for speakers (3 Dec deviation: Wilson on N divided by a design effect estimated from the operator voices and never below 1.5; the plain verdict and a speaker-block bootstrap are printed beside it, with a warning below 8 voices); **H3** median turn latency at most 2.0 s and cost per receipt at most Rs 9; **H4** every seeded violation escalated, at most 10% false escalations. Every report also shows the first-pass verdict beside the final one, a failures-allowed table and an accuracy-against-noise curve, and at the top whether a native speaker has checked the Hindi and Punjabi words (with a warning not to report those results if not).
- **Read-back number fidelity** (replaced the earlier digit-only score): of the figures the record holds, the share the agent actually said, as numerals, number words or digits.
- **Status**: tested end to end against the stand-in model. **No dev or test run against the real model has been made.**

### 4.8 Google Cloud deployment (project `saakshi-920782`)
- **Cloud Run service `saakshi`**, region `us-central1`, one instance (min = max = 1), 1 CPU, 512 MiB, 60-minute request timeout, running as a dedicated service account. Live URL: https://saakshi-731134638234.us-central1.run.app (the page asks for the access code). Current revision: `saakshi-00009-qlz` (3 Dec); the previous one, `saakshi-00008-52g`, is the rollback.
- **Vertex AI** for the model (no API key stored anywhere). **Firestore** (`(default)` database, `us-central1`). **Secret Manager** holds `saakshi-access-code` and `saakshi-supervisor-key` (read them in the console: Security, Secret Manager, the secret, Versions, View secret value; **never commit them**).
- **Billing**: linked, with a budget alert of Rs 5,000 (an alert only; the actual caps are the app's own spend guards).
- **What is deployed**: revision `saakshi-00009-qlz` from 3 Dec. It carries the SDK pin, the honest config ladder, the cost caps (the live idle limit is now 90 seconds, was 5 minutes), the rules, the consent notice and the typed approval endpoints. Checked after the deploy: the page and its notices; access control (no code and no key both refused); the 1 Dec data restored without mismatches (2 sales, 43 audit entries); a scripted demo; the typed approval (self-approval refused, a confirm without a challenge refused, the issued phrase accepted and the sale committed, a repeat changed nothing); and the audit chain (74 entries, valid). **No live voice session has run on this revision yet.** The supervisor agent is deployed separately and has not been. To go back: `gcloud run services update-traffic saakshi --region us-central1 --to-revisions=saakshi-00008-52g=100`. Code merged into `main` after this deploy (section 4.10) is **not** on this revision; the next deploy should also set `SAAKSHI_PUBLIC_URL` (`docs/RUNBOOK.md` section 3).
- **Settings**: `SAAKSHI_BACKEND=vertex`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=us-central1`, `SAAKSHI_STORE=firestore`, `SAAKSHI_EXIT_WHEN_REPLACED=1`; the two secrets are mounted from Secret Manager.
- **Revisions on 1 Dec**: 1 to 4 deployed the first working version (in memory); 5 added Firestore and the spend guards; 6 added fencing, kept session records, supervisor-key help; 7 added session logging and fixed the zero-placeholder tool schema; 8 added the natural spoken-number read-back. Recipe: `docs/RUNBOOK.md`.

### 4.9 Review tooling and prompts for coding agents (3 Dec)
- **Native-speaker review** (`eval/review_sheet.py`, `docs/native_review/`): `export` writes a CSV and a printable page of about 340 rows (every Hindi and Punjabi number word 0 to 99, with the forms the author is least sure of marked; units, labels and flag sentences; six whole read-backs to read aloud; the consent text; the supervisor approve and deny words; and open questions about how people say 1.5, 2.5, three quarters and a rate). `check` shows what a returned sheet says. `apply` loads a finished 0 to 99 table for one language into `saakshi/numwords.py` and records the reviewer in `saakshi/numwords_review.json`, refusing blanks, SKIPs, multi-word or duplicate corrections and stale sheets. Until a reviewer is recorded, every evaluation report warns not to report that language's results. **Nobody has reviewed anything yet.**
- **Prompts for coding agents** (`docs/CODING_AGENT_PROMPTS.md`): a shared preamble with hard rules and the test commands for both environments, and 14 self-contained tasks (A1 to A5 tools for the three claims, B1 to B3 trust and packaging, C1 to C4 behaviour changes that wait for the dev run, D1 and D2 optional offline checks), a review prompt, a table of what is already done and a table of what only the owner can do. Nine of the 14 tasks are now built and merged (section 4.10).
- **Prompts for the owner-side work** (`docs/OWNER_SIDE_PROMPTS.md`): a shared preamble (secrets, ask before changing or spending, honest words) and 15 prompts for what an agent can only do with you: the organiser message (P1), Gemini Enterprise set-up, probe and the approval trials (P2, P3), the rules and native-speaker checks (P4, P5), the dev run, the freeze and the single test run (P6, P7), live microphone checks and volunteer sessions (P8, P9), the video, deck, posts and form text (P10 to P12), the deck-versus-build write-up (P13), the pre-submission audit (P14), and keys, cost and trial hygiene after judging (P15). Written against the code as it stands on 3 Dec; the prompts that need coding tasks A2, A3 or A5 say so; those three are now merged (section 4.10) but not deployed.

### 4.10 Software tasks merged after the 3 Dec deploy (not deployed)
Nine of the 14 tasks in `docs/CODING_AGENT_PROMPTS.md` (A1, A2, A3, A5, B1, B2, B3, D1, D2) were built on a separate branch, checked offline and merged into `main` on 3 Dec (merge commit `0bcca58`). On the merged code **635 tests pass in the development environment, 609 on the SDK versions the server image installs, and 65 + 15 browser checks pass.** **None of this is on the live revision `saakshi-00009-qlz`, and none of it has been run against the real model, on Gemini Enterprise or with real people.**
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

- **645 automated tests pass in the development environment** (google-genai 2.34 and the ADK) **and 617 on the SDK version the server image installs** (google-genai 3.6.1; the 28 supervisor-agent tests need the ADK, which holds the development environment to google-genai below 3). They cover the engine, the rules (including the moisture bands), the statistics cross-checked against scipy and statsmodels (including the speaker-aware interval), the Live bridge against a fake session built from the SDK's own types, the runner with virtual time, server REST and WebSockets, the store with a fake Firestore, read-back, number words, the review sheet, the typed approval (text rules, engine, HTTP, and agent flows including injection, no text, a pasted transcript and wrong codes), the supervisor agent, the public receipt and facts pages, and the offline tools merged later on 3 Dec (section 4.10).
- **Browser checks pass** (44 + 15), see 4.4.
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

## 8. Pending work

Legend: [x] done in the repository (not necessarily deployed), [~] partly done, [ ] not done. Items marked **(owner)** need the owner's accounts, money, microphone or other people. The rest can be built by a coding agent from `docs/CODING_AGENT_PROMPTS.md`.

### A. Must do to support the three claims (see the ten moves above)
- [ ] **(owner)** Gemini Enterprise: billing alert, APIs, 30-day Plus trial, global app, probe agent (who is the user? does `user_content` hold only the latest message? can the agent call our server and the model?). Ask the organisers the credit and format questions first (section 10).
- [~] Deploy the supervisor agent to Agent Runtime (update in place with `--agent_engine_id`) and register it. The typed two-step approval with a server-side single-use challenge is **built and tested offline**; the deploy script (`scripts/deploy_supervisor_agent.sh`), the connection check and the probe sheet (`docs/GE_PROBE_SHEET.md`) are merged (task A3, not run). **(owner)** to run them.
- [ ] **(owner)** Record 10 approval trials and 2 refusal trials (operator self-approval refused; an instruction hidden in a seller name ignored). The trial recorder (`eval/approval_trials.py`) and the extra demos are merged (task A5); the live server needs a redeploy for them.
- [ ] **(owner)** Dev run (about 24 scenarios, closed and open loop), read the failures, apply the decision rules, **freeze** (tag the code), then run the **test split once**.
- [ ] **(owner)** Real-people sessions with loudspeaker noise; measure accuracy and confirmation time together. The kit (`docs/VOLUNTEER_PROTOCOL.md`, `eval/human_cards.py`, `eval/human_import.py`) is merged (task A2).
- [~] Native-speaker check of the Hindi and Punjabi number words and read-back wording (an independent library disagreed with our Punjabi table on 34 of 100 words: a list to check, not proof of errors). The review sheet and loader are done. **(owner)** to send them to a Hindi speaker and a Punjabi speaker (`docs/native_review/README.md`).
- [x] A dated deviation in `docs/EVAL_PROTOCOL.md` and the matching change in `eval/analyze.py` for the speaker-aware interval, failures-allowed table, first-pass verdict and accuracy-versus-noise curve. (The tag at the freeze is still to be made.)

### B. Live-session fixes the research found
- [x] **Pin the SDK**: `requirements-server.txt` has exact pins (google-genai 3.6.1, the versions the first live tests ran on); `scripts/test_deployed_sdk.sh` tests on them.
- [x] Make the config ladder honest: it reports what was left out and the SDK version, and the runner refuses the test split above level 0. **(owner)** still to test `pa` against `pa-IN` on a live connection (`docs/DAY1_CHECKLIST.md`, item 1).
- [~] Mid-session `send_client_content` on Vertex (the greeting and state notes): the switch `SAAKSHI_MIDSESSION_TEXT` is built and the default is unchanged. **(owner)** to count polluted transcripts with each setting (`docs/DAY1_CHECKLIST.md`, 3b) and then change the default.
- [~] Cost caps: **the idle limit is deployed (3 Dec).** It is now 90 s (was 300 s). Compression (`SAAKSHI_COMPRESSION=1`, trigger 6,000 / target 3,000 tokens) and one Live session per sale (`SAAKSHI_END_AFTER_SALE_S`) are built and off by default until they have been tried live.

### C. Rules and data corrections
- [x] Moisture is a band, not a single limit (wheat: 12% base, 12 to 14% accepted at a discount, above 14% rejected, per a Food Corporation of India letter for RMS 2024-25; no 2026 change to moisture was found). Built; the cut percentages were read in the DFPD handbook for RMS 2024-25, and the 2026-27 letter was not found.
- [x] Paddy (MSP for 2026-27: common Rs 2,441; moisture 17% is news-supported, not read in an official letter) and a dated rules table with sources (`docs/RULES.md`). Paddy Grade A (Rs 2,461) is not modelled.
- [x] Wheat MSP: Rs 2,585 (RMS 2026-27) and Rs 2,610 (RMS 2027-28, picked with `SAAKSHI_RULES_DATE`), and paddy Rs 2,441, read in the Press Information Bureau releases of the Cabinet decisions on 3 Dec 2026 (`docs/research_notes/rules_verification_2026-12-03.md`).
- [ ] **(owner)** Read the official notifications and mark a row `verified` only for what you read. Ask the organisers which crop and season the demo should use (the current season in December is paddy; the default sale is wheat).

### D. Trust and compliance (lower priority, from the research)
- [x] Consent and AI-disclosure notice in English, Hindi and Punjabi before the microphone opens (no audio is stored; an in-memory transcript list exists). The Hindi and Punjabi wording awaits a native check.
- [~] Public receipt-verification page with QR and hash proof, labelled "not the J-form" (task B1), and a "Facts and sources" page (task B2): **built and merged, not deployed**; the receipt links and QR code need `SAAKSHI_PUBLIC_URL` at the next deploy. The receipt text stays a preview and is not sent.
- [~] Confirmation-speed view (median, p90, maximum, parts, voice against tap) with a typed-entry baseline (task A1): **built and merged, not deployed**; there are no human timings yet.

### E. Packaging
- [ ] **(owner)** Demo video (outline in `docs/RUNBOOK.md`), submission pack, LinkedIn build log tagged `#BuildwithGemini`. The evidence formatter (`eval/evidence.py`, sample output `docs/EVIDENCE.md`) is merged (task B3).
- [ ] **(owner)** Rotate the supervisor key before the demo, set `min_instances` only while recording, budget alert on, reminder to end the Gemini Enterprise trial before it bills.

### F. Deliberately not built now (and why)
Second live recogniser (no evidence it helps numbers; false alarms could outnumber catches), push-to-talk (only if the dev run shows false interruptions), speaker diarization (documented as unsupported for this model; weak for attributing a "yes"), real SMS or WhatsApp (needs DLT registration, 1 to 3 weeks), seller-phone confirmation (conflicts with "no smartphone for the farmer"), Workflow Builder approvals, A2A on Cloud Run (contingency only), self-hosted Indic ASR or Bhashini (proof-of-concept access only).

---

## 9. Known gaps, risks and things not verified

- **Live behaviour of the new read-back**: whether the model speaks the right language's script word for word, and whether it avoids turning words back into digits, is untested until someone speaks to it.
- **Gemini Enterprise specifics** (identity field, whether `user_content` holds only the supervisor's latest message, approval prompt rendering, trial quota, credit coverage): documented ambiguously; only a real session settles them. The typed approval has been tested only against a stand-in for the platform's inputs.
- **Number words are unaudited**: the same tables write the test script, the read-back and the scorer, so one wrong entry could hide itself. The review tooling is built and nobody has used it; every evaluation report says so at the top until a reviewer is recorded. Needs a native-speaker audit and an independent parser.
- **Numeric accuracy in noise**: no published figure; mandi noise level unmeasured (the nearest data point is a roadside average of 72.9 dB(A) at a Delhi mandi); Lombard-effect direction for this model unknown.
- **Cost per receipt**: about US$0.17 per two-minute session (upper bound) suggests the Rs 9 bar needs short, one-sale sessions with context compression. Check the real bill in Billing.
- **Credits**: not confirmed whether the hackathon credit covers Gemini Enterprise; free-trial subscriptions are not eligible for prepaid credits (Google release note, 5 Nov 2026).
- **Reference rates** were read in the Press Information Bureau releases of the Cabinet decisions on 3 Dec 2026 and are marked verified. The wheat moisture rule is not verified for 2026-27, the season start dates are assumptions and state relaxations are not modelled (`docs/RULES.md`); the official form is the legal record.
- **Sandbox limits**: this environment cannot open WebSockets, so all live voice testing needs a person.
- **Usage limits**: the account's 5-hour usage limit was hit twice on 2 Dec during research; plan heavy work around it.
- **Freeze rule**: after the freeze tag, `live_bridge.py`, `prompts.py`, `rules.py`, `config.py`, `readback.py`, `numwords.py` and `tools.py` must not change, because they decide what the test measures. The optional behaviour changes (group C in `docs/CODING_AGENT_PROMPTS.md`) have to be made before the tag.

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
| `tests/` | pytest suite (645 tests; 617 without the supervisor agent's) and `tests/ui/` Playwright browser checks (81) |
| `docs/` | `RUNBOOK.md`, `EVAL_PROTOCOL.md`, `DAY1_CHECKLIST.md`, `RULES.md`, `BUILD_RESEARCH.md`, `IMPROVEMENT_PLAN_2026-12-02.md`, `CODING_AGENT_PROMPTS.md`, `OWNER_SIDE_PROMPTS.md`, `VOLUNTEER_PROTOCOL.md`, `GE_PROBE_SHEET.md`, `EVIDENCE.md`, `research_notes/`, `native_review/` |
| `scripts/` | `test_deployed_sdk.sh`: runs the tests on the SDK versions the server image installs; `deploy_supervisor_agent.sh` (deploy kit for the supervisor agent; the probe switch is required) and `preflight_supervisor.py` (connection check that completes no decision) |
| `Dockerfile`, `requirements*.txt`, `.gcloudignore`, `NOTICE`, `third_party/` | deployment and attribution |

Size: about 5,800 lines of server and supervisor-agent code, 5,800 of evaluation code, 7,300 of tests (plus 250 of browser checks), 860 of browser code.

## 14. Attribution and licence note

Portions of the browser audio code are adapted from Google's Apache-2.0 `plain-js-python-sdk-demo-app` (see `NOTICE` and `third_party/`). Choose a licence for the rest before publishing. This is a prototype for synthetic data; it is **not** a legal record and must not be used on real transactions.
