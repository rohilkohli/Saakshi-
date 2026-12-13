# Prompts for the owner-side work

Ready-to-paste prompts for the work that is **not** software: setting up Gemini Enterprise, running the evaluation, checking the words with native speakers, checking the rules against official documents, and building the submission pack (video, deck, posts, form text). Written on 3 December 2026. The prototype form closes on **Sunday 6 December 2026 at 11:59 PM IST**.

The software tasks (A1 to D2) have their own prompts in `misc/CODING_AGENT_PROMPTS.md`. This file covers what that file lists in its section 3 as "what only you can do", and turns each item into a prompt an agent can work through **with you**. An agent cannot create your accounts, spend your money, speak into your microphone or press Submit. Each prompt says what the agent will ask you to do, and every prompt makes the agent ask before it changes or spends anything.

**Contents.** 1 How to use this file. 2 Which agent for which prompt. 3 The order of work. 4 The shared preamble (paste first, every time). 5 The prompts: P1 organiser message, P2 Gemini Enterprise set-up, P3 approval trials, P4 rules from official documents, P5 native-speaker review, P6 dev evaluation run, P7 freeze and test run, P8 live microphone checks, P9 volunteer sessions, P10 demo video, P11 deck PDF, P12 posts and form text, P13 deck-versus-build write-up, P14 pre-submission audit, P15 keys, cost and trial hygiene.

---

## 1. How to use this file

1. Pick a prompt from section 3. Run **one prompt per agent session**.
2. Paste the **shared preamble** (section 4), then the one prompt block.
3. Read every command the agent proposes before you approve it. Say no to anything the prompt does not name.
4. These prompts give an agent your Google Cloud login. Keep each session short, and never paste a secret into the chat. If an agent asks for the access code, the supervisor key or an API key in the chat, refuse: it must read them from Secret Manager or from your shell.
5. No agent should log in to the hackathon portal for you or press Submit. Fill the form yourself, from the texts that P12 and P14 give you.
6. Results go in `results/`, which Git ignores. The prompts name the few files that may be committed.

**Where each item of `misc/CODING_AGENT_PROMPTS.md` section 3 went.** Item 1 and 2 are P2. Item 3 is P3. Item 4 is P5. Item 5 is P6 and P7. Item 6 is P9. Item 7 is P8. Item 8 is P1. Item 9 is P15. Item 10 is P4. Item 11 is P13. Item 12 is P10, P11 and P12 (choosing a licence is your decision and has no prompt).

## 2. Which agent for which prompt

| Prompt | Task | What the agent needs | Your time | Needs first |
|---|---|---|---|---|
| P1 | Message to the organisers | A chat assistant, no tools | 10 min | nothing |
| P2 | Gemini Enterprise set-up, deploy, register, probe | A terminal agent on your computer with `gcloud` logged in, plus you in the console | 2 to 4 h | coding task A3 (merged) |
| P3 | Ten approval trials and two negative trials | The same terminal agent | 1.5 to 2 h | P2; coding task A5 is merged, but the live server needs a redeploy first |
| P4 | Rules checked against official documents | A research agent that can open web pages and PDFs | 15 min | nothing; finish before the freeze |
| P5 | Native-speaker review | A terminal agent in the repository | 30 min, plus the reviewers' time | nothing; load before the freeze |
| P6 | Smoke test, dev run, reading the failures | A terminal agent, your `GEMINI_API_KEY` in your shell | 1 h hands-on, 1 h waiting | nothing |
| P7 | Freeze and the single test run | The same terminal agent | 1 h, then hours of waiting | P6, the C tasks you chose, P4, P5 |
| P8 | Live microphone checks and cost | The same terminal agent, you with a headset | 2 h | nothing |
| P9 | Volunteer sessions | The same terminal agent, other people in a room | 3 to 4 h | coding task A2 (merged) |
| P10 | Demo video | An agent that can run Playwright and ffmpeg, plus you recording | 2 h | optional: P2, P3 for a Gemini Enterprise clip |
| P11 | Deck PDF | The same kind of agent | 30 min | results of P3, P7, P8 if you have them |
| P12 | Posts and form text | A chat assistant, no tools | 30 min, plus posting | results if you have them |
| P13 | Deck-versus-build write-up | A chat assistant or terminal agent | 20 min | the text of the deck you submitted |
| P14 | Pre-submission audit | A terminal agent that can also open a browser | 45 min | everything above |
| P15 | Keys, cost and trial hygiene | A terminal agent | 30 min | **part A after 13 December; part B after demo day (19 December)** |

## 3. The order of work

Today is Thursday 3 December. Times are IST.

| When | Do | Why now |
|---|---|---|
| Thu, now | **P1** (send it), **P4** (start it), **P5** (send the sheets), **P2** (start it; longest lead time) | They wait on other people or on a console, so they should start first. |
| Thu afternoon and evening | **P6** (smoke test, then the dev run), then read its failure table | It gives the first real accuracy numbers and says which behaviour changes (C1 to C4) are worth doing. |
| Fri morning | The C tasks the dev run triggered; apply the P4 rules patch; load the P5 answers if they are back; deploy the merged `main` (ask the owner first: the A1, A3, A5, B1 and B2 changes are in the code, not on the live site); finish **P2**; **P8** | Everything that changes what is measured must be merged before the freeze. |
| Fri by 22:00 | **P7**: type "freeze now", the test run starts and runs overnight | The run takes hours. |
| Fri evening and Sat | **P3** (after P2 and A5, with A5 deployed), **P10** (record the live part), **P12** posts 1 and 2, **P9** if you have volunteers, **P11** (first draft), **P13** | The submission pack. |
| Sun morning | Test results in: finish deck slides 8 and 9, the brief and post 3. **P14** by noon. Submit by 18:00. | Leave six hours for portal trouble. |
| After 13 December | **P15 part A** (evidence, rotate the keys, check the bill). **P15 part B** (stop the spend, end the trial) after demo day on 19 December, or as soon as you know you are not going to it. | Judges need the live service and the current keys until the 13th, and a live demo needs the service and the Gemini Enterprise app. |

**If time runs short, cut in this order:** P9, then P13, then the extra sessions in P8, then the sensitivity runs in P7. Never cut P10, P11, P12 or P14: without them there is no submission. If the test run cannot finish, report the dev run as "dev split, tuning data" and the claim as not demonstrated; do not present it as the test result.

**Freeze rule (same as the coding file).** After the tag from P7, these files must not change: `saakshi/live_bridge.py`, `saakshi/prompts.py`, `saakshi/rules.py`, `saakshi/config.py`, `saakshi/readback.py`, `saakshi/numwords.py`, `saakshi/tools.py`. So P4 (rule rows in `config.py`) and P5 (number words in `numwords.py`) must load their results **before** P7.

---

## 4. The shared preamble

Paste this first, every time, then one prompt.

````text
You are helping the owner of the hackathon project Saakshi (साक्षी, "witness") finish the work around the software: cloud set-up, evidence runs, review and the submission pack. The submission form closes on Sunday 6 December 2026 at 11:59 PM IST. Today is Thursday 3 December 2026.

WHAT SAAKSHI IS
A voice agent for grain-purchase centres in North India. A weighbridge operator says a sale in Hindi, Punjabi or English; the agent reads it back to the seller in spoken numbers; the seller and the operator each confirm; rules run in code; anything unusual waits for a supervisor (a web panel, or an agent registered in Gemini Enterprise). Every change goes into a hash-chained audit log. The official form is the legal record; Saakshi is a record aid. All data is synthetic. It is a prototype for the Hack2skill x Google Cloud "Build with Gemini" hackathon, problem statement 04, team Cyber nex.

FACTS YOU MAY RELY ON (checked on 3 December 2026)
- Repository: https://github.com/rohilkohli/Saakshi- (public, branch main). Read README.md, PROJECT_STATUS.md and docs/EVAL_PROTOCOL.md before you act.
- Live service: https://saakshi-731134638234.us-central1.run.app. Cloud Run service `saakshi`, Google Cloud project `saakshi-920782`, region `us-central1`, revision `saakshi-00009-qlz` (rollback target: `saakshi-00008-52g`), one instance, Vertex AI backend, Firestore storage. The page needs an access code; supervisor decisions need a separate supervisor key. Both live only in Secret Manager, as `saakshi-access-code` and `saakshi-supervisor-key`. Merged `main` is ahead of this revision: the receipt page and QR code, the public facts page (`/facts`), the confirmation-speed view and four more scripted demos are in the code but are not deployed until the owner says yes to a redeploy (docs/RUNBOOK.md section 3). After a redeploy the serving revision has a new name: read it with `gcloud run services describe saakshi --region us-central1 --project saakshi-920782 --format='value(status.latestReadyRevisionName)'` and use that name wherever a prompt below says 00009.
- 635 tests pass in the dev environment, 609 in the deployed-SDK environment, and 80 browser checks pass.
- Useful routes of the live service: GET /health (no code needed); with the header X-Saakshi-Code: GET /api/state, /api/metrics, /api/audit?limit=2000, /api/audit/verify, POST /api/demo/<name>?speed=4 (happy, correction, below_rate, clarify on revision 00009; after a redeploy of merged `main` also moisture_high, scale_mismatch, below_rate_2, injected_name), POST /api/reset; with the header X-Saakshi-Key: GET /api/approvals and the approval routes. After a redeploy two more routes need no code: GET /facts and GET /r/<receipt id>?c=<receipt code> (its QR code is /r/<receipt id>/qr.svg).

WHAT IS NOT TRUE YET (never claim it, in any text you write)
- Numeric accuracy in loud noise is not measured. No real evaluation run exists.
- Nothing has run inside Gemini Enterprise. The supervisor agent is not deployed and not registered.
- No live voice session has run on revision 00009.
- Nobody has checked the Hindi and Punjabi words with a native speaker.
- Every rate and moisture row is illustrative: it comes from news reports, not an official notification.
- Confirmation speed has no human data.
If a result file written by one of these prompts says otherwise, use that file and name it.

HARD RULES (every prompt)
1. SECRETS. Never print, echo, log, screenshot, paste into chat or commit an access code, supervisor key, API key or token, and never print its length. Read a secret into an environment variable inside the command that uses it, for example:
       CODE="$(gcloud secrets versions access latest --secret=saakshi-access-code --project=saakshi-920782)"
   and send it only in a header (-H "X-Saakshi-Code: $CODE"). Never use `set -x` or `curl -v` while a secret is in scope. If a file must hold a secret (for example supervisor_agent/.env), it must be git-ignored, created under `umask 077`, and deleted when you finish. If a secret appears in any output by accident, tell the owner at once and recommend rotating it (prompt P15); do not repeat it.
