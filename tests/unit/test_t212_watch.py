"""Contract tests for desk.t212_watch: his live account watched, one Telegram for each state new
since the last look (a fill, a stop, a take-profit, an RSI or CCI past its line), none again while
it holds (his 20 Dec)."""

from __future__ import annotations

import ast
import json
import re
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, messenger, t212_watch, venues
from desk.book_parts import keep
from desk.lines import POLLED_LINES, Line
from desk.paper import Live
from desk.spans import Timed
from desk.store import Bar
from desk.t212 import KEY_FILE, Client, Refused, Side, keys
from desk.t212_readings import Priced, Reader, cci_of, rsi_of, zones
from desk.t212_watch import (
    begun,
    ended,
    failed,
    store_bars,
    tell,
    watch,
)
from desk.t212_words import HIS_CHOICE

ISIN = "GB00BH4HKS39"
LINE = Line("TST", "LSE", "GBP", 1, isin=ISIN)
AT = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
TODAY = AT.date()


def _bars(closes: Sequence[str | int], end: date = TODAY, under: int = 1) -> list[Bar]:
    """Daily bars of these closes, the last on `end`, each low `under` below its close."""
    closes = list(closes)
    day = end - timedelta(len(closes) - 1)
    return [
        Bar(day + timedelta(i), Decimal(c), Decimal(c) + 1, Decimal(c) - under, Decimal(c), 1000)
        for i, c in enumerate(closes)
    ]


def test_rsi_and_cci_read_their_known_answers_and_name_the_zone_past_each_line() -> None:
    rising = _bars(range(100, 130))
    assert rsi_of([b.close for b in rising]) == 100
    assert rsi_of([b.close for b in rising[:14]]) is None  #: fifteen closes needed
    assert cci_of(_bars([100] * 25)) is None  #: a flat line has no CCI
    # twenty typical prices 1..20: mean 10.5, mean deviation 5, so CCI = 9.5 / 0.075
    assert cci_of(_bars(range(1, 21))) == Decimal("9.5") / Decimal("0.075")
    assert set(zones(rising)) == {"RSI", "CCI"}
    assert zones(rising)["RSI"][0] == zones(rising)["CCI"][0] == "overbought"
    falling = _bars(range(130, 100, -1))
    assert zones(falling)["RSI"] == ("oversold", Decimal(0))
    wavy = _bars([100, 101] * 15)
    assert zones(wavy) == {}


def _minutes(at: datetime, opened: int = 100, high: int = 100) -> list[Timed]:
    """Twenty sessions of one-minute bars about 100 with a normal dip of 10%, then the look's own
    day from its open, the newest bar two minutes old."""

    def bar(day: date, clock: time, o: int, h: int, low: int) -> Timed:
        start, dear = datetime.combine(day, clock, UTC), Decimal(o)
        return Timed("1m", start, dear, Decimal(h), Decimal(low), dear, 100)

    out = []
    for day in venues.sessions("LSE", TODAY - timedelta(days=28), TODAY - timedelta(days=1)):
        out += [bar(day, time(8), 100, 100, 99), bar(day, time(9), 100, 100, 90)]
        out.append(bar(day, time(16, 29), 100, 100, 100))
    if at.time() >= time(8):
        out.append(bar(TODAY, time(8), opened, high, opened))
        out.append(bar(TODAY, (at - timedelta(minutes=2)).time(), opened, opened, opened))
    return out


def _fresh(read: Reader, at: datetime, opened: int = 100, high: int = 100) -> Reader:
    """The reader given, with one-minute bars up to the look."""
    return lambda line, stored: (
        _minutes(at, opened, high) if stored == "1m" else read(line, stored)
    )


