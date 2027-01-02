"""judge_handoff - THE TICKETS HANDED TO THE DESK, `python -m lab.judge_handoff` (RB-388): each
strategy that passed, is on paper trial (`judge_trial`) or is among the best five of the weather
(`judge_top`), with the lines of its own ticket (`judge_ticket.make`) at the last
finished session, written whole as the one file the desk reads (`desk.tickets`).

A strategy holds the United States fund the board judged; the desk buys that fund's London twin
(`card_barred.TWIN`), which a UK retail customer may hold, and refuses by name a twin it does
not trade. A strategy no longer named here has lost its standing, so the desk sells what it holds.
Prices a session behind, or a store that is locked (`judge_fresh.faults`), leave the file as it was:
the desk buys nothing on an old one. A strategy with no death lines has them written here, once,
after that night's file is kept (`_record`), and its ticket from the next session. So it runs when
the night's price refresh has ENDED, never at a time of the clock. Nothing here sends.

A faithful card's row is handed over by its own funds and prices (`judge_ticket.wanted`). One
refused is named and stops no other; one whose own prices are late keeps the lines it was last
handed, dated as they were, so nothing is sold for want of a price and nothing bought. So does one
whose paper account cannot be set beside its death lines; one past a line is stopped for good
(`death_watch.stopped`, RB-788).
A ticket's own buys are stopped by a fall line of their own, made at one share a line; where they
cannot be read nothing is bought for the strategy, and what it no longer wants is still sold.
Every night, refused or not, each of the desk's own five with no death lines or no predicted range
is named (RB-1277).
After the tickets, the different bets paper holds are counted (`real_bets.night`): told only.
Then, refused or not, the page of strategies is written (`strategy_page`, RB-1276)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from desk import tickets
from desk.book_parts import rate
from desk.command import ROOT
from desk.lines import Line
from desk.orders import Refused
from desk.store import Bar
from desk.strategy import STRATEGIES
from lab import (
    batch,
    card_barred,
    card_board,
    death_watch,
    history_bars,
    judge,
    judge_board,
    judge_book,
    judge_catalogue,
    judge_counted,
    judge_facts,
    judge_fresh,
    judge_job,
    judge_results,
    judge_ticket,
    judge_top,
    judge_trial,
    kill_board,
    real_bets,
    strategy_page,
)
from lab.judge_counted import MARK_SHOWN
from lab.judge_final import Verdict
from lab.judge_holdings import Holdings
from lab.judge_kept import Store
from lab.verdict_parts import _keep
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]


def _judged(data: Path, name: str, whole: Collection[str]) -> str:
    """What the strategy was judged in, said on its ticket. THE ONE PLACE a strategy's London pound
    figure is to be asked before its ticket goes (`judge_traded.bought`, #6508): not yet in force,
    so every ticket says the board judged it in dollars only, and whether its last year is seen; a
    soak test's says UNPROVEN."""
    seen = "" if name in whole else "; last year not seen"
    return tickets.DOLLARS + seen + judge_facts.SOAK_SAID * judge_facts.soak(name, data)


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

    sealed = judge_fresh.Until(
        door, getattr(door, "traded", door), lambda _: history_bars.SEALED_TO
    )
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
        ticket_closes=kill_board.one_share_closes(own.closes, np.array(book.held)),
    )


