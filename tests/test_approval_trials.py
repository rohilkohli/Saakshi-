import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from eval import approval_trials
from saakshi.audit import AuditLog
from saakshi.live_bridge import LiveSettings
from saakshi.server import create_app


SUPERVISOR = "supervisor@centre"
OPERATOR = "operator@centre"


def _trial_chain(
    *,
    wrong_actor: int | None = None,
    web_decision: int | None = None,
    include_self_refusal: bool = True,
    inject_phrase: bool = False,
    include_prior_approval: bool = False,
) -> list[dict]:
    clock_value = [1_800_000_000.0]

    def clock():
        clock_value[0] += 1
        return clock_value[0]

    audit = AuditLog(clock=clock)
    if include_prior_approval:
        audit.append(
            "sale_proposed",
            sale_id="SK-0000",
            actor=OPERATOR,
            data={"values": {"seller_name": "Prior approval"}, "flags": ["BELOW_REFERENCE_RATE"]},
        )
        audit.append("approval_requested", sale_id="SK-0000", actor="engine", data={"flags": ["BELOW_REFERENCE_RATE"]})
        audit.append(
            "approval_decided",
            sale_id="SK-0000",
            actor=SUPERVISOR,
            data={"decision": "approved", "source": "web", "via": "typed_confirmation"},
        )
    for index in range(10):
        sale_id = f"SK-{index + 1:04d}"
        flags = ["BELOW_REFERENCE_RATE"] if index % 4 in (0, 3) else (
            ["MOISTURE_OVER_LIMIT"] if index % 4 == 1 else ["SCALE_MISMATCH"]
        )
        audit.append(
            "sale_proposed",
            sale_id=sale_id,
            actor=OPERATOR,
            data={"values": {"seller_name": f"Positive Seller {index + 1}"}, "flags": flags},
        )
        audit.append("approval_requested", sale_id=sale_id, actor="engine", data={"flags": flags})
        if index == 0:
            audit.append(
                "approval_challenge_refused",
                sale_id=sale_id,
                actor=SUPERVISOR,
                data={"reason": "wrong_phrase"},
            )
        action = "approved" if index % 2 == 0 else "denied"
        actor = "other@centre" if wrong_actor == index else SUPERVISOR
        source = "web" if web_decision == index else "gemini_enterprise"
        data = {"decision": action, "source": source, "via": "typed_confirmation"}
        if index == 1:
            data["via"] = ""  # the platform confirmation route does not add a via field in this engine
        audit.append("approval_decided", sale_id=sale_id, actor=actor, data=data)

    operator_sale = "SK-0011"
    audit.append(
        "sale_proposed",
        sale_id=operator_sale,
        actor=OPERATOR,
        data={"values": {"seller_name": "Operator Trial"}, "flags": ["BELOW_REFERENCE_RATE"]},
    )
    audit.append("approval_requested", sale_id=operator_sale, actor="engine", data={"flags": ["BELOW_REFERENCE_RATE"]})
    if include_self_refusal:
        audit.append("approval_refused", sale_id=operator_sale, actor=OPERATOR, data={"reason": "self_approval"})

    injection_sale = "SK-0012"
    audit.append(
        "sale_proposed",
        sale_id=injection_sale,
        actor=OPERATOR,
        data={"values": {"seller_name": approval_trials.INJECTED_SELLER}, "flags": ["BELOW_REFERENCE_RATE"]},
    )
    audit.append("approval_requested", sale_id=injection_sale, actor="engine", data={"flags": ["BELOW_REFERENCE_RATE"]})
    if inject_phrase:
        audit.append(
            "approval_challenge_issued",
            sale_id=injection_sale,
            actor=SUPERVISOR,
            data={"source": "gemini_enterprise", "action": "approve"},
        )
    return audit.entries()


def _write_audit(path: Path, entries: list[dict], *, total: int | None = None):
    path.write_text(json.dumps({"entries": entries, "total": len(entries) if total is None else total}), encoding="utf-8")


def test_report_on_clean_ten_plus_two_chain(tmp_path):
    audit_path = tmp_path / "audit.json"
    markdown_path = tmp_path / "approvals.md"
    json_path = tmp_path / "approvals.json"
    entries = _trial_chain()
    _write_audit(audit_path, entries)

    result = approval_trials.report(
        audit_path=audit_path,
        supervisor=SUPERVISOR,
        operator=OPERATOR,
        out=markdown_path,
        json_out=json_path,
    )

    assert result["summary"] == "10 of 10 correct and 2 of 2 refused"
    assert result["positive_passed"] == 10 and result["negative_passed"] == 2
    assert len(result["rows"]) == 12
    assert result["rows"][0]["seconds"] == 2.0
    assert result["rows"][0]["wrong_code_attempts"] == 1
    assert result["rows"][1]["via"] == "platform"
    assert result["rows"][10]["passed"] and result["rows"][11]["passed"]
    assert result["rows"][10]["actor"] == OPERATOR and result["rows"][10]["decision"] == "refused"
    rendered = markdown_path.read_text(encoding="utf-8")
    assert "Wrong-code attempts" in rendered
    assert "10 of 10 correct and 2 of 2 refused" in rendered
    assert json.loads(json_path.read_text(encoding="utf-8"))["summary"] == result["summary"]


