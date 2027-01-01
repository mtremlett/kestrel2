"""The day's check, and no order without it: the desk's own resting stops told from anyone
else's orders, every difference from the desk's book named, each check kept on a dated
record, and an order refused unless today's newest check came back clean."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from test_paper import AAPL_STOP, ACCOUNTS, ENDS, FLAT, READY, STATUS, _but, _read
from test_paper import STOP as STOP_ROW
from test_reports import AAPL, IITU, LISTED, OURS

from desk import book, clearance, listing, paper
from desk.clearance import Check
from desk.orders import Refused
from desk.paper import Account, Holding

DOOR = paper.Door(paper.DESK)

TEN = Holding("DU0000001", "AAPL", "STK", "USD", Decimal(10))
QUIET, BARE = Account((), ()), Account((TEN,), ())
NOW = datetime(2026, 11, 16, 7, 5, tzinfo=UTC)
HEAD, AT = "at,result,found\n", NOW.isoformat()
HOLDS = "AAPL STK USD: the broker holds {}, the desk's book {}"
STOP = "AAPL: the desk's own stop resting at the broker is for {}, the desk's book {}"
ORDER = "AAPL: an order resting at the broker to {} 10 ({}, the broker's id {}, client {}), {}"
THEIRS = ORDER.format("SELL", "STP, PreSubmitted", "1234567", 31, "not the desk's own")
IDLE = "the desk's own, and no stop the broker is holding"
TWO = "10 in one of 2 entries"
WORKS = ORDER.format("BUY", "MKT, Submitted", 8, 222, IDLE)
BUYING = replace(OURS, broker_id="8", action="BUY", kind="MKT", state="Submitted")


def test_a_line_held_under_the_desks_own_stop_for_exactly_its_shares_is_no_difference() -> None:
    assert (
        clearance.differences(Account((TEN,), (OURS,)), LISTED, {"AAPL": 10}, (AAPL, IITU), DOOR)
        == ()
    )
    assert clearance.differences(QUIET, LISTED, {}, (AAPL, IITU), DOOR) == ()
    zoo = replace(OURS, client=str(paper.ZOO_CLIENT))  # the zoo's stop is the desk's own too
    held = {"AAPL": 10}
    assert clearance.differences(Account((TEN,), (zoo,)), LISTED, held, (AAPL, IITU), DOOR) == ()
    two = (
        replace(OURS, shares=Decimal(9), left=Decimal(9)),
        replace(zoo, broker_id="9", shares=Decimal(1), left=Decimal(1)),
    )
    assert clearance.differences(Account((TEN,), two), LISTED, held, (AAPL, IITU), DOOR) == ()
    twice = (zoo, replace(zoo, broker_id="9"))  # two stops of the zoo's one client stay a fault
    assert len(clearance.differences(Account((TEN,), twice), LISTED, held, (AAPL,), DOOR)) == 2
    with pytest.raises(ValueError, match="999"):  # the desk's own, on no line of the desk's
        clearance.differences(
            Account((), (replace(OURS, contract="999"),)), LISTED, {}, (AAPL,), DOOR
        )


def test_a_line_short_in_both_the_book_and_the_account_is_no_difference() -> None:
    """9 Dec, MSTR -1: shares compare signed, both sides; short in the book alone still differs."""
    short = replace(TEN, shares=Decimal(-1))
    lines = (AAPL, IITU)
    assert clearance.differences(Account((short,), ()), LISTED, {"AAPL": -1}, lines, DOOR) == ()
    owner = {"AAPL": book.Side.DESK}
    alone = clearance.differences(QUIET, LISTED, {"AAPL": -1}, lines, DOOR, owners=owner)
    assert alone and HOLDS.format(0, -1) in alone[0]


@pytest.mark.parametrize(
    ("orders", "held", "named"),
    [
        ((), 10, (STOP.format(0, 10),)),  # held, and under no stop
        ((replace(OURS, state="Submitted", left=Decimal(4)),), 10, (STOP.format(4, 10),)),
        # two stops are never the book's one line, though each is for the book's shares
        ((OURS, replace(OURS, broker_id="8")), 10, (STOP.format(TWO, 10), STOP.format(TWO, 10))),
        ((OURS,), 0, (HOLDS.format(10, 0), STOP.format(10, 0))),  # a stop for shares the book lacks
        # anyone else's stop protects nothing of the desk's, and is named as theirs
        ((AAPL_STOP,), 10, (STOP.format(0, 10), THEIRS)),
        ((OURS, AAPL_STOP), 10, (THEIRS,)),
        # the desk's own, but refused or still to fill: no protection, and named
        (
            (replace(OURS, state="Inactive", left=Decimal(0)),),
            10,
            (STOP.format(0, 10), ORDER.format("SELL", "STP, Inactive", "1234567", 222, IDLE)),
        ),
        ((AAPL_STOP, BUYING, OURS), 10, (WORKS, THEIRS)),
    ],
)
def test_every_stop_and_order_that_is_not_the_books_is_named_holdings_first(
    orders: tuple[paper.Resting, ...], held: int, named: tuple[str, ...]
) -> None:
    book_ = {"AAPL": held} if held else {}
    assert (
        clearance.differences(Account((TEN,), orders), LISTED, book_, (AAPL, IITU), DOOR) == named
    )


def _check(patch: pytest.MonkeyPatch, root: Path, at: datetime, account: Account) -> Check:
    """The day's check at a moment: the door lists the desk's lines, then gives the account,
    the newest thing read."""
    answers = iter((LISTED, account))
    patch.setattr(listing, "read", lambda lines, _door: next(answers) if lines else {})
    patch.setattr(paper, "read", lambda _door: next(answers))
    return clearance.check(root, at, DOOR)


def test_no_order_until_todays_newest_check_came_back_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    *hours, late = (NOW + timedelta(hours=n) for n in range(6))
    with pytest.raises(Refused, match="o-1: not sent, .*not been checked today"):
        clearance.require(tmp_path, NOW, "o-1")
    assert _check(monkeypatch, tmp_path, NOW, QUIET) == Check(NOW, ())
    clearance.require(tmp_path, NOW, "o-1")
    clearance.require(tmp_path, NOW.replace(hour=23, minute=59), "o-1")  # all of that day
    for other in (NOW + timedelta(days=1), NOW.replace(hour=0, minute=0) - timedelta(minutes=1)):
        with pytest.raises(Refused, match="not been checked today"):  # no other day's
            clearance.require(tmp_path, other, "o-1")
    # a later check that names anything takes the day's clearance away
    found = _check(monkeypatch, tmp_path, hours[1], BARE)
    assert found == Check(hours[1], (HOLDS.format(10, 0),))
    with pytest.raises(Refused, match="o-2: not sent, .*08:05 UTC.*the broker holds 10"):
        clearance.require(tmp_path, hours[2], "o-2")
    # and so does one whose reading stopped anywhere: it has not come back, and is no clean one
    monkeypatch.setattr(listing, "read", lambda _, _door: paper.only("U7654321"))
    with pytest.raises(paper.NotPaper):
        clearance.check(tmp_path, hours[2], DOOR)
    with pytest.raises(Refused, match="o-3: not sent, .*09:05 UTC.*not come back"):
        clearance.require(tmp_path, hours[3], "o-3")
    assert clearance.checks(tmp_path) == (Check(NOW, ()), found, Check(hours[2], None))
    with pytest.raises(ValueError, match="order made"):  # a clock gone back is no newer check
        _check(monkeypatch, tmp_path, hours[1], QUIET)
    _check(monkeypatch, tmp_path, hours[3], QUIET)
    clearance.require(tmp_path, hours[4], "o-3")
    # a check that ran beside this one and named something is never written over by it
    monkeypatch.setattr(listing, "read", lambda _, _door: LISTED)
    monkeypatch.setattr(
        paper, "read", lambda _door: _check(monkeypatch, tmp_path, late, BARE) and QUIET
    )
    with pytest.raises(ValueError, match="beside"):
        clearance.check(tmp_path, hours[4], DOOR)
    kept = clearance.checks(tmp_path)  # every check is kept, in the order made
    assert kept[3:] == (Check(hours[3], ()), Check(hours[4], None), Check(late, found.found))


def test_the_check_reads_the_desks_own_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = (",".join(book.COLUMNS), "X1,20261113-rsi2-AAPL,AAPL,10,171.5,2026-11-13")
    (tmp_path / book.LEDGER).write_text("\n".join(rows), encoding="utf-8")
    assert _check(monkeypatch, tmp_path, NOW, Account((TEN,), (OURS,))).found == ()
    later = NOW + timedelta(hours=1)
    gone = (HOLDS.format(0, 10) + "; desk 10, zoo 0, inc 0", STOP.format(0, 10))
    assert _check(monkeypatch, tmp_path, later, QUIET).found == gone


def test_a_line_held_short_reaches_the_account_check_signed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """10 Dec: the ledger one share short of a line is handed to the check, so the buy-back that
    would flatten it is not refused; short in the ledger alone is named."""
    rows = (",".join(book.COLUMNS), "X1,20261113-rsi2-AAPL,AAPL,-1,171.5,2026-11-13")
    (tmp_path / book.LEDGER).write_text("\n".join(rows), encoding="utf-8")
    short = Account((replace(TEN, shares=Decimal(-1)),), ())
    assert _check(monkeypatch, tmp_path, NOW, short).found == ()
    later = NOW + timedelta(hours=1)
    alone = _check(monkeypatch, tmp_path, later, QUIET).found or ()
    assert HOLDS.format(0, -1) in alone[0]


def test_a_holding_gap_names_each_sides_shares_beside_the_brokers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A gap is laid at the door of the line's one owner (book.owners): a sale under another
    side's id (go flat) is its holder's, and the line's next opening buy hands it on; a line
    no side holds keeps its words."""
    sides = (("rsi2", 30), ("zoo_rsi2", 3), ("goflat", -33), ("zoo_rsi2", 3))
    rows = [f"X{n},20261113-{rule}-AAPL,AAPL,{q},1,2026-11-13" for n, (rule, q) in enumerate(sides)]
    (tmp_path / book.LEDGER).write_text("\n".join((",".join(book.COLUMNS), *rows)), "utf-8")
    three = replace(OURS, shares=Decimal(3), left=Decimal(3))
    four = Account((replace(TEN, shares=Decimal(4)),), (three,))
    gap = HOLDS.format(4, 3) + "; desk 0, zoo 3, inc 0"
    assert _check(monkeypatch, tmp_path, NOW, four).found == (gap,)
    assert clearance.line_of(gap) == "AAPL"  # the gap still parks its line alone
    with (tmp_path / book.LEDGER).open("a", encoding="utf-8") as ledger:
        ledger.write("\nX9,20261113-zoo_rsi2-AAPL,AAPL,-3,1,2026-11-13")
    sold = replace(four, orders=())
    later = _check(monkeypatch, tmp_path, NOW + timedelta(hours=1), sold).found
    assert later == (HOLDS.format(4, 0),)


@pytest.mark.parametrize(
    "record",
    [
        "",
        "at,result\n",
        HEAD + "\n",
        HEAD + AT + "\n",
        HEAD + AT + ",quiet\n",
        HEAD + AT + ",clean,AAPL: something found\n",  # clean, yet it names something
        HEAD + AT + ",differs\n",  # differs, and names nothing
        HEAD + AT + ",begun,\n",
        HEAD + AT + ",clean\n" + AT + ",Clean\n",
        HEAD + AT + ",clean\n2026-11-16T07:04:00+00:00,clean\n",  # not in the order made
        HEAD + "2026-11-16T07:05:00,clean\n",  # a moment on no clock
        HEAD + "2026-11-16T08:05:00+01:00,clean\n",
        HEAD + "2026-11-16 07:05:00+00:00,clean\n",  # not as the desk writes a moment
    ],
)
def test_a_record_that_cannot_be_read_whole_is_an_error_never_a_clean_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, record: str
) -> None:
    (tmp_path / clearance.CHECKS).write_text(record, encoding="utf-8")
    with pytest.raises(ValueError, match="checks.csv"):
        clearance.require(tmp_path, NOW, "o-1")
    with pytest.raises(ValueError, match="checks.csv"):  # and no check is written over it
        _check(monkeypatch, tmp_path, NOW, QUIET)
    assert (tmp_path / clearance.CHECKS).read_text(encoding="utf-8") == record


def test_a_moment_not_in_utc_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for moment in (NOW.replace(tzinfo=None), NOW.astimezone(timezone(timedelta(hours=1)))):
        with pytest.raises(ValueError, match="UTC"):
            clearance.require(tmp_path, moment, "o-1")
        with pytest.raises(ValueError, match="UTC"):
            _check(monkeypatch, tmp_path, moment, QUIET)
    assert clearance.checks(tmp_path) == ()


def test_the_conformance_desks_share_is_set_apart_by_its_ledger_for_any_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk, theirs = tmp_path / "desk", tmp_path / clearance.BESIDE
    for folder in (desk, theirs):
        folder.mkdir()
    row = "C1,20261113-conf-AAPL,AAPL,25,171.5,2026-11-13"
    held = Account((replace(TEN, shares=Decimal(25)),), (replace(OURS, client="223", number="9"),))
    assert _check(monkeypatch, desk, NOW, held).found == (  # no ledger row: all of it differs
        HOLDS.format(25, 0),
        ORDER.format("SELL", "STP, PreSubmitted", "1234567", 223, "not the desk's own"),
    )
    (theirs / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + row, encoding="utf-8")
    later = NOW + timedelta(hours=1)
    assert _check(monkeypatch, desk, later, held).found == ()  # its 25 and its stop: clean
    thin = replace(held, holdings=(replace(TEN, shares=Decimal(20)),))  # unlike its ledger
    found = _check(monkeypatch, desk, later + timedelta(hours=1), thin).found
    assert found == (HOLDS.format(20, 25) + "; desk 0, zoo 0, inc 0, conformance 25",)
    big = replace(held.orders[0], shares=Decimal(26))  # a stop for more than its ledger holds
    assert (
        len(
            _check(
                monkeypatch, desk, later + timedelta(hours=2), Account(held.holdings, (big,))
            ).found
            or ()
        )
        == 1
    )


