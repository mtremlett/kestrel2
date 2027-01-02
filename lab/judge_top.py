"""judge_top - THE BEST FIVE OF EACH KIND OF WEATHER, `python -m lab.judge_top` (RB-384, his 21 Dec
words in docs/DECISIONS.md): who is in, who entered or left since the last run, each one's rungs and
figures, and its paper result so far.

The weather is one of the four kinds of `lab.weather.four_kinds` (US shares: high swing, else
choppy, else up or down; a day under the label known at the close before it). The weather now,
which says whose turn, is read at the last finished session (`judge_fresh`), and while it is
warming it is nobody's; every figure stays on the board's own frozen prices. A strategy is ranked
in a weather by its own luck figure there: its own daily book over that weather's days alone. Luck
under its mark keeps nobody out, a figure at or under nothing does. `NEVER_WAIVED`: survival,
crash and costs, and the market rung, for a strategy that only rides the market clears the other
three (measured, DECISIONS); nor an UNPROVEN answer, one of another ladder, or one with a rung
unanswered. Fewer than five eligible are fewer than five. Each run adds one row to `TOP_KEPT` with
every strategy's figures or the reason it is out, and no row is ever changed. The note ends with the
rule sheets (`lab.rule_sheet`). A run that gets that far swaps in `CHOICE_KEPT`, the choice by
weather for the desk to read (RB-1118); nothing reads it yet. Nothing here sends."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

from desk import book
from desk.command import ROOT
from desk.lines import TAG, TRADED, Line
from desk.store import Bar
from lab import (
    card_board,
    death_watch,
    find_row,
    history_bars,
    judge_board,
    judge_counted,
    judge_final,
    judge_fresh,
    judge_luck,
    judge_results,
    judge_strategies,
    judge_trial,
    rule_sheet,
    verdict_parts,
    weather,
)
from lab.judge_holdings import AT_MONTH_ENDS_TAIL, Holdings

TOP_KEPT = Path("judge", "top_five.jsonl")  #: a row a run, under KESTREL2_DATA
CHOICE_KEPT = "weather_choice.json"  #: the newest run's choice, in the desk's folder
PLACES, NEAREST = 5, 10  #: the places a weather has; the strategies told as nearest to one
WEATHERS = (weather.UP, weather.DOWN, weather.CHOPPY, weather.HIGH_SWING)
NEVER_WAIVED = (
    "survival",
    "crash",
    "costs",
    "market",
)  #: a refusal by one of these is never waived
Door = Callable[[Line], Sequence[Bar]]
Figures = Mapping[str, float]  #: a weather -> the strategy's own luck figure in it


def why_out(row: Mapping[str, Any]) -> str:
    """Why an answer of the ladder as it is now may not be ranked; "" when it may."""
    rungs = row["rungs"]
    if row["verdict"] == judge_final.Verdict.UNPROVEN.value:
        return "UNPROVEN"
    if unsaid := sorted(set(judge_counted.landed()) - set(rungs)):
        return f"no full answer: {', '.join(unsaid)}"
    refused = [name for name in NEVER_WAIVED if not rungs[name][0]]
    return f"refused by {', '.join(refused)}" if refused else ""


def best(ranked: Mapping[str, Figures]) -> dict[str, list[str]]:
    """Each weather's best by its own figure there, above nothing, never more than `PLACES`."""
    out = {}
    for name in WEATHERS:
        here = sorted((-f[name], who) for who, f in ranked.items() if f.get(name, 0.0) > 0)
        out[name] = [who for _, who in here[:PLACES]]
    return out


def _funds(door: Door) -> tuple[list[Line], list[list[Bar]]]:
    """The board's funds with their dividends in, from the last one's first day, whole."""
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in judge_board.funds()]
    read = [list(door(line)) for line in lines]
    start = max(bars[0].day for bars in read)
    whole = [[b for b in bars if b.day >= start] for bars in read]
    if any([b.day for b in bars] != [b.day for b in whole[0]] for bars in whole):
        raise ValueError("no ranking: a fund lacks a session another has")
    return lines, whole


