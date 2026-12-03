import asyncio
import json

import pytest
from google.genai import types

from conftest import FakeClock
from fake_live import (ApiError, FakeFactory, FakeLiveSession, audio_msg, cancel_msg, go_away_msg, input_tx_msg,
                       interrupted_msg, output_tx_msg, resumption_msg, tool_call_msg, turn_complete_msg, usage_msg)
from saakshi.engine import SaleEngine
from saakshi.live_bridge import (BridgeEvent, ConnectError, LiveAgentSession, LiveSettings, build_live_config, dropped_fields)
from saakshi.models import SaleState
from saakshi.tools import ToolDispatcher

PROPOSE = {"seller_name": "Gurmeet Singh", "quintals": 52, "extra_kg": 40, "moisture_pct": 11, "rate_per_quintal": 2585}


async def settle(n=30):
    for _ in range(n):
        await asyncio.sleep(0)


def make(factory=None, *, greet=False, clock=None, settings=None, protocol="closed_loop"):
    clock = clock or FakeClock()
    eng = SaleEngine(clock=clock, protocol=protocol, operator_id="operator@centre")
    disp = ToolDispatcher(eng)
    f = factory or FakeFactory()
    s = LiveAgentSession(disp, settings or LiveSettings(), session_factory=f, clock=clock, greet=greet)
    return s, f, eng, clock


async def drain(s, until=("closed",)):
    out = []
    async for ev in s.events():
        out.append(ev)
        if ev.type in until:
            break
    return out


def types_of(events):
    return [e.type for e in events]


@pytest.mark.asyncio
async def test_connects_at_level_zero_greets_and_streams_audio():
    s, f, eng, clock = make(greet=True)
    await s.start()
    sess = f.sessions[0]
    assert s.level == 0 and f.calls == [(0, None)]
    turns, complete = sess.content[0]
    assert complete is True and "greeting" in turns.parts[0].text.lower()
    await s.send_audio(b"\x01\x00" * 480)  # 30 ms at 16 kHz
    assert sess.audio_mimes == ["audio/pcm;rate=16000"] and len(sess.audio[0]) == 960
    assert s.cost.input_seconds == pytest.approx(0.03)
    await s.send_audio(b"")  # ignored
    assert len(sess.audio) == 1
    await s.stop()
    assert f.closed == 1


@pytest.mark.asyncio
async def test_model_audio_transcripts_latency_and_usage_become_events():
    s, f, eng, clock = make()
    await s.start()
    sess = f.sessions[0]
    s.mark_user_speech_end()
    clock.advance(1.4)
    sess.push(input_tx_msg("gehun Gurmeet"), input_tx_msg(" Singh"), usage_msg(),
              output_tx_msg("Namaste"), audio_msg(b"\x02\x00" * 2400), audio_msg(b"\x02\x00" * 2400), turn_complete_msg())
    await settle()
    await s.stop()
    evs = [e async for e in s.events()]
    t = types_of(evs)
    assert t.count("audio") == 2 and "latency" in t and "turn_complete" in t and "usage" in t
    assert s.summary()["turns"] == 1  # one finished model turn
    assert [e.data["seconds"] for e in evs if e.type == "latency"] == pytest.approx([1.4], abs=1e-3)  # one latency per user turn, not per chunk
    assert s.turn_latencies_s == pytest.approx([1.4], abs=1e-3)
    assert s.transcript == [{"role": "input", "text": "gehun Gurmeet Singh", "ts": s.transcript[0]["ts"]},
                            {"role": "output", "text": "Namaste", "ts": s.transcript[1]["ts"]}]
    assert s.cost.output_seconds == pytest.approx(0.2) and s.usage_log[0]["total_token_count"] == 140
    audio_ev = next(e for e in evs if e.type == "audio")
    assert audio_ev.to_json()["pcm"] == 4800 and json.dumps(audio_ev.to_json())  # bytes never reach JSON


@pytest.mark.asyncio
async def test_tool_call_runs_the_engine_and_answers_the_model():
    s, f, eng, clock = make()
    await s.start()
    sess = f.sessions[0]
    sess.push(tool_call_msg("propose_receipt", PROPOSE, "c1"))
    await settle()
    assert eng.status().sale.state is SaleState.AWAITING_CONFIRMATION
    (resp,) = sess.tool_responses[0]
    assert isinstance(resp, types.FunctionResponse) and resp.id == "c1" and resp.name == "propose_receipt"
    assert resp.response["state"] == "awaiting_confirmation" and "दो हज़ार पाँच सौ पचासी" in resp.response["readback"]["say_in_hindi"]
    sess.push(tool_call_msg("record_confirmation", {"party": "seller", "decision": "confirm", "version": 1}, "c2"),
              tool_call_msg("record_confirmation", {"party": "operator", "decision": "confirm", "version": 1}, "c3"))
    await settle()
    assert eng.status().sale.state is SaleState.COMMITTED
    assert len(s.tool_ms) == 3 and max(s.tool_ms) < 100
    await s.stop()
    names = [(e.type, e.data.get("name")) for e in [x async for x in s.events()] if e.type.startswith("tool")]
    assert names[:2] == [("tool_call", "propose_receipt"), ("tool_result", "propose_receipt")]


@pytest.mark.asyncio
async def test_interruption_after_a_tool_call_pushes_the_authoritative_state():
    s, f, eng, clock = make()
    await s.start()
    sess = f.sessions[0]
    sess.push(tool_call_msg("propose_receipt", PROPOSE, "c1"))
    await settle()
    sess.push(interrupted_msg())
    await settle()
    turns, complete = sess.content[-1]
    assert complete is False  # appended as context, does not interrupt the model
    text = turns.parts[0].text
    assert "SK-0001" in text and "awaiting_confirmation" in text and "waiting_for=seller,operator" in text
    assert s.interruptions == 1
    await s.stop()


@pytest.mark.asyncio
async def test_interruption_without_a_tool_call_adds_no_note():
    s, f, eng, clock = make()
    await s.start()
    f.sessions[0].push(interrupted_msg())
    await settle()
    assert f.sessions[0].content == [] and s.interruptions == 1
    await s.stop()


@pytest.mark.asyncio
async def test_cancelled_tool_call_is_reported_and_state_is_pushed_and_retry_is_safe():
    s, f, eng, clock = make()
    await s.start()
    sess = f.sessions[0]
    sess.push(tool_call_msg("propose_receipt", PROPOSE, "c1"), cancel_msg("c1"))
    await settle()
    assert s.cancelled_calls == 1 and "SK-0001" in sess.content[-1][0].parts[0].text
    sess.push(tool_call_msg("propose_receipt", PROPOSE, "c2"))  # the model retries the cancelled call
    await settle()
    assert len(eng.sale_objects()) == 1 and sess.tool_responses[-1][0].response["status"] == "unchanged"
    await s.stop()


@pytest.mark.asyncio
async def test_unknown_tool_and_bad_args_get_guidance_not_a_crash():
    s, f, eng, clock = make()
    await s.start()
    sess = f.sessions[0]
    sess.push(tool_call_msg("fly_to_moon", {}, "x1"), tool_call_msg("propose_receipt", {"seller_name": 7}, "x2"))
    await settle()
    assert sess.tool_responses[0][0].response["status"] == "unknown_tool"
    assert sess.tool_responses[1][0].response["status"] in ("invalid_value", "missing_fields")
    await s.stop()


@pytest.mark.asyncio
async def test_config_ladder_steps_down_and_records_why():
    f = FakeFactory(reject={0: ApiError(400, "bad field custom_vocabulary"), 1: ApiError(400, "bad field behavior")})
    s, _, _, _ = make(f)
    await s.start()
    assert s.level == 2 and [c[0] for c in f.calls] == [0, 1, 2]
    assert len(s.connect_errors) == 2 and "custom_vocabulary" in s.connect_errors[0]
    ev = next(e for e in [await s._queue.get()] if e)
    assert ev.type == "setup" and ev.data["config_level"] == 2 and len(ev.data["errors"]) == 2
    await s.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("code,text", [(401, "bad key"), (403, "permission denied"), (429, "quota")])
async def test_auth_and_quota_errors_do_not_trigger_pointless_retries(code, text):
    f = FakeFactory(reject={0: ApiError(code, text)})
    s, _, _, _ = make(f)
    with pytest.raises(ConnectError, match="could not open"):
        await s.start()
    assert [c[0] for c in f.calls] == [0]


@pytest.mark.asyncio
async def test_all_levels_rejected_is_a_clear_error():
    f = FakeFactory(reject={i: ApiError(400, f"nope {i}") for i in range(3)})
    s, *_ = make(f)
    with pytest.raises(ConnectError) as e:
        await s.start()
    assert "level 0" in str(e.value) and "level 2" in str(e.value)