def _written(root: Path, name: str, door: Door, judged: date, day: date) -> str:
    """Write a strategy's four death lines from its own backtest, dated the last finished session,
    and say so; "" when it has some: lines once kept are never made again. Its predicted range goes
    beside them, or why there is none is said and the lines are kept. Or say why no lines could be
    made: one strategy's fault, its read and write too, ends only its own."""

    def write() -> str:
        if kill_board.kept(root, name) is not None:
            return ""
        backtest = _record(name, door, judged)
        file = kill_board.death_file(name, backtest, day)
        #: one that never fell at one share gets none here, and is asked for it again (`_tickets`)
        one = batch.attempt(partial(kill_board.written, backtest.ticket_closes, day))
        ticket = None if isinstance(one, Exception) else one
        span = batch.attempt(partial(kill_board.range_written, backtest.closes, day))
        predicted = None if isinstance(span, Exception) else span
        mine = batch.attempt(partial(kill_board.range_written, backtest.ticket_closes, day))
        lines = kill_board.Board(
            file.fall,
            file.cost,
            file.turnover,
            file.index,
            ticket,
            predicted,
            None if isinstance(mine, Exception) else mine,
        )
        replaced = kill_board.keep(root, name, lines)
        if replaced:
            return replaced
        told = (
            f"no predicted range could be made: {type(span).__name__}: {span}"
            if isinstance(span, Exception)
            else f"{span.sessions} sessions should make {span.low:+.1%} to {span.high:+.1%}"
        )
        return (
            f"its death lines were written tonight, dated {day}: a ticket from the next session; "
            + told
            + (f"; {_unranged(mine)}" if isinstance(mine, Exception) else "")
        )

    said = batch.attempt(write)
    if isinstance(said, Exception):
        return f"no death lines could be made for it: {type(said).__name__}: {said}"
    return said


def _unranged(why: Exception) -> str:
    """The words for a range of one-share tickets that could not be made."""
    return f"no one-share range could be made: {type(why).__name__}: {why}"


def _ticket(
    root: Path,
    name: str,
    door: Door,
    judged: date,
    day: date,
    unranged: dict[str, str],
) -> None:
    """The fall line and the range of a strategy's tickets where it has its four lines and lacks
    either, once, from one reading of its backtest. Raises why no fall line could be made; why no
    range is put into `unranged`, as it doubts no buy."""
    board = kill_board.kept(root, name)
    if board is None or (board.ticket is not None and board.ticket_range is not None):
        return
    record = batch.attempt(partial(_record, name, door, judged))
    if isinstance(record, Exception):
        if board.ticket_range is None:
            unranged[name] = _unranged(record)
        if board.ticket is None:
            raise record
        return
    closes, span = record.ticket_closes, None
    if board.ticket_range is None:
        made = batch.attempt(partial(kill_board.range_written, closes, day))
        if isinstance(made, Exception):
            unranged[name] = _unranged(made)
        else:
            span = made
    #: a fall line that cannot be made is raised only after the range is kept
    line = None if board.ticket else batch.attempt(partial(kill_board.written, closes, day))
    kill_board.keep_ticket(root, name, None if isinstance(line, Exception) else line, span)
    if isinstance(line, Exception):
        raise line


def _tickets(
    root: Path,
    names: Collection[str],
    door: Door,
    judged: date,
    day: date,
    unranged: dict[str, str],
) -> dict[str, str]:
    """Each strategy that bought on its ticket gets what its tickets lack (`_ticket`); or why no
    fall line could be made: one strategy's fault ends only its own."""
    buyers = death_watch.ticket_buyers(root, names)
    write = partial(_ticket, root, door=door, judged=judged, day=day, unranged=unranged)
    got = {name: batch.attempt(partial(write, name=name)) for name in buyers}
    return {n: f"{type(e).__name__}: {e}" for n, e in got.items() if isinstance(e, Exception)}


def _chosen(
    data: Path,
    name: str,
    door: Door,
    now: datetime,
    fx: Decimal | None,
    day: date,
    out: dict[str, str],
    unread: dict[str, str],
    doubted: Collection[str],
) -> tuple[list[str], dict[str, str]] | None:
    """The lines a strategy's ticket names and its late mark, or None for no ticket, the reason
    put into `out` or `unread`."""
    root = data / ROOT
    try:
        if name in unread:  #: nothing sold and nothing bought on a guess
            if (held := _last_handed(root, name)) is None:
                unread[name] += "; it had no ticket before, so none now"
                return None
            return list(held[1]), {"late": held[0].isoformat()}
        jumped, kept = judge_ticket.doubt(name, door)  #: its lines then for the sales alone
        held_back = bool(jumped) or name in doubted  #: then for the sales alone
        lines = [*_lines(data, name, door, now, None if held_back else fx), *kept]
        out |= {name: jumped} if jumped else {}
        return lines, {"late": day.isoformat()} if held_back else {}
    except (ValueError, Refused) as why:
        if name not in card_board.names():
            raise
        out[name] = str(why).removeprefix(f"{name}: no paper ticket, ")
        held = _last_handed(root, name) if isinstance(why, judge_ticket.Late) else None
        return None if held is None else (list(held[1]), {"late": held[0].isoformat()})


