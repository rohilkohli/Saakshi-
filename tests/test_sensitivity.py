from contextlib import asynccontextmanager

import numpy as np
import pytest

from eval.sensitivity import main, run_trial, summarize
from saakshi.fake_live import FakeLiveSession
from eval.runner import ConfigLevelError


def test_summarize_counts_dropped_replies_and_noise_invented_turns():
    rows = [
        {"setting": "low", "snr": 5, "speech": True, "turns": 0, "latency_s": None},
        {"setting": "low", "snr": 5, "speech": True, "turns": 1, "latency_s": 0.4},
        {"setting": "low", "snr": 5, "speech": False, "turns": 1, "latency_s": 0.3},
    ]

    row = next(r for r in summarize(rows) if r["setting"] == "low" and r["snr"] == 5)
    assert row == {
        "setting": "low",
        "snr": 5,
        "speech_trials": 2,
        "dropped_replies": 1,
        "noise_controls": 1,
        "invented_turns": 1,
        "median_reply_s": 0.4,
        "timed_replies": 1,
    }


def test_fake_model_completes_run_and_reports_both_counters(tmp_path):
    out = tmp_path / "sensitivity.md"
    assert main([
        "--clips", "1", "--snr", "5", "--settings", "low", "high", "unset",
        "--out", str(out), "--cache", str(tmp_path / "cache"), "--fake-model",
    ]) == 0

    report = out.read_text(encoding="utf-8")
    assert "screening check, not a product-quality estimate" in report
    assert "no completed agent turn within 8.0s of clip end" in report
    assert "offline stand-in" in report and "scripted fake model (plumbing only)" in report
    assert "| low | 5 dB | 1 | 1 | 1 | 0 | n/a |" in report
    assert "| high | 5 dB | 1 | 0 | 1 | 1 | 0.250s (n=1) |" in report
    assert "PASS" not in report and "INCONCLUSIVE" not in report


def test_fake_model_cost_cap_stops_starting_trials(tmp_path):
    out = tmp_path / "capped.md"
    assert main([
        "--clips", "2", "--snr", "5", "--settings", "low",
        "--out", str(out), "--cache", str(tmp_path / "cache"), "--fake-model",
        "--max-usd", "0.000000000001",
    ]) == 0

    report = out.read_text(encoding="utf-8")
    assert "Trials not started because the cost cap was reached: 3." in report


@pytest.mark.asyncio
async def test_refuses_a_reduced_config_level():
    @asynccontextmanager
    async def rejected_level_zero():
        raise RuntimeError("level zero unsupported")
        yield  # pragma: no cover

    @asynccontextmanager
    async def reduced_session():
        yield FakeLiveSession()

    def factory(level, _handle):
        return rejected_level_zero() if level == 0 else reduced_session()

    with pytest.raises(ConfigLevelError, match="requires level 0"):
        await run_trial(
            np.ones(4800, dtype=np.float32) * 0.1,
            np.ones(16000, dtype=np.float32),
            snr=5, setting="low", speech=True, seed=1, fake_model=True,
            phrase="हाँ", session_factory=factory)
