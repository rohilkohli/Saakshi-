import asyncio
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import eval.runner as R  # noqa: E402
from eval.analyze import analyze, load_runs  # noqa: E402
from eval.audio import SR, dbfs  # noqa: E402
from eval.runner import (AudioPlayer, NoiseBank, Runner, RunnerConfig, VirtualTime, fake_mishear, mismatched_fields,  # noqa: E402
                         next_utterance, plan_text, run_batch)
from eval.scenarios import generate  # noqa: E402
from eval.synth import Synthesizer  # noqa: E402
from saakshi.engine import SaleEngine  # noqa: E402
from saakshi.models import SaleState  # noqa: E402




@pytest.fixture(scope="module")
def synth(tmp_path_factory):
    return Synthesizer(tmp_path_factory.mktemp("tts"), offline=True)


def scenario(**over):
    s = next(x for x in generate(60, seed=4, split="dev") if x.violation == "none" and not x.self_correct and x.noise == "quiet")
    for k, v in over.items():
        setattr(s, k, v)
    return s


def cfg(**kw):
    base = dict(virtual_time=True, fake_model=True, fake_error_scale=0.0, reaction_s=0.8)
    base.update(kw)
    return RunnerConfig(**base)


async def one(synth, sc, protocol="closed_loop", noise=False, **kw):
    clips = synth.prepare(sc)
    bank = NoiseBank(seconds=20, variants=2) if noise else None
    return await Runner(cfg(**kw)).run_scenario(sc, protocol, clips, bank, synthetic=synth.is_fake)


@pytest.mark.asyncio
async def test_closed_loop_happy_path(synth):
    sc = scenario()
    run = await one(synth, sc)
    assert run.error is None and run.final_state == "committed" and run.numeric_correct
    assert run.first_pass_correct is True and run.corrections == 0 and run.synthetic_fallback
    assert run.confirmation_time_s is not None and 1.0 < run.confirmation_time_s < 30
    assert run.turn_latencies_s and all(1.2 < t < 2.5 for t in run.turn_latencies_s)  # the stand-in answers after 1.3 s
    assert run.readback_number_fidelity == 1.0 and run.meta["audit_ok"] and run.n_tool_calls == 3
    assert run.meta["statuses"][0] == "propose_receipt:ok"
    assert run.cost_usd_low > 0 and run.cost_usd_high >= run.cost_usd_low and run.session_s > 10
    json.dumps(run.to_dict())


@pytest.mark.asyncio
async def test_a_plausible_misheard_rate_is_caught_by_the_seller_in_closed_loop_only(synth, monkeypatch):
    sc = scenario()
    monkeypatch.setattr(R, "fake_mishear", lambda s, k: {"rate_per_quintal": sc.rate + 50})
    closed = await one(synth, sc, "closed_loop")
    assert closed.final_state == "committed" and closed.numeric_correct and closed.first_pass_correct is False
    assert closed.corrections == 1 and closed.rejections == 0 and closed.total_confirmation_time_s > closed.confirmation_time_s
    openl = await one(synth, sc, "open_loop")
    assert openl.final_state == "committed" and not openl.numeric_correct and openl.is_error  # the baseline commits the mistake
    assert openl.recorded["rate_per_quintal"] == str(sc.rate + 50) and openl.confirmation_time_s is None


