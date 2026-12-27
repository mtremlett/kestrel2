"""THE STANDING REQUIREMENTS' CHECKS: requirements of his spec no box builds, because each must
simply stay true (FIL-03, GOV-04, LAD-07, OPS-09, OPS-12, TST-01, TST-13, TST-17, UNI-02). Each is
judged by a small function over source text, and each is shown a planted breach beside the real
tree: a check that has never been seen to fail proves nothing (failure pattern 1).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator, Mapping
from pathlib import Path

from test_churn import FIX, _titles
from test_ratchets import _base, _git, _never_rise, _sources

ROOT = Path(__file__).resolve().parents[2]

#: FIL-03: each place the desk halts its own buying, and the emergency it is for (EMG-01: a desk
#: fault, or a market move set in numbers). His own halt, typed at `desk.halt`, is not here.
EMERGENCIES = {
    "desk/book.py 'send path'": "the broker's word, fills and account do not agree",
    "desk/book.py halt.GAP_CALLER": "a stop's sale gapped past the loss limit",
    "desk/day.py halt.GAP_CALLER": "the same gap, found the morning after",
    "desk/command.py PREFLIGHT": "a red check before the open, at any door but the paper one",
    "desk/goflat.py BY": "his go-flat flag appeared",
    "desk/watch.py WATCH": "the market's fall past the crash or black swan figure",
    "desk/watch.py goflat.BY": "a black swan's fall, read twice",
}
_HALTS = {"call": 3, "stop": 4}  #: each way to call a halt, and the place of who calls it
#: OPS-09: the kept files written from more than one module, each through `keep`, and by whom
SHARED = {"stops.csv": ["desk/book_parts2.py", "desk/restop.py"]}
WRITES = frozenset({"keep", "_keep", "add", "write_text", "write_bytes", "open", "replace"})
#: UNI-02: each curated list of lines, and the one module that makes it
LISTS = {
    "LINES": "desk/lines.py",
    "STUDIED": "desk/lines.py",
    "POLLED_LINES": "desk/lines.py",
    "UNIVERSE": "lab/universe.py",
    "WATCHLIST": "lab/universe.py",
}
COUNTS = {("LINES", "lab/worlds.py")}  #: the same word for a number: how many lines a world has
#: OPS-12: what asks the time of day, in Python and in a workflow's shell
CLOCK = frozenset({"hour", "localtime", "strftime"})
SHELL_CLOCK = re.compile(r"\bdate\s+(?:-\S+\s+)*['\"]?\+\S*%[HIkMRT]")
PROOF = re.compile(r"planted|caught|is_refused")
PATTERN = re.compile(r"^(?=\*\*\d+\. )", re.MULTILINE)
NUMBER = re.compile(r"-?\d[\d_]*(?:\.\d+)?")


def _calls(tree: ast.AST) -> Iterator[tuple[ast.Call, str]]:
    """Every call under a node, with the last word of what it calls."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node, getattr(node.func, "attr", getattr(node.func, "id", ""))


def _halters(sources: Mapping[str, str]) -> set[str]:
    """Each call of `halt.call` or `halt.stop`, as its file and who it says is calling; either
    taken from desk.halt by name, where the call would not be seen, is named as well."""
    found = set()
    for path, source in sources.items():
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "desk.halt":
                found |= {f"{path} imports {a.name}" for a in node.names if a.name in _HALTS}
        for call, name in _calls(tree):
            if name in _HALTS and ast.unparse(call.func) == f"halt.{name}":
                by = {k.arg: ast.unparse(k.value) for k in call.keywords}.get("by")
                place = _HALTS[name]
                given = [ast.unparse(a) for a in call.args[place : place + 1]]
                found.add(f"{path} {by or ''.join(given) or 'nobody'}")
    return found


def test_the_desk_halts_its_own_buying_only_for_a_named_emergency() -> None:
    """FIL-03: a new place that halts buying is red until it is written beside its emergency."""
    desk = {
        p: s
        for p, s in _sources(None, ("desk",)).items()
        if not p.startswith("desk/incidents/") and p != "desk/halt.py"
    }
    assert _halters(desk) == set(EMERGENCIES)
    quiet = "from desk import halt\nhalt.stop(root, broker, now, 'three losses', by='mood')\n"
    placed = "from desk import halt\nhalt.call(root, now, 'three losses', MOOD)\n"
    hidden = "from desk.halt import call\n"
    planted = {"desk/a.py": quiet, "desk/b.py": placed, "desk/c.py": hidden}
    assert _halters(planted) == {"desk/a.py 'mood'", "desk/b.py MOOD", "desk/c.py imports call"}