def test_a_line_the_conformance_door_will_sell_next_is_no_unstopped_difference_for_it_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its own held line with no stop at all is settling for the conformance door (the sale that
    clears it needs the check clean); the desk's door still names it, and a wrong stop is named."""
    row = "C1,20261113-rsi2-AAPL,AAPL,10,171.5,2026-11-13"
    (tmp_path / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + row, encoding="utf-8")
    bare = Account((TEN,), ())
    odd = Account((TEN,), (replace(OURS, shares=Decimal(4)),))
    answers = iter((LISTED, bare, LISTED, bare, LISTED, odd))
    monkeypatch.setattr(listing, "read", lambda lines, _door: next(answers) if lines else {})
    monkeypatch.setattr(paper, "read", lambda _door: next(answers))
    mine = paper.Door(int(clearance.CONFORMANCE[0]))
    assert clearance.check(tmp_path, NOW, mine).found == ()
    assert clearance.check(tmp_path, NOW + timedelta(hours=1), DOOR).found == (STOP.format(0, 10),)
    wrong = clearance.check(tmp_path, NOW + timedelta(hours=2), mine).found
    assert wrong and "SELL 4" in wrong[0]  # a stop that is not its own is still named


def test_a_conformance_line_whose_own_stop_covers_other_shares_is_settled_never_a_deadlock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """17 Dec, 49 runs refused: IITU held 1372 under the run's own stop for 1371, and the settling
    sale (which cancels that stop first, then sells every share) was refused by the check naming
    the very stop it clears. Through the conformance door its own line is settled whatever its own
    stop covers; the desk's door still names the stop."""
    row = "C1,20261113-conf3-AAPL,AAPL,10,171.5,2026-11-13"
    (tmp_path / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + row, encoding="utf-8")
    client = clearance.CONFORMANCE[0]
    nine = replace(OURS, client=client, shares=Decimal(9), left=Decimal(9))
    short = Account((TEN,), (nine,))
    answers = iter((LISTED, short, LISTED, short))
    monkeypatch.setattr(listing, "read", lambda lines, _door: next(answers) if lines else {})
    monkeypatch.setattr(paper, "read", lambda _door: next(answers))
    assert clearance.check(tmp_path, NOW, paper.Door(int(client))).found == ()
    desk = clearance.check(tmp_path, NOW + timedelta(hours=1), DOOR).found
    assert desk is not None and desk[0] == STOP.format(0, 10) and "SELL 9" in desk[1]


