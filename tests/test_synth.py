import base64
import io
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval.audio import SR, active_rms, dbfs, to_pcm16  # noqa: E402
from eval.scenarios import generate, utterance_specs  # noqa: E402
from eval.synth import NOMINAL_DBFS, Synthesizer, fake_speech, trim_and_level, write_audition_pack  # noqa: E402


class ApiError(Exception):
    def __init__(self, code, msg=""):
        super().__init__(f"{code} {msg}")
        self.code = code


def wav_b64(seconds=1.0, sr=24000, level=0.2, lead=0.5):
    n = int(seconds * sr)
    x = np.concatenate([np.zeros(int(lead * sr)), level * np.sin(2 * np.pi * 300 * np.arange(n) / sr), np.zeros(int(lead * sr))])
    buf = io.BytesIO()
    sf.write(buf, x.astype(np.float32), sr, format="WAV")
    return base64.b64encode(buf.getvalue()).decode()


class FakeInteractions:
    def __init__(self, behaviours):
        self.behaviours, self.calls, self.lock = list(behaviours), [], threading.Lock()

    def create(self, **kw):
        with self.lock:
            self.calls.append(kw)
            b = self.behaviours.pop(0) if len(self.behaviours) > 1 else self.behaviours[0]
        if isinstance(b, Exception):
            raise b
        return b


def client(*behaviours):
    return SimpleNamespace(interactions=FakeInteractions(behaviours))


def ok_response(**kw):
    return SimpleNamespace(output_audio=SimpleNamespace(data=wav_b64(**kw), mime_type="audio/wav", sample_rate=24000))


def test_trim_and_level():
    x = np.concatenate([np.zeros(SR), 0.3 * np.sin(2 * np.pi * 300 * np.arange(SR) / SR), np.zeros(SR)]).astype(np.float32)
    y = trim_and_level(x)
    assert 1.2 < len(y) / SR < 1.5  # 1 s of tone plus about 0.15 s pads
    assert dbfs(active_rms(y)) == pytest.approx(NOMINAL_DBFS, abs=0.3)
    assert len(trim_and_level(np.zeros(1000, dtype=np.float32))) == 1000


def test_gemini_path_decodes_resamples_trims_and_caches(tmp_path):
    c = client(ok_response())
    s = Synthesizer(tmp_path, client=c, backoff_s=0)
    a = s.clip("namaste", "Kore", "hi-IN")
    assert not a.synthetic_fallback and 1.1 < a.seconds < 1.6
    assert dbfs(active_rms(a.audio)) == pytest.approx(NOMINAL_DBFS, abs=0.3)
    sent = c.interactions.calls[0]
    assert sent["model"] == "gemini-3.8-flash-tts" and sent["response_format"] == {"type": "audio"}
    assert sent["generation_config"]["speech_config"] == [{"voice": "Kore", "language": "hi-IN"}]
    b = s.clip("namaste", "Kore", "hi-IN")  # second request is served from disk
    assert len(c.interactions.calls) == 1 and s.cache_hits == 1 and np.allclose(a.audio, b.audio, atol=1e-3)
    s.clip("namaste", "Puck", "hi-IN")  # a different voice is a different clip
    assert len(c.interactions.calls) == 2


def test_falls_back_through_request_shapes_and_remembers_the_working_one(tmp_path):
    c = client(ApiError(400, "bad input"), ApiError(400, "bad config"), ok_response())
    s = Synthesizer(tmp_path, client=c, backoff_s=0)
    s.clip("one", "Kore", "pa-IN")
    assert len(c.interactions.calls) == 3 and s._variant == 2
    s.clip("two", "Kore", "pa-IN")
    shapes = [kw["generation_config"]["speech_config"] for kw in c.interactions.calls]
    assert shapes[-1] == shapes[2]  # reused the working shape without probing again
    assert len(c.interactions.calls) == 4


def test_retries_rate_limits_then_gives_up(tmp_path):
    c = client(ApiError(429), ApiError(503), ok_response())
    s = Synthesizer(tmp_path, client=c, backoff_s=0, retries=3)
    assert s.clip("x", "Kore", "hi-IN").seconds > 1
    assert len(c.interactions.calls) == 3
    bad = Synthesizer(tmp_path / "b", client=client(ApiError(429)), backoff_s=0, retries=1)
    with pytest.raises(ApiError):
        bad.clip("x", "Kore", "hi-IN")
    assert len(bad._client.interactions.calls) == 2


