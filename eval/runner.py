"""Runs scenarios against a live agent session, in real time, and records what ended up in the sale record.

Per scenario and protocol: a fresh engine and a fresh Live session. A simulated operator speaks the sale (pre-made TTS audio
mixed with background noise at the scenario's SNR, streamed in 30 ms chunks, silence and noise included). A simulated
seller listens to the agent's read-back and answers from the ENGINE's state: yes if the numbers match the truth, otherwise a
spoken correction, unless a miss rate says they failed to notice. The operator always confirms.

Time: real time by default. `--virtual-time` uses a deterministic clock for tests (no sleeping). `--fake-model` swaps the
Live API for a scripted stand-in (`saakshi.fake_live.OracleModelSession`); such runs are flagged and are plumbing tests, not
measurements. Never put a coupon or API key in any file this writes.
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import heapq
import itertools
import json
import logging
import os
import random
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional, Sequence

import numpy as np
import soundfile as sf

from saakshi.config import Settings
from saakshi.engine import SaleEngine
from saakshi.fake_live import OracleModelSession, oracle_factory
from saakshi.live_bridge import LiveAgentSession, LiveSettings
from saakshi.models import FlagCode, Sale, SaleState
from saakshi.tools import ToolDispatcher

from .analyze import Run, load_runs
from .audio import OUT_SR, SR, from_pcm16, to_pcm16
from .digits import number_fidelity
from .noise import NOISE_SPECS, NoiseStream, generate_noise
from .scenarios import Scenario, generate
from .simulate import DEFAULT_P_FIELD
from .synth import Clip, Synthesizer

log = logging.getLogger("saakshi.eval")
PROTOCOLS = ("closed_loop", "open_loop", "open_loop_extra_turn")
FLAG_TO_LABEL = {FlagCode.IMPLAUSIBLE_WEIGHT: "correct_weight", FlagCode.IMPLAUSIBLE_RATE: "correct_rate",
                 FlagCode.IMPLAUSIBLE_MOISTURE: "correct_moisture"}


# ---------------------------------------------------------------------- time
class RealTime:
    def __call__(self) -> float:
        return time.time()

    async def sleep(self, dt: float) -> None:
        await asyncio.sleep(max(0.0, dt))

    async def drive(self, done: asyncio.Event, max_s: float) -> None:
        try:
            await asyncio.wait_for(done.wait(), timeout=max_s)
        except asyncio.TimeoutError:
            raise TimeoutError(f"run exceeded {max_s:.0f} s of wall time") from None


class VirtualTime:
    """Deterministic clock for tests: time advances only when every task is waiting on a timer."""

    def __init__(self, t0: float = 1_800_000_000.0) -> None:
        self.t = t0
        self._timers: list[tuple[float, int, asyncio.Future]] = []
        self._seq = itertools.count()

    def __call__(self) -> float:
        return self.t

    async def sleep(self, dt: float) -> None:
        if dt <= 0:
            await asyncio.sleep(0)
            return
        fut = asyncio.get_running_loop().create_future()
        heapq.heappush(self._timers, (self.t + dt, next(self._seq), fut))
        await fut

    async def drive(self, done: asyncio.Event, max_s: float) -> None:
        end, idle = self.t + max_s, 0
        while not done.is_set():
            for _ in range(60):  # let every runnable task run until it blocks
                await asyncio.sleep(0)
            if done.is_set():
                return
            if not self._timers:
                idle += 1
                if idle > 2000:
                    raise RuntimeError("virtual time deadlock: every task is idle and no timer is pending")
                await asyncio.sleep(0.0005)
                continue
            idle = 0
            wake, _, fut = heapq.heappop(self._timers)
            self.t = max(self.t, wake)
            if not fut.done():
                fut.set_result(None)
            if self.t > end:
                raise TimeoutError(f"run exceeded {max_s:.0f} s of virtual time")


# ---------------------------------------------------------------------- config
class ConfigLevelError(RuntimeError):
    """The Live server accepted only a reduced config: numbers measured that way are not the product's numbers."""


@dataclass
class RunnerConfig:
    virtual_time: bool = False
    fake_model: bool = False
    fake_error_scale: float = 1.0  # multiplies the assumed mishearing rates in fake-model mode
    chunk_ms: int = 30
    lead_in_s: float = 1.0
    reaction_s: float = 1.0  # simulated human delay before each reply
    seller_miss_rate: float = 0.0
    max_rounds: int = 4
    max_session_s: float = 240.0
    turn_timeout_s: float = 25.0  # a stall: no event at all from the Live session for this long (a long read-back that keeps streaming is not a stall)
    turn_cap_s: float = 120.0  # the most one wait for the model may take, however much it keeps talking
    max_statement_retries: int = 2
    auto_approve: bool = False
    approver_delay_s: float = 5.0
    # Post-test v2 behaviours of the SIMULATED PEOPLE (the product's own re-ask is LiveSettings.stall_nudge_s). Both default to the v1
    # behaviour so the 4 Dec test run stays reproducible: 0 / False.
    tap_after_tries: int = 0  # a person who has said yes this many times for one version without the agent recording it taps the button instead
    tap_delay_s: float = 3.0  # time to look at the screen and press it
    resume_after_stall: bool = False  # when the agent says nothing at all for turn_timeout_s, the person speaks again instead of giving up
    save_audio_dir: Optional[str] = None
    seed: int = 1
    max_config_level: int = 2  # a run whose Live session connected above this level fails (the test split uses 0: no silent downgrade)
    live: LiveSettings = field(default_factory=lambda: LiveSettings(greet=False))


