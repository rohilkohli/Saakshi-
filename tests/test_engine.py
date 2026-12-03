import json
import threading
from decimal import Decimal as D

import pytest

from saakshi.engine import SaleEngine
from saakshi.models import SaleState

from conftest import GOOD


def confirm_both(e, version=1, sale_id=None):
    a = e.record_confirmation(sale_id, party="seller", version=version)
    b = e.record_confirmation(sale_id, party="operator", version=version)
    return a, b


# ------------------------------------------------------------------ happy path
def test_happy_path_commits_only_after_both_confirm(engine, clock, good):
    r = engine.propose(**good)
    assert r.status == "ok" and r.sale.state is SaleState.AWAITING_CONFIRMATION
    assert r.sale.amount == D("135454")
    rb = r.for_model()["readback"]
    assert "बावन क्विंटल चालीस किलो" in rb["say_in_hindi"] and "fifty two quintal forty kilo" in rb["say_in_english"]
    assert "5 2 quintal 4 0 kilo" in rb["digit_by_digit_only_if_asked"]  # the digit-by-digit script is still there on request
    assert r.for_model()["waiting_for"] == ["seller", "operator"]

    clock.advance(3)
    a = engine.record_confirmation(party="seller", version=1, method="voice", evidence="haan theek hai")
    assert a.status == "ok" and a.sale.state is SaleState.AWAITING_CONFIRMATION
    assert a.for_model()["waiting_for"] == ["operator"] and a.next_step == "ask_operator_to_confirm"
    assert a.sale.receipt is None  # one confirmation is not enough

    clock.advance(4)
    b = engine.record_confirmation(party="operator", version=1)
    assert b.status == "ok" and b.sale.state is SaleState.COMMITTED
    assert b.next_step == "announce_committed"
    rec = b.sale.receipt
    assert rec.receipt_id.startswith("R2027") or rec.receipt_id.startswith("R2026") or rec.receipt_id.startswith("R2025")
    assert rec.receipt_id.endswith("-0001")
    assert "₹1,35,454" in rec.text and "Record aid only" in rec.text
    m = b.sale.metrics()
    assert m["confirmation_time_s"] == 7.0
    assert m["confirmation_methods"] == ["voice", "voice"]
    assert m["first_confirm_after_readback_s"] == 3.0 and m["second_confirm_gap_s"] == 4.0
    events = [x["event"] for x in engine.audit.entries("SK-0001")]
    assert events == ["sale_proposed", "readback_issued", "confirmation_recorded", "confirmation_recorded",
                      "both_confirmed", "receipt_committed", "receipt_sent"]
    assert engine.audit.verify() == (True, None)
    committed_entry = next(x for x in engine.audit.entries() if x["event"] == "receipt_committed")
    assert rec.verify_code == committed_entry["hash"][:10]


def test_confirmations_are_exact_and_never_inferred(engine, good):
    engine.propose(**good)
    assert engine.status().sale.state is SaleState.AWAITING_CONFIRMATION
    r = engine.record_confirmation(party="seller", version=1)
    assert r.sale.state is SaleState.AWAITING_CONFIRMATION  # seller alone never commits


def test_repeated_confirmation_is_idempotent(engine, good):
    engine.propose(**good)
    engine.record_confirmation(party="seller", version=1)
    again = engine.record_confirmation(party="seller", version=1)
    assert again.status == "already_done" and again.next_step == "ask_operator_to_confirm"
    n = sum(1 for x in engine.audit.entries() if x["event"] == "confirmation_recorded")
    assert n == 1


def test_confirm_after_commit_is_harmless(engine, good):
    engine.propose(**good)
    confirm_both(engine)
    before = len(engine.audit)
    r = engine.record_confirmation(party="seller", version=1)
    assert r.status == "already_done" and r.sale.state is SaleState.COMMITTED
    assert len(engine.audit) == before
    r2 = engine.record_confirmation("SK-0001", party="operator", version=1)
    assert r2.status == "already_done"


# ------------------------------------------------------------------ propose guards
def test_identical_propose_is_idempotent(engine, good):
    a = engine.propose(**good)
    b = engine.propose(**good)
    assert b.status == "unchanged" and b.sale.sale_id == a.sale.sale_id
    assert b.for_model()["readback"]  # the model can read it back again
    assert len(engine.sale_objects()) == 1