def test_a_non_retryable_error_is_raised_not_swallowed(tmp_path):
    s = Synthesizer(tmp_path, client=client(ApiError(403, "no access")), backoff_s=0)
    with pytest.raises(ApiError):
        s.clip("x", "Kore", "hi-IN")


def test_every_shape_rejected_gives_a_clear_error(tmp_path):
    s = Synthesizer(tmp_path, client=client(ApiError(400, "nope")), backoff_s=0)
    with pytest.raises(RuntimeError, match="rejected every request shape"):
        s.clip("x", "Kore", "hi-IN")


def test_raw_pcm_and_empty_responses(tmp_path):
    pcm = to_pcm16(0.2 * np.sin(2 * np.pi * 300 * np.arange(24000) / 24000))
    raw = SimpleNamespace(output_audio=SimpleNamespace(data=base64.b64encode(pcm).decode(), mime_type="audio/l16;rate=24000", sample_rate=24000))
    assert Synthesizer(tmp_path, client=client(raw)).clip("x", "Kore", "hi-IN").seconds > 0.9
    empty = SimpleNamespace(output_audio=SimpleNamespace(data="", mime_type="audio/wav", sample_rate=24000))
    with pytest.raises(ValueError):
        Synthesizer(tmp_path / "e", client=client(empty)).clip("y", "Kore", "hi-IN")
    with pytest.raises(ValueError):
        Synthesizer(tmp_path / "n", client=client(SimpleNamespace(output_audio=None))).clip("z", "Kore", "hi-IN")


def test_style_is_part_of_the_prompt_and_the_cache_key(tmp_path):
    c = client(ok_response())
    s = Synthesizer(tmp_path, client=c, style="Speak quickly like a busy market worker")
    s.clip("hello", "Kore", "hi-IN")
    assert c.interactions.calls[0]["input"] == "Speak quickly like a busy market worker: hello"
    plain = Synthesizer(tmp_path, client=client(ok_response()))
    assert plain._key("hello", "Kore", "hi-IN") != s._key("hello", "Kore", "hi-IN")


def test_no_client_and_no_key_is_an_error_not_a_silent_fake(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="offline"):
        Synthesizer(tmp_path)


def test_offline_clips_are_deterministic_marked_and_stored_separately(tmp_path):
    s = Synthesizer(tmp_path, offline=True)
    a, b = s.clip("namaste ji", "Kore", "hi-IN"), s.clip("namaste ji", "Kore", "hi-IN")
    assert a.synthetic_fallback and s.is_fake and np.allclose(a.audio, b.audio, atol=1e-3)
    assert dbfs(active_rms(a.audio)) == pytest.approx(NOMINAL_DBFS, abs=0.5)
    assert np.array_equal(fake_speech("abc", "v", "hi-IN"), fake_speech("abc", "v", "hi-IN"))
    assert not np.array_equal(fake_speech("abc", "v", "hi-IN"), fake_speech("abd", "v", "hi-IN"))
    assert (tmp_path / "offline").exists() and not list((tmp_path / "tts").glob("*.wav"))
    longer = s.clip("x" * 80, "Kore", "hi-IN")
    assert longer.seconds > s.clip("hi", "Kore", "hi-IN").seconds


def test_prepare_scenario_and_dedupe_across_scenarios(tmp_path):
    s = Synthesizer(tmp_path, offline=True)
    scs = generate(12, seed=2, split="dev")
    clips = s.prepare_many(scs, workers=4)
    assert set(clips) == {sc.scenario_id for sc in scs}
    assert set(clips[scs[0].scenario_id]) == set(utterance_specs(scs[0]))
    first_unique = len(list((tmp_path / "offline").glob("*.wav")))
    assert first_unique < 12 * 7  # shared phrases ("haan ji ...") are made once
    s.prepare_many(scs)
    assert len(list((tmp_path / "offline").glob("*.wav"))) == first_unique


def test_audition_pack(tmp_path):
    s = Synthesizer(tmp_path / "c", offline=True)
    idx = write_audition_pack(generate(6, seed=1, split="dev"), s, tmp_path / "pack", limit=4)
    text = idx.read_text(encoding="utf-8")
    assert text.count(".wav |") == 4 and "intended" in text and len(list((tmp_path / "pack").glob("*.wav"))) == 4


def test_audition_cli(tmp_path, capsys):
    from eval.synth import main as synth_main
    assert synth_main(["audition", "--n", "3", "--offline", "--cache", str(tmp_path / "c"), "--out", str(tmp_path / "a")]) == 0
    assert (tmp_path / "a" / "index.md").exists() and len(list((tmp_path / "a").glob("*.wav"))) == 3