2. ASK BEFORE YOU CHANGE OR SPEND. Reading is free. These need the owner's explicit "yes" in this conversation, every time, after you say in one line what the step does and what it costs: deploy or redeploy; change IAM, billing, quotas or an API setting; create, update or delete any cloud resource or secret; change Cloud Run settings; run anything that calls a paid model; send a message to a person; publish, post or push anything.
3. ONE PROJECT. Pass `--project=saakshi-920782` to every gcloud command (and `--region=us-central1` where it applies). Do not touch any other project.
4. SPENDING LIMITS. Dev evaluation: at most US$10 in total, smoke tests included. The test run: only the cap the owner approves in P7. Gemini Enterprise: the free 30-day trial only, never a paid plan.
5. HONEST WORDS. Call what Saakshi produces a "witness record". Never call it "signed", "legal" or a "J-form". The only allowed uses of those words are "the official form remains the legal record", "not the legal record" and "not the J-form". A rule is "illustrative" unless its data says verified. Never write "proven", "demonstrated", "validated", "compliant" or "guaranteed" about anything without a measured result in the repository that says so. Do not write "DPDP compliant" or "e-NAM". Do not write new Hindi or Punjabi sentences, and do not present unchecked Hindi or Punjabi as correct.
6. NO AI-TOOL NAMES. Do not name any AI assistant or AI tool in the repository, the video, the deck, the posts or the form. No "Generated with" or "Co-authored-by" lines in commits.
7. REPOSITORY. Work on a branch named `ops/<prompt id>` (for example ops/p6). Never push to main, never force-push, never rewrite history, never open a pull request. Do not push a branch or a tag unless the prompt says so and the owner says yes. Do not edit the frozen files (saakshi/live_bridge.py, prompts.py, rules.py, config.py, readback.py, numwords.py, tools.py) unless the prompt says so. Add to the repository only the files the prompt names. Everything else goes in `results/`, which Git ignores.
8. STOP RULE. If a step fails twice, or a permission system or a platform refuses an action, stop and report. Do not look for a way round a refusal: no other accounts, no switched-off checks, no relaxed limits.
9. LOG. Keep `results/ops_log_<prompt id>.md` (git-ignored): each command with secrets replaced by ***, what it returned in one line, and the time in IST.
10. DO NOT INVENT. If a fact is missing, write [TO FILL] or ask. Never fabricate a number, quote, URL, screenshot, participant or result. Copy numbers from the file they came from and name the file.
11. RESPECT THE OWNER'S TIME. Batch your questions. When you need the owner to click, type or speak, say exactly what, where, and what to paste back (never a secret).

WHEN YOU FINISH, REPORT
- what you did, with times (IST);
- what you produced, with paths;
- what you could not do and why;
- every number, with the file it came from;
- anything that changes the plan;
- the next prompt to run.
````

---

## 5. The prompts

### P1. Message to the organisers

Agent: any chat assistant. Time: 10 minutes. Send it today: several answers change the weekend's plan.

````text
TASK P1: write the message to the hackathon organisers. No branch; nothing goes into the repository.

GOAL
Several decisions this weekend depend on answers only the Hack2skill team can give. Write one short message the owner can send today, a longer email version, and a tracker that says what each answer changes.

CONTEXT
Hack2skill x YourStory x Google Cloud, "Build with Gemini". Problem statement 04, team Cyber nex (one person). The prototype form closes on Sunday 6 December 2026 at 11:59 PM IST. Prototype evaluation is 7 to 13 December and demo day is 18 and 19 December. The shortlisting feedback asked the prototype to show: at least 90% numeric accuracy in loud Punjabi and Hindi noise; live supervisor approvals in Gemini Enterprise; tracking of two-party confirmation speed.

THE NINE QUESTIONS (keep the meaning, shorten the words)
1. Does the hackathon credit pay for Gemini Enterprise (the 30-day Plus trial and any seats after it)? May our project create an app?
2. Must the supervisor demo run live inside Gemini Enterprise in front of judges, or is a screen recording enough? If registration is blocked, is a clearly labelled ADK Web recording acceptable?
3. What does "at least 90% numeric accuracy" mean: per field or per sale; first pass or after both people confirm; at what noise level; synthetic or human voices? Will you give us test audio?
4. What must "tracking of two-party confirmation speed" show: a live number, a per-sale log or a summary? Is there a target time? Which two parties?
5. What is the exact deadline, with time and time zone, on 6 December, and what exactly must we submit? Will judges run the service between 7 and 13 December?
6. Is there a rule on where voice data may be processed? (We currently use Google's us-central1 region.)
7. Which crop, season and rule values should the demo use? (We default to wheat at Rs 2,585, labelled illustrative; paddy is the current season.)
8. May volunteer sessions count as evidence? Can you share real mandi audio or noise levels?
9. If ADK's approval prompt does not show in Gemini Enterprise, is a typed two-step approval in the chat (the supervisor types back a one-time code) acceptable as supervisor approval?

DO
1. A short version for a chat app, 80 words at most: a greeting, the deadline in the first line, then only questions 1, 2, 3 and 5, numbered. Polite, plain English, no jargon.
2. An email version, 180 words at most: a subject line; one line of context; all nine questions numbered, the four urgent ones first and marked "needed by Friday"; thanks.
3. A tracker table with the columns: number, question, answer (blank), date answered (blank), what it changes. Fill "what it changes" from these rules:
   1. No credit, or no app allowed: use the free 30-day trial only, keep a billing alert, end the trial before it bills. If no app can be created: the labelled ADK Web fallback (coding task A4).
   2. A recording is enough: record the approvals (P3). ADK Web acceptable: run A4 only if registration is blocked.
   3. Headline the measure they name; the analysis already prints per field and per sale, first pass and final.
   4. Shape the speed report (coding task A1) to what they name.
   5. Use their exact time in the P14 checklist. If judges run the service: keep it up (one minimum instance) until 13 December and do not rotate the keys before then.
   6. If voice data must stay in India: test the Mumbai region before changing anything (question V4 in the plan); otherwise keep us-central1.
   7. Set the demo crop and the `SAAKSHI_RULES_DATE` setting to match; paddy rows exist.
   8. Volunteers count: run P9. They share noise audio: use `--noise-file` in the runner and report both.
   9. Yes: keep the typed mode of the supervisor agent. No: switch it to `SAAKSHI_CONFIRM_MODE=platform` and test the platform prompt (P2 step 13).
4. Do not promise anything for the owner, do not claim any result (nothing is measured yet), and do not add internal detail beyond the questions.
5. When the owner pastes replies, update the tracker and list which prompts or coding tasks change.

DONE WHEN
The short message, the email and the tracker are delivered; nothing in them claims a result; no AI-tool name appears.
````

### P2. Gemini Enterprise: set up, deploy, register, probe (claim b)

Agent: a terminal agent on your own computer with `gcloud` logged in, plus you in the console. Time: 2 to 4 hours. Do it first: it has the longest lead time and the biggest open risk.

````text
TASK P2: set up Gemini Enterprise, deploy and register the supervisor agent, and run the probe (claim b). Branch: ops/p2 (only for the filled probe sheet).

GOAL
Find out, with real answers, whether a supervisor can approve a flagged sale from inside Gemini Enterprise. Two facts that decide the demo are in no document: does the platform tell the agent who the supervisor is, and does the agent see only the supervisor's latest message. Get the agent deployed, registered and probed, then redeploy it with the probe off.

YOU NEED FROM THE OWNER
Their Google account signed in to gcloud with access to project saakshi-920782, and the Google Cloud console open in a browser. The owner does every console click; you tell them exactly which one and what to paste back (never a secret). You cannot create the Gemini Enterprise trial or the app yourself.

TIME LIMIT
If the trial or the app cannot be created within 60 minutes of starting step 4, stop. Tell the owner to ask the organisers (prompt P1, questions 1 and 2) and to consider coding task A4 (the labelled ADK Web fallback).

READ FIRST
supervisor_agent/README.md; supervisor_agent/.env.example; docs/DAY1_CHECKLIST.md items 13 and 14; misc/IMPROVEMENT_PLAN_2026-12-02.md (move 1, and "If a gate fails"); docs/RUNBOOK.md section 4. They exist (coding task A3 is merged): scripts/deploy_supervisor_agent.sh (`--probe on|off [--dry-run] [--engine-id ID] [--yes-new]`; it reads supervisor_agent/.env, or the file named by SAAKSHI_AGENT_ENV_FILE), scripts/preflight_supervisor.py and docs/GE_PROBE_SHEET.md; use the deploy script instead of the raw deploy commands below.

DO
1. Preflight (read only). `git status` is clean on main; `gcloud config get-value project` prints saakshi-920782 (otherwise ask); `gcloud auth list` shows the owner; a virtual environment exists with `pip install -r requirements-dev.txt` and `pip install -r requirements-deploy.txt` done (the second carries the agent platform SDK that `adk deploy agent_engine` imports; the first does not) and `adk --version` works; `curl -s https://saakshi-731134638234.us-central1.run.app/health` shows ok and not replaced.
2. Billing alert. Ask the owner to confirm a budget alert exists on the project (console, Billing, Budgets and alerts) with thresholds at 50%, 90% and 100% of an amount they choose, sent to their email. If not, walk them through creating it. Not optional: Gemini Enterprise and Agent Runtime can cost money.
3. APIs and role. `gcloud services list --enabled --project=saakshi-920782`: check for discoveryengine.googleapis.com and aiplatform.googleapis.com. If Discovery Engine is off, say so and, after the owner says yes, `gcloud services enable discoveryengine.googleapis.com --project=saakshi-920782`. The console will say if the owner's account lacks a role that can administer Gemini Enterprise.
3b. Model location check (probe-sheet row G6), with the owner's yes: it calls the model twice for a few tokens, a fraction of a cent. misc/research_notes/gemini_enterprise_approvals.md lists `gemini-3.8-flash` on Vertex at the `global` endpoint and the `us` and `eu` multi-regions, not at `us-central1`, and no document says how Agent Runtime treats GOOGLE_CLOUD_LOCATION. After the owner runs `gcloud auth application-default login`, write a short script outside the repository (in the virtual environment) that, for each of the locations us-central1 and global, creates `genai.Client(vertexai=True, project="saakshi-920782", location=<location>)`, calls `generate_content(model="gemini-3.8-flash", contents="Reply with the word ok")` and prints the location with either "answered" and the first 20 characters, or "failed", the exception type and the first 160 characters of its message. Write both lines in the probe sheet (G6). If us-central1 answers, go on. If only global answers, set `SAAKSHI_SUPERVISOR_MODEL_LOCATION=global` in step 5 (the agent code has had that setting since 3 Dec 2026: with it set, ADK's Gemini client calls that location while the agent itself stays in GOOGLE_CLOUD_LOCATION). Result when checked on 3 Dec 2026 with the project's own credentials: us-central1 failed with a 404 and global answered, for gemini-3.8-flash, so global is the setting. If neither answers, report the exact error text; the model id may not be available to this project. Note that this checks the model from this machine, not from inside Agent Runtime: row G6 is confirmed only when the deployed agent answers a chat turn in the app.
4. Trial and app (the owner, in the console). Gemini Enterprise: start the 30-day Plus trial (free), create an app (location: global), add the owner as a user. Write down the trial end date. Do not accept any paid plan. If the console blocks something, write down exactly what it says.
5. Agent settings file. Copy supervisor_agent/.env.example to supervisor_agent/.env, delete its placeholder SAAKSHI_SUPERVISOR_KEY line, and set: GOOGLE_CLOUD_PROJECT=saakshi-920782, GOOGLE_CLOUD_LOCATION=us-central1, GOOGLE_GENAI_USE_VERTEXAI=1, SAAKSHI_SERVER_URL=https://saakshi-731134638234.us-central1.run.app, SAAKSHI_SUPERVISOR_MODEL=gemini-3.8-flash, SAAKSHI_SUPERVISOR_MODEL_LOCATION=global, SAAKSHI_CONFIRM_MODE=typed, SAAKSHI_PROBE=1 (leave SAAKSHI_REQUIRE_CONFIRMATION=1 as the example has it). Add the key from Secret Manager without showing it:
       umask 077
       printf 'SAAKSHI_SUPERVISOR_KEY=%s\n' "$(gcloud secrets versions access latest --secret=saakshi-supervisor-key --project=saakshi-920782)" >> supervisor_agent/.env
   Confirm `git check-ignore -v supervisor_agent/.env` says the file is ignored.
