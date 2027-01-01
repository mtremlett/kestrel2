"""free_asks - what a free service still owes. A notice of its limit in place of data (its own
words with HTTP 200, or status 429) is never an answer: nothing of it is kept, and the question
is noted by source, subject and day, never by its address, which holds the key."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable
from datetime import date
from urllib.error import HTTPError

OWED_TABLE = (
    "CREATE TABLE IF NOT EXISTS owed (source TEXT NOT NULL, subject TEXT NOT NULL,"
    " day TEXT NOT NULL, PRIMARY KEY (source, subject, day)) WITHOUT ROWID"
)
NOTICE_KEYS = frozenset({"Information", "Note"})  #: Alpha Vantage's answer in place of data


def _notice(body: bytes) -> bool:
    try:
        answer = json.loads(body)
    except ValueError:  # a CSV or a broken answer: the source's own reader judges it
        return False
    return isinstance(answer, dict) and bool(answer) and answer.keys() <= NOTICE_KEYS


def answers(
    asks: Iterable[tuple[str, str]], ask: Callable[[str], bytes]
) -> tuple[list[tuple[str, bytes]], list[str]]:
    """Each question asked: the answers that are data, and the subjects given a notice."""
    got, noticed = list[tuple[str, bytes]](), list[str]()
    for subject, address in asks:
        try:
            body = ask(address)
        except HTTPError as refusal:
            if refusal.code != 429:  # any other status is the caller's fault to tell
                raise
            noticed.append(subject)
            continue
        if _notice(body):
            noticed.append(subject)
        else:
            got.append((subject, body))
    return got, noticed


def owe(store: sqlite3.Connection, source: str, day: date, subjects: Iterable[str]) -> None:
    """Note each subject's question of a day as owed by the source."""
    rows = [(source, subject, str(day)) for subject in subjects]
    store.executemany("INSERT OR IGNORE INTO owed VALUES (?, ?, ?)", rows)


def settle(store: sqlite3.Connection, source: str, subject: str, day: str) -> None:
    """A question answered is owed no more; with no day, on none of its days."""
    store.execute(
        "DELETE FROM owed WHERE source = ? AND subject = ? AND ? IN ('', day)",
        (source, subject, day),
    )


def owed(store: sqlite3.Connection) -> list[tuple[date, str, set[str]]]:
    """What is owed, the oldest day first: the day, the source and its subjects."""
    held: dict[tuple[str, str], set[str]] = {}
    for source, subject, day in store.execute("SELECT source, subject, day FROM owed"):
        held.setdefault((day, source), set()).add(subject)
    return [(date.fromisoformat(day), source, held[day, source]) for day, source in sorted(held)]


def words(source: str, day: date, noticed: list[str], silent: set[str]) -> str:
    """What was not had, by the source's name: the notices, and the prices not yet told."""
    said = []
    if noticed:
        subjects = ", ".join(sorted(noticed))
        said.append(f"{source}: a notice of its limit, not data: {subjects} owed")
    if silent:
        said.append(f"{source}: no close of {day} yet for {', '.join(sorted(silent))}: ask again")
    return "; ".join(said)
