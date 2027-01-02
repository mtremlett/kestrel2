"""After a big fall the day's own buys ask his restart rule before they go (RB-1014)."""

from __future__ import annotations

from dataclasses import astuple, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from test_balanced import quiet
from test_tickets import DAYS, GOLD, RATES
from test_tickets import ROOM as POT
from test_tickets_restart import _fallen

from desk import book, day, day_parts
from desk.book_parts import add
from desk.broker import Fill, Pretend
from desk.lines import YARDSTICK, Line
from desk.orders import Charges, Settings
from desk.risk import Restart
from desk.store import Bar
from desk.strategy import Action, Decision

HIGH, FELL, UP = date(2025, 10, 1), date(2025, 10, 2), date(2025, 10, 3)
SOON, LATER = date(2025, 10, 10), date(2025, 11, 11)
MINE, SPY = Line("A", "LSE", "GBP", 1), Line("SPY", "US", "USD", 1)
CAUSE = f"{FELL} one bad week, no fault of the desk\n"
ROOM = Settings(Decimal(10_000))


def _bars(on: date, first: int, step: int) -> tuple[Bar, ...]:
    """300 weekdays' bars up to `on`, each close `step` from the last."""
    days = [d for n in range(420, -1, -1) if (d := on - timedelta(n)).weekday() < 5][-300:]
    closes = [Decimal(first + step * n) for n in range(len(days))]
    return tuple(Bar(d, c, c, c, c, 10**7) for d, c in zip(days, closes, strict=True))


def _kept(root: Path, *made: tuple[date, int], grown: bool = False) -> None:
    """The desk's records, each day with its profit in pounds: made afresh, or grown by these."""
    root.mkdir(exist_ok=True)
    if not grown:
        (root / day.RECORDS).unlink(missing_ok=True)
    free = Charges(*[Decimal(0)] * 5)
    rows = [day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0) for d, p in made]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))


def _bought(
    root: Path,
    on: date,
    fall: int = -1_600,
    step: int = 1,
    index: Line | None = SPY,
    later: tuple[Fill, ...] = (),
    **files: str,
) -> tuple[int, str]:
    """The shares one buy of the day got, and its answer, by a book that fell and won back 400,
    in a round handed the S&P 500 by the line `index`: New York's by SPY, London's by VUAG."""
    _kept(root, (HIGH, 2_000), (FELL, fall), (UP, 400))
    book._write(root / book.LEDGER, [book.COLUMNS, *map(astuple, later)])
    for on_day in sorted({f.day for f in later}):
        book.record_rates(root, on_day, {"GBP": Decimal(1)})
    quiet(root, on)
    for name, text in files.items():
        (root / f"{name}.txt").write_text(text, "utf-8")
    whole = {MINE: _bars(on, 50, 0), **({index: _bars(on, 1_000, step)} if index else {})}
    known = {line: tuple(b for b in bars if b.day < on) for line, bars in whole.items()}
    broker, sent = Pretend(whole, {}), list[book.Sent]()
    broker.open(on)
    wanted = [Decision("rsi2", "A", known[MINE][-1].day, Action.BUY)]
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    due = {"A": MINE}
    day._orders(root, broker, ROOM, on, None, frozenset(), wanted, due, known, rates, sent, None)
    (answer,) = sent
    return answer.filled, answer.reason or ""


def test_after_a_big_fall_a_days_buy_in_either_market_waits_for_the_restart_rule(
    tmp_path: Path,
) -> None:
    never, why = _bought(tmp_path / "never", LATER, fall=-1_400, index=None)
    assert never > 0, why
    old = "2025-03-03 an old one\n"
    for index in (SPY, YARDSTICK):
        at = tmp_path / index.symbol
        at.mkdir()
        refused = {
            "a week later": _bought(at / "soon", SOON, index=index, fall_cause=CAUSE),
            "no cause written": _bought(at / "bare", LATER, index=index),
            "an earlier fall's cause": _bought(at / "old", LATER, index=index, fall_cause=old),
            "under its average": _bought(at / "u", LATER, step=-1, index=index, fall_cause=CAUSE),
        }
        for what, (shares, words) in refused.items():
            assert shares == 0 and "restart refused" in words, f"{index.symbol}, {what}: {words}"
        again, why = _bought(at / "ready", LATER, index=index, fall_cause=CAUSE)
        assert 0 < again <= never // 2, f"{index.symbol}, at half size: {again}, {why}"
    shares, words = _bought(tmp_path / "blind", LATER, index=None, fall_cause=CAUSE)
    assert shares == 0 and "S&P 500" in words, f"no index read: bought {shares}, {words}"
    shares, words = _bought(tmp_path / "bad", LATER, fall_cause="last week, bad luck\n")
    assert shares == 0 and "fall_cause.txt must hold" in words, f"bought {shares}, {words}"
    freed, why = _bought(tmp_path / "freed", SOON, index=None, fall_release=str(SOON))
    assert 0 < freed <= never // 2, f"his release buys at half size: {freed}, {why}"
    home, sent = _fallen(tmp_path / "both", 40_000), list[book.Sent]()
    (ticket,) = (s for s in home.round(DAYS[1]) if "-inc_" in s.order_id)
    known = {x: [b for b in bars if b.day < DAYS[1]] for x, bars in home.prices.items()}
    own = [Decision("rsi2", "SGLN", DAYS[0], Action.BUY)]
    args = own, {"SGLN": GOLD}, known, RATES, sent, None
    day._orders(home.root, home.broker, POT, DAYS[1], None, frozenset(), *args)
    said = [str(a.reason).split(": ", 1)[1] for a in (ticket, *sent)]
    assert said[0] == said[1] and "restart refused" in said[0], said