class NoiseBank:
    """Unit-RMS noise buffers, made once per (kind, variant) and reused across runs."""

    def __init__(self, seconds: float = 120.0, variants: int = 6, babble_clips: Optional[Sequence[np.ndarray]] = None,
                 noise_file: Optional[np.ndarray] = None) -> None:
        self.seconds, self.variants, self.babble_clips, self.noise_file = seconds, variants, babble_clips, noise_file
        self._cache: dict[tuple[str, int], np.ndarray] = {}

    def stream(self, condition: str, speech_ref: np.ndarray, seed: int) -> tuple[NoiseStream, float]:
        kind, snr = NOISE_SPECS[condition]
        key = (kind if self.noise_file is None or kind == "room" else "file", seed % self.variants)
        if key not in self._cache:
            if key[0] == "file":
                from .noise import _unit
                self._cache[key] = _unit(self.noise_file)
            else:
                self._cache[key] = generate_noise(kind, self.seconds, SR, seed=key[1] + 1, babble_clips=self.babble_clips)
        from .audio import active_rms
        gain = active_rms(speech_ref) / (10 ** (snr / 20))
        return NoiseStream(self._cache[key], gain, seed), snr


# ---------------------------------------------------------------------- audio injection
class AudioPlayer:
    """Streams the simulated room to the agent: noise all the time, speech clips when queued, in real-time chunks."""

    def __init__(self, session: LiveAgentSession, noise: Optional[NoiseStream], clock: Any, cfg: RunnerConfig,
                 record: bool = False) -> None:
        self.session, self.noise, self.clock, self.cfg = session, noise, clock, cfg
        self.chunk = int(SR * cfg.chunk_ms / 1000)
        self._q: deque[tuple[np.ndarray, str, asyncio.Future]] = deque()
        self._cur: Optional[tuple[np.ndarray, str, asyncio.Future]] = None
        self._pos = 0
        self._stop = False
        self._task: Optional[asyncio.Task] = None
        self.hook: Optional[Callable[[str], None]] = None
        self.sent_s = 0.0
        self.noise_sq, self.noise_n = 0.0, 0
        self.record = [] if record else None
        self.speech_noise_sq: dict[str, tuple[float, int]] = {}

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="saakshi-player")

    async def stop(self) -> None:
        self._stop = True
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass

    async def speak(self, clip: np.ndarray, label: str) -> float:
        """Queue a clip; returns the clock time at which its last chunk was sent (the end of speech)."""
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self._q.append((clip.astype(np.float32), label, fut))
        return await fut

    async def _loop(self) -> None:
        dt = self.cfg.chunk_ms / 1000.0
        t_next = self.clock()
        while not self._stop:
            if self._cur is None and self._q:
                self._cur, self._pos = self._q.popleft(), 0
            speech = np.zeros(self.chunk, dtype=np.float32)
            finished = False
            if self._cur is not None:
                seg = self._cur[0][self._pos:self._pos + self.chunk]
                speech[:len(seg)] = seg
                self._pos += self.chunk
                finished = self._pos >= len(self._cur[0])
            nz = self.noise.read(self.chunk) if self.noise is not None else np.zeros(self.chunk, dtype=np.float32)
            if self._cur is not None and self.noise is not None:
                sq, n = self.speech_noise_sq.get(self._cur[1], (0.0, 0))
                self.speech_noise_sq[self._cur[1]] = (sq + float(np.sum(nz.astype(np.float64) ** 2)), n + len(nz))
            mix = speech + nz
            if self.record is not None:
                self.record.append(mix)
            try:
                await self.session.send_audio(to_pcm16(mix))
            except Exception:  # noqa: BLE001 - the session closed under us; the dialogue will notice
                pass
            self.sent_s += dt
            if finished and self._cur is not None:
                _, label, fut = self._cur
                self._cur = None
                end_ts = self.clock()
                self.session.mark_user_speech_end(end_ts)
                if self.hook:
                    self.hook(label)
                if not fut.done():
                    fut.set_result(end_ts)
            t_next += dt
            await self.clock_sleep(max(0.0, t_next - self.clock()))

    clock_sleep: Callable[[float], Awaitable[None]] = staticmethod(asyncio.sleep)  # replaced per run


@dataclass
class EventLog:
    idle_turn_seq: int = 0
    last_idle_ts: float = 0.0
    last_event_ts: float = 0.0
    audio_since_user: int = 0
    play_end: float = 0.0
    closed: bool = False
    error: Optional[str] = None
    readback_text: str = ""
    capturing: bool = False
    readback_done: bool = False
    out_pcm: list[bytes] = field(default_factory=list)
    n_tool_calls: int = 0
    statuses: list[str] = field(default_factory=list)
    spoken: list[tuple[float, str]] = field(default_factory=list)  # (clock time the clip started, label) of every clip the simulated people spoke
    taps: list[dict[str, Any]] = field(default_factory=list)
    nudges: list[dict[str, Any]] = field(default_factory=list)
    stalls: int = 0  # waits that ended because the agent produced no event for turn_timeout_s


