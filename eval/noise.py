"""Procedural background noise and SNR mixing for the noisy-market test conditions.

Everything here is a PROXY. Procedural noise is not a recording of a real mandi. For the final numbers, drop a
recorded market/TV track in with `--noise-file` (see docs/EVAL_PROTOCOL.md). SNR is measured over speech-active
frames (not whole-clip RMS), so pauses do not inflate it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np
from scipy.signal import butter, sosfilt

from .audio import SR, active_rms, dbfs, rms

# condition -> (noise kind, target SNR in dB over speech-active frames)
NOISE_SPECS: dict[str, tuple[str, float]] = {
    "quiet": ("room", 35.0),
    "mandi_10db": ("mandi", 10.0),
    "mandi_5db": ("mandi", 5.0),
    "tv_5db": ("tv", 5.0),
}


def _unit(x: np.ndarray) -> np.ndarray:
    r = rms(x)
    return (x / r).astype(np.float32) if r > 0 else x.astype(np.float32)


def _lowpass(x: np.ndarray, fc: float, sr: int, order: int = 4) -> np.ndarray:
    return sosfilt(butter(order, fc / (sr / 2), "low", output="sos"), x)


def _bandpass(x: np.ndarray, lo: float, hi: float, sr: int, order: int = 2) -> np.ndarray:
    return sosfilt(butter(order, [lo / (sr / 2), min(hi, sr / 2 - 1) / (sr / 2)], "band", output="sos"), x)


def pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.arange(len(spec), dtype=np.float64)
    f[0] = 1.0
    return _unit(np.fft.irfft(spec / np.sqrt(f), n))


def engine_noise(n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    """Diesel tractor / generator: a slowly drifting low fundamental with strong harmonics, plus low rumble."""
    drift = _lowpass(rng.standard_normal(n), 0.7, sr, 2)
    drift = drift / (np.std(drift) + 1e-12) * 0.04
    f0 = 32.0 * (1.0 + drift)
    phase = 2 * np.pi * np.cumsum(f0) / sr
    sig = np.zeros(n)
    for h in range(1, 14):
        sig += np.sin(h * phase + rng.uniform(0, 2 * np.pi)) / h
    sig += 0.6 * _lowpass(pink_noise(n, rng), 700, sr)
    return _unit(sig)


def horn_noise(n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    out = np.zeros(n)
    t = rng.uniform(0.5, 3.0)
    while t * sr < n - sr:
        length = rng.uniform(0.4, 1.4)
        start, count = int(t * sr), int(length * sr)
        count = min(count, n - start)
        tt = np.arange(count) / sr
        f1 = rng.uniform(380, 480)
        tone = np.sin(2 * np.pi * f1 * tt) + 0.8 * np.sin(2 * np.pi * f1 * 1.25 * tt) + 0.3 * np.sin(2 * np.pi * 2 * f1 * tt)
        env = np.minimum(1.0, np.minimum(tt, tt[::-1] if count else tt) / 0.02)
        out[start:start + count] += tone * env
        t += length + rng.uniform(3.0, 9.0)
    return _unit(out) if rms(out) > 0 else out.astype(np.float32)


_VOWELS = [(300, 870, 2240), (400, 1000, 2400), (550, 1700, 2500), (700, 1100, 2600), (500, 1500, 2500), (350, 2100, 2800)]


def _talker(n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    """One speech-like voice: glottal-like pulse train through random formant shapes, syllable bursts and pauses."""
    f0 = rng.uniform(95, 230)
    t = np.arange(n) / sr
    source = np.zeros(n)
    for h in range(1, 25):
        source += np.sin(2 * np.pi * f0 * h * t + rng.uniform(0, 6.28)) / h
    shaped = [sum(_bandpass(source, f * 0.85, f * 1.15, sr) * g for f, g in zip(v, (1.0, 0.7, 0.4))) for v in _VOWELS]
    out = np.zeros(n)
    pos = 0
    while pos < n:
        syl = int(rng.uniform(0.09, 0.22) * sr)
        gap = int(rng.uniform(0.0, 0.5) * sr) if rng.random() < 0.3 else 0
        seg = min(syl, n - pos)
        env = np.hanning(seg) if seg > 1 else np.ones(seg)
        out[pos:pos + seg] += shaped[rng.integers(len(shaped))][pos:pos + seg] * env
        pos += syl + gap
    return _unit(out)


def babble_procedural(n: int, sr: int, rng: np.random.Generator, talkers: int = 6) -> np.ndarray:
    return _unit(sum(_talker(n, sr, rng) for _ in range(talkers)))


def babble_from_clips(clips: Sequence[np.ndarray], n: int, rng: np.random.Generator, talkers: int = 6) -> np.ndarray:
    """Real competing speech: sum several talkers, each a random chain of the given speech clips with gaps."""
    if not clips:
        raise ValueError("no clips to build babble from")
    mix = np.zeros(n)
    for _ in range(talkers):
        track = np.zeros(n)
        pos = int(rng.uniform(0, 1.5) * SR)
        while pos < n:
            c = clips[rng.integers(len(clips))]
            seg = c[: n - pos]
            track[pos:pos + len(seg)] += seg
            pos += len(c) + int(rng.uniform(0.1, 1.2) * SR)
        mix += _unit(track) if rms(track) > 0 else track
    return _unit(mix)


def generate_noise(kind: str, seconds: float, sr: int = SR, seed: int = 0,
                   babble_clips: Optional[Sequence[np.ndarray]] = None) -> np.ndarray:
    """Unit-RMS noise of the named kind: room | engine | horn | babble | tv | mandi."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    if kind == "room":
        return _unit(_lowpass(pink_noise(n, rng), 3000, sr))
    if kind == "engine":
        return engine_noise(n, sr, rng)
    if kind == "horn":
        return horn_noise(n, sr, rng)
    if kind == "babble":
        return babble_from_clips(babble_clips, n, rng, 6) if babble_clips else babble_procedural(n, sr, rng, 6)
    if kind == "tv":
        talk = babble_from_clips(babble_clips, n, rng, 2) if babble_clips else babble_procedural(n, sr, rng, 2)
        music = _unit(_bandpass(pink_noise(n, rng), 150, 5500, sr))
        return _unit(talk + 0.25 * music)
    if kind == "mandi":
        eng = engine_noise(n, sr, rng)
        bab = babble_from_clips(babble_clips, n, rng, 8) if babble_clips else babble_procedural(n, sr, rng, 8)
        horn = horn_noise(n, sr, rng)
        return _unit(1.0 * eng + 0.8 * bab + 0.5 * horn)
    raise ValueError(f"unknown noise kind {kind!r}")