def test_the_restart_rule_is_read_from_the_last_day_of_the_fall_and_a_fund_fresh_and_long_enough(
    tmp_path: Path,
) -> None:
    def read(on: date, **funds: tuple[Bar, ...]) -> Restart | str | None:
        return day_parts.restart(tmp_path, ROOM, on, funds)

    fell_again, high_again = date(2025, 10, 6), date(2025, 10, 7)
    legs = ((HIGH, 2_000), (FELL, -1_600), (UP, 400), (fell_again, -400))
    _kept(tmp_path, *legs, (high_again, 200))  #: clear of the limit from then on
    (tmp_path / day_parts.FALL_CAUSE).write_text(CAUSE, "utf-8")
    twentieth, after = date(2025, 11, 3), date(2025, 11, 4)
    quiet(tmp_path, after)
    pound = _bars(twentieth, 1_000, 1)[:-1]
    early, ready = read(twentieth, VUAG=pound), read(after, VUAG=_bars(twentieth, 1_000, 1))
    assert isinstance(early, Restart) and isinstance(ready, Restart)
    assert (early.days_since_sale, ready.days_since_sale) == (19, 20)
    assert early.cause_written, "both legs under one high are one fall"
    stale, short = pound[:-1], pound[-199:]
    assert read(twentieth, SPY=stale, VUAG=pound) == early == read(twentieth, SPY=short, VUAG=pound)
    for unread in (stale, short):
        assert "S&P 500 cannot be read" in str(read(twentieth, VUAG=unread))
    healed = ((high_again, 1_600), (date(2025, 10, 8), -1_500))
    waited = ((high_again, 200), (date(2025, 11, 4), -200))
    for what, more in {"a new high": healed, "the whole wait": waited}.items():
        _kept(tmp_path, *legs)
        on = date(2025, 11, 10)
        fund = _bars(on, 1_000, 1)[:-1]
        for leg in more:  #: a day at a time, each carried on from the last asking
            quiet(tmp_path, leg[0])
            before = read(leg[0], VUAG=_bars(leg[0], 1_000, 1)[:-1])
            assert isinstance(before, Restart) and before.cause_written, what
            _kept(tmp_path, leg, grown=True)
        quiet(tmp_path, on)
        later = read(on, VUAG=fund)
        assert isinstance(later, Restart) and not later.cause_written, f"{what} ends the fall"


def test_a_fall_whose_wait_ended_in_a_buy_of_the_five_never_holds_a_buy_again(
    tmp_path: Path,
) -> None:
    """The rule is asked until buying begins again, never as a standing index filter."""

    waited, early = date(2025, 10, 31), date(2025, 10, 30)

    def bought(on: date, rule: str = "rsi2_pullback") -> tuple[Fill, ...]:
        """One share bought on a day, and sold on the first day after the wait."""
        ids = (f"{d:%Y%m%d}-{rule}-A" for d in (on, waited))
        buy, sale = (Fill(i, i, "A", 1, Decimal(1), on) for i in ids)
        return buy, replace(sale, execution_id="sale", quantity=-1, day=waited)

    never, _ = _bought(tmp_path / "never", LATER, fall=-1_400)
    for index in (SPY, None):  #: under its average, or not read at all, with no cause written
        at = tmp_path / f"again{index is None}"
        again, why = _bought(at, LATER, step=-1, index=index, later=bought(waited))
        assert 0 < again <= never // 2, f"at half size: {again}, {why}"
    for what, fills in {
        "bought inside the wait": bought(early),
        "bought before the fall": bought(HIGH),
        "a stranger's shares booked": bought(waited, "stranger"),
    }.items():
        shares, words = _bought(tmp_path / what, LATER, step=-1, later=fills)
        assert shares == 0 and "restart refused" in words, f"{what}: {words}"