def _client(shares: int, price: float, stop: int | None = 1, covers: int | None = None) -> Client:
    """His account: a holding, and a pending stop on all of it unless said (None: no stop; a
    stop at 0: his orders are refused)."""
    pending = [
        {"ticker": "TSTl_EQ", "type": "STOP", "quantity": -(covers or 100), "stopPrice": stop}
    ]
    answers = {
        "/equity/orders": pending if stop else [],
        "/equity/metadata/instruments": [
            {"ticker": "TSTl_EQ", "isin": ISIN, "currencyCode": "GBP"}
        ],
        "/equity/portfolio": [
            {
                "ticker": "TSTl_EQ",
                "quantity": shares,
                "averagePrice": 100,
                "currentPrice": price,
                "initialFillDate": "2026-12-01T16:11:51.000+00:00",
            }
        ][:shares],
    }

    def wire(address: str, _headers: Mapping[str, str]) -> bytes:
        path = address.removeprefix(Side.LIVE.value)
        if stop == 0 and path == "/equity/orders":
            raise Refused("Trading 212 answered 403 to /equity/orders")
        return json.dumps(answers[path]).encode()

    env = {f"TRADING212_LIVE_API_{part}": "fake" for part in ("KEY", "SECRET")}
    return Client(Side.LIVE, env, wire)


class Phone:
    """His account looked at through a fake door: the messages of each look, by its minute."""

    def __init__(self, home: Path, day: int = 21) -> None:
        self.home, self.day, self.said = home, day, list[str]()
        self.out, self.tries = False, 0  #: Telegram is out, and how often it was asked

    def post(self, text: str) -> int:
        self.tries += 1
        if self.out:
            raise messenger.Undelivered("refused, 502")
        self.said.append(text)
        return len(self.said)

    def look(
        self,
        client: Client,
        clock: time,
        read: Reader | None = None,
        daily: Callable[[Line], Sequence[Bar]] | None = None,
    ) -> list[str]:
        self.said = []
        at = datetime.combine(date(2026, 12, self.day), clock, UTC)
        read = read or _fresh(_calm, at)
        plan = daily or (lambda _l: _bars([100, 101] * 30, under=3))
        watch(self.home, client, {ISIN: LINE}, read, plan, self.post, at)
        return self.said


def _calm(_line: Line, _span: str) -> Sequence[Priced]:
    return _bars([100, 101] * 30)


def _heads(said: Sequence[str]) -> list[str]:
    """What each message begins with: the one instruction of a holding, or its kind."""
    return [words.split("\n")[0].removeprefix("T212 ") for words in said]


def test_the_commonest_life_is_one_message_a_change_and_silence_while_nothing_changes(
    tmp_path: Path,
) -> None:
    """No gap up: bought with no stop, a stop set, a take-profit, a third sold, the stop hit."""
    phone = Phone(tmp_path)

    def look(minute: int, shares: int, price: int, stop: int | None = None) -> list[str]:
        at = AT + timedelta(minutes=minute)
        account = _client(shares, price, stop, shares)
        return phone.look(account, at.time(), _fresh(_calm, at, price, price))

    (first,) = look(0, 9, 100)
    assert first.split("\n") == [
        "T212 TST £100.00: SET STOP TO £97.00 on all 9 shares",
        "Price 2 min old.",
        "Held: 9 shares at £100.00.",
        "Its stop: £97.00, the agreed one, "
        "losing £27.00 from the price and cost if it sold all held.",
        "Your own stop: none pending.",
    ]
    assert look(3, 9, 101, 97) == []  #: he has set it
    (third,) = look(6, 9, 104, 97)
    assert "SELL A THIRD: 3 of your 9 shares" in third and "since the open" not in third
    assert "set a new stop at £100.00" in third
    assert look(9, 9, 103, 97) == []
    (left,) = look(12, 6, 104)
    assert _heads([left]) == ["TST £104.00: SET STOP TO £100.00 on all 6 shares"]
    assert look(15, 6, 103, 100) == []
    (hit,) = look(18, 6, 99)
    assert "SELL ALL: all 6 shares" in hit and "look in the app" in hit
    assert look(21, 6, 100) == []  #: inside 1%: it stands
    assert look(24, 0, 100) == ["T212 TST: no longer held."]
    assert look(27, 0, 100) == []


