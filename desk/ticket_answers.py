"""Why a paper ticket is not bought, one home: the file as read, and every reason."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from typing import Any

from desk import book, day_parts, venues
from desk.halt import Blocked, Blocker, note
from desk.lines import TRADED
from desk.orders import Settings, order_id_of, strategy_of
from desk.risk import fall_limit, loss_limit
from desk.strategy import Action, Decision

TICKETS_ON = "TICKETS.json"  #: in the desk's root beside INCUBATE; without it nothing is wanted
BOARD_KEPT = Path("judge", "rungs.jsonl")  #: the board's kept answers, beside the desk's root
FRONT = f"{book.INC}board "  #: the front of a judged strategy's name on every order of its own
TIERS = ("passed", "paper trial", "top five")
#: A WIRING TEST (O982): a ticket on a strategy's last kept answer, no proof of any strategy. Its
#: tier is none of TIERS, and its orders carry a name of their own, so no count reads them as its
WIRING_TEST, WIRING = "wiring test", "wiring "
JUDGED_AT = "US"  #: the board decides on its United States funds' closes
LAPSE = 5  #: sessions after which a file no one wrote again gives no strategy its standing
FILL_MOMENTS = ("next open", "close")  #: the moments a strategy buys at that the desk can meet


@dataclass(frozen=True)
class Ticket:
    """What one strategy holds at the close it was decided on, and the answer that allows it."""

    strategy: str  #: as an order's id carries it: no hyphen
    tier: str
    symbols: tuple[str, ...]
    answer: Mapping[str, Any]  #: the board's newest answer when the ticket was made
    judged: str  #: what the strategy's figures were judged in (DOLLARS)
    late: date | None = None  #: the older close its lines are of, prices late: held, none bought
    fills_at: str = FILL_MOMENTS[0]  #: when its strategy buys: "close" or "next open" (the default)


@dataclass(frozen=True)
class Handed:
    """The file as read: its close (None: no file), tickets and each strategy's newest answer."""

    day: date | None
    tickets: tuple[Ticket, ...]
    newest: Mapping[str, Mapping[str, Any]]
    no_buys: str = ""  #: why its lines were handed over for the sales alone; "" when tickets


NONE_HANDED = Handed(None, (), {})


def said(strategy: str) -> str:
    """A strategy's name as an order's id carries it, read back by its hyphens."""
    return strategy.replace("-", " ")


def is_wiring(order_id: str) -> bool:
    """Whether a wiring test's ticket made the order."""
    return strategy_of(order_id).startswith(FRONT + WIRING)


def _ticket(row: Mapping[str, object]) -> Ticket:
    """One strategy's row, refused unless each part of it is what a ticket needs."""
    name, tier, symbols, answer = (row[k] for k in ("strategy", "tier", "symbols", "answer"))
    if not isinstance(name, str) or not name.strip() or tier not in (*TIERS, WIRING_TEST):
        raise ValueError(f"{name!r} on {tier!r} is no ticket")
    if name.startswith(WIRING) is not (tier == WIRING_TEST):
        raise ValueError(f"{name!r} on {tier!r}: a wiring test says so in its name and its tier")
    if not isinstance(symbols, list) or not isinstance(answer, dict):
        raise TypeError(f"{name!r} names no list of lines or no answer")
    if any(not isinstance(s, str) or not s or "-" in s for s in symbols):
        raise ValueError(f"{name!r} names a line by {symbols}")
    if not isinstance(judged := row["judged"], str) or not judged:
        raise ValueError(f"{name!r} does not say what it was judged in")
    late = None if "late" not in row else date.fromisoformat(str(row["late"]))
    if (fills := row.get("fills_at", FILL_MOMENTS[0])) not in FILL_MOMENTS:
        raise ValueError(f"{name!r} fills at {fills!r}, which the desk cannot meet")
    return Ticket(
        said(name), str(tier), tuple(dict.fromkeys(symbols)), answer, judged, late, str(fills)
    )


def _newest(root: Path, names: set[str]) -> dict[str, Mapping[str, Any]]:
    """The last answer the board kept of each named strategy, a wiring test's its strategy's, read
    as this round begins."""
    path = root.parent / BOARD_KEPT
    with path.open(encoding="utf-8") if path.exists() else StringIO() as rows:
        kept = [(said(row["strategy"]), row) for row in map(json.loads, rows)]
    return {n: row for name, row in kept for n in (name, WIRING + name) if n in names}


