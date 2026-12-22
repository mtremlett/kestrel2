"""RB-646: a faithful card's row that passes gets a paper ticket for what is its own: its fund, its
fill and its size, from the board's own answer, through the bench door, to the desk's order plan.
Planted prices, a pretend broker; nothing is connected."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from last_year import answered

from desk import book, day, halt, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import CAPITAL, PREFLIGHTS, ROOT
from desk.lines import LINES, TAG, Line
from desk.orders import Refused, Settings
from desk.store import Bar
from lab import (
    bills,
    card_board,
    card_freeze,
    card_rows,
    history_bars,
    judge_bench,
    judge_board,
    judge_counted,
    judge_final,
    judge_fresh,
    judge_handoff,
    judge_results,
    judge_ticket,
    judge_trial,
    promotion,
)
from lab.card_dates import Window
from lab.judge_board import Cell
from lab.judge_final import Verdict

LAST = date(2026, 11, 30)  #: a month's last session: the planted row holds gold at its close
NOW = datetime(2026, 12, 1, 2, tzinfo=UTC)
NEXT, AFTER, THEN = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)
RAN = date(2026, 12, 22)
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}
WINDOW = {"anchor": "month_end", "from": -2, "to": 3}
GOLD = next(line for line in LINES if line.symbol == "SGLN")
ROW = """card = "calendar/made-up.md"
card_sha256 = "abc"
lines = [{funds}]
when = {{ window = {{ anchor = "month_end", from = -2, to = 3 }} }}
fill = "{fill}"
prices = "as_traded"

[[cases]]
from = "2026-11-02"
to = "2026-12-15"
trades = ["2026-11-27", "2026-12-03"]
"""


class Store:
    """The ten funds and SPY, dividends in and as traded (half the price): gold rises over the
    planted row's holdings and slips on other days, every other fund wanders by itself."""

    def __init__(self) -> None:
        self.held: dict[str, list[Bar]] = {}
        days = venues.sessions("US", date(2006, 1, 3), LAST)
        inside = np.append(False, Window.parse(WINDOW).held(days)[:-1])  #: held since yesterday
        funds = [fund.symbol for fund in judge_board.funds()]
        for at, fund in enumerate(dict.fromkeys(("SPY", *funds))):
            noise = np.random.default_rng(at).normal(
                0, 0.012 if fund == "GLD" else 0.004, len(days)
            )
            drift = np.where(inside, 0.006, -0.0005) if fund == "GLD" else 0.0001
            steps = np.full(len(days), 0.00005) if fund == "SHY" else drift + noise
            path = 100 * np.exp(np.cumsum(steps))
            for tail, share in ((TAG, 1.0), ("", 0.5)):
                closes = [Decimal(str(round(float(p) * share, 2))) for p in path]
                self.held[fund + tail] = [
                    Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=True)
                ]
        months = [date(y, m, 1) for y in range(2005, 2007) for m in range(1, 13)]
        self.held[bills.RATE_LINE.symbol] = [Bar(d, *(Decimal(5),) * 4, 0) for d in months]

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


class Sealed:
    """The same store as a judging run reads it: to the sealed day."""

    def __init__(self, store: Store) -> None:
        self.store = store

    def __call__(self, line: Line) -> Sequence[Bar]:
        return [b for b in self.store(line) if b.day <= history_bars.SEALED_TO]

    traded = __call__


