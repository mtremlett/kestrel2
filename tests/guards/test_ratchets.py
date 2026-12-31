"""THE RATCHETS. A number about the code that may fall and never rise, measured against
main on every change, so no session has to keep a count up to date by hand:

- the public definitions in `desk/` and `lab/` with no docstring. A session reading a
  module it did not write learns what a function is for from its docstring, or not at all.
- the whole-file reads in `desk/` and `lab/`: `read_bytes()`, `read_text()`, `readlines()`
  and a bare `read()`. EPON's results file grew to 1.2 GB and the ladder read and parsed
  all of it on every start: 12.8 GB held, the machine swapping, nothing judged for nine
  hours (21 November 2026). A file that grows is read a line at a time. A file that
  cannot grow (a source file, a small marker or config) says why on the same line:
  `# bounded: <why>`; a mark with no reason after it counts.
- the file replaces in `desk/` and `lab/`: `path.replace(new)`, `path.rename(new)`,
  `os.replace` and `os.rename`. On Windows a file replaced while another process reads it
  refuses ("Access denied"): the store's daily files, a grid file and the runner's list on
  16 November (failure pattern 19). Each shared file gets one locked writer; until then a
  new writer reuses an old one, never adds a replace of its own.
- the lines holding a carriage return, in each tracked text file. A commit made with
  Windows line endings rewrites a whole file: #2542 read +908/-857 for a change of +56/-5,
  three files turned to CRLF, its real lines buried and their history lost (28 November 2026).

Approved in the after-first-light queue, 14 November 2026 (docs/DECISIONS.md).
"""

from __future__ import annotations

import ast
import functools
import json
import re
import subprocess
from collections import Counter
from collections.abc import Callable, Sized
from pathlib import Path
from typing import Any

from lab.plan_cards import rendered, rendered_at

ROOT = Path(__file__).resolve().parents[2]
ROOT_DIRS = ("desk", "lab")


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout


def _base() -> str:
    """Main's commit this change starts from. No main to compare with is a failure."""
    return _git("merge-base", "HEAD", "origin/main").strip()


#: what a top-level statement holds: statements, an except's body, a match's cases
BLOCK = (ast.stmt, ast.excepthandler, ast.match_case)


def _undocumented(source: str) -> list[str]:
    """The public functions, classes and methods of public classes with no docstring,
    those under a top-level `if`, `try` or `with` too; never one inside a function."""
    names: list[str] = []
    todo: list[ast.AST] = list(ast.parse(source).body)
    while todo:
        node = todo.pop()
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            todo += [c for c in ast.iter_child_nodes(node) if isinstance(c, BLOCK)]
            continue
        if node.name.startswith("_"):
            continue
        if ast.get_docstring(node) is None:
            names.append(node.name)
        if isinstance(node, ast.ClassDef):
            todo += node.body
    return names


#: what a ratchet counts in one file's source
Measure = Callable[[str], Sized]

#: what reads a whole file into memory at once
WHOLE = frozenset({"read_bytes", "read_text", "readlines"})
#: the same-line reason that a file cannot grow; it must be followed by words
BOUNDED = re.compile(r"#\s*bounded:\s*\S+\s+\S+")


def _whole_reads(source: str) -> list[tuple[int, int]]:
    """Each call that reads a whole file at once, by (line, column), with no reason on
    any of its lines that the file is bounded."""
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return sorted(
        (node.lineno, node.col_offset)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and (node.func.attr in WHOLE or (node.func.attr == "read" and not node.args))
        and not any(
            BOUNDED.search(lines[n - 1])
            for n in range(node.lineno, (node.end_lineno or node.lineno) + 1)
        )
    )


def _count(ref: str, measure: Measure = _undocumented) -> dict[str, int]:
    """Each product file at a commit, with how many things `measure` finds in it."""
    return {path: len(measure(source)) for path, source in _sources(ref).items()}


def _count_tree(measure: Measure = _undocumented) -> dict[str, int]:
    """Each product file in the working tree, as the change stands."""
    return {path: len(measure(source)) for path, source in _sources(None).items()}


def test_undocumented_public_definitions_never_rise() -> None:
    """BLOAT, of a kind no line count sees: code nobody can read without reading all of
    it. A change may document what it touches; it may not add to what is undocumented."""
    before, now = _count(_base()), _count_tree()
    grown = {p: (before.get(p, 0), n) for p, n in now.items() if n > before.get(p, 0)}
    assert sum(now.values()) <= sum(before.values()), (
        f"undocumented public definitions rise from {sum(before.values())} on main to "
        f"{sum(now.values())}; files that grew (main, now): {grown}. Give each new public "
        "function, class and method a docstring saying what it is for."
    )


