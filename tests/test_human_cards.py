import csv
import re
from html.parser import HTMLParser

import pytest

from eval.human_cards import generate_kit
from eval.scenarios import generate
from saakshi.numwords import EN_DIGITS, EN_ONES, EN_TENS, HI_0_99, PA_0_99


class _CardText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cards = []
        self.current = None
        self._ignored = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"style", "script"}:
            self._ignored += 1
        if tag == "article" and "data-card-id" in attributes:
            self.current = {
                "card_id": attributes["data-card-id"],
                "scenario_id": attributes["data-scenario-id"],
                "text": [],
            }
            self.cards.append(self.current)

    def handle_endtag(self, tag):
        if tag in {"style", "script"}:
            self._ignored -= 1
        if tag == "article":
            self.current = None

    def handle_data(self, data):
        if self.current is not None and not self._ignored:
            self.current["text"].append(data)


def _read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_cards_are_seeded_anonymous_and_match_the_hidden_key(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    result = generate_kit(seed=20261203, pairs=1, sales=12, out=first)
    generate_kit(seed=20261203, pairs=1, sales=12, out=second)

    assert result["cards"] == 12 and result["operators"] == ["P1", "P2"]
    assert sorted(path.name for path in first.iterdir()) == [
        "P1.html",
        "P2.html",
        "key.csv",
        "scores_template.csv",
    ]
    assert {path.name: path.read_bytes() for path in first.iterdir()} == {
        path.name: path.read_bytes() for path in second.iterdir()
    }

    key = _read_csv(first / "key.csv")
    scores = _read_csv(first / "scores_template.csv")
    assert len(key) == len(scores) == 12
    assert {row["operator_person"] for row in key} == {"P1", "P2"}
    assert all(row["seller_person"] in {"P1", "P2"} for row in key)
    assert sum(row["violation"] != "none" for row in key) <= 2
    assert sum(row["self_correct"] == "yes" for row in key) <= 1
    assert [row["card_id"] for row in scores] == [row["card_id"] for row in key]
    assert all(not row["sale_id"] and row["noise_label"] for row in scores)

    by_card = {row["card_id"]: row for row in key}
    markup_cards = {}
    for operator in result["operators"]:
        parser = _CardText()
        parser.feed((first / f"{operator}.html").read_text(encoding="utf-8"))
        assert len(parser.cards) == 6
        for card in parser.cards:
            markup_cards[card["card_id"]] = card
            assert card["scenario_id"] == by_card[card["card_id"]]["scenario_id"]
            visible = " ".join(card["text"])
            values = by_card[card["card_id"]]
            weight = divmod(int(values["total_kg"]), 100)
            assert f"{weight[0]} q {weight[1]} kg" in visible
            assert f"{float(values['moisture_pct']):g}%" in visible
            assert f"INR {int(values['rate_per_quintal']):,}" in visible

    generated = generate(
        12,
        seed=20261203,
        split="human",
        violation_share=2 / 12,
        self_correct_share=1 / 12,
        id_prefix="H1B0",
    )
    expected = {scenario.scenario_id: scenario for scenario in generated}
    for row in key:
        scenario = expected[row["scenario_id"]]
        assert int(row["total_kg"]) == scenario.total_kg
        assert row["seller_name"] == scenario.seller_latin
        assert row["violation"] == scenario.violation
        assert row["language"] == scenario.language

    all_number_words = set(HI_0_99 + PA_0_99 + EN_DIGITS + EN_ONES + EN_TENS)
    for card in markup_cards.values():
        visible = " ".join(card["text"])
        for word in all_number_words:
            assert not re.search(rf"(?<!\w){re.escape(word)}(?!\w)", visible, re.IGNORECASE)

    hi_cards = [
        markup_cards[row["card_id"]]
        for row in key
        if row["language"] == "hi"
    ]
    pa_cards = [
        markup_cards[row["card_id"]]
        for row in key
        if row["language"] == "pa"
    ]
    assert hi_cards and any(re.search(r"[०-९]", " ".join(card["text"])) for card in hi_cards)
    assert pa_cards and any(re.search(r"[੦-੯]", " ".join(card["text"])) for card in pa_cards)


@pytest.mark.parametrize(
    ("pairs", "sales", "message"),
    [(4, 12, "--pairs"), (1, 6, "--sales")],
)
def test_card_generation_rejects_out_of_protocol_sizes(tmp_path, pairs, sales, message):
    with pytest.raises(ValueError, match=message):
        generate_kit(seed=1, pairs=pairs, sales=sales, out=tmp_path)