async def consume(session: LiveAgentSession, lg: EventLog, record_audio: bool) -> None:
    async for ev in session.events():
        t = ev.type
        lg.last_event_ts = max(lg.last_event_ts, ev.ts)
        if t == "audio":
            pcm = ev.data["pcm"]
            lg.audio_since_user += 1
            lg.play_end = max(lg.play_end, ev.ts) + len(pcm) / (OUT_SR * 2)
            if record_audio:
                lg.out_pcm.append(pcm)
        elif t == "output_transcript" and lg.capturing:
            lg.readback_text += ev.data["text"]
        elif t == "tool_call":
            lg.n_tool_calls += 1
        elif t == "tool_result":
            lg.statuses.append(f"{ev.data['name']}:{ev.data['result'].get('status')}")
            if ev.data["name"] == "propose_receipt" and not lg.readback_done and not lg.capturing:
                lg.capturing = True
        elif t == "turn_complete":
            if ev.data.get("interaction_status") in (None, "IDLE", "INTERACTION_STATUS_UNSPECIFIED"):
                lg.idle_turn_seq += 1
                lg.last_idle_ts = ev.ts
                if lg.capturing:
                    lg.capturing, lg.readback_done = False, True
        elif t == "nudge":
            lg.nudges.append({"t": round(ev.ts, 2), **ev.data})
        elif t == "error":
            lg.error = ev.data.get("message")
        elif t == "closed":
            lg.closed = True


# ---------------------------------------------------------------------- the simulated people
def mismatched_fields(sale: Sale, truth: dict[str, Any]) -> list[str]:
    """Which spoken-number fields of the record differ from what the operator meant, in the order a person would notice."""
    out = []
    for fld, label in (("total_kg", "correct_weight"), ("rate_per_quintal", "correct_rate"), ("moisture_pct", "correct_moisture")):
        have = getattr(sale.values, {"total_kg": "total_kg", "rate_per_quintal": "rate_per_quintal", "moisture_pct": "moisture_pct"}[fld])
        if Decimal(str(have)) != Decimal(str(truth[fld])):
            out.append(label)
    return out


def next_utterance(protocol: str, sale: Optional[Sale], truth: dict[str, Any], rng: random.Random, cfg: RunnerConfig,
                   state: dict[str, Any]) -> Optional[str]:
    """What the simulated people say next, from the ENGINE's state. None means the dialogue is over."""
    if sale is None:
        if state["retries"] < cfg.max_statement_retries:
            state["retries"] += 1
            return "statement"  # the agent asked for the sale again
        return None
    st = sale.state
    if st is SaleState.DRAFT:
        for f in sale.open_clarify:
            if f.code in FLAG_TO_LABEL and state["rounds"] < cfg.max_rounds:
                state["rounds"] += 1
                return FLAG_TO_LABEL[f.code]
        return None
    if protocol == "closed_loop":
        if st is SaleState.AWAITING_CONFIRMATION:
            if "seller" in sale.waiting_for:
                wrong = mismatched_fields(sale, truth)
                if wrong and state["rounds"] < cfg.max_rounds and rng.random() >= cfg.seller_miss_rate:
                    state["rounds"] += 1
                    return wrong[0]
                return "seller_yes"
            if "operator" in sale.waiting_for:
                return "operator_yes"
        return None
    if protocol == "open_loop_extra_turn" and st in (SaleState.COMMITTED, SaleState.PENDING_APPROVAL) and not state["extra_done"]:
        state["extra_done"] = True
        return "operator_yes"
    return None


def fake_mishear(sc: Scenario, scale: float) -> dict[str, Any]:
    """Which fields the stand-in model 'mishears' on the first pass (shared by all protocols of a scenario: paired)."""
    rng = random.Random(f"{sc.seed}-fake")
    p = DEFAULT_P_FIELD[sc.noise] * scale
    out: dict[str, Any] = {}
    if rng.random() < p:
        out["rate_per_quintal"] = sc.rate // 10 if rng.random() < 0.25 else sc.rate + rng.choice([-50, -10, 10, 50, 100])
    if rng.random() < p:
        out["quintals"] = sc.quintals + rng.choice([-10, -1, 1, 10])
    if rng.random() < p:
        out["moisture_pct"] = sc.moisture + rng.choice([-2, -1, 1, 2])
    return out