def test_whole_file_reads_never_rise() -> None:
    """BLOAT, of memory: a file read whole is fine at a kilobyte and fatal at a gigabyte,
    and nothing notices the day it crosses. A change may stream what it touches; it may
    not add a whole-file read of a file that can grow."""
    before, now = _count(_base(), _whole_reads), _count_tree(_whole_reads)
    grown = {p: (before.get(p, 0), n) for p, n in now.items() if n > before.get(p, 0)}
    assert sum(now.values()) <= sum(before.values()), (
        f"whole-file reads rise from {sum(before.values())} on main to {sum(now.values())}; "
        f"files that grew (main, now): {grown}. Read a file that grows a line at a time; "
        "for one that cannot grow, say why on the same line: `# bounded: <why>`."
    )


#: what swaps one file for another: a path's replace or rename, and the os module's
MOVES = frozenset({"replace", "rename"})


def _replaces(source: str) -> list[tuple[int, int]]:
    """Each call that replaces a file, by (line, column): `x.replace(y)` or `x.rename(y)` with
    one argument (a text's replace takes two, a time's takes names), or `os.replace(a, b)`."""
    return sorted(
        (node.lineno, node.col_offset)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in MOVES
        and not node.keywords
        and (
            len(node.args) == 1
            or (isinstance(node.func.value, ast.Name) and node.func.value.id == "os")
        )
    )


def test_file_replaces_never_rise() -> None:
    """A FILE REPLACED WHILE IT IS READ (failure pattern 19; design L16). Windows refuses the
    swap while any reader holds the file, so each new replace is a new place for a live job to
    fail. A change may route a writer through another's; it may not add a replace."""
    before, now = _count(_base(), _replaces), _count_tree(_replaces)
    grown = {p: (before.get(p, 0), n) for p, n in now.items() if n > before.get(p, 0)}
    assert sum(now.values()) <= sum(before.values()), (
        f"file replaces rise from {sum(before.values())} on main to {sum(now.values())}; "
        f"files that grew (main, now): {grown}. Write through the file's existing writer."
    )


#: the smallest function body, in syntax nodes, whose copy counts as a duplicate
DUPLICATE_NODES = 25
#: where a name defined in desk/ or lab/ may be used
USED_IN = ("desk", "lab", "tests", "check.py")
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*").findall
WALKED = ("lab/block_", "lab/judge_rung_", "desk/incidents/")  #: loaded by a folder walk


@functools.cache
def _sources(ref: str | None, dirs: tuple[str, ...] = ROOT_DIRS) -> dict[str, str]:
    """Each Python file under dirs, at a commit, or in the working tree when ref is None (a
    file this change deletes is not there). Read once for every ratchet: a commit's files
    through one `git cat-file --batch`, never a `git show` per file (thousands of process
    starts, 490 s of the PC's guards on 29 Nov), with newlines as a text read gives them."""
    if ref is not None:
        listed = _git("ls-tree", "-r", "--name-only", ref, "--", *dirs).splitlines()
        paths = [p for p in listed if p.endswith(".py")]
        return dict(zip(paths, _blobs(ref, paths), strict=True))
    tracked = _git("ls-files", "--cached", "--others", "--exclude-standard", "--", *dirs)
    files = [ROOT / p for p in tracked.splitlines() if p.endswith(".py")]
    return {
        p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in files if p.exists()
    }


def _blobs(ref: str, paths: list[str]) -> list[str]:
    """Each file's text at a commit, in the order asked, from one git process."""
    out = subprocess.run(  # noqa: S603
        ["git", "cat-file", "--batch"],  # noqa: S607
        cwd=ROOT,
        input="".join(f"{ref}:{p}\n" for p in paths).encode("utf-8"),
        capture_output=True,
        check=True,
    ).stdout
    texts: list[str] = []
    at = 0
    for path in paths:
        end = out.index(b"\n", at)
        header = out[at:end].split()
        assert header[1:2] == [b"blob"], f"git cat-file found no file {ref}:{path}: {header!r}"
        size = int(header[2])
        body = out[end + 1 : end + 1 + size].decode("utf-8")
        texts.append(body.replace("\r\n", "\n").replace("\r", "\n"))
        at = end + 1 + size + 1
    return texts


def _duplicates(sources: dict[str, str]) -> list[str]:
    """Each function whose body, docstring aside, is node for node another's: the second
    and later copies, as path:name. Names, line numbers and the docstring never count."""
    seen: dict[str, str] = {}
    copies: list[str] = []
    for path, source in sorted(sources.items()):
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            body = node.body[1:] if ast.get_docstring(node) is not None else node.body
            if sum(1 for stmt in body for _ in ast.walk(stmt)) < DUPLICATE_NODES:
                continue
            key = "\n".join(ast.dump(s, annotate_fields=False) for s in body)
            if key in seen:
                copies.append(f"{path}:{node.name} (a copy of {seen[key]})")
            else:
                seen[key] = f"{path}:{node.name}"
    return copies


