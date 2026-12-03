from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

import saakshi.server as server_module
from saakshi.live_bridge import LiveSettings
from saakshi.models import SaleValues
from saakshi.server import create_app

KEY = "test-key"


@pytest.fixture(autouse=True)
def clear_trusted_proxies(monkeypatch):
    monkeypatch.delenv("SAAKSHI_TRUSTED_PROXIES", raising=False)


def _client(public_url=""):
    app = create_app(
        supervisor_key=KEY,
        operator_id="operator.private@example.com",
        live_settings=LiveSettings(greet=False),
        public_url=public_url,
    )
    client = TestClient(app)
    client.app_state = app.state.s
    return client


def _commit(client, *, rate=2585, seller="Gurmeet Singh"):
    result = client.app_state.dispatcher.call("propose_receipt", {
        "seller_name": seller,
        "quintals": 52,
        "extra_kg": 40,
        "moisture_pct": 11,
        "rate_per_quintal": rate,
    })
    sale_id = result["sale_id"]
    for party in ("seller", "operator"):
        response = client.post(f"/api/sales/{sale_id}/confirm", json={"party": party, "version": 1})
        assert response.status_code == 200
    if rate < 2585:
        pending = client.get("/api/approvals", headers={"X-Saakshi-Key": KEY}).json()["pending"]
        approval_id = pending[0]["approval"]["approval_id"]
        response = client.post(
            f"/api/approvals/{approval_id}/approve",
            headers={"X-Saakshi-Key": KEY},
            json={"approver": "supervisor.private@example.com"},
        )
        assert response.status_code == 200
    sale = client.app_state.engine.get_sale(sale_id)
    return sale_id, sale["receipt"]


def test_public_page_proves_chain_without_exposing_private_names():
    with _client("https://receipts.example.test") as client:
        sale_id, receipt = _commit(client, rate=2400)
        response = client.get(f"/r/{receipt['receipt_id']}", params={"c": receipt["verify_code"]})

        assert response.status_code == 200
        assert "Status</dt><dd>Valid</dd>" in response.text
        assert "G****** S****" in response.text
        assert "Gurmeet Singh" not in response.text
        assert "operator.private@example.com" not in response.text
        assert "supervisor.private@example.com" not in response.text
        assert "Approved by a supervisor</dt><dd>Yes</dd>" in response.text
        assert "tap" in response.text
        assert receipt["verify_code"] in response.text
        entries = client.app_state.engine.audit.entries()
        committed = next(entry for entry in entries if entry["event"] == "receipt_committed" and entry["sale_id"] == sale_id)
        assert committed["hash"] in response.text
        assert f"Entries in chain</dt><dd>{len(entries)}</dd>" in response.text
        assert "Chain verified</dt><dd>yes</dd>" in response.text
        assert "This is a witness record made by a record aid." in response.text
        assert "It is not the J-form." in response.text
        lowered = response.text.lower()
        assert "signed" not in lowered and "legal receipt" not in lowered and "compliant" not in lowered


def test_public_page_renders_committed_values_not_mutable_sale_state():
    with _client("https://receipts.example.test") as client:
        sale_id, receipt = _commit(client)
        client.app_state.engine._sales[sale_id].values = SaleValues(
            crop="wheat",
            seller_name="Changed Seller",
            total_kg=Decimal("5240"),
            moisture_pct=Decimal("11"),
            rate_per_quintal=Decimal("1"),
        )
        response = client.get(f"/r/{receipt['receipt_id']}", params={"c": receipt["verify_code"]})

        assert response.status_code == 200
        assert "Status</dt><dd>Valid</dd>" in response.text
        assert "G****** S****" in response.text
        assert "Changed Seller" not in response.text
        assert "₹2,585 per quintal" in response.text
        assert "₹1 per quintal" not in response.text


def test_voided_receipt_and_private_lookup_failures():
    with _client("https://receipts.example.test") as client:
        sale_id, receipt = _commit(client)
        assert client.post(f"/api/sales/{sale_id}/undo", json={"reason": "test"}).status_code == 200
        voided = client.get(f"/r/{receipt['receipt_id']}", params={"c": receipt["verify_code"]})
        assert voided.status_code == 200
        assert "Voided at " in voided.text

        wrong = client.get(f"/r/{receipt['receipt_id']}", params={"c": "0000000000"})
        missing = client.get(f"/r/{receipt['receipt_id']}")
        unknown = client.get("/r/RUNKNOWN", params={"c": receipt["verify_code"]})
        assert wrong.status_code == missing.status_code == unknown.status_code == 404
        assert wrong.text == missing.text == unknown.text
        assert receipt["receipt_id"] not in wrong.text


