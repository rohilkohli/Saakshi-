"""Bridge between a microphone/speaker stream and the Gemini Live API, with the Saakshi tools plugged in.

Adapted in structure from Google's Apache-2.0 `plain-js-python-sdk-demo-app` (see NOTICE): realtime audio in as 16 kHz
PCM, audio out as 24 kHz PCM, a receive loop that re-enters `session.receive()`, tool calls answered with
`send_tool_response`. Added here: a config ladder (so one rejected optional field cannot stop a demo), a state note after
a barge-in cancels a tool call, latency and cost metering, reconnect with a resumption handle, and an injectable session
factory so everything is tested with a fake session built from the SDK's own message types.

NOT VERIFIED AGAINST THE LIVE SERVICE (no API key where this was written): see docs/DAY1_CHECKLIST.md.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Awaitable, Callable, Optional

from google import genai
from google.genai import types

from .costs import CostMeter
from .models import SaleState
from .prompts import CUSTOM_VOCABULARY, LANGUAGE_HINTS, OPENING_LINE, build_system_instruction
from .tools import ToolDispatcher

log = logging.getLogger("saakshi.live")

IN_BYTES_PER_S = 16_000 * 2
OUT_BYTES_PER_S = 24_000 * 2
INPUT_MIME = "audio/pcm;rate=16000"


@dataclass
class LiveSettings:
    model: str = "gemini-3.8-live"
    backend: str = "ai_studio"  # ai_studio | vertex
    project: Optional[str] = None
    location: str = "us-central1"  # Google's team advised the US region for the hackathon
    voice: Optional[str] = None
    language_hints: Optional[list[str]] = field(default_factory=lambda: list(LANGUAGE_HINTS))
    vocabulary: list[str] = field(default_factory=lambda: list(CUSTOM_VOCABULARY))
    transcription_mode: str = "VERBATIM"  # SMART could drop repeated digits
    diarization: bool = False  # Day-1 experiment: not known to be honoured by gemini-3.8-live
    start_sensitivity: Optional[str] = "LOW"  # None leaves the server's default unchanged
    end_sensitivity: str = "LOW"  # tolerate hesitant, piecemeal number giving
    silence_duration_ms: int = 700
    prefix_padding_ms: int = 100
    resumption: bool = True
    compression: bool = False  # off by default: a one-sale session rarely reaches the trigger, and a rejected field would drop a whole level
    compression_trigger_tokens: int = 6000  # Vertex needs a trigger of at least 5,000
    compression_target_tokens: int = 3000
    tool_behavior: Optional[str] = "BLOCKING"
    greet: bool = True
    max_reconnects: int = 2
    # How the greeting and the state notes reach a running session. Google's Vertex guidance limits send_client_content to the initial
    # history and a confirmed bug there pollutes transcripts, so the route is a setting until a live test settles it:
    #   client_content (as first built) | realtime_text (greeting only; state notes are not sent, the model can call get_receipt_status) | off
    midsession_text: str = "client_content"
    # Re-ask (added after the single test run, 5 Dec 2026; see docs/EVAL_PROTOCOL.md, "Post-test v2"). When people in the room have said nothing, or
    # the agent has not answered what they said, for this many seconds while the sale still waits for someone, the bridge asks the model to ask
    # again. At most `stall_max_nudges` times per waiting state, and 0 turns it off. A nudge never confirms anything: the model is told that
    # silence, noise and another person's voice are not a yes.
    stall_nudge_s: float = 8.0
    stall_max_nudges: int = 2

    @staticmethod
    def from_env() -> "LiveSettings":
        e = os.environ.get
        ls = LiveSettings(
            model=e("SAAKSHI_MODEL", "gemini-3.8-live"),
            backend="vertex" if e("SAAKSHI_BACKEND", "").lower() == "vertex" or e("GOOGLE_GENAI_USE_VERTEXAI") in ("1", "true", "True") else "ai_studio",
            project=e("GOOGLE_CLOUD_PROJECT"), location=e("GOOGLE_CLOUD_LOCATION", "us-central1"), voice=e("SAAKSHI_VOICE") or None,
            diarization=e("SAAKSHI_DIARIZATION", "0") in ("1", "true", "True"),
            silence_duration_ms=int(e("SAAKSHI_SILENCE_MS", "700")),
            tool_behavior=(e("SAAKSHI_TOOL_BEHAVIOR", "BLOCKING") or None),
            compression=e("SAAKSHI_COMPRESSION", "0") in ("1", "true", "True"),
            compression_trigger_tokens=int(e("SAAKSHI_COMPRESSION_TRIGGER", "6000")),
            compression_target_tokens=int(e("SAAKSHI_COMPRESSION_TARGET", "3000")),
            midsession_text=midsession_mode(e("SAAKSHI_MIDSESSION_TEXT", "client_content")),
            stall_nudge_s=float(e("SAAKSHI_STALL_NUDGE_S", "8")),
            stall_max_nudges=int(e("SAAKSHI_STALL_MAX_NUDGES", "2")),
        )
        if "SAAKSHI_LANGUAGE_HINTS" in os.environ:
            ls.language_hints = [x for x in e("SAAKSHI_LANGUAGE_HINTS", "").split(",") if x] or None
        return ls


MIDSESSION_MODES = ("client_content", "realtime_text", "off")


def midsession_mode(value: str) -> str:
    v = (value or "").strip().lower()
    if v not in MIDSESSION_MODES:
        raise ValueError(f"SAAKSHI_MIDSESSION_TEXT must be one of {', '.join(MIDSESSION_MODES)}, not {value!r}")
    return v


def sdk_version() -> str:
    """The google-genai version actually installed (the deployed image once differed from the one the tests ran on)."""
    try:
        from importlib import metadata
        return metadata.version("google-genai")
    except Exception:  # noqa: BLE001
        return "unknown"


def make_client(ls: LiveSettings) -> genai.Client:
    if ls.backend == "vertex":
        return genai.Client(vertexai=True, project=ls.project or os.environ["GOOGLE_CLOUD_PROJECT"], location=ls.location)
    return genai.Client(http_options={"api_version": "v1beta"})  # key from GEMINI_API_KEY or GOOGLE_API_KEY


def build_live_config(ls: LiveSettings, system_instruction: str, declarations: list[dict[str, Any]], level: int = 0) -> types.LiveConnectConfig:
    """Level 0 = everything we want. Level 1 drops transcription extras, resumption, compression and tool behaviour.
    Level 2 is the bare minimum that can still run the demo. The bridge steps down only if the server rejects a level."""
    decls = [{k: v for k, v in d.items() if not (level >= 1 and k == "behavior")} for d in declarations]
    cfg: dict[str, Any] = {
        "response_modalities": ["AUDIO"],
        "system_instruction": types.Content(parts=[types.Part(text=system_instruction)]),
        "tools": [types.Tool(function_declarations=[types.FunctionDeclaration.model_validate(d) for d in decls])],
        "output_audio_transcription": types.AudioTranscriptionConfig(),
        "input_audio_transcription": types.AudioTranscriptionConfig(),
    }
    if level == 0:
        extras: dict[str, Any] = {"mode": getattr(types.AudioTranscriptionConfigMode, ls.transcription_mode, None)}
        if ls.vocabulary:
            extras["custom_vocabulary"] = ls.vocabulary
        if ls.language_hints:
            extras["language_codes"] = ls.language_hints
        if ls.diarization:
            extras["diarization"] = True
        cfg["input_audio_transcription"] = types.AudioTranscriptionConfig(**{k: v for k, v in extras.items() if v is not None})
        if ls.resumption:
            cfg["session_resumption"] = types.SessionResumptionConfig()
        if ls.compression:
            cfg["context_window_compression"] = types.ContextWindowCompressionConfig(
                trigger_tokens=ls.compression_trigger_tokens, sliding_window=types.SlidingWindow(target_tokens=ls.compression_target_tokens))
    if level <= 1:
        aad: dict[str, Any] = {
            "end_of_speech_sensitivity": getattr(types.EndSensitivity, f"END_SENSITIVITY_{ls.end_sensitivity}"),
            "prefix_padding_ms": ls.prefix_padding_ms,
            "silence_duration_ms": ls.silence_duration_ms,
        }
        if ls.start_sensitivity is not None:
            aad["start_of_speech_sensitivity"] = getattr(
                types.StartSensitivity, f"START_SENSITIVITY_{ls.start_sensitivity}")
        cfg["realtime_input_config"] = types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(**aad))
    if ls.voice and level <= 1:
        cfg["speech_config"] = types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=ls.voice)))
    return types.LiveConnectConfig(**cfg)


def dropped_fields(level: int, ls: LiveSettings) -> list[str]:
    """What a lower config level took away compared with level 0, in words, so a quiet downgrade is never silent."""
    out: list[str] = []
    if level >= 1:
        if ls.vocabulary:
            out.append("custom vocabulary")
        if ls.language_hints:
            out.append("language hints " + ",".join(ls.language_hints))
        out.append("transcription mode" + (" and diarization" if ls.diarization else ""))
        if ls.resumption:
            out.append("session resumption")
        if ls.compression:
            out.append("context window compression")
        if ls.tool_behavior:
            out.append(f"tool behaviour {ls.tool_behavior}")
    if level >= 2:
        out.append("voice activity settings (sensitivity, silence duration, padding)")
        if ls.voice:
            out.append(f"voice {ls.voice}")
    return out


SessionFactory = Callable[[int, Optional[str]], AbstractAsyncContextManager]


def default_session_factory(ls: LiveSettings, system_instruction: str, declarations_for: Callable[[Optional[str]], list[dict[str, Any]]]) -> SessionFactory:
    client = make_client(ls)

    def factory(level: int, handle: Optional[str]) -> AbstractAsyncContextManager:
        cfg = build_live_config(ls, system_instruction, declarations_for(ls.tool_behavior), level)
        if handle:
            cfg.session_resumption = types.SessionResumptionConfig(handle=handle)
        return client.aio.live.connect(model=ls.model, config=cfg)

    return factory


@dataclass
class BridgeEvent:
    type: str
    ts: float
    data: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        """JSON-safe form; raw audio is replaced by its length (audio travels as binary frames)."""
        d = {k: (len(v) if isinstance(v, (bytes, bytearray)) else v) for k, v in self.data.items()}
        return {"type": self.type, "ts": self.ts, **d}


class ConnectError(RuntimeError):
    pass


class LiveAgentSession:
    def __init__(self, dispatcher: ToolDispatcher, settings: Optional[LiveSettings] = None, *,
                 session_factory: Optional[SessionFactory] = None, clock: Callable[[], float] = time.monotonic,
                 greet: Optional[bool] = None, on_event: Optional[Callable[[BridgeEvent], None]] = None,
                 sleep: Optional[Callable[[float], Awaitable[None]]] = None) -> None:
        self.dispatcher = dispatcher
        self.engine = dispatcher.engine
        self.settings = settings or LiveSettings()
        self.system_instruction = build_system_instruction(self.engine.protocol, self.engine.settings)
        self._decls = dispatcher.declarations
        self._factory = session_factory or default_session_factory(self.settings, self.system_instruction, self._decls)
        self._clock = clock
        self._greet = self.settings.greet if greet is None else greet
        self._on_event = on_event
        self._queue: asyncio.Queue[Optional[BridgeEvent]] = asyncio.Queue()
        self._cm: Optional[AbstractAsyncContextManager] = None
        self._session: Any = None
        self._task: Optional[asyncio.Task] = None
        self._closing = False
        self._resume_handle: Optional[str] = None
        self._reconnects = 0
        self._reconnect_after_turn = False
        self._tools_this_turn = False
        self._speech_end_ts: Optional[float] = None
        self._sleep = sleep or asyncio.sleep
        # Stall tracking for the re-ask (see check_stall). All times are on self._clock.
        self._watch_task: Optional[asyncio.Task] = None
        self._idle_since: Optional[float] = None  # the model's turn is over and its speech has finished playing
        self._play_end = 0.0  # when the speech the model has sent so far finishes playing (estimated from the byte count)
        self._model_activity_ts = 0.0  # the last time the model did anything: audio, tool call, transcript
        self._heard_ts = 0.0  # the last time a person was heard (a transcript) or reported to have stopped speaking
        self._unanswered_ts: Optional[float] = None  # a person stopped speaking and the model has not reacted since
        self._nudge_sig: Optional[tuple] = None
        self._nudge_count = 0
        self._last_nudge_ts: Optional[float] = None
        self.nudges: list[dict[str, Any]] = []
        self.level = -1
        self.dropped: list[str] = []  # what the connected config level left out (empty at level 0)
        self.sdk_version = sdk_version()
        self.connect_errors: list[str] = []
        self.turn_latencies_s: list[float] = []
        self.tool_ms: list[float] = []
        self.transcript: list[dict[str, Any]] = []
        self.usage_log: list[dict[str, Any]] = []
        self.interruptions = 0
        self.cancelled_calls = 0
        self.turns = 0  # model turns finished (turn_complete events)
        self.started_at = 0.0
        import json as _json
        self.cost = CostMeter(self.engine.settings.pricing,
                              prompt_tokens=int((len(self.system_instruction) + len(_json.dumps(self._decls(None)))) / 4))

    # ------------------------------------------------------------------ events
    def _emit(self, type_: str, **data: Any) -> BridgeEvent:
        ev = BridgeEvent(type_, self._clock(), data)
        self._queue.put_nowait(ev)
        if self._on_event:
            try:
                self._on_event(ev)
            except Exception:  # noqa: BLE001
                log.exception("on_event callback failed")
        return ev

    async def events(self) -> AsyncIterator[BridgeEvent]:
        while True:
            ev = await self._queue.get()
            if ev is None:
                return
            yield ev

    # ------------------------------------------------------------------ connection
    async def _open(self, handle: Optional[str]) -> int:
        last: Optional[BaseException] = None
        for level in range(3):
            try:
                cm = self._factory(level, handle)  # building the config can fail too (bad value, missing key)
                session = await cm.__aenter__()
            except Exception as exc:  # noqa: BLE001 - the server rejected this config level, or the network failed
                last = exc
                self.connect_errors.append(f"level {level}: {type(exc).__name__}: {str(exc)[:300]}")
                log.warning("Live connect failed at config level %d: %s", level, exc)
                if _looks_like_auth_or_network(exc):
                    break  # a lower level cannot fix a bad key or no network
                continue
            self._cm, self._session = cm, session
            return level
        raise ConnectError("could not open a Live session: " + "; ".join(self.connect_errors)) from last

    async def start(self) -> "LiveAgentSession":
        self.started_at = self._clock()
        self.level = await self._open(None)
        self.dropped = dropped_fields(self.level, self.settings)
        if self.level > 0:
            log.warning("Live session connected at REDUCED config level %d; left out: %s", self.level, "; ".join(self.dropped))
        self._emit("setup", config_level=self.level, dropped=list(self.dropped), errors=list(self.connect_errors), model=self.settings.model,
                   protocol=self.engine.protocol.value, sdk_version=self.sdk_version)
        self._task = asyncio.create_task(self._receive_loop(), name="saakshi-live-receive")
        if self.settings.stall_nudge_s > 0 and self.settings.stall_max_nudges > 0 and self.settings.midsession_text != "off":
            self._watch_task = asyncio.create_task(self._watch_stalls(), name="saakshi-live-stall-watch")
        if self._greet:
            await self._greeting(OPENING_LINE[self.engine.protocol])
        return self

    async def _greeting(self, prompt: str) -> None:
        """Ask the model to speak first. Non-fatal: a text turn sent before any audio might be refused (the docs ask for
        `history_config.initial_history_in_client_content` when seeding history), so fall back to realtime text, then give up quietly."""
        mode = self.settings.midsession_text
        if mode == "off":
            return
        if mode != "realtime_text":
            try:
                await self.send_text(prompt, interrupt=True)
                return
            except Exception as exc:  # noqa: BLE001
                self._emit("error", message=f"greeting via client content failed ({type(exc).__name__}); trying realtime text")
        try:
            if self._session is not None:
                await self._session.send_realtime_input(text=prompt)
        except Exception as exc:  # noqa: BLE001
            self._emit("error", message=f"greeting failed ({type(exc).__name__}); the operator can just start speaking")

    async def stop(self) -> None:
        self._closing = True
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        await self._close_session()
        self.cost.end_turn()
        self._emit("closed", summary=self.summary())
        self._queue.put_nowait(None)

    async def _close_session(self) -> None:
        cm, self._cm, self._session = self._cm, None, None
        if cm is not None:
            try:
                await cm.__aexit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass

    async def __aenter__(self) -> "LiveAgentSession":
        return await self.start()

    async def __aexit__(self, *exc: Any) -> None:
        await self.stop()

    # ------------------------------------------------------------------ sending
    async def send_audio(self, pcm16_16k: bytes) -> None:
        if self._session is None or not pcm16_16k:
            return
        self.cost.add_input(len(pcm16_16k) / IN_BYTES_PER_S)
        await self._session.send_realtime_input(audio=types.Blob(data=pcm16_16k, mime_type=INPUT_MIME))

    async def end_audio_stream(self) -> None:
        if self._session is not None:
            await self._session.send_realtime_input(audio_stream_end=True)

    async def send_text(self, text: str, *, interrupt: bool = False) -> None:
        """Add a text turn. interrupt=True ends the user turn so the model answers now; False just appends context."""
        if self._session is None:
            return
        await self._session.send_client_content(
            turns=types.Content(role="user", parts=[types.Part(text=text)]), turn_complete=interrupt)

    def mark_user_speech_end(self, ts: Optional[float] = None) -> None:
        """The caller (browser VAD or the eval runner) says the user stopped speaking; the next model audio ends a turn latency."""
        self._speech_end_ts = self._clock() if ts is None else ts
        self._heard_ts = max(self._heard_ts, self._speech_end_ts)
        self._unanswered_ts = self._speech_end_ts

    # ------------------------------------------------------------------ receiving
    async def _receive_loop(self) -> None:
        while not self._closing:
            try:
                got = False
                async for msg in self._session.receive():
                    got = True
                    await self._on_message(msg)
                if not got:
                    await asyncio.sleep(0.01)  # receive() returned at once: avoid a hot loop
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                if self._closing:
                    return
                self._emit("error", message=f"{type(exc).__name__}: {str(exc)[:300]}")
                if not await self._try_reconnect():
                    self._emit("closed", summary=self.summary(), reason=f"{type(exc).__name__}")
                    self._queue.put_nowait(None)
                    return

    async def _try_reconnect(self) -> bool:
        if self._resume_handle is None or self._reconnects >= self.settings.max_reconnects:
            return False
        self._reconnects += 1
        self._emit("reconnecting", attempt=self._reconnects)
        await self._close_session()
        try:
            self.level = await self._open(self._resume_handle)
        except Exception as exc:  # noqa: BLE001
            self._emit("error", message=f"reconnect failed: {exc}")
            return False
        await self._push_state_note("reconnected")
        return True

    async def _on_message(self, msg: Any) -> None:
        if getattr(msg, "setup_complete", None):
            self._emit("setup_complete", session_id=getattr(msg.setup_complete, "session_id", None))
        sc = getattr(msg, "server_content", None)
        if sc is not None:
            await self._on_server_content(sc)
        tc = getattr(msg, "tool_call", None)
        if tc is not None and getattr(tc, "function_calls", None):
            await self._on_tool_call(tc)
        canc = getattr(msg, "tool_call_cancellation", None)
        if canc is not None and getattr(canc, "ids", None):
            self.cancelled_calls += len(canc.ids)
            self._emit("tool_cancelled", ids=list(canc.ids))
            await self._push_state_note("tool call cancelled by an interruption")
        um = getattr(msg, "usage_metadata", None)
        if um is not None:
            raw = um.model_dump(exclude_none=True) if hasattr(um, "model_dump") else dict(um)
            self.usage_log.append(raw)
            self._emit("usage", usage=json.loads(json.dumps(raw, default=str)))
        upd = getattr(msg, "session_resumption_update", None)
        if upd is not None and getattr(upd, "new_handle", None) and getattr(upd, "resumable", True):
            self._resume_handle = upd.new_handle
        ga = getattr(msg, "go_away", None)
        if ga is not None:
            self._emit("go_away", time_left=str(getattr(ga, "time_left", "")))
            self._reconnect_after_turn = self._resume_handle is not None
        va = getattr(msg, "voice_activity", None)
        if va is not None:
            self._emit("voice_activity", kind=getattr(getattr(va, "voice_activity_type", None), "name", str(va)))

    async def _on_server_content(self, sc: Any) -> None:
        if getattr(sc, "interrupted", False):
            self.interruptions += 1
            self._speech_end_ts = None
            self._note_model_activity()
            self._emit("interrupted")
            if self._tools_this_turn:
                await self._push_state_note("interrupted after a tool call")
        it = getattr(sc, "input_transcription", None)
        if it is not None and getattr(it, "text", None):
            self._heard_ts = max(self._heard_ts, self._clock())
            self._add_transcript("input", it.text)
            self._emit("input_transcript", text=it.text, finished=bool(getattr(it, "finished", False)),
                       speaker=getattr(it, "speaker_label", None), language=getattr(it, "language_code", None))
        ot = getattr(sc, "output_transcription", None)
        if ot is not None and getattr(ot, "text", None):
            self._note_model_activity()
            self._add_transcript("output", ot.text)
            self._emit("output_transcript", text=ot.text, finished=bool(getattr(ot, "finished", False)))
        mt = getattr(sc, "model_turn", None)
        if mt is not None:
            for part in getattr(mt, "parts", None) or []:
                inline = getattr(part, "inline_data", None)
                if inline is not None and getattr(inline, "data", None):
                    self._on_audio(bytes(inline.data))
        if getattr(sc, "turn_complete", False):
            self.turns += 1
            self.cost.end_turn()
            self._tools_this_turn = False
            status = getattr(getattr(sc, "interaction_status", None), "name", None)
            self._note_model_activity()
            if status in (None, "IDLE", "INTERACTION_STATUS_UNSPECIFIED"):
                self._idle_since = max(self._clock(), self._play_end)  # quiet once its speech has played out
            self._emit("turn_complete", interaction_status=status)
            if self._reconnect_after_turn:
                self._reconnect_after_turn = False
                if await self._try_reconnect():
                    return

    def _on_audio(self, pcm: bytes) -> None:
        self.cost.add_output(len(pcm) / OUT_BYTES_PER_S)
        self._note_model_activity()
        self._play_end = max(self._play_end, self._clock()) + len(pcm) / OUT_BYTES_PER_S
        if self._speech_end_ts is not None:
            lat = max(0.0, self._clock() - self._speech_end_ts)
            self._speech_end_ts = None
            self.turn_latencies_s.append(lat)
            self._emit("latency", seconds=round(lat, 3))
        self._emit("audio", pcm=pcm)

    def _add_transcript(self, role: str, text: str) -> None:
        if self.transcript and self.transcript[-1]["role"] == role:
            self.transcript[-1]["text"] += text
        else:
            self.transcript.append({"role": role, "text": text, "ts": self._clock()})

    async def _on_tool_call(self, tc: Any) -> None:
        self._tools_this_turn = True
        self._note_model_activity()
        responses = []
        for fc in tc.function_calls:
            args = dict(fc.args or {})
            self._emit("tool_call", name=fc.name, args=args, id=fc.id)
            t0 = time.perf_counter()
            result = self.dispatcher.call(fc.name, args, call_id=fc.id)
            ms = (time.perf_counter() - t0) * 1000.0
            self.tool_ms.append(ms)
            self._emit("tool_result", name=fc.name, id=fc.id, result=result, ms=round(ms, 3))
            responses.append(types.FunctionResponse(id=fc.id, name=fc.name, response=result))
        await self._session.send_tool_response(function_responses=responses)

    async def _push_state_note(self, why: str) -> None:
        """Tell the model the authoritative sale state, appended as context without interrupting it."""
        note = self.engine.status_note()
        send = self.settings.midsession_text == "client_content"  # realtime text cannot be silent: it would make the model answer
        self._emit("state_note", why=why, note=note, sent=send)
        if self._session is not None and send:
            try:
                await self._session.send_client_content(
                    turns=types.Content(role="user", parts=[types.Part(text=note)]), turn_complete=False)
            except Exception as exc:  # noqa: BLE001
                self._emit("error", message=f"state note failed: {exc}")

    # ------------------------------------------------------------------ stalls (the re-ask)
    def _note_model_activity(self) -> None:
        """The model did something (spoke, called a tool, was cut off): nobody is waiting for it any more, and it is not idle."""
        self._model_activity_ts = self._clock()
        self._unanswered_ts = None
        self._idle_since = None

    async def notify_state_change(self, why: str) -> None:
        """Tell the model the sale changed outside the conversation (a tap on the screen). Silent: appended as context, no answer is asked for."""
        await self._push_state_note(why)

    def _wait_signature(self) -> Optional[tuple]:
        """What the engine is waiting for a PERSON to say, or None when nobody in the room needs to speak (a supervisor is
        pending, the sale is finished, or there is nothing to do). Used to count nudges per waiting state."""
        sales = self.engine.sale_objects()
        sale = sales[-1] if sales else None
        if sale is None:
            return ("no_sale",)
        if sale.state is SaleState.DRAFT and sale.open_clarify:
            return ("draft", sale.sale_id, sale.version, tuple(f.code.value for f in sale.open_clarify))
        if sale.state is SaleState.AWAITING_CONFIRMATION and sale.waiting_for:
            return ("confirm", sale.sale_id, sale.version, tuple(sale.waiting_for))
        return None

    async def _watch_stalls(self) -> None:
        while not self._closing:
            await self._sleep(0.5)
            if self._task is not None and self._task.done():
                return  # the receive loop ended: nobody is listening any more
            try:
                await self.check_stall()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - a failed nudge must never end the session
                self._emit("error", message=f"re-ask failed: {type(exc).__name__}: {str(exc)[:200]}")

    async def check_stall(self) -> Optional[dict[str, Any]]:
        """Send one re-ask if the conversation is stuck. Returns what was sent, or None.

        Stuck means the sale still waits for a person AND one of: (unanswered) a person finished speaking and the model has done
        nothing since; (silence) the model finished its turn and nobody has said anything since; (nudge_unanswered) the last
        nudge drew no reaction. Each needs `stall_nudge_s` seconds. A waiting state gets at most `stall_max_nudges` nudges."""
        ls = self.settings
        if ls.stall_nudge_s <= 0 or ls.stall_max_nudges <= 0 or ls.midsession_text == "off" or self._session is None or self._closing:
            return None
        now = self._clock()
        sig = self._wait_signature()
        if sig is None:
            self._nudge_sig, self._nudge_count = None, 0
            return None
        if sig != self._nudge_sig:
            self._nudge_sig, self._nudge_count = sig, 0
        if self._nudge_count >= ls.stall_max_nudges:
            return None
        gap = ls.stall_nudge_s
        kind, waited = "", 0.0
        if self._unanswered_ts is not None and (self._idle_since is None or self._idle_since <= self._unanswered_ts) \
                and now - self._unanswered_ts >= gap:
            kind, waited = "unanswered", now - self._unanswered_ts
        elif sig[0] != "no_sale" and self._idle_since is not None and self._heard_ts < self._idle_since and now - self._idle_since >= gap:
            kind, waited = "silence", now - self._idle_since
        elif self._last_nudge_ts is not None and self._model_activity_ts < self._last_nudge_ts and now - self._last_nudge_ts >= gap:
            kind, waited = "nudge_unanswered", now - self._last_nudge_ts
        if not kind:
            return None
        text = self._nudge_text(kind, sig, self._nudge_count, waited)
        if ls.midsession_text == "realtime_text":
            await self._session.send_realtime_input(text=text)
        else:
            await self.send_text(text, interrupt=True)
        self._nudge_count += 1
        self._last_nudge_ts = now
        self._unanswered_ts = None
        self._idle_since = None
        self._speech_end_ts = None  # the model's answer to a nudge is not a response time, so it stays out of the latency figures
        rec = {"at": now, "kind": kind, "stage": sig[0], "waiting_for": list(sig[3]) if sig[0] == "confirm" else [], "n": self._nudge_count,
               "waited_s": round(waited, 2)}
        self.nudges.append(rec)
        self._emit("nudge", **{k: v for k, v in rec.items() if k != "at"})
        return rec

    @staticmethod
    def _nudge_text(kind: str, sig: tuple, count: int, waited: float) -> str:
        """The note sent to the model. It states facts and asks for a short repeat; it never says anyone confirmed anything."""
        secs = max(1, int(round(waited)))
        stage = sig[0]
        who = sig[3][0] if stage == "confirm" else ""
        if kind == "unanswered":
            opening = f"[system] About {secs} seconds ago something was said and you did not answer. "
        else:
            opening = f"[system] About {secs} seconds have passed with no answer. "
        if stage == "confirm":
            body = f"The receipt (version {sig[2]}) is still waiting for the {who} to confirm it. "
            if kind == "unanswered":
                body += f"If the {who} clearly said yes, record it. If you could not make out what was said, "
            else:
                body += "Do not record anything from silence. "
            body += (f"ask the {who} again, in one short sentence, to say yes or to say what is wrong"
                     " (if you have not yet read the receipt aloud, read it now, word for word). Noise, silence or another person's voice is not a yes.")
            if count >= 1:
                body += f" Also say that the {who} can tap the '{who.capitalize()} confirms' button on the screen."
        elif stage == "draft":
            body = ("A value on the receipt is still waiting to be re-checked. If you understood the answer, correct the receipt with it; "
                    "otherwise ask your last question again, in one short sentence.")
        else:
            body = ("No sale is recorded yet. If a full sale was described, record it now with exactly what was said; otherwise ask, "
                    "in one short sentence, for the sale again: seller name, weight, moisture and rate. Never guess a number.")
        return opening + body

    # ------------------------------------------------------------------ reporting
    def summary(self) -> dict[str, Any]:
        lat = sorted(self.turn_latencies_s)
        return {
            "config_level": self.level, "dropped": self.dropped, "sdk_version": self.sdk_version, "midsession_text": self.settings.midsession_text,
            "connect_errors": self.connect_errors, "turn_latencies_s": [round(x, 3) for x in self.turn_latencies_s],
            "median_turn_latency_s": round(lat[len(lat) // 2], 3) if lat else None, "tool_ms_max": round(max(self.tool_ms), 3) if self.tool_ms else None,
            "turns": self.turns, "interruptions": self.interruptions, "cancelled_calls": self.cancelled_calls, "reconnects": self._reconnects,
            "nudges": [{k: v for k, v in n.items() if k != "at"} for n in self.nudges],
            "cost": self.cost.estimate(), "usage_messages": len(self.usage_log),
        }


def _looks_like_auth_or_network(exc: BaseException) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    text = str(exc).lower()
    return code in (401, 403, 429) or any(k in text for k in ("api key", "permission", "unauthenticated", "quota", "name or service", "connect call failed"))
