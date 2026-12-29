"""card_freeze - A BATCH OF CARD ROWS FIXED BEFORE ANY RESULT IS SEEN.

`lab/cards_frozen.toml` holds a mark for each row of the batch: a digest of the row's file, of
the engine that reads it and the road to the board with it, and of the blocks the row names and
what they read, never a block it does not name, so a new block leaves every mark alone: of the
list of blocks, `lab/blocks.py`, only the lines those blocks are made of there are held. A row
carries its card's own digest, so a change to any of them since the freeze is seen. Its
`[confirmed]` holds each card a second reader found FAITHFUL to its author, by the digest of the
card as read: no other card's row may be judged. A row that may not be judged is refused, with
the reason."""

from __future__ import annotations

import ast
import hashlib
import importlib
import inspect
import tomllib
from collections.abc import Iterable, Mapping
from functools import partial
from pathlib import Path

from lab import blocks
from lab.card_anchors import DATE_LISTS
from lab.card_rows import CARDS
from lab.spec import PLACES

LAB = Path(__file__).parent
BLOCK_LIST = (
    LAB / "blocks.py"
)  #: the one list of blocks, held by the lines of the blocks a row names

FROZEN_ROWS = Path(__file__).with_name("cards_frozen.toml")  #: its `[rows]`: card id = `mark`
NO_SUMS = {"lines", "store", "store_parts", "venues"}  #: the desk's lists, bars and calendar


def _with_sums(files: tuple[Path, ...]) -> tuple[Path, ...]:
    """These files, then the desk's own modules they take their arithmetic from, and theirs."""
    found, todo = dict.fromkeys(files), list(files)
    while todo:
        tree = ast.parse(todo.pop().read_text(encoding="utf-8"))  # bounded: one source file
        for node in (n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)):
            home, _, module = str(node.module).partition(".")
            named = {module} if module else {alias.name for alias in node.names}
            for name in sorted(named - NO_SUMS) if home == "desk" else ():
                if (path := LAB.parent / "desk" / f"{name}.py") not in found:
                    found[path] = None
                    todo.append(path)
    return tuple(found)


def _with_parts(files: set[Path]) -> set[Path]:
    """These files and the block files they take a part or a sum from, and theirs: a row naming a
    part of `lab/block_trend.py` holds the files that one reads, whether or not it names them."""
    found, todo = set(files), list(files)
    while todo:
        tree = ast.parse(todo.pop().read_text(encoding="utf-8"))  # bounded: one source file
        for node in (n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)):
            home, _, module = str(node.module).partition(".")
            named = {module} if module else {alias.name for alias in node.names}
            for name in named if home == "lab" else ():
                if name.startswith("block_") and (path := LAB / f"{name}.py") not in found:
                    found.add(path)
                    todo.append(path)
    return found


#: what turns any row into holdings, the calendar and the ladder's own files aside: the spec book
#: and the block files it reads itself, never the blocks a row may name (`held` adds those)
ENGINE = _with_sums(
    (
        *(LAB / f"card_{part}.py" for part in ("rows", "dates", "anchors", "pairs", "board")),
        LAB / "search_sums.py",
        LAB / "spec.py",
        *(
            LAB / f"block_{part}.py"
            for part in ("base", "oscillators", "vwap", "weekly", "weights")
        ),
    )
)


def digest(*paths: Path) -> str:
    """The files' digest, their line ends alike on every machine."""
    return _sum(path.read_text(encoding="utf-8") for path in paths)  # bounded: a row, card or code


def _sum(texts: Iterable[str]) -> str:
    """One digest of these texts, in their order."""
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()


def _tabled() -> dict[int, Path]:
    """Each spot a block file's own table holds, by identity, with that file."""
    found: dict[int, Path] = {}
    for path in sorted(LAB.glob("block_*.py")):
        tables = vars(importlib.import_module(f"lab.{path.stem}")).values()
        maps = (table for table in tables if isinstance(table, Mapping))
        found |= {id(spot): path for table in maps for spot in table.values()}
    return found


TABLED = _tabled()  #: a spot no block file's table holds is written in the book, `BLOCK_LIST`


def _homes(name: str) -> tuple[Path, Path]:
    """The file a block's class is written in, a partial's its maker's, and the file its spot and
    parameters are written in."""
    spot = blocks.BLOCKS[name]
    make = spot.make
    while isinstance(make, partial):
        make = make.func
    return Path(inspect.getfile(make)), TABLED.get(id(spot), BLOCK_LIST)


def _binds(node: ast.stmt) -> set[str]:
    """The book's own names a statement of it gives a meaning to."""
    if isinstance(node, ast.FunctionDef | ast.ClassDef):
        return {node.name}
    if not isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign):
        return set()
    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
    names = (n for target in targets for n in ast.walk(target) if isinstance(n, ast.Name))
    return {n.id for n in names if isinstance(n.ctx, ast.Store)}


def _makes(call: ast.Call, name: str) -> bool:
    """Whether a family the list takes in whole, `**_trend(DAYS_RANGE, _PCT)`, has this block."""
    words = [n.id for n in (call.func, *call.args) if isinstance(n, ast.Name)]
    make, *given = (vars(blocks)[word] for word in words)
    return name in make(*given)