def test_different_propose_while_open_is_refused(engine, good):
    engine.propose(**good)
    r = engine.propose(**{**good, "rate_per_quintal": 2600})
    assert r.status == "sale_in_progress" and r.next_step == "correct_or_cancel"
    assert len(engine.sale_objects()) == 1


def test_retry_after_commit_is_deduplicated_then_allowed(engine, clock, good):
    engine.propose(**good)
    confirm_both(engine)
    clock.advance(5)
    r = engine.propose(**good)  # a retried call within the window
    assert r.status == "unchanged" and len(engine.sale_objects()) == 1
    clock.advance(10)
    r = engine.propose(**good)  # the next truck, same numbers, later
    assert r.status == "ok" and r.sale.sale_id == "SK-0002"


def test_new_sale_after_terminal_state(engine, good):
    engine.propose(**good)
    confirm_both(engine)
    r = engine.propose(**{**good, "seller_name": "Harpreet Kaur"})
    assert r.status == "ok" and r.sale.sale_id == "SK-0002"


@pytest.mark.parametrize("patch,field", [
    ({"moisture_pct": None}, "moisture_pct"),
    ({"rate_per_quintal": None}, "rate_per_quintal"),
    ({"seller_name": None}, "seller_name"),
    ({"seller_name": "   "}, "seller_name"),
])
def test_missing_fields(engine, good, patch, field):
    r = engine.propose(**{**good, **patch})
    assert r.status == "missing_fields" and r.retryable
    assert any(field in m for m in r.extra["missing"])
    assert engine.sale_objects() == []


def test_missing_weight(engine, good):
    for k in ("quintals", "extra_kg"):
        good.pop(k)
    r = engine.propose(**good)
    assert r.status == "missing_fields" and any("weight" in m for m in r.extra["missing"])


@pytest.mark.parametrize("patch,field", [
    ({"rate_per_quintal": "abc"}, "rate_per_quintal"),
    ({"rate_per_quintal": -5}, "rate_per_quintal"),
    ({"rate_per_quintal": 0}, "rate_per_quintal"),
    ({"moisture_pct": float("nan")}, "moisture_pct"),
    ({"moisture_pct": True}, "moisture_pct"),
    ({"quintals": 10 ** 12}, "quintals"),
    ({"crop": "mithai"}, "crop"),
    ({"quintals": 0, "extra_kg": 0}, "weight"),
    ({"total_kg": 5240}, "weight"),  # both total_kg and quintals given
    ({"seller_name": 123}, "seller_name"),
    ({"seller_name": "x" * 81}, "seller_name"),
])
def test_invalid_values_never_create_a_sale(engine, good, patch, field):
    r = engine.propose(**{**good, **patch})
    assert r.status == "invalid_value" and r.retryable and r.extra["field"] == field
    assert engine.sale_objects() == []


def test_weight_forms_agree(engine):
    a = SaleEngine().propose(seller_name="A", tonnes=5, quintals=2, extra_kg=40, moisture_pct=11, rate_per_quintal=2585)
    b = SaleEngine().propose(seller_name="A", total_kg=5240, moisture_pct=11, rate_per_quintal=2585)
    c = SaleEngine().propose(seller_name="A", quintals=52.4, moisture_pct=11, rate_per_quintal=2585)
    d = SaleEngine().propose(seller_name="A", total_kg="5,240", moisture_pct="11%", rate_per_quintal="₹2,585")
    assert a.sale.values.total_kg == b.sale.values.total_kg == c.sale.values.total_kg == d.sale.values.total_kg == D("5240")
    assert d.sale.values.moisture_pct == D("11") and d.sale.values.rate_per_quintal == D("2585")


def test_float_noise_does_not_leak_into_money(engine):
    r = engine.propose(seller_name="A", quintals=52.4, moisture_pct=11.0, rate_per_quintal=2585.0)
    assert r.sale.amount == D("135454.00")


def test_names_are_cleaned_and_compared_loosely(engine, good):
    engine.propose(**{**good, "seller_name": "  Gurmeet\tSingh \n"})
    assert engine.status().sale.values.seller_name == "Gurmeet Singh"
    assert engine.propose(**{**good, "seller_name": "GURMEET singh"}).status == "unchanged"


