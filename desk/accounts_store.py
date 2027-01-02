"""accounts_store - THE COMPANIES' FIGURES KEPT IN THE LONG PRICE DATABASE (RB-1087), checked on
entry and asked for again only when owed. A company is kept whole or not at all, in one write
taken through the store's own lock and named wait; its file refused by name is owed again at the
next run, and the command ends 1. No price table is touched and nothing kept is deleted. A company
that left the market may be missing: the regulator's list is of those still filing."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from desk import accounts, bars
from desk.accounts import Figure
from desk.bars_parts import named

#: The asker: companies in, each one's file as bytes and the faults of the asking, named.
Ask = Callable[[Sequence[int]], tuple[dict[int, bytes], tuple[str, ...]]]
ACCOUNT_TABLES = (
    "CREATE TABLE IF NOT EXISTS account (company INTEGER NOT NULL, entity TEXT NOT NULL,"
    " name TEXT NOT NULL, unit TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,"
    " filed TEXT NOT NULL, value TEXT NOT NULL,"
    " PRIMARY KEY (company, name, unit, start, end, filed))",
    "CREATE TABLE IF NOT EXISTS account_kept (company INTEGER NOT NULL, day TEXT NOT NULL,"
    " PRIMARY KEY (company, day))",
)
KEEP_FIGURE = "INSERT OR REPLACE INTO account VALUES (?, ?, ?, ?, ?, ?, ?, ?)"


def _opened(home: Path) -> sqlite3.Connection:
    """The long database, opened by the one opener, with the accounts' own two tables."""
    file = home / bars.HISTORY
    one = bars.opened(file)
    with named(file, bars.WAIT):
        for table in ACCOUNT_TABLES:
            one.execute(table)
    return one


def _keep(home: Path, company: int, figures: list[Figure], day: date) -> None:
    """One company's figures and the day it was kept, together in one write or not at all."""
    file = home / bars.HISTORY
    rows = [(f.company, f.entity, f.name, f.unit, f.start.isoformat(), f.end.isoformat(),
             f.filed.isoformat(), str(f.value)) for f in figures]  # fmt: skip
    with (
        closing(_opened(home)) as one,
        named(file, bars.WAIT),
        bars.holding(file, "accounts", lambda: one.execute("BEGIN IMMEDIATE")),
    ):
        try:
            one.executemany(KEEP_FIGURE, rows)
            one.execute(
                "INSERT OR IGNORE INTO account_kept VALUES (?, ?)", (company, day.isoformat())
            )
            one.execute("COMMIT")
        finally:
            if one.in_transaction:
                one.execute("ROLLBACK")


def known(home: Path, company: int, name: str, day: date) -> list[Figure]:
    """What was known of a company's name by a day, as the reader has it; none if none kept."""
    if not (home / bars.HISTORY).exists():
        return []
    with closing(bars.opened(home / bars.HISTORY, reader=True)) as one:
        if not one.execute("SELECT 1 FROM sqlite_master WHERE name = 'account'").fetchone():
            return []
        rows = one.execute("SELECT * FROM account WHERE company = ?", (company,)).fetchall()
    held = [
        Figure(c, e, n, u, date.fromisoformat(s), date.fromisoformat(t), date.fromisoformat(f),
               Decimal(v))
        for c, e, n, u, s, t, f, v in rows
    ]  # fmt: skip
    return accounts.known(held, name, day)


def _fresh(home: Path, companies: Sequence[int], day: date) -> set[int]:
    """The companies already kept on this day."""
    if not (home / bars.HISTORY).exists():
        return set()
    with closing(_opened(home)) as one:
        rows = one.execute("SELECT company FROM account_kept WHERE day = ?", (day.isoformat(),))
        return {company for (company,) in rows} & set(companies)


def main(home: Path, companies: Sequence[int], now: datetime, ask: Ask) -> int:
    """THE COMMAND: ask once a day for each company not yet kept that day, keep each whole, name
    each refused. Ends 1 when any is refused or missing, else 0."""
    day = now.date()
    owed = [c for c in companies if c not in _fresh(home, companies, day)]
    pages, faults = ask(owed) if owed else ({}, ())
    refused = [f"asking: {fault}" for fault in faults]
    kept = 0
    for company in owed:
        try:
            if company not in pages:
                raise ValueError("no file came back")
            figures = accounts.read_reported(pages[company])
            if any(f.company != company for f in figures):
                raise ValueError("the file is another company's")
            _keep(home, company, figures, day)
            kept += 1
        except (ValueError, KeyError, TypeError) as error:
            refused.append(f"company {company}: refused, owed again: {error}")
    sys.stdout.write(
        f"accounts: {len(companies) - len(owed)} fresh, {kept} kept, {len(owed) - kept} owed;"
        " companies that left the market may be missing\n"
    )
    sys.stderr.write("".join(f"accounts: {line}\n" for line in refused))
    return 1 if refused else 0