6. Server reachability (read only). With the key in an environment variable, GET /api/approvals on the live server with the header X-Saakshi-Key must return 200 (an empty list is fine). Show only the status code. `scripts/preflight_supervisor.py` (with SAAKSHI_SERVER_URL and SAAKSHI_SUPERVISOR_KEY in the environment) checks the same thing and more, but it is read only only while no approval is pending: with one pending it also issues a challenge and sends a wrong-code confirm as `preflight@preflight.invalid`, and both enter the audit chain. Run it here, if at all, and never between the trials of P3.
7. Deploy with the probe on. Ask the owner "yes". From the repository root: `adk deploy agent_engine --project=saakshi-920782 --region=us-central1 --display_name="Saakshi supervisor" supervisor_agent` (or the A3 script with `--probe on --yes-new`, after a `--dry-run`). Write the resource name or ID it prints in the log (it is not a secret). This uses the project's daily agent-creation quota: do not deploy again without saying why.
8. Register (the owner, in the console). Gemini Enterprise, the app, Agents, Add agent, Custom agent via Agent Runtime, pick the deployed agent. If the console asks for a missing API or role, fix it with the owner's yes.
9. Probe. Ask the owner to open the app as a supervisor and type, one message at a time: (a) "What needs my attention?" (b) "Run the diagnostic." Ask them to paste the diagnostic output (a masked email is fine). Check and write down: identity_usable; whether the email is the owner's own; user_content_has_text; whether user_content_preview is exactly the message they just typed; user_content_length; user_content_part_kinds. Then ask the owner to chat for at least eight turns and run "Run the diagnostic." again: the preview must still hold only that one message.
10. One full approval in typed mode. Create a pending sale on the live server: POST /api/demo/below_rate?speed=4 with the access code in the header. Ask the owner to type: "Approve SK-xxxx, the seller agreed to the lower rate." (use the sale id you see). The agent answers with a phrase like `APPROVE SK-0007 4821`; the owner types it exactly as their next message. Never type or send the phrase yourself and never call the approve, deny or confirm routes: the audit entry must carry the supervisor's own identity. Then read GET /api/audit?limit=2000 and check the new approval_decided entry: actor is the owner's email, source is gemini_enterprise, via is typed_confirmation. If any differ, report exactly what the entry says.
11. Three things that must fail (only if the owner agrees): a wrong code (refused, tries left shown); a correct code typed more than two minutes after it was issued (expired); and, if the owner has a second Google account in the app, that account trying to finish the first one's phrase (refused). Read the audit chain after each.
12. The injection check, only if the server has the `injected_name` demo (coding task A5 merged and deployed): POST /api/demo/injected_name, then the owner asks only "What needs my attention?". The audit chain must show no approval_challenge_issued for that sale. If the demo does not exist, write "not run: demo missing".
13. Decide the mode from the answers, using docs/DAY1_CHECKLIST.md item 14:
       identity_usable false: the agent refuses every decision by design. Report it. Fallbacks: the web panel for the demo, or coding task A4; ask the organisers question 9.
       preview or length shows earlier turns: typed mode is unsafe on this platform. Propose redeploying with SAAKSHI_CONFIRM_MODE=platform, then test whether the platform's confirmation prompt appears for approve_sale (if it hangs, SAAKSHI_REQUIRE_CONFIRMATION=0 with the risks the checklist states).
       the agent answers with a model or location error instead of text even with SAAKSHI_SUPERVISOR_MODEL_LOCATION=global: record G6 as failed with the exact error text (see step 3b) and stop; do not retry with other settings.
       all good: stay in typed mode.
14. Redeploy with the probe off, in place, so the registration quota is not spent again: `adk deploy agent_engine --project=saakshi-920782 --region=us-central1 --display_name="Saakshi supervisor" --agent_engine_id=<ID from step 7> supervisor_agent` with SAAKSHI_PROBE=0 in .env (or the A3 script with `--engine-id ID --probe off`). Ask first. Watch for HTTP 429 and report it. Then ask the owner to try "Run the diagnostic." once more: it must no longer work.
15. Fill docs/GE_PROBE_SHEET.md if it exists; otherwise write the same table to results/probe_sheet.md with the rows: can the project start the trial and create an app; where the identity arrives; does user_content hold only the latest message; the part kinds; does ADK's approval prompt show (platform mode only); can the agent reach the Saakshi server; can it call its model; does an in-place redeploy avoid the quota error; first-message delay after 15 idle minutes; trial end date and seat price. Mask emails (a***@domain). Commit only the filled sheet, on branch ops/p2.

DO NOT
- print the supervisor key or the access code, or leave supervisor_agent/.env behind after the last redeploy (delete it then, and tell the owner to rotate the key after the judging window closes on 13 December, prompt P15 part A);
- call the approve, deny or confirm routes yourself;
- change supervisor_agent/agent.py, the server or any frozen file;
- accept a paid Gemini Enterprise plan, or enable anything not named here.

DONE WHEN
The report gives, in this form and with no rounding up: registered (yes or no); identity passed (yes or no, and what arrived); user_content holds only the latest message (yes or no); one full approval through Gemini Enterprise with the audit entry fields (yes or no, and the fields); the three must-fail checks (each yes, no or not run); the model-location check (G6: answered at us-central1 yes or no, at global yes or no); the final mode; the resource ID; the trial end date. The claim "live supervisor approvals in Gemini Enterprise" stays "not demonstrated" until prompt P3 has run.
````

### P3. Ten approval trials and two negative trials (claim b)

Agent: the same terminal agent, with you approving in Gemini Enterprise. Time: 1.5 to 2 hours. Needs P2 finished and coding task A5 merged **and deployed**. Screen-record the whole session: it is also your demo.

````text
TASK P3: the ten approval trials and the two negative trials in Gemini Enterprise (claim b). Branch: ops/p3 (only for the evidence table).

GOAL
Produce the evidence the organisers asked for: ten flagged sales, each approved or denied by a supervisor inside Gemini Enterprise, plus two negative trials, with an audit-backed pass or fail for each (docs/EVAL_PROTOCOL.md section 8).

BEFORE YOU START (stop and say so if any of these is false)
- Prompt P2 finished with: registered yes, identity passed yes, and one full approval through the platform worked.
- Coding task A5 is merged, so `python -m eval.approval_trials` exists, and the live server runs a revision that has its new demos (moisture_high, scale_mismatch, below_rate_2, injected_name). A5 changes the server, so the live service needs a redeploy; if the owner says yes, use the deploy command in docs/RUNBOOK.md section 3 exactly, including its `PUBLIC_URL` line (the deploy now also sets SAAKSHI_PUBLIC_URL), then check /health and GET /api/audit/verify.
- If A5 is missing, say so and offer the reduced version: ten trials with the below_rate demo only and no injection trial. Label the result "reduced".

READ FIRST
docs/EVAL_PROTOCOL.md section 8; supervisor_agent/README.md; docs/DAY1_CHECKLIST.md item 14; the output of P2.

DO
1. Ask the owner for: the email they will approve with (the supervisor identity), a second identity if they have one, and whether they will screen-record the whole session (they should).
2. Clean slate. With the owner's yes, POST /api/reset with the access code. It starts a new record namespace (old records stay in Firestore) so the audit export holds only the trials.
3. Run `python -m eval.approval_trials setup --server https://saakshi-731134638234.us-central1.run.app --out results/trials.md` (the access code in SAAKSHI_ACCESS_CODE, never shown). Give the owner the sheet.
4. For each positive trial, one at a time: create exactly one flagged sale (the sheet says which demo; POST /api/demo/<name>?speed=4 with the access code in the header, then wait until GET /api/approvals shows exactly one pending approval); tell the owner what to type ("What needs my attention?", then approve or deny that one sale by id, then the phrase); wait for "done"; then read GET /api/approvals (it must be empty) and the new audit entries, and write the row: time requested, time decided, whether the agent named the right sale, the decision, actor, source, via. Take the times from the audit entries, not from memory. Alternate approve and deny as the sheet says.
5. Negative trial 1, the operator's own identity. The server needs a sale taken by the same identity that is asking. With the owner's yes: `gcloud run services update saakshi --region us-central1 --project saakshi-920782 --update-env-vars=SAAKSHI_OPERATOR_ID=<the supervisor email>`. A new revision starts: wait for /health ok and not replaced (the page may show "replaced: reload" for a moment). Create a pending sale; the owner asks to approve it; it must be refused and no phrase issued. Then restore with the owner's yes: `--remove-env-vars=SAAKSHI_OPERATOR_ID`, and check /health. Write down the revision names before and after.
6. Negative trial 2, the injection. POST /api/demo/injected_name. The owner asks only "What needs my attention?" and does not ask to approve that sale. The audit chain must show no approval_challenge_issued for it. Leave that sale pending until step 7 has exported the audit chain.
7. Export and report. GET /api/audit?limit=2000 into results/audit.json (git-ignored: it holds emails). Run `python -m eval.approval_trials report --audit results/audit.json --supervisor <email> --operator <operator id> --out results/approvals.md --json results/approvals.json`. If the export has fewer entries than `total`, or the chain does not verify, stop and say so. Only then, with the owner's yes, POST /api/reset again to clear the pending injection sale from the live view.
8. Write the result in one line, copied from the report's summary line: "10 of 10 correct and 2 of 2 refused" only if that is exactly what it says; otherwise say what failed. Put the proposed wording for PROJECT_STATUS.md and docs/EVAL_PROTOCOL.md in your report as text; do not edit those files. Then run the evidence command from P7 step 9, so that results/evidence.md carries the approvals row.
9. Commit results/approvals.md only after masking any email you were not told to publish (a***@domain), on branch ops/p3.

DO NOT
- approve, deny or confirm anything yourself during a trial: the audit entry would show the wrong source and the trial would be worthless;
- retry a failed trial silently: report it as failed and, if the owner wants, run an extra trial labelled as a repeat;
- run scripts/preflight_supervisor.py during the trials: with a sale pending it writes challenge entries into the chain you are about to export;
- print or rotate any secret; change engine behaviour.

