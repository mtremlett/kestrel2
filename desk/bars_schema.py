"""bars_schema - what the fast store is made of, split from desk/bars.py: where a bar came from
(Source), the tables of its one SQLite file and the statements that write and find rows in them."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from sqlite3 import Connection


class Source(Enum):
    """Where a bar came from: a bar from anywhere else cannot be written."""

    ARCHIVE = "archive"  #: the free price archive; until 14 November 2026 the one source
    IBKR = "IBKR paper"  #: the live session's only source: the paper gateway's own bars
    BACKFILL = "archive, backfilled"  #: the archive's bars of a past day, only where none is held
    MATRICES = "old desk: Stooq matrices"  #: the old desk's stores (lab/headstart.py)
    DATABASE = "old desk: mark_the_trend.db"
    STOOQ_RAW = "old desk: raw Stooq downloads"
    IBKR_STORE = "old desk: ibkr_store"
    STOOQ_STORE = "old desk: stooq_store"
    TREND_STOOQ = "old desk: mark_the_trend Stooq downloads"
    MTT_DB = "old desk: mark_the_trend.db daily rows"  #: its daily bars alone
    STOOQ_DAILY = "old desk: stooq_store daily rows"  #: its daily bars alone
    MATRIX_DAILY = "old desk: Stooq matrices daily rows"  #: its 1d arrays alone
    IBKR_DAILY = "old desk: ibkr_store daily rows"  #: its daily bars alone, the broker's own
    TREND_DAILY = "old desk: mark_the_trend Stooq daily files"  #: its daily files alone
    STOOQ_HOURLY = "old desk: stooq_store hourly rows"  #: its hourly bars alone
    FED_NOON = (
        "Federal Reserve noon buying rate, DEXUSUK via FRED"  #: the pound before the archive's
    )
    SHILLER = (
        "Shiller's monthly table"  #: the S&P 500 total return from 1901, months as first-day bars
    )
    FRENCH = "Kenneth French's data library"  #: his free monthly tables, months as first-day bars
    BILLS = "US short-rate monthly table"  #: the cash rate from 1901, months as first-day bars
    MATRIX_INTRADAY = "old desk: Stooq matrices 15m, 30m, 1h rows"  #: its arrays of those spans
    ROLLUP_1M = "rollup:1m"  #: 2m and 10m bars built here from held one-minute bars
    ROLLUP_5M = "rollup:5m"  #: 15m and 30m bars built here from held five-minute bars
    ROLLUP_30M = "rollup:30m"  #: 1h and 4h bars built here from held 30-minute bars
    ROLLUP_1D = "rollup:1d"  #: weekly bars built here from held daily bars

    @property
    def fresh(self) -> bool:
        """It is still asked, and so may restate a bar; an old store only fills."""
        return self in (Source.ARCHIVE, Source.IBKR)


#: Each bar under its line, its span and its start: a daily bar's day as its ordinal, a
#: five-minute bar's start as seconds since EPOCH. `held` names every line and span ever
#: written, so that a line never written is not read as a line with no bars.
SCHEMA = (
    "CREATE TABLE IF NOT EXISTS bar (venue TEXT NOT NULL, symbol TEXT NOT NULL,"
    " span TEXT NOT NULL, at INTEGER NOT NULL, open TEXT NOT NULL, high TEXT NOT NULL,"
    " low TEXT NOT NULL, close TEXT NOT NULL, volume INTEGER NOT NULL,"
    " source TEXT NOT NULL, PRIMARY KEY (venue, symbol, span, at)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS held (venue TEXT NOT NULL, symbol TEXT NOT NULL,"
    " span TEXT NOT NULL, PRIMARY KEY (venue, symbol, span)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS correction (venue TEXT NOT NULL, symbol TEXT NOT NULL,"
    " span TEXT NOT NULL, at INTEGER NOT NULL, open TEXT NOT NULL, high TEXT NOT NULL,"
    " low TEXT NOT NULL, close TEXT NOT NULL, volume INTEGER NOT NULL, source TEXT NOT NULL,"
    " replaced_by TEXT NOT NULL)",
    # a line's broker-replaced days found by key, never a walk of every correction (O367)
    "CREATE INDEX IF NOT EXISTS correction_key ON correction (venue, symbol, span, at)",
    "CREATE TABLE IF NOT EXISTS withdrawn (venue TEXT NOT NULL, symbol TEXT NOT NULL, span TEXT"
    " NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (venue, symbol, span, at)) WITHOUT ROWID",
    # the short database's days a writer changed, each given a fresh random 64-bit stamp at its
    # every change, and the long one's stamp of each day as the roll last copied it; random,
    # never a counter: a counter restarts in a short database made again (or its marks made
    # again) and could meet the stamp its day was rolled at in the old one (O244's BLOCK)
    "CREATE TABLE IF NOT EXISTS changed (venue TEXT NOT NULL, symbol TEXT NOT NULL, span TEXT NOT"
    " NULL, day INTEGER NOT NULL, stamp INTEGER NOT NULL, PRIMARY KEY (venue, symbol, span, day))"
    " WITHOUT ROWID",
    "CREATE INDEX IF NOT EXISTS changed_day ON changed (day)",  # a round's week, never all marks
    "CREATE TABLE IF NOT EXISTS rolled (venue TEXT NOT NULL, symbol TEXT NOT NULL, span TEXT NOT"
    " NULL, day INTEGER NOT NULL, stamp INTEGER NOT NULL, PRIMARY KEY (venue, symbol, span, day))"
    " WITHOUT ROWID",
)
#: The columns of `bar` a store must already have: every one the desk writes but `source`, which
#: an old store gains (SOURCED, below).
BAR_COLUMNS = ("venue", "symbol", "span", "at", "open", "high", "low", "close", "volume")
#: A store made before sources were kept: every bar in it came from the archive.
SOURCED = f"ALTER TABLE bar ADD COLUMN source TEXT NOT NULL DEFAULT '{Source.ARCHIVE.value}'"
MADE = "SELECT 1 FROM sqlite_master WHERE name = 'held'"
HOLD = "INSERT OR IGNORE INTO held VALUES (?, ?, ?)"
MARKED = "SELECT 1 FROM sqlite_master WHERE name = 'changed'"
#: each day a short database made before its days were marked holds, marked once when it gains them
MARK_ALL = (
    "INSERT INTO changed SELECT venue, symbol, span, day, random() FROM"
    " (SELECT DISTINCT venue, symbol, span, at / 86400 AS day FROM bar)"
)
MARK = "REPLACE INTO changed VALUES (?, ?, ?, ?, random())"  #: a new stamp
HELD = "SELECT 1 FROM held WHERE venue = ? AND symbol = ? AND span = ?"
ADD = "INSERT INTO bar VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
FILL = ADD.replace("INSERT", "INSERT OR IGNORE")
#: the price feeds by rank, the broker first: a lower one only fills what the first has not
RANKED = (Source.IBKR, Source.ARCHIVE)
#: A fresh source's bar takes the place of the one held, never the archive's of the broker's.
PUT = ADD + (
    " ON CONFLICT (venue, symbol, span, at) DO UPDATE SET open = excluded.open,"
    " high = excluded.high, low = excluded.low, close = excluded.close,"
    " volume = excluded.volume, source = excluded.source"
    f" WHERE NOT (bar.source = '{RANKED[0].value}' AND excluded.source = '{RANKED[1].value}')"
)


def refuse_drift(one: Connection, file: Path, reader: bool) -> None:
    """A writer refuses a store whose bar table has drifted, naming the columns it lacks."""
    has = {column[1] for column in one.execute("PRAGMA table_info(bar)")}
    if not reader and (gone := [name for name in BAR_COLUMNS if name not in has]):
        raise ValueError(f"{file}: its bar table lacks {', '.join(gone)}")
