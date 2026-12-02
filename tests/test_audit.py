import json

from saakshi.audit import AuditLog, verify_entries


def make(n=5, **kw):
    log = AuditLog(**kw)
    for i in range(n):
        log.append("evt", sale_id="SK-0001", actor="t", data={"i": i, "name": "ਗੁਰਮੀਤ"})
    return log


def test_chain_verifies_and_links():
    log = make()
    assert log.verify() == (True, None)
    es = log.entries()
    assert es[0]["prev_hash"] == "0" * 64
    assert all(es[i]["prev_hash"] == es[i - 1]["hash"] for i in range(1, len(es)))
    assert log.head == es[-1]["hash"]


def test_tampering_is_detected_at_the_right_entry():
    es = make().entries()
    es[2]["data"]["i"] = 99
    assert verify_entries(es) == (False, 2)


def test_deleting_an_entry_is_detected():
    es = make().entries()
    del es[1]
    ok, idx = verify_entries(es)
    assert not ok and idx == 1


def test_reordering_is_detected():
    es = make().entries()
    es[1], es[2] = es[2], es[1]
    assert verify_entries(es)[0] is False


def test_persistence_round_trip_continues_the_chain(tmp_path):
    p = tmp_path / "audit" / "log.jsonl"
    log = make(3, path=p)
    again = AuditLog(path=p)
    assert len(again) == 3 and again.verify() == (True, None)
    again.append("more")
    assert again.verify() == (True, None) and len(AuditLog(path=p)) == 4


def test_file_tampering_is_detected_on_reload(tmp_path):
    p = tmp_path / "log.jsonl"
    make(3, path=p)
    lines = p.read_text(encoding="utf-8").splitlines()
    e = json.loads(lines[1])
    e["actor"] = "someone-else"
    lines[1] = json.dumps(e)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert AuditLog(path=p).verify() == (False, 1)


def test_subscribers_see_entries_and_a_broken_one_does_not_break_the_log():
    log = AuditLog()
    seen = []
    log.subscribe(lambda e: (_ for _ in ()).throw(RuntimeError("boom")))
    log.subscribe(seen.append)
    log.append("x")
    assert len(seen) == 1 and log.verify() == (True, None)


def test_filter_by_sale():
    log = AuditLog()
    log.append("a", sale_id="SK-1")
    log.append("b", sale_id="SK-2")
    assert [e["event"] for e in log.entries("SK-2")] == ["b"]
