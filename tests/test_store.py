"""Persistence: sales and the audit chain survive a restart exactly, units are stored whole, and a damaged record is never trusted."""
import json
import logging
import threading
import time

import pytest
from fastapi.testclient import TestClient

from conftest import GOOD, FakeClock
from fake_firestore import FakeFirestore
from saakshi.engine import SaleEngine
from saakshi.models import SaleState, sale_from_state, sale_to_state
from saakshi.store import FirestoreStore, MemoryStore, make_store
from saakshi.tools import ToolDispatcher
from test_server import H, make, recv_until

BELOW = dict(seller_name="Harpreet Kaur", quintals=38, extra_kg=15, moisture_pct=10, rate_per_quintal=2500)
OTHER = dict(seller_name="Jaswinder Singh", quintals=61, extra_kg=0, moisture_pct=9.5, rate_per_quintal=2600)


def confirm_both(e, version=1, sale_id=None):
    e.record_confirmation(sale_id, party="seller", version=version)
    return e.record_confirmation(sale_id, party="operator", version=version)


def busy_engine(store, clock, ns="t"):
    """A sale in every state it can end in, plus one still open. Returns the engine and {name: sale_id}."""
    e = SaleEngine(clock=clock, operator_id="operator@centre", store=store, namespace=ns)
    ids = {}
    e.set_scale_reading(5240)
    ids["committed"] = e.propose(**GOOD).sale.sale_id
    clock.advance(2)
    e.correct(rate_per_quintal=2600, reason="seller said 2600")  # a second version, so the history has two entries
    clock.advance(3)
    confirm_both(e, version=2)
    e.set_scale_reading(None)
    clock.advance(5)
    ids["pending"] = e.propose(**BELOW).sale.sale_id
    confirm_both(e)
    clock.advance(5)
    ids["denied"] = e.propose(**{**BELOW, "seller_name": "Mohan Lal"}).sale.sale_id
    confirm_both(e)
    e.deny(approver="supervisor@centre", approval_id="APR-0003", note="rate too low", source="web")
    clock.advance(5)
    ids["cancelled"] = e.propose(**{**OTHER, "seller_name": "Kuldeep Singh"}).sale.sale_id
    e.cancel(reason="seller left")
    clock.advance(5)
    ids["undone"] = e.propose(**{**OTHER, "seller_name": "Balwinder Singh", "quintals": 40}).sale.sale_id
    confirm_both(e)
    e.undo(reason="typed the wrong seller")
    clock.advance(5)
    ids["open"] = e.propose(**OTHER).sale.sale_id
    e.set_scale_reading(4100)
    return e, ids


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture(autouse=True)
def no_store_settings_from_the_shell(monkeypatch):
    for k in ("SAAKSHI_STORE", "SAAKSHI_STORE_NAMESPACE", "SAAKSHI_FIRESTORE_DATABASE", "SAAKSHI_AUDIT_PATH",
              "SAAKSHI_ACCESS_CODE", "SAAKSHI_PUBLIC_URL", "SAAKSHI_TRUSTED_PROXIES"):
        monkeypatch.delenv(k, raising=False)


# ------------------------------------------------------------------ exact serialisation
def test_every_kind_of_sale_round_trips_exactly(clock):
    e, ids = busy_engine(MemoryStore("t"), clock)
    states = {s.state for s in e.sale_objects()}
    assert states >= {SaleState.COMMITTED, SaleState.PENDING_APPROVAL, SaleState.DENIED, SaleState.CANCELLED,
                      SaleState.UNDONE, SaleState.AWAITING_CONFIRMATION}
    for sale in e.sale_objects():
        state = json.loads(json.dumps(sale_to_state(sale)))  # through real JSON, as storage does
        again = sale_from_state(state)
        assert sale_to_state(again) == state
        assert again.to_dict(clock()) == sale.to_dict(clock())
    assert len(e.get_sale(ids["committed"])["history"]) == 2


def test_a_draft_waiting_for_a_recheck_round_trips_too(clock):
    e = SaleEngine(clock=clock)
    sale = e.propose(**{**GOOD, "rate_per_quintal": 260}).sale  # a rate this low looks like a mishearing
    assert sale.state is SaleState.DRAFT and sale.flags
    again = sale_from_state(json.loads(json.dumps(sale_to_state(sale))))
    assert again.to_dict(clock()) == sale.to_dict(clock())


