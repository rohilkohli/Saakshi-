import csv
import json

import pytest

from eval.analyze import load_runs
from eval.human_import import import_human
from saakshi.audit import AuditLog


KEY_FIELDS = [
    "card_id",
    "scenario_id",
    "pair",
    "operator_person",
    "seller_person",
    "language",
    "noise_label",
    "total_kg",
    "moisture_pct",
    "rate_per_quintal",
    "seller_name",
    "violation",
    "self_correct",
]
SCORE_FIELDS = [
    "card_id",
    "sale_id",
    "operator_person",
    "seller_person",
    "language",
    "noise_label",
    "noise_dba",
    "how_confirmed_seller",
    "how_confirmed_operator",
    "restarted",
    "notes",
]


def _write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _key_row(card_id="P1-S001"):
    return {
        "card_id": card_id,
        "scenario_id": f"H-{card_id}",
        "pair": "1",
        "operator_person": "P1",
        "seller_person": "P2",
        "language": "hi",
        "noise_label": "quiet",
        "total_kg": "5240",
        "moisture_pct": "11",
        "rate_per_quintal": "2585",
        "seller_name": "Gurmeet Singh",
        "violation": "none",
        "self_correct": "no",
    }


def _score_row(card_id="P1-S001", sale_id="SK-0001"):
    return {
        "card_id": card_id,
        "sale_id": sale_id,
        "operator_person": "P1",
        "seller_person": "P2",
        "language": "hi",
        "noise_label": "market_recorded",
        "noise_dba": "67.5",
        "how_confirmed_seller": "voice",
        "how_confirmed_operator": "tap",
        "restarted": "no",
        "notes": "headset, 15 cm",
    }


def _audit_entries(*, invalid_confirmation_timestamp=False, invalid_commit_version=False):
    times = iter(range(100, 120))

    def clock():
        value = next(times)
        if invalid_confirmation_timestamp and value == 107:
            return float("nan")
        return float(value)

    audit = AuditLog(clock=clock)
    first_values = {
        "seller_name": "Gurmeet Singh",
        "total_kg": "5240",
        "moisture_pct": "11",
        "rate_per_quintal": "2535",
    }
    final_values = {**first_values, "rate_per_quintal": "2585"}
    audit.append("sale_proposed", sale_id="SK-0001", data={"version": 1, "values": first_values})
    audit.append("readback_issued", sale_id="SK-0001", data={"version": 1})
    audit.append("readback_spoken", sale_id="SK-0001", data={"version": 1, "at": 101.5})
    audit.append(
        "confirmation_recorded",
        sale_id="SK-0001",
        data={"party": "seller", "version": 1, "decision": "confirm", "method": "voice", "at": 105},
    )
    audit.append(
        "sale_corrected",
        sale_id="SK-0001",
        data={"version": 2, "after": final_values, "before": first_values},
    )
    audit.append("readback_issued", sale_id="SK-0001", data={"version": 2})
    audit.append("readback_spoken", sale_id="SK-0001", data={"version": 2, "at": 108})
    audit.append(
        "confirmation_recorded",
        sale_id="SK-0001",
        data={
            "party": "seller",
            "version": 2,
            "decision": "confirm",
            "method": "voice",
            "at": "invalid" if invalid_confirmation_timestamp else 109,
        },
    )
    audit.append(
        "confirmation_recorded",
        sale_id="SK-0001",
        data={"party": "operator", "version": 2, "decision": "confirm", "method": "tap", "at": 111},
    )
    audit.append("both_confirmed", sale_id="SK-0001", data={"version": 2})
    audit.append(
        "receipt_committed",
        sale_id="SK-0001",
        data={"version": 3 if invalid_commit_version else 2, "values": final_values},
    )
    return audit.entries()


def _fixture(
    tmp_path,
    *,
    score_rows=None,
    key_rows=None,
    total=None,
    tamper=False,
    invalid_confirmation_timestamp=False,
    invalid_commit_version=False,
):
    key_path = tmp_path / "key.csv"
    scores_path = tmp_path / "scores.csv"
    audit_path = tmp_path / "audit.json"
    _write_csv(key_path, KEY_FIELDS, key_rows or [_key_row()])
    _write_csv(scores_path, SCORE_FIELDS, score_rows or [_score_row()])
    entries = _audit_entries(
        invalid_confirmation_timestamp=invalid_confirmation_timestamp,
        invalid_commit_version=invalid_commit_version,
    )
    if tamper:
        entries[0]["data"]["values"]["rate_per_quintal"] = "1"
    audit_path.write_text(
        json.dumps({"entries": entries, "total": len(entries) if total is None else total}),
        encoding="utf-8",
    )
    return key_path, scores_path, audit_path


def test_import_builds_run_fields_and_uses_current_and_total_timing(tmp_path):
    key, scores, audit = _fixture(tmp_path)
    output = tmp_path / "runs.jsonl"

    runs = import_human(key_path=key, scores_path=scores, audit_path=audit, out=output)
    assert len(runs) == 1
    run = load_runs(output)[0]
    assert run.protocol == "closed_loop" and run.final_state == "committed"
    assert run.truth["total_kg"] == 5240 and run.truth["rate_per_quintal"] == 2585
    assert run.first_proposal["rate_per_quintal"] == "2535"
    assert run.recorded["rate_per_quintal"] == "2585"
    assert run.first_pass_correct is False and run.numeric_correct is True
    assert run.confirmation_time_s == 3 and run.total_confirmation_time_s == 9.5
    assert run.operator_voice == "P1" and run.seller_voice == "P2"
    assert run.noise == "market_recorded" and run.violation == "none"
    assert run.meta == {
        "card_id": "P1-S001",
        "pair": 1,
        "noise_dba": 67.5,
        "microphone_notes": "headset, 15 cm",
        "confirmation_methods": {"seller": "voice", "operator": "tap"},
        "confirmation_methods_audit": {"seller": "voice", "operator": "tap"},
        "restarted": False,
    }


@pytest.mark.parametrize(
    ("fixture_options", "message"),
    [
        ({"score_rows": [_score_row(sale_id="SK-9999")]}, "no matching sale_proposed"),
        (
            {
                "key_rows": [_key_row(), {**_key_row("P1-S002"), "scenario_id": "H-P1-S002"}],
                "score_rows": [_score_row(), _score_row(card_id="P1-S002")],
            },
            "matches more than one card",
        ),
        ({"total": len(_audit_entries()) + 1}, "incomplete"),
        ({"tamper": True}, "does not verify"),
        ({"invalid_confirmation_timestamp": True}, "without a valid timestamp"),
        ({"invalid_commit_version": True}, "mismatched committed version"),
    ],
)
def test_import_refuses_missing_duplicate_or_unverifiable_evidence(tmp_path, fixture_options, message):
    key, scores, audit = _fixture(tmp_path, **fixture_options)

    with pytest.raises(ValueError, match=message):
        import_human(key_path=key, scores_path=scores, audit_path=audit, out=tmp_path / "runs.jsonl")
