"""french - KENNETH FRENCH'S DAILY PORTFOLIOS as reference series, never traded: a file of his
library (`yyyymmdd, percent, ...`, tables one after another) read for its FIRST table only, each
portfolio a growth line from 100, a flat bar a day. A portfolio's leading -99.99 marks give it no
bar; a mark after its line began, a day not after the one before, a hole over a week, a value
past two decimals (a fraction file, never his per cent) or a file not his is refused by date."""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from desk.bars import Source
from desk.lines import Line
from desk.store import Bar
from lab.universe_history import fill

LONGEST_STEP = timedelta(days=7)  #: the longest step between two of his days: a week of closed days
NO_RETURN = Decimal("-99.99")  #: his mark for a portfolio with no return that day


def _program(text: str) -> str:
    """The program that made the file, named in its first line: the sort its columns are of."""
    found = re.search(r"created by (\w+)", text)
    if found is None:
        raise ValueError("the file does not name the program that made it: not French's")
    return found.group(1)


def _table(text: str) -> tuple[list[str], list[list[str]]]:
    """The first table's column names and its rows, up to the first blank line after it."""
    rows = text.splitlines()
    head = next((i for i, row in enumerate(rows) if row.startswith(",")), None)
    if head is None:
        raise ValueError("the file holds no table of portfolios")
    names = [name.strip() for name in rows[head].split(",")[1:]]
    body: list[list[str]] = []
    for row in rows[head + 1 :]:
        if not row.strip():
            break
        body.append([cell.strip() for cell in row.split(",")])
    return names, body


def _percent(day: date, cell: str) -> Decimal:
    """A day's per cent as he writes it, two decimals; a fraction or an unreadable cell refused."""
    try:
        pct = Decimal(cell)
    except InvalidOperation:
        raise ValueError(f"{day} has an unreadable return {cell!r}") from None
    if not pct.is_finite() or -int(pct.as_tuple().exponent) > 2:
        raise ValueError(f"{day} has {cell}: past two decimals, a fraction file, not his per cent")
    return pct


def daily(text: str) -> dict[str, list[Bar]]:
    """Each portfolio of the first table as growth bars from 100, a day once, checked by date."""
    names, body = _table(text)
    series: dict[str, list[Bar]] = {name: [] for name in names}
    level = dict.fromkeys(names, Decimal(100))
    last: date | None = None
    for row in body:
        if len(row) != len(names) + 1 or len(row[0]) != 8 or not row[0].isdigit():
            raise ValueError(f"{row[0]!r} is not a yyyymmdd day with one return a portfolio")
        day = date(int(row[0][:4]), int(row[0][4:6]), int(row[0][6:]))
        if last is not None and not last < day <= last + LONGEST_STEP:
            raise ValueError(f"{day} is not after {last}, or over a week after it")
        last = day
        for name, cell in zip(names, row[1:], strict=True):
            pct = _percent(day, cell)
            if pct == NO_RETURN and not series[name]:
                continue
            if pct <= NO_RETURN:
                raise ValueError(f"{day} has {name} {pct}: a mark after its line began, or a loss")
            level[name] = (level[name] * (1 + pct / 100)).quantize(Decimal("0.0001"))
            series[name].append(Bar(day, level[name], level[name], level[name], level[name], 0))
    return series


def lines_of(text: str) -> list[Line]:
    """The file's portfolios as reference lines, in its column order, none a security."""
    program, (names, _) = _program(text), _table(text)
    return [
        Line(
            f"{program} {name}",
            "US",
            "USD",
            1,
            underlying=f"French's {program} {name}",
            source="French",
        )
        for name in names
    ]


def keep(path: Path, text: str) -> int:
    """The first table's growth bars kept through the one writer, each day once; how many new."""
    series = daily(text).values()  # in column order, as are the lines
    return sum(
        fill(path, line, Source.FRENCH, kept)
        for line, kept in zip(lines_of(text), series, strict=True)
    )
