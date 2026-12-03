"""The typed two-step supervisor decision: the text rules, then the engine behaviour (single use, expiry, binding, tries, audit)."""
import pytest

from saakshi import approval_challenge as ac
from saakshi.models import SaleState

from conftest import GOOD


# ------------------------------------------------------------------ the text rules
def test_digits_in_any_script_and_odd_dashes_are_normalised():
    assert ac.normalise("  APPROVE   SK‑0007  ४८२१ ") == "approve sk-0007 4821"  # non-breaking hyphen, Devanagari digits
    assert ac.normalise("ਅਪ੍ਰੂਵ SK-੦੦੦੭ ੪੮੨੧").endswith("sk-0007 4821")  # Gurmukhi digits
    assert ac.normalise("APPROVE SK-0007 ٤٨٢١").endswith("4821")  # Arabic-Indic digits


@pytest.mark.parametrize("text", ["approve SK-0007", "sk 7 approve", "Approve sk7", "approve SK–0007 please", "SK-7: approve", "ok to approve (sk-0007)"])
def test_the_sale_can_be_named_loosely(text):
    assert ac.names_sale(text, "SK-0007")


@pytest.mark.parametrize("text", ["approve SK-0070", "approve SK-00071", "approve task-7", "approve 7", "approve the seventh", "approve SK-0008"])
def test_a_different_sale_or_a_bare_number_is_not_the_sale(text):
    assert not ac.names_sale(text, "SK-0007")


@pytest.mark.parametrize("text", [
    "APPROVE SK-0007 4821", "approve sk-0007 4821", "  Approve   SK-7   4821 ", "ok, APPROVE SK-0007, 4821 thanks", "APPROVE SK-0007: 4821",
    "APPROVE SK-0007 ४८२१", "approve SK-0007 4821.",
])
def test_the_exact_phrase_is_found_in_a_longer_message(text):
    assert ac.phrase_in(text, "approve", "SK-0007", "4821")


@pytest.mark.parametrize("text", [
    "APPROVE SK-0007 4822",          # wrong code
    "APPROVE SK-0007 48210",         # code is a prefix of a longer number
    "APPROVE SK-0007 14821",         # code is the tail of a longer number
    "APPROVE SK-00074821",           # glued to the sale number
    "DENY SK-0007 4821",             # the other action
    "APPROVE SK-0008 4821",          # the other sale
    "APPROVE SK-0070 4821",
    "SK-0007 4821",                  # no action word
    "approve 4821",
    "disapprove SK-0007 4821",       # the action word is part of a longer word
])
def test_a_near_miss_is_not_the_phrase(text):
    assert not ac.phrase_in(text, "approve", "SK-0007", "4821")


def test_an_attempt_is_a_message_with_the_sale_and_a_four_digit_number():
    assert ac.looks_like_an_attempt("approve SK-0007 1234", "SK-0007")
    assert not ac.looks_like_an_attempt("approve SK-0007", "SK-0007")
    assert not ac.looks_like_an_attempt("what is the amount? 1234", "SK-0007")
    assert not ac.looks_like_an_attempt("SK-0007 12345", "SK-0007")


@pytest.mark.parametrize("text,action", [
    ("approve SK-0007", "approve"), ("Please approve sk-7, the seller agreed", "approve"), ("SK-0007 ok", "approve"),
    ("deny SK-0007", "deny"), ("reject SK-0007 - below MSP", "deny"), ("SK-0007 no", "deny"),
    ("SK-0007 मंज़ूर", "approve"), ("SK-0007 मंजूर है", "approve"), ("SK-0007 ਮਨਜ਼ੂਰ", "approve"),
    ("SK-0007 नामंज़ूर", "deny"), ("SK-0007 नामंजूर", "deny"), ("SK-0007 ਨਾਮਨਜ਼ੂਰ", "deny"), ("SK-0007 ਰੱਦ", "deny"), ("SK-0007 nahi", "deny"),
])
def test_a_clear_request_passes_step_one(text, action):
    assert ac.check_request(text, action, "SK-0007") is None


