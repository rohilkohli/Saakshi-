"""Format evidence files without changing their results or verdicts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


LABELS = {
    "demonstrated": "DEMONSTRATED",
    "inconclusive": "NOT DEMONSTRATED (INCONCLUSIVE)",
    "below": "NOT DEMONSTRATED (BELOW)",
    "missing": "NO RESULT YET",
    "not_reportable": "NOT REPORTABLE",
}
LIMITS = (
    "Synthetic voices come from the same model family as the agent; synthetic speech has no Lombard effect; "
    "the simulated seller listens perfectly unless a miss rate is set. Microphone type and distance affect results, "
    "and noise levels are assumptions, not measured booth data. The human arm is too small to pass the bar. "
    "This is a pilot, not field validation. The official form remains the legal record."
)
def _read_json(path: Path | None, label: str) -> Any:
    if path is None or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read {label} JSON at {path}: {exc}") from exc


def _read_human(path: Path | None) -> Any:
    if path is None or not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Could not read human data at {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        try:
            data = [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise ValueError(f"Could not read human data at {path}: {exc}") from exc
    if isinstance(data, dict) and "scenario_id" in data:
        return [data]
    return data


def _file_provenance(paths: dict[str, Path | None]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for role, path in paths.items():
        if path is None:
            result[role] = {"path": None, "status": "not supplied"}
            continue
        if not path.is_file():
            result[role] = {"path": str(path), "status": "missing"}
            continue
        data = path.read_bytes()
        stat = path.stat()
        result[role] = {
            "path": str(path),
            "status": "available",
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": stat.st_size,
            "modified_utc": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        }
    return result


def _git_provenance() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()
        description = subprocess.run(
            ["git", "describe", "--always", "--dirty"], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return {"commit": "unknown", "describe": "unknown"}
    return {"commit": commit or "unknown", "describe": description or "unknown"}


def _system_hashes(manifest: Any) -> dict[str, str]:
    if not isinstance(manifest, dict):
        return {}
    hashes = manifest.get("system_instruction_sha256")
    if not isinstance(hashes, dict):
        return {}
    return {str(protocol): str(value) for protocol, value in hashes.items() if isinstance(value, str)}


def _contains_reduced_config(value: Any) -> bool:
    if isinstance(value, str):
        return "reduced config level" in value.casefold()
    if isinstance(value, list):
        return any(_contains_reduced_config(item) for item in value)
    if isinstance(value, dict):
        for key, item in value.items():
            name = str(key).casefold()
            if "reduced config level" in name:
                return True
            if name in {"config_level", "connected_config_level"}:
                if isinstance(item, (int, float)) and not isinstance(item, bool) and item > 0:
                    return True
            if name == "config_levels":
                values = item.values() if isinstance(item, dict) else item if isinstance(item, list) else ()
                if any(isinstance(level, (int, float)) and not isinstance(level, bool) and level > 0 for level in values):
                    return True
            if _contains_reduced_config(item):
                return True
    return False


def _accuracy_refusals(analysis: dict[str, Any], manifest: Any) -> list[str]:
    reasons: list[str] = []
    if not isinstance(manifest, dict):
        return ["The run manifest is missing, so the split and configuration cannot be verified."]
    if manifest.get("plumbing_only") is True or analysis.get("synthetic_fallback") is True:
        reasons.append("The analysis is plumbing-only; these runs cannot be reported as accuracy.")
    elif not isinstance(manifest.get("plumbing_only"), bool):
        reasons.append("The manifest does not establish whether the run was plumbing-only.")

    args = manifest.get("args")
    split = args.get("split") if isinstance(args, dict) else manifest.get("split")
    if split != "test":
        reasons.append("Accuracy results are reportable only from the test split.")

    if _contains_reduced_config(analysis.get("errors", {})) or _contains_reduced_config(manifest.get("summary", {})):
        reasons.append("A run connected at a reduced Live config level.")
    runner = manifest.get("runner")
    if not isinstance(runner, dict):
        reasons.append("The manifest does not record the Live configuration limit.")
    elif split == "test":
        max_level = runner.get("max_config_level")
        if not isinstance(max_level, (int, float)) or isinstance(max_level, bool):
            reasons.append("The manifest does not record the Live configuration limit.")
        elif max_level > 0:
            reasons.append("The test manifest allowed a reduced Live config level.")

    reviews = analysis.get("number_words_review")
    if not isinstance(reviews, dict):
        reasons.append("Number-word review status is unavailable.")
    else:
        for code, language in (("hi", "Hindi"), ("pa", "Punjabi")):
            if not reviews.get(code):
                reasons.append(f"{language} results are not reportable until the words have been checked.")
    return reasons


def _percent(value: Any) -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
        return "n/a"
    return f"{100 * float(value):.1f}%"


def _accuracy_claim(analysis: Any, manifest: Any, source_files: list[str]) -> tuple[dict[str, Any], list[str]]:
    if not isinstance(analysis, dict):
        return ({
            "label": LABELS["missing"],
            "wording": "No test-split accuracy result is available yet.",
            "measured": "Final-record accuracy (all three numeric fields right) and first-pass accuracy.",
            "n": None,
            "numbers": {},
            "limits": LIMITS,
            "source_files": source_files,
        }, [])
    reasons = _accuracy_refusals(analysis, manifest)
    if reasons:
        return ({
            "label": LABELS["not_reportable"],
            "wording": " ".join(reasons),
            "measured": "Final-record accuracy (all three numeric fields right) and first-pass accuracy.",
            "n": None,
            "numbers": {},
            "limits": LIMITS,
            "source_files": source_files,
        }, reasons)

    h2 = analysis.get("H2")
    if not isinstance(h2, dict) or h2.get("verdict") not in {"PASS", "INCONCLUSIVE", "BELOW"}:
        return ({
            "label": LABELS["missing"],
            "wording": "The analysis has no reportable loud-noise H2 result.",
            "measured": "Final-record accuracy (all three numeric fields right) and first-pass accuracy.",
            "n": None,
            "numbers": {},
            "limits": LIMITS,
            "source_files": source_files,
        }, [])

    final = h2.get("correct_and_complete", {})
    first = h2.get("first_pass_C", {})
    if not isinstance(final, dict) or not isinstance(first, dict):
        return ({
            "label": LABELS["missing"],
            "wording": "The analysis is missing final or first-pass accuracy values.",
            "measured": "Final-record accuracy (all three numeric fields right) and first-pass accuracy.",
            "n": None,
            "numbers": {},
            "limits": LIMITS,
            "source_files": source_files,
        }, [])
    for stats in (final, first):
        k, n = stats.get("k"), stats.get("n")
        p, low, high = (stats.get(key) for key in ("p", "lo", "hi"))
        if (
            not isinstance(k, int) or isinstance(k, bool)
            or not isinstance(n, int) or isinstance(n, bool) or n <= 0 or k > n
            or any(not isinstance(value, (int, float)) or isinstance(value, bool)
                   or not math.isfinite(float(value)) for value in (p, low, high))
            or not 0 <= low <= p <= high <= 1
        ):
            return ({
                "label": LABELS["missing"],
                "wording": "The analysis is missing accuracy counts or confidence intervals.",
                "measured": "Final-record accuracy (all three numeric fields right) and first-pass accuracy.",
                "n": None,
                "numbers": {},
                "limits": LIMITS,
                "source_files": source_files,
            }, [])

    verdict = h2["verdict"]
    label = {
        "PASS": LABELS["demonstrated"],
        "INCONCLUSIVE": LABELS["inconclusive"],
        "BELOW": LABELS["below"],
    }[verdict]
    if verdict == "PASS":
        wording = "The cluster-aware lower confidence bound clears the pre-declared 90% loud-noise bar."
    elif verdict == "INCONCLUSIVE":
        wording = "the point estimate clears the bar but the interval does not."
    else:
        wording = "The point estimate is below the pre-declared 90% loud-noise bar."
    cluster = h2.get("cluster", {})
    if isinstance(cluster, dict):
        wording += (f" Design effect: {cluster.get('deff', 'n/a')}; "
                    f"operator voices: {cluster.get('n_speakers', 'n/a')}.")
    first_display = (
        f"{_percent(first.get('p'))} ({first.get('k', 'n/a')}/{first.get('n', 'n/a')}; "
        f"cluster-aware 95% CI {_percent(first.get('lo'))} to {_percent(first.get('hi'))})"
    )
    final_display = (
        f"{_percent(final.get('p'))} ({final.get('k', 'n/a')}/{final.get('n', 'n/a')}; "
        f"cluster-aware 95% CI {_percent(final.get('lo'))} to {_percent(final.get('hi'))})"
    )
    final_verdict = verdict
    first_verdict = first.get("verdict", "n/a")
    wording = (
        f"{wording} Final ({final_verdict}): {final_display}. "
        f"First pass ({first_verdict}): {first_display}."
    )
    per_field = h2.get("per_field_all_scenarios")
    if isinstance(per_field, dict):
        wording += f" Per-field accuracy (extra information only): {_percent(per_field.get('p'))}."
    return ({
        "label": label,
        "wording": wording,
        "measured": "Per-sale final accuracy: all three numeric fields right; first-pass accuracy shown alongside it.",
        "n": final.get("n"),
        "numbers": {
            "final": final,
            "first_pass": first,
            "cluster": cluster if isinstance(cluster, dict) else {},
            "per_field_extra": per_field if isinstance(per_field, dict) else {},
        },
        "limits": LIMITS,
        "source_files": source_files,
    }, [])


def _count(data: Any, key: str) -> int | None:
    value = data.get(key) if isinstance(data, dict) else None
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _approval_claim(data: Any, source_files: list[str]) -> dict[str, Any]:
    passed, total = _count(data, "positive_passed"), _count(data, "positive_total")
    refused, refused_total = _count(data, "negative_passed"), _count(data, "negative_total")
    if None in (passed, total, refused, refused_total) or total == 0 or refused_total == 0:
        return {
            "label": LABELS["missing"],
            "wording": "No complete approval-trial counts are available yet.",
            "measured": "Ten positive approval trials and two refusal trials.",
            "n": None,
            "numbers": {},
            "limits": "This is a finite scripted trial, not a population estimate.",
            "source_files": source_files,
        }
    if passed > total or refused > refused_total:
        raise ValueError("Approval trial counts exceed their declared totals.")
    exact_success = passed == total == 10 and refused == refused_total == 2
    counts = f"{passed} of {total} positive trials correct and {refused} of {refused_total} refusal trials refused"
    label = LABELS["inconclusive"] if exact_success else LABELS["below"]
    wording = f"{counts}. A finite trial does not establish performance beyond these recorded trials."
    return {
        "label": label,
        "wording": wording,
        "measured": "Correct decisions in the positive trials and refusals in the two negative trials.",
        "n": total + refused_total,
        "numbers": {
            "positive_passed": passed,
            "positive_total": total,
            "negative_passed": refused,
            "negative_total": refused_total,
        },
        "limits": "This is a finite scripted trial, not a population estimate.",
        "source_files": source_files,
    }


def _spread_text(spread: Any) -> tuple[str, dict[str, Any] | None]:
    if not isinstance(spread, dict):
        return "n/a", None
    n = _count(spread, "n")
    if n is None or n == 0:
        return "n/a", None
    median, p90, maximum = (spread.get(key) for key in ("median", "p90", "max"))
    summary = f"median {median if median is not None else 'n/a'} s, p90 {p90 if p90 is not None else 'n/a'} s, maximum {maximum if maximum is not None else 'n/a'} s, n={n}"
    if 0 < n < 10:
        summary += "; n below 10, so p90 is not reliable"
    return summary, spread


def _human_arm(data: Any) -> dict[str, Any] | None:
    if isinstance(data, dict) and isinstance(data.get("human_arm"), dict):
        return data["human_arm"]
    if isinstance(data, dict) and "scenario_id" in data:
        rows = [data]
    elif isinstance(data, list) and all(isinstance(row, dict) for row in data):
        rows = data
    else:
        return None
    from eval.analyze import Run, summarize_human_arm

    return summarize_human_arm([Run.from_dict(row) for row in rows])


def _speed_claim(speed: Any, human_data: Any, source_files: list[str]) -> dict[str, Any]:
    sim = speed.get("sim") if isinstance(speed, dict) else None
    human = speed.get("human") if isinstance(speed, dict) else None
    sim_text, sim_values = _spread_text(
        sim.get("confirmation_time_s") if isinstance(sim, dict) and sim.get("provided") else None
    )
    human_text, human_values = _spread_text(
        human.get("confirmation_time_s") if isinstance(human, dict) and human.get("provided") else None
    )
    if human_values is None:
        arm = _human_arm(human_data)
        if arm is not None:
            human_text, human_values = _spread_text(arm.get("confirmation_time_s"))
    wording = f"Descriptive timing only; no accuracy judgment is made. Simulated: {sim_text}. Human: {human_text}."
    if sim_values is None and human_values is None:
        wording = "No simulated or human confirmation-speed measurements are available yet."
    numbers = {}
    if sim_values is not None:
        numbers["simulated"] = sim_values
    if human_values is not None:
        numbers["human"] = human_values
    return {
        "label": LABELS["missing"],
        "wording": wording,
        "measured": "Read-back start to second confirmation; simulated and human sessions kept separate.",
        "n": {group: values["n"] for group, values in numbers.items()} if numbers else None,
        "numbers": numbers,
        "limits": "Simulated confirmation time includes the reaction delay and agent speaking time; it is not real-person speed.",
        "source_files": source_files,
    }


def _source_paths(paths: dict[str, Path | None], roles: tuple[str, ...]) -> list[str]:
    return [f"{role}: {paths[role]}" for role in roles if paths.get(role) is not None]


def build_report(
    *,
    analysis_path: str | Path | None = None,
    speed_path: str | Path | None = None,
    approvals_path: str | Path | None = None,
    human_path: str | Path | None = None,
    manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    paths = {
        "analysis": Path(analysis_path) if analysis_path is not None else None,
        "speed": Path(speed_path) if speed_path is not None else None,
        "approvals": Path(approvals_path) if approvals_path is not None else None,
        "human": Path(human_path) if human_path is not None else None,
        "manifest": Path(manifest_path) if manifest_path is not None else None,
    }
    analysis = _read_json(paths["analysis"], "analysis")
    speed = _read_json(paths["speed"], "speed")
    approvals = _read_json(paths["approvals"], "approvals")
    human = _read_human(paths["human"])
    manifest = _read_json(paths["manifest"], "manifest")

    accuracy, warnings = _accuracy_claim(
        analysis, manifest, _source_paths(paths, ("analysis", "manifest"))
    )
    approval_claim = _approval_claim(approvals, _source_paths(paths, ("approvals",)))
    speed_claim = _speed_claim(speed, human, _source_paths(paths, ("speed", "human")))
    input_files = _file_provenance(paths)
    return {
        "claims": {
            "accuracy": accuracy,
            "approvals": approval_claim,
            "speed": speed_claim,
        },
        "human_arm": _human_arm(human),
        "limits": LIMITS,
        "warnings": warnings,
        "provenance": {
            "inputs": input_files,
            "git": _git_provenance(),
            "system_instruction_sha256": _system_hashes(manifest),
        },
    }


def _md(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict[str, Any]) -> str:
    claims = report["claims"]
    lines = ["# Saakshi evidence report", ""]
    if report["warnings"]:
        lines.extend(["> **WARNING:** " + " ".join(report["warnings"]), ""])
    lines.extend([
        "| Claim | What was measured | n | Result | Verdict | Limits | Source files |",
        "|---|---|---:|---|---|---|---|",
    ])
    for key in ("accuracy", "approvals", "speed"):
        claim = claims[key]
        sources = "; ".join(claim["source_files"]) or "No input file supplied"
        sample_size = claim["n"]
        if isinstance(sample_size, dict):
            sample_size = "; ".join(f"{group} n={count}" for group, count in sample_size.items())
        lines.append(
            "| " + " | ".join(_md(value) for value in (
                key.title(), claim["measured"], sample_size if sample_size is not None else "n/a",
                claim["wording"], claim["label"], claim["limits"], sources,
            )) + " |"
        )
    human = report.get("human_arm")
    if isinstance(human, dict):
        first = human.get("accuracy", {}).get("first_pass", {})
        final = human.get("accuracy", {}).get("final_record", {})
        lines.extend([
            "",
            "## Human arm context (descriptive only; not pooled and no verdict)",
            "",
            f"Sales: {human.get('n_sales', 'n/a')}; people: {human.get('n_people', 'n/a')}. "
            f"First pass: {_percent(first.get('p'))} ({first.get('k', 'n/a')}/{first.get('n', 'n/a')}); "
            f"final record: {_percent(final.get('p'))} ({final.get('k', 'n/a')}/{final.get('n', 'n/a')}).",
        ])
    lines.extend(["", "## Limits", "", report["limits"], "", "## Provenance", ""])
    git = report["provenance"]["git"]
    lines.extend([f"- Git commit: `{_md(git['commit'])}`", f"- Git describe: `{_md(git['describe'])}`"])
    hashes = report["provenance"]["system_instruction_sha256"]
    if hashes:
        lines.extend([f"- System-instruction SHA-256 ({_md(protocol)}): `{_md(value)}`"
                      for protocol, value in sorted(hashes.items())])
    else:
        lines.append("- System-instruction SHA-256: unknown")
    lines.extend(["", "| Input | Status | SHA-256 | Size (bytes) | Modified (UTC) |", "|---|---|---|---:|---|"])
    for role, item in report["provenance"]["inputs"].items():
        lines.append("| " + " | ".join(_md(value if value is not None else "n/a") for value in (
            f"{role}: {item['path'] or 'not supplied'}", item["status"], item.get("sha256"),
            item.get("size_bytes"), item.get("modified_utc"),
        )) + " |")
    lines.append("")
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", help="JSON report written by eval.analyze --json")
    parser.add_argument("--speed", help="JSON report written by eval.speed_report --json")
    parser.add_argument("--approvals", help="JSON report written by eval.approval_trials report")
    parser.add_argument("--human", help="human-arm report JSON or imported human-run JSONL")
    parser.add_argument("--manifest", help="runner manifest JSON")
    parser.add_argument("--out", required=True, help="Markdown report path")
    parser.add_argument("--json", dest="json_out", required=True, help="JSON evidence path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = build_report(
            analysis_path=args.analysis, speed_path=args.speed, approvals_path=args.approvals,
            human_path=args.human, manifest_path=args.manifest,
        )
        markdown_path, json_path = Path(args.out), Path(args.json_out)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(render_markdown(report), encoding="utf-8")
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {markdown_path} and {json_path}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