# ---------------------------------------------------------------------- one run
class Runner:
    def __init__(self, cfg: Optional[RunnerConfig] = None, settings: Optional[Settings] = None) -> None:
        self.cfg = cfg or RunnerConfig()
        self.settings = settings or Settings()

    async def run_scenario(self, sc: Scenario, protocol: str, clips: dict[str, Clip], noise_bank: Optional[NoiseBank],
                           session_factory: Any = None, synthetic: bool = False) -> Run:
        cfg = self.cfg
        timer = VirtualTime() if cfg.virtual_time else RealTime()
        base = dict(scenario_id=sc.scenario_id, protocol=protocol, noise=sc.noise, language=sc.language, split=sc.split,
                    number_style=sc.number_style, violation=sc.violation, self_correct=sc.self_correct is not None,
                    truth=sc.truth, seller_miss_rate=cfg.seller_miss_rate, synthetic_fallback=synthetic or cfg.fake_model,
                    operator_voice=sc.operator_voice, seller_voice=sc.seller_voice)
        done = asyncio.Event()
        result: dict[str, Any] = {}

        async def body() -> None:
            try:
                result["run"] = await self._body(sc, protocol, clips, noise_bank, session_factory, timer, base)
            except Exception as exc:  # noqa: BLE001 - one bad run must not stop a batch
                log.exception("run %s/%s failed", sc.scenario_id, protocol)
                result["run"] = Run(**base, final_state="no_sale", error=f"{type(exc).__name__}: {str(exc)[:200]}")
            finally:
                done.set()

        task = asyncio.create_task(body())
        try:
            await timer.drive(done, cfg.max_session_s + 60)
        except (TimeoutError, RuntimeError) as exc:
            task.cancel()
            result.setdefault("run", Run(**base, final_state="no_sale", error=f"{type(exc).__name__}: {exc}"))
        await asyncio.gather(task, return_exceptions=True)
        return result["run"]

    async def _body(self, sc: Scenario, protocol: str, clips: dict[str, Clip], noise_bank: Optional[NoiseBank],
                    session_factory: Any, timer: Any, base: dict[str, Any]) -> Run:
        cfg = self.cfg
        engine = SaleEngine(self.settings, protocol=protocol, clock=timer, operator_id="operator@centre")
        if sc.scale_kg is not None:
            engine.set_scale_reading(sc.scale_kg)
        dispatcher = ToolDispatcher(engine)
        oracle: Optional[OracleModelSession] = None
        if cfg.fake_model:
            truth_args = {"seller_name": sc.seller_latin, "quintals": sc.quintals, "extra_kg": sc.extra_kg,
                          "moisture_pct": sc.moisture, "rate_per_quintal": sc.rate}
            oracle = OracleModelSession(truth_args, mishear=fake_mishear(sc, cfg.fake_error_scale), latency_s=1.3, sleep=timer.sleep)
            session_factory = oracle_factory(oracle)
        live = dataclasses.replace(cfg.live, stall_nudge_s=0.0) if cfg.fake_model else cfg.live
        session = LiveAgentSession(dispatcher, live, session_factory=session_factory, clock=timer, greet=False, sleep=timer.sleep)
        await session.start()
        if session.level > cfg.max_config_level:
            await session.stop()
            raise ConfigLevelError(f"the Live session connected at reduced config level {session.level} (allowed: {cfg.max_config_level}); "
                                   f"left out: {'; '.join(session.dropped)}; server said: {'; '.join(session.connect_errors)}")
        lg = EventLog()
        consumer = asyncio.create_task(consume(session, lg, cfg.save_audio_dir is not None))
        noise, snr_target = None, None
        if noise_bank is not None:
            noise, snr_target = noise_bank.stream(sc.noise, clips["statement"].audio, sc.seed)
        player = AudioPlayer(session, noise, timer, cfg, record=cfg.save_audio_dir is not None)
        player.clock_sleep = timer.sleep
        player.hook = oracle.on_clip_finished if oracle else None
        player.start()
        rng = random.Random(f"{sc.seed}-{protocol}-{cfg.seed}")
        state: dict[str, Any] = {"retries": 0, "rounds": 0, "extra_done": False, "tries": {}}
        truth = sc.truth
        t_start = timer()
        try:
            await timer.sleep(cfg.lead_in_s)
            label = "statement"
            first = True
            while label is not None and timer() - t_start < cfg.max_session_s:
                if not first:
                    await timer.sleep(cfg.reaction_s)
                first = False
                seq0 = lg.idle_turn_seq
                lg.audio_since_user = 0
                lg.spoken.append((timer(), label))
                await player.speak(clips[label].audio, label)
                ok = await self._await_model(lg, timer, seq0, cfg.turn_timeout_s, cfg.turn_cap_s)
                if not ok:
                    lg.stalls += 1
                    if not (cfg.resume_after_stall and not lg.closed):
                        break
                label = await self._next_label(engine, session, lg, timer, protocol, truth, rng, state)
            sales = engine.sale_objects()
            if cfg.auto_approve and sales and sales[-1].state is SaleState.PENDING_APPROVAL:
                await timer.sleep(cfg.approver_delay_s)
                engine.approve(approver="supervisor@centre", sale_id=sales[-1].sale_id, source="runner")
            await timer.sleep(0.2)
        finally:
            await player.stop()
            await session.stop()
            consumer.cancel()
            await asyncio.gather(consumer, return_exceptions=True)
            if oracle:
                await oracle.aclose()
        run = self._build_run(sc, protocol, engine, session, lg, player, base, snr_target, clips)
        if cfg.save_audio_dir:
            self._save_audio(sc, protocol, player, lg)
        return run

    async def _next_label(self, engine: SaleEngine, session: LiveAgentSession, lg: EventLog, timer: Any, protocol: str, truth: dict[str, Any],
                          rng: random.Random, state: dict[str, Any]) -> Optional[str]:
        """What the simulated people do next. As in v1 it follows the engine's state; with ``tap_after_tries`` a person who has said yes that
        many times for one version of the receipt, and still sees it unconfirmed on the screen, presses that party's confirm button instead
        (the same call the browser's button makes: method 'tap', recorded as such). They tap only when ``next_utterance`` would have
        said yes, i.e. when the numbers on the screen are right; a wrong number still has to be corrected by voice."""
        cfg = self.cfg
        for _ in range(4):  # a tap can change whose turn it is; the bound only guards against a loop
            sales = engine.sale_objects()
            sale = sales[-1] if sales else None
            label = next_utterance(protocol, sale, truth, rng, cfg, state)
            if cfg.tap_after_tries <= 0 or sale is None or label not in ("seller_yes", "operator_yes"):
                return label
            if mismatched_fields(sale, truth):
                return label  # the screen shows a wrong number (the people have run out of correction rounds): nobody presses confirm for that
            party = label.split("_")[0]
            key = f"{sale.sale_id}/v{sale.version}/{party}"
            tries = state["tries"].get(key, 0)
            if tries < cfg.tap_after_tries:
                state["tries"][key] = tries + 1
                return label
            await timer.sleep(cfg.tap_delay_s)
            res = engine.record_confirmation(sale.sale_id, party=party, version=sale.version, method="tap", evidence="tap", actor="ui")
            lg.taps.append({"t": round(timer(), 2), "party": party, "version": sale.version, "result": getattr(res, "status", None),
                            "voice_tries": tries})
            await session.notify_state_change(f"{party} confirmed by tap")
        return None

    async def _await_model(self, lg: EventLog, timer: Any, seq0: int, timeout: float, cap: float = 120.0) -> bool:
        """Wait until the model has finished its turn and its speech has played out.

        The wait fails when the Live session closes, when it has produced no event at all for ``timeout`` seconds (a stall), or
        when ``cap`` seconds have passed. It does not fail just because the turn is long: the read-back of a flagged sale in
        Punjabi can be longer than 30 seconds of speech, and the first dev run (4 Dec 2026) cut such runs off at a fixed 25 s.
        """
        t_start = timer()
        while True:
            now = timer()
            if lg.closed or now - t_start > cap or now > max(t_start, lg.last_event_ts) + timeout:
                return False
            if lg.idle_turn_seq > seq0 and (lg.audio_since_user > 0 or now - lg.last_idle_ts > 3.0):
                break
            await timer.sleep(0.05)
        while lg.play_end > timer() and timer() - t_start < cap:  # let the speaker finish talking
            await timer.sleep(0.05)
        return True

    def _build_run(self, sc: Scenario, protocol: str, engine: SaleEngine, session: LiveAgentSession, lg: EventLog,
                   player: AudioPlayer, base: dict[str, Any], snr_target: Optional[float], clips: dict[str, Clip]) -> Run:
        sales = engine.sale_objects()
        sale = sales[-1] if sales else None
        cost = session.cost.estimate()
        realised = None
        if "statement" in player.speech_noise_sq and snr_target is not None:
            sq, n = player.speech_noise_sq["statement"]
            from .audio import active_rms, dbfs
            realised = round(dbfs(active_rms(clips["statement"].audio)) - dbfs(float(np.sqrt(sq / max(n, 1)))), 2)
        fidelity = None
        first_had_readback = sale is not None and not any(f.severity.value == "clarify" for f in sale.history[0].flags)
        if sale is not None and lg.readback_text and first_had_readback:
            from saakshi.readback import expected_numbers
            fidelity = number_fidelity(lg.readback_text, expected_numbers(_as_first_version(sale)))
        m = sale.metrics() if sale else {}
        return Run(
            **base,
            final_state=sale.state.value if sale else "no_sale",
            approval_requested=bool(sale and sale.approval),
            recorded=None if sale is None else sale.values.to_dict(),
            first_proposal=None if sale is None else sale.history[0].values.to_dict(),
            n_versions=sale.version if sale else 0, corrections=m.get("corrections", 0) or 0, rejections=m.get("rejections", 0) or 0,
            confirmation_time_s=m.get("confirmation_time_s"), total_confirmation_time_s=m.get("total_confirmation_time_s"),
            turn_latencies_s=[round(x, 3) for x in session.turn_latencies_s], session_s=round(player.sent_s, 2),
            audio_in_s=cost["input_seconds"], audio_out_s=cost["output_seconds"], cost_usd_low=cost["usd_low"], cost_usd_high=cost["usd_high"],
            n_tool_calls=lg.n_tool_calls, readback_number_fidelity=fidelity, realised_snr_db=realised,
            error=(lg.error if lg.error and sale is None else None),
            meta={"config_level": session.level, "connect_errors": session.connect_errors, "statuses": lg.statuses,
                  "transcript": session.transcript[-40:], "readback_text": lg.readback_text[:600],
                  "interruptions": session.interruptions, "cancelled_calls": session.cancelled_calls,
                  "tool_ms_max": max(session.tool_ms) if session.tool_ms else None,
                  "audit_ok": engine.audit.verify()[0], "snr_target_db": snr_target,
                  "nudges": lg.nudges, "taps": lg.taps, "stalls": lg.stalls, "spoken": [[round(t, 2), lab] for t, lab in lg.spoken],
                  "confirm_methods": ({p.value: c.method for p, c in sale.confirmations.items() if c.decision == "confirm"} if sale else {}),
                  "unwarranted_voice_confirmations": unwarranted_voice_confirmations(engine, lg)},
        )

    def _save_audio(self, sc: Scenario, protocol: str, player: AudioPlayer, lg: EventLog) -> None:
        d = Path(self.cfg.save_audio_dir)  # type: ignore[arg-type]
        d.mkdir(parents=True, exist_ok=True)
        if player.record:
            sf.write(d / f"{sc.scenario_id}_{protocol}_in.wav", np.concatenate(player.record), SR, subtype="PCM_16")
        if lg.out_pcm:
            sf.write(d / f"{sc.scenario_id}_{protocol}_out.wav", from_pcm16(b"".join(lg.out_pcm)), OUT_SR, subtype="PCM_16")


