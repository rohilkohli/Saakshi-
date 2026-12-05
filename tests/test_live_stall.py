"""The re-ask: when a sale waits for a person and nobody answers, the bridge asks the model to ask again, a bounded number of times."""
import asyncio

import pytest

from conftest import FakeClock
from fake_live import FakeFactory, FakeLiveSession, audio_msg, input_tx_msg, tool_call_msg, turn_complete_msg
from saakshi.engine import SaleEngine
from saakshi.live_bridge import LiveAgentSession, LiveSettings
from saakshi.models import SaleState
from saakshi.tools import ToolDispatcher

GOOD = {"seller_name": "Gurmeet Singh", "quintals": 52, "extra_kg": 40, "moisture_pct": 11, "rate_per_quintal": 2585}


async def settle(n=30):
    for _ in range(n):
        await asyncio.sleep(0)


def make(*, nudge=8.0, max_nudges=2, sale=True, sleep=None, midsession="client_content"):
    clock = FakeClock()
    eng = SaleEngine(clock=clock, protocol="closed_loop", operator_id="operator@centre")
    disp = ToolDispatcher(eng)
    if sale:
        r = disp.call("propose_receipt", dict(GOOD), call_id="c0")
        assert r["status"] == "ok", r
    f = FakeFactory()
    ls = LiveSettings(stall_nudge_s=nudge, stall_max_nudges=max_nudges, midsession_text=midsession)
    s = LiveAgentSession(disp, ls, session_factory=f, clock=clock, greet=False, sleep=sleep)
    return s, f, eng, clock, disp


def texts(sess: FakeLiveSession):
    return [(t.parts[0].text, done) for t, done in sess.content]


@pytest.mark.asyncio
async def test_unanswered_speech_is_nudged_once_the_gap_has_passed_and_the_nudge_never_confirms():
    s, f, eng, clock, _ = make(nudge=0.0 + 8.0)
    await s.start()
    sess = f.sessions[0]
    s.mark_user_speech_end()  # the seller said something; the model did nothing
    clock.advance(7.0)
    assert await s.check_stall() is None and not sess.content
    clock.advance(1.5)
    rec = await s.check_stall()
    assert rec and rec["kind"] == "unanswered" and rec["stage"] == "confirm" and rec["waiting_for"] == ["seller", "operator"] and rec["n"] == 1
    [(text, done)] = texts(sess)
    assert done is True  # ends the user turn, so the model answers now
    assert text.startswith("[system]") and "seller" in text and "yes" in text and "not a yes" in text
    assert "tap" not in text  # the screen hint only comes with the second nudge
    assert eng.sale_objects()[-1].state is SaleState.AWAITING_CONFIRMATION  # the bridge itself recorded nothing
    assert await s.check_stall() is None  # nothing new to wait for yet
    await s.stop()


@pytest.mark.asyncio
async def test_a_nudge_that_gets_no_reaction_is_repeated_with_the_screen_hint_and_then_stops():
    s, f, eng, clock, _ = make()
    await s.start()
    sess = f.sessions[0]
    s.mark_user_speech_end()
    clock.advance(9)
    assert (await s.check_stall())["n"] == 1
    clock.advance(7.9)
    assert await s.check_stall() is None
    clock.advance(0.2)
    second = await s.check_stall()
    assert second["kind"] == "nudge_unanswered" and second["n"] == 2
    assert "tap the 'Seller confirms' button" in texts(sess)[-1][0]
    clock.advance(60)
    assert await s.check_stall() is None  # at most two per waiting state
    assert len(sess.content) == 2
    await s.stop()


@pytest.mark.asyncio
async def test_silence_after_the_model_finished_speaking_is_nudged_but_a_reply_in_time_is_not():
    s, f, eng, clock, _ = make()
    await s.start()
    sess = f.sessions[0]
    sess.push(audio_msg(b"\x02\x00" * 24000), turn_complete_msg())  # one second of speech, then the turn ends
    await settle()
    clock.advance(4)
    assert await s.check_stall() is None
    clock.advance(5.5)  # 9.5 s since the speech was sent, 8.5 s since it finished playing
    rec = await s.check_stall()
    assert rec and rec["kind"] == "silence" and "No answer" not in texts(sess)[0][0] and "no answer" in texts(sess)[0][0]
    await s.stop()

    s2, f2, eng2, clock2, _ = make()
    await s2.start()
    sess2 = f2.sessions[0]
    sess2.push(audio_msg(b"\x02\x00" * 24000), turn_complete_msg())
    await settle()
    clock2.advance(3)
    sess2.push(input_tx_msg("haan"))  # someone answered
    await settle()
    clock2.advance(30)
    assert await s2.check_stall() is None  # a person spoke after the model's turn: the model, not the room, is the one to act
    await s2.stop()


@pytest.mark.asyncio
async def test_no_nudge_when_nobody_needs_to_speak():
    s, f, eng, clock, disp = make(sale=False)
    await s.start()
    s.mark_user_speech_end()
    clock.advance(1)
    sess = f.sessions[0]
    clock.advance(30)
    first = await s.check_stall()  # no sale yet and the operator spoke: nudged to propose or ask
    assert first and first["stage"] == "no_sale" and "No sale is recorded yet" in texts(sess)[0][0]
    # the model silent and no speech: the no-sale stage is only nudged for unanswered speech
    s2, f2, eng2, clock2, disp2 = make(sale=False)
    await s2.start()
    f2.sessions[0].push(audio_msg(b"\x02\x00" * 2400), turn_complete_msg())
    await settle()
    clock2.advance(60)
    assert await s2.check_stall() is None
    await s2.stop()
    await s.stop()

    # a sale waiting for the supervisor, or finished, needs nobody in the room to speak
    s3, f3, eng3, clock3, disp3 = make()
    await s3.start()
    sale = eng3.sale_objects()[-1]
    for party in ("seller", "operator"):
        disp3.call("record_confirmation", {"party": party, "version": sale.version}, call_id=f"k-{party}")
    assert eng3.sale_objects()[-1].state in (SaleState.COMMITTED, SaleState.PENDING_APPROVAL)
    s3.mark_user_speech_end()
    clock3.advance(60)
    assert await s3.check_stall() is None
    await s3.stop()


