#!/usr/bin/env python
"""THE ONE CHECK. Nothing else verifies anything on this desk.

    python check.py           everything (the gate for a merge)
    python check.py --fast    format, lint and the guards only, for a commit hook
    python check.py --scenes  the north-star scenes alone, in plain English
    python check.py --changed the changed files put in format, the fast check, then only the
                              unit tests of the modules changed against origin/main, ended at
                              the first red: a lane's inner loop, in seconds
    python check.py --ship "<title>" --claim <path or glob> ...
                              the changed files put in format, the quick guards, its turn
                              taken, then the files' types, the fast check,
                              the change's own test files, the tests that past reds link to the
                              files changed, then commit the changed paths, push and open
                              the pull request, Claim, title, Ticks (--ticks <id>, or
                              KESTREL2_TICKS; --body <file> for a fuller text): one command
    python check.py --learn-reds
                              the table of past reds (tests/past_reds.json) written anew from
                              GitHub's own failed runs: once a day, never by hand
    python check.py --only unit --shard 2/3
                              one step of the full check (GitHub runs the steps side by
                              side, and the unit tests in parts; its job named "check"
                              is green only when every one of them is)

The git hook runs this. The GitHub check runs this. "Done" means this exited 0 and
you read the output. There is no second way of being sure, because a second way is
how a desk ends up with two answers to the same question.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import fnmatch
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import IO, NamedTuple
from xml.etree import ElementTree

from lab.plan_cards import CARDS, rendered

ROOT = Path(__file__).resolve().parent

Step = tuple[str, list[str]]

FAST: list[Step] = [
    ("format", ["ruff", "format", "--check", "."]),
    ("lint", ["ruff", "check", "."]),
    ("guards", ["pytest", "tests/guards", "-q", "-n", "auto"]),
]

FULL: list[Step] = [
    *FAST,
    ("types", ["mypy"]),
    ("unit", ["pytest", "tests/unit", "-q", "--durations=0", "--durations-min=1", "-n", "auto"]),
    ("scenes", ["pytest", "tests/scenes", "-q", "-n", "auto"]),
]

UNIT_DIR = "tests/unit"
#: The unit step of --changed: its files are added; the slowest twenty are named with their seconds.
CHANGED_UNIT = ["pytest", "-q", "--durations=20", "-n", "auto"]
PACKAGES = {"desk": "test_", "lab": "test_lab_"}  #: a package's modules, and their tests' prefix
WORLD, LIVED = "desk/simcity.py", f"{UNIT_DIR}/test_simcity.py"  #: the lived world, and its test


def lived(path: Path) -> bool:
    """Whether the world is lived on this module: desk/simcity.py imports it, or it is a part
    split off one it imports (book_parts of book). Read from the imports, so no list goes stale."""
    if path.parent.as_posix() != "desk" or path.suffix != ".py":
        return False
    tree = ast.parse((ROOT / WORLD).read_text(encoding="utf-8"))
    found = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module]
    named = {a.name for n in found if n.module == "desk" for a in n.names}
    named |= {str(n.module).split(".")[1] for n in found if str(n.module).startswith("desk.")}
    return any(path.stem == name or path.stem.startswith(f"{name}_") for name in named)


def changed_tests(paths: list[str]) -> list[str]:
    """The unit test files of the changed paths, each once, in order: a module of desk/ or lab/
    brings tests/unit/test_<stem>*.py (test_lab_<stem>*.py for lab/), a changed unit test file
    itself; a docs/*.md file the unit tests that name it; a module the world is lived on brings
    the lived world too (RB-178: red on GitHub for #5264, 13 Dec); anything else brings none."""
    unit, found = ROOT / UNIT_DIR, dict[str, None]()
    for path in map(Path, paths):
        prefix = PACKAGES.get(path.parent.as_posix()) if path.suffix == ".py" else None
        if path.parent.as_posix() == UNIT_DIR and path.name.startswith("test_"):
            files = [ROOT / path] if (ROOT / path).is_file() else []
        elif plan_only([path.as_posix()]) or path.is_relative_to(CARDS):
            #: a doc's tests are the unit tests that read it: a card's, the plan's (lab/plan_cards)
            plan = path.name == "PLAN.md" or path.is_relative_to(CARDS)
            said = re.compile(r"PLAN\.md|plan_cards" if plan else re.escape(path.name))
            files = [f for f in sorted(unit.glob("test_*.py")) if said.search(f.read_text("utf-8"))]
        else:
            files = sorted(unit.glob(f"{prefix}{path.stem}*.py")) if prefix else []
        found |= dict.fromkeys(f.relative_to(ROOT).as_posix() for f in files)
        found |= {LIVED: None} if lived(path) else {}
    return list(found)


def plan_only(paths: list[str]) -> bool:
    """A change of docs/*.md files alone (his 17 Dec: "Plan-only changes skip the unit tests on
    GitHub, guarded so no unit test reads the docs"): its unit step runs only their readers."""
    return bool(paths) and all(
        re.fullmatch(r"docs/([^/]+|cards/[a-z]+-lane/[0-9]+-[a-z0-9-]+)\.md", p) for p in paths
    )


WHOLE = "whole"  #: the choice of every unit test
ONE_SHARE = (
    200.0  #: main's own test-seconds one GitHub machine is given: about a minute of its time
)
MOST_SHARES = 8  #: the unit machines of a whole run
SHORT = ("format", "lint", "guards", "types", "scenes")  #: the steps every run runs


def choice() -> list[str] | None:
    """THE UNIT TEST FILES THIS RUN OWES (his 27 Dec: "only test what was touched"), None for every
    one. A pull request owes those its change can reach (`affected`); a landing on main owes every
    one, but for a landing of docs alone, measured from main's last GREEN commit."""
    green = os.environ.get("KESTREL2_GREEN")
    found = None
    if os.environ.get("GITHUB_BASE_REF"):
        found = affected(changed())
    elif green and plan_only(paths := changed(green)):
        found = affected(paths)
    #: a file that holds no test is no share's: pytest ends red on one with nothing to run
    return None if found is None else [t for t in found if _tests(t)]


def machines(tests: list[str] | None, seen: dict[str, float]) -> list[dict[str, str]]:
    """The machines a run asks GitHub for: the short steps, on two when the unit tests leave the
    room, and a share of the unit tests for each ONE_SHARE of main's measured seconds. There is
    always one unit share: the closing job finds none a fault."""
    asked = MOST_SHARES
    if tests is not None:
        asked = min(MOST_SHARES, 1 + int(sum(_weigh(tests, seen).values()) / ONE_SHARE))
    short = [" ".join(SHORT)] if asked == MOST_SHARES else ["format lint guards scenes", "types"]
    shares = [{"step": "unit", "shard": f"{n}/{asked}"} for n in range(1, asked + 1)]
    return [*({"step": steps} for steps in short), *shares]


def plan() -> int:
    """--plan, GitHub's first job: the choice and the machines, one `name=value` line each for the
    jobs after it. A fault here is a red job, and no job after it is then green."""
    tests = choice()
    print(f"tests={WHOLE if tests is None else ' '.join(tests) or NONE}")
    print(f"machines={json.dumps(machines(tests, load_weights()))}")
    return 0


NONE = "none"  #: the choice said out loud when no unit test reads the change


def share(command: list[str], part: int, parts: int) -> list[Step]:
    """One unit share of the files --plan chose (KESTREL2_TESTS). Anything but a list of files or
    the word for none, an empty answer above all, is every test: a fault never runs fewer."""
    said = os.environ.get("KESTREL2_TESTS", "")
    tests = [] if said == NONE else said.split()
    if said != NONE and (not tests or any(not (ROOT / t).is_file() for t in tests)):
        return [("unit", shard(command, part, parts))]
    print(f"share {part} of {parts}, of {len(tests)} unit test files the change can reach:")
    print("\n".join(tests))
    mine = shard(command, part, parts, only=tests)
    return [("unit", mine)] if any(a.startswith(f"{UNIT_DIR}/") for a in mine) else []


#: RB-290: the unit files --changed saw pass whole, each under the key of all it reads; kept
#: outside the checkout, so a file whose reads are unchanged is not run again on this PC.
PASSED = Path(tempfile.gettempdir()) / "kestrel2-unit-passed.json"
SHARED = ["tests/unit/conftest.py", "pyproject.toml"]  #: read by every unit file


#: what each file says of the files it uses, under the hash of its bytes, kept outside the
#: checkout: to parse 384 test files and all they import took 25 s of every local check
IMPORTS = Path(tempfile.gettempdir()) / "kestrel2-reads.json"


class Part(NamedTuple):
    """One top-level piece of a file: a function, a class, a constant, or a bare statement."""

    names: list[str]  #: what it is called by
    uses: list[str]  #: every name in it
    said: list[str]  #: its strings; a blank an f-string fills is BLANK
    globs: list[str]  #: the patterns it lists files by; ANY where they are not written in it
    kind: str  #: "def", "value" (a constant), or "run" (it reads a file as the module loads)
    loads: str  #: "all" where it walks a package, "one" where it loads a name made as it runs
    inside: list[str]  #: the modules imported within it
    asked: dict[str, list[str]]  #: a name -> what it is asked of: `ladder` of `ladder.rungs`


Facts = tuple[list[str], list[Part]]  #: the modules a file loads by name, and its parts
_KNOWN: dict[str, Facts] = {}


@functools.cache
def _sha(file: Path, _stamp: tuple[int, int]) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _hash(file: Path) -> str:
    """The hash of a file's bytes, read once for each state of it."""
    state = file.stat()
    return _sha(file, (state.st_mtime_ns, state.st_size))


BLANK, ANY, EVERY = "\0", "?", "*"
#: a pattern listed in a folder its caller hands over: it is the caller who says which
HANDED, HANDED_UP = "handed:", "handed up:"  #: the second lists a folder above it
MAIN = "__main__"
#: what lists or reads files, and what loads modules by a name made at run time
WALKS = {"iter_modules", "walk_packages"}  #: every module of a package
LOADS = {*WALKS, "import_module", "run_module", "spec_from_file_location"}
LISTS = {"iterdir", "scandir", "listdir"}  #: every file of a folder; and os.walk
OPENS = {"glob", "rglob", "iterdir", "scandir", "listdir", "read_text", "read_bytes", "open"}
HERE = {"__file__", "__path__"}  #: how a module finds the checkout it stands in


def _text(node: ast.AST) -> str | None:
    """A string as it is written, each blank an f-string fills marked BLANK; None for no string."""
    if isinstance(node, ast.JoinedStr):
        return "".join(str(v.value) if isinstance(v, ast.Constant) else BLANK for v in node.values)
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _named(top: ast.stmt) -> list[str]:
    """What a top-level statement is called by: a function, a class, or a constant's names."""
    if isinstance(top, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return [top.name]
    held = top.targets if isinstance(top, ast.Assign) else []
    held = [top.target] if isinstance(top, ast.AnnAssign) else held
    return [n.id for t in held for n in ast.walk(t) if isinstance(n, ast.Name)]


def _uses(node: ast.AST) -> list[str]:
    if isinstance(node, ast.ImportFrom):
        return [a.name for a in node.names]
    if isinstance(node, ast.arg):  # a fixture is asked for by its name
        return [node.arg]
    found = getattr(node, "attr", None) or getattr(node, "id", None)
    return [found] if isinstance(found, str) else []


def _called(call: ast.Call) -> str:
    return next(iter(_uses(call.func)), "")


def _walks_folders(call: ast.Call) -> bool:
    """os.walk alone: the desk's own `walk` functions step through bars."""
    func = call.func
    return isinstance(func, ast.Attribute) and func.attr == "walk" and _uses(func.value) == ["os"]


def _word(node: ast.AST) -> str | None:
    """A string with no blank in it, which _loaded has read; None for one made as it runs."""
    text = _text(node)
    return None if text is None or BLANK in text else text


def _part(top: ast.stmt) -> Part:
    nodes = list(ast.walk(top))
    skip = {id(n.value) for n in nodes if isinstance(n, ast.Expr)}  # a docstring reads nothing
    skip |= {id(v) for n in nodes if isinstance(n, ast.JoinedStr) for v in n.values}
    said = {t for n in nodes if id(n) not in skip and (t := _text(n))}
    uses = {u for n in nodes for u in _uses(n)}
    uses |= {w for t in said if re.fullmatch(r"[\w.]+", t) for w in t.split(".")}
    calls = [n for n in nodes if isinstance(n, ast.Call) and n.args]
    bare = [n for n in nodes if isinstance(n, ast.Call) and not n.args]
    globs = {
        _text(n.args[0]) or ANY
        for n in calls
        if isinstance(n.func, ast.Attribute) and n.func.attr in ("glob", "rglob")
    }
    if any(_called(n) in LISTS or _walks_folders(n) for n in calls + bare):
        globs.add(EVERY)
    names, kind = _named(top), "value"
    if isinstance(top, ast.If) and "__name__" in _uses(getattr(top.test, "left", top)):
        names, kind = [MAIN], "def"  # run as a program only, by whoever says so
    elif isinstance(top, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        kind = "def"
    elif not names or uses & (LOADS | OPENS):
        kind = "run"
    made = [n for n in calls if _called(n) in LOADS and any(_word(a) is None for a in n.args)]
    loads = "all" if any(_called(n) in WALKS for n in calls + bare) else "one" if made else ""
    inside = sorted({a.name for n in nodes if isinstance(n, ast.Import) for a in n.names})
    inside += sorted({n.module for n in nodes if isinstance(n, ast.ImportFrom) and n.module})
    asked: dict[str, set[str]] = {u: {""} for t in said for u in t.split(".")}
    for n in nodes:
        of = n.value.id if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) else ""
        for u in _uses(n):
            asked.setdefault(u, set()).add(of)
    of_what = {u: sorted(of) for u, of in asked.items() if u in uses}
    return Part(names, sorted(uses), sorted(said), sorted(globs), kind, loads, inside, of_what)


def _loaded(tree: ast.Module, parts: list[Part]) -> list[str]:
    """The modules a file loads: its imports, and each desk or lab module a string of it names."""
    mods: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            mods += [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        elif isinstance(node, ast.ImportFrom):
            mods.append(RELATIVE)
    for text in (t for part in parts for t in part.said):
        mods += re.findall(r"\b(?:desk|lab)\.\w+", text)
        for home, names in re.findall(r"from (desk|lab) import ([\w, ]+)", text):
            mods += [f"{home}.{name}" for name in re.findall(r"\w+", names)]
    return sorted(set(mods))


RELATIVE = "."  #: an import by place, which no rule here follows: it brings every test


def _facts(file: Path) -> Facts:
    """What a file says of the files it uses, parsed once for the same bytes."""
    if not _KNOWN and IMPORTS.is_file():
        with contextlib.suppress(OSError, ValueError, TypeError):
            by, kept = json.loads(IMPORTS.read_text(encoding="utf-8"))
            if by == _hash(Path(__file__)):  # another check.py may have meant other things by it
                _KNOWN.update({k: (m, [Part(*p) for p in parts]) for k, (m, parts) in kept.items()})
    if (name := _hash(file)) not in _KNOWN:
        try:
            tree = ast.parse(file.read_bytes())
        except SyntaxError:  # the format and lint steps say it; here it imports nothing
            return [], []
        loads = (ast.Import, ast.ImportFrom)
        parts = [_part(top) for top in tree.body if not isinstance(top, loads)]
        _KNOWN[name] = (_loaded(tree, parts), parts)
    return _KNOWN[name]


def _imports(file: Path) -> list[str]:
    """The desk/ and lab/ modules one file loads, as paths."""
    return [f"{m.replace('.', '/')}.py" for m in _facts(file)[0] if m.split(".")[0] in PACKAGES]


def _keep_imports() -> None:
    """Whole or not at all: two checks on one PC may write it at once."""
    part = IMPORTS.with_suffix(f".{os.getpid()}")
    with contextlib.suppress(OSError):
        part.write_text(json.dumps([_hash(Path(__file__)), _KNOWN]), encoding="utf-8")
        part.replace(IMPORTS)


Seen = dict[str, tuple[str, list[str]]]  #: a file -> its hash and imports, for one look alone


def _look(name: str, looked: Seen) -> tuple[str, list[str]]:
    """A file's hash and what it imports, asked of the disk once a look; none for a file gone."""
    if name not in looked:
        file = ROOT / name
        looked[name] = (_hash(file), _imports(file)) if file.is_file() else ("", [])
    return looked[name]


def _reads(path: str, looked: Seen | None = None) -> list[str]:
    """A file and every desk/ or lab/ module it imports, through the modules they import."""
    looked = {} if looked is None else looked
    seen, todo = dict[str, None](), [path]
    while todo:
        if (name := todo.pop()) in seen or not _look(name, looked)[0]:
            continue
        seen[name] = None
        todo += _look(name, looked)[1]
    return sorted(seen)


def key(path: str, looked: Seen | None = None) -> str:
    """The fingerprint of a unit file: its text, all it imports, the shared setup and settings."""
    looked, digest = {} if looked is None else looked, hashlib.sha256()
    for name in [*_reads(path, looked), *SHARED]:
        file = ROOT / name  #: a shared file may be no Python file, so its imports are not asked
        text = looked[name][0] if name in looked else _hash(file) if file.is_file() else ""
        digest.update(f"{name}\0{text}\0".encode())
    return digest.hexdigest()


def keep(report: Path, kept: dict[str, str], part: Collection[str] = ()) -> dict[str, str]:
    """The files kept after a run: a file whose every case passed is kept under its key; a file
    with any failure, error or skip is forgotten, so it always runs again; one run only in
    `part` (some of its tests named) is not kept by that run."""
    passed: dict[str, bool] = {}
    for case in ElementTree.parse(report).getroot().iter("testcase"):  # noqa: S314
        parts = str(case.get("classname", "")).split(".")
        at = next((i for i, part in enumerate(parts) if part.startswith("test_")), len(parts))
        name = "/".join(parts[: at + 1]) + ".py"
        passed[name] = passed.get(name, True) and not len(case)
    kept = {f: k for f, k in kept.items() if passed.get(f, True)}
    looked: Seen = {}
    whole = [f for f, ok in passed.items() if ok and f not in part and (ROOT / f).is_file()]
    return kept | {f: key(f, looked) for f in whole}


def _kept() -> dict[str, str]:
    return dict(json.loads(PASSED.read_text(encoding="utf-8"))) if PASSED.is_file() else {}


#: main's own measured seconds of tests one local check runs: those named for the change, and
#: those that only read it through their imports
NAMED_SECONDS, READ_SECONDS = 60.0, 30.0
START_SECONDS = 0.5  #: what a file costs before its first test, which no measured second shows
SECONDS = Path(tempfile.gettempdir()) / "kestrel2-main-seconds.json"  #: main's, kept for a day


def main_seconds() -> dict[str, float]:
    """Main's own measured seconds per unit file, as last fetched; {} before the first, and each
    file then weighs its size."""
    return dict(json.loads(SECONDS.read_text(encoding="utf-8"))) if SECONDS.is_file() else {}


def fetch_seconds() -> None:
    """Main's seconds as GitHub's last green run wrote them, fetched once a day; GitHub not
    answering leaves what is here."""
    if SECONDS.is_file() and time.time() - SECONDS.stat().st_mtime < 86400:
        return
    seen: dict[str, float] = {}
    said = ["run", "list", "--workflow", "check", "--branch", "main", "--event", "push"]
    said += ["--status", "success", "--limit", "1", "--json", "databaseId"]
    with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError, LookupError):
        found = subprocess.run(["gh", *said], cwd=ROOT, capture_output=True, text=True, timeout=30)  # noqa: S603, S607, PLW1510
        with tempfile.TemporaryDirectory(prefix="main-seconds-") as made:
            number = str(json.loads(found.stdout)[0]["databaseId"])
            get = ["gh", "run", "download", number, "--pattern", "unit-seconds-*", "--dir", made]
            subprocess.run(get, cwd=ROOT, capture_output=True, timeout=60, check=True)  # noqa: S603
            for path in Path(made).rglob("*.json"):
                for name, took in json.loads(path.read_text(encoding="utf-8")).items():
                    seen[name] = seen.get(name, 0.0) + float(took)
        SECONDS.write_text(json.dumps(seen), encoding="utf-8")


#: a file under one of these is on the map below; any other that changes brings every test
MAPPED = ("desk", "lab", "tests", "manifest", "docs")
#: THE ONE READING THAT BRINGS NO TEST. lab/cell.py, as it loads, lists lab/ and parses each file of
#: it and all they import, for one thing alone: a digest of each rung's code, the key its results
#: are kept under. A changed file changes that key, never what a test that loads lab/cell.py is
#: told by it, and 143 test files load it. Its own tests, and what it reads besides code, count.
KEYED = {"lab/cell.py"}


class Map:
    """WHICH FILES EACH TEST FILE CAN READ, from the text of the files alone. Code is reached by
    imports, by the modules a string names, and by those a loader finds by the start of a name. A
    file read as a file is reached by a pattern, a folder or a name written where it is read:
    the settings and tables of every module on the way; and code read as text by the test file
    itself, by a function of a module it imports that it calls by name, or as a module loads."""

    def __init__(self, gone: Collection[str] = ()) -> None:
        found = (f for d in MAPPED for f in (ROOT / d).rglob("*") if f.is_file())
        here = {f.relative_to(ROOT).as_posix() for f in found if "__pycache__" not in f.parts}
        here |= {f.name for f in ROOT.glob("*.py")}
        self.files = here | {g for g in gone if g.split("/")[0] in MAPPED}
        self.facts = {f: _facts(ROOT / f) for f in here if f.endswith(".py")}
        self.leaves: dict[str, set[str]] = {}  #: a file's own name -> the files of that name
        self.folders: dict[str, set[str]] = {}  #: a folder, by name or path -> the files in it
        for file in self.files:
            *up, leaf = file.split("/")
            self.leaves.setdefault(leaf, set()).add(file)
            for n in range(len(up)):
                for folder in {up[n], "/".join(up[: n + 1])}:
                    self.folders.setdefault(folder, set()).add(file)
        self.matched: dict[str, set[str]] = {}  #: a pattern -> the files it lists, asked once
        self.code = {f: self._code(f) for f in self.facts}
        #: what each file calls the modules it imports
        self.tails = {
            f: {m.rpartition(".")[2] for m in mods} for f, (mods, _) in self.facts.items()
        }

    def _module(self, name: str) -> set[str]:
        """The files loaded for a dotted name: its package's own, and its file."""
        path = name.replace(".", "/")
        folder = path.rpartition("/")[0]
        own = {f"{folder}/__init__.py", f"{path}/__init__.py", f"{path}.py"}
        beside = {f"tests/{d}/{name}.py" for d in ("unit", "scenes", "guards")}
        return (own | beside) & self.files

    def _code(self, file: str) -> set[str]:
        """The files one file loads as code."""
        mods, parts = self.facts[file]
        found = {f for m in mods for f in self._module(m)}
        said = {t for p in parts for t in p.said}
        if UNIT_DIR in said and file.startswith("tests/"):  # it starts pytest on every one
            found |= {f for f in self.files if f.startswith(f"{UNIT_DIR}/test_")}
        for part in parts:
            if part.loads:
                found |= self._found(file, part)
        return found - {file}

    def _found(self, file: str, part: Part) -> set[str]:
        """The modules a loader finds as it runs: those whose names begin as a string it stands on
        does, or that its pattern lists, or, where it walks no package, that its strings name."""
        said, globs = set[str](), set[str]()
        for one in self._stands_on(file, part):
            said |= set(one.said)
            globs |= self._patterns(file, one)
        code = {f for f in self.files if f.split("/")[0] in PACKAGES and f.endswith(".py")}
        starts = tuple(t for t in said if re.fullmatch(r"\w{2,}_", t))
        found = {f for f in code if Path(f).name.startswith(starts)}
        found |= {f for g in globs if re.search("[a-z]", g) for f in self._matching(g) & code}
        if part.loads == "one":
            named = {n for t in said for n in re.findall(r"\b(?:desk|lab)[./](\w+)", t)} | said
            found |= {f for f in code if Path(f).stem in named}
        return found

    def _any(self, file: str, part: Part) -> set[str]:
        """What a loader can load that names nothing it could find: the whole of each package it
        walks, or of both. A program handed a module's name is one, for whoever calls it."""
        if not part.loads or self._found(file, part):
            return set()
        code = {f for f in self.files if f.split("/")[0] in PACKAGES and f.endswith(".py")}
        mods = set(part.inside) | {
            m for m in self.facts[file][0] if m.rpartition(".")[2] in part.uses
        }
        homes = [h for m in mods if f"{(h := m.replace('.', '/'))}/__init__.py" in code]
        return {f for f in code if f.startswith(tuple(f"{h}/" for h in homes or PACKAGES))}

    def _stands_on(self, file: str, part: Part) -> list[Part]:
        """A part and the parts of its own file that it names, through those they name."""
        parts, seen = self.facts[file][1], [part]
        for one in seen:  # it grows as it is read
            seen += [p for p in parts if p not in seen and set(p.names) & set(one.uses)]
        return seen

    def _matching(self, pattern: str) -> set[str]:
        """The files a pattern lists, whatever folder it is asked of."""
        if pattern not in self.matched:
            match = re.compile(fnmatch.translate(f"*/{pattern}")).match
            self.matched[pattern] = {f for f in self.files if match(f"/{f}")}
        return self.matched[pattern]

    @functools.cached_property
    def places(self) -> dict[str, dict[str, set[str]]]:
        """Each module's constants that stand on its own place in the checkout, and the files of
        the folders each names: `CARDS = Path(__file__).with_name("cards")`."""
        return {
            f: {n: self._folders(p) for p in parts if HERE & set(p.uses) for n in p.names}
            for f, (_, parts) in self.facts.items()
        }

    def _folders(self, part: Part) -> set[str]:
        return {f for t in part.said for f in self.folders.get(t.strip("/"), ())}

    def _data(self, file: str, part: Part) -> set[str]:
        """The files a part names: by a file's name, a folder's path, or a folder's name."""
        found: set[str] = set()
        fixed = file.startswith("tests/") or any(HERE & set(p.uses) for p in self.facts[file][1])
        for text in part.said:
            for leaf in re.findall(r"[\w.-]+\.(?:toml|json|md|txt|yml|py)\b", text):
                found |= self.leaves.get(leaf, set())
            at = text.strip("/")
            if (fixed or "/" in at) and at not in (*PACKAGES, "tests", UNIT_DIR, "unit"):
                found |= {f for f in self.folders.get(at, ()) if not f.endswith(".py")}
        return found

    def _near(self, file: str, part: Part) -> set[str]:
        """The files of the folders a part names, or the constants it uses do. One part may list
        both desk/ and lab/, so either stands for the two."""
        near = self._folders(part)
        for home in (file, *self.code[file]):
            for name in set(part.uses) & set(self.places.get(home, {})):
                near |= self.places[home][name]
        if any(f.endswith(".py") and f.split("/")[0] in PACKAGES for f in near):
            near |= {f for d in PACKAGES for f in self.folders.get(d, ())}
        return near

    def _here(self, file: str, part: Part) -> bool:
        """Whether a part says itself that it reads the checkout it stands in."""
        return bool((HERE | set(self.places[file])) & set(part.uses))

    def _listed(self, file: str, part: Part) -> set[str]:
        """The files a part's patterns list, within the folders near it; a pattern with nothing to
        say which checkout it lists is left for its caller to say (HANDED)."""
        near, here = self._near(file, part), self._here(file, part)
        found: set[str] = set()
        for pattern in self._patterns(file, part):
            if here or "/" in pattern or (near and re.search("[a-z]", pattern)):
                got = self._matching(pattern if re.search("[a-z]", pattern) else EVERY)
                found |= (got & near) or got
            else:
                up = {"parent", "parents"} & set(part.uses)
                found.add((HANDED_UP if up else HANDED) + pattern)
        return found

    def _taken(self, by: tuple[str, int], got: set[str]) -> set[str]:
        """What a caller adds by calling a part that reads `got`: a pattern handed a folder is of
        this checkout when the caller stands in it."""
        file, n = by
        part = self.facts[file][1][n]
        handed = {g for g in got if g.startswith((HANDED, HANDED_UP))}
        if not handed or not self._here(file, part):
            return got
        near, found = self._near(file, part), set(got)
        for token in handed:
            pattern = token.partition(":")[2]
            all_of = self._matching(pattern if re.search("[a-z]", pattern) else EVERY)
            beside = self._beside(file, part) if token.startswith(HANDED) and not near else None
            found |= all_of & beside if beside is not None else (all_of & near) or all_of
        return found

    def _beside(self, file: str, part: Part) -> set[str] | None:
        """Where all that ties a part to the checkout is constants that each name one file, what
        it hands on is that file, and the one folder listed of a file is that of its own name
        beside it (lab/catalogue/ of lab/catalogue.toml). None where a part stands on more."""
        used = set(self.places[file]) & set(part.uses)
        if HERE & set(part.uses) or not used:
            return None
        folders: set[str] = set()
        for one in (p for p in self.facts[file][1] if used & set(p.names)):
            leaves = [t for t in one.said if re.fullmatch(r"[\w-]+\.\w+", t)]
            if len(leaves) != 1:
                return None
            homes = self.leaves.get(leaves[0], set()) or {leaves[0]}
            folders |= {home.rpartition(".")[0] for home in homes}
        return {f for f in self.files if f.startswith(tuple(f"{d}/" for d in folders))}

    def _patterns(self, file: str, part: Part) -> set[str]:
        """A part's patterns, each blank filled by every word its file says."""
        parts = self.facts[file][1]
        globs = set(part.globs)
        if ANY in globs:
            said = {t for p in parts for t in p.said}
            globs = globs - {ANY} | {t for t in said if "*" in t and not re.search(r"\s", t)}
        if file.startswith("tests/") and any(HERE & set(p.uses) for p in parts):
            globs |= {t for t in part.said if re.search(rf"{BLANK}\.(py|toml|json|md)$", t)}
        if any(BLANK in g for g in globs):
            words = {w for p in parts for t in p.said for w in t.split()}
            words = {w for w in words if re.fullmatch(r"\w+\*?", w)}
            globs = {g.replace(BLANK, w) for g in globs for w in (words if BLANK in g else ("",))}
        return {g.replace("**/", "").strip("/") for g in globs}

    def _asks(self, file: str, part: Part, use: str, home: str) -> bool:
        """Whether a name in a test file can be that of the module `home`: never when it is asked
        of other modules alone (`ladder.rungs` is not lab/cell.py's). A name of a KEYED module
        must be asked of it or imported from it by name: a local `rungs` is not its own."""
        mods, stem, of = self.facts[file][0], Path(home).stem, set(part.asked.get(use, ()))
        if home in KEYED:
            return stem in of or f"{home[:-3].replace('/', '.')}.{use}" in mods
        return stem in of or not of <= self.tails[file]

    def _callers(self) -> dict[tuple[str, int], set[tuple[str, int]]]:
        """Each part, and the parts that name it: of its own file, or of a test file loading it."""
        every = [(f, n, p) for f, (_, parts) in self.facts.items() for n, p in enumerate(parts)]
        named: dict[tuple[str, str], list[tuple[str, int]]] = {}
        for file, n, part in every:
            for name in part.names:
                named.setdefault((file, name), []).append((file, n))
        callers: dict[tuple[str, int], set[tuple[str, int]]] = {}
        for file, n, part in every:
            homes = (file, *self.code[file]) if file.startswith("tests/") else (file,)
            for use in part.uses:
                for home in (h for h in homes if (h, use) in named):
                    if home == file or self._asks(file, part, use, home):
                        for at in named[home, use]:
                            callers.setdefault(at, set()).add((file, n))
        return callers

    @functools.cached_property
    def own(self) -> dict[tuple[str, int], set[str]]:
        """What each part of each file reads as a file by its own words."""
        return {
            (file, n): self._data(file, part) | self._listed(file, part) | self._any(file, part)
            for file, (_, parts) in self.facts.items()
            for n, part in enumerate(parts)
        }

    @functools.cached_property
    def reads(self) -> dict[tuple[str, int], set[str]]:
        """What each part of each file reads as a file, by itself or by a part it calls: of its
        own file, or, for a test file, of a module it imports."""
        found = {at: set(got) for at, got in self.own.items()}
        callers = self._callers()
        keys = {(f, n) for f, n in found if f in KEYED and self.facts[f][1][n].kind != "def"}
        todo = [at for at, got in found.items() if got and at not in keys]
        while todo:
            at = todo.pop()
            for by in callers.get(at, ()):
                if not (got := self._taken(by, found[at])) <= found[by]:
                    found[by] |= got
                    todo += [by] if by not in keys else []
        return found

    @functools.cached_property
    def lent(self) -> dict[str, set[str]]:
        """What a file reads for any file that loads it: whatever it reads as it loads, and the
        settings and tables (never code) its functions name; a test it holds is not run there."""
        lent: dict[str, set[str]] = {}
        for file, (_, parts) in self.facts.items():
            got = lent.setdefault(file, set())
            defs = {n: at for at, p in enumerate(parts) if p.kind == "def" for n in p.names}
            for at, part in enumerate(parts):
                if part.kind == "run":
                    got |= self.reads[file, at]
                elif part.kind == "value":
                    called = [self.reads[file, defs[n]] for n in part.uses if n in defs]
                    got |= self._taken((file, at), set().union(*called))
                if not any(n.startswith(("test_", "Test")) for n in part.names):
                    mine = self.own[file, at]
                    if self._matching(EVERY) <= mine:  # it lists the whole checkout: no table named
                        mine = self._data(file, part)
                    got |= {f for f in mine if not f.endswith(".py")}
        return lent

    def loads(self, test: str) -> set[str]:
        """A test file and all the code it loads."""
        seen, todo = {test}, [test]
        while todo:
            new = self.code.get(todo.pop(), set()) - seen
            seen |= new
            todo += new
        return seen

    def mine(self, test: str) -> set[str]:
        """What a test file reads as files itself, or by a function it calls by name."""
        return {f for n in range(len(self.facts[test][1])) for f in self.reads[test, n]}

    def reached(self, test: str) -> set[str]:
        """Every file a test file can read, as code or as a file."""
        loaded = self.loads(test)
        found = loaded | self.mine(test)
        for file in loaded - {test}:
            if file in KEYED:  # the tables it names, not the code it walks
                found |= {f for p in self.facts[file][1] for f in self._data(file, p)}
            else:
                found |= self.lent.get(file, set())
        return found


