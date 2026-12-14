"""judge_kept - THE ONE STORE A PASS KEEPS ITS PIECES IN, EACH UNDER EVERYTHING THAT MADE IT.

A piece is named from every part that went into it (the rule, its settings, the prices' version,
the code's version, whatever the caller lists): change one part and the name is another, so only
that piece is made again. A piece is written aside and then linked in place, so one cut short is
never at its name; one that is there but damaged (cut, altered, copied under another name) is
named, taken away and made again, never trusted. It knows nothing of the ladder: the bytes and
the parts are the caller's."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Came(Enum):
    """How a piece reached the caller."""

    GIVEN = "given"  #: found whole under its name
    MADE = "made"  #: not there, made now
    REMADE = "remade"  #: there but damaged, taken away and made again


@dataclass(frozen=True)
class Piece:
    """What the store answers: the bytes, how they came, and the name they are kept under."""

    data: bytes
    came: Came
    name: str


def name_of(parts: Mapping[str, str]) -> str:
    """The name of a piece: a digest of every part, in key order, so any one part changed (or one
    added or left out) names another piece."""
    return hashlib.sha256(json.dumps(dict(parts), sort_keys=True).encode()).hexdigest()


def _sealed(name: str, data: bytes) -> bytes:
    """The file's bytes: the piece's name, the digest of its data, then the data."""
    return (name + hashlib.sha256(data).hexdigest()).encode() + data


def _opened(name: str, blob: bytes) -> bytes | None:
    """The data inside a file, or None when it is cut, altered or another piece's."""
    head, data = blob[:128].decode(errors="replace"), blob[128:]
    ok = head == name + hashlib.sha256(data).hexdigest()
    return data if ok else None


class Store:
    """A folder of pieces. Any number of stores on one folder see the same pieces."""

    def __init__(self, root: Path) -> None:
        """Keep pieces under `root`, made when it is not there."""
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def keep(self, parts: Mapping[str, str], make: Callable[[], bytes]) -> Piece:
        """The piece for these parts: given back when whole under its name, else made by `make`,
        written aside and linked in place. A damaged one is taken away first and says REMADE."""
        name = name_of(parts)
        path = self.root / f"{name}.piece"
        came = Came.MADE
        if path.exists():
            blob = path.read_bytes()  # bounded: one piece of a pass
            data = _opened(name, blob)
            if data is not None:
                return Piece(data, Came.GIVEN, name)
            path.unlink()
            came = Came.REMADE
        data = make()
        aside = self.root / f"{name}.{os.getpid()}.aside"
        aside.write_bytes(_sealed(name, data))
        try:
            os.link(aside, path)
        except FileExistsError:  # another process made the same piece first: same name, same bytes
            pass
        finally:
            aside.unlink()
        return Piece(data, came, name)
