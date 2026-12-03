"""Generate anonymous volunteer sale cards and scoring sheets."""

from __future__ import annotations

import argparse
import csv
import html
import sys
from pathlib import Path
from typing import Any

from eval.scenarios import Scenario, generate

KEY_FIELDS = (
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
)
SCORE_FIELDS = (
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
)
_DIGITS = {
    "hi": str.maketrans("0123456789", "०१२३४५६७८९"),
    "pa": str.maketrans("0123456789", "੦੧੨੩੪੫੬੭੮੯"),
}


def _local_digits(value: str, language: str) -> str:
    return value.translate(_DIGITS[language]) if language in _DIGITS else value


def _display(value: str, language: str) -> str:
    local = _local_digits(value, language)
    return value if local == value else f"{value} / {local}"


def _weight(quintals: int, extra_kg: int) -> str:
    return f"{quintals} q {extra_kg} kg"


def _correction(scenario: Scenario) -> str | None:
    correction = scenario.self_correct
    if correction is None:
        return None
    if correction["field"] == "rate":
        return f"Rate first: INR {correction['wrong']}; then: INR {scenario.rate}"
    if correction["field"] == "quintals":
        return (
            f"Weight first: {_weight(correction['wrong'], scenario.extra_kg)}; "
            f"then: {_weight(scenario.quintals, scenario.extra_kg)}"
        )
    raise ValueError(f"Unsupported self-correction field: {correction['field']}")


def _card_markup(card: dict[str, Any]) -> str:
    scenario: Scenario = card["scenario"]
    language = scenario.language
    rows = [
        ("Seller", scenario.seller_latin),
        ("Crop", scenario.crop.title()),
        ("Weight", _display(_weight(scenario.quintals, scenario.extra_kg), language)),
        ("Moisture", _display(f"{scenario.moisture:g}%", language)),
        ("Rate", _display(f"INR {scenario.rate:,}", language)),
    ]
    correction = _correction(scenario)
    if correction is not None:
        rows.append(("Correction", _display(correction, language)))
    content = "\n".join(
        f'<p><strong>{label}:</strong> {html.escape(value)}</p>' for label, value in rows
    )
    card_id = html.escape(card["card_id"], quote=True)
    scenario_id = html.escape(scenario.scenario_id, quote=True)
    operator = html.escape(card["operator_person"])
    return (
        f'<article class="card" data-card-id="{card_id}" data-scenario-id="{scenario_id}">'
        f'<header><span>Card ID</span><strong>{card_id}</strong><span>Operator {operator}</span></header>'
        f"{content}</article>"
    )


def _render_page(operator_person: str, cards: list[dict[str, Any]]) -> str:
    body = "\n".join(_card_markup(card) for card in cards)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cards for operator {operator_person}</title>