#: what the map draws: code, and the tables of the lab and of the lanes
KNOWN = r"(desk|lab|tests)/.+\.py|(lab|manifest)/.+\.(toml|json)"


def _starts(path: str, starts: Collection[str]) -> bool:
    return Path(path).name.startswith(tuple(starts))


def affected(paths: list[str]) -> list[str] | None:
    """THE UNIT TEST FILES WHOSE RESULT A CHANGE CAN ALTER, or None: every one. A doc brings the
    tests that read it, by its name as ever (changed_tests) or by a pattern of their own; code, a
    row or a lane's list of modules, each file that can read it (Map). What the map does not know,
    a setting, this file or the lab/plan_cards.py it loads, the workflow, a conftest.py, an import
    by place, a table with no reader found, no path at all, brings every test, never fewer."""
    docs = {p for p in paths if re.fullmatch(r"docs/.+\.md", p)}
    rest = set(paths) - docs
    known = all(re.fullmatch(KNOWN, p) and p != "lab/plan_cards.py" for p in rest)
    if not paths or not known or any(Path(p).name == "conftest.py" for p in rest):
        return None
    drawn = Map(paths)
    if any(RELATIVE in drawn.facts[p][0] for p in rest if p in drawn.facts):
        return None
    tests = [f for f in drawn.facts if re.fullmatch(rf"{UNIT_DIR}/test_\w+\.py", f)]
    reached = {t: drawn.reached(t) for t in tests}
    if any(not p.endswith(".py") and not any(p in got for got in reached.values()) for p in rest):
        return None  # a table nobody is seen to read: its reader is not known
    found = {t for t in tests if reached[t] & rest or drawn.mine(t) & docs}
    _keep_imports()
    return sorted(found | set(changed_tests([p for p in docs if plan_only([p])])))


