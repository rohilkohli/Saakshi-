# Saakshi supervisor agent (Google ADK)

A supervisor opens this agent, hears which sales the voice agent flagged and why, and tells it to approve or deny one. The agent relays the decision to the Saakshi server, which enforces the rules and writes the audit entry with the supervisor's identity.

Two confirmation modes, chosen with `SAAKSHI_CONFIRM_MODE`:

**`typed` (the default).** A decision takes two steps and the second cannot be completed by the model.

| Tool | Does |
|---|---|
| `list_pending_approvals` | sales waiting for a decision, with flags in plain words and who confirmed |
| `get_sale` | one sale in full, with version history |
| `request_approval` / `request_denial` | **decides nothing.** If the supervisor's own message names this sale and says approve (or deny), the server returns a one-time phrase such as `APPROVE SK-0007 4821` |
| `confirm_decision` | applies the decision, only if the supervisor's **own next message** holds the phrase |
| `daily_summary` | counts, committed value, corrections, confirmation time |

How the second step is protected: `confirm_decision` has no parameter for the phrase. The agent reads the supervisor's message from ADK's read-only `tool_context.user_content` and sends it to the server, which checks that it holds the exact phrase for this sale and this action, that it is the same supervisor who asked, that the sale has not changed, that two minutes have not passed, and that the phrase has not been used (three wrong tries burn it). The model sees the phrase in the tool result, but it has no way to hand it to the server. The server accepts digits typed in Hindi or Gurmukhi script, ignores case and extra spaces, and refuses a confirmation message longer than 300 characters (a copy of a whole conversation would contain the phrase the assistant showed). The rules for the first step (which words count as approve or deny, one sale per message, "do not approve" is refused as unclear) are in `saakshi/approval_challenge.py`; the Hindi and Punjabi word lists are a starting point that no native speaker has reviewed.

What this does **not** protect against: a supervisor who types a phrase without reading what it approves, and a platform that fills `user_content` with something other than the supervisor's latest message. The second is the open question in `docs/DAY1_CHECKLIST.md` item 14; if the platform gives no text at all, every decision is refused (it fails closed) and you decide in the web panel or switch modes.

**`platform`.** The older one-step design, with ADK's `require_confirmation`.

| Tool | Does | Confirmation |
|---|---|---|
| `approve_sale` | commits a flagged sale | **yes** (`require_confirmation`, `SAAKSHI_REQUIRE_CONFIRMATION`, default on) |
| `deny_sale` | refuses a flagged sale | **yes** |

The two modes cannot be combined on one tool: when ADK resumes a confirmed call, the "user message" it supplies is the confirmation response, not the supervisor's text (from reading the ADK 2.15 runner; not run against Gemini Enterprise). An unknown `SAAKSHI_CONFIRM_MODE` value is treated as `typed`.

Safety, strongest first: the **server** requires the supervisor key, refuses the operator who took the sale (it does not even issue them a phrase), applies a decision once and logs it with the supervisor's identity, the channel and how it was confirmed (`via: typed_confirmation`); the **typed phrase** (or, in platform mode, the platform's confirmation prompt) protects against instructions hidden in a sale, because a seller's name is untrusted input; and the tools **refuse to act when the platform does not say who the supervisor is**. Details are in the docstring of `agent.py`. Refused attempts to start a decision, which are what a prompt injection looks like from the server's side, are written to the audit log as `approval_challenge_refused` (at most five per approval).

## Run it locally

```bash
export SAAKSHI_SERVER_URL=http://127.0.0.1:8080       # the Saakshi server, started with a SAAKSHI_SUPERVISOR_KEY
export SAAKSHI_SUPERVISOR_KEY=...                       # the same key
export GOOGLE_API_KEY=...                               # for the agent's own model (gemini-3.8-flash), or use Vertex env vars
adk web .                                               # from the repository root; pick saakshi_supervisor
```

