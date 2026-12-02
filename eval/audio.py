"""Small audio helpers: PCM conversion, resampling, chunking, speech-active RMS."""
from __future__ import annotations

import io
import math
from typing import Iterator, Optional

import numpy as np
from scipy.signal import resample_poly

SR = 16_000  # what the Live API wants as input
OUT_SR = 24_000  # what the Live API returns


def to_float(x: np.ndarray) -> np.ndarray:
    if x.dtype == np.int16:
        return x.astype(np.float32) / 32768.0
    return x.astype(np.float32, copy=False)


def to_pcm16(x: np.ndarray) -> bytes:
    """Float [-1, 1] to little-endian 16-bit PCM bytes (clipped, never wrapped)."""
    return (np.clip(x, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def from_pcm16(b: bytes) -> np.ndarray:
    return np.frombuffer(b, dtype="<i2").astype(np.float32) / 32768.0


def resample(x: np.ndarray, sr_from: int, sr_to: int) -> np.ndarray:
    if sr_from == sr_to:
        return x.astype(np.float32, copy=False)
    g = math.gcd(sr_from, sr_to)
    return resample_poly(x, sr_to // g, sr_from // g).astype(np.float32)


def chunk_pcm16(pcm: bytes, sr: int = SR, ms: int = 30) -> Iterator[bytes]:
    """Yield fixed-size chunks (default 30 ms; Google advises 20 to 40 ms for the Live API)."""
    size = int(sr * ms / 1000) * 2
    for i in range(0, len(pcm), size):
        yield pcm[i:i + size]


def frame_rms(x: np.ndarray, sr: int = SR, frame_ms: int = 20) -> np.ndarray:
    n = int(sr * frame_ms / 1000)
    usable = (len(x) // n) * n
    if usable == 0:
        return np.array([float(np.sqrt(np.mean(np.square(x))))]) if len(x) else np.zeros(0)
    fr = x[:usable].reshape(-1, n)
    return np.sqrt(np.mean(np.square(fr, dtype=np.float64), axis=1))


def active_rms(x: np.ndarray, sr: int = SR, frame_ms: int = 20, gate_db: float = -35.0) -> float:
    """RMS over speech-active frames only: frames within `gate_db` of the loudest frame.
    Silence between words must not drag the speech level down, or the noise would be mixed too quietly."""
    r = frame_rms(x, sr, frame_ms)
    if len(r) == 0 or r.max() <= 0:
        return 0.0
    keep = r >= r.max() * 10 ** (gate_db / 20)
    return float(np.sqrt(np.mean(np.square(r[keep]))))


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if len(x) else 0.0


def dbfs(level: float) -> float:
    return -200.0 if level <= 0 else 20 * math.log10(level)


def scale_to_active_dbfs(x: np.ndarray, target_dbfs: float = -26.0, sr: int = SR) -> np.ndarray:
    cur = active_rms(x, sr)
    if cur <= 0:
        return x
    return (x * (10 ** (target_dbfs / 20) / cur)).astype(np.float32)


def decode_audio_bytes(data: bytes, mime_type: Optional[str] = None, sample_rate: Optional[int] = None) -> tuple[np.ndarray, int]:
    """Decode what a TTS call returned into (mono float32, sample_rate).
    Handles WAV/FLAC/OGG containers (via libsndfile) and raw 16-bit little-endian PCM (Gemini TTS default, 24 kHz)."""
    import soundfile as sf

    mt = (mime_type or "").lower()
    looks_container = data[:4] in (b"RIFF", b"fLaC", b"OggS") or data[:3] == b"ID3" or "wav" in mt or "flac" in mt or "ogg" in mt \
        or "mp3" in mt or "mpeg" in mt
    if looks_container:
        audio, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
        return audio.mean(axis=1).astype(np.float32), int(sr)
    if mt and not any(k in mt for k in ("l16", "pcm", "raw")):
        raise ValueError(f"cannot decode audio of type {mime_type!r}; ask the TTS call for wav or pcm")
    return from_pcm16(data), int(sample_rate or OUT_SR)