def readers(code: set[str]) -> set[str]:
    """Every test file, unit or scene, that loads one of these modules, itself or through the
    modules it loads."""
    drawn = Map(code)
    _keep_imports()
    return {
        f
        for f in drawn.facts
        if f.startswith(("tests/unit/test_", "tests/scenes/test_")) and drawn.loads(f) & code
    }


def family(code: set[str]) -> set[str]:
    """The unit test files of the changed modules' families that read them: a family is the first
    word of a module's name, so store_parts brings test_store_shelf and not the whole desk."""
    words = {f"{PACKAGES.get(Path(p).parent.as_posix())}{Path(p).stem.split('_')[0]}" for p in code}
    return {f for f in readers(code) for w in words if f"{Path(f).stem}_".startswith(f"{w}_")}


def reached(paths: list[str], seconds: dict[str, float]) -> tuple[list[str], list[str]]:
    """What a local check runs of the unit tests, and what it leaves to GitHub (RB-549): those
    changed_tests names, then those of the change's family that read it through their imports.
    3 of the 9 heads approved and then red on 22 Dec failed a unit test, 2 of them one no name
    led to (#6603, #6619); every reader of a hub module was 188 files and twice the wait. Each
    cheapest first by main's own seconds, up to NAMED_SECONDS and READ_SECONDS. A test file the
    change itself touches is always run, whole when it fits, else its new tests."""
    named, code = changed_tests(paths), {p for p in paths if p.split("/")[0] in PACKAGES}
    asked = {f for f in {*named, *family(code)} if f.startswith(UNIT_DIR)}

    def cost(name: str) -> float:
        measured = seconds.get(Path(name).name, (ROOT / name).stat().st_size / 20_000)
        return START_SECONDS + measured

    run, left = list[str](), list[str]()
    room = {True: NAMED_SECONDS, False: READ_SECONDS}
    for name in sorted(asked, key=lambda f: (f not in paths, f not in named, cost(f), f)):
        if cost(name) <= room[name in named]:
            run.append(name)
            room[name in named] -= cost(name)
        else:
            left.append(name)
    for name in [f for f in left if f in paths]:
        run += new_tests([name], _git("merge-base", "origin/main", "HEAD")[0])
    return run, left


def new_tests(paths: list[str], base: str) -> list[str]:
    """Each unit test this change adds or rewrites, as file::name: a test_ function whose text is
    not in the same file at `base`."""
    found = []
    for path in (p for p in paths if re.fullmatch(rf"{UNIT_DIR}/test_\w+\.py", p)):
        if not (ROOT / path).is_file():
            continue
        show = ["git", "show", f"{base}:{path}"]
        before = subprocess.run(show, cwd=ROOT, capture_output=True, encoding="utf-8", check=False)  # noqa: S603
        was = {ast.dump(n) for n in ast.parse(before.stdout).body} if not before.returncode else {}
        found += [
            f"{path}::{node.name}"
            for node in ast.parse((ROOT / path).read_text(encoding="utf-8")).body
            if isinstance(node, ast.FunctionDef)
            and node.name.startswith("test_")
            and ast.dump(node) not in was
        ]
    return found


def changed_steps(paths: list[str], kept: dict[str, str] | None = None) -> list[Step]:
    """--changed: the fast check, then the unit tests the changed paths reach, when there are
    any, less each file kept as passed whose reads are unchanged (GitHub runs every one)."""
    run, left = reached(paths, main_seconds())
    if left:
        print(f"left to GitHub, too long for here: {', '.join(Path(f).name for f in left)}")
    looked: Seen = {}
    tests = [t for t in run if not kept or kept.get(t) != key(t, looked)]
    return [*FAST, *([("unit", [*CHANGED_UNIT, *tests])] if tests else [])]


def ship_steps(paths: list[str], kept: dict[str, str] | None = None) -> list[Step]:
    """--ship: the types of the changed files, the fast check, the change's own new or changed unit
    test files (RB-926), then the tests past reds link to its files (learnt_steps).
    The scenes and the unit tests of every module reached are GitHub's, whose job "check" must be
    green on the pull request before it merges: --ship took 45 of 121 builder hours in the day to
    26 Dec. With types and past reds out of it too, 71 of 170 changes came back red or blocked in
    the day to 28 Dec, 85 rounds: 18 were a type fault in the change's own files, and 24 of 38 unit
    rounds failed a test file an earlier red had named. So both are here, inside ADDED_SECONDS."""
    steps = changed_steps([p for p in paths if p.startswith(f"{UNIT_DIR}/test_")], kept)
    typed = [p for p in paths if re.fullmatch(TYPED, p) and (ROOT / p).is_file()]
    types = [(f"{ADDED}types", ["mypy", *typed])] if typed else []
    owned = {a for name, command in steps if name == "unit" for a in command}
    return [*types, *steps, *learnt_steps(paths, main_seconds(), owned)]


TYPED = r"(desk|lab|tests)/.+\.py|check\.py"  #: what mypy reads, as pyproject.toml says
ADDED = "added "  #: how the steps under ADDED_SECONDS are named
ADDED_SECONDS = 90.0  #: this PC's seconds for them all; what they cut is named and left to GitHub
CUT = ", cut"  #: ends the name of one that ran out of them
#: family of changed file -> unit test -> how many of GitHub's past reds it was in (--learn-reds)
REDS = "tests/past_reds.json"
RED_SECONDS = 30.0  #: main's own measured seconds of past reds' tests one ship runs
ROW = "[row]"  #: ends a test that failed in the case named for a changed file, a strategy's row


def kinds(paths: list[str]) -> set[str]:
    """The families the past reds are kept by: a module's package and the first word of its name
    (desk/messenger), or the folder of a file deeper down (lab/cards)."""
    code = [Path(p) for p in paths if p.split("/")[0] in PACKAGES]
    return {
        f"{folder}/{p.stem.split('_')[0]}" if folder in PACKAGES else folder
        for p in code
        for folder in [p.parent.as_posix()]
    }


def _past_reds() -> dict[str, dict[str, int]]:
    """The table; with none, or a torn one, {} and a line that says so: --ship as it was."""
    try:
        table = json.loads((ROOT / REDS).read_text(encoding="utf-8"))
        found = {str(k): {str(t): int(n) for t, n in v.items()} for k, v in table.items()}
    except (OSError, ValueError, TypeError, AttributeError) as fault:
        found, why = {}, type(fault).__name__
    else:
        why = "it is empty"
    if not found:
        print(f"NO PAST REDS READ from {REDS} ({why}): their tests are left to GitHub")
    return found


def _rows(paths: list[str]) -> list[str]:
    """The names of the changed files a test may have a case for: a strategy's row, not a module."""
    return sorted(Path(p).stem for p in paths if kinds([p]) and not p.endswith(".py"))


def _linked(paths: list[str], owned: Collection[str]) -> dict[str, Counter[str]]:
    """Each test file past reds link to these paths, with its red tests and how often each was."""
    table, reds = _past_reds(), dict[str, Counter[str]]()
    for kind in kinds(paths):
        for test, n in table.get(kind, {}).items():
            file, _, name = test.partition("::")
            #: the table is data: it may name a unit test file, and no other
            known = re.fullmatch(rf"{UNIT_DIR}/test_\w+\.py", file)
            if known and file not in owned and (ROOT / file).is_file():
                reds.setdefault(file, Counter())[name] += n
    return reds


def learnt_steps(paths: list[str], seconds: dict[str, float], owned: Collection[str]) -> list[Step]:
    """The tests that went red on GitHub after a change of the same families: the files most often
    red first, whole where they fit in what is left of RED_SECONDS, else those of their red tests
    that do; and of a file too long, the changed rows' own cases. `owned` runs already."""
    reds, rows = _linked(paths, owned), _rows([p for p in paths if (ROOT / p).is_file()])
    run, left, of_rows, room = list[str](), list[str](), list[str](), RED_SECONDS

    def cost(file: str) -> float:
        return seconds.get(Path(file).name, (ROOT / file).stat().st_size / 20_000)

    for file in sorted(reds, key=lambda f: (-max(reds[f].values()), cost(f), f)):
        costs, asked = {file: cost(file)}, [file]
        if START_SECONDS + cost(file) > room:
            costs = _split(file, cost(file), seconds)
            by_row = [t for t in reds[file] if rows and t.endswith(ROW)]
            of_rows += [file] if by_row else []
            named = [t for t, _ in reds[file].most_common() if t not in by_row]
            asked = [t for n in named if (t := f"{file}::{n.removesuffix(ROW)}") in costs]
        for test in asked:
            fits = START_SECONDS + costs[test] <= room
            (run if fits else left).append(test)
            room -= START_SECONDS + costs[test] if fits else 0.0
    if left:
        print(f"past reds left to GitHub, no room in {RED_SECONDS:.0f} s: {', '.join(left)}")
    steps = [("rows", [*of_rows, "-k", " or ".join(rows)])] if of_rows else []
    steps += [("past reds", run)] if run else []
    return [(f"{ADDED}{name}", [*ADDED_UNIT, *tests]) for name, tests in steps]


#: every test's end is a line of its own (pyproject.toml's -q takes one v), so that a run cut
#: short still shows its reds
ADDED_UNIT = ["pytest", "-vv", "--tb=short", "-n", "auto"]
LINE = 300  #: letters of a failing line shown: a row's own figures ran to thousands
NO_TEST_RAN = 5  #: pytest's own code: no case is named for the row


def added(name: str, command: list[str], room: float) -> tuple[str, int, float]:
    """One added step, ended at `room` seconds. A red is a red, seen before the cut too, and its
    failing lines alone are printed; a cut with none seen is said, with what it did not finish."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="added-", ignore_cleanup_errors=True) as made:
        said = Path(made) / "said.txt"
        with said.open("wb") as out:
            code = _ended([sys.executable, "-m", *command], ROOT, max(room, 0.0), out)
        #: in the PC's own letters, as the step wrote it, and none that this output cannot show
        shown = said.read_text(errors="replace").encode(sys.stdout.encoding or "ascii", "replace")
    lines = [x[:LINE] for x in shown.decode(sys.stdout.encoding or "ascii").splitlines()]
    red = [x for x in lines if re.search(r"(^|\s)(FAILED|ERROR)(\s|$)|: error: ", x)]
    if code is None and not red:
        print(f"CUT at {room:.0f} s, left to GitHub: {' '.join(command)}")
        return name + CUT, 0, time.monotonic() - started
    if code == 0 or (code == NO_TEST_RAN and command[0] == "pytest"):
        print(lines[-1] if lines else "")
        return name, 0, time.monotonic() - started
    at = next((i for i, x in enumerate(lines) if re.match(r"=+ (FAILURES|ERRORS) =", x)), None)
    print("\n".join(lines[at:] if at is not None else red or lines))
    return name, code or 1, time.monotonic() - started


def learnt(reds: Iterable[tuple[list[str], str]]) -> dict[str, dict[str, int]]:
    """The table: of each red run, its changed files and its failed log. A test is counted once a
    run for each family that run changed; one failed in a changed file's own case is marked ROW."""
    table: dict[str, Counter[str]] = {}
    for paths, log in reds:
        rows = _rows(paths)
        plain = re.sub(r"\x1b\[[0-9;]*m", "", log)
        shape = rf"(?:FAILED|ERROR) ({UNIT_DIR}/\w+\.py)::(\w+)(?:\[([^\]\s]*)\])?"
        found = {f"{f}::{t}{ROW if c in rows else ''}" for f, t, c in re.findall(shape, plain)}
        for kind in kinds(paths) if found else ():
            table.setdefault(kind, Counter()).update(found)
    return {kind: dict(table[kind]) for kind in sorted(table)}


def learn_reds() -> int:
    """--learn-reds: the table written anew from the last 200 pull request runs GitHub ended red,
    each with the files its head had changed. A run whose log or files GitHub no longer gives is
    counted out loud; GitHub not answering, or half of them gone, leaves the table as it was."""

    def gh(*asked: str) -> str:
        command = ["gh", *asked]  # noqa: S607
        done = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=120, check=True)  # noqa: S603
        return done.stdout.decode("utf-8", errors="replace")

    def one(run: str) -> tuple[list[str], str] | None:
        number, sha = run.split()
        try:
            files = gh("api", f"repos/{here}/compare/main...{sha}", "--jq", ".files[].filename")
            return files.splitlines(), gh("run", "view", number, "--log-failed")
        except subprocess.SubprocessError:
            return None

    here = "{owner}/{repo}"  # gh fills it from the checkout
    ask = f"repos/{here}/actions/workflows/check.yml/runs?event=pull_request&status=failure"
    each = ".workflow_runs[] | [.id, .head_sha] | @tsv"
    pages = [gh("api", f"{ask}&per_page=100&page={n}", "--jq", each) for n in (1, 2)]
    runs = "".join(pages).splitlines()
    with ThreadPoolExecutor(4) as four:
        reds = [red for red in four.map(one, runs) if red]
    table = learnt(reds)
    print(f"{len(reds)} of {len(runs)} red runs read, {len(table)} families of files")
    if not table or len(reds) * 2 < len(runs):
        print(f"RED: too little to learn from; {REDS} is as it was")
        return 1
    text = json.dumps(table, indent=1, sort_keys=True) + "\n"
    (ROOT / REDS).write_text(text, encoding="utf-8", newline="\n")
    return 0


def outside(paths: list[str], claim: list[str]) -> list[str]:
    """The changed paths no path or glob of the Claim covers (failure pattern 21)."""
    return [p for p in paths if not any(fnmatch.fnmatchcase(p, c) for c in claim)]


def ship(
    title: str,
    claim: list[str],
    paths: list[str],
    said: str,
    check: Callable[[list[Step]], int],
    do: Callable[[list[str]], object],
    branch: str,
    proof: Callable[[str, list[str]], list[str]] = lambda *_: [],
    freshen: Callable[[], None] = lambda: None,
) -> int:
    """ONE COMMAND TO SHIP: refused, with nothing done, when a changed path is outside the Claim,
    the session's text has no `Ticks:` line (a landing could tick nothing), or the check of
    ship_steps is red; else the changed paths alone are committed, pushed with their errors shown,
    and the pull request opened with its Claim line first, then the session's own text (Ticks,
    Status, Scoreboard, Decisions). `proof` runs last before the commit: a fix or feature
    whose new tests all pass on main's code is refused there (seen_failing). `freshen` runs
    between the commit and the push: main merged in (with_main). No label: the
    runner arms a lane's pull request."""
    if stray := outside(paths, claim):
        print(f"\nSHIP REFUSED: outside the Claim: {', '.join(stray)}")
        return 1
    lines = [x for x in said.splitlines() if not x.startswith("Claim:")]
    if not any(x.startswith("Ticks:") for x in lines):
        print("\nSHIP REFUSED: the body has no 'Ticks:' line; nothing committed")
        return 1
    if check(ship_steps(paths, _kept())):
        print("\nSHIP REFUSED: the check is red; nothing committed")
        return 1
    body = "\n".join([f"Claim: {', '.join(claim)}", "", *lines, *proof(title, paths)]) + "\n"
    do(["git", "add", "--", *paths])
    do(["git", "commit", "-m", title, "--", *paths])
    freshen()
    do(["git", "push", "origin", f"HEAD:{branch}"])  # never -u: it rewrites the shared .git/config
    do(["gh", "pr", "create", "--base", "main", "--head", branch, "--title", title, "--body", body])
    return 0


OLD_CODE_SECONDS = 180  #: the change's new tests on main's code: a hang there is a red


def never_red(paths: list[str], base: str) -> tuple[list[str], int]:
    """THE CHANGE'S NEW TESTS, RUN ON THE CODE AS IT WAS (RB-642): those that pass there, and how
    many there are. 12 of 40 findings that sent work back on 22 Dec were a test that cannot fail
    on what it names. The old code is a scratch checkout of `base` with this change's tests/ laid
    over it; a test that cannot even be collected there is red, as it should be, and so is one
    still running after OLD_CODE_SECONDS. A test of many cases passes only when they all do."""
    code = [p for p in paths if p.endswith(".py") and p.split("/")[0] in PACKAGES]
    if not code or not (named := new_tests(paths, base)):
        return [], 0
    passed, red = set[str](), set[str]()
    with tempfile.TemporaryDirectory(prefix="seen-failing-", ignore_cleanup_errors=True) as made:
        old, report = Path(made) / "old", Path(made) / "report.xml"
        plain = ["-c", "core.autocrlf=false"]  # this PC's own setting would change the bytes
        clone = ["git", "clone", "-q", "--shared", "--no-checkout", *plain, str(ROOT), str(old)]
        subprocess.run(clone, check=True)  # noqa: S603
        subprocess.run(["git", "checkout", "-q", base], cwd=old, check=True)  # noqa: S603, S607
        for path in (p for p in paths if p.startswith("tests/") and (ROOT / p).is_file()):
            (old / path).parent.mkdir(parents=True, exist_ok=True)
            (old / path).write_bytes((ROOT / path).read_bytes())
        command = [sys.executable, "-m", "pytest", "-q", "-p", "no:xdist", f"--junitxml={report}"]
        if _ended([*command, *named], old, OLD_CODE_SECONDS) is None:
            return [], len(named)
        for case in ElementTree.parse(report).getroot().iter("testcase"):  # noqa: S314
            file = str(case.get("classname", "")).replace(".", "/") + ".py"
            (red if len(case) else passed).add(f"{file}::{str(case.get('name')).partition('[')[0]}")
    return [n for n in named if n in passed - red], len(named)


def _ended(
    command: list[str], cwd: Path, seconds: float, out: int | IO[bytes] = subprocess.DEVNULL
) -> int | None:
    """The code a command ended with in that time, None past it: it and all under it stop, and what
    it says while stopped is dropped: pytest calls a test red when its worker is stopped first."""
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}  # what it said before a stop is there to read
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=out, stderr=out) as child:  # noqa: S603
        try:
            child.wait(seconds)
        except subprocess.TimeoutExpired:
            said = 0 if isinstance(out, int) else os.fstat(out.fileno()).st_size
            if sys.platform == "win32":
                tree = ["taskkill", "/F", "/T", "/PID", str(child.pid)]  # noqa: S607
                subprocess.run(tree, check=False, capture_output=True)  # noqa: S603
            child.kill()
            child.wait()
            if not isinstance(out, int):
                out.truncate(said)
            return None
    return child.returncode


def seen_failing(title: str, paths: list[str], base: str) -> list[str]:
    """The line for the pull request naming each new test that passes on the old code too, for
    the blind reader; SystemExit when a fix's or a feature's new tests ALL pass there: none can
    show it. Any other change (a refactor, a deletion) alters no behaviour, so its tests should
    pass there: they are named, never refused."""
    idle, count = never_red(paths, base)
    if count and len(idle) == count and title.startswith(("fix", "feat")):
        raise SystemExit(
            "\nSHIP REFUSED: every new or changed unit test passes on main's code too, so none "
            f"can fail on what this change does: {', '.join(idle)}. Write the one that is red "
            "without the change (RB-642); a change of no behaviour is titled refactor, not fix."
        )
    said = f"Pass on main's code too (they pin what stays, not what changed): {', '.join(idle)}"
    return [said] if idle else []


def said_for(title: str, body: str | None, ticks: str, env_ticks: str) -> str:
    """The pull request's text: the session's own file when given, else the title and the
    `Ticks:` line of the box named by --ticks or the runner's KESTREL2_TICKS."""
    box = ticks or env_ticks
    if body is None:
        return f"{title}\n\n" + (f"Ticks: {box}\n" if box else "")
    lines = [line.strip() for line in re.findall(r"(?m)^Ticks:(.*)$", body)]
    named = {
        n for x in lines if not x.lower().startswith("none") for n in re.split(r"[\s,]+", x) if n
    }
    if env_ticks and named and env_ticks not in named:  # another card's file (RB-846)
        raise SystemExit(
            f"--body says Ticks: {', '.join(sorted(named))}, but this session builds {env_ticks}: "
            "write this card's own text to a file in this work folder"
        )
    return f"{body.rstrip()}\n\nTicks: {env_ticks}\n" if env_ticks and not lines else body


def _do(command: list[str]) -> None:
    """One step of shipping, its output and errors shown; a failure stops the ship loudly."""
    subprocess.run(command, cwd=ROOT, check=True)  # noqa: S603


def with_main() -> None:
    """Today's main merged into the branch, so GitHub's first check is of code the train can land.
    On 28 and 29 Dec 26 of 28 lane changes were pushed behind main: the train merged it in minutes
    later, and the check already running was thrown away. A conflict, or GitHub not answering,
    leaves the branch as it was; the train merges main in then, as before."""
    try:
        _git("fetch", "-q", "origin", "main")
        _git("merge", "-q", "--no-edit", "origin/main")
    except subprocess.CalledProcessError:
        subprocess.run(["git", "merge", "--abort"], cwd=ROOT, check=False, capture_output=True)  # noqa: S603, S607
        print("\nmain was not merged in (a conflict, or no answer): pushed as it stands")


def tidy(paths: list[str]) -> None:
    """The changed Python files put in format, with lint's own safe fixes, before --changed and
    --ship judge them: 72 of 248 local runs were red on one of them (RB-559, 22 Dec). It touches
    no file the change does not; what it cannot fix, the format and lint steps still refuse."""
    if code := [p for p in paths if p.endswith(".py") and (ROOT / p).is_file()]:
        for tool in (["check", "--fix", "--exit-zero", "--quiet"], ["format", "--quiet"]):
            subprocess.run([sys.executable, "-m", "ruff", *tool, *code], cwd=ROOT, check=False)  # noqa: S603


def _proof(title: str, paths: list[str]) -> list[str]:
    return seen_failing(title, paths, _git("merge-base", "origin/main", "HEAD")[0])


def _check(steps: list[Step]) -> int:
    """The shipping check: each step until the first red."""
    results: list[tuple[str, int, float]] = []
    _until_red(steps, results)
    return _report(results)


def _git(*args: str) -> list[str]:
    """A git command's answer, word by word; a git that fails stops the check, never a pass."""
    command = ["git", *args]  # noqa: S607 - git from PATH, as every session runs it
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)  # noqa: S603
    return done.stdout.split()


def changed(base: str | None = None) -> list[str]:
    """Every path changed against `base`, or origin/main where the branch left it: committed, in
    the working tree, and new files not yet added; a file moved is its old path and its new."""
    base = base or _git("merge-base", "origin/main", "HEAD")[0]
    return [
        *_git("diff", "--name-only", "--no-renames", base),
        *_git("ls-files", "--others", "--exclude-standard"),
    ]


#: The weights are main's own measured seconds, never a table kept by hand (it went stale on
#: 27 and 29 Nov): each unit shard on main writes its seconds per test file (KESTREL2_SECONDS_OUT,
#: summed from its junit report) and the workflow keeps them; a later run reads the folder named
#: by KESTREL2_WEIGHTS. A file the map lacks, or no map at all, weighs its size at 20 KB a second,
#: and says so.
def load_weights() -> dict[str, float]:
    """File name -> seconds, summed over every json under the folder KESTREL2_WEIGHTS names."""
    folder = os.environ.get("KESTREL2_WEIGHTS", "")
    seen: dict[str, float] = {}
    for path in sorted(Path(folder).rglob("*.json")) if folder else []:
        for name, took in json.loads(path.read_text(encoding="utf-8")).items():
            seen[name] = seen.get(name, 0.0) + float(took)
    files = sum("::" not in name for name in seen)
    print(f"unit shares weighed by {files} measured files" if seen else NO_WEIGHTS)
    return seen