def test_the_us_conformance_runs_own_client_is_told_as_conformances_never_a_strangers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Client 232 is the US run's: its sell stop for no more than the ledger holds is told as
    conformance's, and a check through its door settles its held lines as 223's does."""
    desk, theirs = tmp_path / "desk", tmp_path / clearance.BESIDE
    for folder in (desk, theirs):
        folder.mkdir()
    row = "C1,20261113-conf-AAPL,AAPL,10,171.5,2026-11-13"
    (theirs / book.LEDGER).write_text(",".join(book.COLUMNS) + chr(10) + row, encoding="utf-8")
    stop = replace(OURS, client="232", number="9")
    held = Account((TEN,), (stop,))
    assert _check(monkeypatch, desk, NOW, held).found == ()
    big = Account((TEN,), (replace(stop, shares=Decimal(11)),))
    assert len(_check(monkeypatch, desk, NOW + timedelta(hours=1), big).found or ()) == 1
    (desk / book.LEDGER).write_text(",".join(book.COLUMNS) + chr(10) + row, encoding="utf-8")
    answers = iter((LISTED, Account((TEN,), ())))
    monkeypatch.setattr(listing, "read", lambda lines, _door: next(answers) if lines else {})
    monkeypatch.setattr(paper, "read", lambda _door: next(answers))
    assert clearance.check(desk, NOW + timedelta(hours=2), paper.Door(232)).found == ()


PENDING = replace(BUYING, state="PreSubmitted", shares=Decimal(1), left=Decimal(1))
BIGGER = replace(OURS, shares=Decimal(11), left=Decimal(11))


def test_the_desks_own_pending_order_is_no_difference_when_its_stop_is_sized_for_it() -> None:
    """7 Dec, VHYG: a desk-own market BUY 1 waiting for the open, its stop already for 25 against
    a book of 24, stopped the 07:15 preflight. The order and its stop are consistent: named
    nowhere. Without that stop the pending order is still named (it protects nothing)."""
    held = {"AAPL": 10}
    account = Account((TEN,), (BIGGER, PENDING))
    assert clearance.differences(account, LISTED, held, (AAPL, IITU), DOOR) == ()
    unsized = clearance.differences(Account((TEN,), (OURS, PENDING)), LISTED, held, (AAPL,), DOOR)
    assert len(unsized) == 1 and "no stop the broker is holding" in unsized[0]
    wrong = replace(BIGGER, shares=Decimal(12), left=Decimal(12))
    named = clearance.differences(Account((TEN,), (wrong, PENDING)), LISTED, held, (AAPL,), DOOR)
    assert [clearance.line_of(f) for f in named] == ["AAPL", "AAPL"]


def test_a_finding_names_its_line_and_one_of_anyone_elses_orders_names_none() -> None:
    """A line's findings park that line alone; a foreign order is the account's, so no line's."""
    held = {"AAPL": 10}
    stray = clearance.differences(Account((TEN,), (OURS, AAPL_STOP)), LISTED, held, (AAPL,), DOOR)
    assert stray == (THEIRS,) and clearance.line_of(THEIRS) is None
    assert clearance.line_of(STOP.format(0, 10)) == "AAPL"
    assert clearance.line_of(HOLDS.format(10, 0)) == "AAPL"


def test_a_line_the_check_names_is_refused_alone_and_the_account_wide_stop_every_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _check(
        monkeypatch, tmp_path, NOW, Account((TEN,), ())
    )  # the broker holds AAPL the book lacks: AAPL's
    with pytest.raises(Refused, match="AAPL-1: not sent, .*AAPL STK USD: the broker holds 10"):
        clearance.require(tmp_path, NOW, "AAPL-1", "AAPL")
    clearance.require(tmp_path, NOW, "IITU-1", "IITU")  # the other lines' orders go
    with pytest.raises(Refused, match="not sent"):  # an order that names no line stays whole
        clearance.require(tmp_path, NOW, "today's orders")
    later = NOW + timedelta(hours=1)
    _check(monkeypatch, tmp_path, later, Account((TEN,), (OURS, AAPL_STOP)))  # anyone else's
    with pytest.raises(Refused, match="IITU-2: not sent, .*not the desk's own"):
        clearance.require(tmp_path, later, "IITU-2", "IITU")


