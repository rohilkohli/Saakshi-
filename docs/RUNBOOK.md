# Runbook

How to run, deploy and demo Saakshi, and a day-by-day plan for the build week. Facts that could not be checked offline are in `DAY1_CHECKLIST.md`; how results are produced and judged is in `EVAL_PROTOCOL.md`.

## 1. Credits and billing (read this first)

- The shortlisting email carries a **personal, single-use credit link**. Never paste it into a chat, a file or this repository. Do not redeem it until you have decided to commit to the build, and set a **budget alert** on the billing account first.
- Day 1 needs no credit: the AI Studio free tier is enough for the voice checks (note that free-tier data may be used by Google to improve products; the data here is synthetic).
- Gemini Enterprise credits are separate from AI Studio credits. Ask Hack2skill whether the hackathon credit covers Gemini Enterprise usage; the 30-day Gemini Enterprise Plus trial is the route found for creating an app.
- Guard the spend: `eval.runner run --max-usd N` stops starting new runs at the upper cost estimate. `eval.runner plan` prices a batch before you run it.

## 2. Run locally

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
export GEMINI_API_KEY=...                 # or SAAKSHI_BACKEND=vertex GOOGLE_CLOUD_PROJECT=...
export SAAKSHI_SUPERVISOR_KEY=$(openssl rand -hex 16)    # printed once at start if you leave it unset
python -m saakshi.server                  # http://127.0.0.1:8080
```

Settings (all environment variables; the defaults are what runs if you set nothing). For a key-free walkthrough: `SAAKSHI_FAKE_LIVE=1 SAAKSHI_DEMO_OPEN=1`.

| Setting | Default | What it does |
|---|---|---|
| `SAAKSHI_MODEL` | `gemini-3.8-live` | the Live model id |
| `SAAKSHI_BACKEND` | AI Studio | `vertex` uses Vertex AI (with `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION`, default `us-central1`) |
| `SAAKSHI_VOICE` | model default | the model's voice |
| `SAAKSHI_SILENCE_MS` | 700 | end-of-speech wait |
| `SAAKSHI_LANGUAGE_HINTS` | `hi-IN,pa-IN,en-IN` | language hints; an empty value disables them |
| `SAAKSHI_DIARIZATION` | 0 | ask for speaker labels (not honoured as far as is known) |
| `SAAKSHI_TOOL_BEHAVIOR` | `BLOCKING` | tool behaviour; empty omits the field |
| `SAAKSHI_READBACK_STYLE` | `natural` | `digits` reads every digit on its own |
| `SAAKSHI_MIDSESSION_TEXT` | `client_content` | how the greeting and state notes are sent: `client_content` (old behaviour), `realtime_text` (greeting only) or `off` (none). See `DAY1_CHECKLIST.md`, 3b |
| `SAAKSHI_COMPRESSION`, `_TRIGGER`, `_TARGET` | 0, 6000, 3000 | context-window compression (Vertex minimum trigger is 5,000 tokens) |
| `SAAKSHI_MAX_SESSION_S` | 900 | longest voice session |
| `SAAKSHI_INACTIVITY_S` | 90 | end a voice session after this long without speech |
| `SAAKSHI_END_AFTER_SALE_S` | 0 (off) | end the voice session this many seconds after a sale finishes (one session per sale) |
| `SAAKSHI_STALL_NUDGE_S` | 8 | seconds of silence, while a sale waits for a person, before the model is asked to ask again (0 = never). Uses the same mid-session text route as the greeting, so `SAAKSHI_MIDSESSION_TEXT=off` also turns it off |
| `SAAKSHI_STALL_MAX_NUDGES` | 2 | at most this many re-asks for one waiting state (the second one mentions the confirm button) |
| `SAAKSHI_DAILY_VOICE_MINUTES` | 120 | daily cap, counted per UTC day |
| `SAAKSHI_CONFIG` | none | JSON rule overrides (see `saakshi/config.py`, `docs/RULES.md`) |
| `SAAKSHI_RULES_DATE` | pinned to 1 Dec 2026 | pick the rule rows in force on this date, for example `2027-04-01` |
| `SAAKSHI_OPERATOR_ID` | `operator@centre` | the operator identity on new sales |
| `SAAKSHI_PUBLIC_URL` | none | the server's public `https://` base URL. Set, receipts carry a verification link and the receipt panel shows a QR code for the public page `/r/{receipt_id}?c=<code>`; unset (or empty), there is no link and the QR route answers 404. A value that is not an http(s) base URL stops the server at start |
| `SAAKSHI_TRUSTED_PROXIES` | none | comma-separated peer addresses of proxies you trust to set `X-Forwarded-For`. The public pages allow 30 requests a minute per address and read the forwarded address only from these peers. Behind Cloud Run leave it unset: Google's front end is the peer, so the limit probably counts all visitors together (not checked on a live revision) |
| `SAAKSHI_EVIDENCE_FILE` | none | path to an evidence JSON file (from `python -m eval.evidence --json`); `/facts` shows its claim lines. Unset, every claim reads "not yet demonstrated". On Cloud Run the image holds only `saakshi/` and `web/` (see the Dockerfile) and `.gcloudignore` leaves out `results/`, so a path under `results/` never reaches the service: to show evidence there, place the JSON inside `saakshi/` before the deploy and set this variable to its path in the container (`/app/saakshi/...`) |
| `SAAKSHI_STORE`, `SAAKSHI_STORE_NAMESPACE`, `SAAKSHI_FIRESTORE_DATABASE`, `SAAKSHI_EXIT_WHEN_REPLACED` | memory | Firestore storage and fencing (section 3) |
| `SAAKSHI_AUDIT_PATH` | none | write the audit chain to a file (cannot be combined with `SAAKSHI_STORE`) |
| `SAAKSHI_ACCESS_CODE`, `SAAKSHI_SUPERVISOR_KEY` | none, generated | the access code and the supervisor key |
| `SAAKSHI_DEMO_OPEN`, `SAAKSHI_ALLOW_OPEN`, `SAAKSHI_FAKE_LIVE`, `SAAKSHI_LOG_LEVEL` | off, off, off, `INFO` | local demo switches and logging |