@pytest.mark.parametrize("text,action,fragment", [
    ("what is wrong with SK-0007?", "approve", "does not say whether"),
    ("approve it", "approve", "does not name SK-0007"),
    ("approve SK-0008", "approve", "does not name SK-0007"),
    ("approve SK-0007 and deny SK-0008", "approve", "cannot tell"),
    ("do not approve SK-0007", "approve", "cannot tell"),
    ("don't approve SK-0007", "approve", "cannot tell"),
    ("deny SK-0007", "approve", "cannot tell"),  # the model asked for the opposite of what was said
    ("approve SK-0007", "deny", "cannot tell"),
    ("approve SK-0007 nahi", "approve", "cannot tell"),
    ("approve SK-0007", "cancel", "approve or deny"),
])
def test_an_unclear_request_is_refused_with_words_the_supervisor_can_act_on(text, action, fragment):
    why = ac.check_request(text, action, "SK-0007")
    assert why is not None and fragment in why


# ------------------------------------------------------------------ the engine
def pend(engine, good, name="Gurmeet Singh", rate=2500):
    """A flagged sale confirmed by both parties, waiting for a supervisor. Returns (sale_id, approval_id)."""
    engine.propose(**{**good, "seller_name": name, "rate_per_quintal": rate})
    engine.record_confirmation(party="seller", version=1)
    engine.record_confirmation(party="operator", version=1)
    ap = engine.pending_approvals()[-1]["approval"]
    return ap["sale_id"], ap["approval_id"]


def start(engine, aid, sid, action="approve", who="meena@centre", text=None, **kw):
    return engine.request_decision(action=action, approver=who, message=text or f"{action} {sid}", approval_id=aid, source="gemini_enterprise", **kw)


def code_of(res):
    return res.extra["challenge"]["phrase"].rsplit(" ", 1)[1]


def events(engine, name):
    return [e for e in engine.audit.entries() if e["event"] == name]


def test_nothing_is_decided_until_the_phrase_is_typed_back(engine, good):
    sid, aid = pend(engine, good)
    r = start(engine, aid, sid, note="seller agreed to the lower rate")
    assert r.status == "confirmation_needed" and not r.ok and r.next_step == "ask_supervisor_to_type_phrase"
    ch = r.extra["challenge"]
    assert ch["phrase"].startswith(f"APPROVE {sid} ") and len(code_of(r)) == 4 and code_of(r).isdigit() and ch["tries"] == 3
    assert engine.get_sale(sid)["state"] == "pending_approval" and len(engine.pending_approvals()) == 1  # still waiting
    assert "Nothing has been decided" in r.message and "meena@centre" in r.message

    done = engine.confirm_decision(approver="Meena@Centre", message=f"ok {ch['phrase']} thanks", approval_id=aid, source="gemini_enterprise")
    assert done.status == "ok" and done.sale.state is SaleState.COMMITTED and done.sale.receipt is not None
    decided = events(engine, "approval_decided")[0]
    assert decided["actor"] == "Meena@Centre"  # recorded as the platform gave it; matching is case-insensitive
    assert decided["data"]["via"] == "typed_confirmation" and decided["data"]["source"] == "gemini_enterprise"
    assert decided["data"]["note"] == "seller agreed to the lower rate"  # the note given in step one is kept
    issued = events(engine, "approval_challenge_issued")[0]
    assert issued["data"]["action"] == "approve" and "code" not in str(issued) and ch["phrase"] not in str(engine.audit.entries())
    assert engine.audit.verify() == (True, None)


def test_a_typed_denial_works_the_same_way(engine, good):
    sid, aid = pend(engine, good)
    r = start(engine, aid, sid, action="deny", text=f"deny {sid}, below MSP")
    assert r.extra["challenge"]["phrase"].startswith(f"DENY {sid} ")
    done = engine.confirm_decision(approver="meena@centre", message=r.extra["challenge"]["phrase"], approval_id=aid)
    assert done.status == "ok" and done.sale.state is SaleState.DENIED and done.sale.receipt is None


def test_the_phrase_works_once(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    assert engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid).status == "ok"
    again = engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid)
    assert again.status == "already_done" and len(events(engine, "approval_decided")) == 1


def test_the_operator_who_took_the_sale_gets_no_code(engine, good):
    sid, aid = pend(engine, good)
    r = start(engine, aid, sid, who="Operator@Centre")
    assert r.status == "refused" and "operator" in r.message and "challenge" not in r.extra
    assert engine.get_sale(sid)["state"] == "pending_approval" and not events(engine, "approval_challenge_issued")
    assert any(e["data"]["reason"] == "self_approval" for e in events(engine, "approval_refused"))


