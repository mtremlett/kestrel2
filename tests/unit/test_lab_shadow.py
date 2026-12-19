"""The twenty shadow books: each strategy's own account, worked by hand, never reaching a broker."""

from __future__ import annotations

import ast
import socket
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars as store
from desk import keeper
from desk.lines import LINES, STUDIED
from desk.orders import Leg, charges
from desk.spans import Timed
from desk.store import Bar
from lab import shadow

LINE = next(x for x in LINES if x.venue == "LSE" and x.currency == "GBP" and x.leverage == 1)
START = date(2020, 1, 6)
OPENS = [100, 100, 100, 120, 130, 130, 130]  #: each day closes 2 under its open
BANNED = {
    "desk.broker",
    "desk.paper",
    "desk.book",
    "desk.live",
    "desk.placing",
    "desk.day_send",
    "desk.messenger",
}


def _bars(opens: list[int]) -> list[Bar]:
    return [
        Bar(START + timedelta(days=n), Decimal(p), Decimal(p), Decimal(p - 2), Decimal(p - 2), 1000)
        for n, p in enumerate(opens)
    ]


class _Until:
    """A planted rule: in the market while the day is before its last, whatever the bar says."""

    def __init__(self, last: int) -> None:
        self.last = START + timedelta(days=last)

    def step(self, bar: Bar, _holding: bool) -> bool:
        return bar.day < self.last


