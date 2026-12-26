"""The six rows of the second set on made-up prices through the board's own reader and book: what
each card's test earns to the penny, the closes traded at, and every trade charged. The other
prices are flat, so no other trade earns or loses. Nothing here is a real price."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path

import numpy as np
import pytest

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import card_board, card_freeze, card_rows, judge_book, judge_catalogue_tries
from lab.judge_holdings import Holdings

FREE = judge_book.Costs(0, 0, 0)
Prices = dict[str, float]  #: a day -> its close; between two of them the earlier one stands
SET: dict[
    str, tuple[str, str, Prices]
] = {  #: a row: the first day of its fund, and its card's made-up closes from its first buy on
    "g2346": ("GLD", "2004-11-18", {"2024-12-23": 241, "2024-12-24": 242, "2024-12-26": 243}),
    "g2390": ("TLT", "2002-07-30", {"2025-04-22": 98}),
    "g2706": ("SPY", "2025-01-02", {"2025-04-15": 500, "2025-04-16": 502.5, "2025-04-17": 510}),
    "g3053": ("SPY", "2013-10-01", {"2014-01-27": 100}),
    "g3473b": ("EEM", "2025-04-14", {"2025-06-18": 50, "2025-06-23": 51}),
}


class Made:
    """A made-up door: one fund at the closes given, SHY at 80, any other fund at 100; the fund's
    dividend twin at closes of its own where they differ."""

    def __init__(self, fund: str, first: str, last: str, closes: Prices, twin: Prices) -> None:
        self.days = venues.sessions("US", date.fromisoformat(first), date.fromisoformat(last))
        self.held = {name + tail: self._bars({}, 100.0) for name in ("SPY",) for tail in ("", TAG)}
        self.held |= {"SHY" + tail: self._bars({}, 80.0) for tail in ("", TAG)}
        for tail, own in (("", closes), (TAG, twin or closes)):
            self.held[fund + tail] = self._bars(own, next(iter(own.values())))

    def _bars(self, closes: Prices, close: float) -> list[Bar]:
        """A bar a day, opened at the close before."""
        made = []
        for day in self.days:
            was, close = close, closes.get(str(day), close)
            opened, now = Decimal(str(was)), Decimal(str(close))
            made.append(Bar(day, opened, max(opened, now), min(opened, now), now, 1000))
        return made

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


def _judged(name: str, door: Made) -> tuple[card_board.Fed, Holdings]:
    """The row as the board registers it."""
    fed = card_board.read(name, door)
    fed.register(name)
    return fed, Holdings(name, fed.closes, fed.days)


def _earned(name: str, door: Made, costs: judge_book.Costs = FREE) -> float:
    """What it made of 100 million pence, a part of it."""
    _, held = _judged(name, door)
    return held.book(10**8, costs).equity[-1] / 10**8 - 1


#: a card's own test, or ours where it has none in money: the fund, its first day, the last, its
#: closes from the buy on, those of its dividend twin where they differ, and what the trade makes
MONEY: dict[str, tuple[str, str, str, str, Prices, Prices, float]] = {
    "g2346-case-A": (
        "g2346",
        "GLD",
        "2004-11-18",
        "2024-12-31",
        {"2024-12-23": 241.0, "2024-12-24": 242, "2024-12-26": 243, "2024-12-27": 244}
        | {"2024-12-30": 246.0, "2024-12-31": 239},
        {},
        246 / 241 - 1,
    ),
    "g2390-its-own-case": (
        "g2390",
        "TLT",
        "2025-01-02",
        "2025-05-09",
        {"2025-01-02": 98, "2025-04-30": 99.47, "2025-05-01": 98},
        {},
        99.47 / 98 - 1,
    ),
    "g2706-case-a": (
        "g2706",
        "SPY",
        "2025-04-01",
        "2025-04-30",
        {"2025-04-14": 490, "2025-04-15": 500, "2025-04-16": 502.5, "2025-04-17": 510},
        {},
        502.5 / 500 - 1,
    ),
    "g2706-case-b": (
        "g2706",
        "SPY",
        "2025-03-03",
        "2025-03-31",
        {"2025-03-14": 560, "2025-03-17": 565.6, "2025-03-18": 550},
        {},
        565.6 / 560 - 1,
    ),
    "g2706-case-c": (
        "g2706",
        "SPY",
        "1993-01-29",
        "1993-03-01",
        {"1993-02-12": 44, "1993-02-16": 43.12},
        {},
        43.12 / 44 - 1,
    ),
    "g2706-case-d-its-dividend-of-1.64-in": (
        "g2706",
        "SPY",
        "2023-06-01",
        "2023-06-30",
        {"2023-06-15": 440, "2023-06-16": 441},
        {"2023-06-15": 438.36, "2023-06-16": 441},
        441 / 438.36 - 1,
    ),
    "g3053-ours-the-odd-week-lost": (
        "g3053",
        "SPY",
        "2013-10-01",
        "2014-02-14",
        {"2014-01-27": 100, "2014-01-28": 101, "2014-02-03": 103, "2014-02-04": 90},
        {},
        0.03,
    ),
    "g3473b-case-A": (
        "g3473b",
        "EEM",
        "2026-06-01",
        "2026-07-06",
        {"2026-06-05": 50, "2026-06-08": 51, "2026-06-17": 52.5, "2026-06-18": 52}
        | {"2026-06-22": 49, "2026-07-06": 48},
        {},
        0.04,
    ),
    "g3473b-case-D-its-dividend-of-0.50-in": (
        "g3473b",
        "EEM",
        "2026-06-01",
        "2026-07-06",
        {"2026-06-05": 50, "2026-06-18": 52, "2026-06-22": 49},
        {"2026-06-05": 49.5, "2026-06-18": 52, "2026-06-22": 49},
        52 / 49.5 - 1,
    ),
}


@pytest.mark.parametrize("case", MONEY)
def test_a_window_earns_what_its_cards_own_test_says(case: str) -> None:
    """Bought and sold at the closes the card names, before costs, to a share: any other day is
    another sum."""
    name, fund, first, last, closes, twin, earned = MONEY[case]
    assert _earned(name, Made(fund, first, last, closes, twin)) == pytest.approx(earned, abs=1e-5)


@cache
def _tlt(tail: tuple[float, ...]) -> Made:
    """g673's 125 made-up days and those after them, from the first session of 2010."""
    closes = [*[100, 100.5] * 62, 100, *tail]
    days = venues.sessions("US", date(2010, 1, 4), date(2010, 12, 31))[: len(closes)]
    prices = {str(day): float(close) for day, close in zip(days, closes, strict=True)}
    return Made("TLT", str(days[0]), str(days[-1]), prices, {})