@pytest.mark.asyncio
async def test_reconnects_with_the_resumption_handle_and_restores_state_context():
    s1, s2 = FakeLiveSession(), FakeLiveSession()
    f = FakeFactory([s1, s2])
    s, _, eng, _ = make(f)
    await s.start()
    s1.push(tool_call_msg("propose_receipt", PROPOSE), resumption_msg("handle-123"))
    await settle()
    s1.fail(ConnectionError("socket closed"))
    await settle(60)
    assert f.calls[-1] == (0, "handle-123") and s._reconnects == 1
    assert "SK-0001" in s2.content[-1][0].parts[0].text  # the new session is told where the sale stands
    ev_types = [e.type for e in [x async for x in _stop_and_collect(s)]]
    assert "reconnecting" in ev_types


async def _stop_and_collect(s):
    await s.stop()
    async for e in s.events():
        yield e


@pytest.mark.asyncio
async def test_without_a_handle_a_dropped_connection_ends_the_session_cleanly():
    s, f, *_ = make()
    await s.start()
    f.sessions[0].fail(ConnectionError("boom"))
    await settle(40)
    evs = [e async for e in s.events()]
    assert types_of(evs)[-1] == "closed" and any(e.type == "error" for e in evs)


@pytest.mark.asyncio
async def test_reconnect_attempts_are_bounded():
    sessions = [FakeLiveSession() for _ in range(4)]
    f = FakeFactory(sessions)
    s, *_ = make(f, settings=LiveSettings(max_reconnects=2))
    await s.start()
    for sess in sessions[:3]:
        sess.push(resumption_msg("h"))
        sess.fail(ConnectionError("x"))
        await settle(60)
    assert s._reconnects == 2
    evs = [e async for e in s.events()]
    assert evs[-1].type == "closed"


@pytest.mark.asyncio
async def test_go_away_reconnects_after_the_current_turn_finishes():
    s1, s2 = FakeLiveSession(), FakeLiveSession()
    f = FakeFactory([s1, s2])
    s, *_ = make(f)
    await s.start()
    s1.push(resumption_msg("h2"), go_away_msg(), audio_msg(b"\x00\x00" * 100))
    await settle()
    assert len(f.calls) == 1  # mid-turn: stay put
    s1.push(turn_complete_msg())
    await settle(60)
    assert f.calls[-1] == (0, "h2")
    await s.stop()


@pytest.mark.asyncio
async def test_stop_closes_everything_and_ends_the_event_stream():
    s, f, *_ = make()
    await s.start()
    await s.stop()
    evs = [e async for e in s.events()]
    assert evs[-1].type == "closed" and "cost" in evs[-1].data["summary"]
    await s.send_audio(b"\x00\x00")  # after stop: ignored, no error


@pytest.mark.asyncio
async def test_open_loop_session_has_no_confirmation_tool():
    s, f, eng, _ = make(protocol="open_loop")
    await s.start()
    f.sessions[0].push(tool_call_msg("propose_receipt", PROPOSE))
    await settle()
    assert f.sessions[0].tool_responses[0][0].response["state"] == "committed"
    assert "record_confirmation" not in s.dispatcher.tool_names and "Do NOT read the values back" in s.system_instruction
    await s.stop()


# ------------------------------------------------------------------ config builder
DECLS = ToolDispatcher(SaleEngine()).declarations


def test_level_zero_config_carries_every_feature():
    cfg = build_live_config(LiveSettings(voice="Despina", compression=True), "sys", DECLS("BLOCKING"), 0)
    ait = cfg.input_audio_transcription
    assert ait.custom_vocabulary and len(ait.custom_vocabulary) <= 100 and ait.language_codes == ["hi-IN", "pa-IN", "en-IN"]
    assert ait.mode is types.AudioTranscriptionConfigMode.VERBATIM and not ait.diarization
    vad = cfg.realtime_input_config.automatic_activity_detection
    assert vad.silence_duration_ms == 700 and vad.end_of_speech_sensitivity is types.EndSensitivity.END_SENSITIVITY_LOW
    assert vad.start_of_speech_sensitivity is types.StartSensitivity.START_SENSITIVITY_LOW
    assert cfg.session_resumption is not None and cfg.context_window_compression is not None
    assert cfg.response_modalities == ["AUDIO"] and cfg.output_audio_transcription is not None
    assert cfg.speech_config.voice_config.prebuilt_voice_config.voice_name == "Despina"
    fds = cfg.tools[0].function_declarations
    assert len(fds) == 6 and all(d.behavior is types.Behavior.BLOCKING for d in fds)
    assert cfg.system_instruction.parts[0].text == "sys"