def _top_names(source: str) -> list[str]:
    """The names a module defines at its top level: functions, classes and assignments."""
    names: list[str] = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names.append(node.name)
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names += [t.id for t in targets if isinstance(t, ast.Name)]
    return [n for n in names if not (n.startswith("__") and n.endswith("__"))]


def _unused(ref: str | None) -> list[str]:
    return _unused_in(_sources(ref), _sources(ref, USED_IN))


def _unused_in(product: dict[str, str], written: dict[str, str]) -> list[str]:
    """Each top-level name of product written nowhere but its own definition, in desk/, lab/ or
    check.py: code that nothing runs, as path:name. A test is no use (RB-963): a part only its
    test calls runs in no program. A module a folder walk loads has no caller to name, so
    there a test's word counts."""
    inside = Counter(w for p, s in written.items() if not p.startswith("tests/") for w in WORD(s))
    tested = {w for p, s in written.items() if p.startswith("tests/") for w in WORD(s)}
    return [
        f"{p}:{n}"
        for p, s in sorted(product.items())
        for n in _top_names(s)
        if inside[n] <= 1 and not (n in tested and p.startswith(WALKED))
    ]


def _two_homes(sources: dict[str, str]) -> list[str]:
    """Each home past the first of an UPPER_CASE constant assigned at the top level of two or
    more modules: one fact with two homes (failure pattern 8), as name: path. A third home
    counts again."""
    homes: dict[str, list[str]] = {}
    for path, source in sorted(sources.items()):
        for name in set(_top_names(source)):
            if name.isupper() and len(name) > 1:
                homes.setdefault(name, []).append(path)
    return [f"{n}: {p}" for n, ps in sorted(homes.items()) for p in ps[1:]]


def _never_rise(what: str, before: list[str], now: list[str], fix: str) -> None:
    new = sorted(set(now) - set(before))
    assert len(now) <= len(
        before
    ), f"{what} rise from {len(before)} on main to {len(now)}; new: {new[:10]}. {fix}"


def test_duplicate_function_bodies_never_rise() -> None:
    """BLOAT, the copy: the same body written twice drifts apart the first time one is
    fixed. A change may merge copies; it may not add one."""
    _never_rise(
        "duplicate function bodies",
        _duplicates(_sources(_base())),
        _duplicates(_sources(None)),
        "Call the one that exists instead of writing it again.",
    )


def test_a_definition_only_its_own_test_calls_is_unused() -> None:
    """RB-963: next_send_moment, lab/grid_queue.py and lab/pooled_run.py passed this guard with
    no caller but their tests. Planted: one name only a test writes, one a program writes, and
    one a folder walk loads."""
    planted = {
        "desk/a.py": "def only_tested() -> None: ...\n\n\ndef called() -> None: ...\n",
        "desk/b.py": "from desk.a import called\n\ncalled()\n",
        "lab/block_x.py": "def walked() -> None: ...\n",
        "lab/judge_rung_9.py": "def walked_too() -> None: ...\n",
    }
    tests = {"tests/unit/test_a.py": "only_tested()\ncalled()\nwalked()\nwalked_too()\n"}
    assert _unused_in(planted, planted | tests) == ["desk/a.py:only_tested"]


def test_unused_definitions_never_rise() -> None:
    """BLOAT, the dead: a definition nothing uses still has to be read, kept and moved. A
    change may delete dead code; it may not add a definition that nothing uses."""
    _never_rise(
        "top-level definitions nothing uses",
        _unused(_base()),
        _unused(None),
        "Use it, or delete it: git is the archive.",
    )


#: the module families a folder walk imports by the start of their names: no line names them
FOUND_BY_NAME = (
    "desk/eponymous_",
    "lab/block_",
    "lab/judge_rung_",
    "lab/rung_",
    "lab/search_rule_",
)
#: what imports a module named in a string
LOADERS = frozenset({"__import__", "import_module", "run_module"})


def _module(path: str) -> str:
    """The name a file is imported by: `lab/a.py` is lab.a, a package's `__init__.py` it."""
    return path.removesuffix(".py").removesuffix("/__init__").replace("/", ".")


