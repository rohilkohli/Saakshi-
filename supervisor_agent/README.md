# Saakshi supervisor agent (Google ADK)

A supervisor opens this agent, hears which sales the voice agent flagged and why, and tells it to approve or deny one. The agent relays the decision to the Saakshi server, which enforces the rules and writes the audit entry with the supervisor's identity.

| Tool | Does | Confirmation |
|---|---|---|
| `list_pending_approvals` | sales waiting for a decision, with flags in plain words and who confirmed | no |
| `get_sale` | one sale in full, with version history | no |
| `approve_sale` | commits a flagged sale | **yes** (`require_confirmation`, default on) |
| `deny_sale` | refuses a flagged sale | **yes** |
| `daily_summary` | counts, committed value, corrections, confirmation time | no |

Safety, strongest first: the **server** requires the supervisor key, refuses the operator who took the sale, applies a decision once and logs it; the platform's **confirmation prompt** protects against instructions hidden in a sale (a seller's name is untrusted input); and the tools **refuse to act when the platform does not say who the supervisor is**. Details are in the docstring of `agent.py`.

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
2. `cp supervisor_agent/.env.example supervisor_agent/.env` and fill it in. **That file contains the supervisor key** (it is git-ignored); rotate the key after the event.
3. From the repository root: `adk deploy agent_engine --project=$PROJECT --region=us-central1 --display_name="Saakshi supervisor" supervisor_agent`. (`agents-cli deploy` from the Agents CLI, PyPI `google-agents-cli`, is the other route.)
4. In the Google Cloud console open **Gemini Enterprise**, choose your app, **Agents**, **Add agent**, **Custom agent via Agent Runtime**, and pick the deployed agent. Needs the Discovery Engine API enabled and the Gemini Enterprise Admin role. Registration consumes the project's daily agent-creation quota, so do not redeploy needlessly.
5. Open the app as a supervisor and ask: "What needs my attention?" then "Approve SK-0001, the seller agreed to the lower rate."

Registered agents receive the signed-in user's email, which is what `_supervisor_identity` reads (`tool_context.user_id`, then session state). Model Armor, if you want it, must be configured in the agent's own code. Whether the platform shows the confirmation prompt and passes the identity as expected is **unverified**: `docs/DAY1_CHECKLIST.md`, section C. If the prompt does not appear, set `SAAKSHI_REQUIRE_CONFIRMATION=0` and redeploy, knowing the consequence described there.

Sources for the model id (`gemini-3.8-flash`, generally available): https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash
