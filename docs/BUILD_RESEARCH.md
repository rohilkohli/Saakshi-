# Build research: what the Saakshi prototype needs (30 Nov 2026)

Purpose: find out, before writing code, what the prototype needs and which facts could break it. Method follows the repo's `literature-review` discipline (questions, recorded searches, stated boundary, verification at source), applied to a build question rather than a literature question.

## 1. Method and boundary
| Source | Used for | Not used / limits |
|---|---|---|
| `paper-lookup` skill (arXiv API plus its Atom parser) | Evidence on numerals in Indic ASR, noise protocols, voice-agent evaluation | Two query batches only; arXiv is not peer reviewed; strict AND queries returned little, so absence is not evidence |
| `literature-review` skill | Workflow discipline: questions, search record, evidence ledger | Not a systematic review |
| `research-lookup`, `parallel-web`, `exa-search` skills | Not used | They need API keys (`PARALLEL_API_KEY`, `EXA_API_KEY`) that are not set here |
| Official docs, fetched directly | Gemini API (AI Studio) Live docs, Agent Platform Live docs, Gemini Enterprise docs, TTS docs | Pages read as of 29 to 30 Nov 2026 |
| SDK introspection | `google-genai` 2.34.0 and `google-adk` 2.15.1 installed in a venv; field names and method signatures read from the installed code | No API key, so **nothing was called against the live service** |
| Reference code | Google's `plain-js-python-sdk-demo-app` (Apache-2.0), read in full | Not run |