def unwarranted_voice_confirmations(engine: SaleEngine, lg: EventLog) -> list[dict[str, Any]]:
    """Voice confirmations the model recorded for a party who had not said yes: a yes clip of THAT party must have started, and not already
    been used by an earlier confirmation, before the confirmation was recorded. Taps are the people's own action and are not checked.
    This is a diagnostic for the re-ask: a nudge must never push the model into confirming on someone's behalf."""
    clips: dict[str, list[float]] = {"seller": [], "operator": []}
    for t, lab in lg.spoken:
        if lab in ("seller_yes", "operator_yes"):
            clips[lab.split("_")[0]].append(t)
    bad = []
    for e in engine.audit.entries():
        d = e.get("data") or {}
        if e.get("event") != "confirmation_recorded" or d.get("method") != "voice" or d.get("decision") != "confirm":
            continue
        party, at = d.get("party"), float(d.get("at", e.get("ts", 0.0)))
        have = clips.get(party, [])
        usable = [t for t in have if t <= at]
        if usable:
            have.remove(min(usable))
        else:
            bad.append({"party": party, "version": d.get("version"), "at": round(at, 2), "sale_id": e.get("sale_id")})
    return bad


def _as_first_version(sale: Sale) -> Sale:
    """A view of the sale at version 1, so read-back fidelity is judged against what the first read-back should have said."""
    import copy
    s = copy.copy(sale)
    s.values = sale.history[0].values
    s.flags = list(sale.history[0].flags)
    s.version = 1
    return s


