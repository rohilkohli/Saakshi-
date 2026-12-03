import json
import os
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from saakshi.live_bridge import LiveSettings
from saakshi.server import create_app
from scripts import preflight_supervisor


ROOT = Path(__file__).resolve().parents[1]
KEY = "preflight-test-secret-never-print"
ACCESS_CODE = "preflight-access-code"
GOOD = {"seller_name": "Harpreet Kaur", "quintals": 38, "extra_kg": 15, "moisture_pct": 10, "rate_per_quintal": 2500}


def _flagged_pending(client: TestClient) -> str:
    sale_id = client.app_state.dispatcher.call("propose_receipt", GOOD)["sale_id"]
    access_headers = {"X-Saakshi-Code": ACCESS_CODE}
    for party in ("seller", "operator"):
        response = client.post(
            f"/api/sales/{sale_id}/confirm",
            headers=access_headers,
            json={"party": party, "version": 1},
        )
        assert response.status_code == 200
    return sale_id


def test_preflight_refuses_wrong_code_without_completing_decision(capsys):
    app = create_app(
        supervisor_key=KEY,
        access_code=ACCESS_CODE,
        live_settings=LiveSettings(greet=False),
    )
    with TestClient(app) as client:
        client.app_state = app.state.s
        sale_id = _flagged_pending(client)
        result = preflight_supervisor.main(
            client=client,
            environ={
                "SAAKSHI_SERVER_URL": "http://testserver",
                "SAAKSHI_SUPERVISOR_KEY": KEY,
                "SAAKSHI_ACCESS_CODE": ACCESS_CODE,
            },
        )
        output = capsys.readouterr().out
        assert result == 0
        assert "PASS challenge issuance" in output
        assert "PASS wrong-code refusal" in output
        assert "PASS decision safety" in output
        assert KEY not in output
        approvals = client.get("/api/approvals", headers={"X-Saakshi-Key": KEY}).json()["pending"]
        assert approvals[0]["sale"]["sale_id"] == sale_id
        events = client.get(
            "/api/audit",
            params={"sale_id": sale_id},
            headers={"X-Saakshi-Code": ACCESS_CODE},
        ).json()["entries"]
        event_names = [entry["event"] for entry in events]
        assert "approval_challenge_issued" in event_names
        assert "approval_challenge_refused" in event_names
        assert "approval_decided" not in event_names


def test_preflight_fails_cleanly_when_server_is_unavailable(capsys):
    def unavailable(request):
        raise httpx.ConnectError("unavailable", request=request)

    with httpx.Client(transport=httpx.MockTransport(unavailable)) as client:
        result = preflight_supervisor.main(
            client=client,
            environ={
                "SAAKSHI_SERVER_URL": "http://unavailable.invalid",
                "SAAKSHI_SUPERVISOR_KEY": KEY,
            },
        )
    output = capsys.readouterr().out
    assert result == 1
    assert "FAIL server connection" in output
    assert KEY not in output


def _bash_command() -> str | None:
    bash = shutil.which("bash")
    if bash:
        return bash
    if os.name == "nt":
        for candidate in (
            Path(r"C:\Program Files\Git\bin\bash.exe"),
            Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
        ):
            if candidate.is_file():
                return str(candidate)
    return None


BASH = _bash_command()


@pytest.fixture
def deploy_script(tmp_path):
    if BASH is None:
        pytest.skip("Bash is required to exercise the deployment script.")
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "supervisor_agent").mkdir()
    script = root / "scripts" / "deploy_supervisor_agent.sh"
    shutil.copyfile(ROOT / "scripts" / "deploy_supervisor_agent.sh", script)
    env_file = root / "supervisor_agent" / ".env"
    return root, script, env_file


def _write_env(path: Path, *, url="https://saakshi.example.invalid", key=KEY):
    path.write_text(
        "\n".join(
            (
                "GOOGLE_CLOUD_PROJECT=project-test",
                "GOOGLE_CLOUD_LOCATION=us-central1",
                f"SAAKSHI_SERVER_URL={url}",
                f"SAAKSHI_SUPERVISOR_KEY={key}",
                "SAAKSHI_PROBE=0",
                "",
            )
        ),
        encoding="utf-8",
    )


def _run_deploy(root: Path, script: Path, *args: str):
    return subprocess.run(
        [BASH, str(script), *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def test_deploy_script_dry_run_shows_redacted_command(deploy_script):
    root, script, env_file = deploy_script
    _write_env(env_file)
    result = _run_deploy(root, script, "--dry-run", "--probe", "on", "--engine-id", "engine-test")
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "adk deploy agent_engine" in output
    assert "--agent_engine_id=engine-test" in output
    assert "SAAKSHI_SUPERVISOR_KEY=***" in output
    assert KEY not in output
    assert "saakshi.example.invalid" not in output
    assert "--env_file_path" not in output
    assert "supervisor_agent" in output


@pytest.mark.parametrize(
    ("args", "url", "key", "expected"),
    [
        (("--dry-run",), "https://saakshi.example.invalid", KEY, "--probe on|off is required"),
        (("--dry-run", "--probe", "on", "--engine-id", "engine-test"), "http://saakshi.example.invalid", KEY, "must be an HTTPS URL"),
        (("--dry-run", "--probe", "on", "--engine-id", "engine-test"), "https://saakshi.example.invalid", "replace-with-a-long-random-string", "must not be a placeholder"),
        (("--dry-run", "--probe", "on"), "https://saakshi.example.invalid", KEY, "Pass --yes-new"),
    ],
)
def test_deploy_script_rejects_unsafe_configuration(deploy_script, args, url, key, expected):
    root, script, env_file = deploy_script
    _write_env(env_file, url=url, key=key)
    result = _run_deploy(root, script, *args)
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert expected in output
    assert key not in output


def test_deploy_script_requires_explicit_confirmation_for_new_resource(deploy_script):
    root, script, env_file = deploy_script
    _write_env(env_file)
    result = _run_deploy(root, script, "--dry-run", "--probe", "off", "--yes-new")
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "WARNING: no --engine-id provided" in output
    assert "SAAKSHI_PROBE=off" in output


def test_agent_runtime_settings_keep_idle_cost_at_zero():
    """The platform default keeps one instance running all day; the committed settings must scale to zero and stay small."""
    cfg = json.loads((ROOT / "supervisor_agent" / ".agent_engine_config.json").read_text(encoding="utf-8"))
    assert cfg["min_instances"] == 0
    assert 1 <= cfg["max_instances"] <= 5
    assert set(cfg["resource_limits"]) == {"cpu", "memory"} and cfg["resource_limits"]["cpu"] in {"1", "2"}
    assert not any("key" in k.lower() or "secret" in k.lower() or "env" in k.lower() for k in cfg)  # secrets belong in .env only
