import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from eval.analyze import Run, save_runs
from eval.speed_report import CAVEAT, LOW_N_NOTE, build_report, render_markdown


ROOT = Path(__file__).resolve().parents[1]


def _run(
    scenario_id: str,
    *,
    protocol: str = "closed_loop",
    final_state: str = "committed",
    confirmation_time_s: float | None = 10.0,
    total_confirmation_time_s: float | None = 10.0,
    has_record: bool = True,
) -> Run:
    return Run(
        scenario_id=scenario_id,
        protocol=protocol,
        noise="quiet",
        language="hi",
        final_state=final_state,
        truth={},
        recorded={} if has_record else None,
        confirmation_time_s=confirmation_time_s,
        total_confirmation_time_s=total_confirmation_time_s,
    )


def _human_state() -> dict:
    return {
        "sales": [
            {
                "sale_id": "SK-0001",
                "metrics": {
                    "confirmation_time_s": 5.0,
                    "total_confirmation_time_s": 5.0,
                    "first_confirm_after_readback_s": 2.0,
                    "second_confirm_gap_s": 3.0,
                    "confirmation_methods": ["voice", "voice"],
                },
            },
            {
                "sale_id": "SK-0002",
                "metrics": {
                    "confirmation_time_s": 10.0,
                    "total_confirmation_time_s": 15.0,
                    "first_confirm_after_readback_s": 4.0,
                    "second_confirm_gap_s": 6.0,
                    "confirmation_methods": ["tap", "tap"],
                },
            },
            {
                "sale_id": "SK-0003",
                "metrics": {
                    "confirmation_time_s": 2.0,
                    "total_confirmation_time_s": 3.0,
                    "first_confirm_after_readback_s": 1.0,
                    "second_confirm_gap_s": 1.0,
                    "confirmation_methods": ["tap", "voice"],
                },
            },
            {
                "sale_id": "SK-0004",
                "metrics": {
                    "confirmation_time_s": None,
                    "total_confirmation_time_s": None,
                    "first_confirm_after_readback_s": 4.0,
                    "second_confirm_gap_s": None,
                    "confirmation_methods": None,
                },
            },
        ]
    }


def _fixture_inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    sim_path = tmp_path / "sim.jsonl"
    save_runs(
        [
            _run("s1", confirmation_time_s=2.0, total_confirmation_time_s=2.0),
            _run("s2", confirmation_time_s=8.0, total_confirmation_time_s=13.0),
            _run("ignored-open", protocol="open_loop", confirmation_time_s=50.0),
            _run("ignored-no-record", has_record=False, final_state="cancelled"),
        ],
        sim_path,
    )
    human_path = tmp_path / "state.json"
    human_path.write_text(json.dumps(_human_state()), encoding="utf-8")
    typed_path = tmp_path / "typed.csv"
    typed_path.write_text("seconds\n3\n7\n11\n", encoding="utf-8")
    return sim_path, human_path, typed_path


def test_report_keeps_sources_separate_and_matches_numpy_percentiles(tmp_path):
    sim_path, human_path, typed_path = _fixture_inputs(tmp_path)
    report = build_report(sim_path=sim_path, human_path=human_path, typed_path=typed_path)

    assert report["sim"]["confirmation_time_s"]["n"] == 2
    assert report["sim"]["confirmation_time_s"]["p90"] == pytest.approx(np.percentile([2, 8], 90))
    assert report["sim"]["total_confirmation_time_s"]["median"] == 7.5
    assert report["sim"]["first_confirm_after_readback_s"] is None
    assert report["human"]["confirmation_time_s"]["n"] == 3
    assert report["human"]["confirmation_time_by_method"]["voice+voice"]["max"] == 5
    assert report["human"]["confirmation_time_by_method"]["tap+tap"]["median"] == 10
    assert report["human"]["confirmation_time_by_method"]["mixed"]["n"] == 1
    assert report["human"]["second_confirm_gap_s"]["p90"] == pytest.approx(np.percentile([3, 6, 1], 90))
    assert report["typed"]["seconds"]["median"] == 7
    assert report["typed"]["seconds"]["max"] == 11
    assert report["caveat"] == CAVEAT

    markdown = render_markdown(report)
    assert "## Simulated closed-loop runs" in markdown
    assert "## Human sessions" in markdown
    assert "## Typed-entry baseline" in markdown
    assert LOW_N_NOTE in markdown
    assert CAVEAT in markdown


def test_cli_writes_markdown_and_json_for_all_sources(tmp_path):
    sim_path, human_path, typed_path = _fixture_inputs(tmp_path)
    markdown_path, json_path = tmp_path / "speed.md", tmp_path / "speed.json"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "eval.speed_report",
            "--sim", str(sim_path),
            "--human", str(human_path),
            "--typed", str(typed_path),
            "--out", str(markdown_path),
            "--json", str(json_path),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "sources: simulated, human, typed" in result.stdout
    assert "Confirmation time (current version)" in markdown_path.read_text(encoding="utf-8")
    saved = json.loads(json_path.read_text(encoding="utf-8"))
    assert saved["human"]["confirmation_time_by_method"]["mixed"]["n"] == 1
    assert saved["typed"]["seconds"]["max"] == 11


def test_missing_inputs_are_reported_without_inventing_values(tmp_path):
    report = build_report()
    markdown = render_markdown(report)

    assert report["sim"]["provided"] is False
    assert report["human"]["provided"] is False
    assert report["typed"]["provided"] is False
    assert report["sim"]["confirmation_time_s"]["n"] == 0
    assert "Simulated input not supplied." in markdown
    assert "Human state input not supplied." in markdown
    assert "Typed-entry CSV input not supplied." in markdown
    assert "n/a" in markdown

    with pytest.raises(ValueError, match="Could not read simulated run records"):
        build_report(sim_path=tmp_path / "missing.jsonl")


def test_human_report_rejects_malformed_confirmation_methods(tmp_path):
    state = _human_state()
    state["sales"][0]["metrics"]["confirmation_methods"] = [["voice"], "tap"]
    human_path = tmp_path / "state.json"
    human_path.write_text(json.dumps(state), encoding="utf-8")

    with pytest.raises(ValueError, match="invalid confirmation_methods"):
        build_report(human_path=human_path)
