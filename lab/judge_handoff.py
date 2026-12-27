"""judge_handoff - THE TICKETS HANDED TO THE DESK, `python -m lab.judge_handoff` (RB-388): each
strategy that passed, is on paper trial (`judge_trial`) or is among the best five of the weather
(`judge_top`), with the lines of its own ticket (`judge_ticket.make`) at the last
finished session, written whole as the one file the desk reads (`desk.tickets`).

A strategy holds the United States fund the board judged; the desk buys that kind's London twin
(`universe_parts.BROAD`), which a UK retail customer may hold, and refuses by name a twin it does
not trade. A strategy no longer named here has lost its standing, so the desk sells what it holds.
Prices a session behind, or a store that is locked (`judge_fresh.faults`), leave the file as it was:
the desk buys nothing on an old one. A strategy with no death lines has them written here, once,
after that night's file is kept (`_record`), and its ticket from the next session. So it runs when
the night's price refresh has ENDED, never at a time of the clock. Nothing here sends."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Collection, Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np

from desk import tickets
from desk.book_parts import rate
from desk.command import ROOT
from desk.lines import Line
from desk.orders import Refused
from desk.store import Bar
from lab import (
    batch,
    card_board,
    history_bars,
    judge,
    judge_board,
    judge_book,
    judge_catalogue,
    judge_counted,
    judge_fresh,
    judge_job,
    judge_results,
    judge_ticket,
    judge_top,
    judge_trial,
    kill_board,
)
from lab.judge_final import Verdict
from lab.judge_holdings import Holdings
from lab.judge_kept import Store
from lab.universe_parts import BROAD
from lab.verdict_parts import _keep
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]
TWIN = dict(BROAD.values())  #: a kind's United States fund -> its London one


def _judged(name: str, whole: Collection[str]) -> str:
    """What the strategy was judged in, said on its ticket. THE ONE PLACE a strategy's London pound
    figure is to be asked before its ticket goes (`judge_traded.bought`, #6508): not yet in force,
    so every ticket says the board judged it in dollars only, and whether its last year is seen."""
    return tickets.DOLLARS + ("" if name in whole else "; last year not seen")


def _unkept(root: Path, name: str, day: date) -> str:
    """Why the strategy's own four death lines do not yet clear it for a ticket on `day`: none
    kept for it (another's do not count), or any of its lines written on or after the day."""
    board = kill_board.kept(root, name)
    if board is None:
        return "no death lines kept for it"
    lines = (board.fall, board.cost, board.turnover, board.index)
    if (last := max(line.written for line in lines)) >= day:
        return f"death lines written {last}, not before {day}"
    return ""


def _record(name: str, door: Door, judged: date) -> kill_board.Record:
    """The strategy's own backtest, as its death lines read it: prepared by the board's command and
    booked as the judge books it, on bars up to the sealed last year alone. A trade is one line
    bought or sold on one day, at the price it was done at. ValueError, in the board's words, when
    the board gives it no book."""
    got: list[Holdings] = []

    def take(names: tuple[str, ...], closes: Any, days: Any, *_: Any, **__: Any) -> tuple[str, ...]:
        got.append(Holdings(names[0], closes, days))
        return ()

    def sealed(line: Line) -> Sequence[Bar]:
        return [bar for bar in door(line) if bar.day <= history_bars.SEALED_TO]

    said = judge_board.command(sealed, judged, only=name, take=take)
    if not got:
        raise ValueError(" ".join(said))
    own, costs = got[0], judge_book.Costs()
    book, prices, fund = own.book(judge.CAPITAL, costs), own.closes, own.closes[:, 0]
    if own.how is not None and own.how.fills is not None:
        prices = np.where(own.how.fills > 0, own.how.fills, prices)
    moved = np.abs(np.diff(np.array(book.held), axis=0, prepend=0))
    traded = moved * prices
    pence = traded[traded > 0].tolist()
    return kill_board.Record(
        closes=book.equity,
        costs=kill_board.one_share_costs(prices[moved > 0].tolist(), costs),
        yearly_turnover=sum(pence) / float(np.mean(book.equity)) / (len(own.days) / YEAR),
        moves=book.returns[1:].tolist(),  #: the first day has no close before it
        index_moves=(fund[1:] / fund[:-1] - 1).tolist(),
    )


def _written(root: Path, name: str, door: Door, judged: date, day: date) -> str:
    """Write a strategy's four death lines from its own backtest, dated the last finished session,
    and say so; "" when it has some: lines once kept are never made again. Or say why none could be
    made: one strategy's fault, its read and write too, ends only its own."""

    def write() -> str:
        if kill_board.kept(root, name) is not None:
            return ""
        file = kill_board.death_file(name, _record(name, door, judged), day)
        lines = kill_board.Board(file.fall, file.cost, file.turnover, file.index)
        kill_board.keep(root, name, lines)
        return f"its death lines were written tonight, dated {day}: a ticket from the next session"

    said = batch.attempt(write)
    if isinstance(said, Exception):
        return f"no death lines could be made for it: {type(said).__name__}: {said}"
    return said


def _uncounted(data: Path) -> str:
    """Why no strategy can be judged tonight: the ladder as it is now has no count of its pass rates
    (RB-1063), so no answer of it is proven; "" when it is counted."""
    if (now_ladder := judge_counted.standing(data)).proven:
        return ""
    return f"the ladder as it is now is not counted, so no strategy was judged: {now_ladder.why}"


def made(data: Path, door: Door, now: datetime) -> tuple[dict[str, object], dict[str, str]]:
    """The file's words: the last finished session, and a row for each strategy in standing at it,
    a pass first, then a trial, then the weather's best, each once and each its own ticket's lines
    (`judge_ticket.make`, sized at the dollar the desk last kept). A HALT NEVER DELAYS A SALE
    (RB-387): under one, or a NO-GO, no ticket is made and the file says why, its lines there only
    so the desk sells what a strategy has left. A machinery test has none, nor has a faithful
    card's row, whose own funds no ticket reads yet: it stops no other strategy's.
    With no count for the ladder as it is now, nobody was judged: each ticket of the file before is
    kept unchanged, so the desk sells nothing on that account, and it buys nothing (RB-1063).
    With it, each strategy its death lines do not clear, and why.
    ValueError, by name, on prices not fresh or not whole, or a store that is locked."""
    if found := judge_fresh.faults(door, now):
        raise ValueError("; ".join(found))
    root, sound, funds = data / ROOT, judge_trial.sound(data), judge_board.funds()
    day = judge_ticket._last(door, funds)[0].day
    if uncounted := _uncounted(data):
        kept = [asdict(one) for one in tickets.handed(root).tickets]
        return {"day": day.isoformat(), "no_buys": uncounted, "tickets": kept}, {}
    tiers = (judge_trial.passed(data), judge_trial.on_trial(data), judge_top.on_trial(data, day))
    tier_of, cards = dict[str, str](), card_board.names()
    for tier, names in zip(tickets.TIERS, tiers, strict=True):
        real = (n for n in names if n not in cards and not judge_catalogue.machinery_test(n))
        tier_of |= {name: tier for name in real if name not in tier_of}
    no_buys = next((why for name in tier_of if (why := judge_ticket._stopped(root, name))), "")
    out = {n: why for n in tier_of if (why := _unkept(root, n, day))}
    tier_of = {n: t for n, t in tier_of.items() if n not in out}
    rows, whole = [], judge_trial.seen_whole(data, judge_trial.last_years(data))
    for name, tier in tier_of.items():
        if no_buys:
            held = zip(funds, judge_ticket._decided(name, door, funds, day), strict=True)
            wanted = [fund for fund, weight in held if weight > 0]
        else:
            fx = rate(root, "USD", day)
            wanted = [buy.line for buy in judge_ticket.make(name, door, root, fx, data, now)]
        lines = [TWIN[line.symbol] for line in wanted]
        row = {"strategy": name, "tier": tier, "symbols": lines, "answer": sound[name]}
        rows.append(row | {"judged": _judged(name, whole)})
    return {"day": day.isoformat(), "no_buys": no_buys, "tickets": rows}, out


def ask_again(data: Path, now: datetime) -> list[str]:
    """Each strategy whose newest answer is a paper trial or a pass given by an older ladder is
    asked again, alone, through the board's one door and kept by its one writer (RB-787), on the
    store's prices with the last year sealed, as every judging run is (RB-999): the new answer alone
    decides its ticket. Every kind is asked (RB-853), a named strategy, a month-end form, a faithful
    card's row and a machinery test alike, never passed over in silence; those whose asking fails,
    or keeps no answer of this ladder (a card not yet held, a rule unfed), are named with the
    board's words, and stop no other."""
    now_ladder = judge_counted.standing(data)
    if not now_ladder.proven:
        return []
    ours = tuple(v.value for v in (Verdict.PAPER_TRIAL, Verdict.PASSED))
    old = [
        name
        for name, row in judge_results.newest(data).items()
        if row["verdict"] in ours and row.get("ladder") != now_ladder.ladder
    ]
    bars = judge_job.Once(history_bars.reader(data, sealed=True))
    failed, said = [], dict[str, str]()
    for name in old:
        try:
            said[name] = "; ".join(
                judge_board.command(
                    bars, now.date(), store=Store(data / "judge_kept"), only=name, keep=data
                )
            )
        except (judge_board.Refused, ValueError) as why:
            failed.append(f"{name}: asked again and not answered: {why}")
    newest = judge_results.newest(data)
    stale = (n for n in said if newest[n].get("ladder") != now_ladder.ladder)
    return failed + [f"{name}: asked again, no new answer kept: {said[name]}" for name in stale]


def hand(data: Path, door: Door, now: datetime) -> list[str]:
    """Ask again the strategies of an older ladder, then write the file into the desk's root, whole
    and swapped in, so the desk never reads half; then the death lines of each strategy that has
    none, which a halt does not stop and the file does not wait for. What could not be asked again
    is returned, and each strategy with no ticket, and why."""
    failed = ask_again(data, now)
    file, left_out = made(data, door, now)
    _keep(data / ROOT / tickets.TICKETS_ON, json.dumps(file))
    root, day = data / ROOT, date.fromisoformat(str(file["day"]))
    for name, why in left_out.items():
        left_out[name] = _written(root, name, door, now.date(), day) or why
    if uncounted := _uncounted(data):
        failed.append(f"FAULT: every ticket kept as it was, {uncounted}")
    return failed + [f"{name}: no ticket, {why}" for name, why in left_out.items()]


def main(data: Path, door: Door, now: datetime) -> int:
    """Hand the tickets over and say what was handed; 1, the file left as it was, when it cannot."""
    try:
        failed = hand(data, door, now)
    except (ValueError, Refused) as why:
        sys.stdout.write(f"refused: no tickets handed over: {why}\n")
        return 1
    given = tickets.handed(data / ROOT)
    told = [
        f"{t.strategy} ({t.tier}, {t.judged}): {', '.join(t.symbols) or 'nothing'}"
        for t in given.tickets
    ]
    head = f"TICKETS handed to the desk on the close of {given.day}: {len(told)} strategies"
    told += failed
    told += [f"no buy of these goes: {given.no_buys}"] * bool(given.no_buys)
    sys.stdout.write("\n".join((head, *told)) + "\n")
    return 0


if __name__ == "__main__":
    home, at = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    raise SystemExit(main(home, judge_fresh.reader(home, at), at))