Locally there is no signed-in user, so the tools will say they cannot tell who you are and refuse to decide: that is intended. Use the web panel to approve locally, or test identity handling with `pytest tests/test_supervisor_agent.py`.

## Deploy and register in Gemini Enterprise

1. Deploy the Saakshi server to a public HTTPS URL first (`docs/RUNBOOK.md`, section 3).
2. Copy `supervisor_agent/.env.example` to `supervisor_agent/.env` and fill it in. **That file contains the supervisor key** (it is git-ignored); rotate the key after the event. The server URL must be HTTPS. Keep `SAAKSHI_SUPERVISOR_MODEL_LOCATION=global`: `gemini-3.8-flash` is not served at `us-central1` (a 404 when checked on 2026-12-03) but answers at `global`, and the agent itself can stay in the region. With the setting empty the model is called where `GOOGLE_CLOUD_LOCATION` points.
3. Install the deploy tools once (`pip install -r requirements-deploy.txt`: `adk deploy agent_engine` needs the agent platform SDK, which the test environment does not carry) and sign in for Python with `gcloud auth application-default login`. `supervisor_agent/.agent_engine_config.json` sets the runtime's size: it scales to zero when idle (the platform default keeps one instance running all day, which bills continuously), with 1 vCPU, 2 GiB and at most 2 instances. From the repository root, deploy with the probe on:

   ```bash
   bash scripts/deploy_supervisor_agent.sh --probe on --yes-new
   ```

   On later deployments, pass the existing Agent Runtime engine id to update it in place:

   ```bash
   bash scripts/deploy_supervisor_agent.sh --probe on --engine-id "$AGENT_ENGINE_ID"
   ```

   The script checks the required settings, shows a redacted command, and runs `adk deploy agent_engine`; `--dry-run` checks the command without deploying. Creating a new resource uses the daily creation quota, so the script requires `--yes-new` when no engine id is supplied. The script does not call `gcloud`.
4. In the Google Cloud console open **Gemini Enterprise**, choose your app, **Agents**, **Add agent**, **Custom agent via Agent Runtime**, and pick the deployed agent. This needs the Discovery Engine API and the Gemini Enterprise Admin role. Registration consumes the project's daily agent-creation quota, so do not register needlessly.
5. Before testing a decision, run the preflight against a pending flagged sale:

   ```bash
   set -a
   . supervisor_agent/.env
   set +a
   python scripts/preflight_supervisor.py
   ```

   It checks the approval endpoint, issues a challenge, deliberately submits one wrong code, and verifies that the sale remains pending. It never completes a decision. Keep the access code and supervisor key in environment variables; the script does not print either.
6. Open the app as a supervisor and ask: "What needs my attention?" then "Approve SK-0001, the seller agreed to the lower rate." The agent answers with a phrase such as `APPROVE SK-0001 4821`; type it exactly as your next message. (In `platform` mode the platform's confirmation prompt appears instead.)
7. After the probe, redeploy with `--probe off` and the same engine id:

   ```bash
   bash scripts/deploy_supervisor_agent.sh --probe off --engine-id "$AGENT_ENGINE_ID"
   ```

   Record the live observations in [`docs/GE_PROBE_SHEET.md`](../docs/GE_PROBE_SHEET.md). See `docs/DAY1_CHECKLIST.md`, item 14, for what each answer means.

Registered agents receive the signed-in user's email, which is what `_supervisor_identity` reads (`tool_context.user_id`, then session state). Model Armor, if you want it, must be configured in the agent's own code. Whether the platform passes the identity as expected, and whether `user_content` holds exactly the supervisor's latest message, are **unverified**: `docs/DAY1_CHECKLIST.md`, section C. Deploy once with `--probe on`, ask the agent to run its diagnostic (`probe_context`), then redeploy with `--probe off`.

Sources for the model id (`gemini-3.8-flash`, generally available): https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash
