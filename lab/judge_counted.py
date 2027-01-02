"""judge_counted - WHICH LADDER GAVE AN ANSWER, AND WHETHER THAT LADDER'S PASS RATES WERE COUNTED.

The mark is a digest of what the ladder's own files do: every rung's, the final judge's, what they
judge by and the road from the store to the answer (`ROAD`, RB-1270), never the count itself, nor a
word, a comment or a part that only tells, keeps or prints (`TELLS`, RB-1051), so an answer stands
while all that makes it does. A catalogue rule's own file is not covered. `judge_rates`
keeps each count here under the mark it counted; the board reads the newest one
of its own mark. A ladder with no count since a rung last changed, or whose newest count missed a
frozen band, is not proven."""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

from lab import judge_book, judge_rung
from lab.universe_parts import SEALED_TO, VAULT

KEPT_COUNTS = Path("judge", "rates.jsonl")  #: the kept counts, under KESTREL2_DATA
KEPT_ATTACKS = Path("judge", "attacks.jsonl")  #: each run of the attack tests, under KESTREL2_DATA
FOLLOWED = ("lab", "desk")  #: the packages a proof's making is followed through
MARK_SHOWN = 12  #: the characters of a mark said in a row
JOIN_FILES = ("lab.judge_final", "lab.judge_board_crash")  #: the join, and the board's crash rung
LADDER_STEMS = (
    "judge",
    "worlds",
    "stress",
)  #: a ladder file's name starts so: `stress` names the crashes
ROAD = (  #: the files on an answer's road: in the mark, their imports not followed from here
    *("judge_board", "judge_strategies", "judge_catalogue", "judge_again", "judge_london"),
    *("judge_facts", "card_board", "card_rows", "card_dates", "card_anchors", "card_pairs"),
    *("card_london", "history_bars"),
)
NOT_LADDER = frozenset(  #: never followed to: the strategies judged and the count
    {"judge_strategies", "judge_sources", "judge_rates", "judge_counted"}
)


TELLS: Mapping[str, frozenset[str]] = {  #: by file, the parts that make no answer, each by name
    "judge_board": frozenset(  #: the row's told figures and cells, and the lists of names
        {"_costed", "_figures", "compounded", "_holding", "_luck_figure", "_cells"}
        | {"_kept_answer", "askable", "rules", "beside_traded", "NOT_TRADED", "KEPT_APART"}
    ),
    "judge": frozenset(  #: the command, and the short planted run it alone asks and tells
        {"main", "tell", "told", "render", "show", "go", "whole", "missed", "short_answer"}
        | {"SHORT_KINDS", "Run", "Finals", "Ask", "counts", "most_refusing"}
    ),
    "judge_final": frozenset(
        {"VERDICTS", "record", "_door", "_rows", "short_counts", "_sources", "_code_hash"}
        | {"passed_strategies", "judged_size", "trial_sizes", "PLANTED_KINDS"}
    ),
    "judge_rung_walk": frozenset(
        {"words", "planted_passes", "planted_market", "PLANTED_YEARS", "PLANTED_WORLDS"}
    ),
}


def _any(_: str) -> bool:
    """Every module is followed."""
    return True


def sources(start: Iterable[str], follow: Callable[[str], bool] = _any) -> list[Path]:
    """The source files of the `lab` modules named and every `lab` or `desk` module they import,
    in turn; one whose file name `follow` declines is neither read nor followed."""
    seen: dict[tuple[str, str], Path | None] = {}  #: each module once, whether read or not
    todo = list(start)  #: dotted names; `lab.x` is x.py beside this one, `desk.x` in the desk
    while todo:
        name = todo.pop()
        home, stem = name.split(".")[:2] if "." in name else ("lab", name)
        if (home, stem) in seen:
            continue
        source = Path(__file__).parent.parent / home / f"{stem}.py"
        seen[home, stem] = source if follow(stem) and source.exists() else None
        todo += _imports(source) if seen[home, stem] else ()
    return [source for _, source in sorted(seen.items()) if source]


@cache
def _imports(source: Path) -> tuple[str, ...]:
    """The `lab` and `desk` names one source file imports, parsed once a start however many ask."""
    names: list[str] = []
    tree = ast.parse(source.read_text(encoding="utf-8"))  # bounded: one source file
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(FOLLOWED):
            names += [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        elif isinstance(node, ast.Import):
            names += [a.name for a in node.names if a.name.startswith(FOLLOWED)]
    return tuple(names)


def landed() -> tuple[str, ...]:
    """Every rung whose file is in `lab/`, by name: what a count must have asked."""
    return tuple(m.__name__.removeprefix("lab.judge_rung_") for m in judge_rung.modules())


def _own(stem: str) -> bool:
    """Whether a `lab` file is part of the ladder itself."""
    return stem.startswith(LADDER_STEMS) and stem not in NOT_LADDER


def files() -> tuple[Path, ...]:
    """The ladder's own files, each once: what the mark is a digest of."""
    start = (*(m.__name__ for m in judge_rung.modules()), *JOIN_FILES)
    road = {Path(__file__).parent / f"{stem}.py" for stem in ROAD}
    return tuple(sorted(road | set(sources(start, _own))))


Part = tuple[str, str]  #: a file, and a name it gives
ANY_FILE = "*"  #: the file of a part asked for by a word or through another's, whichever it is


def _gives(node: ast.stmt) -> set[str]:
    """The names one statement of a file gives; an import's are judged apart."""
    if isinstance(node, ast.FunctionDef | ast.ClassDef):
        return {node.name}
    if isinstance(node, ast.Assign | ast.AnnAssign):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return {name.id for t in targets for name in ast.walk(t) if isinstance(name, ast.Name)}
    return set()


def _reads(stem: str, body: Iterable[ast.stmt]) -> set[Part]:
    """Every part these statements of a file read: its own by name, another file's through it, and,
    in any file, what is asked of something not a plain name or is written as a word."""
    out = set[Part]()
    for node in (n for top in body for n in ast.walk(top)):
        if isinstance(node, ast.Name):
            out.add((stem, node.id))
        elif isinstance(node, ast.Attribute):
            named = node.value.id if isinstance(node.value, ast.Name) else ANY_FILE
            out.add((named, node.attr))
        elif isinstance(node, ast.ImportFrom):
            out |= {(str(node.module).split(".")[-1], alias.name) for alias in node.names}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.add((ANY_FILE, node.value))
    return out


def _unsaid(path: Path) -> list[ast.stmt]:
    """What a file does when it is read: no docstring, nothing done only when it is started."""
    tree = ast.parse(path.read_text(encoding="utf-8"))  # bounded: one source file
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef) and ast.get_docstring(
            node
        ):
            node.body = node.body[1:] or [ast.Pass()]
    return [
        node
        for node in tree.body
        if not isinstance(node, ast.If)
        or all(getattr(part, "id", "") != "__name__" for part in ast.walk(node.test))
    ]


def _imports_read(body: Iterable[ast.stmt]) -> list[str]:
    """What a file's statements import and then read, each name with where it is from."""
    body = list(body)
    plain = [n for n in body if not isinstance(n, ast.Import | ast.ImportFrom)]
    read = {name for home, name in _reads("", plain) if home in ("", ANY_FILE)}
    out = []
    for node in body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            home = f"{node.module}." if isinstance(node, ast.ImportFrom) else ""
            out += [
                f"{home}{a.name} as {a.asname or a.name}"
                for a in node.names
                if (a.asname or a.name).split(".")[0] in read
            ]
    return sorted(out)


def digest(paths: Iterable[Path]) -> str:
    """What the files do, by name, with the costs every rung charges and the sealed year's dates.
    A part `TELLS` names is left out only while nothing that stays in reads it, a `ROAD` file's
    call apart, which pulls none in, and an import while nothing that stays in does; anything else
    a file does moves the mark."""
    files = {path.stem: _unsaid(path) for path in paths}
    out = {(stem, name) for stem in files for name in TELLS.get(stem, ())}
    while True:  #: a part read by one that stays in stays in too, and so does what it reads
        kept = {
            stem: [n for n in body if not {(stem, name) for name in _gives(n)} & out]
            for stem, body in files.items()
        }
        pulls = (_reads(stem, body) for stem, body in kept.items() if stem not in ROAD)
        read = set[Part]().union(*pulls)
        needed = {(stem, name) for stem, name in out if {(stem, name), (ANY_FILE, name)} & read}
        if not needed:
            break
        out -= needed
    whole = hashlib.sha256(repr((judge_book.Costs(), SEALED_TO, VAULT)).encode())
    for stem, body in sorted(kept.items()):
        does = [ast.dump(n) for n in body if not isinstance(n, ast.Import | ast.ImportFrom)]
        whole.update("\n".join((stem, *_imports_read(body), *does, "\0")).encode())
    return whole.hexdigest()