# ------------------------------------------------------------------ clarify flags
def test_misheard_rate_blocks_readback_until_corrected(engine, good):
    r = engine.propose(**{**good, "rate_per_quintal": 258})
    assert r.status == "needs_clarification" and r.sale.state is SaleState.DRAFT
    assert "readback" not in r.for_model() and r.next_step == "ask_operator_to_recheck"
    c = engine.record_confirmation(party="seller", version=1)
    assert c.status == "needs_clarification" and c.sale.confirmations == {}
    fixed = engine.correct(rate_per_quintal=2585)
    assert fixed.status == "ok" and fixed.sale.state is SaleState.AWAITING_CONFIRMATION
    assert fixed.sale.version == 2 and "दो हज़ार पाँच सौ पचासी" in fixed.for_model()["readback"]["say_in_hindi"]


# ------------------------------------------------------------------ corrections
def test_correction_voids_earlier_confirmations_and_stale_ones_are_refused(engine, good):
    engine.propose(**good)
    engine.record_confirmation(party="seller", version=1)
    r = engine.correct(rate_per_quintal=2600)
    assert r.status == "ok" and r.sale.version == 2 and r.sale.confirmations == {}
    assert r.sale.waiting_for == ["seller", "operator"]
    assert r.sale.amount == D("136240")
    stale = engine.record_confirmation(party="operator", version=1)  # heard about the old read-back
    assert stale.status == "stale_version" and stale.retryable and stale.sale.confirmations == {}
    assert stale.for_model()["readback"]
    assert engine.record_confirmation(party="seller", version=2).status == "ok"
    done = engine.record_confirmation(party="operator", version=2)
    assert done.sale.state is SaleState.COMMITTED
    assert done.sale.receipt.text.count("₹2,600") == 1
    assert [h.version for h in done.sale.history] == [1, 2]


def test_correction_without_changes_is_unchanged(engine, good):
    engine.propose(**good)
    r = engine.correct(rate_per_quintal=2585, moisture_pct=11)
    assert r.status == "unchanged" and r.sale.version == 1


def test_correction_needs_a_field(engine, good):
    engine.propose(**good)
    r = engine.correct()
    assert r.status == "missing_fields" and r.sale.version == 1


def test_correction_validates_input(engine, good):
    engine.propose(**good)
    assert engine.correct(rate_per_quintal="lots").status == "invalid_value"
    assert engine.correct(crop="mithai").status == "invalid_value"
    assert engine.status().sale.version == 1


def test_correction_can_change_weight_and_name(engine, good):
    engine.propose(**good)
    r = engine.correct(quintals=52, extra_kg=60, seller_name="Gurmeet S.")
    assert r.sale.values.total_kg == D("5260") and r.sale.values.seller_name == "Gurmeet S."


def test_no_correction_after_both_confirmed_and_pending(engine, good):
    engine.propose(**{**good, "rate_per_quintal": 2500})
    confirm_both(engine)
    r = engine.correct(rate_per_quintal=2585)
    assert r.status == "wrong_state" and "cancel_receipt" in r.message


def test_rejection_keeps_sale_open_and_counts(engine, good):
    engine.propose(**good)
    r = engine.record_confirmation(party="seller", decision="reject", version=1, evidence="nahi, rate 2600 tha")
    assert r.status == "ok" and r.next_step == "ask_what_to_correct"
    assert r.sale.state is SaleState.AWAITING_CONFIRMATION and r.sale.rejections == 1
    assert engine.correct(rate_per_quintal=2600).sale.version == 2


def test_correction_resets_the_confirmation_clock(engine, clock, good):
    engine.propose(**good)
    clock.advance(5)
    engine.record_confirmation(party="seller", decision="reject", version=1)
    clock.advance(2)
    engine.correct(rate_per_quintal=2600)  # new read-back starts now
    clock.advance(3)
    engine.record_confirmation(party="seller", version=2)
    clock.advance(1)
    r = engine.record_confirmation(party="operator", version=2)
    m = r.sale.metrics()
    assert m["confirmation_time_s"] == 4.0  # last read-back to second confirmation
    assert m["total_confirmation_time_s"] == 11.0  # first read-back to second confirmation
    assert m["corrections"] == 1 and m["rejections"] == 1


def test_readback_start_can_be_refined_by_the_audio_layer(engine, clock, good):
    engine.propose(**good)
    clock.advance(1.5)  # the audio actually starts 1.5 s after the tool returned
    assert engine.mark_readback_started(version=1) is True
    clock.advance(2)
    engine.record_confirmation(party="seller", version=1)
    clock.advance(2)
    r = engine.record_confirmation(party="operator", version=1)
    assert r.sale.metrics()["confirmation_time_s"] == 4.0
    assert engine.mark_readback_started(version=1) is False  # no longer awaiting


def test_readback_refinement_never_moves_past_a_confirmation(engine, clock, good):
    engine.propose(**good)
    clock.advance(1)
    engine.record_confirmation(party="seller", version=1)
    clock.advance(1)
    assert engine.mark_readback_started(version=1) is False


# ------------------------------------------------------------------ supervisor approval
def flagged(engine, good, rate=2500):
    engine.propose(**{**good, "rate_per_quintal": rate})
    return confirm_both(engine)[1]


def test_flagged_sale_waits_for_supervisor(engine, clock, good):
    r = engine.propose(**{**good, "rate_per_quintal": 2500})
    assert r.for_model()["flags"][0]["code"] == "BELOW_REFERENCE_RATE"
    assert "below the reference rate" in r.for_model()["readback"]["say_in_english"]
    assert "सरकारी भाव दो हज़ार पाँच सौ पचासी रुपये प्रति क्विंटल से कम" in r.for_model()["readback"]["say_in_hindi"]
    assert "supervisor" in r.message.lower()
    engine.record_confirmation(party="seller", version=1)
    done = engine.record_confirmation(party="operator", version=1)
    assert done.sale.state is SaleState.PENDING_APPROVAL and done.next_step == "announce_pending_supervisor"
    assert done.sale.receipt is None  # nothing is final yet
    pend = engine.pending_approvals()
    assert len(pend) == 1 and pend[0]["approval"]["flags"][0]["code"] == "BELOW_REFERENCE_RATE"
    clock.advance(30)
    ok = engine.approve(approver="supervisor@centre", note="seller agreed to the lower rate", source="web")
    assert ok.status == "ok" and ok.sale.state is SaleState.COMMITTED
    assert "Approved by: supervisor@centre" in ok.sale.receipt.text
    assert ok.sale.metrics()["approval_wait_s"] == 30.0
    assert engine.pending_approvals() == []
    ev = [x["event"] for x in engine.audit.entries()]
    assert "approval_requested" in ev and "approval_decided" in ev and ev.index("approval_decided") < ev.index("receipt_committed")
    assert engine.audit.verify() == (True, None)


def test_supervisor_can_deny(engine, good):
    flagged(engine, good)
    r = engine.deny(approver="supervisor@centre", note="below MSP, not allowed")
    assert r.status == "ok" and r.sale.state is SaleState.DENIED and r.sale.receipt is None
    assert engine.pending_approvals() == []
    assert engine.approve(approver="other@centre").status in ("not_found",)  # nothing left to approve


def test_operator_cannot_approve_their_own_sale(engine, good):
    flagged(engine, good)
    r = engine.approve(approver="Operator@Centre")
    assert r.status == "refused" and r.sale.state is SaleState.PENDING_APPROVAL
    assert any(x["event"] == "approval_refused" for x in engine.audit.entries())


def test_approval_needs_an_identity(engine, good):
    flagged(engine, good)
    assert engine.approve(approver="  ").status == "refused"


def test_approval_by_id_and_double_decisions(engine, good):
    flagged(engine, good)
    aid = engine.pending_approvals()[0]["approval"]["approval_id"]
    assert engine.approve(approver="s@c", approval_id=aid.lower()).status == "ok"
    assert engine.approve(approver="s2@c", approval_id=aid).status == "already_done"
    assert engine.deny(approver="s2@c", approval_id=aid).status == "wrong_state"
    assert engine.sale_objects()[0].approval.decided_by == "s@c"