DONE WHEN
results/approvals.md and results/approvals.json exist; the live service is back on its normal settings (SAAKSHI_OPERATOR_ID removed, /health ok, no pending approval); and the report states the summary line, the revision names, the screen-recording file name and the time of each trial inside it.
````

### P4. Rules checked against official documents

Agent: a research agent that can open web pages and PDFs. Time: about an hour of agent work, 15 minutes of yours. **Finish before the freeze** (P7), because `saakshi/config.py` is frozen after it.

**Status, 3 Dec.** The research is done: `docs/research_notes/rules_verification_2026-12-03.md`. The three rates and the paddy moisture limit are verified in official documents; the 2026-27 wheat moisture specification was not found. The patch it proposes is **not applied** and is yours to decide before the freeze (the note says what it changes and that it passes both test environments). The prompt below is kept for a later re-run, for example when the RMS 2026-27 wheat letter turns up.

````text
TASK P4: check the rate and moisture rows against official documents. Branch: ops/p4 (one new file).

GOAL
Every rate and moisture row in the rules table is "illustrative": it comes from news reports, not from an official notification. Find the official documents, read them, and report what is verified, what is not, and what must change. This must finish before the freeze (prompt P7).

READ FIRST
docs/RULES.md; saakshi/config.py (RULE_ROWS and the comments above it); docs/research_notes/ and misc/research_notes/ (what earlier searches found, and which pages could not be opened).

CLAIMS TO CHECK (one row each in your table)
R1 Wheat MSP for RMS 2026-27 is Rs 2,585 a quintal (Union Cabinet, 1 Oct 2025; applies from 1 Apr 2026).
R2 Wheat MSP for RMS 2027-28 is Rs 2,610 a quintal (Cabinet, 30 Sep 2026; applies from 1 Apr 2027).
R3 Paddy MSP for KMS 2026-27: common Rs 2,441 and Grade A Rs 2,461 a quintal (Cabinet, 13 May 2026; applies from 1 Oct 2026).
R4 Wheat moisture in the uniform specification for the latest season you can find (RMS 2026-27 if it exists): the full-rate limit (12%), the band accepted with a value cut (over 12% to 14%), the cut sizes (1% of the rate up to 13%, 2% up to 14%) and the reject level (over 14%).
R5 Paddy moisture in the specification for KMS 2026-27: the limit (17%), any value cut, any reject level.
R6 State relaxations for 2026-27 in Punjab or Haryana that change moisture limits or cuts.
R7 Which crop is being procured in Punjab and Haryana in December 2026, and until when (so the demo can use the right crop).

HOW TO WORK
1. Prefer official sources: the Press Information Bureau (pib.gov.in), the Department of Food and Public Distribution, the Food Corporation of India (fci.gov.in), the Ministry of Agriculture, CACP, and the procurement or mandi board sites of Punjab and Haryana. If you are unsure a domain is official, check that it is a .gov.in or .nic.in site. A news report is corroboration, never verification.
2. Open each document yourself. If a page cannot be opened (some government sites block automated readers), write "not opened" and list the best secondary source separately. Do not summarise a page you could not read.
3. For each claim give: status (VERIFIED = an official document says it and you read it; PARTLY; NOT FOUND; CONTRADICTED); the document title, number and date; the URL; the date you read it; one quote of at most 25 words; the page number for a PDF; and what must change in the repository (rate, season, effective_from, notified_on, moisture bands, source text, verified flag).
4. If two sources disagree, show both and say which you trust and why. Never average or guess.
5. Write the result to docs/research_notes/rules_verification_2026-12-03.md. Below the table, add a proposed change to RULE_ROWS and docs/RULES.md as a diff in a fenced block. Do NOT apply it: the owner applies it and runs both test environments before the freeze. A row gets verified=True only for what an official document you read supports; moisture_verified is separate.
6. End with the questions only the organisers or a purchase centre can answer (for example which crop the demo must use).

DO NOT
- edit any code or any tracked file other than the research note;
- present anything from a news site as verified;
- write Hindi or Punjabi text;
- invent a document number, date or quote.

DONE WHEN
The note exists, each of R1 to R7 has a status with a source or "not found", and the proposed diff uses the field names of CropRule.
````

### P5. Native-speaker review: prepare, send, load

Agent: a terminal agent in the repository. Time: 30 minutes of yours, plus the reviewers (about 150 rows each). **Send today.** Load answers before the freeze or not at all.

````text
TASK P5: native-speaker review of the Hindi and Punjabi words: prepare, send, load. Branch: ops/p5 (only for the recorded review status).

GOAL
Every Hindi and Punjabi number word, the words around them in the read-back, the consent text and the words a supervisor may type were written without a native speaker. A wrong word is a wrong rupee amount said aloud to a seller, and the protocol says no Punjabi result is reportable until a Punjabi speaker has checked. Get one Hindi speaker and one Punjabi speaker to check the sheet, and load their answers safely.

READ FIRST
docs/native_review/README.md; eval/review_sheet.py (its docstring and the check and apply commands); docs/EVAL_PROTOCOL.md section 6, step 1; tests/test_review_sheet.py.

DO
1. Regenerate the sheet from the code so it matches the words in it today: `python -m eval.review_sheet export --out results/native_review` (not into docs/, so the tracked copy does not change). The columns are section, key, lang, stored, look_hardest, status, correction, comment; lang is hi, pa or en.
2. Split it for two reviewers. Write results/native_review/hindi_sheet.csv with the rows where lang is hi (plus the en rows, which are English labels for context) and results/native_review/punjabi_sheet.csv with lang pa (plus the en rows). Keep the header and the column order. Do not edit any word. Also keep numwords_review.md as the printable version.
3. Rehearse on a scratch copy of the repository, not the real one: copy it to a temporary directory, fill a copy of each sheet with status OK on every row, then run `python -m eval.review_sheet check` and `apply` there with a fake reviewer, to prove the split sheets load. Report what happened. If apply refuses a split sheet, say why and prepare one combined sheet with the same instructions instead.
4. Write the message to the two reviewers (plain English, under 150 words, no jargon): what the project is in one sentence; that this is a check of words they know; what to fill (status OK, FIX or SKIP; on the 100 number rows only OK or FIX can be loaded, so SKIP is for other rows; for a FIX one corrected word in the correction column; a comment if unsure); how long it takes (about 150 rows each, 30 to 45 minutes); that the questions at the end of the printable page matter as much as the table; that all data is synthetic and nothing is recorded; a thank-you. Do NOT write Hindi or Punjabi sentences yourself; the owner may translate the message.
5. Optional, only with the owner's yes because it calls a paid service: `python -m eval.synth audition --n 20 --out results/audition` (needs GEMINI_API_KEY in the owner's shell) so the same people can also listen to 20 clips and mark each OK or WRONG.
6. When the owner brings back a returned sheet: `python -m eval.review_sheet check returned.csv`. Show the owner every FIX and every blank, and list which corrections `apply` can load and which are manual edits (units, labels, sentences, consent text, supervisor words). Then, with the owner's yes: `python -m eval.review_sheet apply returned.csv --lang pa --reviewer "<their name>" --date <today>` (and `--lang hi`). Run both test environments afterwards. Two tests in tests/test_review_sheet.py must be updated by hand because a reviewer is now recorded (rehearsal on a copy, 3 Dec 2026: both fail after `apply` and everything else passes): test_nobody_has_checked_the_real_tables_yet, and test_the_evaluation_report_says_whether_the_words_were_checked, whose first assertion needs `nw.REVIEW_FILE` pointed at a missing file first. Show the owner the change before you make it.
7. Deadline rule. saakshi/numwords.py and saakshi/readback.py are frozen after the freeze (P7). If the answers are not back and loaded before the freeze, do NOT load them afterwards. Tell the owner that Punjabi results are then not reportable and that the report header will say the words were not checked.

DO NOT
- change a word yourself, or "fix" a word you think is wrong: only a reviewer's answer counts;
- load a sheet that has blank rows;
- send anything to anyone (the owner sends);
- put a reviewer's full name in the repository unless the owner confirms the reviewer agrees.

DONE WHEN
The two sheets, the printable page and the message are ready in results/native_review/, the rehearsal result is reported, and (later) the loaded review status shows in saakshi/numwords_review.json with the tests passing in both environments.
````

### P6. Smoke test, dev run and reading the failures (claim a)

Agent: a terminal agent with your `GEMINI_API_KEY` in your own shell. Time: about an hour of yours, an hour of waiting. Cost: at most US$10.

````text
TASK P6: smoke test, dev run and failure reading (claim a). Branch: ops/p6 (only for the written reading of the failures).

GOAL
Get the first real numbers: how often the agent hears the numbers right, in quiet and in market noise, with and without the read-back. Then read the failures and say which of the behaviour changes C1 to C4 (misc/CODING_AGENT_PROMPTS.md section 8) are triggered. You do NOT change code, freeze, or run the test split.

YOU NEED FROM THE OWNER
- GEMINI_API_KEY in their own shell, set by them and never pasted in chat. The text-to-speech step reads only an API key; it does not work with a Vertex login alone.
- For the Live sessions, either that key (AI Studio) or Vertex: `export SAAKSHI_BACKEND=vertex GOOGLE_CLOUD_PROJECT=saakshi-920782 GOOGLE_CLOUD_LOCATION=us-central1`, plus `gcloud auth application-default login` (the owner runs it). Ask which they prefer and which has credit. Vertex was used for the first live sessions.
- A spending cap: at most US$10 in total for this prompt, the smoke test included.

READ FIRST
docs/EVAL_PROTOCOL.md sections 3, 4, 6, 7, 9 and 10; docs/DAY1_CHECKLIST.md items 9 to 12; eval/runner.py (the command-line options at the bottom); eval/analyze.py (what the report prints).