def in_weather(h: Holdings, labels: Sequence[str | None]) -> dict[str, float]:
    """The strategy's own luck figure over each weather's days; one with none has none."""
    own, _ = h.own_book()
    held, out = np.array(own.held), {}
    changed = np.append(held[:1].any(), (held[1:] != held[:-1]).any(axis=1))
    for name in WEATHERS:
        on = np.array([label == name for label in labels])
        part = replace(own, returns=own.returns[on])
        got = judge_luck.read(part, 0.0, int(changed[on].sum()), judge_trial.OWN_MARK)
        if isinstance(got, judge_luck.Read):
            out[name] = round(got.figure, 6)
    return out


def ranked(
    names: Iterable[str], door: Door, labels_of: Callable[[Sequence[Bar]], Mapping[date, str]]
) -> tuple[date, str, dict[str, dict[str, float]]]:
    """The last session, its weather, and each named strategy's figure in each weather."""
    lines, whole = _funds(door)
    days = tuple(b.day for b in whole[0])
    said = labels_of(whole[0])
    before = [None, *(said[day] for day in days[:-1])]  #: known at the close before the day
    closes = judge_board._whole({ln.symbol: b for ln, b in zip(lines, whole, strict=True)}, lines)
    out = {}
    for name in names:
        if name not in judge_strategies.THE_FOUR:
            made, how, _ = judge_board.decide(name, whole, closes, days)
            judge_strategies.register(name, closes, made, how=how)
        out[name] = in_weather(Holdings(name, closes, days), before)
    return days[-1], said[days[-1]], out


def rank(data: Path, door: Door, at: datetime, fresh: Door | None = None) -> dict[str, Any]:
    """One run: the answers kept in `data` ranked on `door`'s prices, and the run's one row added;
    the row. Its day and the weather now are the last of `fresh`, when given."""
    sound = judge_trial.sound(data)
    out = {name: why_out(row) for name, row in sound.items()}
    stale = "no full answer of the ladder as it is now, counted"
    out |= {name: stale for name in judge_results.newest(data) if name not in sound}
    form = "a month-end form is ranked only as its daily strategy"
    out |= {name: form for name in out if name.endswith(AT_MONTH_ENDS_TAIL)}
    own = "a card's row or a find trades its own funds and is not ranked among the ten kinds yet"
    out |= {name: own for name in out if name in card_board.names() or find_row.is_find(name)}
    day, now, figures = ranked([n for n, why in out.items() if not why], door, weather.four_kinds)
    if fresh:
        shares = judge_board.funds()[0]
        said = weather.four_kinds(fresh(replace(shares, symbol=shares.symbol + TAG)))
        day = max(said)
        now = said[day]
    row = {
        "at": at.isoformat(),
        "day": day.isoformat(),
        "weather": now,
        "ladder": judge_counted.mark(),
        "in": best(figures),
        "figures": figures,
        "out": {name: why for name, why in sorted(out.items()) if why},
    }
    path = data / TOP_KEPT
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as kept:
        kept.write(json.dumps(row) + "\n")
    return row


def on_trial(data: Path, day: date) -> tuple[str, ...]:
    """Who the newest run put in for the weather at `day`'s close: none unless that run read `day`,
    and none whose newest answer may no longer be ranked."""
    last = (judge_final._rows(data / TOP_KEPT) or [{}])[-1]
    if last.get("day") != day.isoformat():
        return ()
    row: Any = last
    sound = judge_trial.sound(data)
    places = row["in"].get(row["weather"], [])
    return tuple(name for name in places if name in sound and not why_out(sound[name]))


def paper(root: Path, name: str) -> str:
    """The strategy's paper result so far on the desk's own ledger, after every cost."""
    if not death_watch.filled(root, name):
        return "paper result: no fill yet"
    trips = [t for t in book.round_trips(root, TRADED) if death_watch.own(t.buy.order_id, name)]
    made = sum((t.profit for t in trips), Decimal(0))
    return f"paper result: {made:+.2f} pounds after costs on {len(trips)} closed trades"


