"""Text-to-speech for the test utterances: Gemini TTS with a disk cache, plus an offline stand-in.

Every clip the harness needs is made BEFORE a live session starts (see scenarios.utterance_specs) so that
synthesis time never leaks into measured turn latency or confirmation time.

LIMITS to report with any result: synthetic voices are cleaner and more regular than real speakers and come from the
same model family as the agent under test; Lombard effect (speaking louder in noise) is not modelled. The offline
stand-in produces speech-LIKE sound for plumbing tests only. Results built on it must never be reported as accuracy.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Optional

import numpy as np
import soundfile as sf

from .audio import SR, decode_audio_bytes, frame_rms, resample, scale_to_active_dbfs
from .noise import _talker, _unit
from .scenarios import Scenario, UtteranceSpec, utterance_specs

DEFAULT_MODEL = "gemini-3.8-flash-tts"
NOMINAL_DBFS = -26.0
PAD_S = 0.15


@dataclass
class Clip:
    key: str
    text: str
    voice: str
    language_code: str
    audio: np.ndarray  # mono float32 at 16 kHz, trimmed, at NOMINAL_DBFS active level
    synthetic_fallback: bool = False

    @property
    def seconds(self) -> float:
        return len(self.audio) / SR


def trim_and_level(x: np.ndarray, sr: int = SR, floor_db: float = -45.0) -> np.ndarray:
    """Cut silence at both ends (keeping a short pad) and set a nominal active speech level."""
    r = frame_rms(x, sr, 10)
    if len(r) == 0 or r.max() <= 0:
        return x.astype(np.float32)
    idx = np.where(r >= r.max() * 10 ** (floor_db / 20))[0]
    lo = max(0, int(idx[0] * sr * 0.01) - int(PAD_S * sr))
    hi = min(len(x), int((idx[-1] + 1) * sr * 0.01) + int(PAD_S * sr))
    return scale_to_active_dbfs(x[lo:hi].astype(np.float32), NOMINAL_DBFS, sr)


def fake_speech(text: str, voice: str, language_code: str) -> np.ndarray:
    """Speech-LIKE audio of a plausible length. Deterministic. Not intelligible; for plumbing tests only."""
    seed = int(hashlib.sha256(f"{text}|{voice}|{language_code}".encode()).hexdigest()[:8], 16)
    seconds = min(9.0, max(0.8, 0.075 * len(text)))
    sig = _talker(int(seconds * SR), SR, np.random.default_rng(seed))
    pad = np.zeros(int(0.3 * SR), dtype=np.float32)
    return trim_and_level(np.concatenate([pad, _unit(sig) * 0.1, pad]))


def _code(exc: BaseException) -> Optional[int]:
    c = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    return c if isinstance(c, int) else None


def _is_bad_request(exc: BaseException) -> bool:
    return _code(exc) in (400, 422) or "INVALID_ARGUMENT" in str(exc)


def _is_retryable(exc: BaseException) -> bool:
    return _code(exc) in (429, 500, 502, 503, 504) or isinstance(exc, (TimeoutError, ConnectionError))


class Synthesizer:
    def __init__(self, cache_dir: str | Path, *, client: Any = None, model: str = DEFAULT_MODEL,
                 style: Optional[str] = None, offline: bool = False, retries: int = 3, backoff_s: float = 2.0,
                 min_interval_s: float = 0.0) -> None:
        self.cache_dir = Path(cache_dir)
        self.model, self.style, self.retries, self.backoff_s = model, style, retries, backoff_s
        self.min_interval_s = min_interval_s
        self.offline = offline
        self._client = client
        if not offline and client is None and (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
            from google import genai
            self._client = genai.Client()
        if not offline and self._client is None:
            raise RuntimeError("No Gemini client: set GEMINI_API_KEY (or GOOGLE_API_KEY), pass a client, or use offline=True "
                               "(offline clips are for plumbing tests only).")
        self._variant: Optional[int] = None
        self._lock = threading.Lock()
        self._last_call = 0.0
        self.calls = 0
        self.cache_hits = 0
        (self.cache_dir / ("offline" if offline else "tts")).mkdir(parents=True, exist_ok=True)

    @property
    def is_fake(self) -> bool:
        return self.offline

    # ------------------------------------------------------------------ cache
    def _key(self, text: str, voice: str, language_code: str) -> str:
        mode = "offline" if self.offline else f"{self.model}|{self.style or ''}"
        return hashlib.sha256(f"{mode}|{voice}|{language_code}|{text}".encode("utf-8")).hexdigest()[:32]

    def _path(self, key: str) -> Path:
        return self.cache_dir / ("offline" if self.offline else "tts") / f"{key}.wav"

    def clip(self, text: str, voice: str, language_code: str) -> Clip:
        key = self._key(text, voice, language_code)
        path = self._path(key)
        if path.exists():
            audio, sr = sf.read(path, dtype="float32")
            with self._lock:
                self.cache_hits += 1
            return Clip(key, text, voice, language_code, audio if sr == SR else resample(audio, sr, SR), self.offline)
        audio = fake_speech(text, voice, language_code) if self.offline else self._tts(text, voice, language_code)
        tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
        sf.write(tmp, audio, SR, format="WAV", subtype="PCM_16")
        os.replace(tmp, path)
        path.with_suffix(".json").write_text(json.dumps(
            {"text": text, "voice": voice, "language_code": language_code, "model": None if self.offline else self.model,
             "style": self.style, "offline": self.offline, "created": time.time()}, ensure_ascii=False), encoding="utf-8")
        return Clip(key, text, voice, language_code, audio, self.offline)

    # ------------------------------------------------------------------ Gemini TTS
    def _variants(self, prompt: str, voice: str, lang: str) -> list[dict[str, Any]]:
        spec = {"voice": voice, "language": lang}
        base = {"model": self.model, "response_format": {"type": "audio"}}
        return [
            {**base, "input": prompt, "generation_config": {"speech_config": [spec]}},
            {**base, "input": [{"type": "text", "text": prompt}], "generation_config": {"speech_config": [spec]}},
            {**base, "input": prompt, "generation_config": {"speech_config": spec}},
            {**base, "input": prompt, "generation_config": {"speech_config": [{"voice": voice}]}},
        ]

    def _tts(self, text: str, voice: str, language_code: str) -> np.ndarray:
        prompt = f"{self.style}: {text}" if self.style else text
        variants = self._variants(prompt, voice, language_code)
        order = [self._variant] if self._variant is not None else list(range(len(variants)))
        last: Optional[BaseException] = None
        for vi in order:
            for attempt in range(self.retries + 1):
                self._throttle()
                try:
                    with self._lock:
                        self.calls += 1
                    resp = self._client.interactions.create(**variants[vi])
                    audio, sr = self._extract(resp)
                    self._variant = vi
                    return trim_and_level(resample(audio, sr, SR))
                except Exception as exc:  # noqa: BLE001 - we classify below
                    last = exc
                    if _is_bad_request(exc) and self._variant is None:
                        break  # try the next call shape
                    if _is_retryable(exc) and attempt < self.retries:
                        time.sleep(self.backoff_s * (2 ** attempt))
                        continue
                    raise
        raise RuntimeError(f"Gemini TTS rejected every request shape; last error: {last!r}") from last

    def _throttle(self) -> None:
        if self.min_interval_s <= 0:
            return
        with self._lock:
            wait = self._last_call + self.min_interval_s - time.monotonic()
            self._last_call = max(time.monotonic(), self._last_call + self.min_interval_s)
        if wait > 0:
            time.sleep(wait)

    @staticmethod
    def _extract(resp: Any) -> tuple[np.ndarray, int]:
        a = getattr(resp, "output_audio", None)
        if a is None:
            raise ValueError("TTS response has no output_audio")
        data = a.data
        if isinstance(data, str):
            data = base64.b64decode(data)
        if not data:
            raise ValueError("TTS response audio is empty")
        return decode_audio_bytes(bytes(data), getattr(a, "mime_type", None), getattr(a, "sample_rate", None))

    # ------------------------------------------------------------------ scenarios
    def prepare(self, scenario: Scenario) -> dict[str, Clip]:
        return {k: self.clip(s.text, s.voice, s.language_code) for k, s in utterance_specs(scenario).items()}

    def prepare_many(self, scenarios: Iterable[Scenario], workers: int = 4) -> dict[str, dict[str, Clip]]:
        scs = list(scenarios)
        # de-duplicate first so identical phrases (e.g. "haan ji") are synthesised once, not once per worker
        unique: dict[str, UtteranceSpec] = {}
        for sc in scs:
            for s in utterance_specs(sc).values():
                unique.setdefault(self._key(s.text, s.voice, s.language_code), s)
        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            list(ex.map(lambda s: self.clip(s.text, s.voice, s.language_code), unique.values()))
        return {sc.scenario_id: self.prepare(sc) for sc in scs}


def write_audition_pack(scenarios: Iterable[Scenario], synth: Synthesizer, out_dir: str | Path, limit: int = 20) -> Path:
    """WAV files plus a checklist so a native Punjabi/Hindi speaker can confirm the numbers are pronounced as intended."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    lines = ["# Audition pack", "",
             "For each clip: does the speaker say the intended numbers, in natural Hindi/Punjabi? Mark OK / WRONG and note why.", "",
             "| file | language | style | intended (weight kg / moisture / rate) | text | OK? |", "|---|---|---|---|---|---|"]
    for sc in list(scenarios)[:limit]:
        s = utterance_specs(sc)["statement"]
        c = synth.clip(s.text, s.voice, s.language_code)
        name = f"{sc.scenario_id}_{sc.language}.wav"
        sf.write(out / name, c.audio, SR, format="WAV", subtype="PCM_16")
        lines.append(f"| {name} | {sc.language} | {sc.number_style} | {sc.total_kg} / {sc.moisture} / {sc.rate} | {s.text} | |")
    (out / "index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out / "index.md"


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Make an audition pack: WAV files plus a checklist for a native Hindi/Punjabi speaker.")
    ap.add_argument("audition")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--cache", default="eval_cache")
    ap.add_argument("--out", default="audition")
    ap.add_argument("--style")
    ap.add_argument("--offline", action="store_true", help="speech-LIKE stand-in (plumbing only; useless for listening)")
    ns = ap.parse_args(argv)
    from .scenarios import generate
    synth = Synthesizer(ns.cache, offline=ns.offline, style=ns.style)
    idx = write_audition_pack(generate(ns.n, seed=ns.seed, split=ns.split), synth, ns.out, limit=ns.n)
    print(f"wrote {idx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