def _reaches(source: str) -> set[str]:
    """The modules a source imports that open a way to a broker."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module:
            found |= {f"{node.module}.{a.name}" for a in node.names} | {node.module}
        elif isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
    return found & BANNED


def test_twenty_strategies_each_keep_their_own_account_and_no_order_leaves_the_machine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_: Any, **__: Any) -> None:
        raise AssertionError("a send to the broker")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    assert len(shadow.twenty()) == 20 and len(shadow.SIXTEEN) == 16
    # two rules buy the same line the same day; each row is a sum worked by hand, costs in
    rules: dict[str, Any] = {"a": lambda: _Until(2), "b": lambda: _Until(3)}
    bars = {LINE: _bars(OPENS)}
    a, b = shadow.board(bars, START, {}, rules)
    buy = charges(LINE, Leg.BUY, 49, Decimal(100), Decimal(1)).total  # 49 = int(5000/100.5)
    gains = {
        a: 49 * 20 - buy - charges(LINE, Leg.SALE, 49, Decimal(120), Decimal(1)).total,
        b: 49 * 30 - buy - charges(LINE, Leg.SALE, 49, Decimal(130), Decimal(1)).total,
    }
    assert {r.gain for r in (a, b)} == set(gains.values()) and (a.trades, b.trades) == (1, 1)
    sale = charges(LINE, Leg.SALE, 49, Decimal(98), Decimal(1)).total  # day 1 closes at 98
    assert a.worst_fall == b.worst_fall == 98 + buy + sale and a.first_day == START
    # begun again, the same board; a later day never changes a day already kept
    assert shadow.board(bars, START, {}, rules) == (a, b)
    later = shadow.board({LINE: _bars(OPENS + [90, 80])}, START, {}, rules)
    assert all(x.equity == y.equity[: len(x.equity)] for x, y in zip((a, b), later, strict=True))
    # a send to a broker, planted, is refused; the module has none
    assert _reaches("from desk.broker import Broker\n") == {"desk.broker"}
    assert not _reaches(Path(shadow.__file__).read_text(encoding="utf-8"))


def test_the_board_says_on_every_row_it_is_not_judged_and_the_twenty_run() -> None:
    prices = [100 + (n * 7) % 23 + n // 5 for n in range(260)]
    rows = shadow.board({LINE: _bars(prices)}, START + timedelta(days=210), {})
    assert [r.name for r in rows] == sorted(shadow.twenty())
    text = shadow.render(rows).splitlines()
    assert len(text) == 20 and all(shadow.SAYS in line for line in text)


def test_a_foreign_line_is_priced_at_each_days_own_rate_and_a_day_without_one_is_refused() -> None:
    us = next(x for x in LINES if x.venue == "US" and x.currency == "USD" and x.leverage == 1)
    rule: dict[str, Any]
    bars, rule = {us: _bars(OPENS)}, {"a": lambda: _Until(9)}
    rates = {START + timedelta(days=n): Decimal("0.8") for n in range(7)}
    (now,) = shadow.board(bars, START, {"USD": rates}, rule)
    later = {**rates, START + timedelta(days=5): Decimal("0.5")}
    (then,) = shadow.board(bars, START, {"USD": later}, rule)
    assert now.equity[:5] == then.equity[:5] and now.equity[5:] != then.equity[5:]
    with pytest.raises(ValueError, match="no rate of pounds to USD"):
        shadow.board(bars, START, {}, rule)


DAYS = [date(2026, 12, d) for d in (10, 11, 14, 15, 16)]  #: the first day is the 14th
HOLED = LINES[0]  #: its bar of the 15th is missing
ONCE: dict[str, Any] = {
    "a": type("In", (), {"step": lambda _s, bar, _h: bar.day >= shadow.FIRST_DAY})
}


def _read(day: date) -> Any:
    def read(_: Path, line: Any) -> tuple[Bar, ...]:
        keep = (d for d in DAYS if d <= day and (line, d) != (HOLED, DAYS[3]))
        return tuple(Bar(d, p := Decimal(100 + 3 * DAYS.index(d)), p, p, p, 1000) for d in keep)

    return read


def _rate(_home: Path, day: date) -> Decimal:
    return Decimal(80 + day.day) / 100


def _at(monkeypatch: pytest.MonkeyPatch, root: Path, day: date, hour: int = 22) -> str:
    monkeypatch.setattr(store, "daily", _read(day))
    monkeypatch.setattr(keeper, "pound", _rate)
    monkeypatch.setattr(shadow, "fifty_rules", lambda: ONCE)
    return shadow.run(root, root, datetime(day.year, day.month, day.day, hour, tzinfo=UTC))


def test_the_days_board_is_printed_once_marked_to_send_and_the_command_needs_no_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    assert "told from 22:00" in _at(monkeypatch, tmp_path, DAYS[3], 21)
    assert (
        _at(monkeypatch, tmp_path, date(2026, 12, 11))
        == "shadow: no accounts are kept for 2026-12-11"
    )
    assert not list(tmp_path.iterdir())  # no board, no mark, nothing kept
    first = _at(monkeypatch, tmp_path, DAYS[2])
    assert first.startswith(shadow.SEND) and first.count(shadow.SEND) == 1  # one marked block
    again = _at(monkeypatch, tmp_path, DAYS[2])  # run twice the same day: the words, no mark
    assert again == first.removeprefix(shadow.SEND) and shadow.SEND not in again
    assert _at(monkeypatch, tmp_path, DAYS[3]).startswith(shadow.SEND)  # the next day, marked
    assert not _reaches(Path(shadow.__file__).read_text(encoding="utf-8"))


def test_the_twenty_accounts_go_on_each_day_from_one_first_day_and_are_told_to_him_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first, second, third = (
        _at(monkeypatch, tmp_path, d).removeprefix(shadow.SEND) for d in DAYS[2:]
    )
    assert f"{HOLED.symbol}: no bar for 2026-12-15" in second and "no bar" not in third
    assert shadow.NO_ORDER in third and "first day 2026-12-14" in third

    def expect(last: int, left_out: Any) -> str:
        bars = {
            ln: tuple(b for b in _read(DAYS[-1])(tmp_path, ln) if b.day <= DAYS[last])
            for ln in LINES
        }
        return shadow.render(
            shadow.board({k: v for k, v in bars.items() if k != left_out}, shadow.FIRST_DAY,
                         {"USD": {d: _rate(tmp_path, d) for d in DAYS}}, ONCE)
        )  # fmt: skip

    assert expect(2, None) in first and expect(3, HOLED) in second and expect(4, None) in third
    assert expect(2, None) != expect(4, None)


def test_the_fifty_are_the_twenty_and_thirty_more_daily_rules_each_once() -> None:
    from lab import rulebook

    names = list(shadow.fifty())
    assert len(names) == 50 and len(set(names)) == 50
    assert set(shadow.twenty()) <= set(names)
    extra = set(names) - set(shadow.twenty())
    assert len(extra) == 30 and extra <= set(rulebook.daily())
    assert not any("[" in n for n in extra)
    assert not any(f"zoo_{n}" in shadow.twenty() for n in extra)
    assert list(shadow.fifty()) == names


def test_the_days_board_keeps_all_fifty_accounts_and_says_fifty(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    handed: list[Any] = []

    def spy(_b: Any, _s: date, _f: Any, rules: Any = None) -> tuple[shadow.Row, ...]:
        handed.append(rules)
        return ()

    monkeypatch.setattr(store, "daily", _read(DAYS[2]))
    monkeypatch.setattr(keeper, "pound", _rate)
    monkeypatch.setattr(shadow, "board", spy)
    words = shadow.run(tmp_path, tmp_path, datetime(2026, 12, 14, 22, tzinfo=UTC))
    assert len(handed) == 1 and handed[0] is not None, "the board was left to its default twenty"
    assert sorted(handed[0]) == sorted(shadow.fifty())
    assert "The fifty accounts, 2026-12-14:" in words and shadow.NO_ORDER in words


def test_every_one_of_the_fifty_makers_gives_a_fresh_rule_each_call() -> None:
    made = shadow.fifty_rules()
    assert list(made) == list(shadow.fifty())
    for name, make in made.items():
        first, second = make(), make()
        assert callable(getattr(first, "step", None)) and first is not second, name


LEVERED = tuple(ln for ln in STUDIED if ln.leverage > 1)


@pytest.fixture(autouse=True)
def _no_hours(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(store, "timed", lambda *_: ())


def _hourly(_p: Path, line: Any, span: str, since: datetime, until: datetime) -> tuple[Timed, ...]:
    """Each leveraged studied line's stored hour bars: 400 from 30 Nov, rising; none for others."""
    if span != "1h" or line not in LEVERED:
        return ()
    first, made = datetime(2026, 11, 30, 8, tzinfo=UTC), []
    for k in range(400):
        c = Decimal(1000 + 5 * k)
        made.append(Timed("1h", first + timedelta(hours=k), c, c + 3, c - 3, c, 1000))
    return tuple(b for b in made if since <= b.start < until)