def _near(row: Mapping[str, Any]) -> tuple[int, float]:
    """Nearest first: the fewest hard stops refusing, then the highest luck figure."""
    figure = row["rungs"].get(judge_final.LUCK, [False, None])[1]
    refused = sum(not row["rungs"].get(name, [False])[0] for name in NEVER_WAIVED)
    return refused, -(figure if figure is not None else float("-inf"))


def _nearest(rows: Mapping[str, Mapping[str, Any]], out: Mapping[str, str]) -> list[str]:
    """The ten nearest of those out, each with its luck figure and why it is out."""
    told = []
    for name in sorted((n for n in rows if n in out), key=lambda n: _near(rows[n]))[:NEAREST]:
        rungs = rows[name]["rungs"]
        figure = rungs.get(judge_final.LUCK, [False, None])[1]
        stops = [s for s in NEVER_WAIVED if not rungs.get(s, [False])[0]]
        luck = "none" if figure is None else f"{figure:.2f}"
        told.append(
            f"  {name}: luck {luck}; stopped by {', '.join(stops) or 'no rung'}; {out[name]}"
        )
    return told


def short(places: Mapping[str, Sequence[str]]) -> str:
    """How many kinds of weather hold fewer than `PLACES`, and what each of them still needs."""
    needs = [f"{n} needs {PLACES - len(places[n])}" for n in WEATHERS if len(places[n]) < PLACES]
    said = f"{len(needs)} of {len(WEATHERS)} kinds of weather short of five"
    return f"{said}: {', '.join(needs)}" if needs else said


def told(
    row: Mapping[str, Any], last: Mapping[str, Any], data: Path, root: Path
) -> tuple[str, ...]:
    """The nightly note: each weather's five, who came and went, then the nearest to a place."""
    rows, said = judge_results.newest(data), []
    ladder = judge_counted.standing(data)
    for name in WEATHERS:
        now, was = row["in"][name], last.get("in", {}).get(name, [])
        here = "the weather now" if name == row["weather"] else "not the weather now"
        said.append(f"{name.upper()} ({here}): {len(now)} of {PLACES} places taken")
        for who in now:
            figure = row["figures"][who][name]
            said.append(f"  {who}: own luck in {name} {figure:.2f}; {paper(root, who)}")
            said.append(f"    {judge_results.line(rows[who], ladder)}")
        said.append(f"  entered: {', '.join(n for n in now if n not in was) or 'none'}")
        said.append(f"  left: {', '.join(n for n in was if n not in now) or 'none'}")
    head = f"BEST FIVE A WEATHER: {short(row['in'])}; prices to {row['day']}"
    head += ", one share a line, paper only"
    head += ladder.words()
    return head, *said, "NEAREST TO A PLACE:", *_nearest(rows, row["out"])


def _hand_desk(data: Path, row: Mapping[str, Any]) -> None:
    """THE ONE WRITER of the desk's file of the choice: whole, then swapped in. `proved` is the
    ladder's whole standing, counted and attacked."""
    said = {key: row[key] for key in ("day", "weather")}
    said["best"] = row["in"]
    said["needs"] = {name: PLACES - len(row["in"][name]) for name in WEATHERS}
    said["proved"] = judge_counted.standing(data).validated
    path = data / ROOT / CHOICE_KEPT
    path.parent.mkdir(parents=True, exist_ok=True)
    verdict_parts._keep(path, json.dumps(said))


def main(data: Path, door: Door, at: datetime, fresh: Door | None = None) -> int:
    """Rank, keep the run and print the note, each paper trial beside its death lines."""
    last = (judge_final._rows(data / TOP_KEPT) or [{}])[-1]
    row = rank(data, door, at, fresh)
    note = told(row, last, data, data / ROOT)
    answered = judge_results.newest(data)
    watched = death_watch.told(data / ROOT, answered, fresh or door)
    sheets = rule_sheet.told(card_board.names() & set(answered))
    sys.stdout.write("\n".join((*note, *watched, *sheets)) + "\n")
    _hand_desk(data, row)
    return 0


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    at = datetime.now(UTC)
    raise SystemExit(main(home, history_bars.reader(home), at, judge_fresh.reader(home, at)))