def _files(sources: Mapping[str, str]) -> dict[str, dict[str, str]]:
    """Each constant that is a word of text, by its name and then its module: a file's name."""
    found: dict[str, dict[str, str]] = {}
    for path, source in sources.items():
        for node in (n for n in ast.parse(source).body if isinstance(n, ast.Assign)):
            for target in node.targets:
                pairs = [(target, node.value)]
                if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                    pairs = list(zip(target.elts, node.value.elts, strict=False))
                for name, value in pairs:
                    if isinstance(name, ast.Name) and isinstance(value, ast.Constant):
                        found.setdefault(name.id, {})[path] = str(value.value)
    return found


def _locals(scope: ast.FunctionDef) -> dict[str, set[str]]:
    """The constants each local name of a function was joined from."""
    named: dict[str, set[str]] = {}
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign | ast.NamedExpr):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in (t for t in targets if isinstance(t, ast.Name)):
                named.setdefault(target.id, set()).update(_constants(node.value))
    return named


def _writers(sources: Mapping[str, str]) -> dict[str, list[str]]:
    """Each kept file named by a constant (`stops.csv` by `STOPS`) and the modules that write
    it, the constant read through a local name given it in the same function."""
    files, homes = _files(sources), dict[str, set[str]]()
    for path, source in sources.items():
        for scope in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)):
            named = _locals(scope)
            for where in filter(None, (_written(call, name) for call, name in _calls(scope))):
                local = {n.id for n in ast.walk(where) if isinstance(n, ast.Name)}
                through = set[str]().union(*(named.get(n, set()) for n in local))
                for constant in _constants(where) | through:
                    known = files.get(constant, {})
                    for file in {known[path]} if path in known else set(known.values()):
                        homes.setdefault(file, set()).add(path)
    return {file: sorted(paths) for file, paths in homes.items()}


def _constants(node: ast.AST) -> set[str]:
    """The constants a path is joined from: `STOPS` of `root / book.STOPS`."""
    parts = [n.right for n in ast.walk(node) if isinstance(n, ast.BinOp)]
    return {
        name
        for part in parts
        if (name := getattr(part, "attr", getattr(part, "id", ""))) and name.isupper()
    }


def _written(call: ast.Call, name: str) -> ast.expr | None:
    """The path a call writes, or None when it writes no file."""
    if name not in WRITES:
        return None
    if name in ("keep", "_keep", "add"):
        return call.args[0] if call.args else None
    if not isinstance(call.func, ast.Attribute):
        return None
    if name == "replace":
        return call.args[0] if len(call.args) == 1 else None
    if name == "open":
        mode = call.args[0].value if call.args and isinstance(call.args[0], ast.Constant) else "r"
        return call.func.value if str(mode)[:1] in ("a", "w", "x") else None
    return call.func.value


def test_each_kept_file_of_the_desk_is_written_by_one_module() -> None:
    """OPS-09: one writer a file. A second module that writes one is red until it calls the
    module that owns the file, or the two are named here."""
    found = _writers(_sources(None, ("desk",)))
    assert {"halts.csv", "stops.csv", "soak.csv"} <= set(found) and len(found) > 9
    assert {name: at for name, at in found.items() if len(at) > 1} == SHARED
    owner = "LEDGER = 'a.csv'\n\n\ndef a(root):\n    keep(root / LEDGER, rows)\n"
    second = "def b(root):\n    path = root / book.LEDGER\n    path.open('a').write('x')\n"
    reader = "def c(root):\n    return (root / book.LEDGER).open('r')\n"
    planted = {"desk/a.py": owner, "desk/b.py": second, "desk/c.py": reader}
    assert _writers(planted) == {"a.csv": ["desk/a.py", "desk/b.py"]}


def _list_makers(sources: Mapping[str, str]) -> set[tuple[str, str]]:
    """Each module that gives one of LISTS a value, whole or added to, by name or through the
    module that owns it."""
    return {
        (name, path)
        for path, source in sources.items()
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Name | ast.Attribute) and isinstance(node.ctx, ast.Store)
        if (name := node.id if isinstance(node, ast.Name) else node.attr) in LISTS
    }