def test_unset_start_sensitivity_omits_the_field_and_default_stays_low():
    default_cfg = build_live_config(LiveSettings(), "s", DECLS("BLOCKING"), 0)
    assert default_cfg.realtime_input_config.automatic_activity_detection.start_of_speech_sensitivity is (
        types.StartSensitivity.START_SENSITIVITY_LOW)

    unset_cfg = build_live_config(LiveSettings(start_sensitivity=None), "s", DECLS("BLOCKING"), 0)
    vad = unset_cfg.realtime_input_config.automatic_activity_detection
    assert vad.start_of_speech_sensitivity is None
    assert "start_of_speech_sensitivity" not in vad.model_dump(exclude_none=True)


def test_lower_levels_remove_risky_options_progressively():
    ls = LiveSettings(voice="Despina", diarization=True)
    l0 = build_live_config(ls, "s", DECLS("BLOCKING"), 0)
    assert l0.input_audio_transcription.diarization is True
    l1 = build_live_config(ls, "s", DECLS("BLOCKING"), 1)
    assert not l1.input_audio_transcription.custom_vocabulary and l1.session_resumption is None
    assert all(d.behavior is None for d in l1.tools[0].function_declarations)
    assert l1.realtime_input_config is not None and l1.speech_config is not None
    l2 = build_live_config(ls, "s", DECLS("BLOCKING"), 2)
    assert l2.realtime_input_config is None and l2.speech_config is None and l2.session_resumption is None
    assert l2.tools and l2.output_audio_transcription is not None


def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("SAAKSHI_BACKEND", "vertex")
    monkeypatch.setenv("SAAKSHI_SILENCE_MS", "900")
    monkeypatch.setenv("SAAKSHI_DIARIZATION", "1")
    monkeypatch.setenv("SAAKSHI_LANGUAGE_HINTS", "")
    monkeypatch.setenv("SAAKSHI_TOOL_BEHAVIOR", "")
    ls = LiveSettings.from_env()
    assert ls.backend == "vertex" and ls.silence_duration_ms == 900 and ls.diarization and ls.language_hints is None and ls.tool_behavior is None
    assert build_live_config(ls, "s", DECLS(None), 0).input_audio_transcription.language_codes is None


@pytest.mark.asyncio
async def test_a_refused_greeting_falls_back_to_realtime_text_and_never_blocks_the_session():
    class Picky(FakeLiveSession):
        def __init__(self):
            super().__init__()
            self.texts = []

        async def send_client_content(self, *, turns=None, turn_complete=True):
            raise RuntimeError("client content not allowed before audio")

        async def send_realtime_input(self, *, text=None, **kw):
            if text is not None:
                self.texts.append(text)
            return await super().send_realtime_input(**kw)

    sess = Picky()
    s, f, eng, _ = make(FakeFactory([sess]), greet=True)
    await s.start()
    assert sess.texts and "greeting" in sess.texts[0].lower()
    evs = []
    await s.stop()
    async for e in s.events():
        evs.append(e)
    assert any(e.type == "error" and "client content failed" in e.data["message"] for e in evs)

    class Refuses(Picky):
        async def send_realtime_input(self, *, text=None, **kw):
            if text is not None:
                raise RuntimeError("no text either")
            return await FakeLiveSession.send_realtime_input(self, **kw)

    s2, *_ = make(FakeFactory([Refuses()]), greet=True)
    await s2.start()  # must not raise
    await s2.stop()


# ------------------------------------------------------------------ cost caps, honest levels, how text reaches a running session
def test_compression_numbers_come_from_the_settings():
    cfg = build_live_config(LiveSettings(compression=True, compression_trigger_tokens=7000, compression_target_tokens=3500), "s", DECLS("BLOCKING"), 0)
    assert cfg.context_window_compression.trigger_tokens == 7000 and cfg.context_window_compression.sliding_window.target_tokens == 3500
    assert build_live_config(LiveSettings(), "s", DECLS("BLOCKING"), 0).context_window_compression is None  # off unless asked for
    assert LiveSettings().compression_trigger_tokens >= 5000  # Vertex needs at least 5,000