def test_a_gap_up_is_sold_in_half_and_the_rest_followed_up_step_by_step(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    early = Timed("1m", AT.replace(hour=7, minute=28), *(Decimal(100),) * 4, 5)
    before = [*_minutes(AT.replace(hour=7)), early]  #: a trade two minutes old, before the open
    phone.look(
        _client(10, 100, 97, 10), time(7, 30), lambda x, s: before if s == "1m" else _calm(x, s)
    )

    def gapped(minute: int, high: int = 110) -> Reader:
        return _fresh(_calm, AT + timedelta(minutes=minute), 106, high)

    (half,) = phone.look(_client(10, 107, 97, 10), time(10), gapped(0))
    assert "1) cancel your stop order at £97.00; 2) sell 5 shares; 3) set a new stop at £99.00" in (
        half
    )
    (step,) = phone.look(_client(10, 107, None), time(10, 3), gapped(3))  #: cancelled, not sold
    assert "cancel" not in step and "sell 5 shares" in step
    (sold,) = phone.look(_client(5, 107, None), time(10, 6), gapped(6))
    assert "SET STOP TO £99.00 on all 5 shares" in sold
    assert phone.look(_client(5, 107, 99, 5), time(10, 9), gapped(9)) == []
    (up,) = phone.look(_client(5, 112, 99, 5), time(10, 12), gapped(12, 115))
    assert "SET STOP TO £103.50" in up and "cancel your stop order at £99.00" in up


def test_an_rsi_or_a_cci_is_told_as_it_enters_and_again_only_after_it_has_cleared(
    tmp_path: Path,
) -> None:
    phone, spans = Phone(tmp_path), dict[str, Sequence[Priced]]()

    def look(minute: int) -> list[str]:
        at = AT + timedelta(minutes=minute)
        read = _fresh(lambda _l, stored: spans.get(stored, _calm(LINE, stored)), at)
        return phone.look(_client(10, 100, 97, 10), at.time(), read)

    look(0)
    spans["15m"] = _bars(range(130, 100, -1))
    told = look(3)
    (both,) = told
    assert both.startswith("T212 RSI/CCI\nTST, price £100.00: 15m RSI 0.0 oversold; 15m CCI -")
    assert both.endswith(" oversold. Price 2 min old.")
    assert look(6) == []
    del spans["15m"]
    assert look(9) == []
    spans["15m"] = _bars(range(130, 100, -1))
    phone.out = True
    with pytest.raises(ValueError, match="1 message not delivered"):
        look(12)
    phone.out = False
    assert look(15) == told  #: refused, and told at the next look


def test_a_span_unread_short_or_stale_is_told_never_read_as_calm(tmp_path: Path) -> None:
    stale = _bars([100, 101] * 30, date(2026, 11, 29))

    def read(_line: Line, stored: str) -> Sequence[Priced]:
        if stored == "1h":
            raise LookupError("the store never held 1h bars")
        return stale[:5] if stored == "4h" else stale

    said = Phone(tmp_path).look(_client(10, 100), time(10), _fresh(read, AT))
    data = sorted(s for s in said if s.startswith("T212 DATA"))
    assert [d.split(":")[1].split()[1] for d in data] == ["15m", "1d", "1h", "4h", "5m"], data
    assert "5 bars, 20 needed" in " ".join(data) and "never held" in " ".join(data)
    old = Phone(tmp_path / "old").look(  #: no trade known: what is not read is still told
        _client(10, 100), time(10), lambda x, s: [] if s == "1m" else read(x, s)
    )
    assert sum("T212 DATA" in s for s in old) == len(data), old


def test_while_telegram_is_out_nothing_is_lost_and_the_newest_truth_is_what_comes(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97, 10), time(10))
    phone.out = True
    for minute, price in ((3, 96.5), (6, 99)):
        with pytest.raises(ValueError, match="1 message not delivered"):
            phone.look(_client(10, price, None), time(10, minute))
    phone.out = False
    (told,) = phone.look(_client(10, 99, None), time(10, 9))
    lines = told.split("\n")
    assert lines[0] == "T212 TST £99.00: SET STOP TO £97.00 on all 10 shares"
    assert lines[2].startswith("SENT LATE, of Mon 21 Dec 10:03 UK: AT ITS STOP: £97.00")
    assert lines[3].startswith("SENT LATE, of Mon 21 Dec 10:06 UK: BACK OVER ITS STOP")
    phone.out, phone.tries = True, 0
    with pytest.raises(ValueError, match="not delivered"):
        phone.look(_client(0, 100), time(10, 12))
    phone.out = False
    assert phone.look(_client(0, 100), time(10, 15)) == ["T212 TST: no longer held."]