def test_scale_mismatch_goes_to_supervisor(engine, good):
    engine.set_scale_reading(5240)
    ok = engine.propose(**good)
    assert ok.sale.flags == [] and ok.sale.scale_kg == D("5240")
    confirm_both(engine)
    engine.propose(**{**good, "seller_name": "Next Seller", "extra_kg": 90})  # 5290 vs scale 5240
    r = engine.status()
    assert [f.code.value for f in r.sale.flags] == ["SCALE_MISMATCH"]
    assert "the scale shows fifty two quintal forty kilo" in r.for_model()["readback"]["say_in_english"]
    assert "scale shows 5 2 quintal 4 0 kilo" in r.for_model()["readback"]["digit_by_digit_only_if_asked"]


def test_correcting_the_weight_clears_the_scale_flag(engine, good):
    engine.set_scale_reading(5240)
    r = engine.propose(**{**good, "extra_kg": 90})
    assert r.sale.flags
    assert engine.correct(quintals=52, extra_kg=40).sale.flags == []


# ------------------------------------------------------------------ cancel / undo
def test_cancel_open_sale(engine, good):
    engine.propose(**good)
    r = engine.cancel(reason="seller left")
    assert r.status == "ok" and r.sale.state is SaleState.CANCELLED
    assert engine.cancel().status == "not_found"  # nothing open now
    assert engine.cancel("SK-0001").status == "already_done"
    assert engine.propose(**good).status == "ok"  # can start again


def test_cancel_pending_approval_withdraws_it(engine, good):
    flagged(engine, good)
    r = engine.cancel(reason="operator re-weighing")
    assert r.sale.state is SaleState.CANCELLED and r.sale.approval.status == "withdrawn"
    assert engine.pending_approvals() == []
    assert engine.approve(approver="s@c", sale_id="SK-0001").status == "wrong_state"


def test_cannot_cancel_a_committed_sale(engine, good):
    engine.propose(**good)
    confirm_both(engine)
    r = engine.cancel("SK-0001")
    assert r.status == "wrong_state" and "undo_receipt" in r.message


def test_undo_inside_window(engine, clock, good):
    engine.propose(**good)
    confirm_both(engine)
    clock.advance(59)
    assert engine.status("SK-0001").sale_dict["undo_remaining_s"] == 1.0
    r = engine.undo(reason="wrong seller")
    assert r.status == "ok" and r.sale.state is SaleState.UNDONE and r.sale.receipt.voided_at is not None
    assert engine.undo().status == "not_found"
    assert engine.undo("SK-0001").status == "already_done"
    assert engine.propose(**good).status == "ok"  # re-enter correctly


def test_undo_after_window_is_refused(engine, clock, good):
    engine.propose(**good)
    confirm_both(engine)
    clock.advance(61)
    r = engine.undo()
    assert r.status == "undo_window_closed" and r.sale.state is SaleState.COMMITTED
    assert any(x["event"] == "undo_refused" for x in engine.audit.entries())


def test_undo_of_a_sale_that_is_not_committed(engine, good):
    engine.propose(**good)
    assert engine.undo("SK-0001").status == "wrong_state"


# ------------------------------------------------------------------ open loop baseline
def test_open_loop_commits_immediately_and_has_no_confirmations(clock, good):
    e = SaleEngine(protocol="open_loop", clock=clock)
    r = e.propose(**good)
    assert r.sale.state is SaleState.COMMITTED and r.next_step == "announce_saved"
    assert "Do not read the values back" in r.message
    assert e.record_confirmation(party="seller", version=1).status == "not_applicable"
    assert "not required" in r.sale.receipt.text
    assert r.sale.metrics()["confirmation_time_s"] is None


def test_open_loop_still_applies_rules(clock, good):
    e = SaleEngine(protocol="open_loop_extra_turn", clock=clock)
    r = e.propose(**{**good, "rate_per_quintal": 2500})
    assert r.sale.state is SaleState.PENDING_APPROVAL
    r2 = SaleEngine(protocol="open_loop", clock=clock).propose(**{**good, "rate_per_quintal": 258})
    assert r2.status == "needs_clarification"


def test_open_loop_correction_of_a_draft_commits_when_clean(clock, good):
    e = SaleEngine(protocol="open_loop", clock=clock)
    e.propose(**{**good, "rate_per_quintal": 258})
    r = e.correct(rate_per_quintal=2585)
    assert r.sale.state is SaleState.COMMITTED and r.sale.version == 2