def test_each_curated_list_of_lines_has_one_writer() -> None:
    """UNI-02: what the strategies trade is made in one place; a second writer is red."""
    assert _list_makers(_sources(None)) - COUNTS == set(LISTS.items())
    planted = {"lab/a.py": "WATCHLIST = ()\n", "lab/b.py": "universe.UNIVERSE += (line,)\n"}
    assert _list_makers(planted) == {("WATCHLIST", "lab/a.py"), ("UNIVERSE", "lab/b.py")}


def _unrecorded(sources: Mapping[str, str]) -> set[str]:
    """Each module that starts a ladder run by a door that writes no record of its code: the
    pool called outside `ladder_set_epon.pooled`, or `chain.epon` left to its bare default."""
    found = set()
    for path, source in sources.items():
        for call, name in _calls(ast.parse(source)):
            bare = ast.unparse(call.func) == "ladder_pool.run" and path != "lab/ladder_set_epon.py"
            if bare or (name == "epon" and "go" not in {k.arg for k in call.keywords}):
                found.add(path)
    return found


def test_every_ladder_run_goes_through_the_door_that_records_its_code() -> None:
    """LAD-07: the run's record holds the code it ran from, and
    `test_a_ladder_run_writes_its_planned_cells_at_its_start` proves the one door writes it."""
    lab = _sources(None, ("lab",))
    assert sum("pooled(make" in s for s in lab.values()) > 1, "the door is no longer `pooled`"
    assert _unrecorded(lab) == set()
    planted = {"lab/a.py": "ladder_pool.run(home, make)\n", "lab/b.py": "epon(home, bars)\n"}
    assert _unrecorded(planted) == set(planted)


def _clocked(source: str) -> list[int]:
    """The lines of a Python source that ask what time of day it is."""
    return sorted(
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Attribute) and node.attr in CLOCK
    )


def test_no_time_of_day_holds_a_landing_or_the_ladder() -> None:
    """OPS-12: the one clock rule is money's, beside an order's send. The check, its workflows
    and the ladder ask no hour, so none can refuse a landing or a run for one."""
    ladder = {p: s for p, s in _sources(None, ("lab",)).items() if p.startswith("lab/ladder")}
    held = {"check.py": (ROOT / "check.py").read_text(encoding="utf-8")} | ladder
    assert {path: lines for path, s in held.items() if (lines := _clocked(s))} == {}
    flows = sorted((ROOT / ".github").rglob("*.y*ml"))
    assert flows and not [f.name for f in flows if SHELL_CLOCK.search(f.read_text("utf-8"))]
    assert _clocked("import x\nif datetime.now(UTC).hour < 9:\n    sys.exit('too early')\n") == [2]
    assert SHELL_CLOCK.search("run: test $(date -u +%H) -gt 8")


def _toothless(sources: Mapping[str, str]) -> list[str]:
    """The tests that hold no assertion and call nothing in tests/ that does: they pass
    whatever the code answers, unless it raises."""
    calls: dict[str, set[str]] = {}
    tests, biting = [], set()
    for path, source in sources.items():
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.FunctionDef):
                continue
            names = {name for _, name in _calls(node)}
            calls.setdefault(node.name, set()).update(names)
            if names & {"raises", "fail"} or any(
                isinstance(n, ast.Assert | ast.Raise) for n in ast.walk(node)
            ):
                biting.add(node.name)
            if node.name.startswith("test_"):
                tests.append((path, node.name))
    while more := {name for name, into in calls.items() if into & biting} - biting:
        biting |= more
    return [f"{path}::{name}" for path, name in tests if name not in biting]


def test_tests_that_cannot_fail_never_rise() -> None:
    """TST-01: a test that asserts nothing is deleted, never added."""
    _never_rise(
        "tests that assert nothing",
        _toothless(_sources(_base(), ("tests",))),
        _toothless(_sources(None, ("tests",))),
        "Assert what the code must answer, or delete the test.",
    )
    empty = "def test_a():\n    run()\n"
    helped = "def _same(x):\n    assert x\n\n\ndef test_b():\n    _same(run())\n"
    assert _toothless({"tests/a.py": empty, "tests/b.py": helped}) == ["tests/a.py::test_a"]


def _undriven(sources: Mapping[str, str]) -> list[str]:
    """The guards that plant no breach themselves and stand in a file where no test does."""
    found = []
    for path, source in sources.items():
        tests = {
            node.name: ast.unparse(node)
            for node in ast.parse(source).body
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        }
        if not any(PROOF.search(name) for name in tests):
            found += [f"{path}::{name}" for name, body in tests.items() if "planted" not in body]
    return found