NO_WEIGHTS = "unit shares: no measured seconds from main, weighing by file size at 20 KB a second"


LONG = 5.0  #: seconds from which a test is also written by its own name, for a split file's shares


#: Files whose time is mostly the rungs' proofs: read back, they look light (RB-975).
PROVES = ("test_lab_judge_board_market.py", "test_lab_judge_rung_walk.py")


def write_seconds(report: Path, out: Path) -> None:
    """Seconds per test file (setup, call and teardown summed) from a pytest junit report, and per
    test function (its cases summed) of `LONG` or more, so a split file's parts weigh their own.
    A test whose proofs were read back keeps the weight it had when it made them: the next change
    of code makes them again, and its share must have the room."""
    seconds: dict[str, float] = {}
    for case in ElementTree.parse(report).getroot().iter("testcase"):  # noqa: S314
        parts = case.get("classname", "").split(".")
        if parts[:2] == ["tests", "unit"] and len(parts) > 2:
            name = f"{parts[2]}.py"
            test = "::".join([name, *parts[3:], case.get("name", "").partition("[")[0]])
            for key_ in (name, test):
                seconds[key_] = seconds.get(key_, 0.0) + float(case.get("time", "0"))
    if os.environ.get("KESTREL2_PROOFS_KEPT") == "true":
        was = load_weights()
        for test in [n for n in seconds if "::" in n and n.startswith(PROVES)]:
            more = max(0.0, was.get(test, 0.0) - seconds[test])
            seconds[test] += more
            seconds[test.partition("::")[0]] += more
    seconds = {n: took for n, took in seconds.items() if "::" not in n or took >= LONG}
    out.write_text(json.dumps(seconds, indent=0, sort_keys=True), encoding="utf-8")


def _tests(path: str) -> list[str]:
    """The node ids of a test file's test functions, those of its Test classes and those it brings
    in from another file included, as pytest collects them."""
    found: list[str] = []
    for node in ast.parse((ROOT / path).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ImportFrom):
            brought = [a.asname or a.name for a in node.names]
            found += [f"{path}::{name}" for name in brought if name.startswith("test_")]
        inner, prefix = [node], path
        if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            inner, prefix = node.body, f"{path}::{node.name}"
        found += [
            f"{prefix}::{n.name}"
            for n in inner
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name.startswith("test")
        ]
    return found


def _split(path: str, weight: float, seen: dict[str, float]) -> dict[str, float]:
    """A heavy file's tests and their seconds: each its own measured ones; the seconds left over
    shared equally by the tests with none measured (all of them, when main measured none)."""
    tests = _tests(path)
    known = {t: seen[k] for t in tests if (k := t.removeprefix(f"{UNIT_DIR}/")) in seen}
    rest = max(0.0, weight - sum(known.values())) / max(1, len(tests) - len(known))
    return {t: known.get(t, rest) for t in tests}


#: A worker with nothing left takes tests waiting behind another's: xdist's own queue ran a
#: share's slow tests one after another on one worker (RB-393, 21 Dec: 400 test-seconds on four
#: workers took 214 s). It moves a test between workers, never out of the run.
SPREAD = ["--dist", "worksteal"]

#: Two workers a share, for a GitHub machine is two cores that show as four. Measured 27 Dec on one
#: kind of processor: two of the judge's heavy tests took 69 and 57 s alone, 147 and 121 s with
#: four side by side, so four workers got little more done and took single tests over the ceiling.
WORKERS = ["-n", "2"]
HEAVY = 40.0  #: a file with a test of these seconds is parted, so its heavy ones go to many shares


def _weigh(files: list[str], seen: dict[str, float]) -> dict[str, float]:
    """Each unit file's seconds: main's own measured ones, else its size at 20 KB a second."""
    return {f: seen.get(Path(f).name, (ROOT / f).stat().st_size / 20_000) for f in files}


def shard(
    command: list[str],
    part: int,
    parts: int,
    seen: dict[str, float] | None = None,
    only: list[str] | None = None,  # the files of a choice; None for every one
) -> list[str]:
    """The unit step's command for the `part`-th of `parts` shares, slowest first, each to the
    lightest share so far: every test in exactly one share. A file stays whole unless it weighs
    more than one share's portion or main measured a HEAVY test in it; then its tests are handed
    out, each at its own seconds."""
    seen = load_weights() if seen is None else seen
    every = [f.relative_to(ROOT).as_posix() for f in (ROOT / UNIT_DIR).glob("test_*.py")]
    weights = _weigh(every if only is None else only, seen)
    portion = sum(weights.values()) / parts
    heavy = {n.partition("::")[0] for n, took in seen.items() if "::" in n and took >= HEAVY}
    for path, weight in list(weights.items()):
        if (weight > portion or Path(path).name in heavy) and (tests := _split(path, weight, seen)):
            del weights[path]
            weights |= tests
    shares: list[list[str]] = [[] for _ in range(parts)]
    loads = [0.0] * parts
    for name in sorted(weights, key=lambda n: (-weights[n], n)):
        lightest = loads.index(min(loads))
        shares[lightest].append(name)
        loads[lightest] += weights[name]
    report = os.environ.get("KESTREL2_SECONDS_OUT")
    extra = [f"--junitxml={report}.xml"] if report else []
    return (
        [a for c in command for a in (shares[part - 1] if c == UNIT_DIR else [c])]
        + WORKERS
        + SPREAD
        + extra
    )


#: The one published progress number, in docs/PLAN.md. The scenes step holds it true.
PUBLISHED = re.compile(r"Scenes passing: \*\*(\d+) of (\d+)\*\*")
NOT_BUILT = "NotImplementedError: "


#: Seconds between looks for a free turn.
WAIT_SECONDS = 2.0


def _alive(pid: int) -> bool:
    """Whether a process still runs (a check that died leaves its turn file behind). On
    Windows it asks the process's exit code, never os.kill, which would end it there."""
    import ctypes  # noqa: PLC0415

    windll = getattr(ctypes, "windll", None)
    if windll is None:  # not Windows
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True
    handle = windll.kernel32.OpenProcess(0x1000, False, pid)  # query limited information
    if not handle:
        return False
    code = ctypes.c_ulong()
    windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
    windll.kernel32.CloseHandle(handle)
    return bool(code.value == 259)  # still active


def _take(path: Path) -> bool:
    """A turn is a file made in one step (it exists, or this check made it), naming its
    check's process. One whose process has gone is freed, so a killed check holds no turn."""
    try:
        made = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            owner = int(path.read_text(encoding="utf-8") or 0)
        except (OSError, ValueError):
            return False  # being written this instant: look again
        if owner and not _alive(owner):
            path.unlink(missing_ok=True)
        return False
    with os.fdopen(made, "w", encoding="utf-8") as out:
        out.write(str(os.getpid()))
    return True


#: a check that waits says so in its place in the line each WAIT_SECONDS; one silent this long died
LINE_SECONDS = 60.0


def _older(line: Path, mine: Path, n: int) -> bool:
    """Whether a check that came before this one waits and may have turn n. Turns went to
    whoever looked first: on 25 December a ship 28 s younger went ahead of SimCity's."""
    for path in line.iterdir():
        if path.name >= mine.name:
            continue
        try:
            silent = time.time() - path.stat().st_mtime
        except OSError:
            continue  # it took its turn this instant
        if silent > LINE_SECONDS:
            path.unlink(missing_ok=True)
        elif int(path.name.rpartition("-")[2]) > n:
            return True
    return False


#: the most at once on this PC: on 25 December the shipping checks alone filled it (RB-810)
TURNS = 3


@contextlib.contextmanager
def turn() -> Iterator[None]:
    """AT MOST N CHECKS AT ONCE ON ONE PC, the full one, --changed and --ship alike (RB-810).
    Up to twelve sessions check side by side on the operator's PC; on 14 November six at once
    took nine minutes each against thirty seconds alone. On the PC a check waits its
    turn, KESTREL_CHECK_TURNS=N asking for fewer; on GitHub nothing waits. The turns lie in one
    folder for the whole PC (KESTREL_CHECK_TURNS_IN names another): each session's data is its
    own, and on 25 December 28 of them held 28 sets of turns."""
    asked = os.environ.get("KESTREL_CHECK_TURNS") or ("0" if os.environ.get("CI") else TURNS)
    turns = min(int(asked), TURNS)
    riding = os.environ.get("KESTREL_CHECK_HOLDER") not in (None, str(os.getpid()))
    if turns <= 0 or riding:  # a check started by one that holds a turn never waits on it
        yield
        return
    kept = os.environ.get("KESTREL_CHECK_TURNS_IN") or tempfile.gettempdir()
    folder = Path(kept) / "check-turns"
    folder.mkdir(parents=True, exist_ok=True)
    line = Path(kept) / "check-line"  # first come, first served
    line.mkdir(exist_ok=True)
    mine = line / f"{time.time_ns():020d}-{os.getpid()}-{threading.get_ident()}-{turns}"
    started, told = time.monotonic(), False
    while True:
        mine.touch()
        for n in range(turns):
            path = folder / f"turn-{n}"
            if not _older(line, mine, n) and _take(path):
                mine.unlink(missing_ok=True)
                if told:
                    print(f"  (waited {time.monotonic() - started:.0f}s for a turn)")
                os.environ["KESTREL_CHECK_HOLDER"] = str(os.getpid())  # told to what it starts
                #: mypy's own setting: one cache a turn, warm for whichever checkout holds it next
                os.environ["MYPY_CACHE_DIR"] = str(Path(kept) / f"check-mypy-{n}")
                try:
                    yield
                finally:
                    path.unlink(missing_ok=True)
                    os.environ.pop("KESTREL_CHECK_HOLDER", None)
                    os.environ.pop("MYPY_CACHE_DIR", None)
                return
        if not told:
            print(f"  waiting for a turn: {turns} checks at once on this PC", flush=True)
            told = True
        time.sleep(WAIT_SECONDS)


