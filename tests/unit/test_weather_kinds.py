"""The desk names a market's weather as one of four kinds at any moment (RB-1118)."""

from datetime import date, timedelta
from decimal import Decimal

from desk import weather
from desk.store import Bar

START = date(2020, 1, 1)
#: each planted stretch: its sessions, its daily drift, and its swing (None: small, ever smaller)
STRETCHES: tuple[tuple[int, str, str | None], ...] = (
    (320, "0.003", None),
    (60, "0", None),
    (160, "-0.003", None),
    (30, "0", "0.04"),
)


def _planted() -> list[Bar]:
    closes = [Decimal(100)]
    for sessions, drift, swing in STRETCHES:
        for _ in range(sessions):
            n = len(closes)
            size = Decimal(swing) if swing else Decimal("0.002") - n * Decimal("0.000003")
            closes.append(closes[-1] * (1 + Decimal(drift) + (size if n % 2 else -size)))
    return [Bar(START + timedelta(days=n), c, c, c, c, 1) for n, c in enumerate(closes)]


def test_the_desk_names_one_of_four_kinds_at_any_moment_from_prices_known_then() -> None:
    bars = _planted()
    expected = {100: "warming", 320: "up", 380: "choppy", 540: "down", 570: "high swing"}
    for n, kind in expected.items():
        day, price = bars[n].day, bars[n].close
        assert weather.kind_at(bars[:n], day, price) == kind, n
        assert weather.kind_at(bars, day, price) == kind, f"later days changed day {n}"
    # the price of the moment is read, not that day's own close held in the store
    assert weather.kind_at(bars, bars[320].day, bars[320].close / 2) == "high swing"