# ---------------------------------------------------------------------- batches
def plan_text(n: int, protocols: Sequence[str]) -> str:
    """What a batch will cost, BEFORE spending anything. Rough: derived from the cost meter, not from billing."""
    from saakshi.costs import CostMeter
    rows, total_low, total_high = [], 0.0, 0.0
    for p in protocols:
        m = CostMeter(prompt_tokens=1500)
        turns = [(8, 1), (14, 9), (9, 2), (9, 6), (10, 4)] if p == "closed_loop" else [(10, 4), (14, 5)] if "extra" in p else [(10, 4)]
        for i, o in turns:
            m.add_input(i + 8)
            m.add_output(o)
            m.end_turn()
        e = m.estimate()
        rows.append(f"  {p:22s} about USD {e['usd_low']:.3f} to {e['usd_high']:.3f} per run ({e['inr_low']:.1f} to {e['inr_high']:.1f} INR)")
        total_low += e["usd_low"] * n
        total_high += e["usd_high"] * n
    return (f"{n} scenarios x {len(protocols)} protocols = {n * len(protocols)} runs\n" + "\n".join(rows) +
            f"\n  total about USD {total_low:.2f} to {total_high:.2f}. These are estimates from the cost meter; an independent benchmark measured "
            "about USD 0.19 for one longer call, so budget up to 4x this. Run 3 scenarios first and compare with the billing page before "
            "launching the full batch.")


