"""daily_local - A LOCAL FILE OF DAILY BARS AS A BACKFILL SOURCE (R-RUNNER-419, his ruling Sat 21
Nov). desk/ reads no price file itself (the standard library only, manifest.toml): a reader outside
it, such as lab/headstart_days.stooq_rows over stooq_store's parquet (its OK rows only), hands the
line's plain bars in, read once a line. Each answer is the asked day's bar, between the broker and
the archive in `backfill.ordered`; a file the reader cannot find, or whose unit no held day
proves, is refused by its name."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date

from desk import store
from desk.lines import Line
from desk.store import Bar, Refused

Reader = Callable[[Line], Sequence[Bar]]  #: a line's bars in its currency; NoFile, NoUnit if not


class NoFile(ValueError):
    """A reader's refusal: no local file holds the line, the file named."""


class NoUnit(ValueError):
    """A reader's refusal: no day held proves the unit of the file's prices (pence or pounds)."""


def ask(read: Reader) -> Callable[[Line, date], store.Answer]:
    """Backfill's ask of one line's day from the local file, each line read at most once."""
    held: dict[Line, Sequence[Bar] | Refused] = {}

    def answer(line: Line, day: date) -> store.Answer:
        if line not in held:
            try:
                held[line] = read(line)
            except (NoFile, NoUnit) as reason:
                held[line] = Refused(f"local file: {reason}")
        got = held[line]
        return got if isinstance(got, Refused) else [bar for bar in got if bar.day == day]

    return answer