# ------------------------------------------------------------------ restore
def test_a_restored_engine_matches_the_original_and_closes_what_was_left_open(clock):
    store = MemoryStore("t")
    e, ids = busy_engine(store, clock)
    e2 = SaleEngine(clock=clock, operator_id="operator@centre", store=store, namespace="t")
    report = e2.restore_from_store()
    assert report["status"] == "restored" and report["sales"] == 6 and report["closed_open_sales"] == [ids["open"]]
    assert report["chain_ok"] is True and report["receipt_mismatches"] == [] and report["unreadable_sales"] == []
    for name, sid in ids.items():
        if name != "open":
            assert e2.get_sale(sid) == e.get_sale(sid), name
    assert e2.audit.verify() == (True, None)
    n = len(e.audit)
    assert [x["hash"] for x in e.audit.entries()] == [x["hash"] for x in e2.audit.entries()[:n]]
    closed = e2.get_sale(ids["open"])
    assert closed["state"] == "cancelled" and "restarted" in closed["terminal_note"]
    last = e2.audit.entries(ids["open"])[-1]
    assert last["event"] == "sale_cancelled" and last["actor"] == "system" and last["data"]["reason"] == "server_restart"
    assert e2.scale_kg == 4100  # the last reading comes back from the audit chain


def test_work_continues_after_a_restore_and_is_stored_again(clock):
    store = MemoryStore("t")
    e, ids = busy_engine(store, clock)
    e2 = SaleEngine(clock=clock, operator_id="operator@centre", store=store, namespace="t")
    e2.restore_from_store()
    res = e2.approve(approver="supervisor@centre", approval_id="APR-0002", note="ok by phone", source="gemini_enterprise")
    assert res.status == "ok" and res.sale.state is SaleState.COMMITTED  # the approval queue survived
    assert e2.undo(ids["committed"], reason="test").status == "ok"  # and so did the undo window of a committed receipt
    new = e2.propose(**{**OTHER, "seller_name": "Amrik Singh"}).sale
    assert new.sale_id == "SK-0007"  # numbering carries on; no id is ever reused
    assert e2.audit.verify() == (True, None)
    e3 = SaleEngine(clock=clock, operator_id="operator@centre", store=store, namespace="t")
    assert e3.restore_from_store()["status"] == "restored"
    assert e3.get_sale(ids["committed"])["state"] == "undone" and e3.get_sale(ids["pending"])["state"] == "committed"
    assert e3.get_sale(ids["pending"])["approval"]["decided_by"] == "supervisor@centre"
    assert e3.get_sale(ids["pending"])["approval"]["source"] == "gemini_enterprise"
    assert [x["hash"] for x in e3.audit.entries()[:len(e2.audit)]] == [x["hash"] for x in e2.audit.entries()]


def test_an_empty_store_restores_nothing(clock):
    e = SaleEngine(clock=clock, store=MemoryStore("t"), namespace="t")
    assert e.restore_from_store()["status"] == "empty" and e.sale_objects() == []
    assert SaleEngine(clock=clock).restore_from_store()["status"] == "disabled"


def test_restore_needs_a_fresh_engine(clock):
    store = MemoryStore("t")
    e, _ = busy_engine(store, clock)
    with pytest.raises(RuntimeError):
        e.restore_from_store()


# ------------------------------------------------------------------ damaged records are never trusted
def test_an_edited_audit_entry_stops_the_restore(clock):
    store = MemoryStore("t")
    busy_engine(store, clock)
    audit, _ = store._bucket("t")
    entry = json.loads(audit[5])
    entry["actor"] = "mallory"
    audit[5] = json.dumps(entry)
    e2 = SaleEngine(clock=clock, store=store, namespace="t")
    report = e2.restore_from_store()
    assert report["status"] == "chain_broken" and report["first_bad_index"] == 4 and report["chain_ok"] is False
    assert e2.sale_objects() == [] and len(e2.audit) == 0  # nothing from a chain that does not verify is loaded


def test_a_missing_audit_entry_stops_the_restore(clock):
    store = MemoryStore("t")
    busy_engine(store, clock)
    audit, _ = store._bucket("t")
    del audit[4]
    report = SaleEngine(clock=clock, store=store, namespace="t").restore_from_store()
    assert report["status"] == "chain_broken" and report["first_bad_index"] == 3  # the entry after the hole no longer links


def test_sales_with_no_audit_trail_are_not_trusted(clock):
    store = MemoryStore("t")
    e, ids = busy_engine(store, clock)
    other = MemoryStore("lonely")
    other.save_unit("lonely", [], {ids["committed"]: sale_to_state(e._sales[ids["committed"]])})
    report = SaleEngine(clock=clock, store=other, namespace="lonely").restore_from_store()
    assert report["status"] == "chain_broken"