def _entry(book: list[ast.stmt], name: str) -> list[ast.expr]:
    """The list's own line for a block, its name and its spot, or the family that brings it."""
    lists = [node for node in book if "BLOCKS" in _binds(node)]
    table = lists[0].value if len(lists) == 1 and isinstance(lists[0], ast.AnnAssign) else None
    if not isinstance(table, ast.Dict):
        raise ValueError(
            f"{BLOCK_LIST.name}: BLOCKS is no plain list of blocks, so no line is {name}'s"
        )
    for key, spot in zip(reversed(table.keys), reversed(table.values), strict=True):
        if isinstance(key, ast.Constant) and key.value == name:
            return [key, spot]
        if key is None and isinstance(spot, ast.Call) and _makes(spot, name):
            return [spot]
    raise ValueError(f"{BLOCK_LIST.name} has no line for the block {name}")


def _told(names: Iterable[str]) -> tuple[str, set[Path]]:
    """What the book says of these blocks: their own lines, every line of it those are made of, and
    any that is no definition, for it may change one; with the files they take a name from."""
    text = BLOCK_LIST.read_text(encoding="utf-8")  # bounded: one source file
    book = ast.parse(text).body
    brought = {
        alias.asname or alias.name: (str(getattr(node, "module", alias.name)), alias.name)
        for node in book
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    }
    todo: list[ast.stmt | ast.expr] = [part for name in names for part in _entry(book, name)]
    plain = (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)
    todo += [n for n in book[1:] if not isinstance(n, plain) and not _binds(n)]
    spans, taken = set[tuple[int, int]](), set[str]()
    while todo:
        node = todo.pop()
        first = min(n.lineno for n in (node, *getattr(node, "decorator_list", ())))
        if (span := (first, node.end_lineno or first)) in spans:
            continue
        spans.add(span)
        words = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        taken |= words & brought.keys()
        todo += [n for n in book if words & _binds(n)]
    lines = text.split("\n")
    said = [f"{home} {own} as {word}" for word in sorted(taken) for home, own in [brought[word]]]
    said += ["\n".join(lines[first - 1 : last]) for first, last in sorted(spans)]
    homes = {(*brought[word][0].partition(".")[::2], brought[word][1]) for word in taken}
    ours = {(top, part or own) for top, part, own in homes if top in ("desk", "lab")}
    read = {LAB.parent / top / f"{part}.py" for top, part in ours if part not in NO_SUMS}
    return "\n".join(said), read


def _named(name: str) -> list[str]:
    """The blocks a row names."""
    row = CARDS / f"{name}.toml"
    raw = tomllib.loads(row.read_text(encoding="utf-8"))  # bounded: one row
    return [raw[place] for place in PLACES if place in raw] + list(raw.get("filters", ()))


def _booked(name: str) -> tuple[str, set[Path]]:
    """What the book says of the blocks a row names that are written there, and what they read."""
    return _told(block for block in _named(name) if BLOCK_LIST in _homes(block))


def held(name: str) -> tuple[Path, ...]:
    """What a row is frozen under: itself, the engine, the blocks it names and the desk's sums they
    read, and the lists of dates it may read. Of `BLOCK_LIST` its own blocks' lines alone count."""
    homes = {path for block in _named(name) for path in _homes(block)}
    booked = BLOCK_LIST in homes
    read = homes - {BLOCK_LIST} | (_booked(name)[1] if booked else set())
    code = dict.fromkeys(
        (*ENGINE, *_with_sums(tuple(sorted(_with_parts(read)))), *([BLOCK_LIST] if booked else ()))
    )
    return (CARDS / f"{name}.toml", *code, *sorted(DATE_LISTS.glob("*.toml")))


def mark(name: str) -> str:
    """The digest of every file the row is frozen under, the `BLOCK_LIST` by its blocks' lines."""
    files = held(name)
    texts = {path: path.read_text(encoding="utf-8") for path in files}  # bounded: a row, its code
    if BLOCK_LIST in texts:
        texts[BLOCK_LIST] = _booked(name)[0]
    return _sum(texts.values())


def unconfirmed(name: str) -> str | None:
    """What is missing before a second reader has confirmed the row's card, or None."""
    row = CARDS / f"{name}.toml"
    if not row.exists():
        return f"{name} has no row in {CARDS.name}"
    kept = tomllib.loads(FROZEN_ROWS.read_text(encoding="utf-8"))["confirmed"]  # bounded: one batch
    if name not in kept:
        return "no second reader has found its card faithful"
    raw = tomllib.loads(row.read_text(encoding="utf-8"))  # bounded: one row
    if raw.get("card_sha256") != kept[name]:
        return "its card is not the one the second reader read: it changed since, or the row did"
    return None


def refusal(name: str, notes: Path | None = None) -> str | None:
    """Why a row may not be judged, or None; with `notes`, the folder the cards themselves are in,
    its card is held to the row as well."""
    if why := unconfirmed(name):
        return why
    row = CARDS / f"{name}.toml"
    frozen = tomllib.loads(FROZEN_ROWS.read_text(encoding="utf-8"))["rows"]  # bounded: one batch
    if name not in frozen:
        return f"{name} is not frozen in {FROZEN_ROWS.name}"
    if frozen[name] != mark(name):
        return f"{name}: its row or the engine changed since it was frozen"
    if notes is None:
        return None
    raw = tomllib.loads(row.read_text(encoding="utf-8"))  # bounded: one row
    card = notes / raw["card"]
    if not card.exists() or digest(card) != raw["card_sha256"]:
        return f"{name}: its card is gone or changed since the row was written from it"
    return None