@functools.cache
def _wiring(path: str, source: str) -> tuple[frozenset[str], bool]:
    """Every name one file imports, with the packages above it (an import statement, or a
    loader called with a literal name; its import of itself is no use of it), and whether it
    has an `if __name__ == "__main__"` block. Parsed once: main's files are mostly the tree's."""
    tree = ast.parse(source)
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            up = path.split("/")[: -node.level] if node.level else []
            home = ".".join([*up, *([node.module] if node.module else [])])
            names += [home, *(f"{home}.{a.name}" for a in node.names)]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            called = getattr(node.func, "attr", getattr(node.func, "id", ""))
            names += [str(node.args[0].value)] if called in LOADERS else []
    found = {".".join(n.split(".")[:i]) for n in names for i in range(1, n.count(".") + 2)}
    command = any(
        isinstance(node, ast.If)
        and {"__name__", "__main__"}
        <= {str(getattr(n, "id", getattr(n, "value", ""))) for n in ast.walk(node.test)}
        for node in tree.body
    )
    return frozenset(found - {_module(path)}), command


def _unwired(files: dict[str, str]) -> list[str]:
    """Each module of desk/ and lab/ that no module there imports, that is no command and no
    folder walk finds, and that only tests import, or nothing does. A command (a `__main__`
    block) may be started by something this cannot see, so it stays out of this guard."""
    product = {p: s for p, s in files.items() if p.split("/")[0] in ROOT_DIRS}
    wired = set().union(*(_wiring(p, s)[0] for p, s in product.items()))
    alone = [
        p
        for p, s in sorted(product.items())
        if _module(p) not in wired and not p.startswith(FOUND_BY_NAME) and not _wiring(p, s)[1]
    ]
    other = set().union(*(_wiring(p, s)[0] for p, s in files.items() if p == "check.py"))
    if other & {_module(p) for p in alone}:
        tests = (_wiring(p, s)[0] for p, s in files.items() if p.startswith("tests/"))
        other -= set().union(*tests)
    return [p for p in alone if _module(p) not in other]


def test_modules_only_tests_use_never_rise() -> None:
    """DONE DECLARED, NEVER READ (failure pattern 42): a module built, proven by its own test
    and run by nothing (desk/lifecycle.py: a closure on a held line was never told). The
    ratchet above counts any second mention of a name as use; this one asks for an import.
    Not seen: a `__main__` module that nothing starts, or one imported and never called."""
    planted = {
        "desk/__init__.py": "",
        "desk/only_tested.py": "X = 1\n",
        "desk/nobody.py": "X = 1\n",
        "desk/day.py": "from desk import a\nimport desk.b\nfrom . import c\n"
        'import lab\n__import__("desk.d")\nif __name__ == "__main__":\n    a.run()\n',
        **{f"desk/{n}.py": "X = 1\n" for n in ("a", "b", "c", "d")},
        "lab/__init__.py": "",
        "lab/block_x.py": "X = 1\n",
        "tests/unit/test_a.py": "from desk import only_tested\n",
    }
    assert _unwired(planted) == ["desk/nobody.py", "desk/only_tested.py"]
    _never_rise(
        "modules of desk/ and lab/ that only tests use",
        _unwired(_sources(_base(), USED_IN)),
        _unwired(_sources(None, USED_IN)),
        "A new module that only its tests use: wire it into the step that should call it, "
        "or do not build it yet.",
    )


def test_constants_with_two_homes_never_rise() -> None:
    """SPRAWL, the second home (failure pattern 8): the same constant name assigned in two
    modules, which then disagree. A change may merge homes; it may not add one."""
    _never_rise(
        "constants defined in two modules",
        _two_homes(_sources(_base())),
        _two_homes(_sources(None)),
        "Import the constant from the one module that owns it (manifest.toml).",
    )


#: a ticked box of docs/PLAN.md, up to the next box or heading; its id from its braces
TICKED = re.compile(r"^- \[x\] .*?(?=^- \[[ x]\] |^#|\Z)", re.MULTILINE | re.DOTALL)
BOX_ID = re.compile(r"\{id: ([a-z0-9-]+)")


def _ticked_with_remains(plan: str) -> list[str]:
    """The ticked boxes whose note still says what remains: a tick its check did not earn."""
    return [
        m.group(1) if (m := BOX_ID.search(box)) else box[:60]
        for box in TICKED.findall(plan)
        if "Remains:" in box
    ]


def test_ticked_boxes_that_say_remains_never_rise() -> None:
    """PROGRESS COUNTED IN ACTIVITY (failure pattern 3): a box ticked while its note says what
    remains (money-simcity-withdrawn-day, 26 November: 'Remains: read the next deep run's
    verdict', and the deep run never gave one) is counted as progress before its check passed.
    A change may untick one or finish what remains; it may not tick another."""
    _never_rise(
        "ticked boxes in docs/PLAN.md whose note says Remains:",
        _ticked_with_remains(rendered_at(ROOT, _base())),
        _ticked_with_remains(rendered(ROOT)),
        "Leave the box unticked until its check passes, or finish what remains and drop the line.",
    )


#: a remainder written as prose: `Remains:`, or `Remains (#640):` with its pull request
REMAINS = re.compile(r"\bRemains(?: \([^)]*\))?:")