def test_a_receipt_that_does_not_match_the_chain_is_reported(clock):
    store = MemoryStore("t")
    e, ids = busy_engine(store, clock)
    _, sales = store._bucket("t")
    state = json.loads(sales[ids["committed"]])
    state["receipt"]["verify_code"] = "deadbeef00"
    sales[ids["committed"]] = json.dumps(state)
    e2 = SaleEngine(clock=clock, store=store, namespace="t")
    report = e2.restore_from_store()
    assert report["status"] == "inconsistent" and report["receipt_mismatches"] == [ids["committed"]]
    assert len(e2.sale_objects()) == 6  # the rest is still usable; the problem is reported, not hidden


def test_one_unreadable_sale_is_skipped_and_named(clock, caplog):
    store = MemoryStore("t")
    e, ids = busy_engine(store, clock)
    _, sales = store._bucket("t")
    state = json.loads(sales[ids["cancelled"]])
    state["state"] = "no-such-state"
    sales[ids["cancelled"]] = json.dumps(state)
    with caplog.at_level(logging.ERROR):
        report = SaleEngine(clock=clock, store=store, namespace="t").restore_from_store()
    assert report["status"] == "inconsistent" and report["unreadable_sales"] == [ids["cancelled"]] and report["sales"] == 5


# ------------------------------------------------------------------ units
class Recording(MemoryStore):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.log = []

    def save_unit(self, namespace, audit, sales):
        self.log.append(([x["event"] for x in audit], dict(sales)))
        super().save_unit(namespace, audit, sales)


def test_each_operation_is_stored_as_one_unit_with_its_sale_state(clock):
    store = Recording("t")
    e = SaleEngine(clock=clock, store=store, namespace="t")
    sid = e.propose(**GOOD).sale.sale_id
    events, sales = store.log[-1]
    assert events == ["sale_proposed", "readback_issued"] and sales[sid]["state"] == "awaiting_confirmation"
    e.record_confirmation(party="seller", version=1)
    events, sales = store.log[-1]
    assert events == ["confirmation_recorded"] and len(sales[sid]["confirmations"]) == 1
    e.record_confirmation(party="operator", version=1)
    events, sales = store.log[-1]  # the whole commit lands together, never the entries without the state or the reverse
    assert events == ["confirmation_recorded", "both_confirmed", "receipt_committed", "receipt_sent"]
    assert sales[sid]["state"] == "committed" and sales[sid]["receipt"]["receipt_id"].startswith("R2027")
    assert len(store.log) == 3


def test_the_tool_dispatchers_own_log_lines_are_separate_units(clock):
    store = Recording("t")
    d = ToolDispatcher(SaleEngine(clock=clock, store=store, namespace="t"))
    d.call("propose_receipt", GOOD)
    assert [events for events, _ in store.log] == [["tool_call"], ["sale_proposed", "readback_issued"], ["tool_result"]]
    assert store.log[0][1] == {} and store.log[2][1] == {}  # no sale state rides along with a line that changed nothing


def test_a_readback_start_time_is_stored_too(clock):
    store = Recording("t")
    e = SaleEngine(clock=clock, store=store, namespace="t")
    sid = e.propose(**GOOD).sale.sale_id
    clock.advance(1.5)
    assert e.mark_readback_started(sid, version=1)
    events, sales = store.log[-1]
    assert events == ["readback_spoken"] and sales[sid]["readback_started_at"] == pytest.approx(clock())


def test_a_broken_store_never_breaks_a_sale(clock, caplog):
    class Broken(MemoryStore):
        def save_unit(self, namespace, audit, sales):
            raise RuntimeError("disk on fire")

    with caplog.at_level(logging.ERROR):
        e = SaleEngine(clock=clock, store=Broken("t"), namespace="t")
        assert e.propose(**GOOD).status == "ok"
        assert confirm_both(e).sale.state is SaleState.COMMITTED
        ToolDispatcher(e).call("get_receipt_status", {})
    assert "could not hand an operation to the store" in caplog.text


def test_concurrent_operations_are_stored_consistently(clock):
    store = MemoryStore("t")
    e = SaleEngine(clock=clock, store=store, namespace="t")
    errors = []

    def worker(i):
        try:
            d = ToolDispatcher(e)
            for j in range(12):
                r = e.propose(seller_name=f"Seller {i}-{j}", quintals=10 + i, extra_kg=j, moisture_pct=11, rate_per_quintal=2600 + j)
                if r.sale is not None and r.status == "ok":
                    e.cancel(r.sale.sale_id, reason="load test")
                d.call("get_receipt_status", {})
                e.sales()
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    assert e.audit.verify() == (True, None)
    e2 = SaleEngine(clock=clock, store=store, namespace="t")
    assert e2.restore_from_store()["status"] == "restored"
    assert [x["hash"] for x in e2.audit.entries()] == [x["hash"] for x in e.audit.entries()]
    assert {s["sale_id"]: s["state"] for s in e2.sales()} == {s["sale_id"]: s["state"] for s in e.sales()}