@cache
def mark() -> str:
    """The code mark of the ladder this process runs, read once."""
    return digest(files())


class Standing(NamedTuple):
    """The ladder an answer came from, why its pass rates are not counted, and why its attack tests
    are not whole (`unvalidated`, RB-1270); proven with neither."""

    ladder: str
    why: str = ""
    unvalidated: str = ""

    @property
    def proven(self) -> bool:
        """Its pass rates were counted since a rung last changed, inside every frozen band."""
        return not self.why

    @property
    def validated(self) -> bool:
        """Proven, and every attack on this judge was refused by its newest run: the only standing
        a real-money door reads (RB-1270)."""
        return self.proven and not self.unvalidated

    def words(self) -> str:
        """The row's words for its ladder, and UNVALIDATED with the why while an attack got through
        or was never run."""
        text = f"; ladder {self.ladder[:MARK_SHOWN]} " + (self.why or "counted inside its bands")
        return text + (f"; UNVALIDATED: {self.unvalidated}" if self.unvalidated else "")


def keep(
    data: Path,
    ladder: str,
    rates: Mapping[str, tuple[int, int]],
    faults: Iterable[str],
    at: datetime,
    asked: Iterable[str] | None = None,
) -> None:
    """THE ONE WRITER of a count: the ladder it counted, each kind's passes and trials or better,
    every band it missed and the rungs it asked (none told: every landed one), one line under
    `data`."""
    path = data / KEPT_COUNTS
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"ladder": ladder, "rates": rates, "faults": list(faults), "counted": at.isoformat()}
    row["asked"] = sorted(landed() if asked is None else asked)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


@cache
def judge_files() -> str:
    """The mark of every judge file in `lab` and of the A-GATE's command and its promotion, read as
    bytes: what an attack run is a digest of, so a change to any one of them voids the run."""
    lab = Path(__file__).parent
    paths = [*sorted(lab.glob("judge*.py")), lab / "feasibility.py", lab / "promotion.py"]
    whole = hashlib.sha256()
    for path in paths:
        with path.open("rb") as raw:
            whole.update(f"{path.name} {hashlib.file_digest(raw, 'sha256').hexdigest()}".encode())
    return whole.hexdigest()


def attacked(data: Path, failed: Iterable[str], at: datetime) -> None:
    """THE ONE WRITER of a run of the attack tests on this ladder and these judge files: the names
    of the attacks that got through, none when all were refused, one line under `data`."""
    path = data / KEPT_ATTACKS
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"ladder": mark(), "judge": judge_files(), "failed": sorted(failed)}
    row["ran"] = at.isoformat()
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def _runs(data: Path) -> list[dict[str, Any]]:
    """The runs kept under `data` for this ladder and these judge files, oldest first."""
    path = data / KEPT_ATTACKS
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as lines:
        rows = [json.loads(line) for line in lines]
    return [r for r in rows if r["ladder"] == mark() and r["judge"] == judge_files()]


def _unvalidated(data: Path | None) -> str:
    """Why the attack tests are not whole on the ladder as it is now; none if the newest run is."""
    if data is None:
        return "no folder to keep a run of the attack tests in"
    runs = _runs(data)
    if not runs:
        return "no run of the attack tests kept for this ladder and these judge files"
    got_through = runs[-1]["failed"]
    return f"attacks got through: {'; '.join(got_through)}" if got_through else ""


def standing(data: Path | None) -> Standing:
    """The ladder as it is now: its pass rates counted under `data` (`proven`), and its attack
    tests whole on these judge files (`validated`); the words say UNVALIDATED until they are."""
    return _counted(data)._replace(unvalidated=_unvalidated(data))


def _counted(data: Path | None) -> Standing:
    """Whether the ladder as it is now is proven by the newest count of it kept under `data`; with
    no folder no count can be read, so it is not."""
    ladder, last = mark(), None
    if data is not None and (data / KEPT_COUNTS).exists():
        with (data / KEPT_COUNTS).open(encoding="utf-8") as lines:
            for row in map(json.loads, lines):
                last = row if row["ladder"] == ladder else last
    if last is None:
        return Standing(ladder, "not counted since a rung last changed")
    if left := sorted(
        set(landed()) - set(last.get("asked", ()))
    ):  #: a count before RB-377 says none
        return Standing(ladder, f"counted without asking {', '.join(left)}")
    if last["faults"]:
        return Standing(ladder, "counted outside its frozen bands: " + "; ".join(last["faults"]))
    return Standing(ladder)
