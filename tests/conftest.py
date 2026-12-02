import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from saakshi.engine import SaleEngine  # noqa: E402


class FakeClock:
    def __init__(self, t: float = 1_800_000_000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


GOOD = dict(seller_name="Gurmeet Singh", crop="wheat", quintals=52, extra_kg=40,
            moisture_pct=11, rate_per_quintal=2585)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def engine(clock: FakeClock) -> SaleEngine:
    return SaleEngine(clock=clock, operator_id="operator@centre")


@pytest.fixture
def good() -> dict:
    return dict(GOOD)
