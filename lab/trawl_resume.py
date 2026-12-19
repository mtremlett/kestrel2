"""trawl_resume - what a board step has judged, kept line by line, so a step stopped part-way
takes up at the line it reached.

Beside each line's journal: `<symbol>.judged`, the line's rows as they were judged, and
`<symbol>.judged-key`, written only once every row is in: the key they were judged under and
their length. A mark that is missing, cut short or under another key means judged afresh.
The key is the journal's bytes and whatever else the caller says the judgement read, the code's
version (`code`) among it."""

import hashlib
import pickle
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import fields, is_dataclass
from operator import attrgetter
from pathlib import Path
from typing import Any, BinaryIO

from lab import cell, trawl_board
from lab.plateau import Setting
from lab.rung import Verdict

JUDGED_BY = "lab.trawl"  #: the module whose reach is "the code" of a judgement
AS_LOADED = cell.code_version(module=JUDGED_BY)  #: as this process loaded it
Row = tuple[
    str,
    trawl_board.Winner | trawl_board.Refused,
    int,
    Mapping[str, Mapping[Setting, Verdict]],
]  #: a row on a line: its name, board entry, cells short and whole surfaces by stop


def code() -> str:
    """The code a judgement is made by, as loaded and as on disk; asked once a board step."""
    return f"{AS_LOADED} {cell.code_version(module=JUDGED_BY)}"


def key(journal: Path, *read: object) -> str:
    """One name for everything a line's judgement came from."""
    with journal.open("rb") as held:
        kept = hashlib.file_digest(held, "sha256").hexdigest()
    return hashlib.sha256(repr((kept, read)).encode()).hexdigest()


def _files(journal: Path) -> tuple[Path, Path]:
    return journal.with_suffix(".judged"), journal.with_suffix(".judged-key")


def rows(
    journal: Path, under: str, made: Callable[[], Iterable[Row]], keeps: Callable[[Row], bool]
) -> Iterator[Row]:
    """A line's rows: those kept under this key, else `made` anew and kept, one held at a time.
    A line with a row `keeps` refuses is never taken up."""
    held, mark = _files(journal)
    if mark.is_file() and mark.read_text() == f"{under} {held.stat().st_size}":  # bounded: a key
        with held.open("rb") as source:
            while source.tell() < held.stat().st_size:
                yield _OurRows(source).load()  # a row, as `_ByField` wrote it
        return
    mark.unlink(missing_ok=True)
    whole = True
    with held.open("wb") as out:
        for one in made():
            _ByField(out).dump(one)  # one dump a row: trades its settings share go once
            whole = whole and keeps(one)
            yield one
    if whole:
        mark.write_text(f"{under} {held.stat().st_size}")


OURS = ("lab", "desk", "decimal", "datetime", "builtins", __name__)  #: all a kept row holds


class _OurRows(pickle.Unpickler):
    """A reader that builds only what a kept row holds: a file naming anything else, or a
    builtin that runs code, is refused by name."""

    def find_class(self, module: str, name: str) -> Any:
        runs = module == "builtins" and name in {"eval", "exec", "getattr", "__import__", "open"}
        if runs or module.partition(".")[0] not in OURS:
            raise pickle.UnpicklingError(f"a kept row names {module}.{name}")
        return super().find_class(module, name)


class _ByField(pickle.Pickler):
    """A dataclass written from its fields: the usual way asks for its `__dict__`, which Python
    then builds and keeps on every object written, growing the step by each line it keeps."""

    def __init__(self, out: BinaryIO) -> None:
        super().__init__(out, pickle.HIGHEST_PROTOCOL)
        self._read: dict[type, tuple[tuple[str, ...], Callable[[object], Any]] | None] = {}

    def reducer_override(self, obj: object) -> Any:
        kind: type = type(obj)  # asked of every object written, so a type is looked into once
        try:
            held = self._read[kind]
        except KeyError:
            held = self._read[kind] = _reading(kind)
        if held is None:
            return NotImplemented
        return _made, (kind, held[0], held[1](obj))


def _reading(kind: type) -> tuple[tuple[str, ...], Callable[[object], Any]] | None:
    """A dataclass's field names and a reader of their values as a tuple; None for other types."""
    if not is_dataclass(kind):
        return None
    names = tuple(f.name for f in fields(kind))
    if len(names) > 1:
        return names, attrgetter(*names)
    return names, lambda one: tuple([getattr(one, name) for name in names])


def _made(kind: type, names: tuple[str, ...], values: tuple[object, ...]) -> object:
    """The dataclass `_ByField` wrote, its fields set as they were, nothing checked anew."""
    one: object = object.__new__(kind)
    for name, value in zip(names, values, strict=True):
        object.__setattr__(one, name, value)
    return one


def forget(journals: Iterable[Path]) -> None:
    """A finished board leaves nothing to take up."""
    for journal in journals:
        for path in _files(journal):
            path.unlink(missing_ok=True)