def made(
    data: Path,
    door: Door,
    now: datetime,
    doubts: dict[str, str] | None = None,
    unranged: dict[str, str] | None = None,
) -> tuple[dict[str, object], dict[str, str], dict[str, str]]:
    """The file's words: the last finished session, and a row for each strategy in standing at it,
    a pass first, then a trial, then the weather's best, each once and each its own ticket's lines
    (`judge_ticket.make`, sized at the dollar the desk last kept), a machinery test none. NOTHING
    DELAYS A SALE (RB-387): under a halt or a NO-GO, or on a fund whose jump waits to be checked, no
    ticket is made and the file says why, its lines there only so the desk sells what is left. With
    it, each strategy its death lines do not clear or have stopped, each card's row refused, and
    why, then each whose paper account could not be judged; into `doubts`, each whose tickets' buys
    could not; into `unranged`, each whose one-share range could not be made. ValueError, by
    name, on prices not fresh or not whole, or a store that is locked."""
    if found := judge_fresh.faults(door, now):
        raise ValueError("; ".join(found))
    root, sound = data / ROOT, judge_trial.sound(data)
    day = judge_ticket._last(door, judge_board.funds())[0].day
    #: first: a line kept with no size is worked out again, and keeps its day if the same
    sized = {n: _written(root, n, door, now.date(), day) for n in kill_board.unsized(root)}
    answered = judge_results.newest(data)
    unranged = {} if unranged is None else unranged
    unmade = _tickets(root, answered, door, now.date(), day, unranged)
    stops, unread, doubted = death_watch.stopped(root, answered, door, day)
    if doubts is not None:
        doubts |= {n: "; ".join(filter(None, (why, unmade.get(n)))) for n, why in doubted.items()}
    if not (ladder := judge_counted.standing(data)).proven:
        return _carried(root, day, ladder, stops), stops, unread
    tiers = (judge_trial.passed(data), judge_trial.on_trial(data), judge_top.on_trial(data, day))
    tier_of = dict[str, str]()
    for tier, names in zip(tickets.TIERS, tiers, strict=True):
        real = (n for n in names if not judge_catalogue.machinery_test(n))
        tier_of |= {name: tier for name in real if name not in tier_of}
    no_buys = next((why for name in tier_of if (why := judge_ticket._stopped(root, name))), "")
    out = {n: why for n in tier_of if (why := card_barred.barred(n) or _unkept(root, n, day))}
    out |= {n: sized[n] for n in out if n in sized and not card_barred.barred(n)}
    out |= stops
    tier_of = {n: t for n, t in tier_of.items() if n not in out}
    fx = rate(root, "USD", day) if tier_of and not no_buys else None
    rows, whole = [], judge_trial.seen_whole(data, judge_trial.last_years(data))
    for name, tier in tier_of.items():
        if (chosen := _chosen(data, name, door, now, fx, day, out, unread, doubted)) is None:
            continue
        lines, late = chosen
        row = {"strategy": name, "tier": tier, "symbols": lines, "answer": sound[name]}
        rows.append(row | {"judged": _judged(data, name, whole)} | late)
    return {"day": day.isoformat(), "no_buys": no_buys, "tickets": rows}, out, unread