def test_the_plans_prose_remainders_never_rise() -> None:
    """NOT ENOUGH CARDS, at its source (8 December: every lane at 0 READY with 74 boxes open).
    The runner hands a box out only while its check fails and ticks it only when its note says
    nothing remains, so work written as `Remains:` in a box is no card: once the box's check
    passes it is neither handed out nor ticked (money-time-gaps, 163 set-aside lines;
    rungs-faults-not-answers shut since 28 November, two boxes waiting after it). What remains
    is its own box with its own failing check. Counted over the whole plan, so a box may be
    unticked with its remainder and a remainder carded; none may be added."""
    before = len(REMAINS.findall(rendered_at(ROOT, _base())))
    plan = rendered(ROOT)
    diff = _git("diff", "-U0", _base(), "--", "docs/PLAN.md", "docs/cards").splitlines()
    new = [n[:99] for n in diff if n[:1] == "+" and REMAINS.search(n)]
    assert len(REMAINS.findall(plan)) <= before, (
        f"remainders written as prose in docs/PLAN.md rise from {before} on main to "
        f"{len(REMAINS.findall(plan))}: {new}. "
        "Give what remains its own box in the lane's book, with its files and a check that "
        "fails on main; the runner then ticks this box when its check passes."
    )


#: a debt of docs/FAILURE_PATTERNS.md: its words, up to the next catch, debt, twin or paragraph
DEBT = re.compile(r"\*Debt:\*(.*?)(?=\*Caught by:\*|\*Debt:\*|\bTwins?\b|\n\n|\Z)", re.DOTALL)
#: what may act on a debt: an open card's id, a test the tree defines, or a runner drive
ACTOR = re.compile(r"[a-z]+-[a-z0-9-]+|\btest_[a-z0-9_]+\b|\bdrive_[a-z0-9_]+\b")
#: an open box of docs/PLAN.md, up to the next box or heading, its id from its braces
OPEN_WORK = re.compile(r"^- \[ \] .*?(?=^- \[[ x]\] |^#|\Z)", re.MULTILINE | re.DOTALL)


def _inside(words: str) -> str:
    """A debt's words up to the bracket that closes the one it was written inside, if any."""
    depth = 0
    for at, char in enumerate(words):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if depth < 0:
            return words[:at]
    return words


def _unnamed_debts(patterns: str, actors: set[str]) -> list[str]:
    """The debts that name no actor: no open card, no test of the tree, no runner drive."""
    return [
        " ".join(words.split())[:70]
        for words in map(_inside, DEBT.findall(patterns))
        if not (set(ACTOR.findall(words)) & actors or "drive_" in words)
    ]


def test_debts_that_name_no_card_or_check_never_rise() -> None:
    """DETECTION NEEDS AN ACTOR (his Fri 11 Dec: every old failure a check that fails on a
    breach). A debt in docs/FAILURE_PATTERNS.md is a known hole; one naming no card and no
    check is a promise nothing keeps (the debts of patterns 9 to 27, 21 of them on 11 Dec,
    lost with the seats that wrote them). Each debt names an open box's id in docs/PLAN.md, a
    test the tree defines, or the runner drive that keeps it; a change may name or close a
    debt, never add one naming nothing."""
    plan = rendered(ROOT)
    actors = {m for box in OPEN_WORK.findall(plan) for m in BOX_ID.findall(box)} | {
        m
        for path in sorted((ROOT / "tests").rglob("*.py"))
        for m in re.findall(r"def (test_\w+)", path.read_text(encoding="utf-8"))
    }
    _never_rise(
        "debts in docs/FAILURE_PATTERNS.md that name no open card, test or runner drive",
        _unnamed_debts(_git("show", f"{_base()}:docs/FAILURE_PATTERNS.md"), actors),
        _unnamed_debts((ROOT / "docs" / "FAILURE_PATTERNS.md").read_text(encoding="utf-8"), actors),
        "Name the open card (its id), the test or the runner drive that acts on the debt.",
    )


#: the carriage return, built from its code so this source never holds the byte it hunts
CR = chr(13)


