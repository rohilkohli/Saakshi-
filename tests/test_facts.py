import json
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from saakshi.config import CropRule, Settings
from saakshi.live_bridge import LiveSettings
from saakshi.server import create_app


@pytest.fixture(autouse=True)
def clear_evidence_file(monkeypatch):
    monkeypatch.delenv("SAAKSHI_EVIDENCE_FILE", raising=False)


def _facts_page(settings=None):
    app = create_app(
        settings=settings,
        live_settings=LiveSettings(greet=False),
        supervisor_key="test-key",
        access_code="operator-code",
    )
    return TestClient(app)


def test_facts_page_is_public_and_uses_current_rules_and_review_status():
    with _facts_page() as client:
        response = client.get("/facts")

    assert response.status_code == 200
    assert "gemini-3.8-live" in response.text
    assert "RMS 2026-27" in response.text and "₹2,585 per quintal" in response.text
    assert "The Week / PTI report" in response.text
    assert "Illustrative, not verified" in response.text
    assert "not yet checked by a native speaker" in response.text
    assert response.text.count("not yet demonstrated") == 3
    assert "Saakshi does not store audio" in response.text
    assert "in-memory list" in response.text and "not written to Firestore" in response.text
    assert "Paddy Grade A is not modelled" in response.text
    assert '<script' not in response.text.lower()
    lowered = response.text.lower()
    assert "dpdp compliant" not in lowered and "e-nam" not in lowered
    assert "signed" not in lowered and "legal receipt" not in lowered
    assert "j-form" not in lowered


def test_facts_page_reflects_verified_custom_settings_and_escapes_sources():
    rule = CropRule(
        crop="testgrain",
        season="TEST-2030",
        reference_rate=Decimal("1234"),
        moisture_limit=Decimal("10"),
        rate_source="<script>alert(1)</script>",
        verified=True,
        moisture_reject=Decimal("15"),
        moisture_cut_bands=((Decimal("12"), Decimal("1")),),
        moisture_source="<script>moisture</script>",
        moisture_verified=True,
        effective_from="2030-04-01",
        notified_on="2029-10-01",
    )
    with _facts_page(Settings(rules={"testgrain": rule})) as client:
        response = client.get("/facts")

    assert response.status_code == 200
    assert "TEST-2030" in response.text and "₹1,234 per quintal" in response.text
    assert "2030-04-01" in response.text and "2029-10-01" in response.text
    assert "Verified</td>" in response.text
    assert "Illustrative, not verified</td>" not in response.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
    assert "<script>alert(1)</script>" not in response.text
    assert "over 10% to 12%: 1% of the reference rate" in response.text


def test_facts_page_displays_configured_evidence_wording_and_numbers(tmp_path, monkeypatch):
    evidence_path = tmp_path / "evidence.json"
    evidence_path.write_text(json.dumps({
        "claims": {
            "accuracy": {"label": "DEMONSTRATED", "wording": "Accuracy wording from fixture.", "numbers": {"n": 120, "result": "92%"}},
            "approvals": {"label": "NOT DEMONSTRATED (BELOW)", "wording": "Approvals wording from fixture.", "numbers": {"approved": "9 of 10"}},
            "speed": {"label": "NO RESULT YET", "wording": "Speed wording from fixture.", "numbers": {"median": "8.2 seconds"}},
        }
    }), encoding="utf-8")
    monkeypatch.setenv("SAAKSHI_EVIDENCE_FILE", str(evidence_path))

    with _facts_page() as client:
        response = client.get("/facts")

    assert response.status_code == 200
    for text in ("Accuracy wording from fixture.", "Approvals wording from fixture.", "Speed wording from fixture.",
                 "92%", "9 of 10", "8.2 seconds", "facts-status\">DEMONSTRATED"):
        assert text in response.text
    assert "not yet demonstrated" not in response.text


def test_unreadable_configured_evidence_is_reported_without_claiming_results(tmp_path, monkeypatch):
    monkeypatch.setenv("SAAKSHI_EVIDENCE_FILE", str(tmp_path / "missing.json"))

    with _facts_page() as client:
        response = client.get("/facts")

    assert "configured evidence file could not be read" in response.text
    assert response.text.count("not yet demonstrated") == 3