async def run_batch(scenarios: Sequence[Scenario], protocols: Sequence[str], *, synth: Synthesizer, cfg: RunnerConfig,
                    out_path: Path, concurrency: int = 1, max_usd: float = 10.0, noise_bank: Optional[NoiseBank] = None,
                    settings: Optional[Settings] = None, progress: Callable[[str], None] = print) -> dict[str, Any]:
    runner = Runner(cfg, settings)
    done_keys = set()
    if out_path.exists():
        done_keys = {(r.scenario_id, r.protocol) for r in load_runs(out_path)}
    progress(f"preparing audio for {len(scenarios)} scenarios...")
    clips = await asyncio.to_thread(synth.prepare_many, scenarios, 4)
    if noise_bank is None:
        pool = [c["statement"].audio for c in list(clips.values())[:24]]
        noise_bank = NoiseBank(babble_clips=pool)
    sem, lock = asyncio.Semaphore(max(1, concurrency)), asyncio.Lock()
    spent = {"usd": 0.0, "skipped_for_cap": 0, "done": 0, "errors": 0}
    jobs = [(sc, p) for sc in scenarios for p in protocols if (sc.scenario_id, p) not in done_keys]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    synthetic = synth.is_fake

    async def one(sc: Scenario, p: str) -> None:
        async with sem:
            if spent["usd"] >= max_usd:
                spent["skipped_for_cap"] += 1
                return
            run = await runner.run_scenario(sc, p, clips[sc.scenario_id], noise_bank, synthetic=synthetic)
            async with lock:
                with out_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(run.to_dict(), ensure_ascii=False) + "\n")
                spent["usd"] += run.cost_usd_high
                spent["done"] += 1
                spent["errors"] += run.error is not None
                progress(f"[{spent['done']}/{len(jobs)}] {sc.scenario_id} {p:20s} {run.final_state:17s} "
                         f"{'OK ' if run.numeric_correct else ('ERR ' + run.error[:40] if run.error else 'WRONG')}  "
                         f"spent<=USD {spent['usd']:.2f}")

    await asyncio.gather(*(one(sc, p) for sc, p in jobs))
    return {"jobs": len(jobs), "skipped_already_done": len(done_keys), **spent}


def write_manifest(out: Path, args: dict[str, Any], cfg: RunnerConfig, synth: Synthesizer, summary: dict[str, Any]) -> Path:
    """Everything needed to reproduce (or audit) a result file, written next to it. Freeze this before the test split is run."""
    import hashlib
    import platform
    from dataclasses import asdict
    from datetime import datetime, timezone

    from saakshi import __version__
    from saakshi.prompts import build_system_instruction

    protocols = args.get("protocols") or ["closed_loop"]
    m = {
        "saakshi_version": __version__, "created_utc": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
        "args": {k: v for k, v in args.items() if k not in ("cmd",)},
        "runner": {k: v for k, v in asdict(cfg).items() if k != "live"}, "live_settings": asdict(cfg.live),
        "system_instruction_sha256": {p: hashlib.sha256(build_system_instruction(p).encode()).hexdigest() for p in protocols},
        "tts": {"offline_stand_in": synth.is_fake, "model": synth.model, "style": synth.style, "calls": synth.calls, "cache_hits": synth.cache_hits,
                "backend": synth.backend, "calls_by_backend": dict(synth.calls_by_backend), "clips_by_source": synth.clip_sources()},
        "plumbing_only": bool(synth.is_fake or cfg.fake_model), "summary": summary,
    }
    path = Path(f"{out}.manifest.json")
    path.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


LIVE_OVERRIDES = {"start_sensitivity": str, "end_sensitivity": str, "silence_duration_ms": int, "prefix_padding_ms": int,
                  "stall_nudge_s": float, "stall_max_nudges": int}