def test_the_new_settings_come_from_the_environment_and_a_bad_mode_is_refused(monkeypatch):
    for k, v in {"SAAKSHI_COMPRESSION": "1", "SAAKSHI_COMPRESSION_TRIGGER": "8000", "SAAKSHI_COMPRESSION_TARGET": "4000",
                 "SAAKSHI_MIDSESSION_TEXT": "realtime_text"}.items():
        monkeypatch.setenv(k, v)
    ls = LiveSettings.from_env()
    assert ls.compression and ls.compression_trigger_tokens == 8000 and ls.compression_target_tokens == 4000 and ls.midsession_text == "realtime_text"
    monkeypatch.setenv("SAAKSHI_MIDSESSION_TEXT", "sometimes")
    with pytest.raises(ValueError, match="SAAKSHI_MIDSESSION_TEXT"):
        LiveSettings.from_env()


def test_dropped_fields_say_what_a_lower_level_took_away():
    ls = LiveSettings(voice="Despina", compression=True, diarization=True)
    assert dropped_fields(0, ls) == []
    d1 = dropped_fields(1, ls)
    assert "custom vocabulary" in d1 and any(x.startswith("language hints") for x in d1) and "session resumption" in d1
    assert "context window compression" in d1 and "tool behaviour BLOCKING" in d1
    d2 = dropped_fields(2, ls)
    assert set(d1) < set(d2) and any("voice activity" in x for x in d2) and "voice Despina" in d2


@pytest.mark.asyncio
async def test_a_reduced_level_is_reported_in_the_event_the_summary_and_the_log(caplog):
    f = FakeFactory([FakeLiveSession()], reject={0: ApiError(400, "unknown field")})
    s, f, eng, _ = make(f)
    with caplog.at_level("WARNING"):
        await s.start()
    assert s.level == 1 and "session resumption" in s.dropped and "REDUCED config level 1" in caplog.text
    await s.stop()
    setup = next(e for e in await drain(s) if e.type == "setup")
    assert setup.data["dropped"] == s.dropped and setup.data["sdk_version"] == s.sdk_version and setup.data["sdk_version"] != ""
    assert s.summary()["dropped"] == s.dropped and s.summary()["sdk_version"] == s.sdk_version


class RecordingSession(FakeLiveSession):
    def __init__(self):
        super().__init__()
        self.content, self.realtime_text = [], []

    async def send_client_content(self, *, turns=None, turn_complete=True):
        self.content.append((turns.parts[0].text, turn_complete))

    async def send_realtime_input(self, *, text=None, **kw):
        if text is not None:
            self.realtime_text.append(text)
            return
        return await super().send_realtime_input(**kw)


@pytest.mark.asyncio
async def test_by_default_text_still_goes_through_client_content_as_first_built():
    sess = RecordingSession()
    s, f, eng, _ = make(FakeFactory([sess]), greet=True)
    await s.start()
    await s._push_state_note("test")
    assert [tc for _, tc in sess.content] == [True, False] and "greeting" in sess.content[0][0].lower() and sess.content[1][0].startswith("[system]")
    assert sess.realtime_text == []
    await s.stop()


@pytest.mark.asyncio
async def test_realtime_text_mode_greets_that_way_and_sends_no_state_notes():
    sess = RecordingSession()
    s, f, eng, _ = make(FakeFactory([sess]), greet=True, settings=LiveSettings(midsession_text="realtime_text"))
    await s.start()
    await s._push_state_note("test")  # realtime text cannot be silent: it would make the model answer, so no note is sent
    assert sess.content == [] and len(sess.realtime_text) == 1 and "greeting" in sess.realtime_text[0].lower()
    await s.stop()
    note = next(e for e in await drain(s) if e.type == "state_note")
    assert note.data["sent"] is False and note.data["note"].startswith("[system]")


@pytest.mark.asyncio
async def test_off_mode_sends_neither_greeting_nor_notes_but_typed_text_still_works():
    sess = RecordingSession()
    s, f, eng, _ = make(FakeFactory([sess]), greet=True, settings=LiveSettings(midsession_text="off"))
    await s.start()
    await s._push_state_note("test")
    assert sess.content == [] and sess.realtime_text == []
    await s.send_text("Rate is 2585", interrupt=True)  # something the operator typed is not an automatic message
    assert sess.content == [("Rate is 2585", True)]
    await s.stop()