The supervisor agent has its own settings in `supervisor_agent/.env.example`: `SAAKSHI_SERVER_URL`, `SAAKSHI_SUPERVISOR_KEY`, `SAAKSHI_SUPERVISOR_MODEL`, `SAAKSHI_SUPERVISOR_MODEL_LOCATION` (`global` for gemini-3.8-flash; empty means GOOGLE_CLOUD_LOCATION), `SAAKSHI_CONFIRM_MODE` (`typed` by default, or `platform`), `SAAKSHI_REQUIRE_CONFIRMATION` (platform mode only) and `SAAKSHI_PROBE`.

`SAAKSHI_DEMO_OPEN=1` lets a browser on the same machine approve without the supervisor key. It is for local demos only.

## 3. Deploy the server to Cloud Run

The supervisor agent has to reach the server over the internet, so it needs a public HTTPS URL. Run exactly **one instance**. Sales and the audit chain are kept in memory unless you switch on Firestore (`SAAKSHI_STORE=firestore`, below), in which case they survive restarts. This is the recipe used for the deployment (project `saakshi-920782`, 1 Dec 2026). It uses **Vertex AI through a service account, so no API key is stored anywhere**.

```bash
export PROJECT=your-project REGION=us-central1
SA=saakshi-run@$PROJECT.iam.gserviceaccount.com
printf '%s' "$(openssl rand -hex 12)" | gcloud secrets create saakshi-access-code --data-file=- --replication-policy=automatic
printf '%s' "$(openssl rand -hex 16)" | gcloud secrets create saakshi-supervisor-key --data-file=- --replication-policy=automatic
gcloud iam service-accounts create saakshi-run --display-name="Saakshi Cloud Run runtime"
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=roles/aiplatform.user --condition=None
gcloud services enable firestore.googleapis.com
gcloud firestore databases create --location=$REGION --type=firestore-native      # the location cannot be changed afterwards
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=roles/datastore.user --condition=None
for S in saakshi-access-code saakshi-supervisor-key; do
  gcloud secrets add-iam-policy-binding $S --member=serviceAccount:$SA --role=roles/secretmanager.secretAccessor; done
PUBLIC_URL=https://saakshi-$(gcloud projects describe $PROJECT --format='value(projectNumber)').$REGION.run.app   # the service's own address, for receipt links and QR codes
gcloud run deploy saakshi --source . --region $REGION --service-account $SA --allow-unauthenticated \
  --min-instances=1 --max-instances=1 --timeout=3600 --cpu=1 --memory=512Mi \
  --set-env-vars=SAAKSHI_BACKEND=vertex,GOOGLE_CLOUD_PROJECT=$PROJECT,GOOGLE_CLOUD_LOCATION=$REGION,SAAKSHI_STORE=firestore,SAAKSHI_EXIT_WHEN_REPLACED=1,SAAKSHI_PUBLIC_URL=$PUBLIC_URL \
  --set-secrets=SAAKSHI_ACCESS_CODE=saakshi-access-code:latest,SAAKSHI_SUPERVISOR_KEY=saakshi-supervisor-key:latest
gcloud secrets versions access latest --secret=saakshi-access-code        # the code people type on the page
```