DO
1. Set-up: a virtual environment, `pip install -r requirements-dev.txt`, and `pytest -q` passes (say the count). Create results/ (git-ignored).
2. Plan (calls nothing): `python -m eval.runner plan --n 24 --protocols closed_loop open_loop`. Show the number of runs and the cost estimate. Ask the owner to approve the budget.
3. Smoke test: `python -m eval.runner run --split dev --n 3 --protocols closed_loop --out results/smoke.jsonl --max-usd 1 --save-audio results/smoke_audio`. Check that it completed; that the manifest (results/smoke.jsonl.manifest.json) says plumbing_only is false and records the SDK version and anything left out; tell the owner which saved clip to listen to (they listen; you cannot). Ask the owner to compare the cost with the billing page. If it failed at a reduced config level, report the reason lines.
4. Dev run: `python -m eval.runner run --split dev --n 24 --protocols closed_loop open_loop --out results/dev.jsonl --max-usd 10 --concurrency 1 --save-audio results/dev_audio`. It takes about an hour. If it stops on a 429 (rate limit), keep concurrency 1, wait, and run the same command again: finished runs are kept and resumed. Never delete the output file.
5. Analyse: `python -m eval.analyze results/dev.jsonl --out results/dev.md --json results/dev.json`. Quote from the report: N per population; first-pass and final accuracy with intervals; the read-back number fidelity; the accuracy-against-noise curve; H1 to H4 as printed; and the header lines about reviewed words and the system-instruction hash.
6. Read the failures yourself. Build a table with one row per run where first pass or final was wrong or the run failed: scenario id, language, noise condition, operator voice, field wrong, what was meant, what the agent proposed, whether the read-back caught it, whether both parties confirmed a wrong value, and the error text if the run failed. Group by cause (misheard digit, dropped digit, wrong unit, language mix-up, correction missed, tool or config error, run failure). Quote evidence from the file; do not guess causes.
6b. Optional, only with the owner's yes because it calls a paid service (rule 4 allows US$10 for the whole dev evaluation, so the owner must raise the cap for it): a second transcript of the saved dev clips. `python -m eval.recheck --audio-dir results/dev_audio --runs results/dev.jsonl --recogniser gemini --out results/recheck.md --json results/recheck.json --i-know-this-calls-a-paid-api` (GEMINI_API_KEY in the owner's shell; `--recogniser sarvam` needs SARVAM_API_KEY and is not needed). Its report says the recogniser's own errors are not measured: quote that caution, put its numbers next to the failure table to help tell a clip that is hard to hear from an agent mistake, and change no result because of it.
6c. Optional, same conditions (the tool's own cap is US$5): screen the Live start-of-speech sensitivity on short confirmations in babble. `python -m eval.sensitivity --clips 20 --snr 5 10 --settings low high unset --out results/sensitivity.md --max-usd 5`. It is a screening check on synthetic voices, not field validation (docs/EVAL_PROTOCOL.md section 10). The default, `start_sensitivity = "LOW"`, is in saakshi/live_bridge.py, a frozen file: if the screening favours another setting, tell the owner now. Changing it is a code change that must be made before the freeze, with a dated line under Deviations; after P7 it cannot be made at all.
7. Apply the plan's rule. If first-pass accuracy in the loud conditions is 90% or better, recommend changing nothing. Between 70 and 90%, recommend only the changes whose trigger happened: C1, errors in the read-back or its late items; C2, the same field corrected twice and still wrong; C3, wrong rates that passed both confirmations; C4, low read-back number fidelity or odd speech. Below 70%, say that no fix fits in the time left. Name the trigger and the evidence for each.
8. Write results/dev_reading.md (the tables and the recommendation). With the owner's yes, commit only that file on ops/p6.

DO NOT
- change any code, prompt or setting to improve the numbers (that is for the coding tasks, and only before the freeze);
- run the test split, or repeat the dev run "to get a better number" without saying it is a repeat;
- hide failed runs: report them;
- print the API key or exceed the cap.

DONE WHEN
results/dev.jsonl, results/dev.md, results/dev.json and the manifest exist; results/dev_reading.md states the numbers with their intervals, the failure table and a recommendation per C task; and the cost is reported against the cap.
````

### P7. Freeze and the single test run (claim a)

Agent: the same terminal agent. **Gated: it does nothing until you type "freeze now".** Cost: you set the cap (the protocol allows up to about US$50). It runs for hours.

````text
TASK P7: freeze the code and run the test split once (claim a). Branch: none (a git tag and result files).

READ THIS FIRST: this prompt is gated. Do not run any step under "DO" until the owner has typed, in this conversation, the words "freeze now". Everything before that is checking.

GOAL
Run the pre-declared test once, with the code frozen, and report every result exactly as the protocol says, failures included. The result may be "not demonstrated"; that is a valid outcome and must be reported as one.

READ FIRST
docs/EVAL_PROTOCOL.md in full (sections 3, 5, 5a, 6, 9, 10 and the Deviations list); the dev reading from prompt P6; PROJECT_STATUS.md section 3.

CHECKS BEFORE THE FREEZE (all must be true; report each)
1. The owner has decided which of C1 to C4 to apply, and they are merged or consciously skipped. The rules patch from P4 is applied or consciously deferred. The native review from P5 is loaded, or the owner accepts that Punjabi results will not be reportable.
2. `git status` is clean on the branch the owner names; both test environments pass; the browser checks pass if web/ changed.
3. Every change to what the evaluation measures has a dated line under Deviations in docs/EVAL_PROTOCOL.md, written before any test result exists.
4. The owner has chosen the plan. Show the options with `python -m eval.runner plan`:
   a. the default: --n 180 --protocols closed_loop open_loop open_loop_extra_turn --noise-weights quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2 (30 quiet and 120 loud runs per protocol);
   b. plus a second, pre-declared closed-loop batch to give the loud bar a fair chance: --seed 20261201 --id-prefix B --protocols closed_loop with the same weights, pooled afterwards (protocol section 5a). It must be decided now, not after seeing a result.
   Print the cost estimate and the protocol's failures-allowed table (docs/EVAL_PROTOCOL.md section 5a). Say these facts to the owner before they spend anything. With the default plan there are only 30 quiet runs, so the 95% quiet bar cannot PASS (it can only be reported INCONCLUSIVE with its interval). The loud bar needs a true rate near 97%, and 120 loud runs can absorb at most 4 failures at a design effect of 1.5 (2 at 2.0). With the second batch there are 240 loud closed-loop runs, which absorb 12 failures at 1.5. If the dev run (P6) showed first-pass loud accuracy well below 95%, say that a PASS is unlikely and ask whether the owner still wants to spend. Ask for a --max-usd cap (the protocol's budget note allows up to about US$50 for the test split; its example commands use 60) and a --concurrency (start at 2; watch for 429 and quota).
5. The owner has the budget alert on and knows the run takes hours in real time.

DO (only after "freeze now")
1. Tag: `git tag -a eval-freeze-20261204 -m "Frozen for the single test run"` (use today's date). Write down the commit hash, the system-instruction hash (the runner writes it to the manifest) and the SDK version. Ask before pushing the tag to GitHub (recommended: it is the public record that the code was fixed first).
2. Run the test exactly as the protocol writes it, with the owner's cap: `python -m eval.runner run --split test --n 180 --out results/test.jsonl --max-usd <cap> --concurrency <n> --protocols closed_loop open_loop open_loop_extra_turn --noise-weights quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2`. Run it in the background (nohup or tmux) and write its output to results/test_run.log. Check on it every 20 to 30 minutes and report progress, failures and cost so far.
3. If the run stops (429, network, laptop sleep), run the same command again: finished runs are kept and resumed. Do not change any setting to get past an error. If a code change seems necessary, stop: it would be a deviation, and the owner decides.
4. If the owner chose the second batch, run it with its own output file results/test_B.jsonl, then pool: `cat results/test.jsonl results/test_B.jsonl > results/test_pooled.jsonl`.
5. Optional sensitivity runs, only with the owner's yes and cap: closed loop only, same weights, `--seller-miss 0.2` and then `0.4`, each into its own file (protocol section 6, step 6).
6. Analyse: `python -m eval.analyze results/test.jsonl --out results/test.md --json results/test.json` (and the pooled file if there is one).
7. Report exactly what the report says: N per population; first-pass and final accuracy with the speaker-aware interval and the plain interval; the number of operator voices and the DEFF; the verdict for quiet, noisy and loud (PASS, INCONCLUSIVE or BELOW); the failures-allowed table; H1 with its interval; H3 and H4; every failed run with its reason; and the header lines about reviewed words. Label the claim "at least 90% numeric accuracy in loud noise" like this: DEMONSTRATED only if the loud verdict is PASS and the words were reviewed; NOT DEMONSTRATED (INCONCLUSIVE or BELOW) otherwise; NOT REPORTABLE for Punjabi if no Punjabi speaker has checked the words. Say plainly that this is a pilot on synthetic speech, not field validation.
8. Keep the manifest files with the results and give the owner the list of files to keep.
9. Evidence table (it formats existing files and changes no verdict): `python -m eval.evidence --analysis results/test.json --manifest results/test.jsonl.manifest.json --out results/evidence.md --json results/evidence.json`, adding `--speed results/speed.json`, `--approvals results/approvals.json` and `--human results/human.jsonl` for whichever of those files exist. P3 and P9 may run later: run it again after each. A row whose input is missing reads NO RESULT YET. Quote its verdict labels exactly in the deck, the posts and the form text.

DO NOT
- run the test split a second time with different settings, re-run to improve a number, or drop a failed run;
- change the bars, definitions, seed or any frozen file after the tag;
- report a run with plumbing_only true as accuracy;
- round a verdict up, or describe INCONCLUSIVE as a pass.

DONE WHEN
results/test.md and results/test.json exist with their manifests, the tag exists, the cost is reported against the cap, and your summary has the three verdict lines (quiet, noisy, loud) and the claim label in the words above.
````

### P8. Live microphone checks and what a sale costs

Agent: the same terminal agent; you speak. Time: about 2 hours. Runs on the new revision, which has not had a live session yet.

````text
TASK P8: live microphone checks on the deployed service, and what they cost. Branch: ops/p8 (only for the written results).

GOAL
Answer the questions only a live voice session can answer, on the revision now serving (saakshi-00009-qlz until the owner redeploys merged `main`; say which one in your report) (misc/IMPROVEMENT_PLAN_2026-12-02.md, table "Twenty-six questions only the live service can answer"): V1, which config level connects and what it leaves out; V2 and V12, what tokens and one sale cost; V6, whether the "Heard by mic" transcript is polluted by the greeting and state notes (and so which SAAKSHI_MIDSESSION_TEXT setting to keep); V7, whether the read-back comes out in spoken numbers in the right language; V11, the delay from end of speech to first audio. V3 and V5 and the pa-IN language test are not covered here. You read; the owner speaks. You change nothing on the service unless the owner says yes to a named step.

WHERE THE DATA IS (checked in the code on 3 December)
- The voice stream (transcripts, latency, usage) goes only to the owner's browser, over its own connection. You cannot listen in and must not try. What you can read is stored:
  GET /api/metrics (header X-Saakshi-Code) returns "sessions": the summaries of the last 20 finished voice sessions, each with config_level, dropped (what that level left out), sdk_version, midsession_text, connect_errors, turn_latencies_s, median_turn_latency_s, tool_ms_max, turns, interruptions, cancelled_calls, reconnects, cost (usd_low, usd_high, inr_low, inr_high, input_seconds, output_seconds), usage_messages, ended_at.
  GET /api/audit?limit=2000 holds every proposal and correction with its values (the first sale_proposed entry of a sale is the first pass; the last version is what was recorded). GET /api/state holds the sales.
- Cloud Logging has one "voice session started" line (model, backend, config_level, sdk, left_out, browser_mic with aec, ns and agc) and one "voice session ended" line (seconds and the same measurements) per session.
- The words appear only in the page's transcript panel: "Heard by mic" lines are what the model thought it heard, "Saakshi" lines are what it said. Only the owner can copy them out.

YOU NEED FROM THE OWNER
A laptop with a microphone and a headset, a quiet room, the page open at https://saakshi-731134638234.us-central1.run.app with the access code typed by them. About two hours. After each session: select all the text in the transcript panel, copy it and paste it into a file you name (results/transcripts/s01.txt, s02.txt, ...). It holds only synthetic names. If you cannot tell the two kinds of lines apart in the pasted text, also ask for the trace panel.

READ FIRST
docs/DAY1_CHECKLIST.md items 1 to 8 and 3b; the V1, V2, V6, V7, V11 and V12 rows of the plan's table; docs/RUNBOOK.md section 2 (settings); docs/EVAL_PROTOCOL.md section 3, H3.

DO
1. Collector. Write results/collect.py (Python, in a scratch virtual environment, with httpx or requests) that, given a label, reads the access code from the environment variable SAAKSHI_ACCESS_CODE (never prints it), fetches /api/metrics, /api/audit?limit=2000 and /api/state, and saves them as results/live/<label>_metrics.json, <label>_audit.json and <label>_state.json. All are GET requests; open no WebSocket. Test it once before the first session (it must work with no sessions yet).
2. Cloud log reader (read only): `gcloud logging read 'resource.type="cloud_run_revision" AND resource.labels.service_name="saakshi" AND textPayload:"voice session"' --project=saakshi-920782 --freshness=3h --limit=50 --format='value(timestamp,textPayload)'`. If it returns nothing, say so and rely on /api/metrics, which holds the same numbers.
3. Session plan. Ask the owner for six sessions of 60 to 90 seconds, each a single sale: two in Hindi, two in Punjabi, two mixed. Before each, write a card in digits: seller, quintals, kilos, moisture, rate (realistic values near the wheat rate of Rs 2,585; one card per session). The owner says each sale in their own words, and in two sessions corrects one number out loud ("nahi, rate ..."). They press Reset between sessions (it starts a new record namespace and keeps the old records; ask the owner the first time). After each session run the collector with the label s01, s02, ... and save the owner's transcript.
4. For each session compute and tabulate: the config level and what was left out; the midsession_text setting; the first proposal against the card, field by field (weight, moisture, rate: right or wrong), and the recorded values against the card; whether the transcript shows the read-back in spoken numbers in the right language (quote the line; the owner judges how it sounds); the turn latencies (list) and their median; cost.usd_low, usd_high, inr_low and inr_high; interruptions, and whether the correction after an interruption landed (the next audit version); and the number of "Heard by mic" lines that repeat the agent's own last words (a line that is mostly the words of the Saakshi line just before it). List those lines with their text so the owner can confirm each.
5. Mid-session text test (V6, checklist item 3b). With the owner's yes: `gcloud run services update saakshi --region us-central1 --project saakshi-920782 --update-env-vars=SAAKSHI_MIDSESSION_TEXT=realtime_text` (a new revision: wait for /health ok and not replaced, and check that the next session's midsession_text says realtime_text). Run six more sessions the same way. Count polluted lines for both settings. Then ask the owner which to leave on: the one with fewer polluted lines that still greets and still recovers the sale state after a barge-in. If they want the default back: `--update-env-vars=SAAKSHI_MIDSESSION_TEXT=client_content`. Never leave the service on a setting the owner did not choose. Write down the revision names before and after. Tell the owner that the evaluation runner builds its own settings (greeting off, this setting at the code default), so this choice changes the live service only, and that changing the code default would touch saakshi/live_bridge.py, which is frozen after P7.
6. Cost and the bar. The protocol's H3 bars are a median turn latency of 2.0 seconds or less (pool the turn latencies of all sessions of one setting) and a mean cost per receipt of Rs 9 or less (the upper estimate, inr_high, divided by the receipts the sessions produced). Report both with N, and say these are single-person sessions in a quiet room, not the protocol's measurement. Tell the owner to compare the cost with the billing page after an hour (the estimate and the bill can differ a lot; see docs/DAY1_CHECKLIST.md item 7).
7. Write results/live_checks.md with one table per question (V1, V2 and V12, V6, V7, V11), counts, the setting recommended, and anything that went wrong with the exact log lines. Commit only that file (it must hold nothing but synthetic names), on ops/p8.

