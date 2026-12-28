"""RB-733: a faithful card's row on paper trial gets a paper ticket for its own fund, decided by the
code the board judged it with, down to one share bought by the desk's own round; one refused, not
frozen, changed since or not tradable gets none and says why. Planted prices, a pretend broker."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from last_year import answered
from test_lab_judge_trial import BLEND, _answer, _count

from desk import book, day, halt, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import CAPITAL, PREFLIGHTS, ROOT
from desk.lines import LINES, TAG, Line
from desk.orders import Settings
from desk.store import Bar
from lab import (
    card_board,
    card_freeze,
    card_rows,
    history_bars,
    judge_board,
    judge_handoff,
    judge_ticket,
    kill_board,
)
from lab.judge_book import FULL
from lab.judge_final import Verdict

LAST = date(2026, 11, 30)  #: a month's last session: the planted row holds its fund at its close
NOW = datetime(2026, 12, 1, 2, tzinfo=UTC)
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}
GOLD = next(line for line in LINES if line.symbol == "SGLN")
SESSIONS = venues.sessions("LSE", LAST, date(2026, 12, 14))
WINDOW = """when = { window = { anchor = "month_end", from = -2, to = 3 } }
[[cases]]
from = "2026-11-02"
to = "2026-12-15"
trades = ["2026-11-27", "2026-12-03"]
"""
LOWEST = """when = "every_close"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = { entry = { n = 3 }, exit = { n = 3 } }
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


class Store:
    """Every fund a walk of its own, its price as traded half its dividend twin's; US shares rise.
    `short` ends that fund a session sooner."""

    def __init__(self, last: date = LAST, short: str = "") -> None:
        self.held: dict[str, list[Bar]] = {}
        days = venues.sessions("US", date(2022, 1, 3), last)
        funds = dict.fromkeys(("SPY", "QQQ", *(f.symbol for f in judge_board.funds())))
        for at, fund in enumerate(funds):
            steps = np.random.default_rng(at).normal(0, 0.004, len(days)) * (fund != "SHY")
            path = 100 * np.exp(np.cumsum(steps + (0.002 if fund == "VTI" else 0)))
            for tail, share in ((TAG, 1.0), ("", 0.5)):
                closes = [Decimal(str(round(float(p) * share, 2))) for p in path]
                bars = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=True)]
                self.held[fund + tail] = bars[:-1] if fund == short else bars

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


@pytest.fixture(scope="module")
def store() -> Store:
    return Store()


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, store: Store) -> Path:
    """A data folder: the ladder counted, the pound kept, a made-up row and one of the board's own
    rules on paper trial, their death lines kept the day before."""
    folder = tmp_path / "cards"
    (tmp_path / ROOT).mkdir()
    folder.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", folder)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen.toml")
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    monkeypatch.setattr(judge_board, "accept", lambda *_: None)  #: this night is before its filing
    _write()
    _count(tmp_path)
    book.record_rates(tmp_path / ROOT, LAST, RATES)
    for name in (BLEND, "g1"):
        _answer(tmp_path, Verdict.PAPER_TRIAL, ("luck",), 3.2, name)
    _lined(tmp_path, store)
    return tmp_path


def _lined(home: Path, store: Store) -> None:
    """Both strategies' death lines, written from the backtest of the row as it now stands."""
    for name in (BLEND, "g1"):
        record = judge_handoff._record(name, store, LAST)
        file = kill_board.death_file(name, record, LAST - timedelta(days=3))
        lines = kill_board.Board(file.fall, file.cost, file.turnover, file.index)
        kill_board.keep(home / ROOT, name, lines, again=True)


def _write(fill: str = "next_open", funds: str = '"GLD"', rule: str = WINDOW) -> None:
    """The row, and the frozen file made again round it."""
    head = f'card = "made-up.md"\ncard_sha256 = "abc"\nlines = [{funds}]\nfill = "{fill}"\n'
    text = f'{head}prices = "as_traded"\n{rule}'
    (card_rows.CARDS / "g1.toml").write_text(text, "utf-8")
    mark = card_freeze.mark("g1")
    card_freeze.FROZEN_ROWS.write_text(f'[rows]\ng1 = "{mark}"\n[confirmed]\ng1 = "abc"\n', "utf-8")


def _given(home: Path) -> dict[str, tickets.Ticket]:
    return {t.strategy: t for t in tickets.handed(home / ROOT).tickets}


def _refused(home: Path, store: Store, why: str) -> None:
    """None by its own door, none by the hand-off, which names it and hands the other over."""
    with pytest.raises(ValueError, match=f"^g1: no paper ticket, .*{why}"):
        judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    said = judge_handoff.hand(home, store, NOW)
    assert set(_given(home)) == {BLEND}, said
    kept = (home / ROOT / judge_ticket.TICKETS).read_text("utf-8")
    assert "-g1-" not in kept and BLEND in kept
    if "no pass" in why:  #: never in standing, so there is nothing to name
        assert said == []
    else:
        assert any(line.startswith("g1: ") and why in line for line in said), said