# ------------------------------------------------------------------ namespaces and the factory
def test_a_new_namespace_starts_clean_and_keeps_the_old_records(clock):
    store = MemoryStore("t")
    busy_engine(store, clock)
    store.new_namespace()
    assert store.namespace != "t" and store.namespace.startswith("t@")
    e = SaleEngine(clock=clock, store=store)
    assert e.restore_from_store()["status"] == "empty"
    sales, audit = store.load("t")
    assert len(sales) == 6 and len(audit) > 20


def test_the_store_factory():
    assert make_store(None) is None and make_store("") is None and make_store("none") is None and make_store("OFF") is None
    assert isinstance(make_store("memory", namespace="x"), MemoryStore) and make_store("memory", namespace="x").namespace == "x"
    with pytest.raises(ValueError, match="SAAKSHI_STORE"):
        make_store("postgres")


# ------------------------------------------------------------------ the Firestore store, against a stand-in client
def firestore_store(db=None, **kw):
    db = db or FakeFirestore()
    kw.setdefault("flush_interval_s", 0.01)
    return FirestoreStore(client=db, **kw), db


def test_firestore_round_trip_and_layout(clock):
    store, db = firestore_store(namespace="n")
    e, ids = busy_engine(store, clock, ns="n")
    assert store.flush(5)
    assert ("saakshi", "n", "audit", "00000001") in db.docs and ("saakshi", "n", "sales", ids["committed"]) in db.docs
    doc = db.docs[("saakshi", "n", "sales", ids["pending"])]
    assert doc["state"] == "pending_approval" and json.loads(doc["json"])["approval"]["approval_id"] == "APR-0002"
    store2, _ = firestore_store(db, namespace="n")
    e2 = SaleEngine(clock=clock, operator_id="operator@centre", store=store2, namespace="n")
    assert e2.restore_from_store()["status"] == "restored"
    for name, sid in ids.items():
        if name != "open":
            assert e2.get_sale(sid) == e.get_sale(sid), name
    assert [x["hash"] for x in e2.audit.entries()[:len(e.audit)]] == [x["hash"] for x in e.audit.entries()]
    store.close(), store2.close()


def test_writes_are_retried_until_they_succeed(clock):
    store, db = firestore_store(namespace="n")
    db.fail_commits = 2
    e = SaleEngine(clock=clock, store=store, namespace="n")
    e.propose(**GOOD)
    assert store.flush(10)
    stats = store.stats()
    assert stats["write_errors"] == 2 and "injected" in stats["last_error"] and stats["queued"] == 0 and stats["dropped"] == 0
    assert len(store.load("n")[1]) == 2
    store.close()


def test_a_database_that_stays_down_does_not_hang_the_close(clock):
    store, db = firestore_store(namespace="n")
    db.fail_commits = 10 ** 9
    SaleEngine(clock=clock, store=store, namespace="n").propose(**GOOD)
    assert store.flush(0.2) is False and store.stats()["queued"] >= 1
    store.close(timeout=0.2)
    assert not store._thread.is_alive() and store.stats()["dropped"] >= 1


def test_batches_hold_whole_units_and_collapse_repeated_sale_updates(clock):
    store, db = firestore_store(namespace="n")
    e = SaleEngine(clock=clock, store=store, namespace="n")
    db.gate.clear()  # hold the first commit open so the rest queue up behind it
    sid = e.propose(**GOOD).sale.sale_id
    assert db.commit_started.wait(3)
    e.record_confirmation(party="seller", version=1)
    e.record_confirmation(party="operator", version=1)
    db.gate.set()
    assert store.flush(5)
    assert len(db.batches) == 2
    first, second = db.batches
    assert first[0] == ("saakshi", "_writer_n") and second[0] == ("saakshi", "_writer_n")  # every batch carries the lease check
    assert {p[3] for p in db.documents_of(first, "audit")} == {"00000001", "00000002"}
    assert db.documents_of(first, "sales") == [("saakshi", "n", "sales", sid)]
    assert {int(p[3]) for p in db.documents_of(second, "audit")} == {3, 4, 5, 6, 7}  # two whole units, in one atomic write
    assert db.documents_of(second, "sales") == [("saakshi", "n", "sales", sid)]  # written once, with the committed state
    assert json.loads(db.docs[("saakshi", "n", "sales", sid)]["json"])["state"] == "committed"
    store.close()