def _share_the_pc() -> None:
    """Three workers for each `-n auto` on the PC, as tests/unit/conftest.py says; not on GitHub."""
    if not os.environ.get("CI"):
        os.environ.setdefault("PYTEST_XDIST_AUTO_NUM_WORKERS", "3")


#: the ratchets that refuse the most first ships: 8 s, against 38 s for their whole file (2 January)
QUICK_GUARDS = [
    f"tests/guards/test_ratchets.py::test_{rule}_never_rise"
    for rule in ("unused_definitions", "constants_with_two_homes")
]


def _quick() -> int:
    """The rules one process answers in seconds, asked before a ship waits its turn: SimCity's
    waited 40 minutes on 25 December with a function one line over its limit (RB-849). The
    two ratchets too: 33 of the 107 first ships refused in the day to 2 January had an unused name
    or a constant with two homes, told only after the line and the types (RB-1308)."""
    steps = [*(s for s in FAST if s[0] in ("format", "lint"))]
    steps.append(("rules", ["pytest", "tests/guards/test_guards.py", "-q"]))
    steps.append(("quick guards", ["pytest", "-q", *QUICK_GUARDS]))
    results: list[tuple[str, int, float]] = []
    _until_red(steps, results)
    return _report(results) if any(code for _, code, _ in results) else 0


def _in_turn(steps: list[Step]) -> int:
    """The shipping check, which waits its turn like the full one, its quick rules asked first."""
    if red := _quick():
        print(f"its turn was not taken; not run: {', '.join(name for name, _ in steps)}")
        return red
    with turn():
        return _check(steps)


def run(name: str, command: list[str]) -> tuple[str, int, float]:
    """One step, its exit code and its seconds."""
    started = time.monotonic()
    tool = [sys.executable, "-m", *command] if command[0] != sys.executable else command
    report = PASSED.with_suffix(f".{os.getpid()}.xml")
    remembered = command[: len(CHANGED_UNIT)] == CHANGED_UNIT
    tool = [*tool, f"--junitxml={report}"] if remembered else tool
    #: main's landing setting is this check's own: a test that saw it turned main red (27 Dec)
    env = {k: v for k, v in os.environ.items() if k not in ("KESTREL2_GREEN", "KESTREL2_TESTS")}
    result = subprocess.run(tool, cwd=ROOT, env=env, check=False)  # noqa: S603
    part = {a.partition("::")[0] for a in command if "::" in a}
    if remembered and report.is_file():
        PASSED.write_text(json.dumps(keep(report, _kept(), part)), encoding="utf-8")
        report.unlink()
    return name, result.returncode, time.monotonic() - started


def judge(report: Path) -> tuple[int, int, list[str]]:
    """Passing scenes, all scenes, and each scene that failed for any reason other than
    reaching a part of the desk that is not built yet."""
    passed, total, wrong = 0, 0, []
    for case in ElementTree.parse(report).getroot().iter("testcase"):  # noqa: S314
        total += 1
        outcome = next((c for c in case if c.tag in ("failure", "error", "skipped")), None)
        message = "" if outcome is None else outcome.get("message", outcome.tag)
        if outcome is None:
            passed += 1
        elif outcome.tag == "failure" and message.startswith(NOT_BUILT):
            print(f"  NOT BUILT  {case.get('name')}: {message.removeprefix(NOT_BUILT)}")
        else:
            wrong.append(f"{case.get('name')}: {outcome.tag}: {message}")
    return passed, total, wrong


def scenes(command: list[str]) -> tuple[str, int, float]:
    """THE SCENES ARE A RATCHET, NOT A KNOWN-FAILING LIST. Each scene passes, or stops at
    a part of the desk that raises NotImplementedError and is listed in docs/STATUS.md.
    Any other failure is red. So is a count different from the one docs/PLAN.md
    publishes: a passing scene that regresses, and a new pass nobody recorded."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "scenes.xml"
        run("scenes", [*command, f"--junitxml={report}"])
        if not report.exists():
            print("  the scenes wrote no report: pytest did not run them")
            return "scenes", 1, time.monotonic() - started
        passed, total, wrong = judge(report)
    match = PUBLISHED.search(rendered(ROOT))
    published = (int(match[1]), int(match[2])) if match else None
    for line in wrong:
        print(f"  WRONG      {line}")
    print(f"  scenes passing: {passed} of {total}; docs/PLAN.md publishes {published}")
    if published != (passed, total):
        print("  the published number is not the measured one: correct docs/PLAN.md")
    red = bool(wrong) or published != (passed, total)
    return "scenes", int(red), time.monotonic() - started


def _ship_asked(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """--ship as it was typed: the claim, the text, the branch, then ONE COMMAND TO SHIP."""
    if not args.claim:
        parser.error("--ship needs --claim (the card's files)")
    text = args.body.read_text(encoding="utf-8") if args.body else None  # one PR's text
    said = said_for(args.ship, text, args.ticks, os.environ.get("KESTREL2_TICKS", ""))
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")[0]
    tidy(paths := changed())
    #: the guards judge the title and the box it ticks before its commit and pull request exist
    os.environ.update(KESTREL2_TITLE=args.ship, KESTREL2_BODY=said)
    fetch_seconds()
    return ship(args.ship, args.claim, paths, said, _in_turn, _do, branch, _proof, with_main)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="the one check")
    parser.add_argument("--fast", action="store_true", help="format, lint and guards only")
    parser.add_argument("--scenes", action="store_true", help="the north-star scenes only")
    parser.add_argument(
        "--changed", action="store_true", help="fast check + the changed modules' unit tests"
    )
    parser.add_argument("--ship", metavar="TITLE", help="types, fast check, tests, then the PR")
    parser.add_argument("--learn-reds", action="store_true", help=f"write {REDS} anew from GitHub")
    parser.add_argument("--claim", nargs="+", default=[], help="with --ship: the card's files")
    parser.add_argument("--ticks", default="", help="with --ship: the box id, else $KESTREL2_TICKS")
    parser.add_argument(
        "--body", type=Path, help="with --ship: the session's Ticks, Status, Scoreboard, Decisions"
    )
    parser.add_argument(
        "--only", choices=[name for name, _ in FULL], help="one step of the full check"
    )
    parser.add_argument(
        "--plan", action="store_true", help="the unit tests a run owes, and its machines"
    )
    parser.add_argument(
        "--shard", metavar="I/N", help="with --only unit: the I-th of N shares of its tests"
    )
    args = parser.parse_args(argv)
    _share_the_pc()

    if args.plan or args.learn_reds:
        return plan() if args.plan else learn_reds()
    if args.ship:
        return _ship_asked(args, parser)
    if args.scenes:
        steps = [("scenes", ["pytest", "tests/scenes", "-q", "-v"])]
    elif args.changed:
        tidy(paths := changed())
        fetch_seconds()
        steps = changed_steps(paths, _kept())
    elif args.only:
        steps = [step for step in FULL if step[0] == args.only]
    else:
        steps = FAST if args.fast else FULL
    if args.shard:
        part, parts = (int(x) for x in args.shard.split("/"))
        if args.only != "unit" or not 1 <= part <= parts:
            parser.error("--shard I/N needs --only unit and 1 <= I <= N")
        steps = share(steps[0][1], part, parts)

    results: list[tuple[str, int, float]] = []
    with turn():
        (_until_red if args.changed or args.fast else _steps)(steps, results)
    _keep_seconds(args.shard, results)
    return _report(results)


def _keep_seconds(shard_given: str | None, results: list[tuple[str, int, float]]) -> None:
    """A green unit shard writes its seconds per file to KESTREL2_SECONDS_OUT, for the next run.

    A run of a choice measures its own files alone, or nothing (#6284), so on main its first share
    hands on the seconds it was given: the next run adds up the files of the last green one.
    """
    report = os.environ.get("KESTREL2_SECONDS_OUT")
    if not (shard_given and report and all(rc == 0 for _, rc, _ in results)):
        return
    whole = os.environ.get("KESTREL2_TESTS", "") in ("", WHOLE)
    if whole and (junit := Path(f"{report}.xml")).exists():
        write_seconds(junit, Path(report))
    elif os.environ.get("KESTREL2_GREEN"):
        given = load_weights() if shard_given.startswith("1/") else {}
        Path(report).write_text(json.dumps(given), encoding="utf-8")


def _until_red(steps: list[Step], results: list[tuple[str, int, float]]) -> None:
    """Each step in turn, ended at the first red, naming what was not run (--fast, --changed and
    --ship): 282 of 716 local minutes in two days came after a red (RB-559). The whole check and
    GitHub's run every step, whatever is red."""
    for at, step in enumerate(steps):
        _steps([step], results)
        if any(code for _, code, _ in results) and (left := [name for name, _ in steps[at + 1 :]]):
            print(f"\nstopped at the first red; not run: {', '.join(left)}")
            return


def _steps(steps: list[Step], results: list[tuple[str, int, float]]) -> None:
    for name, command in steps:
        #: A missing directory is not a pass. Until a stage creates its tests, the step
        #: says ABSENT out loud rather than printing nothing and exiting 0.
        target = next((a.partition("::")[0] for a in command if a.startswith("tests/")), None)
        if target is not None and not (ROOT / target).exists():
            print(f"  {name:8} ABSENT  ({target} does not exist yet)")
            continue
        print(f"\n=== {name}")
        if name.startswith(ADDED):
            spent = sum(took for done, _, took in results if done.startswith(ADDED))
            results.append(added(name, command, ADDED_SECONDS - spent))
        else:
            results.append(scenes(command) if name == "scenes" else run(name, command))


def _report(results: list[tuple[str, int, float]]) -> int:
    print("\n--- the check")
    for name, code, seconds in results:
        ended = "not finished" if name.endswith(CUT) else "PASS" if code == 0 else f"FAIL rc={code}"
        print(f"  {name:8} {ended}  {seconds:5.1f}s")
    failed = [name for name, code, _ in results if code != 0]
    print(f"\n{'RED: ' + ', '.join(failed) if failed else 'GREEN'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