@pytest.fixture(scope="module")
def store() -> Store:
    return Store()


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data folder: the ladder counted, the pound kept, and one made-up row confirmed, frozen."""
    folder = tmp_path / "cards"
    (tmp_path / ROOT).mkdir()
    folder.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", folder)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen.toml")
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    _write("g1")
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), NOW)
    book.record_rates(tmp_path / ROOT, LAST, RATES)
    return tmp_path


def _write(name: str, fill: str = "next_open", funds: str = '"GLD"') -> None:
    """The row, and the frozen file made again round it."""
    (card_rows.CARDS / f"{name}.toml").write_text(ROW.format(fill=fill, funds=funds), "utf-8")
    _freeze()


def _freeze() -> None:
    ids = sorted(path.stem for path in card_rows.CARDS.glob("*.toml"))
    marks = "\n".join(f'{i} = "{card_freeze.mark(i)}"' for i in ids)
    known = "\n".join(f'{i} = "abc"' for i in ids)
    card_freeze.FROZEN_ROWS.write_text(f"[rows]\n{marks}\n[confirmed]\n{known}\n", "utf-8")


#: what the board kept and said of an answer already asked for here: its row's mark, its noes, its
#: store -> each file's new lines, and its words
ASKED: dict[tuple[object, ...], tuple[dict[Path, str], str]] = {}
FILES = (judge_final.VERDICTS, judge_results.RESULTS, judge_bench.SEATS)


def _judge(home: Path, store: Store, *no: str) -> str:
    """The board's own keeping of one answer, its figures read from the row's real book and each
    rung a yes but those named; the same one asked for again is written as it was."""
    key = (card_freeze.mark("g1"), no, id(store))
    if key not in ASKED:
        apart = home / f"asked {len(ASKED)}"
        judge_counted.keep(apart, judge_counted.mark(), {}, (), NOW)
        said = _told(apart, store, no)
        ASKED[key] = {name: (apart / name).read_text("utf-8") for name in FILES}, said
    for name, rows in ASKED[key][0].items():
        (home / name).parent.mkdir(exist_ok=True)
        with (home / name).open("a", encoding="utf-8") as out:
            out.write(rows)
    return ASKED[key][1]


def _told(home: Path, store: Store, no: Sequence[str], name: str = "g1") -> str:
    fed = card_board.read(name, Sealed(store))
    fed.register(name)
    up = judge_board.BOARD_RUNGS
    cells = {name: {r.name: Cell(r.name not in no, RAN) for r in up}}
    return judge_board._told(up, cells, fed.closes, fed.days, home, RAN)[name]


def _card(home: Path, store: Store) -> judge_ticket.Own:
    return judge_ticket.card("g1", store, home, NOW)


def _refused(home: Path, store: Store, why: str) -> None:
    """No ticket by its own door, by the handoff's or on any file."""
    with pytest.raises(ValueError, match=f"^g1: no paper ticket, .*{why}"):
        judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    made = judge_handoff.made(home, store, NOW)
    assert made["tickets"] == []
    assert not (home / ROOT / judge_ticket.TICKETS).exists()


def _round(home: Path, on: date, broker: Pretend, held: Sequence[Bar]) -> tuple[book.Sent, ...]:
    root = home / ROOT
    broker.open(on)
    with (root / PREFLIGHTS).open("a", encoding="utf-8") as out:
        out.write(f"PREFLIGHT {on:%a %d %b}: READY. all.\n")
    saved, room = {GOLD: [b for b in held if b.day < on]}, Settings(CAPITAL)
    return day.trade(root, saved, broker, room, on, RATES, handed=tickets.handed(root))


def _gold(price: int = 50) -> tuple[Pretend, list[Bar]]:
    held = [Bar(d, *(Decimal(price),) * 4, 10**7) for d in (LAST, NEXT, AFTER, THEN)]
    return Pretend({GOLD: held}, {}), held


def test_a_card_walks_from_the_boards_own_command_to_one_share_of_its_own_fund(
    home: Path, store: Store
) -> None:
    """The whole road: the board judges the row on every rung, asks the bench door and keeps both;
    the ticket is gold's, at the next open; the desk's round buys one share of the London fund."""
    said = judge_board.command(Sealed(store), RAN, only="g1", keep=home)[0]
    assert "; paper bench: on, UNPROVEN; ladder" in said and "; final: passed" in said, said
    assert judge_handoff.main(home, store, NOW) == 0
    (one,) = tickets.handed(home / ROOT).tickets
    assert (one.strategy, one.tier, one.symbols) == ("g1", "paper trial", ("SGLN",))
    assert one.judged == "judged in dollars only; last year not seen; UNPROVEN"
    assert one.own is not None and one.own.fill == "next_open" and set(one.own.parts) == {"SGLN"}
    broker, held = _gold()
    (sent,) = _round(home, NEXT, broker, held)
    assert (sent.order_id, sent.filled, sent.reason) == ("20261130-inc_board g1-SGLN", 1, None)
    assert broker.holdings() == (("SGLN", 1),)