@pytest.mark.asyncio
async def test_the_count_starts_again_when_the_sale_moves_on():
    s, f, eng, clock, disp = make()
    await s.start()
    sess = f.sessions[0]
    s.mark_user_speech_end()
    clock.advance(9)
    await s.check_stall()
    clock.advance(9)
    await s.check_stall()
    assert len(sess.content) == 2
    sale = eng.sale_objects()[-1]
    disp.call("record_confirmation", {"party": "seller", "version": sale.version}, call_id="k1")  # progress: now waiting for the operator
    s.mark_user_speech_end()
    clock.advance(9)
    rec = await s.check_stall()
    assert rec and rec["n"] == 1 and rec["waiting_for"] == ["operator"] and "operator" in texts(sess)[-1][0]
    await s.stop()


@pytest.mark.asyncio
async def test_the_models_answer_to_a_nudge_is_not_counted_as_a_response_time():
    s, f, eng, clock, _ = make()
    await s.start()
    sess = f.sessions[0]
    s.mark_user_speech_end()
    clock.advance(9)
    await s.check_stall()
    sess.push(audio_msg(b"\x02\x00" * 2400), turn_complete_msg())
    await settle()
    assert s.turn_latencies_s == []
    await s.stop()


@pytest.mark.asyncio
async def test_off_switches():
    s, f, eng, clock, _ = make(nudge=0.0)
    await s.start()
    assert s._watch_task is None
    s.mark_user_speech_end()
    clock.advance(100)
    assert await s.check_stall() is None and not f.sessions[0].content
    await s.stop()

    s2, f2, eng2, clock2, _ = make(midsession="off")
    await s2.start()
    assert s2._watch_task is None
    s2.mark_user_speech_end()
    clock2.advance(100)
    assert await s2.check_stall() is None
    await s2.stop()


@pytest.mark.asyncio
async def test_realtime_text_mode_sends_the_nudge_as_realtime_text():
    class Rec(FakeLiveSession):
        def __init__(self):
            super().__init__()
            self.rt_text = []

        async def send_realtime_input(self, *, text=None, **kw):
            if text is not None:
                self.rt_text.append(text)
            await super().send_realtime_input(**kw)

    clock = FakeClock()
    eng = SaleEngine(clock=clock, protocol="closed_loop", operator_id="operator@centre")
    disp = ToolDispatcher(eng)
    disp.call("propose_receipt", dict(GOOD), call_id="c0")
    rec = Rec()
    s = LiveAgentSession(disp, LiveSettings(midsession_text="realtime_text"), session_factory=FakeFactory([rec]), clock=clock, greet=False)
    await s.start()
    s.mark_user_speech_end()
    clock.advance(9)
    assert await s.check_stall()
    assert len(rec.rt_text) == 1 and rec.rt_text[0].startswith("[system]") and not rec.content
    await s.stop()


@pytest.mark.asyncio
async def test_the_background_watcher_sends_the_nudge_without_being_called():
    clock = FakeClock()

    async def tick(dt):
        clock.advance(dt)
        await asyncio.sleep(0)

    eng = SaleEngine(clock=clock, protocol="closed_loop", operator_id="operator@centre")
    disp = ToolDispatcher(eng)
    disp.call("propose_receipt", dict(GOOD), call_id="c0")
    f = FakeFactory()
    s = LiveAgentSession(disp, LiveSettings(), session_factory=f, clock=clock, greet=False, sleep=tick)
    await s.start()
    s.mark_user_speech_end()
    for _ in range(40):
        await asyncio.sleep(0)
    sess = f.sessions[0]
    assert len(sess.content) >= 1 and sess.content[0][1] is True
    kinds = [e.type for e in list(s._queue._queue)]  # noqa: SLF001
    assert "nudge" in kinds
    await s.stop()
    assert s.summary()["nudges"] and s.summary()["nudges"][0]["stage"] == "confirm"


@pytest.mark.asyncio
async def test_notify_state_change_appends_the_authoritative_state_without_asking_for_an_answer():
    s, f, eng, clock, disp = make()
    await s.start()
    sale = eng.sale_objects()[-1]
    eng.record_confirmation(sale.sale_id, party="seller", version=sale.version, method="tap", evidence="tap", actor="ui")
    await s.notify_state_change("seller confirmed by tap")
    [(text, done)] = texts(f.sessions[0])
    assert done is False and "waiting_for=operator" in text and "awaiting_confirmation" in text
    await s.stop()


@pytest.mark.asyncio
async def test_a_model_turn_that_is_not_idle_does_not_start_the_silence_clock():
    s, f, eng, clock, _ = make()
    await s.start()
    f.sessions[0].push(audio_msg(b"\x02\x00" * 2400), turn_complete_msg("REQUIRES_ACTION"))
    await settle()
    clock.advance(60)
    assert await s.check_stall() is None
    await s.stop()