CASE_A = (100.6, 101, 101.1, 101, 100.8, 100.3, 99.8, 99.5)
CASE_C = (100.6, 101, 101.6, 102.4, 103.4, 104.4, 105.4, 106.4)


@pytest.mark.parametrize(
    ("tail", "sold"), [(CASE_A, 99.8), (CASE_C, 105.4), ((100.6, 101, 103.3, 100.1, 100.1), 100.1)]
)
def test_the_two_fund_rule_buys_and_sells_at_the_next_opens(
    tail: tuple[float, ...], sold: float
) -> None:
    """g673's cases A, C and D: in at 101.0, day 128's open, and out at the open its card says."""
    fed, held = _judged("g673", _tlt(tail))
    assert held.book(10**8, FREE).equity[-1] / 10**8 == pytest.approx(sold / 101, abs=1e-5)
    shares = [day[1] for day in held.book(10**8, FREE).held]
    assert [n for n, own in enumerate(shares, 1) if own][0] == 128 and shares[-1] == 0
    assert fed.warm == 121 and not fed.same_close and "traded at the next open" in fed.said


def _any(name: str) -> Made:
    """A door the row trades in, more than once but for g673."""
    if name == "g673":
        return _tlt(CASE_A)
    fund, first, closes = SET[name]
    return Made(fund, first, "2025-08-29", closes, {})