def _carried(
    root: Path, day: date, ladder: judge_counted.Standing, stops: Collection[str]
) -> dict[str, object]:
    """The file under a ladder with no proven count (RB-1063): no strategy was judged, so each
    ticket of the file before is kept as it was, so nothing is sold on that account, but a card's
    row refused now or a stopped strategy's; nothing is bought, and why is said. ValueError, by
    name, on a file before that the desk refuses too, which is left as it was."""
    rows = []
    if tickets.handed(root).day is not None:
        file = root / tickets.TICKETS_ON
        kept = json.loads(file.read_text(encoding="utf-8"))  # bounded: a row a strategy
        rows = [
            row
            for row in kept["tickets"]
            if not card_barred.barred(row["strategy"]) and row["strategy"] not in stops
        ]
        for row in rows:  #: one handed over before the mark was said says it now
            if judge_facts.SOAK_SAID not in row["judged"]:
                row["judged"] += judge_facts.SOAK_SAID * judge_facts.soak(
                    row["strategy"], root.parent
                )
    why = f"no strategy was judged: the ladder {ladder.ladder[:MARK_SHOWN]} is {ladder.why}"
    return {"day": day.isoformat(), "no_buys": why, "tickets": rows}


def _lines(data: Path, name: str, door: Door, now: datetime, fx: Decimal | None) -> list[str]:
    """The London lines the strategy wants held: its made ticket's, or with no `fx`, as when nothing
    may be bought, only what it holds."""
    if fx is None:
        held = judge_ticket.wanted(name, door, data, now)
        return [card_barred.TWIN[fund.symbol] for fund, _, _ in held]
    made = judge_ticket.make(name, door, data / ROOT, fx, data, now)
    return [card_barred.TWIN[buy.line.symbol] for buy in made]


def _last_handed(root: Path, name: str) -> tuple[date, tuple[str, ...]] | None:
    """The lines the file there now names for a strategy and the close they were decided on; None
    when it names none, or cannot be read and so hands the desk nothing either."""
    try:
        given = tickets.handed(root)
    except ValueError:  # reason: a file the desk refuses too holds no line for anyone
        return None
    mine = (t for t in given.tickets if t.strategy == tickets.said(name))
    return next(((t.late or given.day, t.symbols) for t in mine if given.day), None)


def ask_again(data: Path, now: datetime, news: list[str] | None = None) -> list[str]:
    """Each strategy whose newest answer is a paper trial or a pass given by an older ladder, or of
    a card's row changed since (`judge_ticket.same_row`), is asked again, alone, through the
    board's one door and kept by its one writer (RB-787), on the store's prices with the last
    year sealed, as every judging run is (RB-999): the new answer alone decides its ticket. Every
    kind is asked (RB-853), a named strategy, a month-end form, a faithful card's row and a
    machinery test alike, never passed over in silence; those whose asking fails, or keeps no
    answer of this ladder (a card not yet held, a rule unfed), are named with the board's words,
    and stop no other. So is one whose answer has `judge_results.aged` (RB-1110), and
    each of those answered is told, into `news` or after the rest, as kept or lost."""
    now_ladder = judge_counted.standing(data)
    if not now_ladder.proven:
        return []
    ours = tuple(v.value for v in (Verdict.PAPER_TRIAL, Verdict.PASSED))

    def stale(name: str, row: Mapping[str, Any]) -> bool:
        changed = row.get("ladder") != now_ladder.ladder or not judge_ticket.same_row(name, row)
        return changed or judge_results.aged(str(row["judged"]), now.date())

    newest = judge_results.newest(data)
    old = [name for name, row in newest.items() if row["verdict"] in ours and stale(name, row)]
    aged = {
        name: str(newest[name]["judged"])[:10]
        for name in old
        if judge_results.aged(str(newest[name]["judged"]), now.date())
    }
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
    still = [n for n in said if stale(n, newest[n])]
    failed += [f"{name}: asked again, no new answer kept: {said[name]}" for name in still]
    told = [
        f"{name}: its answer of {day} was over three months old, asked again: standing "
        + ("kept" if newest[name]["verdict"] in ours else "lost")
        for name, day in aged.items()
        if name in said and name not in still
    ]
    if news is None:
        return failed + told
    news += told
    return failed