def test_an_unclear_message_gets_no_code_and_is_written_to_the_audit_log(engine, good):
    sid, aid = pend(engine, good)
    for text in ("what is wrong with it?", f"what is wrong with {sid}?", f"approve {sid} and deny SK-0099", "x" * 1001):
        r = start(engine, aid, sid, text=text)
        assert r.status == "refused" and "challenge" not in r.extra
    assert not events(engine, "approval_challenge_issued")
    assert [e["data"]["reason"] for e in events(engine, "approval_challenge_refused")] == ["intent_not_clear"] * 3 + ["message_too_long"]


def test_refusals_are_written_to_the_audit_log_only_a_few_times(engine, good):
    sid, aid = pend(engine, good)
    for _ in range(40):
        start(engine, aid, sid, text="what is wrong with it?")
    assert len(events(engine, "approval_challenge_refused")) == 5


def test_a_wrong_code_costs_a_try_and_three_burn_the_challenge(engine, good):
    sid, aid = pend(engine, good)
    good_phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    wrong = good_phrase[:-4] + ("0000" if not good_phrase.endswith("0000") else "1111")
    r1 = engine.confirm_decision(approver="meena@centre", message=wrong, approval_id=aid)
    assert r1.status == "refused" and "2 tries left" in r1.message and good_phrase in r1.message
    r2 = engine.confirm_decision(approver="meena@centre", message=wrong, approval_id=aid)
    assert "1 tries left" in r2.message
    r3 = engine.confirm_decision(approver="meena@centre", message=wrong, approval_id=aid)
    assert r3.status == "refused" and "no tries left" in r3.message
    late = engine.confirm_decision(approver="meena@centre", message=good_phrase, approval_id=aid)  # the right phrase, but the challenge is gone
    assert late.status == "wrong_state" and engine.get_sale(sid)["state"] == "pending_approval"
    assert [e["data"]["reason"] for e in events(engine, "approval_challenge_refused")] == ["wrong_phrase", "wrong_phrase", "too_many_tries", "no_open_challenge"]


def test_a_message_that_does_not_look_like_an_attempt_costs_nothing(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    for text in ("hello", "what is the amount?", f"tell me about {sid}"):
        r = engine.confirm_decision(approver="meena@centre", message=text, approval_id=aid)
        assert r.status == "refused" and phrase in r.message
    assert engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid).status == "ok"  # still all three tries


def test_the_other_action_cannot_use_the_code(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid, action="approve").extra["challenge"]["phrase"]
    swapped = phrase.replace("APPROVE", "DENY")
    r = engine.confirm_decision(approver="meena@centre", message=swapped, approval_id=aid)
    assert r.status == "refused" and engine.get_sale(sid)["state"] == "pending_approval"


def test_the_code_expires_after_two_minutes(engine, good, clock):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    clock.advance(119)
    alive = engine.confirm_decision(approver="meena@centre", message="hello", approval_id=aid)
    assert alive.status == "refused" and phrase in alive.message  # still open: it only reminds the supervisor what to type
    clock.advance(2)
    r = engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid)
    assert r.status == "wrong_state" and "expired" in r.message and engine.get_sale(sid)["state"] == "pending_approval"


def test_asking_again_replaces_the_code(engine, good):
    sid, aid = pend(engine, good)
    first = start(engine, aid, sid).extra["challenge"]["phrase"]
    for _ in range(30):  # a fresh code is random; keep asking until it differs, so the check below is meaningful
        second = start(engine, aid, sid).extra["challenge"]["phrase"]
        if second != first:
            break
    assert second != first
    assert engine.confirm_decision(approver="meena@centre", message=first, approval_id=aid).status == "refused"
    assert engine.confirm_decision(approver="meena@centre", message=second, approval_id=aid).status == "ok"


def test_only_the_supervisor_who_asked_can_type_it(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    r = engine.confirm_decision(approver="lal@centre", message=phrase, approval_id=aid)
    assert r.status == "refused" and "started by someone else" in r.message
    assert engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid).status == "ok"


