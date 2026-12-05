"""Post-test v2 runner behaviour: tap after repeated failed yes answers, speak again after an agent that says nothing, and the check
that no confirmation was recorded for a party who had not said yes."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import eval.runner as R  # noqa: E402
from eval.runner import EventLog, NoiseBank, Runner, RunnerConfig, parse_live_overrides, unwarranted_voice_confirmations  # noqa: E402
from eval.scenarios import generate  # noqa: E402
from eval.synth import Synthesizer  # noqa: E402
from saakshi.engine import SaleEngine  # noqa: E402
from saakshi.fake_live import OracleModelSession  # noqa: E402

GOOD = dict(seller_name="Gurmeet Singh", crop="wheat", quintals=52, extra_kg=40, moisture_pct=11, rate_per_quintal=2585)


@pytest.fixture(scope="module")
def synth(tmp_path_factory):
    return Synthesizer(tmp_path_factory.mktemp("tts2"), offline=True)


def scenario():
    return next(x for x in generate(60, seed=4, split="dev") if x.violation == "none" and not x.self_correct and x.noise == "quiet")


def cfg(**kw):
    base = dict(virtual_time=True, fake_model=True, fake_error_scale=0.0, reaction_s=0.8)
    base.update(kw)
    return RunnerConfig(**base)


class DeafOracle(OracleModelSession):
    """Ignores the first `deaf_yes` yes answers from `party` and the first `deaf_statements` statements: it says nothing at all."""
    deaf_yes = {"seller": 0, "operator": 0}
    deaf_statements = 0
    quiet_on_deaf = True

    async def _react(self, label):
        if label == "statement" and self.deaf_statements > 0:
            self.deaf_statements -= 1
            return
        if label in ("seller_yes", "operator_yes"):
            party = label.split("_")[0]
            if self.deaf_yes[party] > 0:
                self.deaf_yes[party] -= 1
                if not self.quiet_on_deaf:
                    self._say("Kya? Dobara bataiye.", 1.0)
                return
        await super()._react(label)


def deaf(monkeypatch, *, seller=0, operator=0, statements=0, quiet=False):
    class Oracle(DeafOracle):
        pass

    Oracle.deaf_yes = {"seller": seller, "operator": operator}
    Oracle.deaf_statements = statements
    Oracle.quiet_on_deaf = quiet
    monkeypatch.setattr(R, "OracleModelSession", Oracle)


async def run(synth, **kw):
    sc = scenario()
    return await Runner(cfg(**kw)).run_scenario(sc, "closed_loop", synth.prepare(sc), None, synthetic=True)


@pytest.mark.asyncio
async def test_after_two_unrecorded_yes_answers_the_person_taps_and_the_sale_is_recorded(synth, monkeypatch):
    deaf(monkeypatch, seller=5)  # the seller's yes is never recorded, however often it is said
    r = await run(synth, tap_after_tries=2, max_session_s=200)
    assert r.error is None and r.final_state == "committed" and r.numeric_correct
    taps = r.meta["taps"]
    assert [t["party"] for t in taps] == ["seller"] and taps[0]["voice_tries"] == 2 and taps[0]["result"] == "ok"
    assert r.meta["confirm_methods"] == {"seller": "tap", "operator": "voice"}
    spoken = [lab for _, lab in r.meta["spoken"]]
    assert spoken.count("seller_yes") == 2 and spoken.count("operator_yes") == 1
    assert r.meta["unwarranted_voice_confirmations"] == [] and r.meta["audit_ok"]


@pytest.mark.asyncio
async def test_without_the_tap_option_the_person_keeps_saying_yes_and_the_sale_never_completes(synth, monkeypatch):
    deaf(monkeypatch, seller=99, quiet=False)
    r = await run(synth, tap_after_tries=0, max_session_s=90)
    assert r.final_state == "awaiting_confirmation" and r.meta["taps"] == []
    assert [lab for _, lab in r.meta["spoken"]].count("seller_yes") >= 3


@pytest.mark.asyncio
async def test_a_yes_that_is_recorded_in_time_needs_no_tap(synth, monkeypatch):
    deaf(monkeypatch, seller=1, quiet=False)  # heard on the second try
    r = await run(synth, tap_after_tries=2)
    assert r.final_state == "committed" and r.meta["taps"] == [] and r.meta["confirm_methods"] == {"seller": "voice", "operator": "voice"}


@pytest.mark.asyncio
async def test_an_agent_that_says_nothing_ends_the_run_in_v1_and_is_asked_again_in_v2(synth, monkeypatch):
    deaf(monkeypatch, statements=1)
    r1 = await run(synth, resume_after_stall=False)
    assert r1.final_state == "no_sale" and r1.meta["stalls"] == 1
    deaf(monkeypatch, statements=1)
    r2 = await run(synth, resume_after_stall=True)
    assert r2.final_state == "committed" and r2.meta["stalls"] == 1
    assert [lab for _, lab in r2.meta["spoken"]].count("statement") == 2


def test_a_confirmation_without_a_matching_yes_is_reported():
    eng = SaleEngine(clock=lambda: 100.0, protocol="closed_loop", operator_id="operator@centre")
    from saakshi.tools import ToolDispatcher
    d = ToolDispatcher(eng)
    d.call("propose_receipt", dict(GOOD), call_id="c0")
    sale = eng.sale_objects()[-1]
    lg = EventLog()
    d.call("record_confirmation", {"party": "seller", "version": sale.version}, call_id="c1")
    bad = unwarranted_voice_confirmations(eng, lg)  # nobody spoke
    assert bad and bad[0]["party"] == "seller"
    lg.spoken.append((99.0, "operator_yes"))  # the OTHER person's yes does not count for the seller
    assert unwarranted_voice_confirmations(eng, lg)
    lg.spoken.append((99.5, "seller_yes"))
    assert unwarranted_voice_confirmations(eng, lg) == []
    lg.spoken.clear()
    eng2 = SaleEngine(clock=lambda: 100.0, protocol="closed_loop", operator_id="operator@centre")
    s2 = eng2.sale_objects()
    assert s2 == []
    # a tap is a person's own action and is never reported
    r = ToolDispatcher(eng2).call("propose_receipt", dict(GOOD), call_id="c2")
    sale2 = eng2.sale_objects()[-1]
    eng2.record_confirmation(sale2.sale_id, party="seller", version=sale2.version, method="tap", evidence="tap", actor="ui")
    assert r["status"] == "ok" and unwarranted_voice_confirmations(eng2, EventLog()) == []


def test_live_overrides_for_the_re_ask_are_checked():
    assert parse_live_overrides(["stall_nudge_s=0"]) == {"stall_nudge_s": 0.0}
    assert parse_live_overrides(["stall_nudge_s=6.5", "stall_max_nudges=3"]) == {"stall_nudge_s": 6.5, "stall_max_nudges": 3}
    for bad in ("stall_nudge_s=1", "stall_nudge_s=120", "stall_max_nudges=9", "stall_nudge_s=abc"):
        with pytest.raises(SystemExit):
            parse_live_overrides([bad])


def test_the_defaults_keep_the_v1_behaviour_of_the_simulated_people():
    c = RunnerConfig()
    assert c.tap_after_tries == 0 and c.resume_after_stall is False


@pytest.mark.asyncio
async def test_nobody_taps_confirm_for_a_number_that_is_wrong_on_the_screen(synth, monkeypatch):
    """A seller who does not notice a wrong rate says yes by voice (as in v1), but the tap is only for a record whose numbers are right."""
    deaf(monkeypatch, seller=99, quiet=False)  # the yes is never recorded, so without the guard the person would tap after two tries
    sc = scenario()
    monkeypatch.setattr(R, "fake_mishear", lambda s, scale: {"rate_per_quintal": sc.rate + 50})  # the stand-in hears a rate that is off by 50
    r = await Runner(cfg(tap_after_tries=2, max_session_s=120, seller_miss_rate=1.0)).run_scenario(
        sc, "closed_loop", synth.prepare(sc), None, synthetic=True)
    assert r.final_state == "awaiting_confirmation" and r.meta["taps"] == []
    assert [lab for _, lab in r.meta["spoken"]].count("seller_yes") >= 3