MID = datetime(2026, 12, 10, 15, 26, tzinfo=UTC)


def test_a_conformance_runs_resting_orders_mid_run_never_refuse_the_desks_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk, runs = tmp_path / "desk", tmp_path / clearance.BESIDE
    for folder in (desk, runs):
        folder.mkdir()
    tape = runs / "trades-london-20261210-1525.csv"
    tape.write_text("at,step,real,pretend,it said\n15:25,bought,x,y,z\n", encoding="utf-8")
    runs_orders = (replace(BUYING, client="223"), replace(OURS, client="223", number="9"))
    account = Account((), runs_orders)

    def check(at: datetime) -> tuple[str, ...]:
        answers = iter((LISTED, account))
        monkeypatch.setattr(listing, "read", lambda lines, _door: next(answers) if lines else {})
        monkeypatch.setattr(paper, "read", lambda _door: next(answers))
        return clearance.check(desk, at, DOOR).found or ()

    assert check(MID) == ()  # the run is going: its buy and its stop are its own
    stranger = replace(BUYING, client="31", number="3")
    account = Account((), (*runs_orders, stranger))
    assert len(check(MID + timedelta(minutes=1))) == 1  # a stranger's is still named
    account = Account((), runs_orders)
    (
        runs / "ended-london-20261210-1525.csv"
    ).touch()  # it has ended, however: they are named as before
    ended = check(MID + timedelta(minutes=2))
    assert len(ended) == 2 and all("client 223" in f for f in ended)
    (runs / "ended-london-20261210-1525.csv").unlink()  # no mark: only for its 30 minutes
    assert check(MID + timedelta(minutes=29)) == ()
    assert len(check(MID + timedelta(minutes=31))) == 2


def test_a_stop_for_the_day_only_is_named_and_protects_nothing() -> None:
    def found(lasts: str) -> tuple[str, ...]:
        held, stop = _but(FLAT, 14, "10"), _but(_but(STOP_ROW, 18, lasts), 24, "222")
        account, _ = _read(ACCOUNTS, READY, held, ENDS[0], stop, STATUS, ENDS[1])
        return clearance.differences(account, LISTED, {"AAPL": 10}, (AAPL, IITU), DOOR)

    assert found("GTC") == ()
    assert any("AAPL" in said and "STP DAY" in said for said in found("DAY"))


def test_a_stop_resting_at_another_level_than_the_desk_kept_is_named_with_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ten AAPL held under the desk's own stop for ten: kept at 171.5, resting at 17.15, the
    check names it with both prices; resting at 171.5, it finds nothing."""
    row = "C1,20261112-rsi2-AAPL,AAPL,10,171.5,2026-11-12"
    (tmp_path / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + row, encoding="utf-8")
    kept = f"{','.join(book.LEVELS)}\n{OURS.ref},171.5\n"
    (tmp_path / book.STOPS).write_text(kept, encoding="utf-8")
    wrong = Account((TEN,), (replace(OURS, level=Decimal("17.15")),))
    found = _check(monkeypatch, tmp_path, NOW, wrong).found or ()
    assert any("17.15" in f and "171.5" in f for f in found), f"the wrong level unnamed: {found}"
    right = Account((TEN,), (replace(OURS, level=Decimal("171.5")),))
    assert _check(monkeypatch, tmp_path, NOW.replace(hour=8), right).found == ()


def test_a_stop_stated_with_stray_digits_is_at_the_kept_price() -> None:
    """29 Dec, ISF: kept at 957.900 and stated at 957.9000000000001, the right stop was named."""

    def found(stated: str) -> tuple[str, ...]:
        stop = _but(_but(STOP_ROW, STOP_ROW.index("171.5"), stated), 24, "222")
        read, _ = _read(ACCOUNTS, READY, FLAT, ENDS[0], stop, STATUS, ENDS[1])
        kept = {OURS.ref: Decimal("171.5")}
        account = Account((TEN,), read.orders)
        return clearance.differences(account, LISTED, {"AAPL": 10}, (AAPL, IITU), DOOR, levels=kept)

    assert found("171.50000000000003") == ()
    assert found("171.49999999999997") == ()
    low = found("171.49")
    assert any("171.49" in said and "171.5" in said for said in low), "a step low went unnamed"
