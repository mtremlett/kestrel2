"""balanced: the plain four-asset holding's equal-risk shares (RB-1007)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal


def _days(end: date, n: int) -> list[date]:
    out: list[date] = []
    d = end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


def _closes(yearly: float, n: int) -> list[tuple[date, Decimal]]:
    daily = yearly / 252**0.5
    price, out = 100.0, []
    for k, d in enumerate(_days(date(2026, 12, 31), n)):
        out.append((d, Decimal(str(round(price, 6)))))
        price *= 1 + daily * (1 if k % 2 == 0 else -1)
    return out


def test_four_lines_swinging_ten_twenty_twenty_forty_get_pounds_in_proportion_inside_the_open_risk_cap() -> (  # noqa: E501 - the check is named by the card
    None
):
    from desk.balanced import equal_risk_shares

    swings = {"VUAG": 0.10, "SGLN": 0.20, "CMOD": 0.20, "IDTL": 0.40}
    closes = {s: _closes(v, 300) for s, v in swings.items()}
    closes["IDTL"].append((date(2027, 1, 4), closes["IDTL"][-1][1] * 3))  # after the month end
    last = {s: c[-1][1] for s, c in closes.items() if s != "IDTL"}
    last["IDTL"] = closes["IDTL"][-2][1]
    stops = {s: p * Decimal("0.9") for s, p in last.items()}
    capital, cap, held = Decimal(1_000_000), Decimal("0.03"), {"IITU": Decimal(5_000)}
    sized = equal_risk_shares(closes, stops, held, capital, cap, on=date(2027, 1, 4))
    assert sized.short == ()
    pounds = {s: sized.shares[s] * last[s] for s in swings}
    for s, ratio in (("VUAG", 4), ("SGLN", 2), ("CMOD", 2)):
        assert abs(pounds[s] / pounds["IDTL"] - ratio) < Decimal("0.1") * ratio, (s, pounds)
    risk = sum((sized.shares[s] * (last[s] - stops[s]) for s in swings), Decimal(0))
    room = capital * cap - held["IITU"]
    assert Decimal("0.95") * room < risk <= room
    full = equal_risk_shares(closes, stops, {"IITU": capital * cap}, capital, cap, date(2027, 1, 4))
    assert full.short == () and set(full.shares.values()) == {0}
    closes["CMOD"] = closes["CMOD"][-100:]
    short = equal_risk_shares(closes, stops, held, capital, cap, on=date(2027, 1, 4))
    assert short.short == ("CMOD",) and dict(short.shares) == {}