Deployed at https://saakshi-731134638234.us-central1.run.app (project `saakshi-920782`; revision `saakshi-00014-wgn` as of 6 Dec 2026, built from `main`: the post-test v2 build of 5 Dec (the re-ask and the tap notice, `PROJECT_STATUS.md` section 7c; revision `saakshi-00012-lxl`, the rollback if the new page ever has to go) with a revamped page (a front screen, header links and a new look; web files and one corrected message in `saakshi/engine.py`, `docs/FREEZE.md`; revision `saakshi-00013-n6t` is the first new look without the front screen: `gcloud run services update-traffic saakshi --region us-central1 --to-revisions=saakshi-00013-n6t=100`); `saakshi-00011-5g8` of 4 Dec is the frozen build that the single test run measured, and the rollback: `gcloud run services update-traffic saakshi --region us-central1 --to-revisions=saakshi-00011-5g8=100`; the supervisor agent is deployed separately). The secrets live in Secret Manager (`saakshi-access-code`, `saakshi-supervisor-key`), not in any file. To remove everything: `gcloud run services delete saakshi --region us-central1`.

Everything merged into `main` up to 5 Dec 2026 is deployed (the public receipt page and QR code `/r/{receipt_id}`, the facts page `/facts`, the confirmation-speed view, the four extra scripted demos, the re-ask). The recipe above sets `SAAKSHI_PUBLIC_URL`. After a deploy, check `/health` and `/facts`, one receipt link, and a voice session if you can.

Needs billing linked and these APIs enabled: Vertex AI, Cloud Run, Cloud Build, Artifact Registry, Secret Manager, Firestore. `.gcloudignore` keeps tests, docs and the evaluation code out of the upload.

- **What is stored, and what a restart does** (`SAAKSHI_STORE=firestore`):
  - Layout: `saakshi/{namespace}/audit/{seq}` (one document per audit entry), `saakshi/{namespace}/sales/{sale_id}` (the whole sale as JSON text, Decimals exact), `saakshi/{namespace}/sessions/{end time}` (the measurements of each finished voice session: turn latencies, turns, cost estimate), `saakshi/_usage_{date}` (voice seconds used that UTC day, so a restart does not hand back the daily allowance) and `saakshi/_current` (which namespace to load). Optional: `SAAKSHI_FIRESTORE_DATABASE` (default `(default)`) and `SAAKSHI_STORE_NAMESPACE`, which pins the namespace, so a reset made afterwards lasts only until the next start. `SAAKSHI_STORE` and `SAAKSHI_AUDIT_PATH` cannot be combined.
  - Writes never slow a tool call: they are queued and a background thread writes them in batches, a fraction of a second behind. Each batch holds whole operations (the audit entries an operation wrote together with the state of the sale it changed), so what is stored never disagrees with itself. A crash can lose the last fraction of a second of operations but not half of one; `/api/metrics` shows `storage.queued`, `write_errors` and `dropped`.
  - On start the audit chain is verified before anything is loaded. If it does **not** verify (an entry edited or missing), nothing is loaded or extended: the old records are left untouched, a new namespace is started, an error is logged and `/api/metrics` shows `storage.restore.status: "chain_broken"`. Committed receipts are also checked against their audit entry (`receipt_mismatches`). If Firestore cannot be read at start, the server refuses to start rather than begin an empty chain on top of the old one; Cloud Run then keeps serving the previous revision.
  - A sale that was still open (not yet confirmed by both sides) when the process ended is **cancelled on the record** at the next start (`sale_cancelled`, actor `system`): its voice session is gone. Sales waiting for a supervisor stay, and can be approved after a restart. A committed receipt keeps whatever is left of its 60-second undo window.
  - `POST /api/reset` (demo reset) starts a new namespace and leaves the old records where they are. To delete everything: delete the `saakshi` collection in the Firestore console, or `gcloud firestore databases delete --database='(default)'`.
  - **One writer at a time.** Cloud Run can run an old and a new instance side by side: on 1 Dec 2026 it started a second instance of this service and kept the first for 17 more minutes, and a deploy does the same. Each instance claims a lease document (`saakshi/_writer_{namespace}`) when it starts, and every batch it writes is conditional on that document being unchanged, so Firestore itself refuses the older instance's writes. The refused instance marks itself replaced: it accepts no more changes (HTTP 503; the voice tools answer that nothing was saved), the page shows "replaced: reload", and with `SAAKSHI_EXIT_WHEN_REPLACED=1` (in the recipe above) it shuts itself down five seconds later so every request goes to the newer one. The one operation that reveals the takeover is acknowledged but lost, so reload when the page says so. **Local runs against the same project take over the real service**: set `SAAKSHI_STORE_NAMESPACE=dev-yourname` for them.
  - Keep real personal data out: this is a prototype for synthetic sales (names included), and the database has no per-user access control beyond the service account.