def test_stops_unread_are_told_from_the_second_look_and_when_they_are_read_again(
    tmp_path: Path,
) -> None:
    phone, unread, read = Phone(tmp_path), _client(10, 100, 0), _client(10, 100, 97, 10)
    phone.look(read, time(10))
    assert phone.look(unread, time(10, 3)) == [] == phone.look(read, time(10, 6))
    assert phone.look(unread, time(10, 9)) == []
    (told,) = phone.look(unread, time(10, 12))
    assert told.startswith("T212 DATA: your pending stops cannot be read") and "403" in told
    assert phone.look(unread, time(10, 15)) == []
    assert phone.look(read, time(10, 18)) == ["T212 DATA: your pending stops are read again"]


def test_the_table_says_what_the_messages_say_twice_a_day_and_is_asked_again_when_refused(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    message, table = phone.look(_client(10, 100, None), time(8, 12))
    assert table.startswith("T212 TABLE morning, Mon 21 Dec 08:12 UK, 1 holding\n\n")
    assert _heads([message])[0] in table
    assert phone.look(_client(10, 100, None), time(8, 15)) == []
    phone.out = True
    with pytest.raises(ValueError, match="1 message not delivered"):
        phone.look(_client(10, 100, None), time(14, 15))
    phone.out = False
    (late,) = phone.look(_client(10, 100, None), time(14, 18))
    assert late.startswith("T212 TABLE afternoon")


def test_a_locked_daily_store_fails_the_look_and_the_stop_he_knows_is_still_watched(
    tmp_path: Path,
) -> None:
    def locked(_line: Line) -> Sequence[Bar]:
        raise sqlite3.OperationalError("database is locked")

    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97, 10), time(10))
    with pytest.raises(ValueError, match="daily bars of TST not read"):
        phone.look(_client(10, 90, None), time(10, 3), daily=locked)
    (told,) = phone.said
    assert "SELL ALL" in told and "Its stop: £97.00" in told
    with pytest.raises(ValueError, match="daily bars of TST not read"):
        phone.look(_client(10, 90, None), time(10, 6), daily=locked)
    (told,) = phone.said  #: from the second look in a row
    assert "NOT PLANNED" in told and "Its stop is still £97.00" in told
    (back,) = phone.look(_client(10, 90, None), time(10, 9))
    assert "Its signals are back" in back


def test_a_holding_with_no_plan_and_no_line_says_that_no_stop_of_it_is_watched(
    tmp_path: Path,
) -> None:
    phone, account = Phone(tmp_path), _client(10, 100, 80)
    (told,) = phone.look(account, time(10), daily=lambda _l: [])
    head = "TST £100.00: LOOK IN THE APP: the desk watches no stop for it"
    assert _heads([told]) == [head] and "NO STOP OF IT IS WATCHED" in told
    (table,) = phone.look(account, time(14, 15), daily=lambda _l: [])  #: and in each table again
    assert head in table
    (back,) = phone.look(account, time(14, 18))
    assert "Its signals are back" in back and "SET STOP TO £97.00" in back


def test_a_record_unreadable_hides_no_sale_and_one_not_replaced_repeats_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone, account = Phone(tmp_path), _client(10, 100, 97, 10)
    phone.look(account, time(10))
    for broken in ('{"X', ""):  #: cut short, or of no bytes: the other copy is read
        (tmp_path / "minds.csv").write_text(broken, encoding="utf-8")
        assert phone.look(account, time(10, 3)) == []

    def held_open(path: Path, rows: Iterable[Sequence[object]]) -> None:
        if path.name == "minds.csv":
            raise PermissionError("open in another program")
        keep(path, rows)

    monkeypatch.setattr("desk.t212_watch.keep", held_open)
    assert phone.look(_client(0, 100), time(10, 6)) == ["T212 TST: no longer held."]
    assert phone.look(_client(0, 100), time(10, 9)) == []


