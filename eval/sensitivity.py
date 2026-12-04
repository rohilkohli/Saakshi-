"""Screen start-of-speech sensitivity with short synthetic confirmations and babble controls.

The fake-model path is a scripted plumbing test only; it does not measure recognition or sensitivity.
"""
from __future__ import annotations

import argparse
import asyncio
import math
import os
import statistics
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np

from saakshi.audio_util import tone_pcm24
from saakshi.engine import SaleEngine
from saakshi.fake_live import FakeLiveSession, audio_msg, turn_complete_msg
from saakshi.live_bridge import LiveAgentSession, LiveSettings, SessionFactory
from saakshi.tools import ToolDispatcher

from .audio import SR, active_rms
from .noise import NoiseStream, generate_noise
from .runner import AudioPlayer, ConfigLevelError, RealTime, RunnerConfig, VirtualTime
from .scenarios import OPERATOR_VOICES, TTS_LANG
from .synth import Synthesizer

CONFIRMATIONS = {
    "hi": ("जी", "हाँ", "नहीं", "ठीक है"),
    "pa": ("ਜੀ", "ਹਾਂ", "ਨਹੀਂ", "ਠੀਕ ਹੈ"),
}
SENSITIVITIES: dict[str, Optional[str]] = {"low": "LOW", "high": "HIGH", "unset": None}
TURN_TIMEOUT_S = 8.0
FAKE_REPLY_LATENCY_S = 0.25


class ScriptedSensitivitySession(FakeLiveSession):
    def __init__(self, respond: bool, sleep: Any) -> None:
        super().__init__()
        self.respond = respond
        self.sleep = sleep
        self._tasks: set[asyncio.Task] = set()

    def on_clip_finished(self, _label: str) -> None:
        if not self.respond:
            return
        task = asyncio.create_task(self._answer())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _answer(self) -> None:
        await self.sleep(FAKE_REPLY_LATENCY_S)
        self.push(audio_msg(tone_pcm24(0.2)), turn_complete_msg())

    async def aclose(self) -> None:
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


def scripted_factory(session: ScriptedSensitivitySession) -> SessionFactory:
    def factory(_level: int, _handle: Optional[str]):
        @asynccontextmanager
        async def managed():
            try:
                yield session
            finally:
                await session.aclose()
        return managed()
    return factory


def scripted_reply(setting: str, snr: int, speech: bool, phrase: str) -> bool:
    """Deterministic outcomes to exercise both counters without pretending to model recognition."""
    if speech:
        return not (setting == "low" and phrase in ("जी", "ਜੀ"))
    return setting == "high" and snr == 5


async def run_trial(
    clip: np.ndarray,
    noise: np.ndarray,
    *,
    snr: int,
    setting: str,
    speech: bool,
    seed: int,
    fake_model: bool,
    phrase: str,
    session_factory: Optional[SessionFactory] = None,
) -> dict[str, Any]:
    clock = VirtualTime() if fake_model else RealTime()
    fake_session: Optional[ScriptedSensitivitySession] = None
    factory = session_factory
    if fake_model:
        fake_session = ScriptedSensitivitySession(
            scripted_reply(setting, snr, speech, phrase), clock.sleep)
        factory = factory or scripted_factory(fake_session)

    live_settings = LiveSettings.from_env()
    live_settings.greet = False
    live_settings.start_sensitivity = SENSITIVITIES[setting]
    engine = SaleEngine(clock=clock)
    errors: list[str] = []

    def on_event(event: Any) -> None:
        if event.type == "error":
            errors.append(str(event.data.get("message", "Live session error")))
        elif event.type == "closed" and event.data.get("reason"):
            errors.append(f"Live session closed: {event.data['reason']}")

    session = LiveAgentSession(
        ToolDispatcher(engine), live_settings, session_factory=factory,
        clock=clock, greet=False, on_event=on_event)
    player: Optional[AudioPlayer] = None
    started = False

    async def trial() -> dict[str, Any]:
        nonlocal player, started
        try:
            await session.start()
            started = True
            if session.level > 0:
                raise ConfigLevelError(
                    f"the Live session connected at reduced config level {session.level}; "
                    "the sensitivity check requires level 0")

            noise_gain = active_rms(clip) / (10 ** (snr / 20))
            noise_stream = NoiseStream(noise, noise_gain, seed)
            player_cfg = RunnerConfig(chunk_ms=30, max_config_level=0)
            player = AudioPlayer(session, noise_stream, clock, player_cfg)
            player.clock_sleep = clock.sleep
            if fake_session is not None:
                player.hook = fake_session.on_clip_finished
            player.start()
            audio = clip if speech else np.zeros_like(clip, dtype=np.float32)
            end_ts = await player.speak(audio, "speech" if speech else "noise")
            deadline = end_ts + TURN_TIMEOUT_S
            while session.turns == 0 and clock() < deadline:
                if errors:
                    raise RuntimeError("; ".join(errors))
                await clock.sleep(min(0.05, deadline - clock()))
            if errors:
                raise RuntimeError("; ".join(errors))
            latency = session.turn_latencies_s[0] if session.turn_latencies_s else None
            return {
                "turns": session.turns,
                "latency_s": latency,
                "cost_usd_high": float(session.cost.estimate()["usd_high"]),
                "level": session.level,
            }
        finally:
            if player is not None:
                await player.stop()
            if started:
                await session.stop()

    result: dict[str, Any] = {}
    done = asyncio.Event()

    async def run_and_signal() -> None:
        try:
            result.update(await trial())
        finally:
            done.set()

    task = asyncio.create_task(run_and_signal())
    max_s = TURN_TIMEOUT_S + len(clip) / SR + 15.0
    try:
        await clock.drive(done, max_s)
        await task
    except BaseException:
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        raise
    return result