def _carriage_returns(where: str) -> dict[str, list[int]]:
    """The lines holding a carriage return in each tracked text file at `where` (a commit,
    or `--cached` for the index), judged a line at a time; binary files are skipped."""
    found = subprocess.run(  # noqa: S603
        ["git", "grep", "-I", "-n", "-z", "-o", "-e", CR, where, "--"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    assert found.returncode in (0, 1), f"git grep failed: {found.stderr.decode()}"
    lines: dict[str, list[int]] = {}
    for hit in filter(None, found.stdout.decode("utf-8").split("\n")):
        path, line, _ = hit.split("\0")
        lines.setdefault(path.removeprefix(f"{where}:"), []).append(int(line))
    return lines


def test_no_file_gains_a_line_with_a_carriage_return() -> None:
    """THE WHOLE-FILE REWRITE: a commit made with CRLF shows every line changed, buries the
    real change and loses its history (#2542, 28 November; PLAN commits, 5 December). Every
    tracked text file is judged a line at a time: none may hold more lines with a carriage
    return than on main, so a new one is red by file and line. `.gitattributes` commits LF;
    the files still CRLF on main fall to none as each is set to LF."""
    before = _carriage_returns(_base())
    risen = {
        path: lines
        for path, lines in _carriage_returns("--cached").items()
        if len(lines) > len(before.get(path, []))
    }
    assert not risen, (
        "lines with a carriage return, more than on main: "
        + "; ".join(
            f"{path} {len(before.get(path, []))} on main, {len(lines)} now, lines {lines[:10]}"
            for path, lines in sorted(risen.items())
        )
        + ". Set the file to LF: `git add --renormalize <path>`."
    )


def test_git_commits_lf_and_unions_only_the_append_only_docs() -> None:
    """Two pull requests each appending to DECISIONS left one DIRTY (issue review 505, row
    11): git's own union driver keeps both sides in every merge, the train's included. Never
    PLAN.md: its boxes are edited in place, and a union would keep the old line and the new."""
    rules = [line.split() for line in (ROOT / ".gitattributes").read_text("utf-8").splitlines()]
    assert ["*", "text=auto", "eol=lf"] in rules, "git must commit every text file with LF"
    union = {rule[0] for rule in rules if "merge=union" in rule}
    assert union == {"docs/DECISIONS.md", "docs/SCOREBOARD.md"}, f"union merges: {union}"


#: his name for himself in a ruling's text, assembled so this source is never read as one
_HIS = "h" + "is"
#: a section that quotes or cites his ruling: his ruling, words, yes or approval, his
#: quoted words, or his ruling dated in any month (his 15 Nov, his Thu 3 Dec, his 5 Jan)
RULING = re.compile(
    rf"\b(?:{_HIS}|operator'?s) (?:ruling|words|yes\b|approval|[\"“]"
    r"|(?:[a-z]{3} )?\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b)",
    re.IGNORECASE,
)
#: the line that names a ruling's check, and the three kinds of name it may hold
CHECK_LINE = re.compile(r"^Check:(.*)$", re.MULTILINE)
CHECK_REF = re.compile(r"(tests/[\w/]+\.py)::(test_\w+)|gate: ([a-z0-9-]+)|drive: (\w+)")


def _check_faults(ref: re.Match[str], plan: str) -> str | None:
    """Why one named check does not exist, or None: a test whose file or function is not in
    the tree, or a gate whose box is not in docs/PLAN.md. A drive is outside the repository,
    so its name is taken as written."""
    path, test, gate = ref.group(1), ref.group(2), ref.group(3)
    if gate is not None:
        return None if f"{{id: {gate};" in plan else f"gate: {gate} is no box of docs/PLAN.md"
    if path is None:
        return None
    file = ROOT / path
    if not file.is_file():
        return f"{path} does not exist"
    tree = ast.parse(file.read_text(encoding="utf-8"))
    defined = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    return None if test in defined else f"{path} defines no {test}"


def _rulings(decisions: str, plan: str) -> tuple[list[str], list[str]]:
    """The heading of each `## ` section of docs/DECISIONS.md that cites his ruling and names
    no check that exists, judged one section at a time (failure pattern 1); and every
    `Check:` line's name, in any section, that does not exist."""
    unnamed: list[str] = []
    missing: list[str] = []
    for section in re.split(r"^(?=## )", decisions, flags=re.MULTILINE)[1:]:
        heading = section.splitlines()[0]
        refs = [m for line in CHECK_LINE.findall(section) for m in CHECK_REF.finditer(line)]
        faults = [f for m in refs if (f := _check_faults(m, plan)) is not None]
        missing += [f"{heading}: {f}" for f in faults]
        if RULING.search(section) and len(refs) == len(faults):
            unnamed.append(heading)
    return unnamed, missing


def test_every_new_ruling_names_its_check() -> None:
    """MEMORY IS CODE (canon Part C; agreement G10): a ruling of his kept as prose dies with
    the seat that wrote it. A section of docs/DECISIONS.md that cites his ruling names, on a
    line `Check: <ref>`, what fails on its breach: a test `tests/<file>.py::test_<name>`, a
    runner gate `gate: <box-id>` of docs/PLAN.md, or a runner `drive: <name>`. The rulings
    on main with none may fall, never rise; a new one with none, or a check that does not
    exist, fails."""
    docs = ROOT / "docs"
    before, _ = _rulings(_git("show", f"{_base()}:docs/DECISIONS.md"), rendered_at(ROOT, _base()))
    now, missing = _rulings((docs / "DECISIONS.md").read_text(encoding="utf-8"), rendered(ROOT))
    new = sorted((Counter(now) - Counter(before)).elements())
    assert not missing, f"a Check: names what does not exist: {missing}"
    assert not new and len(now) <= len(before), (
        f"rulings with no named check: {len(before)} on main, {len(now)} now; new: "
        f"{new}. Under the section's text add a line `Check: tests/<file>.py::test_<name>` "
        "(a test that fails if the ruling is broken), `Check: gate: <box-id>` (a docs/PLAN.md "
        "box the runner holds work behind) or `Check: drive: <name>` (a runner drive)."
    )


#: a check switched off on one line: a lint rule, a type error, or coverage left out (G2)
SUPPRESS = re.compile(r"#\s*(noqa\b|type:\s*ignore\b|pragma:\s*no cover\b)")
#: a lint suppression that names its rules and says why after a dash
REASONED = re.compile(r"#\s*noqa:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*\s+-\s*\S")


def _suppressions(source: str) -> list[int]:
    """Each line that switches a check off: `# noqa`, `# type: ignore`, `# pragma: no cover`."""
    return [n for n, line in enumerate(source.splitlines(), 1) if SUPPRESS.search(line)]


def _reasonless(source: str) -> list[int]:
    """Each suppressing line with no reason on it: anything but a noqa naming its rules - why."""
    lines = source.splitlines()
    return [n for n in _suppressions(source) if not REASONED.search(lines[n - 1])]


def test_suppressions_never_rise_and_never_without_a_reason() -> None:
    """G2: A CHECK SWITCHED OFF IS A CHECK NOBODY RUNS. Each `# noqa`, `# type: ignore` or
    `# pragma: no cover` in desk/ and lab/ hides one finding from the gates; a change may remove
    them, never add to them, and the ones without a reason on their line only fall."""
    for measure, what in ((_suppressions, "suppressions"), (_reasonless, "reasonless ones")):
        before, now = _count(_base(), measure), _count_tree(measure)
        grown = {p: (before.get(p, 0), n) for p, n in now.items() if n > before.get(p, 0)}
        assert sum(now.values()) <= sum(before.values()), (
            f"{what} rise from {sum(before.values())} on main to {sum(now.values())}; files "
            f"that grew (main, now): {grown}. Fix the finding instead of switching its check "
            "off; a suppression that must stay names its rules and why: `# noqa: S603 - why`."
        )


#: an open box of the plan a lane may start, from its line to the braces that hold its id
OPEN_BOX = re.compile(r"^\s*- \[ \] (?:(?!^\s*- \[).)*?\{id: [^}]*\}", re.MULTILINE | re.DOTALL)


def _open_boxes(plan: str) -> int:
    """The plan's open boxes a lane may start. A goal (no id) and a card that `waits:` are no
    lane's work yet: counted, they took 11 of 21 places and left five lanes sharing two."""
    return sum("waits:" not in box[box.index("{id: ") :] for box in OPEN_BOX.findall(plan))


#: how far the open-box ceiling may stand over the open boxes: room never kept for new cards
SLACK = 2
#: the cards each lane that runs may have ahead of it (his Tue 29 Dec, the cap raised: DECISIONS)
AHEAD = 18


def test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls() -> None:
    """WORK IN PROGRESS HAS A CEILING (his Tue 8 Dec 11:3x: 'We are adding more cards than we are
    implementing. This is the same trap as before that leads to bloat, sprawl and doom loops').
    docs/PLAN.md's open boxes never pass BUDGET.json's max_open_plan_boxes, and that ceiling rises
    against main only beside his quoted words naming it (his Fri 11 Dec 11:5x: "as a rule, raise it
    when it is justified"): otherwise a new card is paid for by a tick, a merge or a deleted box, so
    finishing outruns carding. Cutting one box into pieces deletes the box it cuts."""
    budget = json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8"))
    ceiling = budget["max_open_plan_boxes"]
    now = _open_boxes(rendered(ROOT))
    assert now <= ceiling, (
        f"docs/PLAN.md holds {now} open boxes over its ceiling of {ceiling} (BUDGET.json "
        "max_open_plan_boxes): finish, merge or delete a box for each one you add"
    )
    was = json.loads(_git("show", f"{_base()}:BUDGET.json")).get("max_open_plan_boxes", ceiling)
    assert ceiling <= was or "max_open_plan_boxes" not in _unquoted_rises(), (
        f"the open-box ceiling rose from {was} on main to {ceiling} with no quote of his: it "
        "rises only beside a docs/DECISIONS.md line 'His words, <date>: \"...\"' naming "
        "max_open_plan_boxes, in the same change"
    )
    stock = AHEAD * sum(slots > 0 for slots in budget["slots_per_lane"].values())
    assert ceiling <= max(now + SLACK, stock), (
        f"the open-box ceiling {ceiling} stands {ceiling - now} over the {now} open boxes: lower "
        f"it to within {SLACK} (his Thu 10 Dec ruling) or to {stock}, {AHEAD} for each lane"
    )


def test_the_open_box_ceiling_never_falls_below_his_cap() -> None:
    """HIS CAP HOLDS (his Fri 18 Dec 09:24:57 UTC "raise the cap", set at AHEAD a running lane;
    12:05 UTC "yes to the guard lock"): a card PR cut it within the hour and the writers starved
    again. BUDGET.json's max_open_plan_boxes never stands under AHEAD cards for each lane that
    runs; only his own words move AHEAD."""
    budget = json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8"))
    stock = AHEAD * sum(slots > 0 for slots in budget["slots_per_lane"].values())
    assert budget["max_open_plan_boxes"] >= stock, (
        f"max_open_plan_boxes is {budget['max_open_plan_boxes']}, under his cap of {stock} "
        f"({AHEAD} a running lane): a card is paid for by a tick, a merge or a deleted box, "
        "never by cutting his cap"
    )


#: the documents every session reads, each under a byte ceiling (O231 (e))
BIG_DOCS = ("docs/PLAN.md", "docs/STATUS.md", "docs/DECISIONS.md")


def test_the_big_documents_stay_under_their_byte_ceilings_and_the_ceilings_only_fall() -> None:
    """EVERY SESSION READS THEM (O231 (e), his Fri 4 Dec 11:4x 'i agree to all of these'): a lane
    session reads docs/PLAN.md whole, and a ticked box is dead weight in every session's context.
    docs/PLAN.md, docs/STATUS.md and docs/DECISIONS.md each stay under BUDGET.json's
    max_bytes_per_doc, and no ceiling rises against main: a document grows only into room another
    change made by cutting it."""
    caps: dict[str, int] = json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8"))[
        "max_bytes_per_doc"
    ]
    assert sorted(caps) == sorted(BIG_DOCS), f"the documents with a byte ceiling: {sorted(caps)}"
    over = {doc: size for doc, cap in caps.items() if (size := (ROOT / doc).stat().st_size) > cap}
    assert not over, (
        f"over their byte ceilings {caps}: {over} (BUDGET.json max_bytes_per_doc). Cut a "
        "settled entry or a ticked box's prose to make room; never raise the ceiling"
    )
    was = json.loads(_git("show", f"{_base()}:BUDGET.json")).get("max_bytes_per_doc", caps)
    risen = {doc: (was[doc], cap) for doc, cap in caps.items() if doc in was and cap > was[doc]}
    assert not risen, f"byte ceilings rose against main (main, now): {risen}: they only fall"


def _numbers(value: Any, path: str = "") -> dict[str, float]:
    """Every number in BUDGET.json by its key path (`slots_per_lane:money`); text and flags none."""
    if isinstance(value, dict):
        return {k: n for key, v in value.items() for k, n in _numbers(v, f"{path}:{key}").items()}
    number = isinstance(value, int | float) and not isinstance(value, bool)
    return {path.lstrip(":"): float(value)} if number else {}


def _unquoted_rises() -> list[str]:
    """Each BUDGET.json number that stands higher than on main with no line this change adds to
    docs/DECISIONS.md that quotes him ("His words ...") and names its key."""
    now = _numbers(json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8")))
    was = _numbers(json.loads(_git("show", f"{_base()}:BUDGET.json")))
    risen = sorted(k for k, n in now.items() if k in was and n > was[k])
    before = set(_git("show", f"{_base()}:docs/DECISIONS.md").splitlines())
    added = [
        line
        for line in (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").splitlines()
        if line not in before and "His words" in line
    ]
    return [k for k in risen if not any(k.rsplit(":", 1)[-1] in line for line in added)]


def test_a_budget_limit_rises_only_beside_his_quoted_words() -> None:
    """LOOSENING IS HIS ALONE (CLAUDE.md), and a sentence did not hold it: lab/'s ceiling rose nine
    times from 15 Nov and the lanes' sessions went from one to three and back in a day (4-week
    review, 10 Dec, R26). A number in BUDGET.json that stands higher than on main is a loosening:
    the same change adds a line to docs/DECISIONS.md that names its key and quotes his words
    ("His words ..."). A number that falls, or a new key, needs nothing."""
    unquoted = _unquoted_rises()
    assert not unquoted, (
        f"BUDGET.json limits rose against main with no quote of his: {unquoted}. Loosening is "
        "his alone: add to docs/DECISIONS.md, in this change, a line 'His words, <date>: \"...\"' "
        "that names the key, or put the number back"
    )