def test_a_full_queue_drops_and_says_so():
    store, db = firestore_store(namespace="n", max_queue=1)
    db.gate.clear()
    entry = lambda n: {"seq": n, "event": "x", "sale_id": None}  # noqa: E731
    store.save_unit("n", [entry(1)], {})
    assert db.commit_started.wait(3)  # the writer holds this one; the queue is empty again
    store.save_unit("n", [entry(2)], {})  # fits
    store.save_unit("n", [entry(3)], {})  # does not
    assert store.stats()["dropped"] == 1
    db.gate.set()
    assert store.flush(5)
    assert {int(p[3]) for b in db.batches for p in db.documents_of(b, "audit")} == {1, 2}  # entry 3 is a visible gap, not silently patched
    store.close()


def test_the_current_namespace_is_followed_on_start():
    store, db = firestore_store()
    assert store.namespace == "default"
    new = store.new_namespace()
    assert new.startswith("default@") and db.docs[("saakshi", "_current")]["namespace"] == new
    again, _ = firestore_store(db)
    assert again.namespace == new
    store.close(), again.close()


def test_voice_use_is_kept_per_day():
    store, db = firestore_store(namespace="n")
    store.save_usage("2026-12-01", 123.5)
    assert store.flush(5)
    again, _ = firestore_store(db, namespace="n")
    assert again.load_usage("2026-12-01") == 123.5 and again.load_usage("2026-12-02") == 0.0
    store.close(), again.close()


def test_an_unreadable_database_fails_closed():
    db = FakeFirestore()
    db.unreadable = True
    with pytest.raises(PermissionError):  # starting blind could overwrite history
        FirestoreStore(client=db)
    store, _ = firestore_store(db, namespace="n")
    with pytest.raises(PermissionError):
        store.load()
    store.close()


def test_voice_session_measurements_are_stored_and_come_back_in_order():
    store, db = firestore_store(namespace="n")
    for i, lat in enumerate((1.1, 0.9, 1.4)):
        store.save_session("n", {"ended_at": 1_800_000_000 + i, "median_turn_latency_s": lat, "turns": 5 + i, "cost": {"inr_high": 12.5}})
    store.save_session("other", {"ended_at": 1_800_000_099, "median_turn_latency_s": 9.9})  # a closed namespace's straggler is not written
    assert store.flush(5) and store.stats()["dropped"] == 1
    again, _ = firestore_store(db, namespace="n")
    got = again.load_sessions("n")
    assert [x["median_turn_latency_s"] for x in got] == [1.1, 0.9, 1.4] and got[2]["cost"]["inr_high"] == 12.5
    assert [x["turns"] for x in again.load_sessions("n", limit=2)] == [6, 7]
    store.close(), again.close()


def test_sessions_survive_a_restart_of_the_server():
    store = MemoryStore("srv")
    app = make(store=store, fake_live=True, fake_latency_s=0.01, voice_watch_interval_s=0.1)
    with TestClient(app) as c:
        with c.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "start"}))
            recv_until(ws, lambda d: d["type"] == "started")
            ws.send_text(json.dumps({"type": "stop"}))
            recv_until(ws, lambda d: d["type"] == "stopped")
        assert len(api(c, "/api/metrics")["sessions"]) == 1
    assert len(store.load_sessions("srv")) == 1
    with TestClient(make(store=store)) as c2:
        sessions = api(c2, "/api/metrics")["sessions"]
        assert len(sessions) == 1 and sessions[0]["fake"] is True and "ended_at" in sessions[0]