def seamless_loop(noise: np.ndarray, fade_s: float = 0.5, sr: int = SR) -> np.ndarray:
    """Make a buffer that can repeat with no click: cross-fade its tail into its head."""
    f = min(int(fade_s * sr), len(noise) // 4)
    if f < 2:
        return noise
    head, tail = noise[:f], noise[-f:]
    w = np.linspace(0.0, 1.0, f, dtype=np.float32)
    blended = tail * (1 - w) + head * w
    return np.concatenate([noise[f:-f], blended]).astype(np.float32)


@dataclass
class MixResult:
    mixed: np.ndarray
    noise_gain: float
    target_snr_db: float
    realised_snr_db: float
    peak_scale: float  # < 1.0 if the mix was scaled down to avoid clipping


def realised_snr_db(speech: np.ndarray, noise_part: np.ndarray, sr: int = SR) -> float:
    s, n = active_rms(speech, sr), rms(noise_part)
    return 200.0 if n <= 0 else dbfs(s) - dbfs(n)


def mix_at_snr(speech: np.ndarray, noise: np.ndarray, snr_db: float, sr: int = SR, offset: int = 0,
               peak_limit: float = 0.98) -> MixResult:
    """Add noise (unit-RMS, looped) to speech so that speech-active RMS / noise RMS = snr_db."""
    n = len(speech)
    reps = int(np.ceil((n + offset) / len(noise))) + 1
    seg = np.tile(noise, reps)[offset:offset + n]
    s = active_rms(speech, sr)
    gain = s / (10 ** (snr_db / 20)) / max(rms(seg), 1e-12)
    noisy = speech + seg * gain
    peak = float(np.max(np.abs(noisy))) if n else 0.0
    scale = 1.0 if peak <= peak_limit else peak_limit / peak
    return MixResult((noisy * scale).astype(np.float32), float(gain), snr_db, realised_snr_db(speech, seg * gain, sr), scale)


class NoiseStream:
    """Endless, click-free background noise at a fixed gain, read in small chunks for real-time injection."""

    def __init__(self, noise: np.ndarray, gain: float, seed: int = 0) -> None:
        self._buf = seamless_loop(noise.astype(np.float32))
        self._gain = float(gain)
        self._pos = int(np.random.default_rng(seed).integers(len(self._buf)))

    def read(self, n: int) -> np.ndarray:
        idx = (self._pos + np.arange(n)) % len(self._buf)
        self._pos = int((self._pos + n) % len(self._buf))
        return self._buf[idx] * self._gain

    @staticmethod
    def for_condition(condition: str, speech_ref: np.ndarray, seconds: float = 90.0, seed: int = 0,
                      babble_clips: Optional[Sequence[np.ndarray]] = None, noise_file: Optional[np.ndarray] = None,
                      sr: int = SR) -> tuple["NoiseStream", float]:
        """(stream, target_snr_db) for a named condition, with the gain set from a reference speech clip."""
        kind, snr = NOISE_SPECS[condition]
        buf = _unit(noise_file) if noise_file is not None else generate_noise(kind, seconds, sr, seed, babble_clips)
        gain = active_rms(speech_ref, sr) / (10 ** (snr / 20))
        return NoiseStream(buf, gain, seed), snr