def test_a_bad_years_no_halves_the_size_and_the_shares_are_never_rounded_up(
    home: Path, store: Store
) -> None:
    """The final judge's own halving, read from what the board kept with the answer; the desk's
    whole shares at the halved room are at most half of those at the whole one."""
    _judge(home, store, "chance")
    whole = _card(home, store).parts[0][2]
    _judge(home, store, "chance", "years")
    assert judge_results.newest(home)["g1"]["verdict"] == "paper trial"
    fund, bar, half = _card(home, store).parts[0]
    assert fund.symbol == "GLD" and 0 < half == whole / 2 < 1
    for size, most in ((whole, whole), (half, whole / 2)):
        #: a passed card's own size, small enough to stand under the desk's own room for a line
        own = judge_ticket.Own(True, LAST, "next_open", ((fund, bar, size / 10),))
        (order,) = judge_ticket.card_buys("g1", own, home / ROOT, RATES["USD"])
        room = CAPITAL * most / 10
        assert order.quantity * bar.close * RATES["USD"] <= room
        assert (order.quantity + 2) * bar.close * RATES["USD"] > room - 200  #: nor needlessly under
    tiny = judge_ticket.Own(False, LAST, "next_open", ((fund, bar, Decimal("0.0001")),))
    with pytest.raises(Refused, match="one share costs more than the room"):
        judge_ticket.card_buys("g1", tiny, home, RATES["USD"])


def test_a_paper_trial_is_a_paper_ticket_alone_and_no_reader_of_a_pass_sees_it(
    home: Path, store: Store
) -> None:
    _judge(home, store, "chance", "years")
    (order,) = judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    assert (order.line.symbol, order.quantity) == ("GLD", 1)
    (kept,) = map(json.loads, (home / ROOT / judge_ticket.TICKETS).read_text("utf-8").splitlines())
    part = str(_card(home, store).parts[0][2])
    assert kept == {
        "order": order.order_id,
        "shares": 1,
        "tier": "paper trial",
        "label": "UNPROVEN",
        "fill": "next_open",
        "part": part,
    }
    assert judge_trial.passed(home) == () == judge_trial.seen_whole(home, ("g1",))
    assert judge_final.passed_strategies(home / judge_final.VERDICTS) == ()
    with pytest.raises(ValueError, match="g1"):
        promotion.graduates(f"{{graduate: g1; declared: {RAN}; kill: none}}", home)


def _reworded(_: Path) -> None:
    path = card_rows.CARDS / "g1.toml"
    path.write_text(path.read_text("utf-8") + "\n# a later word\n", "utf-8")


def _refrozen(home: Path) -> None:
    _reworded(home)
    _freeze()


def _unconfirmed(_: Path) -> None:
    text = card_freeze.FROZEN_ROWS.read_text("utf-8")
    card_freeze.FROZEN_ROWS.write_text(text.replace('g1 = "abc"', 'g1 = "abd"'), "utf-8")


def _uncounted(home: Path) -> None:
    judge_counted.keep(home, judge_counted.mark(), {}, ("a band missed",), NOW)


def _other_ladder(home: Path) -> None:
    for path in (home / judge_results.RESULTS, home / judge_bench.SEATS):
        path.write_text(path.read_text("utf-8").replace(judge_counted.mark(), "0" * 64), "utf-8")


def _unasked(home: Path) -> None:
    (home / judge_bench.SEATS).unlink()


def _unsized(home: Path) -> None:
    path = home / judge_bench.SEATS
    row = json.loads(path.read_text("utf-8").splitlines()[-1]) | {"size": None}
    path.write_text(json.dumps(row) + "\n", "utf-8")


def _year_refused(home: Path) -> None:
    answered(home, "g1", "refused by luck")