def test_a_long_message_cannot_confirm_even_if_it_holds_the_phrase(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    transcript = ("Assistant: please type exactly: " + phrase + "\n" + "filler " * 60)
    r = engine.confirm_decision(approver="meena@centre", message=transcript, approval_id=aid)
    assert r.status == "refused" and "too long" in r.message and engine.get_sale(sid)["state"] == "pending_approval"
    assert engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid).status == "ok"  # no try was lost


def test_a_changed_sale_voids_the_code(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    engine.sale_objects()[0].version += 1  # stands in for any change to what is being approved
    r = engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid)
    assert r.status == "stale_version" and engine.get_sale(sid)["state"] == "pending_approval"


def test_a_decision_made_another_way_closes_the_open_code(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    assert engine.deny(approver="lal@centre", approval_id=aid, source="web").status == "ok"
    r = engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid)
    assert r.status == "already_done" and engine.get_sale(sid)["state"] == "denied"


def test_a_cancelled_sale_cannot_be_confirmed(engine, good):
    sid, aid = pend(engine, good)
    phrase = start(engine, aid, sid).extra["challenge"]["phrase"]
    engine.cancel(sid, reason="seller left")
    r = engine.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid)
    assert r.status == "wrong_state" and engine.get_sale(sid)["state"] == "cancelled"


def test_confirming_without_asking_first_does_nothing(engine, good):
    sid, aid = pend(engine, good)
    r = engine.confirm_decision(approver="meena@centre", message=f"APPROVE {sid} 1234", approval_id=aid)
    assert r.status == "wrong_state" and "no open confirmation" in r.message and engine.get_sale(sid)["state"] == "pending_approval"


def test_an_unknown_approval_id_never_falls_back_to_the_latest_pending_sale(engine, good):
    """Regression: a mistyped approval id used to decide the most recent pending sale."""
    sid, aid = pend(engine, good)
    for r in (engine.approve(approver="meena@centre", approval_id="APR-9999"), engine.deny(approver="meena@centre", approval_id="APR-9999"),
              engine.request_decision(action="approve", approver="meena@centre", message=f"approve {sid}", approval_id="APR-9999"),
              engine.confirm_decision(approver="meena@centre", message=f"APPROVE {sid} 1234", approval_id="APR-9999")):
        assert r.status == "not_found" and "APR-9999" in r.message
    assert engine.get_sale(sid)["state"] == "pending_approval"
    assert engine.approve(approver="meena@centre", sale_id=sid).status == "ok"  # by sale id (or by nothing, meaning "the latest") still works


def test_two_pending_sales_have_independent_codes(engine, good, clock):
    sid1, aid1 = pend(engine, good)
    clock.advance(400)  # past the duplicate-sale window
    sid2, aid2 = pend(engine, good, name="Harpreet Kaur", rate=2400)
    p1 = start(engine, aid1, sid1).extra["challenge"]["phrase"]
    p2 = start(engine, aid2, sid2, action="deny").extra["challenge"]["phrase"]
    assert engine.confirm_decision(approver="meena@centre", message=p1, approval_id=aid2).status == "refused"  # one sale's phrase for the other
    assert engine.confirm_decision(approver="meena@centre", message=p2, approval_id=aid2).sale.state is SaleState.DENIED
    assert engine.confirm_decision(approver="meena@centre", message=p1, approval_id=aid1).sale.state is SaleState.COMMITTED


def test_the_time_limit_can_be_set(clock):
    from saakshi.engine import SaleEngine
    e = SaleEngine(clock=clock, operator_id="operator@centre", challenge_ttl_s=10)
    sid, aid = pend(e, dict(GOOD))
    phrase = start(e, aid, sid).extra["challenge"]["phrase"]
    clock.advance(11)
    assert e.confirm_decision(approver="meena@centre", message=phrase, approval_id=aid).status == "wrong_state"


def test_the_number_of_codes_asked_for_one_sale_is_capped(engine, good):
    sid, aid = pend(engine, good)
    answers = [start(engine, aid, sid).status for _ in range(12)]
    assert answers == ["confirmation_needed"] * 10 + ["refused"] * 2
    assert len(events(engine, "approval_challenge_issued")) == 10
    last = start(engine, aid, sid)
    assert "supervisor panel" in last.message and last.next_step == "use_supervisor_panel"
    assert engine.approve(approver="meena@centre", approval_id=aid).status == "ok"  # the panel (the direct path) still works