<style>
@page {{ size: A4 portrait; margin: 12mm; }}
* {{ box-sizing: border-box; }}
body {{ color: #111; font: 20pt/1.35 Arial, sans-serif; margin: 0 auto; max-width: 190mm; }}
h1 {{ font-size: 24pt; margin: 0 0 8mm; }}
.card {{ border: 2px solid #222; break-inside: avoid; min-height: 126mm; padding: 8mm; }}
.card:nth-of-type(even) {{ break-after: page; }}
.card header {{ align-items: baseline; border-bottom: 1px solid #777; display: flex; flex-wrap: wrap; gap: 5mm; justify-content: space-between; padding-bottom: 3mm; }}
.card p {{ margin: 5mm 0; overflow-wrap: anywhere; }}
.card strong {{ font-weight: 700; }}
@media screen {{ body {{ padding: 10mm; }} .card {{ margin-bottom: 8mm; }} }}
</style>
</head>
<body>
<h1>Operator {operator_person}</h1>
{body}
</body>
</html>
"""


def generate_kit(*, seed: int, pairs: int, sales: int, out: str | Path) -> dict[str, Any]:
    if not 1 <= pairs <= 3:
        raise ValueError("--pairs must be between 1 and 3 so anonymous ids stay within P1-P6.")
    if sales < 12 or sales % 12:
        raise ValueError("--sales must be a positive multiple of 12 per pair.")

    all_cards: list[dict[str, Any]] = []
    pages: dict[str, list[dict[str, Any]]] = {}
    for pair_no in range(1, pairs + 1):
        pair_cards: list[dict[str, Any]] = []
        for block_no in range(sales // 12):
            scenarios = generate(
                12,
                seed=seed + (pair_no - 1) * 10_000 + block_no,
                split="human",
                violation_share=2 / 12,
                self_correct_share=1 / 12,
                id_prefix=f"H{pair_no}B{block_no}",
            )
            for offset, scenario in enumerate(scenarios):
                sale_number = block_no * 12 + offset + 1
                first_person = pair_no * 2 - 1
                operator_number = first_person if (sale_number - 1) // 6 % 2 == 0 else first_person + 1
                operator_person = f"P{operator_number}"
                seller_person = f"P{first_person + 1 if operator_number == first_person else first_person}"
                card = {
                    "card_id": f"P{pair_no}-S{sale_number:03d}",
                    "pair": pair_no,
                    "operator_person": operator_person,
                    "seller_person": seller_person,
                    "scenario": scenario,
                }
                pair_cards.append(card)
                pages.setdefault(operator_person, []).append(card)
        if sum(card["scenario"].violation != "none" for card in pair_cards) > 2 * (sales // 12):
            raise RuntimeError(f"Generated too many seeded violations for pair {pair_no}.")
        if sum(card["scenario"].self_correct is not None for card in pair_cards) > sales // 12:
            raise RuntimeError(f"Generated too many self-corrections for pair {pair_no}.")
        all_cards.extend(pair_cards)

    output = Path(out)
    output.mkdir(parents=True, exist_ok=True)
    for operator_person, cards in sorted(pages.items()):
        (output / f"{operator_person}.html").write_text(
            _render_page(operator_person, cards), encoding="utf-8"
        )

    with (output / "key.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=KEY_FIELDS)
        writer.writeheader()
        for card in all_cards:
            scenario: Scenario = card["scenario"]
            writer.writerow(
                {
                    "card_id": card["card_id"],
                    "scenario_id": scenario.scenario_id,
                    "pair": card["pair"],
                    "operator_person": card["operator_person"],
                    "seller_person": card["seller_person"],
                    "language": scenario.language,
                    "noise_label": scenario.noise,
                    "total_kg": scenario.total_kg,
                    "moisture_pct": f"{scenario.moisture:g}",
                    "rate_per_quintal": scenario.rate,
                    "seller_name": scenario.seller_latin,
                    "violation": scenario.violation,
                    "self_correct": "yes" if scenario.self_correct else "no",
                }
            )

    with (output / "scores_template.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=SCORE_FIELDS)
        writer.writeheader()
        for card in all_cards:
            scenario = card["scenario"]
            writer.writerow(
                {
                    "card_id": card["card_id"],
                    "sale_id": "",
                    "operator_person": card["operator_person"],
                    "seller_person": card["seller_person"],
                    "language": scenario.language,
                    "noise_label": scenario.noise,
                    "noise_dba": "",
                    "how_confirmed_seller": "",
                    "how_confirmed_operator": "",
                    "restarted": "",
                    "notes": "",
                }
            )
    return {"out": str(output), "cards": len(all_cards), "operators": sorted(pages)}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261203)
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--sales", type=int, default=12, help="sales per volunteer pair; use multiples of 12")
    parser.add_argument("--out", default="human_kit/")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = generate_kit(seed=args.seed, pairs=args.pairs, sales=args.sales, out=args.out)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        f"Wrote {result['cards']} cards for {len(result['operators'])} operators to {result['out']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
