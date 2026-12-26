"""The opening range breakout on five-minute bars: two LSE sessions with a hand-worked list of
actions, and the rule future-blind (decisions on the first k bars are the first k decisions)."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pytest
from test_lab_rung import FREE

import lab.intraday as lab_intraday
from desk import bars, intraday, orders, venues
from desk.lines import LINES
from desk.orders import Leg, Settings
from desk.rollup import Candle
from desk.spans import Five
from desk.store import Bar
from desk.strategy import Action
from lab import intraday_book, ladder, rung, trials, verdict
from lab.cell import Trade
from lab.intraday import IntradayMeanReversion, OpeningRangeBreakout
from lab.intraday_names import INTRADAY_NAMES
from lab.rung import Answer, Priced


def _session(
    day: date, closes: dict[int, float], rng: tuple[float, float], base: float
) -> list[Candle]:
    """The 102 bars of an LSE day: six bars spanning `rng`, then flat bars at `base` but for the
    closes given by bar number."""
    start, made = venues.hours("LSE", day).open, []
    for n in range(102):
        c = Decimal(str(closes.get(n, base)))
        high, low = (Decimal(str(rng[0])), Decimal(str(rng[1]))) if n < 6 else (c, c)
        made.append(
            Candle(start + timedelta(minutes=5 * n), c, max(high, c), min(low, c), c, 1, "x")
        )
    return made


FIRST = _session(date(2026, 11, 16), {6: 102, 8: 98, 9: 98, 10: 102}, (101, 99), 100)
SECOND = _session(date(2026, 11, 17), {7: 100, 8: 113, 20: 109}, (112, 110), 111)
BARS = FIRST + SECOND


def _run(bars: list[Candle]) -> list[Action]:
    return [d.action for d in intraday.run("orb", OpeningRangeBreakout(), "LSE", "X", bars)]


def test_the_breakout_is_bought_the_fall_sold_and_each_session_starts_fresh() -> None:
    got = {n: a for n, a in enumerate(_run(BARS)) if a is not Action.HOLD}
    assert got == {
        6: Action.BUY,  # a close of 102 over the range's high of 101
        8: Action.SELL,  # 98 under the low of 99
        10: Action.BUY,  # back over the high
        101: Action.SELL,  # flat 100 is inside the range, held to the session's last bar
        102 + 8: Action.BUY,  # 113 over the new range's high of 112; 100 at bar 7 bought nothing
        102 + 20: Action.SELL,  # 109 under the new low of 110
    }
    held = _session(date(2026, 11, 16), dict.fromkeys(range(6, 102), 102), (101, 99), 100)
    assert _run(held)[-1] is Action.SELL  # a position is closed at the session's last bar


def test_decisions_on_the_first_k_bars_are_the_first_k_decisions() -> None:
    every = _run(BARS)
    for k in (1, 6, 7, 9, 11, 102, 105, 110, 150, 204):
        assert _run(BARS[:k]) == every[:k]


def _flat(day: date, closes: dict[int, float]) -> list[Candle]:
    """The 102 bars of an LSE day, flat at 100 but for the closes given by bar number."""
    t, c = venues.hours("LSE", day).open, [Decimal(str(closes.get(n, 100))) for n in range(102)]
    return [Candle(t + timedelta(minutes=5 * n), x, x, x, x, 1, "x") for n, x in enumerate(c)]


REVERT = (
    _flat(date(2026, 11, 16), {5: 50})  # a dip before the band is full: nothing to buy under
    + _flat(date(2026, 11, 17), {19: 90})  # 90 under 99.5 less two deviations of 2.18
    + _flat(date(2026, 11, 18), dict.fromkeys(range(19, 102), 90))
)


def _revert(bars: list[Candle]) -> list[Action]:
    return [d.action for d in intraday.run("mr", IntradayMeanReversion(), "LSE", "X", bars)]


def test_the_band_buys_under_sells_over_the_middle_and_is_out_at_the_close() -> None:
    got = {n: a for n, a in enumerate(_revert(REVERT)) if a is not Action.HOLD}
    assert got == {
        102 + 19: Action.BUY,
        102 + 20: Action.SELL,  # 100 over the middle, 99.5
        204 + 19: Action.BUY,
        204 + 101: Action.SELL,  # held at 90 (never over the middle) to the last bar
    }
    for k in (5, 19, 20, 121, 122, 223, 306):  # future-blind
        assert _revert(REVERT[:k]) == _revert(REVERT)[:k]


class _Hold:
    """A stub rule: in the market on the bars numbered `wanted`."""

    span: ClassVar[intraday.Span] = intraday.Span.FIVE_MINUTES

    def __init__(self, wanted: range) -> None:
        self.wanted, self.n = wanted, -1

    def step(self, bar: Candle, holding: bool) -> bool:
        del bar, holding  # a stub rule reads neither
        self.n += 1
        return self.n in self.wanted


def _ramp(day: date) -> list[Candle]:
    """An LSE day whose bar n opens at 100 + n and closes half a point above."""
    t = venues.hours("LSE", day).open
    return [
        Candle(t + timedelta(minutes=5 * n), o, o + 1, o, o + Decimal("0.5"), 1, "x")
        for n, o in ((n, Decimal(100 + n)) for n in range(102))
    ]


def _priced(wanted: range) -> tuple[rung.Priced, ...]:
    bars, isf = _ramp(date(2026, 11, 16)), next(x for x in LINES if x.symbol == "ISF")
    got = intraday.run("t", _Hold(wanted), "LSE", "ISF", bars)
    return lab_intraday.priced(isf, [*got], bars, {}, Settings(Decimal(10000)))


def test_each_fill_is_the_next_opens_costed_by_orders_charges_and_a_last_bar_is_forced() -> None:
    isf = next(x for x in LINES if x.symbol == "ISF")
    sold, forced = _priced(range(2, 5))[0], _priced(range(98, 102))[0]
    # bought at bar 3's open (103), the sale decided on bar 5 filling at bar 6's open (106)
    n = sold.shares
    cost = orders.charges(isf, Leg.BUY, n, Decimal(103), Decimal(1), quoted=True) + orders.charges(
        isf, Leg.SALE, n, Decimal(106), Decimal(1), quoted=True
    )
    assert (sold.paid, sold.received, sold.costs) == (Decimal(103 * n), Decimal(106 * n), cost)
    assert sold.gain == (3 * n - cost.total) / (103 * n)
    # bought at 199 (bar 99's open); no bar follows bar 101, so out at its close, 201.5
    assert (forced.paid, forced.received) == (
        Decimal(199 * forced.shares),
        Decimal("201.5") * forced.shares,
    )


def test_an_intraday_trade_is_charged_at_its_lines_quoted_spread_and_a_line_without_one_is_refused() -> (  # noqa: E501 - the card's check names this test
    None
):
    isf = next(x for x in LINES if x.symbol == "ISF")
    trade = _priced(range(2, 5))[0]
    loose = orders.charges(isf, Leg.BUY, trade.shares, Decimal(103), Decimal(1)).total
    loose += orders.charges(isf, Leg.SALE, trade.shares, Decimal(106), Decimal(1)).total
    assert trade.costs.total != loose  # the quote, not the flat half spread
    bars = _ramp(date(2026, 11, 16))
    got = intraday.run("t", _Hold(range(2, 5)), "LSE", "ISF", bars)
    unquoted = replace(isf, symbol="NOQUOTE")
    with pytest.raises(ValueError, match="NOQUOTE: no quoted spread"):
        lab_intraday.priced(unquoted, [*got], bars, {}, Settings(Decimal(10000)))


def test_a_rule_that_traded_on_no_line_is_a_fault_on_every_line_it_was_judged_on() -> None:
    #: his 11 Dec: a line with none is THIN unless its rule traded on no line of the set
    rows = [
        ("a", "X", "0 trades", "THIN"),
        ("a", "Y", "2 trades", "THIN"),
        ("b", "X", "0 trades", "THIN"),
    ]
    rows += [("b", "Y", lab_intraday.UNSERVED, "why")]
    said = lab_intraday.unless_never(rows, Counter(a=2))
    assert [row[3] for row in said] == ["THIN", "THIN", "FAULT", "why"]


def test_the_set_runs_three_rules_on_a_deep_line_and_counts_every_trial_before_judging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isf = next(x for x in LINES if x.symbol == "ISF")
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.five(isf, [Five(c.start, c.open, c.high, c.low, c.close, 1) for c in BARS[:102]])
    register = tmp_path / "ladder" / "INTRADAY.trials.jsonl"
    counted: list[int] = []
    real = lab_intraday._line_trades

    def spy(*args: Any) -> Any:
        counted.append(trials.count(register, lab_intraday.QUESTION))
        return real(*args)

    monkeypatch.setattr(lab_intraday, "_line_trades", spy)
    said = lab_intraday.judge_set(tmp_path, {})
    assert counted == [8] * 8  # every trial was entered before the first was judged
    assert register.read_text(encoding="utf-8").count(" ISF LSE five-minute ") == 3
    table = (tmp_path / "ladder" / "sets" / "INTRADAY.md").read_text(encoding="utf-8")
    assert f"rungs built: {ladder.rungs_built()[0]} of {ladder.rungs_built()[1]}" in table
    assert "PRE-REVIEW" in table and said.startswith("SET INTRADAY: 3 rules, 0 passed")
    assert "| answer | costs | luck | years | market | survival |" in table
    assert table.count("| all lines pooled |") == 8  # the day holds no daily bars to set beside


def test_a_missing_register_beside_an_earlier_table_is_refused_never_begun_again(
    tmp_path: Path,
) -> None:
    table = tmp_path / "ladder" / "sets" / "INTRADAY.md"
    table.parent.mkdir(parents=True)
    table.write_text("# SET INTRADAY\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="INTRADAY.md"):  # its luck count would start at 0
        lab_intraday.register(tmp_path, "INTRADAY", lab_intraday.QUESTION, ["a trial"])
    assert not (tmp_path / "ladder" / "INTRADAY.trials.jsonl").exists()


@pytest.fixture
def noise() -> np.random.Generator:
    """The seeded noise of the planted books."""
    return np.random.default_rng(7)


def _book(
    noise: np.random.Generator,
    first: int,
    last: int,
    edge: str,
    cost: str,
    missing: date | None = None,
) -> dict[str, Any]:
    """Two LSE lines' trades, one a session each over the years, each 1,000 pounds bought and sold
    for its edge and noise of ten, `cost` a leg: the pooled row beside their daily bars."""
    free, row = replace(FREE, commission=Decimal(cost)), []
    own = [x for x in LINES if x.venue == "LSE"][:2]
    sessions = venues.sessions("LSE", date(first - 1, 12, 20), date(last, 12, 31))
    marks, close = {}, Decimal(100)
    for day, move in zip(sessions, noise.normal(0, 0.01, len(sessions)), strict=True):
        close *= Decimal(1) + Decimal(str(round(move, 4)))
        marks[day] = Bar(day, close, close, close, close, 1)
    for line in own:
        gains = noise.normal(float(edge), 10, len(sessions))
        made = tuple(
            Priced(Trade(d, d), 10, Decimal(1000), Decimal(1000 + round(g, 2)), free, (d, d), None)
            for d, g in zip(sessions, gains, strict=True)
            if d.year >= first
        )
        row.append(
            intraday_book.verdict(
                INTRADAY_NAMES[0], line, made, made[0].held[0], made[-1].held[0], "d"
            )
        )
    return intraday_book.row(
        "T",
        INTRADAY_NAMES[0],
        row,
        14,
        lambda _: tuple(marks.values()),
        {},
        dict.fromkeys(own, frozenset(sessions).difference([missing])),
    )


def test_an_intraday_book_is_judged_by_the_five_checks_and_an_episode_its_bars_miss_is_untested(
    noise: np.random.Generator,
) -> None:
    def five(said: dict[str, Any]) -> dict[str, str]:
        return {name: said["rungs"][name][0] for name in verdict.FIVE}

    good = _book(noise, 2016, 2025, "1.0", "0.2")
    assert (five(good), good["answer"]) == (dict.fromkeys(verdict.FIVE, "PASS"), "PASS")
    assert "untested: the 2008 crash" in good["rungs"]["survival"][1]  # 2020 alone was reached
    assert "the 2020 crash" not in good["rungs"]["survival"][1].split("untested:")[1]
    assert five(_book(noise, 2016, 2025, "0.2", "0.2"))["luck"] == "FAIL"  # no edge
    assert five(_book(noise, 2016, 2025, "0.7", "0.4"))["costs"] == "FAIL"  # under twice its costs
    hole = _book(noise, 2016, 2025, "1.0", "0.2", missing=date(2020, 3, 12))  # a session unheld
    assert "no scenario was tested" in hole["rungs"]["survival"][1]  # 2020 lost a session
    assert (hole["rungs"]["survival"][0], hole["answer"]) == ("WEAK", "FAIL")
    short = _book(noise, 2016, 2019, "1.0", "0.2")  # four years, never reaching 2020
    assert (short["rungs"]["years"][0], short["rungs"]["survival"][0]) == (
        "WEAK",
        "WEAK",
    )  # a THIN, as reported
    assert short["answer"] != "PASS"
    with pytest.raises(ValueError, match="five checks"):
        verdict.five_checks({**dict.fromkeys(verdict.FIVE, Answer.PASS), "sixth": Answer.PASS}, 0.0)


def test_a_rule_whose_only_trades_are_on_a_line_left_out_as_late_traded_on_no_pooled_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    early, late = (next(x for x in LINES if x.symbol == s) for s in ("NVDA", "ISF"))
    got = {early: ((), (date(2025, 1, 6),)), late: (_priced(range(2, 5)), (date(2026, 11, 16),))}
    monkeypatch.setattr(lab_intraday, "_line_trades", lambda _p, _r, line, *_: got[line])
    rows, total = lab_intraday._rule_rows(
        tmp_path, "opening_range_breakout", [early, late], 4, {}, intraday.Span.FIVE_MINUTES
    )
    assert total == 0
    assert [r[2] for r in rows] == [lab_intraday.STARTED_LATE, "0 trades"]


def test_each_rule_is_tried_at_every_span_and_every_try_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isf = next(x for x in LINES if x.symbol == "ISF")
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.five(isf, [Five(c.start, c.open, c.high, c.low, c.close, 1) for c in BARS[:102]])
    monkeypatch.setattr(
        lab_intraday, "lines", lambda _h, kept: (isf,) if kept == "five-minute" else ()
    )
    lab_intraday.judge_set(tmp_path, {})
    register = (tmp_path / "ladder" / "INTRADAY.trials.jsonl").read_text(encoding="utf-8")
    table = (tmp_path / "ladder" / "sets" / "INTRADAY.md").read_text(encoding="utf-8")
    words = ("five-minute", "fifteen-minute", "thirty-minute")
    assert [register.count(f" ISF LSE {w} ") for w in words] == [3, 3, 2]  # one try per rule
    assert "Each is judged against 8 trials." in table  # the rows' lines added up
    assert "| intraday_mean_reversion 30m | ISF (LSE) | no room |" in table  # named, no FAULT
    assert table.count("| all lines pooled |") == 8


def _mend(closes: dict[int, float]) -> dict[int, Action]:
    day = date(2026, 11, 16)
    t = venues.hours("LSE", day).open
    c = [Decimal(str(closes.get(n, 100))) for n in range(102)]
    bars_ = [Candle(t + timedelta(minutes=5 * n), x, x, x, x, 1, "x") for n, x in enumerate(c)]
    got = intraday.run("morning_mend", lab_intraday.MorningMend(), "LSE", "3NVD", bars_)
    return {n: d.action for n, d in enumerate(got) if d.action is not Action.HOLD}


def test_morning_mend_buys_a_falling_morning_at_eleven_and_sells_at_half_past_one_or_its_stop() -> (
    None
):  # noqa: E501 - the card's check names this test
    """The bar ending 11:00 is the 36th of an LSE day from 08:00, the bar ending 13:30 the 66th."""
    falling = dict.fromkeys(range(1, 102), 99.0)
    assert _mend(falling) == {35: Action.BUY, 65: Action.SELL}
    assert _mend(dict.fromkeys(range(1, 102), 101.0)) == {}  # a rising morning buys nothing
    stopped = {**falling, **dict.fromkeys(range(40, 102), 97.9)}  # past 1% under 99
    assert _mend(stopped) == {35: Action.BUY, 40: Action.SELL}
    late = {**dict.fromkeys(range(1, 36), 101.0), **dict.fromkeys(range(36, 102), 95.0)}
    assert _mend(late) == {}  # a fall after 11:00 buys nothing
    assert lab_intraday.MorningMend.picked_from == 34_335