@pytest.mark.parametrize("broken", ['{"X', ""])  #: cut short, or of no bytes
def test_a_record_lost_whole_says_so_until_it_is_delivered(tmp_path: Path, broken: str) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97, 10), time(10))
    for kept in tmp_path.glob("minds*.csv"):
        kept.write_text(broken, encoding="utf-8")
    phone.out = True
    with pytest.raises(ValueError, match="1 message not delivered"):
        phone.look(_client(0, 100), time(10, 3))
    phone.out = False
    (told,) = phone.look(_client(0, 100), time(10, 6))
    assert "lost its record" in told and "sold since then" in told
    assert phone.look(_client(0, 100), time(10, 9)) == []


def test_a_memory_that_does_not_come_back_whole_begins_that_holding_again(tmp_path: Path) -> None:
    phone, account = Phone(tmp_path), _client(10, 100, 97, 10)
    phone.look(account, time(10))
    keep(tmp_path / "minds.csv", [("", "1"), (ISIN, json.dumps(["TST", {"day": "x"}]))])
    (told,) = phone.look(account, time(10, 3))
    assert "Held: 10 shares" in told


def test_a_locked_record_of_messages_ends_no_look_and_loses_no_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone, waits = Phone(tmp_path), list[str]()

    def locked(_root: Path, _now: datetime, name: str, _text: str, _post: messenger.Post) -> None:
        waits.append(name)
        raise sqlite3.OperationalError("database is locked")

    with monkeypatch.context() as door:
        door.setattr("desk.t212_watch.messenger.send", locked)
        both = [("a", "a", "words"), ("b", "b", "words")]
        assert tell(tmp_path, both, phone.post, AT) == (0, ["a", "b"])
        assert waits == ["a"]  #: one wait on the lock, not one for each
        keep(tmp_path / "watch_failing.csv", [("count", "9")])
        begun(tmp_path, phone.post, AT)  #: neither the alarm nor its end stops a look
        ended(tmp_path, phone.post, AT)
        with pytest.raises(ValueError, match="not delivered"):
            phone.look(_client(10, 100, 80), time(10, 15))
    phone.out, phone.tries = True, 0
    assert tell(tmp_path, [(c, c, "words") for c in "abcde"], phone.post, AT)[1] == [*"abcde"]
    assert phone.tries == 3  #: a long outage never holds a look
    phone.out = False
    (told,) = phone.look(_client(10, 100, 80), time(10, 18))
    assert "SET STOP TO £97.00" in told


def test_a_stale_price_tells_no_order_and_the_fresh_one_after_tells_it(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97, 10), time(9))
    old = [b for b in _minutes(AT) if b.start.date() < TODAY - timedelta(days=4)]

    def stale(line: Line, span: str) -> Sequence[Priced]:
        return old if span == "1m" else _calm(line, span)

    assert phone.look(_client(10, 90, None), time(10), stale) == []
    (told,) = phone.look(_client(10, 90, None), time(10, 5))
    assert told.startswith("T212 TST £90.00: SELL ALL")


def test_a_held_line_is_priced_from_the_paper_quote_and_says_when_it_falls_back() -> None:
    line = next(iter(POLLED_LINES))
    at = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
    sent = at - timedelta(seconds=7)
    planted = Live(Decimal("9.98"), Decimal("10.02"), Decimal("10.00"), sent, "IBKR paper broker")
    price, words = t212_watch.quoted(line, lambda _line: planted, Decimal("8.00"), at)
    assert price == Decimal("10.00")
    assert "7 seconds" in words and "IBKR paper broker" in words

    def refused(_line: object) -> Live:
        raise ValueError("the paper broker gave no live price")

    price, words = t212_watch.quoted(line, refused, Decimal("8.00"), at)
    assert price == Decimal("8.00")
    assert "no live quote" in words
    bare = Live(Decimal("9.98"), None, None, sent, "IBKR paper broker")
    price, words = t212_watch.quoted(line, lambda _line: bare, Decimal("8.00"), at)
    assert price == Decimal("8.00") and "no live quote" in words


