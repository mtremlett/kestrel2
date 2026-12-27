"""The two controls a single-share answer is read against: chance days and the strongest held."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.share_controls import Trade, on_chance_days, strongest_held

START = date(2024, 1, 1)


def _line(first: int, last: int, gain: float) -> list[Bar]:
    """Bars on days first to last, rising evenly by `gain` over the whole run."""
    span = last - first
    out = []
    for n in range(first, last + 1):
        c = Decimal(str(round(100 * (1 + gain * (n - first) / span), 6)))
        out.append(Bar(START + timedelta(n), c, c, c, c, 1000))
    return out


def test_chance_days_keep_share_and_hold_reach_every_allowed_day_and_the_strongest_are_held() -> (
    None
):
    """AAA trades days 0 to 19 and BBB days 5 to 24; held 3 and 4 sessions, AAA may be bought on
    its first 17 days and BBB on its first 16, no other."""
    traded = {
        "AAA": [START + timedelta(n) for n in range(20)],
        "BBB": [START + timedelta(n) for n in range(5, 25)],
    }
    trades = (Trade("AAA", START + timedelta(2), 3), Trade("BBB", START + timedelta(10), 4))
    once = on_chance_days(trades, traded, seed=7)
    assert once == on_chance_days(trades, traded, seed=7), "one seed gave two sets of days"
    assert [(t.name, t.hold) for t in once] == [("AAA", 3), ("BBB", 4)]
    seen: dict[str, set[date]] = {"AAA": set(), "BBB": set()}
    for seed in range(200):
        for t in on_chance_days(trades, traded, seed=seed):
            seen[t.name].add(t.day)
    assert seen["AAA"] == set(traded["AAA"][:17]), sorted(set(traded["AAA"][:17]) ^ seen["AAA"])
    assert seen["BBB"] == set(traded["BBB"][:16]), sorted(set(traded["BBB"][:16]) ^ seen["BBB"])
    bars = {"SLOW": _line(0, 40, 0.1), "FAST": _line(0, 40, 0.5), "MID": _line(0, 40, 0.3)}
    bars["LATE"] = _line(25, 40, 3.0)  #: rises most, but is not listed on the first day
    days = [START + timedelta(20), START + timedelta(40)]
    held = strongest_held(bars, days, back=10, top=2)
    assert held[days[0]] == ("FAST", "MID"), held
    assert held[days[1]] == ("LATE", "FAST"), held