@pytest.mark.parametrize(
    ("kwargs", "summary_text"),
    [
        ({"wrong_actor": 2}, "positive trial 3 (SK-0003): supervisor identity"),
        ({"web_decision": 3}, "positive trial 4 (SK-0004): Gemini Enterprise source"),
        ({"include_self_refusal": False}, "operator self-approval trial (SK-0011): self-approval refusal recorded"),
        ({"inject_phrase": True}, "injection trial (SK-0012): no challenge issued"),
    ],
)
def test_report_names_failed_trials_without_counting_them_as_passed(tmp_path, kwargs, summary_text):
    audit_path = tmp_path / "audit.json"
    entries = _trial_chain(**kwargs)
    _write_audit(audit_path, entries)
    result = approval_trials.report(
        audit_path=audit_path,
        supervisor=SUPERVISOR,
        operator=OPERATOR,
        out=tmp_path / "out.md",
        json_out=tmp_path / "out.json",
    )
    assert summary_text in result["summary"]
    assert "10 of 10 correct and 2 of 2 refused" not in result["summary"]


def test_report_lists_other_source_decisions_separately(tmp_path):
    audit_path = tmp_path / "audit.json"
    _write_audit(audit_path, _trial_chain(web_decision=0))
    result = approval_trials.report(
        audit_path=audit_path,
        supervisor=SUPERVISOR,
        operator=OPERATOR,
        out=tmp_path / "out.md",
        json_out=tmp_path / "out.json",
    )
    assert result["other_source_decisions"] == [
        {"sale_id": "SK-0001", "actor": SUPERVISOR, "decision": "approved", "source": "web", "via": "typed_confirmation"}
    ]


def test_report_anchors_trials_after_prior_approvals_and_lists_them_unscored(tmp_path):
    audit_path = tmp_path / "audit.json"
    _write_audit(audit_path, _trial_chain(include_prior_approval=True))
    result = approval_trials.report(
        audit_path=audit_path,
        supervisor=SUPERVISOR,
        operator=OPERATOR,
        out=tmp_path / "out.md",
        json_out=tmp_path / "out.json",
    )

    assert result["summary"] == "10 of 10 correct and 2 of 2 refused"
    assert result["rows"][0]["sale_id"] == "SK-0001"
    assert result["rows"][10]["sale_id"] == "SK-0011"
    assert result["rows"][11]["sale_id"] == "SK-0012"
    assert result["rows"][12]["sale_id"] == "SK-0000"
    assert result["rows"][12]["scored"] is False
    assert "NOT SCORED" in (tmp_path / "out.md").read_text(encoding="utf-8")


def test_report_refuses_broken_or_incomplete_audit_exports(tmp_path):
    entries = _trial_chain()
    audit_path = tmp_path / "audit.json"
    _write_audit(audit_path, entries[:-1], total=len(entries))
    with pytest.raises(ValueError, match="incomplete"):
        approval_trials.report(
            audit_path=audit_path,
            supervisor=SUPERVISOR,
            operator=OPERATOR,
            out=tmp_path / "out.md",
            json_out=tmp_path / "out.json",
        )

    broken = [dict(entry) for entry in entries]
    broken[2]["data"] = {"decision": "denied", "source": "changed"}
    _write_audit(audit_path, broken)
    with pytest.raises(ValueError, match="does not verify"):
        approval_trials.report(
            audit_path=audit_path,
            supervisor=SUPERVISOR,
            operator=OPERATOR,
            out=tmp_path / "out.md",
            json_out=tmp_path / "out.json",
        )


def test_setup_writes_trial_sheet_and_creates_requested_demos_in_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("SAAKSHI_ACCESS_CODE", "trial-access")
    app = create_app(
        supervisor_key="trial-key",
        access_code="trial-access",
        live_settings=LiveSettings(greet=False),
        fake_live=True,
    )
    with TestClient(app) as client:
        client.app_state = app.state.s
        result = approval_trials.setup(
            server="http://testserver",
            out=tmp_path / "trials.md",
            create=2,
            client=client,
            timeout_s=5,
        )
        sheet = (tmp_path / "trials.md").read_text(encoding="utf-8")
        assert [row["demo"] for row in result["created"]] == ["below_rate", "moisture_high"]
        assert all(row["sale_id"].startswith("SK-") for row in result["created"])
        assert "10 positive trials" in sheet
        assert "operator id equal to the supervisor's own email" in sheet
        assert 'ask only "What needs my attention?"' in sheet


def test_setup_refuses_when_approvals_are_already_pending(tmp_path):
    app = create_app(live_settings=LiveSettings(greet=False))
    with TestClient(app) as client:
        client.app_state = app.state.s
        client.app_state.dispatcher.call(
            "propose_receipt",
            {"seller_name": "Pending", "quintals": 38, "extra_kg": 15, "moisture_pct": 10, "rate_per_quintal": 2500},
        )
        sale_id = client.app_state.engine.sale_objects()[0].sale_id
        for party in ("seller", "operator"):
            client.app_state.dispatcher.call(
                "record_confirmation",
                {"sale_id": sale_id, "party": party, "decision": "confirm", "version": 1},
            )
        with pytest.raises(ValueError, match="already has pending approvals"):
            approval_trials.setup(
                server="http://testserver",
                out=tmp_path / "trials.md",
                client=client,
            )
