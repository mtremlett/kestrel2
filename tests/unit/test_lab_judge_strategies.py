"""The four trend strategies (docs/PLAN.md, PLUMB 11a), against holdings worked by hand."""

from __future__ import annotations

import datetime

import numpy as np
import pytest

from desk import venues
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
        row[best if g[0] > g[9] else js.BONDS] = FULL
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


def _owns_next(day: datetime.date) -> bool:
    """True when the second session after `day` is a month's last or among its first three."""
    ahead = venues.sessions("US", day.replace(day=1), day + datetime.timedelta(31))
    at = next(i for i, d in enumerate(ahead) if d > day) + 1
    earlier = sum(d.month == ahead[at].month for d in ahead[:at])
    return earlier < 3 or ahead[at + 1].month != ahead[at].month


def _pulled(c: js.Grid, t: int, held: bool) -> bool:
    """Whether the pullback holds after close `t`: out over the 5-day average, in on RSI under 5."""
    moves = [int(c[k][0]) - int(c[k - 1][0]) for k in range(1, t + 1)]
    g, lo = ((max(s * moves[0], 0) + max(s * moves[1], 0)) / 2 for s in (1, -1))
    for m in moves[2:]:
        g, lo = (g + max(m, 0)) / 2, (lo + max(-m, 0)) / 2
    up200, up5 = c[t][0] > _mean(c, t, 200), c[t][0] > _mean(c, t, 5)
    return bool(not up5 if held else up200 and 19 * g < lo)


def _other_by_hand(name: str, c: js.Grid, dates: js.Dates, t: int, state: list[bool]) -> list[int]:
    """What `name` decides at close `t`, in plain lists; `state` is the pullback's holding flag."""
    row, day = [0] * js.KINDS, [d.astype(datetime.date) for d in dates]
    if name == "index pullback" and t >= 199:
        state[0] = _pulled(c, t, state[0])
        row[0] = FULL if state[0] else 0
    elif name == "month-end rebalancing flow":
        before = [k for k in range(t) if (day[k].year, day[k].month) != (day[t].year, day[t].month)]
        if before and day[t].day >= 25:
            gain = [c[t][a] / c[before[-1]][a] for a in (0, 5)]
            if gain[0] != gain[1]:
                row[5 if gain[0] > gain[1] else 0] = FULL
    elif name == "turn of the month":
        row[0] = FULL if _owns_next(day[t]) else 0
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
    assert got.any() or name == "risk-balanced holding"  #: 36 month ends need over 3 years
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


def test_index_pullback_buys_on_wilders_rsi_as_the_cards_own_case_says() -> None:
    """RB-741: card T5-1b, case 1: bought on day 207, sold on 209; a two-day sum buys on 206."""
    fund = [100 + d for d in range(205)] + [300, 296, 292, 294, 296, 298]
    closes = np.tile(np.asarray(fund, dtype=np.int64)[:, None] * 100, (1, js.KINDS))
    assert list(np.flatnonzero(js.index_pullback(closes)[:, 0])) == [207, 208]


def test_turn_of_the_month_owns_the_last_session_and_the_first_three() -> None:
    """RB-741: Lakonishok and Smidt's days -1 to +3; a row held is owned to the next close, so it
    is held on 28 and 29 December 2023 and 2 and 3 January 2024, whatever days come later."""
    days = venues.sessions("US", datetime.date(2023, 12, 18), datetime.date(2024, 1, 19))
    dates = np.array(days, dtype="datetime64[D]")
    closes = np.full((len(days), js.KINDS), 100, dtype=np.int64)
    got = js.held("turn of the month", closes, dates)[:, 0]
    owned = [days[i].isoformat()[5:] for i in np.flatnonzero(got)]
    assert owned == ["12-28", "12-29", "01-02", "01-03"]
    assert (js.held("turn of the month", closes[:9], dates[:9])[:, 0] == got[:9]).all()