# ------------------------------------------------------------------ one writer at a time
def test_a_newer_process_takes_over_and_the_older_one_is_fenced(clock):
    a, db = firestore_store(namespace="n")
    told = []
    a.on_fenced = lambda: told.append("a")
    ea = SaleEngine(clock=clock, store=a, namespace="n")
    first = ea.propose(**GOOD).sale.sale_id
    assert a.flush(5) and not a.fenced

    b, _ = firestore_store(db, namespace="n")  # a newer instance starts and claims the namespace
    ea.record_confirmation(party="seller", version=1)  # the old one does not know yet, so it says yes...
    assert a.flush(5)
    assert a.fenced and told == ["a"] and a.stats()["fenced"] is True and a.dropped >= 1  # ...but Firestore refused the write
    assert ea.replaced and ea.propose(**OTHER).status == "unavailable"  # from now on it will not accept anything
    assert ea.record_confirmation(party="operator", version=1).status == "unavailable"
    assert ea.cancel().status == "unavailable" and ea.undo().status == "unavailable"
    assert ea.approve(approver="supervisor@centre").status == "unavailable"
    assert ea.correct(rate_per_quintal=2600).status == "unavailable"
    with pytest.raises(Exception, match="replaced"):
        ea.set_scale_reading(5000)
    assert ea.status().ok  # reading is still fine

    eb = SaleEngine(clock=clock, store=b, namespace="n")  # the new one restores what the old one had stored before the takeover
    assert eb.restore_from_store()["status"] == "restored"
    assert eb.get_sale(first)["confirmations"] == {}  # the refused confirmation never reached the record
    eb.propose(**{**OTHER, "seller_name": "Amrik Singh"})
    assert b.flush(5) and not b.fenced and eb.audit.verify() == (True, None)
    a.close(), b.close()


def test_an_answer_lost_on_the_way_is_not_mistaken_for_a_rival(clock):
    store, db = firestore_store(namespace="n")
    db.lose_ack = 1  # the commit goes through but the caller is told it timed out
    e = SaleEngine(clock=clock, store=store, namespace="n")
    e.propose(**GOOD)
    assert store.flush(10)
    assert not store.fenced and store.stats()["dropped"] == 0
    assert len(store.load("n")[1]) == 2 and len(store.load("n")[0]) == 1  # the retry wrote the same records again, nothing is doubled
    e.record_confirmation(party="seller", version=1)
    assert store.flush(5) and not store.fenced
    store.close()


def test_a_new_namespace_gets_its_own_lease_and_old_stragglers_are_dropped(clock):
    store, db = firestore_store(namespace="n")
    e = SaleEngine(clock=clock, store=store, namespace="n")
    e.propose(**GOOD)
    assert store.flush(5)
    new = store.new_namespace()
    assert ("saakshi", f"_writer_{new}") in db.docs and ("saakshi", "_writer_n") in db.docs
    e.record_confirmation(party="seller", version=1)  # the old engine is still alive and writes to the old namespace
    assert store.flush(5) and store.stats()["dropped"] >= 2
    assert len(store.load("n")[1]) == 2  # the old chain stayed closed
    e2 = SaleEngine(clock=clock, store=store, namespace=new)
    e2.propose(**OTHER)
    assert store.flush(5) and len(store.load(new)[1]) == 2
    store.close()


def test_a_fenced_store_will_not_start_a_new_namespace(clock):
    a, db = firestore_store(namespace="n")
    ea = SaleEngine(clock=clock, store=a, namespace="n")
    firestore_store(db, namespace="n")
    ea.propose(**GOOD)
    assert a.flush(5) and a.fenced
    with pytest.raises(RuntimeError, match="replaced"):
        a.new_namespace()
    a.save_usage("2026-12-01", 5.0)  # and quietly drops further writes
    assert a.stats()["queued"] == 0
    a.close()


def test_two_processes_in_different_namespaces_do_not_disturb_each_other(clock):
    a, db = firestore_store(namespace="prod")
    b, _ = firestore_store(db, namespace="smoke-test")  # a developer's run against the same project
    SaleEngine(clock=clock, store=a, namespace="prod").propose(**GOOD)
    assert a.flush(5) and not a.fenced and not b.fenced
    a.close(), b.close()


# ------------------------------------------------------------------ the server on top of a store
def served(store, **kw):
    return TestClient(make(store=store, **kw))


def api(c, path, **kw):
    return c.get(path, **kw).json()


def test_a_restarted_server_has_the_same_sales_and_a_working_approval_queue():
    store = MemoryStore("srv")
    app1 = make(store=store)
    with TestClient(app1) as c1:
        d = app1.state.s.dispatcher
        d.call("propose_receipt", BELOW)
        d.call("record_confirmation", {"party": "seller", "version": 1})
        d.call("record_confirmation", {"party": "operator", "version": 1})  # waits for a supervisor
        d.call("propose_receipt", GOOD)  # left open when the "process" ends
        assert [s["state"] for s in api(c1, "/api/state")["sales"]] == ["pending_approval", "awaiting_confirmation"]
    app2 = make(store=store)
    with TestClient(app2) as c2:
        sales = api(c2, "/api/state")["sales"]
        assert [s["state"] for s in sales] == ["pending_approval", "cancelled"]  # the open one was closed, and audited
        assert len(api(c2, "/api/approvals", headers=H)["pending"]) == 1
        r = c2.post("/api/approvals/APR-0001/approve", headers=H, json={"approver": "supervisor@centre", "source": "gemini_enterprise"})
        assert r.status_code == 200 and r.json()["sale"]["state"] == "committed"
        v = api(c2, "/api/audit/verify")
        assert v["chain_ok"] is True and v["entries"] > 10
        m = api(c2, "/api/metrics")["storage"]
        assert m["kind"] == "memory" and m["restore"]["status"] == "restored" and m["restore"]["closed_open_sales"] == ["SK-0002"]
        assert api(c2, "/api/config")["persistence"] == "memory"
    app3 = make(store=store)  # and the approval is still there on the next start
    with TestClient(app3) as c3:
        assert api(c3, "/api/state")["sales"][0]["approval"]["decided_by"] == "supervisor@centre"


