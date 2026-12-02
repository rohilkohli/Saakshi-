"""Tiny audio helpers shared by the stand-in model and the server (no numpy dependency elsewhere in saakshi/)."""
from __future__ import annotations

import numpy as np


def tone_pcm24(seconds: float, freq: float = 180.0, level: float = 0.05) -> bytes:
    """A soft 24 kHz 16-bit tone, standing in for synthesized speech in offline tests."""
    n = int(24_000 * seconds)
    t = np.arange(n) / 24_000
    env = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.02) if n else t
    return (np.clip(level * np.sin(2 * np.pi * freq * t) * env, -1, 1) * 32767).astype("<i2").tobytes()
