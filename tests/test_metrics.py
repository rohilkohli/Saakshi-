from decimal import Decimal

import numpy as np

from saakshi.metrics import summarize
from saakshi.models import Confirmation, Party, Protocol, Sale, SaleState, SaleValues


def _sale(
    methods: tuple[str, ...],
    *,
    first_confirm_after_readback: float = 3.0,
    second_confirm_gap: float = 7.0,
    total_confirmation_time: float | None = None,
) -> Sale:
    readback_at = 100.0
    first_confirm_at = readback_at + first_confirm_after_readback
    both_confirmed_at = first_confirm_at + second_confirm_gap if len(methods) == 2 else None
    confirmations = {}
    for index, (party, method) in enumerate(zip((Party.SELLER, Party.OPERATOR), methods)):
        confirm_at = first_confirm_at if index == 0 else both_confirmed_at
        assert confirm_at is not None
        confirmations[party] = Confirmation(
            party=party,
            version=2 if total_confirmation_time is not None else 1,
            decision="confirm",
            method=method,
            at=confirm_at,
        )
    confirmation_time = first_confirm_after_readback + second_confirm_gap
    first_readback_at = (
        readback_at - (total_confirmation_time - confirmation_time)
        if total_confirmation_time is not None else readback_at
    )
    return Sale(
        sale_id="SK-0001",
        operator_id="operator@centre",
        protocol=Protocol.CLOSED_LOOP,
        created_at=90.0,
        state=SaleState.COMMITTED if len(methods) == 2 else SaleState.AWAITING_CONFIRMATION,
        version=2 if total_confirmation_time is not None else 1,
        values=SaleValues(
            crop="wheat",
            seller_name="Test Seller",
            total_kg=Decimal("5240"),
            moisture_pct=Decimal("11"),
            rate_per_quintal=Decimal("2585"),
        ),
        scale_kg=None,
        flags=[],
        confirmations=confirmations,
        first_readback_at=first_readback_at,
        readback_started_at=readback_at,
        both_confirmed_at=both_confirmed_at,
    )


def test_sale_methods_and_summary_groups_include_only_timed_two_party_sales():
    voice = _sale(("voice", "voice"))
    corrected_voice = _sale(
        ("voice", "voice"),
        first_confirm_after_readback=5,
        second_confirm_gap=10,
        total_confirmation_time=25,
    )
    tap = _sale(("tap", "tap"), first_confirm_after_readback=5, second_confirm_gap=15)
    mixed = _sale(("voice", "tap"), first_confirm_after_readback=10, second_confirm_gap=20)
    incomplete = _sale(("voice",))

    assert mixed.metrics()["confirmation_methods"] == ["tap", "voice"]
    assert incomplete.metrics()["confirmation_methods"] is None

    result = summarize([voice, corrected_voice, tap, mixed, incomplete], now=200)
    by_method = result["confirmation_time_by_method"]
    assert set(by_method) == {"voice+voice", "tap+tap", "mixed"}
    assert by_method["voice+voice"]["n"] == 2
    assert by_method["voice+voice"]["median"] == np.percentile([10, 15], 50)
    assert by_method["voice+voice"]["p90"] == np.percentile([10, 15], 90)
    assert by_method["voice+voice"]["max"] == 15
    assert by_method["tap+tap"]["n"] == 1 and by_method["tap+tap"]["max"] == 20
    assert by_method["mixed"]["n"] == 1 and by_method["mixed"]["max"] == 30
    assert corrected_voice.metrics()["confirmation_time_s"] == 15
    assert corrected_voice.metrics()["total_confirmation_time_s"] == 25
    assert corrected_voice.metrics()["first_confirm_after_readback_s"] == 5
    assert corrected_voice.metrics()["second_confirm_gap_s"] == 10


def test_summary_has_empty_method_groups_for_no_sales():
    result = summarize([], now=200)
    assert result["confirmation_time_by_method"] == {
        "voice+voice": {"n": 0, "median": None, "p90": None, "mean": None, "min": None, "max": None},
        "tap+tap": {"n": 0, "median": None, "p90": None, "mean": None, "min": None, "max": None},
        "mixed": {"n": 0, "median": None, "p90": None, "mean": None, "min": None, "max": None},
    }