def handed(root: Path) -> Handed:
    """The tickets file, whole or refused by name (ValueError); none there wants nothing held."""
    path = root / TICKETS_ON
    if not path.exists():
        return NONE_HANDED
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))  # bounded: a row a strategy with one
        made = tuple(_ticket(row) for row in kept["tickets"])
        names = Counter(t.strategy for t in made)
        if twice := [name for name, n in names.items() if n > 1]:
            raise ValueError(f"{twice} named twice")
        if not isinstance(no_buys := kept.get("no_buys", ""), str):
            raise TypeError(f"no buys, for {no_buys!r}")
        return Handed(date.fromisoformat(kept["day"]), made, _newest(root, set(names)), no_buys)
    except (KeyError, TypeError, ValueError) as wrong:
        raise ValueError(f"{path}: {wrong!r}") from wrong


def _closes(day: date) -> tuple[date, ...]:
    """The board's sessions before the day, over the last month."""
    return venues.sessions(JUDGED_AT, day - timedelta(days=30), day - timedelta(days=1))


def _unready(root: Path, day: date) -> str | None:
    """Why the pre-flight lets nothing be bought: today's newest is a NO-GO, or none answered."""
    from desk.command import PREFLIGHTS  # the one home of its name; command imports the day

    path = root / PREFLIGHTS
    rows = path.read_text(encoding="utf-8").splitlines() if path.exists() else []  # bounded: a day
    head = f"PREFLIGHT {day:%a %d %b}: "
    if not rows or not rows[-1].startswith(head):
        return "no pre-flight has answered today"
    return "the pre-flight is NO-GO" if rows[-1].removeprefix(head).startswith("NO-GO") else None


def _unpriced(root: Path, day: date) -> str | None:
    """Why the tickets' loss cannot be judged (RB-1005): the newest record kept before the day
    has neither its whole profit nor the tickets' side, whatever week it is in."""
    kept = [r for r in day_parts.records(root) if r.day < day]
    if kept and kept[-1].profit is None and kept[-1].inc is None:
        return f"the record of {kept[-1].day} has no profit for the tickets' side"
    return None


def stopped(root: Path, given: Handed, day: date, room: Settings) -> tuple[str, Blocker] | None:
    """Why no ticket is bought at all this round, beside what the send path itself refuses."""
    if given.day != (last := _closes(day)[-1]):
        words = f"its ticket was decided on the close of {given.day}, the last is {last}"
        return words, Blocker.UNREAD
    if given.no_buys:
        return f"no ticket was made for it, {given.no_buys}", Blocker.GATE
    stands = day_parts.standing(root, day)  #: the desk's own loss stops these as it stops its buys
    why = _unready(root, day) or _unpriced(root, day)
    why = why or loss_limit(stands, room.capital, room.day_loss, room.week_loss)
    why = why or fall_limit(stands, room.capital, room.peak_fall)
    return (why, Blocker.GATE) if why else None


def unlike(root: Path, given: Handed, one: Ticket, day: date) -> tuple[str, Blocker] | None:
    """Why one ticket buys nothing, or None; each line of it never traded is told here too."""
    for symbol in one.symbols:
        if symbol not in {line.symbol for line in TRADED}:
            name = order_id_of(Decision(FRONT + one.strategy, symbol, day, Action.BUY))
            words = f"{name}: not sent, {symbol} is not a line the desk trades"
            note(root, day, [Blocked(name, Blocker.GATE, 0, words)])
    if one.late is not None:
        return f"its own prices were late, its lines are those of {one.late}", Blocker.UNREAD
    new = given.newest.get(one.strategy, {})  #: judged again alike: no day or figure counts
    was, now = ({k: v[0] for k, v in a.get("rungs", {}).items()} for a in (one.answer, new))
    if (
        new
        and was == now
        and all(new.get(k) == one.answer.get(k) for k in ("verdict", "ladder", "row"))
    ):
        return None
    return "its newest answer is not the one its ticket was made on", Blocker.GATE