def parse_live_overrides(items: Sequence[str]) -> dict[str, Any]:
    """``--live-set NAME=VALUE`` for the dev split: which turn-taking settings a run uses. The manifest records them."""
    out: dict[str, Any] = {}
    for item in items:
        name, sep, value = item.partition("=")
        if not sep or name not in LIVE_OVERRIDES:
            raise SystemExit(f"--live-set takes NAME=VALUE with NAME one of {', '.join(LIVE_OVERRIDES)}; got {item!r}")
        try:
            parsed = LIVE_OVERRIDES[name](value)
        except ValueError:
            raise SystemExit(f"--live-set {name}: {value!r} is not a valid {LIVE_OVERRIDES[name].__name__}") from None
        if name.endswith("_sensitivity") and parsed not in ("LOW", "HIGH"):
            raise SystemExit(f"--live-set {name} must be LOW or HIGH, not {value!r}")
        if name in ("silence_duration_ms", "prefix_padding_ms") and not 0 <= parsed <= 10_000:
            raise SystemExit(f"--live-set {name} must be between 0 and 10000 ms, not {value!r}")
        if name == "stall_nudge_s" and not (parsed == 0 or 2 <= parsed <= 60):
            raise SystemExit(f"--live-set stall_nudge_s must be 0 (off) or between 2 and 60 seconds, not {value!r}")
        if name == "stall_max_nudges" and not 0 <= parsed <= 5:
            raise SystemExit(f"--live-set stall_max_nudges must be between 0 and 5, not {value!r}")
        out[name] = parsed
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run Saakshi evaluation scenarios against the Live agent.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--n", type=int, default=24)
    common.add_argument("--seed", type=int, default=20261130)
    common.add_argument("--split", default="dev", choices=["dev", "test"])
    common.add_argument("--protocols", nargs="+", default=["closed_loop", "open_loop"], choices=PROTOCOLS)
    common.add_argument("--noise-weights", help="e.g. quiet=1,mandi_10db=1,mandi_5db=2,tv_5db=2 (default: equal)")
    common.add_argument("--id-prefix", default="S", help="scenario ids start with this (default S). Give a second, pre-declared batch its own prefix "
                                                         "(and seed) so the two result files can be pooled for H2 without id clashes")
    sub.add_parser("plan", parents=[common], help="print the number of runs and a cost estimate; calls nothing")
    r = sub.add_parser("run", parents=[common], help="run the scenarios")
    r.add_argument("--out", required=True)
    r.add_argument("--cache", default="eval_cache")
    r.add_argument("--concurrency", type=int, default=1)
    r.add_argument("--max-usd", type=float, default=5.0, help="stop starting new runs once the UPPER cost estimate reaches this")
    r.add_argument("--noise-file", help="a recorded noise track (wav) to use instead of procedural noise for mandi/tv conditions")
    r.add_argument("--seller-miss", type=float, default=0.0)
    r.add_argument("--reaction-s", type=float, default=1.0)
    r.add_argument("--tap-after-tries", type=int, default=0,
                   help="post-test v2: after this many spoken yes answers for one version that the agent did not record, the person taps the "
                        "confirm button instead (0 = never, the v1 behaviour)")
    r.add_argument("--tap-delay-s", type=float, default=3.0, help="seconds a person takes to press the button (with --tap-after-tries)")
    r.add_argument("--resume-after-stall", action="store_true",
                   help="post-test v2: when the agent produces no event at all for 25 s, the person speaks again instead of giving up (v1 gave up)")
    r.add_argument("--auto-approve", action="store_true")
    r.add_argument("--max-config-level", type=int, default=None,
                   help="fail any run whose Live session connected above this config level (default: 0 for the test split, 2 for dev)")
    r.add_argument("--live-set", action="append", default=[], metavar="NAME=VALUE",
                   help="dev split only: override a turn-taking setting for this run (start_sensitivity, end_sensitivity, silence_duration_ms, "
                        "prefix_padding_ms, stall_nudge_s, stall_max_nudges). Refused for the test split, which runs the committed defaults. "
                        "Recorded in the manifest.")
    r.add_argument("--save-audio", help="directory for the mixed input and the model's spoken output (for listening)")
    r.add_argument("--tts-style", help='optional TTS style prefix, e.g. "Speak quickly like a busy market worker"')
    r.add_argument("--tts-backend", choices=["auto", "aistudio", "vertex"], default="auto",
                   help="how missing clips are made: aistudio (API key; 100 requests a day on Tier 1) or vertex (the project's Google "
                        "login; needs GOOGLE_CLOUD_PROJECT). Cached clips are used either way.")
    r.add_argument("--offline-tts", action="store_true", help="use the speech-LIKE stand-in instead of Gemini TTS (plumbing only)")
    r.add_argument("--fake-model", action="store_true", help="use the scripted stand-in instead of the Live API (plumbing only)")
    r.add_argument("--virtual-time", action="store_true", help="deterministic clock, no sleeping (only sensible with --fake-model)")
    ns = ap.parse_args(argv)

    weights = None
    if ns.noise_weights:
        weights = {k.strip(): float(v) for k, v in (kv.split("=") for kv in ns.noise_weights.split(","))}
        bad = set(weights) - set(NOISE_SPECS)
        if bad:
            raise SystemExit(f"unknown noise condition(s): {', '.join(sorted(bad))}; choose from {', '.join(NOISE_SPECS)}")
    scenarios = generate(ns.n, seed=ns.seed, split=ns.split, noise_weights=weights, id_prefix=ns.id_prefix)
    if ns.cmd == "plan":
        print(plan_text(ns.n, ns.protocols))
        return 0
    if not (ns.fake_model or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_CLOUD_PROJECT")):
        print("No API key found (GEMINI_API_KEY). Use --fake-model to test the plumbing, or set a key.", file=sys.stderr)
        return 2
    noise_file = None
    if ns.noise_file:
        data, sr = sf.read(ns.noise_file, dtype="float32", always_2d=True)
        from .audio import resample
        noise_file = resample(data.mean(axis=1), int(sr), SR)
    synth = Synthesizer(ns.cache, offline=ns.offline_tts or ns.fake_model and not os.environ.get("GEMINI_API_KEY"), style=ns.tts_style,
                        backend=ns.tts_backend)
    overrides = parse_live_overrides(ns.live_set)
    if overrides and ns.split == "test":
        raise SystemExit("--live-set is for the dev split. The test split runs the committed defaults; change them in the code, before the freeze.")
    live = LiveSettings(greet=False)
    for name, value in overrides.items():
        setattr(live, name, value)
    cfg = RunnerConfig(virtual_time=ns.virtual_time, fake_model=ns.fake_model, seller_miss_rate=ns.seller_miss, live=live,
                       max_config_level=ns.max_config_level if ns.max_config_level is not None else (0 if ns.split == "test" else 2),
                       reaction_s=ns.reaction_s, auto_approve=ns.auto_approve, save_audio_dir=ns.save_audio,
                       tap_after_tries=ns.tap_after_tries, tap_delay_s=ns.tap_delay_s, resume_after_stall=ns.resume_after_stall)
    print(plan_text(len(scenarios), ns.protocols))
    summary = asyncio.run(run_batch(scenarios, ns.protocols, synth=synth, cfg=cfg, out_path=Path(ns.out), concurrency=ns.concurrency,
                                    max_usd=ns.max_usd, noise_bank=NoiseBank(noise_file=noise_file) if noise_file is not None else None))
    manifest = write_manifest(Path(ns.out), vars(ns), cfg, synth, summary)
    print(json.dumps(summary))
    print(f"manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