def summarize(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    summary = []
    for setting in SENSITIVITIES:
        for snr in (5, 10):
            group = [r for r in rows if r["setting"] == setting and r["snr"] == snr]
            speech_rows = [r for r in group if r["speech"]]
            control_rows = [r for r in group if not r["speech"]]
            latencies = [r["latency_s"] for r in speech_rows
                         if r["turns"] > 0 and r["latency_s"] is not None]
            summary.append({
                "setting": setting,
                "snr": snr,
                "speech_trials": len(speech_rows),
                "dropped_replies": sum(r["turns"] == 0 for r in speech_rows),
                "noise_controls": len(control_rows),
                "invented_turns": sum(r["turns"] > 0 for r in control_rows),
                "median_reply_s": statistics.median(latencies) if latencies else None,
                "timed_replies": len(latencies),
            })
    return summary


def render_report(
    rows: Sequence[dict[str, Any]],
    *,
    clips: int,
    settings: Sequence[str],
    snrs: Sequence[int],
    fake_model: bool,
    synth: Synthesizer,
    live_model: str,
    seed: int,
    max_usd: float,
    spent_usd: float,
    skipped: int,
) -> str:
    table = summarize(rows)
    active = [r for r in table if r["setting"] in settings and r["snr"] in snrs]
    lines = [
        "# Start-of-speech sensitivity screening",
        "",
        "**This is a screening check, not a product-quality estimate or field validation.**",
        "It uses synthetic Hindi and Punjabi voices and procedurally generated babble; it does not use volunteer recordings.",
        "",
        f"- Input synthesis: {'offline stand-in' if synth.is_fake else synth.model}.",
        f"- Live model: {'scripted fake model (plumbing only)' if fake_model else live_model}.",
        f"- Trials requested: {clips} speech clips and {clips} noise-only controls per setting and SNR.",
        f"- Seed: {seed}; Live-cost cap: USD {max_usd:.2f}.",
        f"- Upper Live-cost estimate: USD {spent_usd:.4f}; TTS synthesis cost is not included.",
        f"- Trials not started because the cost cap was reached: {skipped}.",
        f"- A dropped reply is no completed agent turn within {TURN_TIMEOUT_S:.1f}s of clip end. "
        "Latency is measured to the first model audio; noise-only turns use the same observation window.",
        "",
        "| Start sensitivity | Babble SNR | Speech trials | Dropped replies | Noise-only controls | Invented turns | Median reply latency |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in active:
        median = "n/a" if row["median_reply_s"] is None else f"{row['median_reply_s']:.3f}s (n={row['timed_replies']})"
        lines.append(
            f"| {row['setting']} | {row['snr']} dB | {row['speech_trials']} | "
            f"{row['dropped_replies']} | {row['noise_controls']} | {row['invented_turns']} | {median} |")
    if fake_model:
        lines.extend([
            "",
            "Fake-model turn outcomes are scripted to exercise the counters and cost-cap plumbing; they are not evidence "
            "about the model's speech detection.",
        ])
    else:
        lines.extend([
            "",
            f"The input clips were generated with {synth.model}; babble was generated by `eval.noise`. "
            "Latency is measured from the end of the input clip to the first model audio. The cost estimate covers "
            "the Live-session meter only and may exclude model thinking-token charges.",
        ])
    return "\n".join(lines) + "\n"


async def run_experiment(args: argparse.Namespace, synth: Synthesizer) -> tuple[list[dict[str, Any]], float, int]:
    clips_by_id: list[tuple[str, str, np.ndarray]] = []
    for i in range(args.clips):
        language = ("hi", "pa")[i % 2]
        phrase = CONFIRMATIONS[language][(i // 2) % 4]
        voice = OPERATOR_VOICES[0 if language == "hi" else 1]
        clip = synth.clip(phrase, voice, TTS_LANG[language]).audio
        clips_by_id.append((language, phrase, clip))

    noise_cache: dict[tuple[int, int], np.ndarray] = {}
    for snr_index, snr in enumerate(args.snr):
        for i, (_, _, clip) in enumerate(clips_by_id):
            seed = args.seed + snr_index * 100_000 + i
            noise_cache[(snr, i)] = generate_noise(
                "babble", max(1.0, len(clip) / SR + 1.0), SR, seed=seed,
                babble_clips=[item[2] for item in clips_by_id])

    rows: list[dict[str, Any]] = []
    spent = 0.0
    planned = len(args.settings) * len(args.snr) * args.clips * 2
    for setting in args.settings:
        for snr_index, snr in enumerate(args.snr):
            for i, (language, phrase, clip) in enumerate(clips_by_id):
                seed = args.seed + snr_index * 100_000 + i
                noise = noise_cache[(snr, i)]
                for speech in (True, False):
                    if spent >= args.max_usd:
                        return rows, spent, planned - len(rows)
                    result = await run_trial(
                        clip, noise, snr=snr, setting=setting, speech=speech,
                        seed=seed, fake_model=args.fake_model, phrase=phrase)
                    result.update({
                        "setting": setting, "snr": snr, "speech": speech,
                        "language": language, "phrase": phrase,
                    })
                    rows.append(result)
                    spent += result["cost_usd_high"]
    return rows, spent, planned - len(rows)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Screen Live start-of-speech sensitivity with short synthetic confirmations.")
    parser.add_argument("--clips", type=int, default=20, help="speech clips per setting and SNR (also run one control per clip)")
    parser.add_argument("--snr", nargs="+", type=int, choices=(5, 10), default=[5, 10])
    parser.add_argument("--settings", nargs="+", choices=tuple(SENSITIVITIES), default=["low", "high", "unset"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--cache", default="eval_cache")
    parser.add_argument("--seed", type=int, default=20261203)
    parser.add_argument("--max-usd", type=float, default=5.0,
                        help="stop starting trials once the upper Live-cost estimate reaches this cap")
    parser.add_argument("--fake-model", action="store_true", help="use offline audio and scripted fake turns for plumbing tests")
    parser.add_argument("--tts-backend", choices=["auto", "aistudio", "vertex"], default="auto",
                        help="how missing clips are made: aistudio (API key; 100 requests a day on Tier 1) or vertex "
                             "(the project's Google login; needs GOOGLE_CLOUD_PROJECT). Cached clips are used either way.")
    args = parser.parse_args(argv)
    if args.clips < 1:
        parser.error("--clips must be at least 1")
    if not math.isfinite(args.max_usd) or args.max_usd <= 0:
        parser.error("--max-usd must be a finite number greater than 0")
    if len(set(args.settings)) != len(args.settings):
        parser.error("--settings must not contain duplicates")
    if len(set(args.snr)) != len(args.snr):
        parser.error("--snr must not contain duplicates")
    if not args.fake_model and not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        print("Gemini TTS requires GEMINI_API_KEY or GOOGLE_API_KEY. Set a key or use --fake-model for plumbing tests.",
              file=sys.stderr)
        return 2

    synth = Synthesizer(args.cache, offline=args.fake_model, backend=args.tts_backend)
    rows, spent, skipped = asyncio.run(run_experiment(args, synth))
    report = render_report(
        rows, clips=args.clips, settings=args.settings, snrs=args.snr,
        fake_model=args.fake_model, synth=synth, live_model=LiveSettings.from_env().model,
        seed=args.seed, max_usd=args.max_usd, spent_usd=spent, skipped=skipped)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"wrote {out} ({len(rows)} trials; {skipped} not started; upper Live estimate USD {spent:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