def test_public_qr_and_check_line_only_exist_when_configured():
    with _client("https://receipts.example.test/") as client:
        sale_id, receipt = _commit(client)
        sale = client.app_state.engine.get_sale(sale_id)
        assert "Check: https://receipts.example.test/r/" + receipt["receipt_id"] in sale["receipt"]["text"]
        assert client.get("/api/config").json()["public_url"] == "https://receipts.example.test"
        qr = client.get(f"/r/{receipt['receipt_id']}/qr.svg", params={"c": receipt["verify_code"]})
        assert qr.status_code == 200
        assert qr.headers["content-type"].startswith("image/svg+xml")
        assert "<svg" in qr.text

    with _client() as client:
        sale_id, receipt = _commit(client)
        sale = client.app_state.engine.get_sale(sale_id)
        assert "Check:" not in sale["receipt"]["text"]
        assert client.get("/api/config").json()["public_url"] is None


def test_tampered_chain_is_reported_as_unverified():
    with _client("https://receipts.example.test") as client:
        _, receipt = _commit(client)
        client.app_state.engine.audit._entries[0]["hash"] = "f" * 64
        response = client.get(f"/r/{receipt['receipt_id']}", params={"c": receipt["verify_code"]})
        assert response.status_code == 200
        assert "Status</dt><dd>Not verified</dd>" in response.text
        assert "Chain verified</dt><dd>no</dd>" in response.text


def test_public_routes_ignore_untrusted_forwarded_addresses_for_rate_limit():
    with _client("https://receipts.example.test") as client:
        _, receipt = _commit(client)
        path = f"/r/{receipt['receipt_id']}"
        responses = [
            client.get(path, params={"c": receipt["verify_code"]},
                       headers={"X-Forwarded-For": f"192.0.2.{index}, 10.0.0.1"})
            for index in range(1, 32)
        ]
        assert all(response.status_code == 200 for response in responses[:30])
        assert responses[30].status_code == 429
        assert "Too many requests" in responses[30].text
        assert receipt["receipt_id"] not in responses[30].text


def test_forwarded_rate_limit_requires_trusted_proxy_and_uses_bounded_buckets(monkeypatch):
    monkeypatch.setenv("SAAKSHI_TRUSTED_PROXIES", "testclient")
    monkeypatch.setattr(server_module, "MAX_PUBLIC_RATE_BUCKETS", 1)
    with _client("https://receipts.example.test") as client:
        _, receipt = _commit(client)
        path = f"/r/{receipt['receipt_id']}"
        distinct_clients = [
            client.get(path, params={"c": receipt["verify_code"]},
                       headers={"X-Forwarded-For": f"192.0.2.{index}, 10.0.0.1"})
            for index in range(1, 32)
        ]
        assert all(response.status_code == 200 for response in distinct_clients)
        same_client = [
            client.get(path, params={"c": receipt["verify_code"]},
                       headers={"X-Forwarded-For": f"192.0.2.1, 10.0.0.{index}"})
            for index in range(30)
        ]
        assert all(response.status_code == 200 for response in same_client)
        limited = client.get(path, params={"c": receipt["verify_code"]},
                             headers={"X-Forwarded-For": "192.0.2.1, 10.0.0.99"})
        assert limited.status_code == 429


def test_public_url_rejects_non_http_or_credentialed_values():
    for value in ("ftp://receipts.example.test", "https://user:pass@receipts.example.test", "https://receipts.example.test/?x=1"):
        try:
            _client(value)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid public URL: {value}")


def test_public_url_is_read_from_environment(monkeypatch):
    monkeypatch.setenv("SAAKSHI_PUBLIC_URL", "https://receipts.example.test")
    app = create_app(supervisor_key=KEY, live_settings=LiveSettings(greet=False))
    with TestClient(app) as client:
        client.app_state = app.state.s
        assert client.get("/api/config").json()["public_url"] == "https://receipts.example.test"
        sale_id, receipt = _commit(client)
        sale = client.app_state.engine.get_sale(sale_id)
        assert f"Check: https://receipts.example.test/r/{receipt['receipt_id']}?c={receipt['verify_code']}" in sale["receipt"]["text"]