def test_the_days_board_lists_both_supertrend_books_on_each_studied_leveraged_line_from_its_hour_bars(  # noqa: E501 the named check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(store, "timed", _hourly)
    words = _at(monkeypatch, tmp_path, DAYS[4])
    for line in LEVERED:
        rows = [w for w in words.splitlines() if line.symbol in w and "supertrend" in w]
        assert len(rows) == 2, f"{line.symbol}: {rows} - both Supertrend books, on its hour bars"
        assert all(shadow.SAYS in r and "trades" in r for r in rows), rows
        assert any("filtered" in r for r in rows) and any("plain" in r for r in rows), rows
    plain = [ln for ln in STUDIED if ln.leverage == 1]
    assert not any(ln.symbol in w and "supertrend" in w for ln in plain for w in words.splitlines())
    assert shadow.NO_ORDER in words


def test_a_studied_line_whose_hour_bars_stop_before_the_day_is_named_left_out_and_the_rest_are_listed(  # noqa: E501 the named check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    gone = next(ln for ln in LEVERED if ln.symbol == "3ANT")

    def holed(p: Path, line: Any, span: str, since: datetime, until: datetime) -> tuple[Timed, ...]:
        got = _hourly(p, line, span, since, until)
        return tuple(b for b in got if b.start.date() < DAYS[3]) if line == gone else got

    monkeypatch.setattr(store, "timed", holed)
    lines = _at(monkeypatch, tmp_path, DAYS[4]).splitlines()
    out = [w for w in lines if w.startswith("Left out") and "3ANT" in w]
    assert len(out) == 1 and "hour" in out[0], f"3ANT's missing hour bars not named: {out}"
    assert not any("3ANT" in w and "supertrend" in w for w in lines)
    for line in LEVERED:
        if line != gone:
            assert sum(line.symbol in w and "supertrend" in w for w in lines) == 2


def test_five_of_the_fifty_take_one_share_paper_orders_each_week_and_ten_weeks_take_every_one_once() -> (  # noqa: E501 the named check
    None
):
    monday = date(2026, 12, 14)
    weeks = [shadow.five(monday + timedelta(weeks=n)) for n in range(10)]
    assert all(len(week) == 5 for week in weeks)
    assert sorted(name for week in weeks for name in week) == sorted(shadow.fifty())
    assert all(shadow.five(monday + timedelta(days=d)) == weeks[0] for d in (4, 6, 70))
    with pytest.raises(ValueError, match="2026-12-13"):
        shadow.five(date(2026, 12, 13))