def test_guards_never_shown_a_planted_breach_never_rise() -> None:
    """TST-17: a guard is seen red before its green is believed. The old guards driven by hand
    are the count on main; a new one plants its breach in a test of its own file."""
    _never_rise(
        "guards in a file that plants no breach",
        _undriven(_sources(_base(), ("tests/guards",))),
        _undriven(_sources(None, ("tests/guards",))),
        "Plant the breach in the guard, or in a test named for it beside it, and see it named.",
    )
    unproven = "def test_x_never_rises():\n    assert not found()\n"
    proven = unproven + "\n\ndef test_a_planted_x_is_named():\n    assert found(planted)\n"
    assert _undriven({"a.py": unproven, "b.py": proven}) == ["a.py::test_x_never_rises"]


def _uncaught(patterns: str) -> list[str]:
    """The failure patterns whose words name no test, no drive and no open debt."""
    return [
        section[:60]
        for section in PATTERN.split(patterns)[1:]
        if not re.search(r"\btest_\w+|\bdrive_\w+|\ban open debt\b", section)
    ]


def test_failure_patterns_that_name_no_check_never_rise() -> None:
    """TST-13: an incident's pattern is written with the check that catches it (that a named
    test exists is `test_every_rule_names_a_check_that_exists`)."""
    _never_rise(
        "failure patterns that name no check",
        _uncaught(_git("show", f"{_base()}:docs/FAILURE_PATTERNS.md")),
        _uncaught((ROOT / "docs" / "FAILURE_PATTERNS.md").read_text(encoding="utf-8")),
        "Name the test or drive that now fails on it, or say it is an open debt and whose.",
    )
    planted = "**1. The slip.** It broke. Mended.\n\n**2. The gap.** Caught by `test_gap`.\n"
    assert [p[:14] for p in _uncaught(planted)] == ["**1. The slip."]


class _Figures(ast.NodeTransformer):
    """A source with every number and flag made one, and its docstrings gone."""

    def visit_Constant(self, node: ast.Constant) -> ast.Constant:
        figure = isinstance(node.value, bool | int | float)
        text = isinstance(node.value, str) and NUMBER.fullmatch(node.value)
        return ast.Constant(0) if figure or text else node

    def visit_Expr(self, node: ast.Expr) -> ast.AST:
        words = isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        return ast.Pass() if words else self.generic_visit(node)


def _only_figures(was: Mapping[str, str], now: Mapping[str, str]) -> bool:
    """Whether what changed between two sets of sources is numbers and flags alone."""
    if was.keys() != now.keys():
        return False
    changed = [p for p in now if ast.dump(ast.parse(was[p])) != ast.dump(ast.parse(now[p]))]
    shape = {p: [ast.dump(_Figures().visit(ast.parse(s[p]))) for s in (was, now)] for p in changed}
    return bool(changed) and all(one == other for one, other in shape.values())


def test_a_fix_that_only_moves_a_number_or_a_flag_writes_its_ruling() -> None:
    """GOV-04: a threshold or a flag moved is a patch, not a root fix, unless the change also
    writes why that figure is the right one, in docs/DECISIONS.md or its lane's decisions."""
    base = _base()
    touched = _git("diff", "--name-only", "--no-renames", base).splitlines()
    ruled = any(p == "docs/DECISIONS.md" or p.startswith("docs/lanes/") for p in touched)
    if any(FIX.match(t) for t in _titles(base)) and not ruled:
        assert not _only_figures(_sources(base), _sources(None)), (
            "this fix changes only numbers or flags in desk/ and lab/: find the cause (CANON "
            "A2), or write why the new figure is right in the lane's decisions"
        )
    loud = {"desk/a.py": '"""a"""\nMARK = Decimal("0.5")\n\n\ndef a(x):\n    return x > MARK\n'}
    softer = {"desk/a.py": loud["desk/a.py"].replace("0.5", "0.9")}
    mended = {"desk/a.py": loud["desk/a.py"].replace("x > MARK", "abs(x) > MARK")}
    assert _only_figures(loud, softer) and not _only_figures(loud, mended)
    assert not _only_figures(loud, loud) and not _only_figures(loud, loud | {"desk/b.py": ""})