@pytest.mark.parametrize("name", [*SET, "g673"])
def test_every_trade_is_charged(name: str) -> None:
    """At 117p a trade and no spread the account ends 117p lower for each one than its shares'
    moves; at the desk's own table it ends lower still."""
    fed, held = _judged(name, _any(name))
    book = held.book(10**8, judge_book.Costs(0, 117, 0))
    shares = np.array(book.held)
    fills = fed.closes if fed.how is None or fed.how.fills is None else fed.how.fills
    traded = np.diff(shares, axis=0, prepend=0)
    paid = int((traded * fills).sum())
    worth = int((shares[-1] * fed.closes[-1]).sum())
    trades = int((traded != 0).sum())
    assert trades >= 2 and book.equity[-1] == 10**8 - paid + worth - 117 * trades
    assert held.book(10**8, judge_book.Costs()).equity[-1] < book.equity[-1]


@pytest.mark.parametrize("name", [*SET, "g673"])
def test_a_session_its_fund_lacks_stops_the_row_by_date(name: str) -> None:
    """Never read as a day out of the market."""
    fund = SET[name][0] if name in SET else "SHY"
    door = _any(name)
    bars = {key: list(kept) for key, kept in door.held.items()}
    lost = door.days[len(door.days) // 2]
    whole = door.held
    door.held = {
        key: [bar for bar in kept if bar.day != lost or not key.startswith(fund)]
        for key, kept in bars.items()
    }
    try:
        with pytest.raises(card_board.Waits, match=f"WAITS DATA, .*{lost}"):
            card_board.read(name, door)
    finally:
        door.held = whole


TOLD = {  #: a row: what its answer must say beside its figures, and the tries it counts for
    "g2390": ("judged on years its author had already seen", 8),
    "g673": ("our 0.5%, next-open form", 6),
    "g2346": ("g2715's bet again", 12),
    "g3053": (
        "over SHY's and pays idle money nothing in pounds; its first judged trade is joined",
        9,
    ),
    "g2706": (
        "no trade in September 2001, when that one was shut without warning, which helps it",
        8,
    ),
    "g3473b": ("two of the card's own three kill tests, new days against full and 28 shifted", 10),
}


@pytest.mark.parametrize("name", TOLD)
def test_what_would_make_a_pass_worth_less_is_said_beside_the_answer(name: str) -> None:
    """In the words the board prints, with every version its card or its source shows a try,
    and its trial run of 22 Dec and its judged run of 23 Dec one more each."""
    words, tries = TOLD[name]
    assert words in card_board.read(name, _any(name)).said
    assert sum(one.rule == name for one in judge_catalogue_tries.tried()) == tries


def test_the_even_weeks_first_judged_trade_is_joined_late_as_its_row_says() -> None:
    """Judged from 2 January 2014, day 11 of a run bought on 30 December: bought that day, sold on
    the 6th."""
    fed, held = _judged("g3053", _any("g3053"))
    shares = [day[0] for day in held.book(10**8, FREE).held]
    assert fed.days[0] == date(2014, 1, 2) and shares[0] and shares[1]
    assert not shares[fed.days.index(date(2014, 1, 6))]
    whole = held.whole
    before = [day[0] for day in whole.book(10**8, FREE).held]
    assert before[whole.days.index(date(2013, 12, 30))]
    assert not before[whole.days.index(date(2013, 12, 27))]


def test_each_row_carries_the_card_its_second_reader_confirmed_and_waits_for_the_freeze() -> None:
    """Confirmed by its card's own digest; no mark is made here, so none may be judged yet."""
    for name in (*SET, "g673"):
        assert card_freeze.unconfirmed(name) is None
        assert name in card_rows.rows()


def test_the_freeze_covers_the_lists_of_dates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A date changed after the freeze would be another rule under one mark."""
    before = card_freeze.mark("g3053")
    monkeypatch.setattr(card_freeze, "DATE_LISTS", tmp_path)
    assert card_freeze.mark("g3053") != before
    assert {"card_anchors.py", "card_pairs.py"} <= {path.name for path in card_freeze.ENGINE}
