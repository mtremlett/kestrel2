"""The rehearsal tests' world at less cost: the archive and the Gateway as test_command plays
them, and the hot store of five-minute bars as test_running writes it, then held open.

Nothing the desk does is replaced here. The made-up archive is a pure answer to a line and a day,
so each is worked out once. A store someone holds open, as the running recorder holds the live
one, is not opened from cold and checkpointed away again at each of a day's thousands of reads.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from functools import cache
from pathlib import Path

import pytest
from test_command import _fetch, _world
from test_paper import Said
from test_running import fast_store as written

from desk import bars_read

archive_of = cache(_fetch)
_held: list[sqlite3.Connection] = []


def world(patch: pytest.MonkeyPatch) -> dict[bytes, Said]:
    """test_command's world, on the archive worked out once."""
    return _world(patch, archive_of)


def fast_store(hot: Path, price: int) -> None:
    """test_running's store, written and then held open until the test ends."""
    written(hot, price)
    for file in bars_read.files(hot).values():
        if file.is_file():
            _held.append(sqlite3.connect(file))
            _held[-1].execute("SELECT count(*) FROM sqlite_master").fetchone()


@pytest.fixture(autouse=True)
def let_go() -> Iterator[None]:
    """Close what the test held."""
    yield
    while _held:
        _held.pop().close()
