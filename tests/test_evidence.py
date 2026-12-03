import hashlib
import json

import pytest

from eval.evidence import build_report, render_markdown


def _write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _analysis(verdict="PASS", *, review=None, fallback=False, errors=None):
    return {
        "synthetic_fallback": fallback,
        "errors": errors or {},
        "number_words_review": review or {"hi": True, "pa": True},
        "H2": {
            "verdict": verdict,
            "correct_and_complete": {
                "k": 117, "n": 120, "p": 117 / 120, "lo": 0.91, "hi": 0.99,
            },
            "first_pass_C": {
                "k": 100, "n": 120, "p": 100 / 120, "lo": 0.78, "hi": 0.89, "verdict": "BELOW",
            },
            "cluster": {"deff": 1.5, "n_speakers": 5},
            "per_field_all_scenarios": {"k": 350, "n": 360, "p": 350 / 360},
        },
    }


def _manifest(*, split="test", plumbing_only=False, max_config_level=0):
    return {
        "args": {"split": split},
        "plumbing_only": plumbing_only,
        "runner": {"max_config_level": max_config_level},
        "system_instruction_sha256": {"closed_loop": "abc123"},
    }


def _report(tmp_path, *, analysis=None, manifest=None, speed=None, approvals=None, human=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    inputs = {}
    for role, value in (
        ("analysis", analysis), ("manifest", manifest), ("speed", speed),
        ("approvals", approvals), ("human", human),
    ):
        if value is not None:
            path = tmp_path / f"{role}.json"
            if role == "human" and isinstance(value, str):
                path.write_text(value, encoding="utf-8")
                inputs[role] = path
            else:
                inputs[role] = _write_json(path, value)
    return build_report(
        analysis_path=inputs.get("analysis"),
        manifest_path=inputs.get("manifest"),
        speed_path=inputs.get("speed"),
        approvals_path=inputs.get("approvals"),
        human_path=inputs.get("human"),
    ), inputs


def test_pass_claim_uses_cluster_verdict_and_records_hashes_and_limits(tmp_path):
    report, inputs = _report(
        tmp_path, analysis=_analysis(), manifest=_manifest(),
    )
    claim = report["claims"]["accuracy"]

    assert claim["label"] == "DEMONSTRATED"
    assert claim["numbers"]["final"]["lo"] == 0.91
    assert "First pass (BELOW): 83.3%" in claim["wording"]
    assert "cluster-aware 95% CI 78.0% to 89.0%" in claim["wording"]
    assert report["provenance"]["inputs"]["analysis"]["sha256"] == hashlib.sha256(
        inputs["analysis"].read_bytes()
    ).hexdigest()
    assert report["provenance"]["inputs"]["analysis"]["size_bytes"] == inputs["analysis"].stat().st_size
    assert report["provenance"]["system_instruction_sha256"] == {"closed_loop": "abc123"}
    markdown = render_markdown(report)
    assert "## Limits" in markdown and "The official form remains the legal record." in markdown
    assert "## Provenance" in markdown and "analysis.json" in markdown


@pytest.mark.parametrize(
    ("verdict", "expected_label", "wording"),
    [
        ("INCONCLUSIVE", "NOT DEMONSTRATED (INCONCLUSIVE)",
         "the point estimate clears the bar but the interval does not"),
        ("BELOW", "NOT DEMONSTRATED (BELOW)", "point estimate is below"),
    ],
)
def test_accuracy_verdict_labels_preserve_analyzer_result(tmp_path, verdict, expected_label, wording):
    report, _ = _report(tmp_path, analysis=_analysis(verdict), manifest=_manifest())

    claim = report["claims"]["accuracy"]
    assert claim["label"] == expected_label
    assert wording in claim["wording"]


@pytest.mark.parametrize(
    ("analysis_options", "manifest_options", "expected_warning"),
    [
        ({"fallback": True}, {}, "plumbing-only"),
        ({"errors": {"reduced config level": 1}}, {}, "reduced Live config level"),
        ({}, {"max_config_level": 1}, "allowed a reduced Live config level"),
        ({"review": {"hi": True, "pa": None}}, {}, "Punjabi results are not reportable"),
        ({}, {"split": "dev"}, "only from the test split"),
    ],
)
def test_accuracy_refusals_are_not_reportable(tmp_path, analysis_options, manifest_options, expected_warning):
    report, _ = _report(
        tmp_path,
        analysis=_analysis(**analysis_options),
        manifest=_manifest(**manifest_options),
    )

    assert report["claims"]["accuracy"]["label"] == "NOT REPORTABLE"
    assert expected_warning in report["warnings"][0]
    assert expected_warning in render_markdown(report)
    if "Punjabi" in expected_warning:
        assert "by_language" not in report["claims"]["accuracy"]["numbers"]


def test_missing_inputs_have_no_result_yet_and_limits_are_always_present(tmp_path):
    missing = tmp_path / "not-provided.json"
    report = build_report(analysis_path=missing)

    assert all(claim["label"] == "NO RESULT YET" for claim in report["claims"].values())
    assert report["provenance"]["inputs"]["analysis"]["status"] == "missing"
    assert all(claim["limits"] for claim in report["claims"].values())
    assert report["limits"] in render_markdown(report)


def test_approval_counts_are_literal_and_exact_success_is_not_a_broad_claim(tmp_path):
    partial, _ = _report(
        tmp_path,
        approvals={
            "positive_passed": 9, "positive_total": 10,
            "negative_passed": 2, "negative_total": 2,
        },
    )
    partial_claim = partial["claims"]["approvals"]
    assert partial_claim["label"] == "NOT DEMONSTRATED (BELOW)"
    assert "9 of 10 positive trials correct and 2 of 2 refusal trials refused" in partial_claim["wording"]

    exact, _ = _report(
        tmp_path / "exact",
        approvals={
            "positive_passed": 10, "positive_total": 10,
            "negative_passed": 2, "negative_total": 2,
        },
    )
    exact_claim = exact["claims"]["approvals"]
    assert exact_claim["label"] == "NOT DEMONSTRATED (INCONCLUSIVE)"
    assert "10 of 10 positive trials correct and 2 of 2 refusal trials refused" in exact_claim["wording"]


def test_speed_shows_separate_small_spreads_without_verdict(tmp_path):
    report, _ = _report(
        tmp_path,
        speed={
            "sim": {
                "provided": True,
                "confirmation_time_s": {"n": 5, "median": 8.0, "p90": 10.0, "max": 12.0},
            },
            "human": {
                "provided": True,
                "confirmation_time_s": {"n": 7, "median": 9.0, "p90": 11.0, "max": 14.0},
            },
        },
    )
    claim = report["claims"]["speed"]

    assert claim["label"] == "NO RESULT YET"
    assert claim["numbers"]["simulated"]["n"] == 5
    assert claim["numbers"]["human"]["n"] == 7
    assert "Simulated: median 8.0 s, p90 10.0 s, maximum 12.0 s, n=5; n below 10" in claim["wording"]
    assert "Human: median 9.0 s, p90 11.0 s, maximum 14.0 s, n=7; n below 10" in claim["wording"]
    assert claim["n"] == {"simulated": 5, "human": 7}
    assert "no accuracy judgment is made" in claim["wording"]
    assert "simulated n=5; human n=7" in render_markdown(report)
    assert claim["label"] != "DEMONSTRATED"