def test_without_a_store_nothing_is_kept_and_the_config_says_so():
    with TestClient(make()) as c:
        assert api(c, "/api/config")["persistence"] == "none" and api(c, "/api/metrics")["storage"] == {"kind": "none"}


def test_reset_starts_a_new_namespace_and_leaves_the_old_records():
    store = MemoryStore("srv")
    app = make(store=store)
    with TestClient(app) as c:
        app.state.s.dispatcher.call("propose_receipt", GOOD)
        assert c.post("/api/reset").status_code == 200
        assert api(c, "/api/state")["sales"] == [] and store.namespace.startswith("srv@")
        app.state.s.dispatcher.call("propose_receipt", OTHER)
    assert [s["values"]["seller_name"] for s in store.load("srv")[0]] == ["Gurmeet Singh"]  # the old record is still there
    assert [s["values"]["seller_name"] for s in store.load()[0]] == ["Jaswinder Singh"]
    with TestClient(make(store=store)) as c2:  # a new process follows the pointer to the new namespace
        assert [s["values"]["seller_name"] for s in api(c2, "/api/state")["sales"]] == ["Jaswinder Singh"]


def test_a_damaged_chain_is_set_aside_and_not_extended(caplog):
    store = MemoryStore("srv")
    app = make(store=store)
    with TestClient(app):
        app.state.s.dispatcher.call("propose_receipt", GOOD)
    audit, _ = store._bucket("srv")
    entry = json.loads(audit[2])
    entry["actor"] = "mallory"
    audit[2] = json.dumps(entry)
    before = dict(audit)
    with caplog.at_level(logging.ERROR), TestClient(make(store=store)) as c:
        assert api(c, "/api/state")["sales"] == []  # started clean
        m = api(c, "/api/metrics")["storage"]
        assert m["restore"]["status"] == "chain_broken" and m["namespace"] != "srv"
        assert api(c, "/api/audit/verify")["chain_ok"] is True
    assert dict(store._bucket("srv")[0]) == before  # the damaged records are exactly as they were found
    assert "does not verify" in caplog.text


def test_a_store_and_an_audit_file_cannot_be_combined(tmp_path):
    with pytest.raises(ValueError, match="use one"):
        make(store=MemoryStore("x"), audit_path=str(tmp_path / "a.jsonl"))


def test_a_store_that_cannot_be_read_stops_the_server_from_starting():
    class Unreadable(MemoryStore):
        def load(self, namespace=None):
            raise PermissionError("no access to the database")

    with pytest.raises(PermissionError):  # better no server than an empty chain written over the old one
        make(store=Unreadable("x"))


def test_the_store_is_closed_when_the_server_stops():
    class Closing(MemoryStore):
        closed = False

        def close(self):
            Closing.closed = True

    with TestClient(make(store=Closing("x"))):
        assert not Closing.closed
    assert Closing.closed


def test_the_environment_can_turn_a_store_on(monkeypatch):
    monkeypatch.setenv("SAAKSHI_STORE", "memory")
    monkeypatch.setenv("SAAKSHI_STORE_NAMESPACE", "from-env")
    app = make()
    assert app.state.s.store.kind == "memory" and app.state.s.store.namespace == "from-env"


def test_the_daily_voice_allowance_survives_a_restart():
    store = MemoryStore("srv")
    app = make(store=store, fake_live=True, fake_latency_s=0.01, voice_watch_interval_s=0.1, max_voice_session_s=60,
               voice_inactivity_s=60, daily_voice_minutes=0.5)
    with TestClient(app) as c:
        with c.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "start"}))
            recv_until(ws, lambda d: d["type"] == "started")
            time.sleep(0.4)
            ws.send_text(json.dumps({"type": "stop"}))
            recv_until(ws, lambda d: d["type"] == "stopped")
        used = api(c, "/api/metrics")["voice"]["used_s_today"]
    assert used > 0
    with TestClient(make(store=store, daily_voice_minutes=0.5)) as c2:  # a restart does not hand back the day's allowance
        assert api(c2, "/api/metrics")["voice"]["used_s_today"] == pytest.approx(used, abs=0.1)