def _round(home: Path, on: date, broker: Pretend, held: Sequence[Bar]) -> list[tuple[str, int]]:
    """The desk's round on a day, gold alone due: what it said of the row's own orders."""
    root = home / ROOT
    broker.open(on)
    with (root / PREFLIGHTS).open("a", encoding="utf-8") as out:
        out.write(f"PREFLIGHT {on:%a %d %b}: READY. all.\n")
    saved, room = {GOLD: [b for b in held if b.day < on]}, Settings(Decimal(234_000))
    sent = day.trade(root, saved, broker, room, on, RATES, handed=tickets.handed(root))
    return [(str(s.reason), s.filled) for s in sent]


def _gold() -> tuple[Pretend, list[Bar]]:
    held = [Bar(d, *(Decimal(50),) * 4, 10**7) for d in SESSIONS]
    return Pretend({GOLD: held}, {}), held


def test_a_card_on_paper_trial_ends_as_one_share_of_its_own_fund(home: Path, store: Store) -> None:
    """Decided by `card_board.read`, handed over with gold's London fund, bought once at the open,
    and sold once its row wants gold no more."""
    fed = card_board.read("g1", store)
    assert fed.days[-1] == LAST and list(fed.decided[-1]) == [0, FULL, 0]
    ((fund, bar, weight),) = judge_ticket.wanted("g1", store, home, NOW)
    assert (fund.symbol, bar, weight) == ("GLD", store.held["GLD"][-1], FULL)
    assert judge_handoff.hand(home, store, NOW) == []
    one = _given(home)["g1"]
    assert (one.tier, one.symbols, one.late) == ("paper trial", ("SGLN",), None)
    broker, held = _gold()
    assert _round(home, SESSIONS[1], broker, held) == [("None", 1)]
    assert broker.holdings() == broker.stops() == (("SGLN", 1),)
    out = venues.sessions("US", LAST, date(2026, 12, 4))[3]  #: the row's own last day has gone
    book.record_rates(home / ROOT, out, RATES)
    night = datetime(2026, 12, 4, 2, tzinfo=UTC)
    assert judge_handoff.hand(home, Store(out), night) == []
    assert _given(home)["g1"].symbols == ()
    assert _round(home, date(2026, 12, 4), broker, held) == [("None", 1)]
    assert broker.holdings() == ()


def test_each_fund_of_a_row_is_wanted_by_its_own_decision_whatever_its_place(home: Path) -> None:
    """Gold is named first and stands second on the row's grid: the fund at its lowest is held."""
    _write(funds='"GLD", "SPY"', rule=LOWEST)
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, "g1")
    store = Store()
    _lined(home, store)
    for name, last in (("GLD", ("1.01", "1.02")), ("SPY", ("0.99", "0.98"))):
        for tail in ("", TAG):
            bars = store.held[name + tail]
            closes = [round(bars[-3].close * Decimal(part), 2) for part in last]
            both = zip(bars[-2:], closes, strict=True)
            bars[-2:] = [Bar(b.day, c, c, c, c, 1000) for b, c in both]
    ((fund, _, weight),) = judge_ticket.wanted("g1", store, home, NOW)
    assert (fund.symbol, weight) == ("SPY", FULL // 2)
    judge_handoff.hand(home, store, NOW)
    assert _given(home)["g1"].symbols == ("VUAG",)


def test_a_card_the_board_refuses_gets_no_ticket(home: Path, store: Store) -> None:
    _answer(home, Verdict.REFUSED, ("costs",), 4.5, "g1")
    _refused(home, store, "its newest answer from the board is no pass and no trial")


@pytest.mark.parametrize("part", ["rows", "confirmed"])
def test_a_row_not_frozen_or_not_confirmed_gets_no_ticket(
    home: Path, store: Store, part: str
) -> None:
    text = card_freeze.FROZEN_ROWS.read_text("utf-8")
    head, _, tail = text.partition(f"[{part}]\n")
    card_freeze.FROZEN_ROWS.write_text(f"{head}[{part}]\n{tail.partition(chr(10))[2]}", "utf-8")
    _refused(home, store, "NOT FROZEN" if part == "rows" else "NOT CONFIRMED")


@pytest.mark.parametrize(
    ("fill", "funds", "why"),
    [
        ("same_close", '"GLD"', "it trades at that close, and the desk buys only at the next open"),
        ("next_close", '"GLD"', "it trades at the next close, and the desk buys only at"),
        ("next_open", '"GLD", "SSO"', "SSO is leveraged or short"),
        ("next_open", '"QQQ"', "no London fund on file stands for QQQ"),
        ("next_open", '"GLD", "EFA"', "XMWX, which stands for EFA, is not a line the desk trades"),
    ],
)
def test_a_row_the_desk_cannot_trade_as_it_was_judged_is_refused_by_name(
    home: Path, store: Store, fill: str, funds: str, why: str
) -> None:
    _write(fill, funds)
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, "g1")
    _refused(home, store, why)