def hand(
    data: Path,
    door: Door,
    now: datetime,
    doubts: dict[str, str] | None = None,
    news: list[str] | None = None,
) -> list[str]:
    """Ask again the strategies of an older ladder or an aged answer
    (its news into `news`), then write the file into the desk's root, whole and swapped in, so the
    desk never reads half; then the death lines of each strategy that has none, which
    a halt does not stop and the file does not wait for. What could not be asked again
    is returned, and each strategy with no ticket, and why."""
    failed = ask_again(data, now, news)
    unranged = dict[str, str]()
    file, left_out, unread = made(data, door, now, doubts, unranged)
    _keep(data / ROOT / tickets.TICKETS_ON, json.dumps(file))
    root, day = data / ROOT, date.fromisoformat(str(file["day"]))
    for name, why in left_out.items():
        if not card_barred.barred(name):
            left_out[name] = _written(root, name, door, now.date(), day) or why
    failed += [f"{name}: {why}" for name, why in (*unread.items(), *unranged.items())]
    return failed + [f"{name}: no ticket, {why}" for name, why in left_out.items()]


def _lacking(root: Path) -> list[str]:
    """Each of the desk's own five daily strategies with no death lines kept, or no predicted range
    beside them, and which it lacks; or that it could not be told."""
    told = []
    for name in STRATEGIES:
        board = batch.attempt(partial(kill_board.kept, root, name))
        if isinstance(board, Exception):
            why = f"could not tell whether it has stop lines: {type(board).__name__}: {board}"
        elif board is None:
            why = "no stop lines kept and no predicted range"
        elif board.range is None:
            why = "no predicted range"
        else:
            continue
        told.append(f"{name}: {why}")
    return told


def _page(data: Path) -> None:
    """Writes the page of strategies; one that cannot be made is named with its cause and the day
    the page still there was made."""
    wrote = batch.attempt(partial(strategy_page.main, {"KESTREL2_DATA": str(data)}))
    if not isinstance(wrote, Exception):
        return
    kept = batch.attempt(partial((data / strategy_page.PAGE).read_text, encoding="utf-8"))
    if isinstance(kept, FileNotFoundError):
        there = "there is none"
    else:
        day = "" if isinstance(kept, Exception) else kept.partition("page made ")[2][:10]
        there = f"the one still there was made {day or 'on a day that could not be read'}"
    cause = f"{type(wrote).__name__}: {wrote}"
    sys.stdout.write(f"page of strategies not written: {cause}; {there}\n")


def main(data: Path, door: Door, now: datetime) -> int:
    """The night's hand-off, then the page of strategies, whatever became of the tickets."""
    try:
        return _night(data, door, now)
    finally:
        _page(data)


def _night(data: Path, door: Door, now: datetime) -> int:
    """Hand the tickets over and say what was handed; 1, the file left as it was, when it cannot."""
    doubts, news = dict[str, str](), list[str]()
    try:
        failed = hand(data, door, now, doubts, news)
    except (ValueError, Refused) as why:  #: the news is said once: the answers are kept
        said = (f"refused: no tickets handed over: {why}", *news, *_lacking(data / ROOT))
        sys.stdout.write("\n".join(said) + "\n")
        return 1
    given = tickets.handed(data / ROOT)
    told = [
        f"{t.strategy} ({t.tier}, {t.judged}): {', '.join(t.symbols) or 'nothing'}"
        for t in given.tickets
    ]
    head = f"TICKETS handed to the desk on the close of {given.day}: {len(told)} strategies"
    told += news + failed + [f"{name}: {why}" for name, why in doubts.items()]
    told += death_watch.unjudged(data / ROOT, judge_results.newest(data))
    told += _lacking(data / ROOT)
    bets = batch.attempt(partial(real_bets.night, data / ROOT, door, given.day or now.date()))
    if isinstance(bets, Exception):
        bets = [f"paper book: no count of bets: {type(bets).__name__}: {bets}"]
    told += bets
    told += [f"no buy of these goes: {given.no_buys}"] * bool(given.no_buys)
    sys.stdout.write("\n".join((head, *told)) + "\n")
    return 0


if __name__ == "__main__":
    home, at = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    raise SystemExit(main(home, judge_fresh.reader(home, at), at))