@pytest.mark.parametrize(
    ("name", "us", "wants"),
    [
        # 10 month-ends: equal keeps, over buys, equal keeps, under sells
        ("ten-month average", [100] * 10 + [118, 102, 90], [0] * 10 + [1111, 1111, 0]),
        # GEM: US beats cash over 12 month-ends, US shares; else the Treasuries
        ("dual momentum", [100] * 12 + [110, 90], [0] * 12 + [FULL, 0]),
    ],
)
def test_a_month_end_form_reads_its_authors_month_end_closes(
    name: str, us: list[int], wants: list[int]
) -> None:
    """RB-741: Faber's and Antonacci's looks are month-end closes, not 210 or 252 sessions."""
    days = np.arange("2019-01", "2020-04", dtype="datetime64[M]")[: len(us) + 1]
    dates = np.asarray([np.busday_offset(f"{m}-01", k, "forward") for m in days for k in (0, 9)])
    closes = np.full((len(dates), js.KINDS), 100, dtype=np.int64)
    closes[1::2, 0][: len(us)] = us  # each month's last close
    got = js.held(name, closes, dates)
    taken = got[2::2][: len(us)]  # the next month's first session
    assert list(taken[:, 0]) == wants
    assert not taken[:, 1 : js.BONDS].any() and not taken[:, js.RISKY].any()  # cash: unheld
    if name == "dual momentum":
        assert list(taken[12:, js.BONDS]) == [0, FULL]


