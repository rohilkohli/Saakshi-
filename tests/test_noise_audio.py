import io
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.audio import (SR, active_rms, chunk_pcm16, dbfs, decode_audio_bytes, from_pcm16, frame_rms, resample,  # noqa: E402
                        rms, scale_to_active_dbfs, to_pcm16)
from eval.noise import (NOISE_SPECS, NoiseStream, babble_from_clips, generate_noise, mix_at_snr, pink_noise,  # noqa: E402
                        realised_snr_db, seamless_loop)


def speechlike(seconds=3.0, level=0.1, sr=SR, silence_share=0.5, seed=0):
    """Tone bursts at a known RMS with silence in between, standing in for speech with pauses."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    sig = level * np.sqrt(2) * np.sin(2 * np.pi * 220 * t)
    gate = ((t % 1.0) < (1 - silence_share)).astype(np.float32)
    return (sig * gate).astype(np.float32)


# ------------------------------------------------------------------ audio helpers
def test_pcm_roundtrip_and_clipping():
    x = np.array([0.0, 0.5, -0.5, 1.5, -1.5], dtype=np.float32)
    back = from_pcm16(to_pcm16(x))
    assert np.allclose(back[:3], x[:3], atol=1e-4) and back[3] == pytest.approx(1.0, abs=1e-3) and back[4] == pytest.approx(-1.0, abs=1e-3)


def test_resample_length_and_tone():
    t = np.arange(24000) / 24000
    x = np.sin(2 * np.pi * 440 * t).astype(np.float32)
    y = resample(x, 24000, 16000)
    assert len(y) == 16000
    peak = np.argmax(np.abs(np.fft.rfft(y))) * 16000 / len(y)
    assert abs(peak - 440) < 2
    assert resample(x, 24000, 24000) is not None


def test_chunking_is_30ms_and_lossless():
    pcm = to_pcm16(np.random.default_rng(0).uniform(-0.5, 0.5, SR))
    chunks = list(chunk_pcm16(pcm))
    assert all(len(c) == 960 for c in chunks[:-1]) and b"".join(chunks) == pcm


def test_active_rms_ignores_silence():
    s = speechlike(level=0.1, silence_share=0.5)
    assert rms(s) == pytest.approx(0.1 * np.sqrt(0.5), rel=0.05)  # whole-clip RMS is dragged down by silence
    assert active_rms(s) == pytest.approx(0.1, rel=0.05)  # active RMS is not
    assert active_rms(np.zeros(1000, dtype=np.float32)) == 0.0
    assert frame_rms(np.ones(1000, dtype=np.float32) * 0.2, SR, 20).tolist() == pytest.approx([0.2] * 3)


def test_scale_to_active_dbfs():
    out = scale_to_active_dbfs(speechlike(level=0.02), -26.0)
    assert dbfs(active_rms(out)) == pytest.approx(-26.0, abs=0.2)


def test_decode_wav_flac_and_raw_pcm():
    import soundfile as sf
    x = (0.3 * np.sin(2 * np.pi * 300 * np.arange(12000) / 24000)).astype(np.float32)
    for fmt in ("WAV", "FLAC"):
        buf = io.BytesIO()
        sf.write(buf, x, 24000, format=fmt)
        y, sr = decode_audio_bytes(buf.getvalue(), "audio/wav")
        assert sr == 24000 and np.allclose(y, x, atol=1e-3)
    y, sr = decode_audio_bytes(to_pcm16(x), "audio/l16;rate=24000", 24000)
    assert sr == 24000 and np.allclose(y, x, atol=1e-3)
    y, sr = decode_audio_bytes(to_pcm16(x))
    assert sr == 24000
    with pytest.raises(ValueError):
        decode_audio_bytes(b"\x00\x01\x02\x03" * 10, "audio/aac")


# ------------------------------------------------------------------ noise generators
def band_share(x, lo, hi, sr=SR):
    spec = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return spec[(f >= lo) & (f < hi)].sum() / spec.sum()


@pytest.mark.parametrize("kind", ["room", "engine", "horn", "babble", "tv", "mandi"])
def test_noise_is_unit_rms_deterministic_and_finite(kind):
    a = generate_noise(kind, 8.0, seed=3)
    b = generate_noise(kind, 8.0, seed=3)
    c = generate_noise(kind, 8.0, seed=4)
    assert a.dtype == np.float32 and len(a) == 8 * SR and np.isfinite(a).all()
    assert rms(a) == pytest.approx(1.0, rel=0.02)
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_noise_has_the_expected_spectral_character():
    pink = pink_noise(SR * 20, np.random.default_rng(0))
    f = np.fft.rfftfreq(len(pink), 1 / SR)[1:]
    p = (np.abs(np.fft.rfft(pink)) ** 2)[1:]
    sel = (f > 50) & (f < 4000)
    slope = np.polyfit(np.log(f[sel]), np.log(p[sel]), 1)[0]
    assert slope == pytest.approx(-1.0, abs=0.15)  # 1/f power
    assert band_share(generate_noise("engine", 10, seed=1), 0, 1000) > 0.8  # rumble
    assert band_share(generate_noise("room", 10, seed=1), 3000, 8000) < 0.05
    horn = generate_noise("horn", 20, seed=2)
    assert band_share(horn, 350, 1200) > 0.8


def test_babble_from_clips_uses_the_clips():
    clip = (np.random.default_rng(1).standard_normal(SR) * 0.1).astype(np.float32)
    b = babble_from_clips([clip], SR * 6, np.random.default_rng(0), talkers=3)
    assert len(b) == SR * 6 and rms(b) == pytest.approx(1.0, rel=0.02)
    with pytest.raises(ValueError):
        babble_from_clips([], 100, np.random.default_rng(0))
    assert not np.array_equal(generate_noise("babble", 5, seed=1, babble_clips=[clip]), generate_noise("babble", 5, seed=1))


# ------------------------------------------------------------------ SNR mixing
@pytest.mark.parametrize("snr", [35.0, 10.0, 5.0, 0.0])
@pytest.mark.parametrize("kind", ["mandi", "tv", "room"])
def test_mix_hits_the_requested_snr(snr, kind):
    speech = speechlike(level=0.08)
    noise = generate_noise(kind, 10.0, seed=5)
    m = mix_at_snr(speech, noise, snr)
    assert m.realised_snr_db == pytest.approx(snr, abs=0.05)
    assert m.peak_scale == 1.0 and np.max(np.abs(m.mixed)) <= 0.98
    gain_applied = m.noise_gain
    check = dbfs(active_rms(speech)) - dbfs(gain_applied * rms(np.tile(noise, 2)[: len(speech)]))
    assert check == pytest.approx(snr, abs=0.05)


def test_mix_never_clips_and_reports_the_scaling():
    speech = speechlike(level=0.6)
    m = mix_at_snr(speech, generate_noise("mandi", 10, seed=1), 0.0)
    assert np.max(np.abs(m.mixed)) <= 0.98 + 1e-6 and m.peak_scale < 1.0
    assert m.realised_snr_db == pytest.approx(0.0, abs=0.05)  # realised SNR is reported before the peak scaling


def test_louder_noise_means_lower_snr_and_more_energy():
    speech = speechlike(level=0.05)
    noise = generate_noise("mandi", 10, seed=2)
    quiet, loud = mix_at_snr(speech, noise, 20), mix_at_snr(speech, noise, 0)
    assert rms(loud.mixed) > rms(quiet.mixed) and loud.noise_gain > quiet.noise_gain


def test_realised_snr_function():
    speech = speechlike(level=0.1)
    assert realised_snr_db(speech, np.full(len(speech), 0.01, dtype=np.float32)) == pytest.approx(20.0, abs=0.2)


# ------------------------------------------------------------------ noise stream
def test_seamless_loop_has_no_click():
    n = generate_noise("engine", 6, seed=1)
    loop = seamless_loop(n)
    seam = np.concatenate([loop[-500:], loop[:500]])
    steps = np.abs(np.diff(seam))
    assert steps.max() < 6 * np.abs(np.diff(loop)).std() + 1e-6


def test_noise_stream_reads_continuously_and_wraps():
    n = generate_noise("room", 2, seed=1)
    stream = NoiseStream(n, gain=0.01, seed=0)
    a = np.concatenate([stream.read(480) for _ in range(300)])  # 9 s from a 2 s buffer
    assert len(a) == 144000 and np.isfinite(a).all()
    assert rms(a) == pytest.approx(0.01, rel=0.1)


def test_for_condition_sets_gain_from_the_reference_speech():
    ref = speechlike(level=0.08)
    for cond, (_, snr) in NOISE_SPECS.items():
        stream, target = NoiseStream.for_condition(cond, ref, seconds=10, seed=2)
        assert target == snr
        got = dbfs(active_rms(ref)) - dbfs(rms(np.concatenate([stream.read(160) for _ in range(900)])))
        assert got == pytest.approx(snr, abs=1.0)
