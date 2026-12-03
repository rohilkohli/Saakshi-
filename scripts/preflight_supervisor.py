"""Safely check supervisor approval connectivity without completing a decision."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx


def _line(status: str, step: str, detail: str) -> None:
    print(f"{status} {step}: {detail}")


def _json(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def main(
    *,
    client: httpx.Client | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    env = os.environ if environ is None else environ
    server_url = env.get("SAAKSHI_SERVER_URL", "").strip().rstrip("/")
    supervisor_key = env.get("SAAKSHI_SUPERVISOR_KEY", "").strip()
    access_code = env.get("SAAKSHI_ACCESS_CODE", "").strip()

    try:
        parsed_url = urlsplit(server_url)
    except ValueError:
        _line("FAIL", "configuration", "SAAKSHI_SERVER_URL is not a valid URL.")
        return 1
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        _line("FAIL", "configuration", "SAAKSHI_SERVER_URL must be an http or https URL.")
        return 1
    if not supervisor_key or supervisor_key.lower() in {
        "replace-with-a-long-random-string",
        "your-supervisor-key",
        "placeholder",
        "changeme",
        "change-me",
    }:
        _line("FAIL", "configuration", "SAAKSHI_SUPERVISOR_KEY is missing or still a placeholder.")
        return 1

    headers = {"X-Saakshi-Key": supervisor_key}
    if access_code:
        headers["X-Saakshi-Code"] = access_code

    owns_client = client is None
    http = client if client is not None else httpx.Client(timeout=8.0)
    try:
        try:
            response = http.get(f"{server_url}/api/approvals", headers=headers)
        except httpx.HTTPError as exc:
            _line("FAIL", "server connection", f"request failed ({type(exc).__name__}).")
            return 1

        pending_body = _json(response)
        if response.status_code != 200 or not isinstance(pending_body.get("pending"), list):
            _line("FAIL", "pending approvals", f"server returned HTTP {response.status_code}.")
            return 1
        _line("PASS", "pending approvals", "server accepted the supervisor credentials.")

        pending = pending_body["pending"]
        if not pending:
            _line("PASS", "challenge safety", "no pending approval; challenge check skipped.")
            return 0

        first = pending[0]
        sale = first.get("sale") if isinstance(first, dict) else None
        approval = first.get("approval") if isinstance(first, dict) else None
        if not isinstance(sale, dict) or not isinstance(approval, dict):
            _line("FAIL", "challenge safety", "pending approval response is missing its sale or approval details.")
            return 1
        sale_id = sale.get("sale_id")
        approval_id = approval.get("approval_id")
        if not isinstance(sale_id, str) or not isinstance(approval_id, str):
            _line("FAIL", "challenge safety", "pending approval response has invalid identifiers.")
            return 1

        try:
            challenge_response = http.post(
                f"{server_url}/api/approvals/{approval_id}/challenge",
                headers=headers,
                json={
                    "approver": "preflight@preflight.invalid",
                    "action": "approve",
                    "message": f"approve {sale_id}",
                    "source": "preflight",
                },
            )
        except httpx.HTTPError as exc:
            _line("FAIL", "challenge issuance", f"request failed ({type(exc).__name__}).")
            return 1

        challenge = _json(challenge_response)
        phrase = (challenge.get("challenge") or {}).get("phrase") if isinstance(challenge.get("challenge"), dict) else None
        if (
            challenge_response.status_code != 202
            or challenge.get("status") != "confirmation_needed"
            or not isinstance(phrase, str)
        ):
            _line("FAIL", "challenge issuance", f"server returned HTTP {challenge_response.status_code}.")
            return 1
        _line("PASS", "challenge issuance", "server issued a one-time challenge; no decision was made.")

        phrase_prefix, separator, code = phrase.rpartition(" ")
        if not separator or len(code) != 4 or not code.isdigit():
            _line("FAIL", "wrong-code refusal", "challenge did not contain the expected code format.")
            return 1
        wrong_code = "0000" if code != "0000" else "1111"
        try:
            wrong_response = http.post(
                f"{server_url}/api/approvals/{approval_id}/confirm",
                headers=headers,
                json={
                    "approver": "preflight@preflight.invalid",
                    "message": f"{phrase_prefix} {wrong_code}",
                    "source": "preflight",
                },
            )
        except httpx.HTTPError as exc:
            _line("FAIL", "wrong-code refusal", f"request failed ({type(exc).__name__}).")
            return 1

        wrong_result = _json(wrong_response)
        message = wrong_result.get("message", "")
        if (
            wrong_response.status_code != 403
            or wrong_result.get("status") != "refused"
            or not isinstance(message, str)
            or "tries left" not in message.lower()
        ):
            _line("FAIL", "wrong-code refusal", f"expected a refusal with tries remaining; server returned HTTP {wrong_response.status_code}.")
            return 1
        _line("PASS", "wrong-code refusal", "wrong code was refused and tries remain.")

        try:
            remaining_response = http.get(f"{server_url}/api/approvals", headers=headers)
        except httpx.HTTPError as exc:
            _line("FAIL", "decision safety", f"request failed ({type(exc).__name__}).")
            return 1
        remaining = _json(remaining_response)
        remaining_pending = remaining.get("pending")
        still_pending = any(
            isinstance(item, dict)
            and isinstance(item.get("sale"), dict)
            and item["sale"].get("sale_id") == sale_id
            for item in remaining_pending
        ) if isinstance(remaining_pending, list) else False
        if remaining_response.status_code != 200 or not still_pending:
            _line("FAIL", "decision safety", "the sale did not remain pending after the refused attempt.")
            return 1
        _line("PASS", "decision safety", "sale remains pending; no decision was completed.")
        return 0
    finally:
        if owns_client:
            http.close()


if __name__ == "__main__":
    raise SystemExit(main())