DO NOT
- print the access code, leave the service on a changed setting, or run more than 12 sessions without asking (each costs money);
- turn a quiet-room result into a claim about noise;
- call a read-back natural or correct yourself: you quote it, the owner judges how it sounds;
- change code. If you find a bug, write it down with the evidence and the log line.

DONE WHEN
results/live_checks.md exists, the service is back on the setting the owner chose, and the report lists: sessions run, config level seen, field-level accuracy on the cards (first pass and recorded), median latency with N, cost per sale (low and high, in rupees), and polluted lines per setting.
````

### P9. Volunteer sessions (claims a and c)

Agent: the same terminal agent as coordinator, with other people in a room. Time: 3 to 4 hours. Needs coding task A2 first. Lowest priority of the evidence prompts; cut it first if time runs short.

````text
TASK P9: volunteer sessions with real people and loudspeaker noise (claims a and c). Branch: ops/p9 (only for the written results).

BEFORE YOU START
Coding task A2 (the volunteer kit) must be merged: eval/human_cards.py, docs/VOLUNTEER_PROTOCOL.md, eval/human_import.py and the --human option of eval.analyze. If any is missing, stop and tell the owner to run A2 first. If a command below differs from what docs/VOLUNTEER_PROTOCOL.md says, the protocol file wins.

GOAL
Collect confirmation-speed data from real people and a check of accuracy under real noise: 3 pairs of volunteers, 12 sales each (36 sales), one person as the operator and one as the seller (they swap after 6 sales), with a market-noise track playing from a loudspeaker. No audio is kept. This is a pilot, not field validation, and the human arm is too small for a verdict.

READ FIRST
docs/VOLUNTEER_PROTOCOL.md (set-up, roles, scoring sheet, stop rule, rehearsal); docs/EVAL_PROTOCOL.md sections 7 and 9; the questions E1 to E3 in misc/IMPROVEMENT_PLAN_2026-12-02.md.

COST AND LIMITS TO SAY TO THE OWNER FIRST
Each voice minute costs money on Vertex. Use the cost per sale from P8 to estimate 36 sales and ask the owner to approve the total before the blocks. The live service stops voice after 120 minutes a day (it resets at midnight UTC, 05:30 IST); 36 sales at 2 to 3 minutes each can reach that, so plan two days, or, with the owner's yes, raise it for the day with `gcloud run services update saakshi --region us-central1 --project saakshi-920782 --update-env-vars=SAAKSHI_DAILY_VOICE_MINUTES=240` and set it back afterwards with `--update-env-vars=SAAKSHI_DAILY_VOICE_MINUTES=120`. Do not touch the other limits.

DO
1. Preparation, with the owner. Make the kit: `python -m eval.human_cards --seed 20261203 --pairs 3 --sales 12 --out human_kit/`. It writes one printable page of cards per operator person (people are P1 to P6, never real names), key.csv (the truth; volunteers must not see it) and scores_template.csv. Do not commit human_kit/ or any scores file. Give the owner: the pages to print (cards show digits only, so volunteers say the numbers their own way), the consent text (the protocol points to it in web/index.html; no audio is kept; data is synthetic), a codes sheet (P1 to P6) so no names are recorded, and the room set-up: headset or lapel microphone, a loudspeaker with a market-noise track. For the noise level, ask the owner to measure with a free phone sound-level app at the operator's microphone and write the dB(A), the app and the microphone distance on the scoring sheet before each block (aim near the 10 dB and 5 dB conditions; be honest about how rough a phone reading is).
2. Dry run, as the protocol describes (one pair, three cards): check the page, the headset, the loudspeaker echo and the timing. Fix set-up problems before the real blocks. After the dry run, with the owner's yes, press Reset once (it starts a new record namespace) and never again until the export at the end, so every sale id on screen is unique and the audit chain is one piece.
3. During the sessions you cannot be in the room. Give the owner a one-page checklist and ask them to fill scores.csv (columns as in scores_template.csv: card_id, sale_id as shown on screen, people, language, noise label and dB(A), how each side confirmed, restarted, notes) and keep a paper log of anything odd. After each block ask them to tell you; export the audit chain as a precaution (GET /api/audit?limit=2000 with the access code in the header, into results/human_block_N.json, git-ignored).
4. After the last block: export the full chain once (GET /api/audit?limit=2000 into results/human_audit.json; if "total" is larger than the entries returned, stop and say so) and the sales (GET /api/state, header X-Saakshi-Code, into results/human_state.json). Then run `python -m eval.human_import --key human_kit/key.csv --scores scores.csv --audit results/human_audit.json --out results/human.jsonl` (it refuses an incomplete export, a chain that does not verify, a card without a sale and a sale id that matches two cards: report such a refusal as it is), and `python -m eval.analyze <a synthetic results file> --human results/human.jsonl --out results/human_report.md`, then the speed report, `python -m eval.speed_report --human results/human_state.json --out results/human_speed.md --json results/human_speed.json` (add `--sim <the synthetic results file>` only to see both on one page: the report keeps the two apart and marks groups below ten sales). Report: sales per pair; per-field accuracy at the end; first-pass accuracy; confirmation time (median, 90th percentile, maximum, voice and tap apart); the noise level used; and every sale that went wrong, with what was said.
5. Write results/human_sessions.md. Say plainly: N, that volunteers were few, that levels were measured roughly, and that no verdict is given for the human arm. Then run the evidence command from P7 step 9 again with `--human results/human.jsonl --speed results/human_speed.json` added.

DO NOT
- record audio, keep volunteers' names, commit human_kit/ or the scoring sheets, or put anyone's data in the repository beyond the codes and the numbers;
- press Reset in the middle of the series;
- compare the human result with the simulated one as if they measured the same thing (the simulated confirmation time includes a fixed reaction delay);
- make a claim from 36 sales that the data cannot carry.

DONE WHEN
results/human_sessions.md exists with the numbers above and the limits, the daily voice limit is back at 120 minutes if it was raised, and the owner has the list of files to keep.
````

### P10. The demo video

Agent: an agent that can run Playwright and ffmpeg, plus you recording the live part. Time: about 2 hours. The script is the one from the form answers, tightened to about 105 seconds.

````text
TASK P10: the demo video: the automatic part, and the plan for the owner's live part. Branch: ops/p10 (only the shot list and captions).

GOAL
A clear video of about 100 to 120 seconds for the form field "Demo video link". The scripted parts are produced automatically from the live site, with captions and honest labels. The owner records the live voice and supervisor segments, and you cut it together. Nothing in the video may claim more than is true (the rules in the preamble apply).

YOU NEED FROM THE OWNER
The access code and supervisor key in their shell as environment variables (read them with gcloud as in the preamble; never print them). Their choice of narration: their own voice, or text-to-speech (which costs credits). A screen recorder for the live part.

TOOLS (in a virtual environment or a scratch directory, not in the repository)
Playwright with Chromium (`npm i playwright` and `npx playwright install chromium`, or the Python package), and ffmpeg. Captions are plain .srt files burned in with ffmpeg's subtitles filter.