@pytest.mark.asyncio
async def test_an_implausible_misheard_rate_is_re_asked_in_both_protocols(synth, monkeypatch):
    sc = scenario()
    monkeypatch.setattr(R, "fake_mishear", lambda s, k: {"rate_per_quintal": sc.rate // 10})  # a dropped digit
    for proto in ("closed_loop", "open_loop"):
        run = await one(synth, sc, proto)
        assert run.numeric_correct and run.first_pass_correct is False, proto
        assert run.readback_number_fidelity is None  # no read-back was issued for the first, implausible version


@pytest.mark.asyncio
async def test_a_seller_who_misses_the_error_lets_it_through(synth, monkeypatch):
    sc = scenario()
    monkeypatch.setattr(R, "fake_mishear", lambda s, k: {"moisture_pct": sc.moisture + 1})
    run = await one(synth, sc, "closed_loop", seller_miss_rate=1.0)
    assert run.final_state == "committed" and run.is_error and run.seller_miss_rate == 1.0
    careful = await one(synth, sc, "closed_loop", seller_miss_rate=0.0)
    assert careful.numeric_correct


@pytest.mark.asyncio
async def test_flagged_sale_is_escalated_and_can_be_auto_approved(synth):
    sc = next(x for x in generate(120, seed=8, split="dev") if x.violation == "below_rate" and not x.self_correct)
    held = await one(synth, sc)
    assert held.final_state == "pending_approval" and held.approval_requested and held.numeric_correct and held.has_record
    approved = await one(synth, sc, auto_approve=True)
    assert approved.final_state == "committed" and approved.approval_requested


@pytest.mark.asyncio
async def test_scale_mismatch_scenarios_are_escalated(synth):
    sc = next(x for x in generate(120, seed=8, split="dev") if x.violation == "scale" and not x.self_correct)
    run = await one(synth, sc)
    assert run.final_state == "pending_approval" and run.approval_requested


@pytest.mark.asyncio
async def test_extra_turn_control_adds_an_exchange_without_changing_the_record(synth):
    sc = scenario()
    base = await one(synth, sc, "open_loop")
    ctrl = await one(synth, sc, "open_loop_extra_turn")
    assert ctrl.recorded == base.recorded and ctrl.final_state == "committed"
    assert len(ctrl.turn_latencies_s) == len(base.turn_latencies_s) + 1 and ctrl.session_s > base.session_s


@pytest.mark.asyncio
async def test_noise_is_mixed_at_the_scenario_snr(synth):
    for noise, want in (("mandi_5db", 5.0), ("mandi_10db", 10.0), ("tv_5db", 5.0), ("quiet", 35.0)):
        sc = scenario(noise=noise)
        run = await one(synth, sc, noise=True)
        assert run.realised_snr_db == pytest.approx(want, abs=1.5), noise  # short window of 1/f noise: a little slack
        assert run.meta["snr_target_db"] == want and run.numeric_correct


@pytest.mark.asyncio
async def test_the_player_streams_30ms_chunks_continuously_including_noise_only_gaps(synth):
    sent = []

    class Sess:
        def mark_user_speech_end(self, ts): sent.append(("end", ts))
        async def send_audio(self, pcm): sent.append(("pcm", len(pcm)))

    t = VirtualTime()
    done = asyncio.Event()
    clip = np.full(SR, 0.05, dtype=np.float32)  # exactly 1 s

    async def main():
        p = AudioPlayer(Sess(), None, t, cfg())
        p.clock_sleep = t.sleep
        p.start()
        await t.sleep(0.5)
        end = await p.speak(clip, "x")
        await t.sleep(0.5)
        await p.stop()
        done.set()
        return end

    task = asyncio.create_task(main())
    await t.drive(done, 30)
    pcm = [n for kind, n in sent if kind == "pcm"]
    assert set(pcm) == {960} and 65 <= len(pcm) <= 70  # 2 s of 30 ms chunks (66.7)
    assert sum(1 for k, _ in sent if k == "end") == 1
    assert await task == pytest.approx(t.t - 0.5, abs=0.1)


@pytest.mark.asyncio
async def test_a_session_that_cannot_connect_becomes_an_error_run(synth):
    sc = scenario()
    clips = synth.prepare(sc)

    class Boom(Exception):
        code = 400

    def factory(level, handle):
        raise Boom("rejected")

    runner = Runner(RunnerConfig(virtual_time=True, fake_model=False))
    run = await runner.run_scenario(sc, "closed_loop", clips, None, session_factory=factory)
    assert run.error and "could not open" in run.error and run.final_state == "no_sale" and not run.has_record


async def _wait_for_model(events_every_s, events_for_s, *, timeout=25.0, cap=120.0, finish=True):
    """Drive Runner._await_model on a virtual clock while a feeder pretends to be a Live session that streams for a while."""
    t = VirtualTime()
    lg = R.EventLog()
    runner = Runner(RunnerConfig(virtual_time=True))
    done = asyncio.Event()
    out = {}

    async def feeder():
        t0 = t()
        while events_every_s and t() - t0 < events_for_s:
            await t.sleep(events_every_s)
            lg.last_event_ts = t()
            lg.audio_since_user += 1
            lg.play_end = t()
        if finish:
            lg.idle_turn_seq += 1
            lg.last_idle_ts = t()

    async def waiter():
        out["ok"] = await runner._await_model(lg, t, 0, timeout, cap)
        out["waited"] = t() - t0
        done.set()

    t0 = t()
    tasks = [asyncio.create_task(feeder()), asyncio.create_task(waiter())]
    await t.drive(done, 600)
    for task in tasks:  # the clock stops with the drive, so a feeder that is still sleeping would wait for ever
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    return out


@pytest.mark.asyncio
async def test_a_long_read_back_that_keeps_streaming_is_not_a_stall():
    # The first dev run cut off flagged Punjabi sales whose read-back lasted more than 25 s. Audio that keeps arriving is activity.
    out = await _wait_for_model(0.5, 40.0)
    assert out["ok"] is True and out["waited"] >= 40.0


@pytest.mark.asyncio
async def test_a_silent_session_is_still_a_stall_after_the_timeout():
    out = await _wait_for_model(0, 0, finish=False)
    assert out["ok"] is False and 25.0 <= out["waited"] < 27.0


@pytest.mark.asyncio
async def test_a_model_that_never_stops_talking_is_stopped_by_the_cap():
    out = await _wait_for_model(0.5, 1000.0, cap=60.0, finish=False)
    assert out["ok"] is False and 60.0 <= out["waited"] < 62.0


@pytest.mark.asyncio
async def test_virtual_time_detects_a_deadlock():
    t = VirtualTime()
    never = asyncio.Event()
    waiter = asyncio.create_task(asyncio.sleep(3600))
    with pytest.raises(RuntimeError, match="deadlock"):
        await t.drive(never, 10)
    waiter.cancel()


@pytest.mark.asyncio
async def test_batch_is_paired_resumable_and_respects_the_cost_cap(tmp_path, synth):
    scs = generate(4, seed=12, split="dev")
    out = tmp_path / "r.jsonl"
    c = cfg()
    first = await run_batch(scs, ["closed_loop", "open_loop"], synth=synth, cfg=c, out_path=out, max_usd=0.0001, progress=lambda m: None)
    assert first["done"] == 1 and first["skipped_for_cap"] == 7  # the cap stops new runs after the first one finishes
    again = await run_batch(scs, ["closed_loop", "open_loop"], synth=synth, cfg=c, out_path=out, max_usd=50, progress=lambda m: None)
    assert again["skipped_already_done"] == 1 and again["done"] == 7
    runs = load_runs(out)
    assert len(runs) == 8 and {(r.scenario_id, r.protocol) for r in runs} == {(s.scenario_id, p) for s in scs for p in ("closed_loop", "open_loop")}
    rep = analyze(runs)
    assert rep["n_runs"] == 8 and rep["synthetic_fallback"] is True
    third = await run_batch(scs, ["closed_loop", "open_loop"], synth=synth, cfg=c, out_path=out, max_usd=50, progress=lambda m: None)
    assert third["jobs"] == 0


@pytest.mark.asyncio
async def test_concurrent_runs_do_not_interfere(tmp_path, synth):
    scs = generate(6, seed=3, split="dev")
    out = tmp_path / "c.jsonl"
    summary = await run_batch(scs, ["closed_loop"], synth=synth, cfg=cfg(), out_path=out, concurrency=3, max_usd=50, progress=lambda m: None)
    runs = load_runs(out)
    assert summary["done"] == 6 and len(runs) == 6 and all(r.error is None for r in runs)
    assert all(r.final_state in ("committed", "pending_approval") for r in runs)


@pytest.mark.asyncio
async def test_audio_can_be_saved_for_listening(tmp_path, synth):
    sc = scenario()
    await one(synth, sc, noise=True, save_audio_dir=str(tmp_path))
    files = sorted(p.name for p in tmp_path.glob("*.wav"))
    assert files == [f"{sc.scenario_id}_closed_loop_in.wav", f"{sc.scenario_id}_closed_loop_out.wav"]
    x, sr = sf.read(tmp_path / files[0])
    assert sr == SR and len(x) > 10 * SR and np.isfinite(x).all()


def test_fake_mishear_is_deterministic_and_paired_across_protocols():
    sc = scenario(noise="tv_5db")
    assert fake_mishear(sc, 3.0) == fake_mishear(sc, 3.0)
    assert fake_mishear(sc, 0.0) == {}
    lots = [fake_mishear(s, 1.0) for s in generate(300, seed=2, split="dev") if s.noise == "tv_5db"]
    assert 0.2 < sum(bool(x) for x in lots) / len(lots) < 0.6  # about 1 - (1 - 0.13)^3


def test_next_utterance_logic():
    import random
    c = RunnerConfig()
    e = SaleEngine()
    rng = random.Random(1)
    truth = {"total_kg": 5240, "moisture_pct": 11, "rate_per_quintal": 2585}
    st = {"retries": 0, "rounds": 0, "extra_done": False}
    assert next_utterance("closed_loop", None, truth, rng, c, st) == "statement" and st["retries"] == 1
    sale = e.propose(seller_name="A", quintals=52, extra_kg=40, moisture_pct=11, rate_per_quintal=2635).sale
    assert mismatched_fields(sale, truth) == ["correct_rate"]
    assert next_utterance("closed_loop", sale, truth, rng, c, st) == "correct_rate" and st["rounds"] == 1
    e.correct(rate_per_quintal=2585)
    sale = e.status().sale
    assert next_utterance("closed_loop", sale, truth, rng, c, st) == "seller_yes"
    e.record_confirmation(party="seller", version=2)
    assert next_utterance("closed_loop", e.status().sale, truth, rng, c, st) == "operator_yes"
    e.record_confirmation(party="operator", version=2)
    assert next_utterance("closed_loop", e.status().sale, truth, rng, c, st) is None
    assert next_utterance("open_loop", e.status().sale, truth, rng, c, st) is None


def test_plan_text_has_a_range_and_a_warning():
    t = plan_text(180, ["closed_loop", "open_loop", "open_loop_extra_turn"])
    assert "540 runs" in t and "USD" in t and "Run 3 scenarios first" in t and "budget up to 4x" in t


def test_cli_refuses_to_run_without_a_key_and_plan_calls_nothing(monkeypatch, tmp_path, capsys):
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    assert R.main(["plan", "--n", "10"]) == 0 and "10 scenarios" in capsys.readouterr().out
    assert R.main(["run", "--n", "2", "--out", str(tmp_path / "o.jsonl"), "--cache", str(tmp_path / "c")]) == 2
    assert "--fake-model" in capsys.readouterr().err


def test_the_cli_writes_a_manifest_and_marks_plumbing_runs(monkeypatch, tmp_path):
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    out = tmp_path / "r.jsonl"
    rc = R.main(["run", "--n", "3", "--split", "dev", "--protocols", "closed_loop", "--out", str(out), "--cache", str(tmp_path / "c"),
                 "--fake-model", "--virtual-time", "--noise-weights", "quiet=1,mandi_5db=3"])
    assert rc == 0
    m = json.loads((tmp_path / "r.jsonl.manifest.json").read_text())
    assert m["plumbing_only"] is True and m["tts"]["offline_stand_in"] is True and len(m["system_instruction_sha256"]["closed_loop"]) == 64
    assert m["live_settings"]["model"] == "gemini-3.8-live" and m["summary"]["done"] == 3 and m["args"]["n"] == 3
    assert m["tts"]["backend"] == "offline" and m["args"]["tts_backend"] == "auto"
    assert set(m["tts"]["clips_by_source"]) <= {"offline", "unrecorded"} and sum(m["tts"]["clips_by_source"].values()) > 0
    runs = load_runs(out)
    assert {r.noise for r in runs} <= {"quiet", "mandi_5db"} and all(r.synthetic_fallback for r in runs)


def test_live_set_overrides_are_checked_recorded_and_refused_for_the_test_split(monkeypatch, tmp_path):
    assert R.parse_live_overrides(["end_sensitivity=HIGH", "silence_duration_ms=400"]) == {"end_sensitivity": "HIGH", "silence_duration_ms": 400}
    for bad in ("nothing", "voice=Puck", "end_sensitivity=MEDIUM", "silence_duration_ms=abc", "silence_duration_ms=-5", "silence_duration_ms=99999"):
        with pytest.raises(SystemExit):
            R.parse_live_overrides([bad])
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    out = tmp_path / "d.jsonl"
    rc = R.main(["run", "--n", "2", "--split", "dev", "--protocols", "closed_loop", "--out", str(out), "--cache", str(tmp_path / "c"),
                 "--fake-model", "--virtual-time", "--live-set", "end_sensitivity=HIGH", "--live-set", "silence_duration_ms=400"])
    assert rc == 0
    live = json.loads((tmp_path / "d.jsonl.manifest.json").read_text())["live_settings"]
    assert live["end_sensitivity"] == "HIGH" and live["silence_duration_ms"] == 400 and live["start_sensitivity"] == "LOW"
    with pytest.raises(SystemExit, match="dev split"):
        R.main(["run", "--n", "2", "--split", "test", "--protocols", "closed_loop", "--out", str(tmp_path / "t.jsonl"), "--cache", str(tmp_path / "c"),
                "--fake-model", "--virtual-time", "--live-set", "end_sensitivity=HIGH"])
    assert not (tmp_path / "t.jsonl").exists()


def test_unknown_noise_weights_are_rejected(capsys):
    with pytest.raises(SystemExit, match="unknown noise condition"):
        R.main(["plan", "--noise-weights", "storm=1"])


@pytest.mark.asyncio
async def test_a_reduced_live_config_fails_the_run_instead_of_quietly_measuring_something_else(synth):
    run = await one(synth, scenario(), max_config_level=-1)  # the stand-in connects at level 0, which is above -1
    assert run.final_state == "no_sale" and run.error.startswith("ConfigLevelError") and "reduced config level 0" in run.error
    ok = await one(synth, scenario(), max_config_level=0)  # the default for the test split: level 0 passes
    assert ok.error is None and ok.final_state == "committed"


@pytest.mark.asyncio
async def test_each_run_records_who_spoke_so_the_analysis_can_cluster_by_speaker(synth):
    sc = scenario()
    run = await one(synth, sc)
    assert run.operator_voice == sc.operator_voice and run.seller_voice == sc.seller_voice and run.operator_voice


def test_a_second_batch_can_have_its_own_id_prefix_so_files_can_be_pooled(monkeypatch, tmp_path):
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    ids = {}
    for prefix, seed in (("S", "1"), ("B", "2")):
        out = tmp_path / f"{prefix}.jsonl"
        assert R.main(["run", "--n", "2", "--split", "test", "--seed", seed, "--id-prefix", prefix, "--protocols", "closed_loop", "--out", str(out),
                       "--cache", str(tmp_path / "c"), "--fake-model", "--virtual-time"]) == 0
        ids[prefix] = {r.scenario_id for r in load_runs(out)}
    assert ids["S"] == {"ST0001", "ST0002"} and ids["B"] == {"BT0001", "BT0002"} and not ids["S"] & ids["B"]