def test_a_row_changed_since_its_answer_is_asked_again_and_gets_no_ticket_on_the_old_one(
    home: Path, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Changed and frozen again under the same ladder: the old trial was another rule's."""
    asked: list[str] = []
    real = judge_board.command

    def ask(*args: Any, only: str, **kw: Any) -> tuple[str, ...]:
        if kw.get("take") is not None:  #: the lines' own backtest, not the asking again
            return real(*args, only=only, **kw)
        asked.append(only)
        return (f"{only}: not held",)

    _write(funds='"GLD", "SPY"')
    _lined(home, store)
    monkeypatch.setattr(judge_board, "command", ask)
    _refused(home, store, "its row changed since the board judged it")
    assert asked == ["g1"]


@pytest.mark.parametrize("stop", ["halt", "no-go"])
def test_a_halt_or_a_no_go_makes_no_ticket_and_the_file_says_what_the_row_still_wants(
    home: Path, store: Store, stop: str
) -> None:
    if stop == "halt":
        halt.call(home / ROOT, NOW, "stopped")
    else:
        (home / ROOT / PREFLIGHTS).write_text("PREFLIGHT Mon 30 Nov: NO-GO. a fault\n", "utf-8")
    why = "a halt is in force" if stop == "halt" else "the last pre-flight is NO-GO"
    with pytest.raises(ValueError, match=why):
        judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    judge_handoff.hand(home, store, NOW)
    assert why in tickets.handed(home / ROOT).no_buys
    assert _given(home)["g1"].symbols == ("SGLN",)
    assert not (home / ROOT / judge_ticket.TICKETS).exists()


def test_a_trial_is_one_share_and_a_whole_pass_a_quarter_of_its_judged_size(
    home: Path, store: Store
) -> None:
    (small,) = judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    assert (small.line.symbol, small.quantity) == ("GLD", 1)
    _answer(home, Verdict.PASSED, name="g1", size=0.4)
    answered(home, "g1")
    (whole,) = judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    room = CAPITAL / 10  #: a quarter of the 0.4 it was judged at
    price = store.held["GLD"][-1].close * RATES["USD"]
    assert 1 < whole.quantity <= room / price


def test_a_card_whose_own_prices_are_late_is_neither_sold_nor_bought_until_they_lapse(
    home: Path, store: Store
) -> None:
    """The market fund its rule is read beside ends a session short; no other strategy waits."""
    late = Store(short="SPY")
    said = judge_handoff.hand(home, late, NOW)
    assert set(_given(home)) == {BLEND} and "SPY's prices end on 2026-11-27" in said[0]
    judge_handoff.hand(home, store, NOW)
    broker, held = _gold()
    assert judge_handoff.hand(home, late, NOW) == said
    assert _given(home)["g1"].late == LAST and _given(home)[BLEND].late is None
    ((why, filled),) = _round(home, SESSIONS[1], broker, held)
    assert filled == 0 and "its own prices were late" in why and broker.submitted() == ()
    judge_handoff.hand(home, store, NOW)
    broker, held = _gold()  #: the same morning again, its prices come
    assert _round(home, SESSIONS[1], broker, held) == [("None", 1)]
    seen = []
    for before, on in zip(SESSIONS[1:], SESSIONS[2:], strict=False):
        book.record_rates(home / ROOT, before, RATES)
        night = datetime(on.year, on.month, on.day, 3, tzinfo=UTC)
        judge_handoff.hand(home, Store(before, short="SPY"), night)
        seen.append((on, _round(home, on, broker, held)))
    assert [on for on, sent in seen if any(filled for _, filled in sent)] == [
        SESSIONS[tickets.LAPSE + 1]
    ]
    assert broker.holdings() == ()
    sold = (home / ROOT / tickets.SOLD_ON).read_text("utf-8")
    assert f"its own prices are late, its lines decided on {LAST}" in sold


def test_a_cards_death_lines_are_written_from_its_own_backtest_before_its_first_ticket(
    home: Path, store: Store
) -> None:
    """Read as traded and with dividends alike up to the sealed day; the next session it has one."""
    root = home / ROOT
    (root / kill_board.DEATH_LINES_FILE).unlink()
    said = judge_handoff.hand(home, store, NOW)
    assert any("g1: no ticket, its death lines were written tonight" in line for line in said), said
    assert _given(home) == {}
    kept = kill_board.kept(root, "g1")
    assert kept is not None and kept.fall.written == LAST
    changed = Store()
    for symbol, bars in changed.held.items():
        changed.held[symbol] = [
            replace(b, close=b.close * 2) if b.day > history_bars.SEALED_TO else b for b in bars
        ]
    again = judge_handoff._record("g1", changed, NOW.date())
    assert again == judge_handoff._record("g1", store, NOW.date())
    book.record_rates(root, SESSIONS[1], RATES)
    judge_handoff.hand(home, Store(SESSIONS[1]), datetime(2026, 12, 2, 2, tzinfo=UTC))
    assert _given(home)["g1"].symbols == ("SGLN",)