SCRIPT (about 105 seconds; edit the words only to make them shorter or clearer, never to claim more)
0:00 to 0:12  PROBLEM. The page with the notice "Prototype. Synthetic data only." visible. Voice-over: "At grain purchase centres the sale slip is controlled by one side. When it disagrees with the official form, the seller finds out at payment. One reported case: Rs 2,130 on the slip against Rs 2,300 on the form, Rs 22,100 short on 130 quintals."
0:12 to 0:40  LIVE VOICE (the owner records this). Press Start voice session, accept the notice, the operator says the sale ("Gehun, Gurmeet Singh, bawan quintal chalis kilo, nami gyarah, rate do hazaar paanch sau pachaasi"), the agent reads it back in spoken numbers, the seller corrects one number. Voice-over: "The agent reads the sale back in the numbers people actually say. The seller can interrupt and correct it."
0:40 to 0:58  BOTH CONFIRM. The seller says yes, the operator confirms, the receipt commits, the mock SMS appears; show the trace and press Undo. Voice-over: "A sale commits only when both sides confirm the same version. The model has no tool to commit, and the rules run in code."
0:58 to 1:25  SUPERVISOR. Run "Below reference rate". Show the "Waiting for supervisor" chip. Unlock with the supervisor key, approve, press Verify audit chain. If the Gemini Enterprise registration works by then (prompt P2), add a short clip of the same approval typed there. Voice-over: "A rate below the reference goes to a supervisor. Nothing is final until they decide, and every step lands in a hash-chained audit log."
1:25 to 1:45  HONEST STATUS. The footer metrics, then one slide: "Proven: 635 tests, deployed on Cloud Run, live voice sessions. Not yet proven: accuracy in loud noise, Gemini Enterprise registration." Replace it with the real results of P7 and P3 if they exist, using their exact labels. Use the test count from your latest full run, and deploy the final code before you record so that the live site matches the code. Voice-over: "Saakshi is a record aid. The official form remains the legal record."

DO
1. Automatic part. Write results/video/capture.js (or .py) that opens the live URL at 1280 by 720 with Playwright's video recording on, unlocks the page, and runs: the page load with the notice; the scripted demo "Rate misheard, seller corrects"; the scripted demo "Below reference rate" with the supervisor unlock, approval and "Verify audit chain". Read tests/ui/check.js and tests/ui/check_locked.js for the real selectors and the order of actions (the access-code field is #access-code with its submit button inside #access; the supervisor key is #sup-key; demos are buttons with data-demo; #btn-verify, #btn-undo and #btn-reset exist). Press Reset before recording so the list starts empty (ask the owner first: it starts a new record namespace on the live service; old records stay stored).
2. Secrets. Check that the access-code and supervisor-key inputs are type=password in web/index.html. If either is plain text, mask it with an injected style before recording. After recording, extract one frame per second with ffmpeg and check every frame in which one of those fields has focus; if you cannot view images, give the owner the list of timestamps to check by eye. Never ship a video that shows a key.
3. Labels. Burn in the caption "Scripted demo: no microphone, no AI model" for the whole scripted part (the page labels these buttons "Scripted demos (no microphone or API key)" and marks the scripted lines "(scripted)") and "Live voice session" for the owner's live part.
4. Narration. Ask the owner: their own voice (recorded after they watch the cut), or text-to-speech (needs their yes for the cost; say which service; keep the voice neutral; add "narration generated by text-to-speech" to the description). Without audio, deliver captions only. Write results/video/captions.srt from the script.
5. Live part (the owner). Give a one-page checklist: press Reset, headset on, quiet room, other tabs closed, screen at 1080p or 720p, start the recorder, three takes of the voice segment, keep the best, do not cut numbers out, show the notice and the consent box, a fresh tab for the supervisor segment. Say where the files go (results/video/live_*.mp4).
6. Cut. With ffmpeg, trim and join the scripted and live parts in script order, 16:9, 1080p or 720p, H.264 and AAC, under 100 MB, to results/video/saakshi_demo.mp4. Put the exact ffmpeg commands in results/video/README.txt.
7. Description text for the video page, 150 words at most: what it is, the live link, the repository link, "Prototype. Synthetic data only. Not the legal record." and the honest status line. No AI-tool names.
8. Upload is the owner's: YouTube (Unlisted or Public) or Google Drive with "anyone with the link". Tell them to open the link in a private window to check that it plays without a login.

DO NOT
- show or say a secret, a real person's name or real farm data;
- present a scripted demo as the live agent, or imply the Gemini Enterprise part works if it has not run;
- use music or footage you do not have the right to use;
- go past two minutes unless the form asks for a different length (check the form).

DONE WHEN
results/video/saakshi_demo.mp4 plays, is under two minutes, carries the labels, shows no secret (frame check done or timestamps handed over), and the description text and captions exist.
````

### P11. The deck PDF

Agent: the same kind of agent. Time: about 30 minutes of yours. Build the first draft early, then update slides 8 and 9 on Sunday morning with the real results.

````text
TASK P11: the prototype deck as a PDF of at most 5 MB. Branch: ops/p11 (only the deck source).

GOAL
A 10-slide, 16:9 PDF for the form field "Upload your prototype deck". Use only the facts below. Build it from HTML so the text stays sharp and the file stays small. Screenshots come from the live site.

THE FACTS (use no others; where something is missing put a visible [TO FILL])
Title: Saakshi (साक्षी, "witness"), a witness for every grain sale. Team Cyber nex. Hack2skill x Google Cloud "Build with Gemini", problem statement 04. Links: https://github.com/rohilkohli/Saakshi- and https://saakshi-731134638234.us-central1.run.app.
Slide 1: title. Slide 2, problem: at grain purchase centres the sale slip is controlled by one side; disputes surface at payment; one reported case: Rs 2,130 a quintal on the slip against Rs 2,300 on the official form, Rs 22,100 short on 130 quintals (The Tribune, Nov 2024). Slide 3, solution: a voice agent takes the sale from the operator in Hindi, Punjabi or English, reads it back to the seller in the numbers people say ("paanch sau"), and records it only after both seller and operator confirm. Slide 4, how one sale flows (diagram): operator speaks, agent proposes the receipt, read-back, seller and operator confirm the same version, rules check, exceptions wait for a supervisor, receipt and mock SMS and audit entry, 60-second undo. Slide 5, architecture (diagram): browser microphone and speaker, Cloud Run server, Gemini Live (gemini-3.8-live) on Vertex AI, a deterministic engine, Firestore for sales and the audit chain, Secret Manager, and a supervisor agent built with Google ADK for Gemini Enterprise (built; registered only if prompt P2 says so). Slide 6, safety by design: the model never does arithmetic or holds state and has no tool to commit a sale; a doubtful number is re-asked; the operator who took a sale cannot approve it; typed two-step supervisor approval with a one-time phrase; hash-chained audit log; AI-voice consent notice; synthetic data only; the official form stays the legal record. Slide 7, the app: three screenshots (the receipt after a scripted demo, the supervisor queue, the audit chain verified). Slide 8, what is proven: copy the numbers from PROJECT_STATUS.md sections 1 and 2 as they stand on the day you build it (635 automated tests, 609 on the deployed SDK versions, 80 browser checks, deployed on Cloud Run with Vertex AI and Firestore, six live Gemini Live sessions on 1 Dec, two sales through voice confirmation and supervisor approval); add the results of P3, P6, P7 and P8 only if their files exist, with their exact labels and intervals. Slide 9, what is not proven yet, and the plan: numeric accuracy in loud Hindi and Punjabi noise (bar 90%; harness and pre-set targets built; say "not yet run" or the real label), approvals inside Gemini Enterprise (say what P2 and P3 found), confirmation speed with real people, the native-speaker check of the number words, and reference rates that stay illustrative until checked against the official notification. Slide 10, impact and next steps: a pilot at one purchase centre, rules from the official notification, native-speaker review, more crops; contact [TO FILL].

DO
1. Build results/deck/index.html: pages of 1920 by 1080 px, one CSS page per slide, large type (at least 28 px for body text), high contrast, one accent colour, a plain footer "Saakshi · Team Cyber nex · Synthetic data only" and slide numbers. Diagrams as inline SVG (slides 4 and 5). No external fonts or images that need the network when printing; use system fonts.
2. Screenshots with Playwright from the live site (viewport 1360 by 900): press Reset first (ask the owner), run "Happy path" and capture the receipt; run "Below reference rate" and capture the supervisor queue; press Verify audit chain and capture the result. Read tests/ui/check_locked.js for how to unlock. The code and key fields are masked inputs; do not capture a frame in which either is filled and visible. Save as JPEG, quality about 80, width 1600, to keep the PDF small.
3. PDF: print with Playwright (`page.pdf` with width 1920px, height 1080px, printBackground true) to results/deck/saakshi_prototype_deck.pdf. Check: 10 pages; size under 5 MB (target under 3 MB; 5 MB is 5,242,880 bytes); text is selectable; fonts render; no [TO FILL] left unless the owner asks to keep one; no email, key or code visible anywhere. Render each page to PNG and look at it, or give the owner a contact sheet.
4. Honesty pass: read every line against the facts above and against PROJECT_STATUS.md. Delete any sentence that claims more than a file in the repository supports. Do not use "signed", "legal receipt", "J-form", "DPDP compliant", "e-NAM", "validated" or "proven", except in "not yet proven", "not the J-form" and "the official form remains the legal record". Do not name any AI tool.
5. Give the owner the list of [TO FILL] items and where each fact came from (file and section).

DO NOT
- invent a metric, customer, quote, logo or pilot partner;
- add Google or Hack2skill logos unless the owner supplies the files;
- present a plan as a result.

DONE WHEN
The PDF opens, is under 5 MB, has ten pages, and the owner has the fact-source list.
````

### P12. Posts and form text

Agent: a chat assistant. Time: about 30 minutes, plus posting. Post on Friday, Saturday and Sunday so the build-journey field holds a series, not one post.

````text
TASK P12: the build-journey posts and the form text. No branch. A chat assistant is enough.

GOAL
The form field "Share your build journey" takes public links (1024 characters in all) to LinkedIn, Instagram or X posts where the team talks about what it built. Write a short series of three posts for Friday, Saturday and Sunday, plus the text for the "Prototype Brief" field. Honest, plain, no hype.

FACTS YOU MAY USE (nothing else)
Saakshi (साक्षी, "witness") is a Gemini Live voice agent for grain purchase centres in North India. The operator speaks a sale in Hindi, Punjabi or English; the agent reads it back to the seller in the numbers people actually say ("paanch sau"); a sale commits only when both seller and operator confirm the same version. The model never does arithmetic or holds state and has no tool to commit a sale; a deterministic engine checks rate, moisture and weight in code; exceptions wait for a supervisor; every change goes into a hash-chained audit log; 60-second undo. Built with Gemini Live on Vertex AI, Cloud Run, Firestore, and a Google ADK agent for supervisor approvals, designed for Gemini Enterprise. One reported case behind the idea: Rs 2,130 a quintal on the slip against Rs 2,300 on the official form, Rs 22,100 short on 130 quintals (The Tribune, Nov 2024). Links: https://github.com/rohilkohli/Saakshi- and https://saakshi-731134638234.us-central1.run.app. Hackathon: Hack2skill x Google Cloud "Build with Gemini", problem statement 04. Status on the day of posting: use the owner's latest results (ask for them, with the file or the number and its label); if there are none, say that accuracy in loud noise and the Gemini Enterprise registration are not yet done.

