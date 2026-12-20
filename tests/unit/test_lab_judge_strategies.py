"""The four trend strategies (docs/PLAN.md, PLUMB 11a), against holdings worked by hand."""

from __future__ import annotations

import datetime
import math

import numpy as np
import pytest

from lab import judge_book, judge_sources
from lab import judge_strategies as js

DAYS = 330
FULL = judge_book.FULL


def _closes(seed: int = 3) -> js.Grid:
    """Seeded random walks in whole pence, ten kinds."""
    steps = np.random.default_rng(seed).normal(0.0004, 0.01, (DAYS, js.KINDS))
    return np.asarray(np.round(10_000 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)


def _by_hand(name: str, c: js.Grid, t: int) -> list[int]:
    """What `name` decides at close `t`, worked in plain lists from its source's rule."""
    row, risky = [0] * js.KINDS, range(js.RISKY)
    if name == "trend blend":
        for a in risky:
            looks = sum(t >= lag and c[t][a] > c[t - lag][a] for lag in (21, 63, 252))
            row[a] = looks * FULL // 27
    elif name == "dual momentum" and t >= 252:
        g = [c[t][a] / c[t - 252][a] for a in range(js.KINDS)]
        best = 0 if g[0] >= g[1] else 1
        row[best] = FULL if g[0] > g[9] else 0
    elif name == "asset-class ranking" and t >= 252:
        score = {a: sum(c[t][a] / c[t - lag][a] for lag in (63, 126, 252)) for a in risky}
        for a in sorted(risky, key=lambda a: (-score[a], a))[:3]:
            row[a] = FULL // 3
    elif name == "ten-month average" and t >= 209:
        for a in risky:
            row[a] = FULL // 9 if c[t][a] * 210 > sum(int(x) for x in c[t - 209 : t + 1, a]) else 0
    return row


@pytest.mark.parametrize("name", list(js.THE_FOUR))
def test_each_trend_strategy_holds_what_its_published_rule_says(name: str) -> None:
    """PF71: each rule's own indicator and setting, checked day by day against a plain worked
    case; and held up to a day moves when later days are added, whole account never passed."""
    c = _closes()
    got = js.held(name, c)
    assert [list(got[t + 1]) for t in range(DAYS - 1)] == [
        _by_hand(name, c, t) for t in range(DAYS - 1)
    ]
    assert got.any() and (got >= 0).all() and (got.sum(axis=1) <= FULL).all() and not got[0].any()
    judge_book.run(c, got, 1_000_000, judge_book.Costs())  # the account can hold it, never over
    cut = 300
    assert (js.held(name, c[:cut]) == got[:cut]).all()


@pytest.mark.parametrize("name", list(js.THE_FOUR))
def test_a_days_own_close_never_reaches_its_own_holding(name: str) -> None:
    """PF72: a day opens away from its close, so changing a close moves tomorrow, not today."""
    c = _closes()
    other = c.copy()
    other[310] = other[310] * 3 + 7
    moved = np.flatnonzero((js.held(name, c) != js.held(name, other)).any(axis=1))
    assert moved.size == 0 or moved.min() > 310


def test_a_rule_is_fed_whole_pence_of_the_ten_kinds_and_nothing_else() -> None:
    """PF70: a float price, a missing kind or a zero price is refused by name, never read."""
    c = _closes()
    bads: list[js.Grid] = [c.astype(np.float64), c[:, :9], np.zeros_like(c)]
    for bad in bads:
        with pytest.raises(ValueError, match="whole pence"):
            js.held("trend blend", bad)


def _dates() -> js.Dates:
    """The sessions' own days: weekdays from 2020, DAYS of them."""
    days = np.arange("2020-01-01", "2022-06-01", dtype="datetime64[D]")
    return np.asarray([d for d in days if d.astype(datetime.date).weekday() < 5][:DAYS])


def _mean(c: js.Grid, t: int, n: int) -> float:
    """The plain average of kind 0's last `n` closes, today's included."""
    return sum(int(x) for x in c[t - n + 1 : t + 1, 0]) / n


def _other_by_hand(name: str, c: js.Grid, dates: js.Dates, t: int, state: list[bool]) -> list[int]:
    """What `name` decides at close `t`, in plain lists; `state` is the pullback's holding flag."""
    row, day = [0] * js.KINDS, [d.astype(datetime.date) for d in dates]
    if name == "index pullback" and t >= 199:
        g = sum(max(int(c[k][0]) - int(c[k - 1][0]), 0) for k in (t - 1, t))
        lo = sum(max(int(c[k - 1][0]) - int(c[k][0]), 0) for k in (t - 1, t))
        up200, up5 = c[t][0] > _mean(c, t, 200), c[t][0] > _mean(c, t, 5)
        state[0] = (state[0] and not up5) or (up200 and 19 * g < lo)
        row[0] = FULL if state[0] else 0
    elif name == "month-end rebalancing flow":
        before = [k for k in range(t) if (day[k].year, day[k].month) != (day[t].year, day[t].month)]
        if before and day[t].day >= 25:
            gain = [c[t][a] / c[before[-1]][a] for a in (0, 5)]
            if gain[0] != gain[1]:
                row[5 if gain[0] > gain[1] else 0] = FULL
    elif name == "risk-balanced holding" and t >= 252:
        sd = []
        for a in range(js.RISKY):
            r = [int(c[k][a]) / int(c[k - 1][a]) - 1 for k in range(t - 251, t + 1)]
            sd.append(math.sqrt(sum((x - sum(r) / 252) ** 2 for x in r) / 252))
        inv = [1 / s for s in sd]
        row[: js.RISKY] = [math.floor(FULL * x / sum(inv)) for x in inv]
    elif name == "turn of the month":
        row[0] = FULL if day[t].day >= 28 or day[t].day <= 2 else 0
    return row


def _leak(name: str, c: js.Grid, dates: js.Dates) -> bool:
    """True when the close of the first month's first session from day 310 changes some holding on
    or before it: the leak it hunts, on a day a month-end rule reads the close before."""
    months = dates.astype("datetime64[M]")
    day = 310 + int(np.flatnonzero(months[310:] != months[309:-1])[0])
    seen = js.held(name, c, dates)[: day + 1]
    for close in (c[day] * 3 + 7, c[day] // 3 + 1):  # up and down, so a peek's flip is seen
        other = c.copy()
        other[day] = close
        if (js.held(name, other, dates)[: day + 1] != seen).any():
            return True
    return False


def _peeking(closes: js.Grid, _dates: js.Dates) -> js.Grid:
    """A rule fed the next day's close on purpose: shares held when tomorrow closes up."""
    out = np.zeros(closes.shape, dtype=np.int64)
    out[:-1, 0] = np.where(closes[1:, 0] > closes[:-1, 0], FULL, 0)
    return out


@pytest.mark.parametrize("name", list(js.OTHER_FOUR))
def test_each_of_the_other_four_holds_what_its_published_rule_says_and_never_reads_a_later_day(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PLUMB 11b-i: each rule's own indicator and setting against a plain worked case; never over
    the account or below nothing; no holding moves when later days are added, 20 of 20 markets; a
    rule fed the next day's close on purpose is caught; the sessions' own days are required."""
    dates = _dates()
    for seed in range(20):
        c = _closes(seed)
        got, state = js.held(name, c, dates), [False]
        hand = [_other_by_hand(name, c, dates, t, state) for t in range(DAYS - 1)]
        turns = dates.astype("datetime64[M]")
        taken = [
            t
            for t in range(DAYS - 1)
            if js.SOURCES[name].our_timing == js.EVERY_CLOSE or turns[t] != turns[t + 1]
        ]
        assert [list(got[t + 1]) for t in taken] == [hand[t] for t in taken]
        assert (got >= 0).all() and (got.sum(axis=1) <= FULL).all() and not got[0].any()
        assert (js.held(name, c[:300], dates[:300]) == got[:300]).all()
        assert not _leak(name, c, dates)
    assert got.any()
    judge_book.run(c, got, 1_000_000, judge_book.Costs())
    monkeypatch.setitem(js.OTHER_FOUR, name, _peeking)
    assert _leak(name, c, dates)
    monkeypatch.undo()
    for bad in (None, dates[:-1], dates[::-1], dates.astype("datetime64[s]")):
        with pytest.raises(ValueError, match="own days"):
            js.held(name, c, bad)


def test_the_eight_are_one_closed_list_and_a_ninth_raises_the_count() -> None:
    assert len(js.EIGHT) == 8 and len(set(js.EIGHT)) == 8
    assert set(js.EIGHT) == set(js.THE_FOUR) | set(js.OTHER_FOUR)
    assert js.trials(()) == 8
    assert js.trials(("a ninth",)) == 9
    assert js.trials(("a ninth", "a ninth")) == 9
    assert js.trials(("trend blend",)) == 8


def test_strategies_whose_days_move_together_over_six_tenths_count_as_one_bet() -> None:
    """PF73: strategies that are one bet are counted as one, not as many."""
    rng = np.random.default_rng(7)
    a = rng.normal(0.0, 0.01, 500)
    twin = a + rng.normal(0.0, 0.002, 500)  # moves with a at 0.98
    other = rng.normal(0.0, 0.01, 500)  # moves with a at -0.02
    assert js.bets({"a": a, "twin": twin, "other": other}) == 2
    assert js.bets({"a": a, "other": other}) == 2
    assert js.bets({"a": a, "still": np.zeros(500)}) == 2  # a book that never moves is its own bet
    assert js.bets({"x": a, "y": a + other, "z": other}) == 1  # x~y 0.65, y~z 0.74: one bet
    with pytest.raises(ValueError, match="b"):
        js.bets({"a": a, "b": a[:-1]})


def test_each_of_the_eight_names_its_source_where_its_author_ran_it_and_where_we_do() -> None:
    """PF74: each says where its author ran it and where we do, so none is judged blind."""
    said = js.SOURCES
    assert tuple(said) == js.EIGHT  # one record a strategy, in the closed list's order, no other
    for name in js.EIGHT:
        source = said[name]
        for part in (
            source.author,
            source.work,
            source.authors_market,
            source.authors_timing,
            source.our_market,
            source.our_timing,
        ):
            assert isinstance(part, str) and part.strip(), f"{name}: a part left empty"
        assert 1900 < source.year <= 2026, f"{name}: {source.year}"
        assert source.our_market == "the ten broad kinds", name
        monthly = source.authors_timing == "month-end"
        assert source.our_timing == (js.MONTH_TURN if monthly else js.EVERY_CLOSE), name
    assert said["dual momentum"].author == "Gary Antonacci"
    assert said["ten-month average"].author == "Mebane Faber"


def test_a_twin_with_a_day_of_no_figure_is_refused_by_name_never_counted_as_a_second_bet() -> None:
    """PF73: strategies that are one bet were counted as many; a twin with one day of no figure
    (not a number, or endless) is refused by its name and the day, never counted as a second bet."""
    rng = np.random.default_rng(7)
    a = rng.normal(0.0, 0.01, 500)
    twin = a + rng.normal(0.0, 0.002, 500)
    assert js.bets({"a": a, "twin": twin}) == 1
    for blank in (np.nan, np.inf):
        holed = twin.copy()
        holed[10] = blank
        with pytest.raises(ValueError, match="twin.*day 10"):
            js.bets({"a": a, "twin": holed})


def test_given_its_days_each_month_end_strategy_changes_what_it_holds_only_on_a_months_first_session(  # noqa: E501 - the check is named by the card
) -> None:
    """PF74: the five their authors ran at month-end change holdings only at a month's turn."""
    days = np.busday_offset(np.datetime64("2010-01-01"), np.arange(900), roll="forward").astype(
        "datetime64[D]"
    )
    steps = np.random.default_rng(7).normal(0.0004, 0.01, (900, js.KINDS))
    closes = np.asarray(np.round(10_000 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)
    months = days.astype("datetime64[M]")
    first = np.r_[False, months[1:] != months[:-1]]
    for name in (
        "trend blend",
        "dual momentum",
        "asset-class ranking",
        "ten-month average",
        "risk-balanced holding",
    ):
        held = js.held(name, closes, days)
        changed = np.r_[False, (held[1:] != held[:-1]).any(axis=1)]
        assert changed.any(), name
        assert not (
            changed & ~first
        ).any(), f"{name}: {int((changed & ~first).sum())} changes inside a month"
        assert "month" in judge_sources.SOURCE_OF[name].our_timing, name
