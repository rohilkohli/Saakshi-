"""Import scored volunteer sessions using their card key and the verified audit log."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from eval.analyze import Run, save_runs
from saakshi.audit import verify_entries

KEY_FIELDS = {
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
}
SCORE_FIELDS = {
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
}
_PEOPLE = {f"P{i}" for i in range(1, 7)}
_LANGUAGES = {"hi", "pa", "hinglish"}
_VIOLATIONS = {"none", "below_rate", "moisture", "scale"}


def _read_csv(path: str | Path, required: set[str], label: str) -> list[dict[str, str]]:
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise ValueError(f"{label} CSV is missing its header.")
            missing = required - set(reader.fieldnames)
            if missing:
                raise ValueError(f"{label} CSV is missing columns: {', '.join(sorted(missing))}.")
            return [dict(row) for row in reader]
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ValueError(f"Could not read {label} CSV: {exc}") from exc


def _required(row: dict[str, str], field: str, label: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} is missing {field}.")
    return value.strip()


def _optional(row: dict[str, str], field: str, label: str) -> str:
    value = row.get(field)
    if not isinstance(value, str):
        raise ValueError(f"{label} has an incomplete {field} field.")
    return value.strip()


def _number(row: dict[str, str], field: str, label: str, *, integer: bool = False) -> int | float:
    value = _required(row, field, label)
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"{label} has an invalid {field} value.") from exc
    if not number.is_finite() or number < 0 or (integer and number != number.to_integral_value()):
        raise ValueError(f"{label} has an invalid {field} value.")
    return int(number) if integer else float(number)


def _read_key(path: str | Path) -> dict[str, dict[str, Any]]:
    rows = _read_csv(path, KEY_FIELDS, "Key")
    key: dict[str, dict[str, Any]] = {}
    for row_number, row in enumerate(rows, 2):
        label = f"Key row {row_number}"
        card_id = _required(row, "card_id", label)
        if card_id in key:
            raise ValueError(f"Key contains duplicate card id {card_id}.")
        operator = _required(row, "operator_person", label)
        seller = _required(row, "seller_person", label)
        language = _required(row, "language", label)
        violation = _required(row, "violation", label)
        self_correct = _required(row, "self_correct", label).lower()
        if operator not in _PEOPLE or seller not in _PEOPLE or operator == seller:
            raise ValueError(f"{label} must use distinct anonymous P1-P6 participant ids.")
        if language not in _LANGUAGES or violation not in _VIOLATIONS or self_correct not in {"yes", "no"}:
            raise ValueError(f"{label} has an unsupported language, violation, or self_correct value.")
        seller_name = _required(row, "seller_name", label)
        key[card_id] = {
            "card_id": card_id,
            "scenario_id": _required(row, "scenario_id", label),
            "pair": int(_number(row, "pair", label, integer=True)),
            "operator_person": operator,
            "seller_person": seller,
            "language": language,
            "noise_label": _required(row, "noise_label", label),
            "truth": {
                "total_kg": _number(row, "total_kg", label, integer=True),
                "moisture_pct": _number(row, "moisture_pct", label),
                "rate_per_quintal": _number(row, "rate_per_quintal", label, integer=True),
                "seller_name": seller_name,
            },
            "violation": violation,
            "self_correct": self_correct == "yes",
        }
    return key


def _read_audit(path: str | Path) -> list[dict[str, Any]]:
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read audit export: {exc}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("entries"), list):
        raise ValueError("Audit export must be an object with an entries array.")
    entries = document["entries"]
    total = document.get("total")
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise ValueError("Audit export must include a non-negative integer total.")
    if len(entries) < total:
        raise ValueError(f"Audit export is incomplete: received {len(entries)} of {total} entries.")
    if len(entries) > total:
        raise ValueError(f"Audit export is inconsistent: received {len(entries)} entries but total is {total}.")
    if any(not isinstance(entry, dict) for entry in entries):
        raise ValueError("Audit export contains a malformed entry.")
    valid, bad_index = verify_entries(entries)
    if not valid:
        raise ValueError(f"Audit chain does not verify at entry {bad_index}.")
    return entries


def _entry_time(entry: dict[str, Any], *, fallback: Any = None) -> float | None:
    value = entry.get("ts") if fallback is None else fallback
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return None
    return float(value)


def _event_time(entry: dict[str, Any], data: dict[str, Any]) -> float | None:
    event_time = _entry_time({"ts": data.get("at")})
    return event_time if event_time is not None else _entry_time(entry)


def _version(data: dict[str, Any], default: int, sale_id: str) -> int:
    value = data.get("version", default)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"Sale {sale_id} has an invalid audit version.")
    return value


def _sale_run(card: dict[str, Any], score: dict[str, str], entries: list[dict[str, Any]]) -> Run:
    sale_id = _required(score, "sale_id", f"Card {card['card_id']}").upper()
    sale_entries = [
        entry for entry in entries
        if isinstance(entry.get("sale_id"), str) and entry["sale_id"].upper() == sale_id
    ]
    proposed = [
        entry for entry in sale_entries
        if entry.get("event") == "sale_proposed" and isinstance(entry.get("data"), dict)
    ]
    if not proposed:
        raise ValueError(f"Card {card['card_id']} has no matching sale_proposed audit entry for {sale_id}.")
    first_values = proposed[0]["data"].get("values")
    if not isinstance(first_values, dict):
        raise ValueError(f"Sale {sale_id} has a malformed first proposal.")

    version = 0
    version_values: dict[str, Any] | None = None
    committed_values: dict[str, Any] | None = None
    pending_values: dict[str, Any] | None = None
    final_state = "no_sale"
    corrections = 0
    rejections = 0
    approval_requested = False
    readbacks_issued: dict[int, list[float]] = defaultdict(list)
    readbacks_spoken: dict[int, list[float]] = defaultdict(list)
    confirms: dict[str, tuple[dict[str, Any], float | None]] = {}

    for entry in sale_entries:
        event = entry.get("event")
        data = entry.get("data")
        if not isinstance(data, dict):
            continue
        if event == "sale_proposed":
            version = _version(data, 1, sale_id)
            if version != 1:
                raise ValueError(f"Sale {sale_id} has an invalid initial audit version.")
            confirms.clear()
            version_values = data.get("values") if isinstance(data.get("values"), dict) else None
            final_state = "awaiting_confirmation"
        elif event == "sale_corrected":
            corrections += 1
            corrected_version = _version(data, version + 1, sale_id)
            if corrected_version != version + 1:
                raise ValueError(f"Sale {sale_id} has a broken correction version sequence.")
            version = corrected_version
            confirms.clear()
            version_values = data.get("after") if isinstance(data.get("after"), dict) else None
            final_state = "awaiting_confirmation"
        elif event == "clarification_needed":
            if _version(data, version, sale_id) != version:
                raise ValueError(f"Sale {sale_id} has a mismatched clarification version.")
            final_state = "draft"
        elif event == "readback_issued":
            readback_version = _version(data, version, sale_id)
            if readback_version != version:
                raise ValueError(f"Sale {sale_id} has a mismatched read-back version.")
            started = _entry_time(entry)
            if started is not None:
                readbacks_issued[readback_version].append(started)
            version = readback_version
            final_state = "awaiting_confirmation"
        elif event == "readback_spoken":
            readback_version = _version(data, version, sale_id)
            started = _event_time(entry, data)
            if started is not None:
                readbacks_spoken[readback_version].append(started)
        elif event == "confirmation_recorded":
            party = data.get("party")
            decision = data.get("decision")
            confirmation_version = _version(data, version, sale_id)
            if confirmation_version != version:
                raise ValueError(f"Sale {sale_id} has a mismatched confirmation version.")
            if decision == "reject":
                rejections += 1
                confirms.pop(str(party), None)
            elif decision == "confirm":
                confirms[str(party)] = (data, _event_time(entry, data))
        elif event == "approval_requested":
            approval_requested = True
            approval_version = _version(data, version, sale_id)
            if approval_version != version:
                raise ValueError(f"Sale {sale_id} has a mismatched approval version.")
            version = approval_version
            pending_values = version_values
            final_state = "pending_approval"
        elif event == "approval_decided":
            final_state = "denied" if data.get("decision") == "denied" else "pending_approval"
        elif event == "receipt_committed":
            committed_version = _version(data, version, sale_id)
            if committed_version != version:
                raise ValueError(f"Sale {sale_id} has a mismatched committed version.")
            values = data.get("values")
            if isinstance(values, dict):
                committed_values = values
            final_state = "committed"
        elif event == "receipt_undone":
            final_state = "undone"
        elif event == "sale_cancelled":
            final_state = "cancelled"

    if version < 1:
        raise ValueError(f"Sale {sale_id} has no valid version.")
    recorded = committed_values
    if recorded is None and (final_state == "pending_approval" or approval_requested):
        recorded = pending_values or version_values

    confirmation_time = None
    total_confirmation_time = None
    audit_methods: dict[str, str] = {}
    if {"seller", "operator"} <= set(confirms):
        confirmed_at = [confirmation[1] for confirmation in confirms.values()]
        if any(timestamp is None for timestamp in confirmed_at):
            raise ValueError(f"Sale {sale_id} has a confirmation without a valid timestamp.")
        current_starts = readbacks_spoken.get(version) or readbacks_issued.get(version)
        first_starts = readbacks_spoken.get(1) or readbacks_issued.get(1)
        current_start = current_starts[-1] if current_starts else None
        first_start = first_starts[0] if first_starts else None
        second_confirm = max(timestamp for timestamp in confirmed_at if timestamp is not None)
        if current_start is not None:
            confirmation_time = round(second_confirm - current_start, 3)
        if first_start is not None:
            total_confirmation_time = round(second_confirm - first_start, 3)
        audit_methods = {
            party: str(confirmation[0].get("method", ""))
            for party, confirmation in confirms.items()
        }

    operator = _required(score, "operator_person", f"Card {card['card_id']}")
    seller = _required(score, "seller_person", f"Card {card['card_id']}")
    if operator != card["operator_person"] or seller != card["seller_person"]:
        raise ValueError(f"Card {card['card_id']} participant ids do not match the hidden key.")
    language = _required(score, "language", f"Card {card['card_id']}")
    if language != card["language"]:
        raise ValueError(f"Card {card['card_id']} language does not match the hidden key.")
    noise = _required(score, "noise_label", f"Card {card['card_id']}")
    noise_dba = _number(score, "noise_dba", f"Card {card['card_id']}")
    restarted = _required(score, "restarted", f"Card {card['card_id']}").lower()
    if restarted not in {"yes", "no"}:
        raise ValueError(f"Card {card['card_id']} restarted must be yes or no.")
    methods = {}
    for party, field in (
        ("seller", "how_confirmed_seller"),
        ("operator", "how_confirmed_operator"),
    ):
        value = _optional(score, field, f"Card {card['card_id']}").lower()
        if value and value not in {"voice", "tap"}:
            raise ValueError(f"Card {card['card_id']} {field} must be voice or tap.")
        methods[party] = value or None

    return Run(
        scenario_id=card["scenario_id"],
        protocol="closed_loop",
        noise=noise,
        language=language,
        final_state=final_state,
        truth=card["truth"],
        violation=card["violation"],
        self_correct=card["self_correct"],
        approval_requested=approval_requested,
        recorded=recorded,
        first_proposal=first_values,
        n_versions=version,
        corrections=corrections,
        rejections=rejections,
        confirmation_time_s=confirmation_time,
        total_confirmation_time_s=total_confirmation_time,
        operator_voice=operator,
        seller_voice=seller,
        meta={
            "card_id": card["card_id"],
            "pair": card.get("pair"),
            "noise_dba": noise_dba,
            "microphone_notes": _optional(score, "notes", f"Card {card['card_id']}"),
            "confirmation_methods": methods,
            "confirmation_methods_audit": audit_methods or None,
            "restarted": restarted == "yes",
        },
    )


def import_human(
    *,
    key_path: str | Path,
    scores_path: str | Path,
    audit_path: str | Path,
    out: str | Path,
) -> list[Run]:
    key = _read_key(key_path)
    scores = _read_csv(scores_path, SCORE_FIELDS, "Scores")
    entries = _read_audit(audit_path)
    sale_ids: set[str] = set()
    card_ids: set[str] = set()
    runs: list[Run] = []
    by_card: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        sale_id = entry.get("sale_id")
        if isinstance(sale_id, str):
            by_card[sale_id.upper()].append(entry)

    for row_number, score in enumerate(scores, 2):
        card_id = _required(score, "card_id", f"Scores row {row_number}")
        if card_id not in key:
            raise ValueError(f"Scores row {row_number} references unknown card {card_id}.")
        if card_id in card_ids:
            raise ValueError(f"Scores contains duplicate card id {card_id}.")
        card_ids.add(card_id)
        sale_id = _required(score, "sale_id", f"Card {card_id}").upper()
        if sale_id in sale_ids:
            raise ValueError(f"Sale id {sale_id} matches more than one card.")
        sale_ids.add(sale_id)
        runs.append(_sale_run(key[card_id], score, by_card.get(sale_id, [])))

    if not runs:
        raise ValueError("Scores CSV contains no scored sales.")
    save_runs(runs, out)
    return runs


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", required=True, help="hidden key.csv from eval.human_cards")
    parser.add_argument("--scores", required=True, help="completed scores CSV")
    parser.add_argument("--audit", required=True, help="complete JSON export from GET /api/audit")
    parser.add_argument("--out", required=True, help="output human runs JSONL path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        runs = import_human(
            key_path=args.key,
            scores_path=args.scores,
            audit_path=args.audit,
            out=args.out,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {len(runs)} human run records to {args.out}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