@pytest.mark.parametrize(
    ("change", "why"),
    [
        (_reworded, "NOT FROZEN, .*changed since it was frozen"),
        (_refrozen, "its row or the engine changed since the board judged it"),
        (_unconfirmed, "NOT CONFIRMED, its card is not the one the second reader read"),
        (_uncounted, "its newest answer from the board is no pass and no trial"),
        (_other_ladder, "its newest answer from the board is no pass and no trial"),
        (_unasked, "the board has not asked the bench door"),
        (_unsized, "its answer names no size"),
        (_year_refused, "its last year was opened and is not passed"),
    ],
)
def test_a_card_whose_standing_is_broken_after_its_answer_gets_no_ticket(
    home: Path, store: Store, change: Callable[[Path], None], why: str
) -> None:
    _judge(home, store)
    assert _card(home, store).parts
    change(home)
    _refused(home, store, why)


@pytest.mark.parametrize("no", ["crash", "costs"])
def test_a_card_that_did_not_pass_gets_no_ticket(home: Path, store: Store, no: str) -> None:
    _judge(home, store)
    said = _judge(home, store, no)
    assert f"refused by {no}" in said
    _refused(home, store, "its newest answer from the board is no pass and no trial")


def test_a_card_the_bench_door_keeps_off_gets_no_ticket_though_the_ladder_passed_it(
    home: Path, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(judge_bench, "MARKET_FLOOR", 1e9)
    assert "; paper bench: off, by market, UNPROVEN" in _told(home, store, ())
    _refused(home, store, "the paper bench keeps it off, by market")


def test_a_pass_is_on_paper_alone_until_its_last_year_is_passed_too(
    home: Path, store: Store
) -> None:
    _judge(home, store)
    assert judge_results.newest(home)["g1"]["verdict"] == Verdict.PASSED.value
    assert not _card(home, store).whole
    answered(home, "g1")
    assert _card(home, store).whole
    (order,) = judge_ticket.make("g1", store, home / ROOT, RATES["USD"], home, NOW)
    assert order.quantity > 1


def test_an_unknown_fund_or_fill_is_refused_by_name(home: Path, store: Store) -> None:
    """A fund the desk's list lacks, one no London fund stands for, and a fill that is none."""
    _judge(home, store)
    store_too = Store()
    for line in ("QQQ", "QQQ" + TAG):
        store_too.held[line] = store_too.held["GLD" + line.removeprefix("QQQ")]
    _write("g1", funds='"QQQ"')
    _judge(home, store_too)
    assert judge_handoff.made(home, store_too, NOW)["refused"] == [
        "g1: no London fund on file stands for QQQ"
    ]
    assert not (home / ROOT / judge_ticket.TICKETS).exists()
    _write("g1", funds='"NOFUND"')
    kept = home / judge_bench.SEATS
    row = json.loads(kept.read_text("utf-8").splitlines()[-1]) | {"row": card_freeze.mark("g1")}
    kept.write_text(json.dumps(row) + "\n", "utf-8")
    with pytest.raises(judge_ticket.Late, match="NOFUND is no fund of the desk's list"):
        _card(home, store)
    _write("g1", fill="when_it_suits")
    row["row"] = card_freeze.mark("g1")
    kept.write_text(json.dumps(row) + "\n", "utf-8")
    _refused(home, store, "fill 'when_it_suits'")


@pytest.mark.parametrize(
    ("fill", "why"),
    [
        ("same_close", "its card buys at the close it was decided on, which is gone"),
        ("next_close", "its card buys at the next close, and this round at the open"),
    ],
)
def test_a_fill_the_desks_round_cannot_make_is_told_and_nothing_is_bought(
    home: Path, store: Store, fill: str, why: str
) -> None:
    _write("g1", fill=fill)
    _judge(home, store)
    judge_handoff.hand(home, store, NOW)
    (one,) = tickets.handed(home / ROOT).tickets
    assert one.own is not None and one.own.fill == fill
    broker, held = _gold()
    (sent,) = _round(home, NEXT, broker, held)
    assert sent.filled == 0 and why in str(sent.reason)
    assert broker.submitted() == () and halt.morning(home / ROOT, NEXT)


def test_a_part_under_one_share_is_not_rounded_up_to_one(home: Path, store: Store) -> None:
    _judge(home, store)
    judge_handoff.hand(home, store, NOW)
    path = home / ROOT / tickets.TICKETS_ON
    words = json.loads(path.read_text("utf-8"))
    words["tickets"][0]["own"]["parts"]["SGLN"] = "0.0001"
    path.write_text(json.dumps(words), "utf-8")
    broker, held = _gold()
    (sent,) = _round(home, NEXT, broker, held)
    assert sent.filled == 0 and "0.0001 of the capital, is refused" in str(sent.reason)
    assert broker.submitted() == ()


@pytest.mark.parametrize(
    "own",
    [
        {"fill": "tomorrow", "parts": {"SGLN": "0.1"}},
        {"fill": "", "parts": {"SGLN": "0.1"}},
        {"fill": "next_open", "parts": {"SGLN": "0"}},
        {"fill": "next_open", "parts": {"SGLN": "NaN"}},
        {"fill": "next_open", "parts": {"SGLN": "half"}},
        {"fill": "next_open"},
        "mine",
    ],
)
def test_the_desk_refuses_the_file_whose_terms_it_does_not_know(
    home: Path, store: Store, own: object
) -> None:
    _judge(home, store)
    judge_handoff.hand(home, store, NOW)
    path = home / ROOT / tickets.TICKETS_ON
    words = json.loads(path.read_text("utf-8"))
    words["tickets"][0]["own"] = own
    path.write_text(json.dumps(words), "utf-8")
    with pytest.raises(ValueError, match="TICKETS.json"):
        tickets.handed(home / ROOT)


def test_a_card_whose_prices_are_late_is_neither_sold_nor_bought(home: Path, store: Store) -> None:
    """What it was last handed is kept with no size; once its rule wants nothing it is sold."""
    _judge(home, store)
    judge_handoff.hand(home, store, NOW)
    broker, held = _gold()
    assert [s.filled for s in _round(home, NEXT, broker, held)] == [1]
    late = Store()
    late.held["SPY"] = late.held["SPY"][:-1]
    assert judge_handoff.main(home, late, NOW) == 0
    (one,) = tickets.handed(home / ROOT).tickets
    assert one.symbols == ("SGLN",) and one.own == tickets.Own("", {})
    words = json.loads((home / ROOT / tickets.TICKETS_ON).read_text("utf-8"))
    assert "SPY's prices end on 2026-11-27" in words["refused"][0]
    assert _round(home, AFTER, broker, held) == ()
    assert broker.holdings() == (("SGLN", 1),)
    _judge(home, store, "crash")
    judge_handoff.hand(home, store, NOW)
    assert [s.filled for s in _round(home, THEN, broker, held)] == [1]
    assert broker.holdings() == ()


def test_a_card_refused_leaves_the_file_as_it_is_without_cards_and_a_halt_makes_no_ticket(
    home: Path, store: Store
) -> None:
    """With no passing card the desk is handed what it was handed before there were any."""
    bare = judge_handoff.made(home, store, NOW)
    assert bare == {"day": LAST.isoformat(), "no_buys": "", "tickets": []}
    _judge(home, store, "crash")
    assert judge_handoff.made(home, store, NOW) == bare
    _judge(home, store)
    halt.call(home / ROOT, NOW, "stopped")
    made = judge_handoff.made(home, store, NOW)
    assert "a halt is in force" in str(made["no_buys"])
    assert not (home / ROOT / judge_ticket.TICKETS).exists()


def test_the_fresh_door_serves_a_reference_line_as_traded_too(tmp_path: Path) -> None:
    """SPY asked plainly is its dividend twin; a row whose signals read prices as traded needs the
    other, up to the same finished session."""
    from desk import bars  # noqa: PLC0415 - this test alone writes a store

    spy = card_board._listed("SPY")
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for line, price in ((spy, 50), (replace(spy, symbol="SPY" + TAG), 100)):
            opened.days(line, [Bar(d, *(Decimal(price),) * 4, 1) for d in (LAST, NEXT)])
    door = judge_fresh.reader(tmp_path, NOW)
    assert [(b.day, b.close) for b in door.traded(spy)] == [(LAST, Decimal(50))]
    assert [(b.day, b.close) for b in door(spy)] == [(LAST, Decimal(100))]