@pytest.mark.parametrize("name", tuple(js.THE_FOUR))
def test_a_month_end_form_never_takes_the_last_row_for_a_month_end(name: str) -> None:
    """RB-741 (review of #6825): rows cut at any day of a month give the shared days' decisions."""
    traded = venues.sessions("US", datetime.date(2020, 1, 1), datetime.date(2021, 6, 30))
    dates = np.array(traded, dtype="datetime64[D]")
    steps = np.random.default_rng(11).normal(0.0004, 0.02, (len(traded), js.KINDS))
    closes = np.asarray(np.round(10_000 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)

    def decided(end: int) -> js.Grid:
        cut, days = closes[:end], dates[:end]
        if name in js.MONTHLY:
            return js._at_month_ends(cut, days, js.MONTHLY[name])
        return js._at_month_ends(js.THE_FOUR[name](cut), days)

    whole = decided(len(traded))
    march = [i for i, d in enumerate(traded) if (d.year, d.month) == (2021, 3)]
    for end in (i + 1 for i in march):
        assert (decided(end) == whole[:end]).all(), traded[end - 1]


def test_each_strategy_not_its_authors_is_named_with_why() -> None:
    """RB-741: marked DIFFERENT, never guessed."""
    assert all(judge_sources.DIFFERENT.values())
    assert not set(judge_sources.DIFFERENT) & {"index pullback", "turn of the month"}


def test_a_kind_whose_price_stood_still_most_of_the_year_is_refused_by_name_never_given_the_account(  # noqa: E501 - the check is named by the card
) -> None:
    """Root-blocker row 730: one over a near-zero spread gave a kind whose close moved one penny
    in three years almost the whole account; a close unchanged on over half the 36 month ends is
    a stale price, refused naming its kind, while kinds that move every month are still balanced."""
    rng = np.random.default_rng(7)
    moves = rng.integers(-30, 31, (js.RISK_MONTHS + 1, js.KINDS)).cumsum(axis=0) + 10_000
    moves = np.where(np.diff(moves, axis=0, prepend=0) == 0, moves + 1, moves)
    held = js.risk_balanced(moves.astype(np.int64))
    assert held[-1, : js.RISKY].min() > 0 and held[-1, : js.RISKY].sum() <= judge_book.FULL
    stale = moves.copy()
    stale[:, 2] = 10_000
    stale[10:, 2] = 10_001
    with pytest.raises(ValueError, match=r"risk balanced: kind 2 .*unchanged"):
        js.risk_balanced(stale.astype(np.int64))


def test_risk_balanced_reads_its_authors_36_month_end_changes_and_no_day_between() -> None:
    """RB-741: Asness, Frazzini and Pedersen size by 36 monthly changes, read at month ends."""
    months = 51
    rng = np.random.default_rng(29)
    sigma = 0.01 * (1 + np.arange(js.KINDS))
    steps = rng.normal(0.0, 1.0, (months, js.KINDS)) * sigma
    ends = np.round(10_000 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    firsts = np.round(ends * rng.uniform(0.5, 2.0, ends.shape)).astype(np.int64)
    days = np.arange("2019-01", "2023-04", dtype="datetime64[M]")[:months]
    dates = np.asarray(
        [np.busday_offset(f"{m}-01", k, "forward") for m in days for k in (0, 9)],
        dtype="datetime64[D]",
    )
    closes = np.empty((2 * months, js.KINDS), dtype=np.int64)
    closes[0::2], closes[1::2] = firsts, ends
    got = js.held("risk-balanced holding", closes, dates)
    assert not got[: 2 * 37].any()
    for k in range(36, months - 1):
        window = ends[k - 36 : k + 1, : js.RISKY].astype(np.float64)
        inv = 1 / np.std(window[1:] / window[:-1] - 1, axis=0)
        want = judge_book.FULL * inv / inv.sum()
        for row in (2 * (k + 1), 2 * (k + 1) + 1):
            assert np.abs(got[row, : js.RISKY] - want).max() <= 1, (k, row)
            assert got[row, js.RISKY] == 0
    other = closes.copy()
    other[0::2] = np.round(ends * rng.uniform(0.3, 3.0, ends.shape)).astype(np.int64)
    assert np.array_equal(js.held("risk-balanced holding", other, dates), got)
    said = judge_sources.DIFFERENT["risk-balanced holding"]
    assert "36" not in said and ("borrow" in said or "lever" in said)


def test_the_authors_trend_blend_sizes_each_kind_by_its_own_risk_beside_todays() -> None:
    """RB-741: of two kinds up on every look the one swinging half as far holds twice the share;
    falling ones none; a part of the looks, a part; no later day is read; a stale price refused."""
    flip = np.where(np.arange(DAYS) % 2 == 0, 1.0, -1.0)
    moves = np.zeros((DAYS, js.KINDS))
    moves[:, 0] = 0.005 + 0.01 * flip
    moves[:, 1] = 0.005 + 0.02 * flip
    moves[:, 2 : js.RISKY] = -0.005 + 0.01 * flip[:, None]
    closes = np.asarray(np.round(1_000_000 * np.cumprod(1 + moves, axis=0)), dtype=np.int64)
    held = js.trend_blend_by_risk(closes)
    assert 1.8 <= held[-1, 0] / held[-1, 1] <= 2.2 and not held[-1, 2:].any()
    assert (held.sum(axis=1) <= FULL).all() and not held[: js.OWN_SWING_SESSIONS].any()
    assert np.array_equal(js.held("trend blend by risk", closes), js.as_held(held))
    with pytest.raises(ValueError, match="never registered"):
        js.register("trend blend by risk", closes, held)
    today = js.trend_blend(closes)[-1]
    assert today[0] == today[1] == FULL // 9
    c = _closes()
    got = js.trend_blend_by_risk(c)
    assert np.array_equal(js.trend_blend_by_risk(c[:300]), got[:300])
    over = [
        1 / np.std([c[t, a] / c[t - 1, a] - 1 for t in range(DAYS - js.OWN_SWING_SESSIONS, DAYS)])
        for a in range(js.RISKY)
    ]
    looks = [sum(c[-1, a] > c[-1 - lag, a] for lag in js.BLEND) for a in range(js.RISKY)]
    want = [FULL * n / 3 * v / sum(over) for n, v in zip(looks, over, strict=True)]
    assert {1, 2} & set(looks) and np.abs(got[-1, : js.RISKY] - want).max() <= 1
    c[100:, 2] = 10_000
    with pytest.raises(ValueError, match=r"by risk: kind 2 .*unchanged"):
        js.trend_blend_by_risk(c)
