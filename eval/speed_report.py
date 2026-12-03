"""Report confirmation-time spreads from simulated, human, and typed-entry data."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

from eval.analyze import Run, load_runs
from saakshi.metrics import describe

LOW_N_NOTE = "n below 10: the spread is shown, but p90 is not reliable"
CAVEAT = (
    "**Confirmation time** is read-back start to second confirmation, per final version; `total` adds earlier rounds. "
    "With simulated speakers it includes the simulated reaction delay and the agent's talking time, so it measures the "
    "system's turn-taking cost, not how fast real people confirm. For real timing run **5 to 10 volunteer sessions** "
    "(synthetic data, spoken script, consent, no recording kept) and report the distribution next to the simulated one."
)
METHOD_GROUPS = ("voice+voice", "tap+tap", "mixed")
SPREAD_FIELDS = ("n", "median", "p90", "max")


def _spread(values: list[float]) -> dict[str, Any]:
    described = describe(values)
    result = {key: described[key] for key in SPREAD_FIELDS}
    result["note"] = LOW_N_NOTE if 0 < result["n"] < 10 else None
    return result


def _metric_value(metrics: dict[str, Any], key: str, sale_index: int) -> float | None:
    value = metrics.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
        raise ValueError(f"Human sale {sale_index} has an invalid {key} value.")
    return float(value)


def _read_human(path: str | Path) -> list[dict[str, Any]]:
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read human state export: {exc}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("sales"), list):
        raise ValueError("Human state export must be a JSON object with a sales array.")
    sales = document["sales"]
    for index, sale in enumerate(sales, 1):
        if not isinstance(sale, dict) or not isinstance(sale.get("metrics"), dict):
            raise ValueError(f"Human sale {index} must include a metrics object.")
    return sales


def _human_report(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        return {
            "provided": False,
            "confirmation_time_s": _spread([]),
            "total_confirmation_time_s": _spread([]),
            "first_confirm_after_readback_s": _spread([]),
            "second_confirm_gap_s": _spread([]),
            "confirmation_time_by_method": {group: _spread([]) for group in METHOD_GROUPS},
        }

    sales = _read_human(path)
    metric_names = (
        "confirmation_time_s",
        "total_confirmation_time_s",
        "first_confirm_after_readback_s",
        "second_confirm_gap_s",
    )
    values: dict[str, list[float]] = {name: [] for name in metric_names}
    method_values: dict[str, list[float]] = {group: [] for group in METHOD_GROUPS}
    for index, sale in enumerate(sales, 1):
        metrics = sale["metrics"]
        for name in metric_names:
            value = _metric_value(metrics, name, index)
            if value is not None:
                values[name].append(value)

        duration = _metric_value(metrics, "confirmation_time_s", index)
        methods = metrics.get("confirmation_methods")
        if duration is None or methods is None:
            continue
        if (
            not isinstance(methods, list)
            or len(methods) != 2
            or any(not isinstance(method, str) or method not in {"voice", "tap"} for method in methods)
        ):
            raise ValueError(f"Human sale {index} has invalid confirmation_methods.")
        pair = tuple(sorted(methods))
        group = "mixed" if pair == ("tap", "voice") else "+".join(pair)
        if group not in method_values:
            raise ValueError(f"Human sale {index} has unsupported confirmation methods.")
        method_values[group].append(duration)

    return {
        "provided": True,
        **{name: _spread(items) for name, items in values.items()},
        "confirmation_time_by_method": {
            group: _spread(items) for group, items in method_values.items()
        },
    }


def _sim_report(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        runs: list[Run] = []
        provided = False
    else:
        try:
            runs = load_runs(path)
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            raise ValueError(f"Could not read simulated run records: {exc}") from exc
        provided = True
    eligible = [run for run in runs if run.protocol == "closed_loop" and run.has_record]
    return {
        "provided": provided,
        "protocol": "closed_loop",
        "confirmation_time_s": _spread(
            [run.confirmation_time_s for run in eligible if run.confirmation_time_s is not None]
        ),
        "total_confirmation_time_s": _spread(
            [run.total_confirmation_time_s for run in eligible if run.total_confirmation_time_s is not None]
        ),
        "first_confirm_after_readback_s": None,
        "second_confirm_gap_s": None,
        "confirmation_time_by_method": None,
    }


def _read_typed(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        return {"provided": False, "seconds": _spread([])}
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or "seconds" not in reader.fieldnames:
                raise ValueError("Typed-entry CSV must contain a 'seconds' column.")
            values = []
            for row_number, row in enumerate(reader, 2):
                raw = row.get("seconds")
                try:
                    value = float(raw) if raw is not None else math.nan
                except ValueError as exc:
                    raise ValueError(f"Typed-entry CSV row {row_number} has an invalid seconds value.") from exc
                if not math.isfinite(value) or value < 0:
                    raise ValueError(f"Typed-entry CSV row {row_number} has an invalid seconds value.")
                values.append(value)
    except OSError as exc:
        raise ValueError(f"Could not read typed-entry CSV: {exc}") from exc
    return {"provided": True, "seconds": _spread(values)}


def build_report(
    *,
    sim_path: str | Path | None = None,
    human_path: str | Path | None = None,
    typed_path: str | Path | None = None,
) -> dict[str, Any]:
    return {
        "sim": _sim_report(sim_path),
        "human": _human_report(human_path),
        "typed": _read_typed(typed_path),
        "caveat": CAVEAT,
    }


def _format(value: Any) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _render_source_table(
    title: str,
    rows: list[tuple[str, dict[str, Any] | None]],
    *,
    typed: bool = False,
) -> list[str]:
    columns = "| Measure | n | Median (s) | Maximum (s) |" if typed else "| Measure | n | Median (s) | p90 (s) | Maximum (s) |"
    separator = "|---|---:|---:|---:|" if typed else "|---|---:|---:|---:|---:|"
    lines = [f"## {title}", "", columns, separator]
    notes: list[str] = []
    for label, stats in rows:
        if stats is None:
            values = (label, "n/a", "n/a", "n/a") if typed else (label, "n/a", "n/a", "n/a", "n/a")
        else:
            base = (label, str(stats["n"]), _format(stats["median"]))
            values = base + (_format(stats["max"]),) if typed else base + (_format(stats["p90"]), _format(stats["max"]))
            if stats["note"]:
                notes.append(f"- {stats['note']} ({label}, n={stats['n']}).")
        lines.append("| " + " | ".join(values) + " |")
    if notes:
        lines.extend(["", *notes])
    lines.extend(["", f"**Caveat:** {CAVEAT}", ""])
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    sim = report["sim"]
    human = report["human"]
    typed = report["typed"]
    lines = ["# Confirmation-speed report", ""]
    if not sim["provided"]:
        lines.extend(["Simulated input not supplied.", ""])
    lines.extend(
        _render_source_table(
            "Simulated closed-loop runs",
            [
                ("Confirmation time (current version)", sim["confirmation_time_s"]),
                ("Total confirmation time (including corrections)", sim["total_confirmation_time_s"]),
                ("First confirmation after read-back", sim["first_confirm_after_readback_s"]),
                ("Gap to second confirmation", sim["second_confirm_gap_s"]),
            ],
        )
    )
    if not human["provided"]:
        lines.extend(["Human state input not supplied.", ""])
    human_rows: list[tuple[str, dict[str, Any] | None]] = [
        ("Confirmation time (all human sales)", human["confirmation_time_s"]),
        ("Total confirmation time (including corrections)", human["total_confirmation_time_s"]),
        ("First confirmation after read-back", human["first_confirm_after_readback_s"]),
        ("Gap to second confirmation", human["second_confirm_gap_s"]),
    ]
    human_rows.extend(
        (f"Confirmation time — {group}", human["confirmation_time_by_method"][group])
        for group in METHOD_GROUPS
    )
    lines.extend(_render_source_table("Human sessions", human_rows))
    if not typed["provided"]:
        lines.extend(["Typed-entry CSV input not supplied.", ""])
    lines.extend(_render_source_table("Typed-entry baseline", [("Typing time", typed["seconds"])], typed=True))
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sim", help="simulated run JSONL file")
    parser.add_argument("--human", help="JSON state export from GET /api/state")
    parser.add_argument("--typed", help="CSV baseline with a seconds column")
    parser.add_argument("--out", required=True, help="Markdown report path")
    parser.add_argument("--json", dest="json_out", required=True, help="JSON report path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = build_report(sim_path=args.sim, human_path=args.human, typed_path=args.typed)
        markdown_path, json_path = Path(args.out), Path(args.json_out)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(render_markdown(report), encoding="utf-8")
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    sources = [name for name, data in (("simulated", report["sim"]), ("human", report["human"]), ("typed", report["typed"])) if data["provided"]]
    print(f"Wrote {markdown_path} and {json_path}; sources: {', '.join(sources) if sources else 'none supplied'}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