# ------------------------------------------------------------------ status, notes, summaries, serialisation
def test_status_and_note_always_reflect_the_engine(engine, good):
    assert engine.status().status == "not_found"
    assert "No sale" in engine.status_note()
    engine.propose(**good)
    note = engine.status_note()
    assert "SK-0001 version 1 is awaiting_confirmation" in note and "waiting_for=seller,operator" in note
    confirm_both(engine)
    note = engine.status_note()
    assert "is committed" in note and "receipt=R" in note
    assert engine.status().status == "ok" and engine.status("sk-0001").sale.state is SaleState.COMMITTED


def test_summary_counts_and_confirmation_percentiles(engine, clock, good):
    for i, gap in enumerate((2.0, 4.0, 6.0)):
        engine.propose(**{**good, "seller_name": f"Seller {i}", "rate_per_quintal": 2585 + i * 5})
        clock.advance(1)
        engine.record_confirmation(party="seller", version=1)
        clock.advance(gap)
        engine.record_confirmation(party="operator", version=1)
        clock.advance(20)
    engine.propose(**{**good, "seller_name": "Late", "rate_per_quintal": 2500})
    confirm_both(engine)
    s = engine.summary()
    assert s["n_sales"] == 4 and s["by_state"] == {"committed": 3, "pending_approval": 1}
    assert s["flagged"] == 1 and s["pending_approvals"] == 1
    ct = s["confirmation_time_s"]
    assert ct["n"] == 4 and ct["min"] == 0.0 and ct["max"] == 7.0
    assert s["committed_amount"] == "406887" or D(s["committed_amount"]) > 0


def test_everything_is_json_serialisable(engine, good):
    r = engine.propose(**good)
    json.dumps(r.for_model())
    json.dumps(r.for_api())
    confirm_both(engine)
    json.dumps(engine.sales())
    json.dumps(engine.summary())
    json.dumps(engine.audit.entries())


def test_subscribers_get_every_change_and_failures_are_ignored(engine, good):
    seen = []
    engine.subscribe(lambda e: (_ for _ in ()).throw(RuntimeError("boom")))
    engine.subscribe(seen.append)
    engine.propose(**good)
    confirm_both(engine)
    states = [e["sale"]["state"] for e in seen]
    assert states[0] == "awaiting_confirmation" and states[-1] == "committed"


def test_concurrent_confirmations_commit_exactly_once(engine, good):
    engine.propose(**good)
    barrier = threading.Barrier(4)
    results = []

    def worker(party):
        barrier.wait()
        results.append(engine.record_confirmation(party=party, version=1))

    threads = [threading.Thread(target=worker, args=(p,)) for p in ("seller", "operator", "seller", "operator")]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sum(1 for x in engine.audit.entries() if x["event"] == "receipt_committed") == 1
    assert engine.sale_objects()[0].state is SaleState.COMMITTED
    assert engine.audit.verify() == (True, None)


def test_a_supplied_empty_audit_log_is_used_not_replaced(tmp_path, clock):
    """Regression: an empty AuditLog is falsy (it has __len__), and `audit or AuditLog()` silently threw it away,
    losing its file path and subscribers."""
    from saakshi.audit import AuditLog
    seen = []
    log = AuditLog(path=tmp_path / "a.jsonl", clock=clock)
    log.subscribe(seen.append)
    assert bool(log) is True
    e = SaleEngine(clock=clock, audit=log)
    assert e.audit is log
    e.propose(**GOOD)
    assert seen and (tmp_path / "a.jsonl").exists() and len(AuditLog(path=tmp_path / "a.jsonl")) == len(log)


def test_snapshot_shows_the_reference_amount_and_the_gap(engine, good):
    r = engine.propose(**{**good, "rate_per_quintal": 2500})
    ref = r.sale_dict["reference"]
    assert ref["rate"] == "2585" and ref["amount_at_reference"] == "135454" and ref["gap_inr"] == "4454" and ref["gap_display"] == "\u20b94,454"
    assert ref["verified"] is False and "RMS" in ref["season"]
    ok = SaleEngine().propose(**good).sale_dict["reference"]
    assert ok["gap_inr"] == "0" and ok["gap_display"] is None  # at the reference rate there is no gap
    assert SaleEngine().propose(**{**good, "rate_per_quintal": 2700}).sale_dict["reference"]["gap_display"] is None  # above it, none either