- Health check: use `/health`. Cloud Run's [known issues](https://cloud.google.com/run/docs/known-issues) list some paths ending in "z" as reserved and recommend avoiding all of them; `/healthz` returned a Google 404 on this service and never reached the app's logs (it still works locally).
- To use an AI Studio key instead of Vertex: store it as a third secret, drop the three Vertex variables, and add `GEMINI_API_KEY=gemini-api-key:latest` to `--set-secrets`.
- Rotate a secret: `printf '%s' "$(openssl rand -hex 12)" | gcloud secrets versions add saakshi-access-code --data-file=-`, then `gcloud run services update saakshi --region $REGION --update-secrets=SAAKSHI_ACCESS_CODE=saakshi-access-code:latest` (a new revision picks up the new version).
- The server **refuses to start on a public address without `SAAKSHI_ACCESS_CODE`**. The access code protects the voice endpoint (which spends your credits) and the sale data; the supervisor key separately protects approvals. The page sends the code as the **first websocket message** and REST calls carry it in the `X-Saakshi-Code` header; a code in a URL is rejected on purpose, because URLs are written to access logs.
- `--allow-unauthenticated` only means Google does not add its own login; the app's code and key still apply. Delete the service after the event.
- Cost, **corrected after checking Google's docs**: with the defaults the CPU is throttled when idle, which is cheap, and `--min-instances=1` keeps the instance warm so in-memory sales survive between visits. But per the [WebSockets page](https://cloud.google.com/run/docs/triggering/websockets), an instance with **any open WebSocket connection is billed as instance-based billing** (CPU allocated and billed while it is open). Every open page of this app holds a websocket, so **close the tabs when you are not using it**: a tab left open overnight costs like an always-on instance. Do not add `--no-cpu-throttling`; it bills the CPU around the clock. Check current Cloud Run pricing for your region.

## 4. The supervisor agent

See `supervisor_agent/README.md` for deploy and registration in a Gemini Enterprise app. Deploying needs `pip install -r requirements-deploy.txt` and `gcloud auth application-default login`; `supervisor_agent/.agent_engine_config.json` makes the runtime scale to zero (the platform default keeps an instance running and billing all day). In short: copy `supervisor_agent/.env.example` to `.env`, then use `bash scripts/deploy_supervisor_agent.sh --probe on` (add `--yes-new` only for the first resource, or pass `--engine-id` to redeploy in place). Register the deployed agent in the app and try "What needs my attention?". A decision takes two typed steps by default (`SAAKSHI_CONFIRM_MODE=typed`): the agent shows a one-time phrase such as `APPROVE SK-0007 4821` and the supervisor types it back as the next message. Run `python scripts/preflight_supervisor.py` with a flagged sale pending, record the probe in `docs/GE_PROBE_SHEET.md`, then redeploy with `--probe off`; `DAY1_CHECKLIST.md` item 14 says what each answer means.

## 5. Demo video outline (about 100 s)

1. **0 to 10 s.** The problem in one line: one-sided sale slips and disputes at payment (a reported case: Rs 2,130 on the slip against Rs 2,300 on the official form, Rs 22,100 on 130 quintals; The Tribune, Nov 2024). Show the page with the "synthetic data" notice.
2. **10 to 35 s.** Live voice with a recorded market track playing from a speaker: the operator says a sale in mixed Hindi and Punjabi; the agent reads it back in the numbers people say (paanch sau, do hazaar paanch sau pachaasi); the seller interrupts to correct the rate and the agent follows.
3. **35 to 55 s.** Both confirm; the receipt commits; the mock SMS appears; show the trace and undo.
4. **55 to 80 s.** A below-reference-rate sale: "Waiting for supervisor"; in Gemini Enterprise the supervisor asks what needs attention, approves; verify the audit chain.
5. **80 to 100 s.** The metrics footer (confirmation time, latency, cost) and the headline evaluation numbers **with their intervals and the limits**. End on "Saakshi is a record aid; the official form remains the legal record."