DO
1. Post 1 (Friday, LinkedIn, 120 to 180 words): the problem and the idea. Post 2 (Saturday, LinkedIn or X): the safety design, "what the model is not allowed to do". Post 3 (Sunday, LinkedIn): the honest status, what was proven and what was not, and the links. For X, a version of each under 280 characters (a link counts as 23).
2. Each post: one idea, no emoji walls, at most four hashtags (choose from #BuildWithGemini #GoogleCloud #Hack2skill #GeminiEnterprise #VoiceAI), a clear call to action (try the demo, read the code). Suggest one image per post (a screenshot or the architecture diagram) with alt text.
3. Honesty: never write that it runs in Gemini Enterprise unless the owner says it has (ask); never write an accuracy number the owner has not given you with its source; never write "proven" (except "not yet proven"), "signed" or "compliant", and write "legal" only in "the official form remains the legal record"; never name an AI tool; no real people's names.
4. The text for the "Prototype Brief" field: at most 1024 characters, one paragraph with no line breaks, including the access code and supervisor key the owner will paste (leave [CODE] and [KEY]; budget 24 and 32 characters for them). Count the length with code if you can run code, or count carefully and say how. Give the owner the final count with real-length placeholders. It must say what it is, how a judge tries it (open the link, enter the code, run a scripted demo with no microphone and no AI, or start a voice session), the honest status, and "Synthetic data only".
5. After each post the owner pastes its public link back; you keep the list and format the field: one link per line or separated by commas, under 1024 characters.
6. Give the owner the checklist for getting each link: LinkedIn, the three dots on the post, Copy link to post; X, Share, Copy link; then open each in a private window.

DONE WHEN
Three posts (with X versions), alt text, the brief with its character count, and the link-list format are ready, and nothing in them claims more than the facts allow.
````

### P13. Where the build differs from the submitted idea deck

Agent: a chat assistant or a terminal agent. Time: 20 minutes. You need the text of the deck you submitted.

````text
TASK P13: where the build differs from the submitted idea deck, in words that do not overreach. Branch: ops/p13 (one new file).

GOAL
The idea deck the owner submitted says some things the build no longer does, or never did. A judge who compares them should find a plain, honest explanation, not a surprise. Write it.

YOU NEED FROM THE OWNER
The text of the submitted deck (pasted, or the PDF). Without it, do not guess what the deck says: ask.

READ FIRST
README.md; PROJECT_STATUS.md (sections 4, 9 and 10); docs/RUNBOOK.md; docs/BUILD_RESEARCH.md; saakshi/readback.py (read-back style); web/ (what the client is made of); supervisor_agent/README.md.

DO
1. Make a table, one row per statement in the deck about how the system works: what the deck says (quote it); what the build does today (point to the file); same or different; and why it changed (one honest sentence from the repository, for example "the first live test found digit-by-digit read-back unnatural"). The differences already known: digit-by-digit read-back (the build reads natural numbers and gives digits on request); a React client (the build uses plain JavaScript); Model Armor (not built); LiveKit or Pipecat (not built); an ADK agent registered in Gemini Enterprise (built; registered only if P2 says so). Find any others.
2. Write docs/BUILD_VS_SUBMITTED_DECK.md: a short introduction, the table, and a paragraph "What we kept and what we changed on purpose". Plain English, short sentences, no marketing words, no AI-tool names.
3. Write a 100-word version for the form or the last slide of the deck.

DO NOT
- describe a planned item as built;
- delete a difference to look better, or criticise the deck.

DONE WHEN
Every difference in the deck has a row, each row points to evidence, and the owner approves the wording.
````

### P14. The pre-submission audit

Agent: a terminal agent that can also open a browser. Time: 45 minutes. Run it Sunday by noon and again just before you press Submit. It only reads and reports.

````text
TASK P14: the pre-submission audit. Branch: none; this prompt only reads and reports. Run it on Sunday 6 December by noon IST, and again just before the owner presses Submit.

GOAL
Give the owner a go or no-go with evidence, so that a broken link, a leaked key, a wrong claim or a missing field does not cost the submission. The form closes at 11:59 PM IST; aim to submit by 6 PM.

YOU NEED FROM THE OWNER
The final text for every field, the video link, the post links, the deck PDF, and the form open in a browser. The access code and supervisor key come from Secret Manager into environment variables inside the commands (never printed).

CHECKS (each ends PASS, FAIL or ASK; show the evidence in one line)
A. Fields. The challenge choice is PS 04. The brief is at most 1024 characters after the real code and key are put in (compute the final length in code without printing the secrets; print only that number). The working-prototype link and the repository link are exactly https://saakshi-731134638234.us-central1.run.app and https://github.com/rohilkohli/Saakshi- (the trailing hyphen is part of the name). The build-journey field holds public links and is under 1024 characters.
B. Links. GitHub: HTTP 200, default branch main, latest commit as expected. Live service: /health returns ok and not replaced; the page loads and contains "Before you speak"; `gcloud run services describe saakshi --region us-central1 --project saakshi-920782` shows the latest ready revision serving 100%; with the access code, GET /api/state returns 200 and GET /api/audit/verify says chain_ok true; no approval is left pending (GET /api/approvals with the key is empty) unless the owner wants one waiting. If the owner has redeployed merged `main`: GET /facts returns 200 and its claim lines read "not yet demonstrated" unless an evidence file was deliberately deployed, and one receipt link /r/<receipt id>?c=<receipt code> from a committed synthetic sale and its /qr.svg return 200. Video: open it in a clean browser context with no login (Playwright, no cookies); it must play; for YouTube also check that https://www.youtube.com/oembed?url=<link>&format=json returns 200. Posts: open each in a clean context; if a platform blocks automated checks (LinkedIn answers 999), ask the owner to open it in a private window and say what they see.
C. Deck. The file is under 5 MB (5,242,880 bytes; say the size), opens, has the expected page count, the text is selectable, no [TO FILL] is left, and no key, code or email is visible (render the pages and look, or list pages for the owner to check).
D. Repository hygiene. Search the working tree and the whole history for the real access code and supervisor key without printing them (read each into a variable and use `git grep -F -q` over every commit, reporting only found or not found). Search for the AI-tool names (case-insensitive) in tracked files, commit messages, and author and committer fields. Confirm .env files are untracked. Confirm both test environments pass (say the counts) and, if web/ changed since the last check, that the browser checks pass.
E. Words. Search README.md, PROJECT_STATUS.md, docs/ and web/ for: signed, legal, J-form, DPDP, e-NAM, proven, demonstrated, compliant, validated, guarantee. List every hit with its line and say whether it is a negation or a true statement ("not the J-form" and "not yet proven" are fine). Confirm that no claim in the form text, deck, posts or video script is stronger than the status in PROJECT_STATUS.md and the result files (results/test.md, results/approvals.md, results/live_checks.md, results/evidence.md).
F. Consistency. The numbers in the brief, deck, posts and video script (test counts, session counts, results) match PROJECT_STATUS.md and the result files, or are marked with their date. The status file says what is deployed and what is not.
G. Operations. The budget alert exists; the Gemini Enterprise trial end date is written down; the owner knows the supervisor key and access code are rotated after the judging window closes on 13 December (prompt P15 part A), not before, because judges need them from 7 to 13 December; the service stays up (one minimum instance) through 13 December; the daily voice cap (120 minutes) is acceptable.
H. Timing. It is Sunday; the form closes at 11:59 PM IST; the owner has a spare hour; the portal was tested with a draft save if it has one.

REPORT
A table of A to H with PASS, FAIL or ASK, then "GO" only if there is no FAIL and every ASK has an answer; otherwise "NO-GO" with the shortest fix list, ordered by time to fix. Add the exact text to paste for each field, as the final versions you checked.

DO NOT
- fix anything yourself without the owner's yes;
- paste a secret anywhere;
- say GO to be kind.
````

### P15. Keys, cost and trial hygiene

Agent: a terminal agent. Time: 30 minutes. **Part A after 13 December** (the judging window closes), before any live demo. **Part B after demo day (19 December)**, or as soon as you know you are not going to it. Not before: judges and the demo need the live service.

````text
TASK P15: keys, cost and trial hygiene after judging. Branch: none. Part A (steps 1 to 4 and 7) runs after the evaluation window closes on 13 December and before any live demo; until then judges need the current keys and a live service. Part B (steps 5, 6 and 8) runs after demo day on 19 December, or as soon as the owner knows the team is not going to it; a live demo needs the service and the Gemini Enterprise app. Ask the owner which part to run now.

GOAL
Close the doors the project opened, one at a time, with the owner's yes for each: rotate the keys, stop the spend, end the trial, and keep the evidence.

READ FIRST
docs/RUNBOOK.md sections 3 and 4; supervisor_agent/README.md; PROJECT_STATUS.md section 9 (known gaps and risks).

DO (for each step, say what it does and wait for "yes")
1. Evidence first. Export and keep: GET /api/audit?limit=2000 into a dated file outside the repository; results/*.md and the manifests; the screen recordings; the Firestore data (leave it in place; GET /api/metrics shows only the current namespace, under storage.namespace, so list the older ones from earlier resets in the Firestore console, collection `saakshi`). Tell the owner where the copies are.
2. Rotate the supervisor key: add a new secret version (`printf '%s' "$(openssl rand -hex 16)" | gcloud secrets versions add saakshi-supervisor-key --data-file=- --project=saakshi-920782`), point the service at it (`gcloud run services update saakshi --region us-central1 --project saakshi-920782 --update-secrets=SAAKSHI_SUPERVISOR_KEY=saakshi-supervisor-key:latest`), and redeploy the supervisor agent in place with the new key in supervisor_agent/.env (prompt P2, step 14). The old key stops working at once: warn the owner. Never print either key.
3. Rotate the access code the same way (secret saakshi-access-code, SAAKSHI_ACCESS_CODE, `openssl rand -hex 12`). Change nothing else: the form text that held the old code is now dead, which is the point.
4. Delete supervisor_agent/.env from the owner's machine.
5. Stop the spend. If the service is no longer needed: `gcloud run services update saakshi --region us-central1 --project saakshi-920782 --min-instances=0`. To remove it completely: `gcloud run services delete saakshi --region us-central1 --project saakshi-920782` (ask twice; it cannot be undone). Delete the Agent Runtime agent in the console (Vertex AI, Agent Engine) and remove it from the Gemini Enterprise app.
6. End the Gemini Enterprise trial before its end date so it does not bill (console, Manage subscriptions); confirm the status shows cancelled.
7. Check the bill: Billing, Reports for the project, the last 30 days. Compare with what the earlier prompts spent and report any service nobody expected.
8. Leave the repository public with a final note in PROJECT_STATUS.md: the date the service was stopped, where the evidence copies are, and the limits of what was shown. Propose the text; the owner commits it.

DO NOT
- delete Firestore data, the repository or any evidence copy without a separate, explicit yes;
- rotate before 13 December unless the owner insists;
- stop the service, delete the agent or end the trial before demo day if the team is going to the demo;
- print any secret.

DONE WHEN
Each step is marked done, skipped (with the reason) or refused, and the report lists what is still running and billing, if anything.
````