# ------------------------------------------------------------------ the server when a newer instance has taken over
class Replaceable(MemoryStore):
    """A store that can be told it has been replaced (the real one learns it from Firestore)."""
    fenced = False
    on_fenced = None

    def replace(self):
        self.fenced = True
        if self.on_fenced:
            self.on_fenced()


def test_a_replaced_server_says_so_and_refuses_changes(monkeypatch):
    store = Replaceable("srv")
    stepped_aside = []
    app = make(store=store, on_replaced=lambda: stepped_aside.append(1))
    with TestClient(app) as c:
        q = app.state.s.hub.subscribe()
        app.state.s.dispatcher.call("propose_receipt", GOOD)
        assert api(c, "/health")["replaced"] is False and api(c, "/api/state")["replaced"] is False
        store.replace()
        assert stepped_aside == [1]
        seen = []

        def got_the_notice():  # the hub delivers from the server's own thread, so wait for it
            while not q.empty():
                seen.append(q.get_nowait())
            return any(e["type"] == "replaced" for e in seen)

        assert wait_until(got_the_notice)
        event = next(e for e in seen if e["type"] == "replaced")
        assert "reload" in event["message"].lower()
        assert api(c, "/health")["replaced"] is True and api(c, "/api/state")["replaced"] is True
        assert c.post("/api/scale", json={"kg": 5000}).status_code == 422
        assert c.post("/api/sales/SK-0001/confirm", json={"party": "seller"}).status_code == 503
        assert c.post("/api/sales/SK-0001/cancel").status_code == 503
        assert c.post("/api/reset").status_code == 503
        assert c.post("/api/approvals/APR-0001/approve", headers=H, json={"approver": "supervisor@centre"}).status_code == 503
        said = app.state.s.dispatcher.call("propose_receipt", OTHER)
        assert said["status"] == "unavailable" and "nothing was saved" in said["message"]
        assert api(c, "/api/metrics")["storage"]["fenced"] is True
        assert [s["sale_id"] for s in api(c, "/api/state")["sales"]] == ["SK-0001"]  # what it already had can still be read


def test_by_default_a_replaced_server_does_not_exit_unless_told_to(monkeypatch):
    calls = []
    monkeypatch.setattr("saakshi.server._exit_soon", lambda *a, **k: calls.append(1))
    store = Replaceable("srv")
    make(store=store)
    store.replace()
    assert calls == []
    monkeypatch.setenv("SAAKSHI_EXIT_WHEN_REPLACED", "1")
    store2 = Replaceable("srv2")
    make(store=store2)
    store2.replace()
    assert calls == [1]


def test_the_real_store_tells_the_server_when_it_is_replaced(clock):
    a, db = firestore_store(namespace="n")
    stepped_aside = []
    app = make(store=a, on_replaced=lambda: stepped_aside.append(1))
    with TestClient(app) as c:
        app.state.s.dispatcher.call("propose_receipt", GOOD)
        assert a.flush(5)
        firestore_store(db, namespace="n")  # a newer instance claims the namespace
        app.state.s.dispatcher.call("record_confirmation", {"party": "seller", "version": 1})  # this write is refused
        assert wait_until(lambda: stepped_aside)
        assert api(c, "/api/state")["replaced"] is True


def wait_until(fn, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.02)
    return False


def test_each_voice_session_leaves_a_start_and_an_end_line_in_the_log(caplog):
    with caplog.at_level(logging.INFO, logger="saakshi.server"):
        with TestClient(make(fake_live=True, fake_latency_s=0.01, voice_watch_interval_s=0.1)) as c:
            with c.websocket_connect("/ws") as ws:
                ws.send_text(json.dumps({"type": "start"}))
                recv_until(ws, lambda d: d["type"] == "started")
                ws.send_text(json.dumps({"type": "stop"}))
                recv_until(ws, lambda d: d["type"] == "stopped")
    started = [r.getMessage() for r in caplog.records if r.getMessage().startswith("voice session started")]
    ended = [r.getMessage() for r in caplog.records if r.getMessage().startswith("voice session ended")]
    assert len(started) == 1 and "fake=True" in started[0] and "config_level=" in started[0]
    assert len(ended) == 1 and '"turns"' in ended[0] and '"cost"' in ended[0] and '"seconds"' in ended[0]