Record with a headset, capture the screen and both voices, and keep the notice visible.

## 6. Plan for the week (solo, about 35 to 40 hours)

**This is the original week plan (30 Nov to 6 Dec).** The current plan, written after the 2 Dec research, is in `misc/IMPROVEMENT_PLAN_2026-12-02.md`, and the remaining work, with ready-made prompts for coding agents, is in `misc/CODING_AGENT_PROMPTS.md`.

| Day | Do | Done when |
|---|---|---|
| 1, 30 Nov | Checklist A (steps 1 to 8); ask Hack2skill the questions in checklist D; decide on credits | the voice path works or you know exactly what is rejected |
| 2, 1 Dec | Audition the audio; first dev run; tune prompt and VAD on dev; deploy the server to Cloud Run; start Gemini Enterprise app and agent registration (longest lead time) | dev report read; a public URL works from your phone |
| 3, 2 Dec | Agent live in Gemini Enterprise; ten-trial supervisor run; second dev round; **freeze** at the end of the day (`git init && git add -A && git commit` if this folder is not yet a repository; note the hash) | trials recorded; test split not yet touched |
| 4, 3 Dec | Test split once, plus the seller-miss sensitivity runs; a real recorded noise track if you have one | `results/test.jsonl` and manifest saved |
| 5, 4 Dec | Analyse; write the findings honestly; 5 to 10 volunteer sessions if you can | report and tables final |
| 6, 5 Dec | Record and edit the demo video; write-up; LinkedIn build log tagged #BuildwithGemini | video and write-up ready |
| 7, 6 Dec | Buffer; submit | submitted |

If time runs short, cut in this order: volunteer sessions, sensitivity runs, the second dev round. Keep: the loud-noise run (H2), the supervisor trial, the video, and the limits. Dates come from the event microsite; the prototype submission form will arrive by email or Discord, so check it for the real deadline.

## 7. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| "No Gemini API key on the server" in the page | `GEMINI_API_KEY` not set in the shell that started the server |
| Badge says **locked**, or "That access code was not accepted" | Type the access code from Secret Manager (`saakshi-access-code`, 24 letters and numbers, no spaces). Console: Security, Secret Manager, the secret, Versions, the menu on version 1, View secret value |
| Mic permission denied | Browsers allow the mic only on `localhost` or HTTPS; use the Cloud Run URL on a phone |
| Trace shows "reduced settings (level 1 or 2)" | The server rejected an optional field; see checklist step 1 |
| Agent says a sale is saved but the receipt is not committed | It must not be able to; check the trace for what the tool returned and file it as a prompt bug |
| `OSError: sndfile library not found` | `apt install libsndfile1` (evaluation only) |
| Runner fails with 429 | `--concurrency 1`, or enable billing |
| `Refusing to listen ... without SAAKSHI_ACCESS_CODE` | Set a code; this is deliberate |
| `POST /api/reset` returns 409 | A demo or a voice session is running, or the audit log is on disk |
| New revision will not start; log shows `PermissionDenied`, `NotFound` or `FailedPrecondition` from Firestore | The API is not enabled, the database was not created, or the service account lacks `roles/datastore.user`. The previous revision keeps serving. |
| Page badge says **replaced: reload**, tools answer "unavailable" | A newer instance took over the stored record (see "One writer at a time"). Reload; if it persists, `gcloud run services describe saakshi` and check only one revision has traffic. |
| `/api/metrics` shows `storage.restore.status` `chain_broken` or `inconsistent` | The stored chain failed verification (see the runbook note on storage). The server started on a new namespace; the old records are untouched. Do not "fix" them: they are the evidence |
| The supervisor agent says it cannot tell who you are | The platform did not pass your identity, so the agent refuses every decision on purpose. Use the web panel, and see `DAY1_CHECKLIST.md` item 14 |
| Typed approval answers "does not name SK-0007" or "cannot tell whether you want to approve or deny" | Put one sale and one verb in the message: `approve SK-0007`. Then type the phrase it shows, exactly, as your next message (two minutes, three tries) |