#: Words that tell him to act. `utter`, `_part` and the names of `Kind` alone may hold them.
ORDERS = re.compile(
    r"SELL |SET STOP|\bsell\b(?! all at)|\bcancel\b|\b(set|move|raise|lower|loosen|place) "
    r"(a|the|your|yours|it|one)\b|\bbuy (a|more|it)\b"
)


def _spoken(tree: ast.AST, alone: Sequence[str]) -> Iterable[str]:
    """Every string in the code but docstrings and what the few that may speak hold."""
    for node in ast.iter_child_nodes(tree):
        named = isinstance(node, ast.FunctionDef | ast.ClassDef) and node.name in alone
        if named or isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value
        yield from _spoken(node, alone)


def test_no_other_place_words_an_instruction() -> None:
    files = sorted(Path(t212_watch.__file__).parent.glob("t212*.py"))
    assert len(files) >= 7
    for path in files:
        alone = ("Kind", "utter", "_uttered", "_part") if path.name == "t212_one.py" else ()
        for words in _spoken(ast.parse(path.read_text(encoding="utf-8")), alone):
            if " " in words and words != HIS_CHOICE:  #: his choice of stop, told as one: no order
                assert not ORDERS.search(words), f"{path.name}: {words}"
    for words in ("SELL all 5 now", "raise yours from", "set one at", "sell a third"):
        assert ORDERS.search(words)  #: the words of the old eight places


def test_his_key_file_fills_only_the_names_the_environment_lacks(tmp_path: Path) -> None:
    names = [f"TRADING212_LIVE_API_{p}" for p in ("KEY", "SECRET")]
    assert keys({"X": "1"}, tmp_path / KEY_FILE) == {"X": "1"}
    (tmp_path / KEY_FILE).write_text(json.dumps({names[0]: "filed", names[1]: "filed2"}))
    got = keys({names[0]: "env", "X": "1"}, tmp_path / KEY_FILE)
    assert got == {names[0]: "env", names[1]: "filed2", "X": "1"}


def test_a_watch_that_keeps_failing_says_so_once_an_hour(tmp_path: Path) -> None:
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    for minute in range(0, 48, 3):
        begun(tmp_path, post, AT + timedelta(minutes=minute))
        failed(tmp_path, "Trading 212 answered 401")
        assert len(said) == (minute >= 9)  #: a failure or two are only tried again
    assert "T212 WATCH FAILED 3 looks" in said[0] and said[0].endswith("answered 401")
    begun(tmp_path, post, AT + timedelta(hours=1))
    begun(tmp_path, post, AT + timedelta(hours=2))  #: the look before was killed: no reason kept
    assert len(said) == 3 and said[2].endswith("it did not end")

    def refuses(_text: str) -> int:
        raise messenger.Undelivered("refused, 502")

    ended(tmp_path, refuses, AT + timedelta(hours=2))
    begun(tmp_path, post, AT + timedelta(hours=3))  #: no false alarm while the word is owed
    ended(tmp_path, post, AT + timedelta(hours=3))
    ended(tmp_path, post, AT + timedelta(hours=3))
    assert len(said) == 4 and "T212 WATCH BACK" in said[3]
    for minute in range(3, 15, 3):
        begun(tmp_path, post, AT + timedelta(hours=3, minutes=minute))
    assert len(said) == 5 and "T212 WATCH FAILED 3 looks" in said[4]
    ended(tmp_path, post, AT + timedelta(hours=3, minutes=20))
    for minute in range(23, 35, 3):  #: and again, within the hour of the last alarm
        begun(tmp_path, post, AT + timedelta(hours=3, minutes=minute))
    assert len(said) == 7 and "T212 WATCH FAILED 3 looks" in said[6]


def test_the_minute_that_dates_a_price_is_read_from_the_store_itself(tmp_path: Path) -> None:
    bar = Timed("1m", AT, *(Decimal(100),) * 4, 5)
    with bars.writing(tmp_path / bars.LIVE) as round_:
        round_.timed(LINE, "1m", [bar])
    assert list(store_bars(tmp_path, LINE, "1m", AT + timedelta(minutes=2))) == [bar]