## 2. Questions and answers
**Q1. How do we call `gemini-3.8-live` from Python?**
`client = genai.Client(http_options={"api_version": "v1beta"})` reads an AI Studio key from the environment; `genai.Client(vertexai=True, project=..., location=...)` is the Google Cloud path (Google's sample uses it with `us-central1`). Then `async with client.aio.live.connect(model="gemini-3.8-live", config=...) as session`. Audio in is raw 16-bit PCM at 16 kHz sent with `session.send_realtime_input(audio=types.Blob(data=chunk, mime_type="audio/pcm;rate=16000"))`; audio out is 24 kHz PCM in `response.data`. Response modality is AUDIO only; enable `output_audio_transcription` to get text. [Doc, SDK]

**Q2. What can we configure?** (verified against the installed SDK)
- `input_audio_transcription=AudioTranscriptionConfig(custom_vocabulary=[...], language_codes=[...])`: biases recognition toward listed terms; the docs say up to 1,000 terms but best results with up to 100.
- `AudioTranscriptionConfig` also exposes `diarization` ("configures speaker diarization") and `mode` (`VERBATIM` default, `SMART` removes disfluencies). Whether `gemini-3.8-live` honours diarization is **unknown**; it could help separate operator and seller. Treat as a Day-1 experiment. Use `VERBATIM`, because disfluency removal could drop repeated digits.
- `realtime_input_config.automatic_activity_detection`: `start_of_speech_sensitivity`, `end_of_speech_sensitivity`, `prefix_padding_ms`, `silence_duration_ms`. Google's example uses a 100 ms silence; hesitant speakers saying numbers in pieces need a longer value (we default to 700 ms and make it configurable).
- `session_resumption`, `context_window_compression`, `explicit_vad_signal`, `history_config`, `speech_config(voice_config, language_code)`.
- `send_client_content(turns=Content(...), turn_complete=True)` can inject a system note mid-session; `turn_complete=True` interrupts active generation. [SDK, Doc]

**Q3. How does tool calling behave?**
Functions are non-blocking by default (`behavior` can be set to `BLOCKING`). `FunctionResponse` has `id`, `name`, `response` and a `scheduling` field (`SILENT`, `WHEN_IDLE`, `INTERRUPT`). The Agent Platform docs add that a **user barge-in cancels generation and discards pending function calls**, and the server reports the cancelled call ids (`tool_call_cancellation` on the message). Google's guidance: one tool call per turn works best; return informative statuses (`status`, `retryable`, `message`) so 3.8 does not sweep with repeated calls; cap consecutive calls. [Doc, SDK]
Decision: tools run synchronously in-process, are idempotent, and the bridge pushes a state note to the model after any cancellation.

**Q4. What can we reuse?**
Google's demo app has the exact shape we need: FastAPI WebSocket proxy (`main.py`), a Gen AI SDK wrapper (`gemini_live.py`), and a dependency-free browser client with an AudioWorklet (`pcm-processor.js`), downsampling to 16 kHz, Int16 conversion and scheduled 24 kHz playback with interruption support. It buffers 4,096 samples (about 85 ms at 48 kHz); Google's best practice says 20 to 40 ms chunks, so we shrink that. Licence Apache-2.0: keep attribution in `NOTICE`. [Code]

**Q5. How do we make Hindi and Punjabi test audio?**
`gemini-3.8-flash-tts` (and `-flash-lite-tts`) list Hindi and Punjabi among 130+ and 100+ languages; call via `client.interactions.create(model=..., input=[...], response_format={"type":"audio"}, generation_config={"speech_config":[{"voice":"Kore"}]})` and base64-decode `interaction.output_audio.data` (the installed SDK exposes `client.interactions`). Multi-speaker is supported. **Limit:** synthetic speech is cleaner than real speech and comes from the same model family; the harness reports this and takes optional human recordings. [Doc, SDK]

**Q6. How should the noise protocol work?**
VAmoS (arXiv 2609.38512) mixed street, café and television backgrounds into the caller audio, scaling each asset by measured RMS to a fixed fraction of reference speech energy, explicitly **not** an instantaneous SNR; television was the hardest. Other benchmarks use SNR grids. Decision: mix at stated SNRs (RMS over speech-active frames), report the realised SNR per run, and cover: quiet, mandi-like (engine rumble, horn bursts, babble) at 10 dB and 5 dB, and television-like chatter at 5 dB. Procedural noise needs no download; a user-recorded mandi track can be dropped in. VAANI (arXiv 2609.02474) annotates real Indian field recordings with noise events, which is a possible real-noise source but was not downloaded. [Preprint]

**Q7. How do we get the supervisor agent into Gemini Enterprise?**
Admins register an ADK agent hosted on Agent Runtime with a Gemini Enterprise app (console: app, Agents, Add agent, Custom agent via Agent Runtime; or REST; or one Agents CLI command). Registered agents receive the user's email; Model Armor must be configured in the agent's own code; registration consumes the project's daily agent-creation quota. `google-adk` 2.15.1 constructs an `Agent(name, model, instruction, tools=[python functions])` (checked offline) and ships an `adk` CLI with `deploy`, `eval` and `api_server`. The Agents CLI is on PyPI as `google-agents-cli` (the docs call the command `agents-cli`). The agent's tools must reach our server, so the server needs a public URL with a shared secret when running on Agent Runtime. [Doc, SDK]

**Q8. Which rule defaults are defensible?**
Wheat MSP: Rs 2,585 per quintal for the 2026-27 marketing season; Rs 2,610 for 2027-28 (news reports of the 30 Sep 2026 Cabinet decision). Wheat moisture: 12% is the standard limit, with relaxation toward 14% and a value cut in some years (several news reports). **Paddy's 17% moisture norm was not verified**, so the default config ships wheat only and paddy is an explicit, unverified placeholder. All rule values are configuration, not logic, and are labelled illustrative. [News]

**Q9. What does the literature say about numerals?**
SCRIBE (arXiv 2605.20712) separates numeral error rate from lexical, punctuation and entity errors for Indic ASR because a single WER hides them. SpeechEvalX (arXiv 2610.17619) found number and negation edits cost 22 to 26 points of tool-call accuracy. Together they support scoring **numeric tool arguments**, not transcripts.

## 3. Decisions that follow
1. Build a deterministic core first (Decimal arithmetic, rules, two-party state machine, idempotent commit, hash-chained audit log) with unit tests; it needs no credentials.
2. Tools (as built): `propose_receipt`, `correct_receipt`, `record_confirmation`, `cancel_receipt`, `undo_receipt`, `get_receipt_status`; open loop has no `record_confirmation`. There is **no `commit_receipt`**: the engine commits when the second party confirms the current version, one fewer step for the model to forget or to lose to a barge-in. Receipt sending is automatic and mocked. Every result carries `status`, `retryable`, `message`, `suggested_next_step`. (The first plan listed `commit_receipt`; this supersedes it.)
3. Three protocols from one engine (`closed_loop`, `open_loop`, and `open_loop_extra_turn` as a control for "more talking, no confirmation") so the paired comparison changes only the verification step.
4. "Clarify" flags (implausible weight, rate or moisture, the likely sign of a misheard digit) block the read-back and force a re-check; missing fields are caught at the tool call; "approval" flags (below reference rate, moisture over limit, scale mismatch) need a supervisor.
5. Log two-party confirmation time (read-back start to second confirmation) in the engine so the harness and UI read the same number.
6. Live bridge adapted from Google's sample, with latency, cost and cancellation handling, and an injectable session factory so it is tested with a fake session.
7. Evaluation harness: scenario generator with ground truth, SNR mixer with procedural noise, Gemini TTS synthesizer, runner, analysis (exact McNemar, Wilson intervals), plus a simulator to test the analysis.
8. Supervisor agent: ADK agent whose tools call the server's REST API.

## 4. Not verifiable here (check on Day 1)
- Whether `gemini-3.8-live` accepts `diarization`, and how well it understands Hindi and Punjabi numbers.
- Free-tier concurrency for Live sessions; whether the hackathon credit pays for Gemini Enterprise.
- The exact `interactions` TTS response format (WAV header, sample rate): the synthesizer reads it with `soundfile` and resamples, so it should adapt, but it has not run.
- Real-microphone behaviour of the browser client.

## 5. Search record
- arXiv (via `paper-lookup`), 30 Nov 2026, batch 1: Indic and Punjabi numerals and inverse text normalization with speech; SNR and babble noise robustness with LLMs; code-switched Hindi and Punjabi ASR with numbers or entities; voice agents with noise, tool calls and barge-in in 2026. Results: SCRIBE (2605.20712) relevant; the rest empty or off-topic.
- Earlier, 29 Nov 2026: voice-agent benchmarks (APEX-Voice 2609.34973, VAmoS 2609.38512, IndicFDB 2609.31967, SpeechEvalX 2610.17619, VAANI noise 2609.02474), reused here.
- Web: FCI wheat moisture norms (30 Nov 2026). Docs: ai.google.dev Live (tools, session management, capabilities, TTS), docs.cloud.google.com Live and Gemini Enterprise, google.github.io/agents-cli.

## 6. Evidence ledger
| Claim | Source | Grade |
|---|---|---|
| Model id `gemini-3.8-live`; audio 16 kHz in, 24 kHz out; AUDIO-only responses | ai.google.dev Live docs; Agent Platform model page | Doc |
| Custom vocabulary up to 1,000 terms, best at 100 or fewer | ai.google.dev Live capabilities | Doc |
| Config and message fields (`diarization`, `scheduling`, `tool_call_cancellation`, VAD fields) | Installed `google-genai` 2.34.0 | SDK |
| Barge-in discards pending function calls | docs.cloud.google.com Live language and voice page | Doc |
| Gemini 3.8 Flash TTS supports Hindi and Punjabi | ai.google.dev speech generation docs | Doc |
| ADK agents on Agent Runtime can be registered in Gemini Enterprise | docs.cloud.google.com Gemini Enterprise docs | Doc |
| Wheat MSP Rs 2,585 (2026-27), moisture 12% standard | News reports | News |
| Numeral errors are a distinct Indic ASR error class | arXiv 2605.20712 | Preprint |
| Noise mixed by RMS fraction, television hardest | arXiv 2609.38512 | Preprint |

## 7. What building taught us (30 Nov 2026)
Facts learned while writing the code, each from the installed SDK, the fetched docs or a check run here. They changed the design where noted.

| Finding | Source | Effect |
|---|---|---|
| `send_client_content` works for the whole session on Gemini 3.8 and 3.1, and `turn_complete=true` interrupts generation | Live API capabilities page (fetched) | State notes after a cancelled tool call use `turn_complete=False`, so they add context without cutting the model off |
| `connect()` reads the server's first message, so a rejected config raises at connect time | `google-genai` 2.34 `live.py` | Makes the three-level config ladder possible: one rejected optional field cannot stop a demo |
| `LiveServerContent.interaction_status` is `IN_PROGRESS`, `REQUIRES_ACTION` or `IDLE`; with asynchronous reasoning `turn_complete` does not mean idle | SDK types; Live capabilities page | The runner treats only `IDLE` turn ends as "the agent finished" |
| `AudioTranscriptionConfig.mode` is an enum (`VERBATIM`, `SMART`), `diarization` a bool, `language_codes` optional hints (omitted means auto-detect), `custom_vocabulary` a list | SDK types | Config builder and its tests use the real types |
| The SDK exposes `voice_activity` (start and end of speech) and `tool_call_cancellation.ids` | SDK types | Cancellations are handled; `voice_activity` is not used yet (the end of speech is marked by the caller) |
| `num2words` does not support Hindi or Punjabi (`lang='hi'` raises) | Run here | Own number-word tables in `eval/numwords.py`; **not checked by a native speaker** |
| The TTS `interactions` response carries `output_audio` with `data`, `mime_type`, `sample_rate`; `speech_config` takes `voice`, `language`, `speaker` | SDK types | The synthesiser decodes WAV or raw 16-bit PCM and tries four request shapes |
| ADK 2.15.1: `FunctionTool(require_confirmation=...)`, `ToolContext.user_id`, declarations as `parameters_json_schema` | Installed `google-adk` | Supervisor tools ask for platform confirmation and refuse to act without an identity |
| Gemini 3.8 Flash is generally available as `gemini-3.8-flash` (introductory USD 0.75 and 3.75 per million tokens through the end of 2026) | https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash (search result, 30 Nov) | Default model of the supervisor agent |
| `adk deploy` has `agent_engine`, `cloud_run`, `docker` and `gke`; the Agent Engine command takes `--project`, `--region`, `--display_name` | `adk deploy --help` | Deployment commands in `supervisor_agent/README.md` |

Bugs the tests caught before any real run (all fixed): an attribute named `_handle` shadowed the message-handler method, so the receive loop died on its first message; an empty `AuditLog` is falsy, so `audit or AuditLog()` silently discarded the log the server had configured; a fetch helper spread the caller's options after its own headers and dropped `Content-Type`; a CSS `display: flex` overrode the `hidden` attribute and showed a banner that should have been hidden. The lesson for Day 1: expect the live service to find a few more.

Added 1 Dec 2026, from https://ai.google.dev/gemini-api/docs/pricing (raw page fetched): `gemini-3.8-live` is **free of charge on the free tier** for input and output, and the free tier's data **may be used to improve products** (the paid tier's may not). Paid prices per million tokens: text in USD 0.75, text out 4.50, audio in 3.00 (about USD 0.005 a minute), audio out 12.00 (about USD 0.018 a minute); **output price includes thinking tokens**. The page lists no concurrency limit for the Live model; the rate-limits page says limits vary by model and are per project, so check the AI Studio rate-limit view (checklist step 12). A forum thread says an older Live preview was not on the free tier; that is not the case for 3.8 on the pricing page, but a free key can still hit quota errors.
