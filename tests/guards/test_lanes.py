"""THE LANES' GUARDS. Three lanes of unattended sessions build the desk side by side
(docs/PLAN.md). A rule in a session's prompt is a rule a confused session can break, so
these refuse it in the check, on GitHub, before anything merges:

- a lane's branch (named `lane/<lane>-...` by the runner: money, paper, data, grid,
  rungs) may change only its own lane's files (its decisions in `docs/lanes/<lane>.md`
  among them), its decisions in `docs/DECISIONS.md`, and add its own modules to its own
  manifest file, `manifest/<lane>.toml`, or remove the line of one it owned on main (folding
  it away, R-RUNGS-29); `manifest.toml` itself and another lane's file are refused; a
  branch naming a lane the manifest does not know fails;
- no branch grows `desk/` and `lab/` together by more than 300 lines in one change;
- each lane runs one session, one card at a time (`BUDGET.json`, never rising), so a session
  may change any file its lane owns: the lane wall is the gate, and no card's file list is.
  The per-card claim, guessed before the work was read, stopped about 22% of runs (8 Dec);
- a lane's pull request holds code and tests only: the plan, the status and the scoreboard
  are written by the runner alone (its `runner/` branches, and a seat's `coord/` or `ops/`),
  which ticks a box when its check passes on main, so no two landings edit one document;
- every `{id: ...; files: ...; after: ...; waits: ...; check: ...}` note on a book's box
  parses, its id is unique, each `after` names a box that exists, and each `waits` is a
  request number, a date or `operator` beside the hard line it waits for (his Thu 10 Dec:
  "you must run unattended"), so the runner can hand boxes out and hold back the rest;
  every open box of a lane's book names its `check:`, the test that proves it;
- every new box names `goal: FL`, `goal: AG` or `goal: enabler`, and enablers are never over
  half of a lane's open boxes once it has two (O492 c).

Ruled 13 November 2026; the one-card setup, his go, 8 December 2026 (docs/DECISIONS.md).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Iterable
from fnmatch import fnmatch
from pathlib import Path

import pytest
from test_guards import _budget, manifest

ROOT = Path(__file__).resolve().parents[2]
LANE_BRANCH = re.compile(r"lane/([a-z]+)-")  #: every lane branch; an unknown lane fails
MODULE = re.compile(r'"([^"]+)" = ".*"')
#: The runner's documents: it ticks a box when its check passes on main, and no lane writes them.
LEDGERS = ("docs/PLAN.md", "docs/STATUS.md", "docs/SCOREBOARD.md")
#: Whose a ledger is, is not the lane wall's question; every lane writes its decisions here.
SHARED = (*LEDGERS, "docs/DECISIONS.md")
#: the recorded halting days pass beside any lane's claim (RB-842, his yes 29 Dec, O904)
HALTING_RECORD = "lab/halting_replays.json"
MAX_NET_PRODUCT_LINES = 300
NOTE = re.compile(r"\{((?:id|outcome|files|after|waits|check|evidence|goal):[^{}]*)\}")
KEYS = ("id", "outcome", "files", "after", "waits", "check", "evidence", "goal")
#: what a new card's note says of it too (O909, 29 Dec), each a value of its kind: the runner
#: writes one its writer left out
SAID = {
    "row": re.compile(r"RB-\d+|none"),
    "priority": re.compile(r"urgent|high|medium|low|normal"),
    "risk": re.compile(r"money|guard|code|docs"),
    "size": re.compile(r"[SML]"),
    "model": re.compile(r"haiku|sonnet|opus"),
}
#: the goal a box serves, its value exactly one of these: a number's own work, or work enabling it
GOALS = ("FL", "AG", "enabler")
#: the two numbers a box may serve (his ruling, Thu 10 Dec): FIRST-LIGHT or the A-GATE
OUTCOMES = ("fl", "ag")
#: why a new card exists: his spec's requirement, a request, his words by date, or a red record
EVIDENCE = re.compile(
    r"[A-Z]{2,4}-\d{2}|R-[A-Z]+-\d+|his-\d{4}-\d\d-\d\d|(?:records|job|ladder|check)-[a-z0-9-]+"
)
ID = re.compile(r"[a-z]+-[a-z0-9-]+")
#: what a box may wait on outside its lane: a request, a date, or the operator for a hard line
HARD_WAITS = ("going-live", "credentials", "spend", "delete", "loosen")  #: CLAUDE.md's hard lines
WAIT = re.compile(r"R-[A-Z]+-\d+|\d{4}-\d\d-\d\d|operator|" + "|".join(HARD_WAITS))
BOX = re.compile(r"^- \[[ x]\] (.*(?:\n[ \t]+\S.*)*)", re.MULTILINE)  #: a box, wrapped lines too
#: a lane book's item at any depth, its wrapped lines (never a nested box's) read with it
ITEM = re.compile(r"^([ \t]*)- \[([ x])\] (.*(?:\n[ \t]+(?!- \[)\S.*)*)", re.MULTILINE)
#: a check is a pytest node id: a test file under tests/ and its test function; a RUNNER box's,
#: a drive of the runner's drives folder (the runner runs it; this repository cannot)
CHECK = re.compile(r"tests/[a-z0-9_/]+\.py::test_[a-z0-9_]+|drives:drive_[a-z0-9_]+\.py")
#: the three parts of a new card, in words that outlive the code
CARD_PARTS = ("Must be true:", "Seen failing:", "Done when:")
RUNNER = "runner"  #: the lane whose boxes change the runner, never a file of this repository
OUTSIDE = ("runner:", "drives:")  #: a RUNNER box's files: the runner's repository and its drives


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout


def _branch() -> str:
    """The branch under test: GitHub names it for a pull request, then for a push."""
    for name in ("GITHUB_HEAD_REF", "GITHUB_REF_NAME"):
        if os.environ.get(name, "").strip():
            return os.environ[name].strip()
    return _git("rev-parse", "--abbrev-ref", "HEAD").strip()


def _plan(at: str = "") -> str:
    """The whole plan, its cards in place, now or at a commit. Imported here and not above: the
    runner loads this file from a folder of guards alone (its ready.py) to ask whose a file is."""
    from lab.plan_cards import rendered, rendered_at

    return rendered_at(ROOT, at) if at else rendered(ROOT)


def _changes() -> dict[str, tuple[int, int]]:
    """Each file this branch changes against main, with its lines added and removed. No
    main to compare with is a failure, never a pass."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    changed: dict[str, tuple[int, int]] = {}
    for row in _git("diff", "--numstat", "--no-renames", base).splitlines():
        added, removed, path = row.split("\t")
        changed[path] = (
            int(added or 0) if added != "-" else 0,
            int(removed) if removed != "-" else 0,
        )
    return changed


def _owned(lane: str, at: str = "") -> list[str]:
    """A lane's files: its modules (those in manifest/<lane>.toml), their unit tests, its own
    decisions (docs/lanes/<lane>.md) and what manifest.toml's [lanes] table adds; read from
    the commit `at` when given (main's, so a module the lane folds away is still its own),
    else from the working tree. Its manifest file is its own only through the line check."""
    spec = manifest(at)
    lanes = spec["lanes"]
    assert lane in lanes, f"no lane called {lane!r} in manifest.toml's [lanes]: {sorted(lanes)}"
    patterns: list[str] = []
    for module in sorted(m for m, owner in spec["owner"].items() if owner == lane):
        stem = Path(module).stem
        prefix = "test_lab_" if module.startswith("lab/") else "test_"
        patterns += [module, f"tests/unit/{prefix}{stem}.py", f"tests/unit/{prefix}{stem}_*.py"]
    return [*patterns, f"docs/lanes/{lane}.md", *lanes[lane]]


def _module_lines_only(fragment: str, base: str) -> list[str]:
    """A lane may only add or remove module lines in its own manifest file (registering one,
    or folding one away, R-RUNGS-29, his yes 22 Nov); any other edit is refused. Its lines are
    its modules by where they sit, and a module another lane lists fails the loader."""
    wrong = []
    for line in _git("diff", "-U0", base, "--", fragment).splitlines():
        if not line.startswith(("+", "-")) or line.startswith(("+++", "---")) or line in "+-":
            continue  # only the lines added or removed, not git's headers
        if not MODULE.fullmatch(line[1:].strip()):
            wrong.append(line)
    return wrong


def test_a_lane_changes_only_its_own_files() -> None:
    """SPRAWL, across lanes. With every permission granted, a confused run could edit
    another lane's code, a guard, or the runner's prompt. The check refuses it."""
    lane = LANE_BRANCH.match(_branch())
    if lane is None:
        return  # not a lane's branch: a session the operator started, under his eye
    base = _git("merge-base", "HEAD", "origin/main").strip()
    owned, was, fragment = _owned(lane[1]), _owned(lane[1], base), f"manifest/{lane[1]}.toml"
    foreign = sorted(
        path
        for path in _changes()
        if path not in SHARED
        and path not in (fragment, HALTING_RECORD)
        and not any(fnmatch(path, p) for p in (*owned, *was))
    )
    assert not foreign, (
        f"the {lane[1]} lane may not change {foreign}: another lane's, or no lane's "
        "(manifest/). Say the need in your pull request's description instead."
    )
    if fragment in _changes():
        wrong = _module_lines_only(fragment, base)
        assert not wrong, f"the {lane[1]} lane may only register or fold away modules: {wrong}"


@pytest.mark.parametrize("lane", sorted(manifest()["lanes"]))
def test_the_halting_record_passes_beside_any_lanes_claim(
    lane: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(globals(), "_branch", lambda: f"lane/{lane}-x")
    monkeypatch.setitem(globals(), "_changes", lambda: {"lab/halting_replays.json": (1, 1)})
    test_a_lane_changes_only_its_own_files()


@pytest.mark.parametrize("other", ["lab/halting_replay.py", "lab/halting_replays.json.bak"])
def test_the_halting_record_lets_no_other_file_through(
    other: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    lanes = [n for n in manifest()["lanes"] if not any(fnmatch(other, p) for p in _owned(n))]
    assert lanes
    changed = {"lab/halting_replays.json": (1, 1), other: (1, 1)}
    monkeypatch.setitem(globals(), "_changes", lambda: changed)
    for lane in lanes:
        monkeypatch.setitem(globals(), "_branch", lambda lane=lane: f"lane/{lane}-x")
        with pytest.raises(AssertionError) as refused:
            test_a_lane_changes_only_its_own_files()
        assert f"may not change ['{other}']" in str(refused.value)


def _settled(changed: Iterable[str], kept: dict[str, dict[str, str]]) -> list[str]:
    """The changed strategy rows (`lab/cards/<id>.toml`) that `lab/cards_frozen.toml` holds as
    frozen or as confirmed by a second reader."""
    held = {f"lab/cards/{name}.toml" for part in ("rows", "confirmed") for name in kept[part]}
    return sorted(held & set(changed))


def test_a_lane_never_changes_a_frozen_or_confirmed_row() -> None:
    """RB-869, 26 Dec: a lane adds strategy rows, a file each. A row frozen for judging or
    confirmed by a second reader on main stays as it was read: changed after its result it would be
    a new try, so a lane's branch may not touch or remove it."""
    planted = {"rows": {"g1": "mark"}, "confirmed": {"g1": "sum", "g2": "sum"}}
    assert _settled(["lab/cards/g1.toml", "lab/cards/g2.toml"], planted) == [
        "lab/cards/g1.toml",
        "lab/cards/g2.toml",
    ]
    assert not _settled(["lab/cards/g3.toml", "lab/spec.py"], planted)  # a new row passes
    base = _git("merge-base", "HEAD", "origin/main").strip()
    kept = tomllib.loads(_git("show", f"{base}:lab/cards_frozen.toml"))
    assert kept["rows"], "the frozen batch could not be read"
    if LANE_BRANCH.match(_branch()) is None:
        return  # not a lane's branch: a batch is frozen by a seat, under its own ruling
    wrong = _settled(_changes(), kept)
    assert not wrong, f"rows already frozen or confirmed, never changed by a lane: {wrong}"


def test_no_change_grows_the_product_by_more_than_300_lines() -> None:
    """BLOAT, per change. The phase ceiling caps the total; this caps the step, so a big
    change is split into pieces each with its own test and review."""
    net = sum(
        added - removed
        for path, (added, removed) in _changes().items()
        if path.startswith(("desk/", "lab/"))
    )
    assert net <= MAX_NET_PRODUCT_LINES, (
        f"this change adds {net} net lines to desk/ and lab/; at most "
        f"{MAX_NET_PRODUCT_LINES} at once. Split it."
    )


def test_a_lane_pull_request_changes_no_plan_status_or_scoreboard() -> None:
    """EVERY LANDING EDITED ONE FILE (his go, 8 Dec: up to 44 pull requests queued, every one
    editing docs/PLAN.md, so each landing made the rest stale). A lane's pull request holds
    code and tests only; its description's `Ticks:` line names its box, and the runner ticks it
    when its check passes on main. A seat's branch (`coord/`, `ops/`) and the runner's own
    (`runner/`) are no lane's, and write the ledgers."""
    branch = _branch()
    if LANE_BRANCH.match(branch) is None:
        return
    ledgers = sorted(path for path in _changes() if path in LEDGERS)
    assert not ledgers, (
        f"the lane branch {branch} changes {ledgers}: the runner alone writes them. Put "
        "`Ticks: <box id>` and what you found and did not fix in the pull request's description."
    )


def test_each_lane_runs_one_session() -> None:
    """AT MOST ONE SESSION A LANE, NONE WHEN STOOD DOWN (his Thu 10 Dec 'Yes, build it': only the
    bottleneck gets work). Two numbers are built for, FIRST-LIGHT and the A-GATE; a lane off that
    path is stood down at 0 and spends no tokens. A second session in a lane is a loosened guard.
    RUNGS ran two until the five checks landed (his Sat 12 Dec "Yes, run two"), and runs two again
    for PLUMB's cards 3 and 5 beside cards 1 and 2, files apart (his Fri 18 Dec "yes to a second
    RUNGS session for cards 3 and 5"), back to one once both land. RUNGS runs three until the
    ladder first runs lab.judge (his Sat 19 Dec "give RUNGS a third slot until the ladder runs")."""
    slots: dict[str, int] = _budget()["slots_per_lane"]
    lanes = sorted(manifest()["lanes"])
    assert sorted(slots) == lanes, f"BUDGET.json's slots_per_lane names {sorted(slots)}: {lanes}"
    ruled = dict.fromkeys(("rungs", "money", "paper", "data", "grid"), 4)  # his 25 Dec: DECISIONS
    many = {lane: n for lane, n in slots.items() if not 0 <= n <= ruled.get(lane, 1)}
    assert not many, f"a lane runs one session at most, none when stood down: {many}"


def _notes(plan: str) -> list[dict[str, list[str]]]:
    """Every runner note on a box of a book: {id: x; files: a, b; after: y}. Only a box's
    own text (its wrapped lines included) is read, as the runner reads it; prose may show
    a note as an example."""
    notes = []
    for note in (n for box in BOX.findall(plan) for n in NOTE.findall(" ".join(box.split()))):
        fields: dict[str, list[str]] = {}
        for part in note.split(";"):
            key, sep, value = part.partition(":")
            assert sep and key.strip() in (*KEYS, *SAID), f"bad note {{{note}}}"
            fields[key.strip()] = [v.strip() for v in value.split(",") if v.strip()]
        assert len(fields.get("id", [])) == 1 and ID.fullmatch(
            fields["id"][0]
        ), f"a note needs one id like money-kill: {{{note}}}"
        assert fields.get("files"), f"a note names the files its box changes: {{{note}}}"
        bad = [w for w in fields.get("waits", []) if not WAIT.fullmatch(w)]
        assert not bad, f"a box waits on a request, a date or operator, not {bad}: {{{note}}}"
        odd = [c for c in fields.get("check", []) if not CHECK.fullmatch(c)]
        assert not odd, f"a check is a test id, tests/<file>.py::test_<name>, not {odd}: {{{note}}}"
        told = {k: fields[k] for k in SAID if k in fields}
        wrong = [k for k, v in told.items() if not v or not all(map(SAID[k].fullmatch, v))]
        assert not wrong, f"not a value of {wrong}: {{{note}}}"
        goal = fields.get("goal")
        assert goal is None or goal in [[g] for g in GOALS], f"a goal is one of {GOALS}: {{{note}}}"
        notes.append(fields)
    return notes


def test_a_cards_note_says_its_row_and_its_size_in_known_words_alone() -> None:
    """O909, 30 Dec: the runner wrote five more fields into each new card's note, this test
    knew none of them, and no card of any lane could land for four hours."""
    note = "- [ ] A box {id: money-x; files: desk/x.py; row: RB-12; priority: urgent; risk: money"
    said = _notes(f"{note};\n  size: S; model: haiku}}\n")
    assert (said[0]["row"], said[0]["model"]) == (["RB-12"], ["haiku"])
    for bad in ("size: huge", "model: gpt", "size:", "colour: red"):
        with pytest.raises(AssertionError):
            _notes(f"{note}; {bad}}}\n")


def test_the_books_notes_can_be_handed_out() -> None:
    """A box the runner cannot read, or one waiting for a box that does not exist, would
    sit unworked with nobody told. Each note parses, each id is unique, and each `after`
    names an id in the plan."""
    notes = _notes(_plan())
    alone = [
        n["id"][0]
        for n in notes
        if ("operator" in (on := n.get("waits", []))) != any(w in HARD_WAITS for w in on)
    ]
    assert not alone, f"a box waits on the operator only beside a hard line, {HARD_WAITS}: {alone}"
    ids = [n["id"][0] for n in notes]
    twice = sorted({i for i in ids if ids.count(i) > 1})
    assert not twice, f"two boxes share the ids {twice}"
    missing = sorted({a for n in notes for a in n.get("after", []) if a not in ids})
    assert not missing, f"boxes wait for ids no box has: {missing}"
    after = {n["id"][0]: n.get("after", []) for n in notes}
    for start in after:
        seen, todo = set(), list(after[start])
        while todo:
            box = todo.pop()
            assert box != start, f"{start} waits, through its afters, for itself"
            if box not in seen:
                seen.add(box)
                todo += after.get(box, [])


def test_every_open_request_has_its_own_box() -> None:
    """A request written inside another's line rides that line's box: the runner reads one
    request per `- [ ]` line, so a run-on is handed out as met or never (failure pattern 22).
    Each `R-X-n (later` or `(blocking` in STATUS opens its own line."""
    text = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    asks = re.compile(r"R-[A-Z]+-\d+ \((?:later|blocking)")
    loose = [
        m[0]
        for ln in text.splitlines()
        for m in asks.finditer(ln)
        if not re.match(r"- \[[ x]\] $", ln[: m.start()])
    ]
    assert not loose, f"requests inside another's line; give each its own `- [ ]` line: {loose}"


def _open_work(plan: str, mark: str = " ") -> dict[str, list[str]]:
    """Each lane's open boxes (mark "x": its ticked ones), as the runner reads its books
    (`slots.boxes`): every item under `### The <lane> lane's book` up to the next heading, at
    any depth, its wrapped lines joined; a box with boxes under it is an umbrella, not work."""
    work: dict[str, list[str]] = {}
    for book in re.finditer(r"^### The ([a-z]+) lane's book.*$", plan, re.MULTILINE):
        rest = plan[book.end() :]
        end = re.search(r"^##", rest, re.MULTILINE)
        items = list(ITEM.finditer(rest[: end.start()] if end else rest))
        work[book[1]] = [
            " ".join(item[3].split())
            for item, after in zip(items, [*items[1:], None], strict=True)
            if item[2] == mark and not (after and len(after[1]) > len(item[1]))
        ]
    return work


def _box_fields(text: str) -> dict[str, list[str]]:
    """A box's note as its fields, each a list of values; {} for a box with no note."""
    note = NOTE.search(text)
    parts = (p.partition(":") for p in note[1].split(";")) if note else ()
    return {k.strip(): [v.strip() for v in vals.split(",") if v.strip()] for k, _, vals in parts}


def test_every_open_box_names_its_check() -> None:
    """THE BOX IS THE CARD (the operator's 'Yes, all of it', 27 Nov). The runner runs an open
    box's `check:` on main before it spends a session: green is a tick, never a hand-out. A
    box with no check is work nobody can prove done, handed out again and again (failure
    patterns 12 and 22). The check is a test id the box's own files may hold, so the session
    can write it."""
    plan = _plan()
    unproven = []
    for lane, boxes in _open_work(plan).items():
        for text in boxes:
            fields = _box_fields(text)
            checks, files = fields.get("check", []), fields.get("files", [])
            outside = [c for c in checks if not any(fnmatch(c.split("::")[0], f) for f in files)]
            if not checks or outside:
                unproven.append(f"{lane}: {(fields.get('id') or [text[:60]])[0]} {outside or ''}")
    assert not unproven, (
        "every open box of a lane's book names `check: tests/<file>.py::test_<name>` in its "
        "note, the test that proves it, in a file the box may change (a test it will write is "
        f"named before it exists): {unproven}"
    )


def test_no_open_box_hides_outside_its_lanes_book() -> None:
    """A box the runner cannot see is never handed out. A lane's book ends at its next `##`,
    so a `####` inside it (5 Dec, O314) cut off 12 RUNGS boxes: the runner said 'nothing in
    its book' all night. Every open box with a note sits in a lane's book, as the runner reads."""
    plan = _plan()
    seen = {
        n[1] for boxes in _open_work(plan).values() for text in boxes if (n := NOTE.search(text))
    }
    hidden = [
        (_box_fields(" ".join(m[3].split())).get("id") or ["?"])[0]
        for m in ITEM.finditer(plan)
        if m[2] == " " and (note := NOTE.search(" ".join(m[3].split()))) and note[1] not in seen
    ]
    assert not hidden, f"open boxes outside every lane's book (a heading cuts it short?): {hidden}"


def test_every_ticked_box_names_a_test_that_exists() -> None:
    """A TICK IS ITS CHECK (chat 326, 28 Nov): a ticked box's `check:` names a test function
    this tree defines. paper-collect-callers (#2498) and paper-running-move (#2502) were ticked
    naming tests no file held, so money-time-gaps and money-small, waiting on them, would
    start on work nobody proved (failure pattern 3). A drives: check is the runner's to run."""
    plan = _plan()
    missing = []
    for lane, boxes in _open_work(plan, "x").items():
        for text in boxes:
            fields = _box_fields(text)
            for check in (c for c in fields.get("check", []) if c.startswith("tests/")):
                path, _, name = check.partition("::")
                source = (
                    (ROOT / path).read_text(encoding="utf-8") if (ROOT / path).is_file() else ""
                )
                if not re.search(rf"^\s*(?:async )?def {re.escape(name)}\(", source, re.MULTILINE):
                    missing.append(f"{lane}: {(fields.get('id') or ['?'])[0]} {check}")
    assert (
        not missing
    ), f"a ticked box's check is a test this tree defines; untick or write it: {missing}"


def test_a_runner_box_changes_only_the_runner_and_a_box_elsewhere_never_does() -> None:
    """THE RUNNER LANE'S BOOK (design item 8, O113: the runner hands out its own work, so the
    build needs no seat to start builders). A RUNNER box names only `runner:` and `drives:`
    files and a `drives:` drive as its check, which the runner runs; a lane box of this
    repository names neither, and its check stays a test this repository runs."""
    wrong = []
    for lane, boxes in _open_work(_plan()).items():
        for text in boxes:
            fields = _box_fields(text)
            name = (fields.get("id") or [text[:60]])[0]
            ours = [*fields.get("files", []), *fields.get("check", [])]
            if lane == RUNNER:
                wrong += [f"{lane}: {name} names {p}" for p in ours if not p.startswith(OUTSIDE)]
                if not any(c.startswith("drives:") for c in fields.get("check", [])):
                    wrong.append(f"{lane}: {name} names no drives: check")
            else:
                wrong += [f"{lane}: {name} names {p}" for p in ours if p.startswith(OUTSIDE)]
    assert not wrong, (
        "a RUNNER box names only runner:/drives: files and a drives: check; a box of any "
        f"other lane names none of them: {wrong}"
    )


def test_every_open_box_names_only_files_its_lane_may_change() -> None:
    """A CARD ITS SESSION CAN FINISH (4-week review, 10 Dec: 147 of 174 lane runs with no pull
    request, 3-10 Dec, ended BLOCKED on a file outside the lane; failure pattern 21). Before a
    session is spent, each open box of a lane's book names only files that lane may change
    (`test_a_lane_changes_only_its_own_files`'s wall); a file not yet made is named only by a
    box that also names its lane's manifest file, where it is registered first (canon A4), or
    comes after the box that does. The test it is `check:`ed by is one of those files (GRID, 12 Dec
    20:06: "the fix is in a test file my lane doesn't own")."""
    wrong = []
    for lane, boxes in _open_work(_plan()).items():
        if lane == RUNNER:
            continue
        owned, fragment = _owned(lane), f"manifest/{lane}.toml"
        named = {f.get("id", [""])[0]: f.get("files", []) for f in map(_box_fields, boxes)}
        for text in boxes:
            fields = _box_fields(text)
            before = (p for a in fields.get("after", []) for p in named.get(a, []))
            tests = (c.split("::")[0] for c in fields.get("check", []) if not c.startswith(OUTSIDE))
            files = [*fields.get("files", []), *before, *tests]
            wrong += [
                f"{lane}: {(fields.get('id') or [text[:60]])[0]} names {path}"
                for path in files
                if path not in SHARED
                and path != fragment
                and not any(fnmatch(path, p) for p in owned)
                and ((ROOT / path).exists() or fragment not in files)
            ]
    assert not wrong, (
        "open boxes naming files their lane may not change, so their session cannot finish "
        f"(move the box to the lane that owns the file, or register a new module first): {wrong}"
    )


def _checks(plan: str) -> dict[str, list[str]]:
    """Each open lane box's id with the tests its note names (a RUNNER box's drive is run by
    the runner's pre-flight, never here)."""
    fields = (_box_fields(text) for boxes in _open_work(plan).values() for text in boxes)
    return {
        f["id"][0]: [c for c in f.get("check", []) if not c.startswith(OUTSIDE)]
        for f in fields
        if f.get("id")
    }


def _passes_at(base: str, check: str) -> bool:
    """Whether `check` is a test at the commit `base` that passes there, run in a scratch
    worktree of that commit. A test not yet written at `base` cannot pass there."""
    path, name = check.split("::")
    if path not in _git("ls-tree", "-r", "--name-only", base, "--", path).split():
        return False
    if not re.search(rf"^def {name}\(", _git("show", f"{base}:{path}"), re.MULTILINE):
        return False
    with tempfile.TemporaryDirectory() as scratch:
        tree = str(Path(scratch) / "main")
        _git("worktree", "add", "--detach", tree, base)
        try:
            run = subprocess.run(  # noqa: S603
                [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", check],
                cwd=tree,
                capture_output=True,
                check=False,  # its exit code is the answer
            )
        finally:
            _git("worktree", "remove", "--force", tree)
    return run.returncode == 0


def test_a_box_opened_here_fails_its_check_on_main() -> None:
    """A BOX OPENED ALREADY MET is busy work: pre-flight ticks it at once, or a session finds
    nothing to do (20 of 27 Nov's runs). Every check this change gives an open box, new or
    changed, must not pass on main: a test not yet written, or one that fails there. The
    runner calls this on a branch that opens boxes, before the train."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    was = _checks(_plan(base))
    now = _checks(_plan())
    opened = sorted(
        (box, c) for box, checks in now.items() for c in checks if c not in was.get(box, [])
    )
    met = [f"{box}: {check}" for box, check in opened if _passes_at(base, check)]
    assert not met, (
        f"boxes opened already met on main: {met}. Tick a met box instead; an open box's "
        "check names the test its work will make pass."
    )


def test_every_open_box_names_its_outcome_and_a_new_one_its_evidence() -> None:
    """ONLY THE BOTTLENECK GETS WORK (his Thu 10 Dec ruling, Theory of Constraints). Every open box
    of a lane's book serves FIRST-LIGHT or the A-GATE, `outcome: fl` or `outcome: ag`, so no card
    is written for activity (failure pattern 3). Every open box, old or new, also names `evidence:`,
    why it exists: a requirement of his spec the next outcome step needs (LAD-03, R-RUNGS-57), his
    words by date (his-2026-12-10), or a red record (records-, job-, ladder-, check-<id>); seven
    older MONEY boxes passed with none while only new ones were asked (4-week review, 10 Dec). Its
    id starts with its book's lane. No reason, no card: the machine never writes its own supply."""
    plan = _plan()
    aimless, unproved, astray = [], [], []
    for lane, boxes in _open_work(plan).items():
        for text in boxes:
            fields = _box_fields(text)
            name = f"{lane}: {(fields.get('id') or [text[:60]])[0]}"
            if not (fields.get("id") or [""])[0].startswith(f"{lane}-"):
                astray.append(name)
            if fields.get("outcome", []) not in [[o] for o in OUTCOMES]:
                aimless.append(name)
            elif not any(EVIDENCE.fullmatch(e) for e in fields.get("evidence", [])):
                unproved.append(name)
    assert not aimless, f"open boxes serving neither FIRST-LIGHT nor the A-GATE: {aimless}"
    assert (
        not unproved
    ), f"open boxes whose `evidence:` names no requirement, words or record: {unproved}"
    assert not astray, f"open boxes whose id does not start with their book's lane: {astray}"


def _stale_to_be(text: str) -> list[str]:
    """What a new card's words lack, or quote that will go stale: the note names the files."""
    prose = NOTE.sub("", text)
    lacks = [part for part in CARD_PARTS if part not in prose]
    quoted = re.findall(r"`[^`]*`|[\w/]+\.py\b[:\d]*|\(:\d+", prose)
    return lacks + quoted


def test_a_new_card_says_what_must_be_true_its_failure_and_its_test_and_quotes_no_code() -> None:
    """A CARD THAT CANNOT GO STALE (his Sun 13 Dec: "A card should say what must be true, the
    failure that proves it's needed, and the test that will show it's done"). One written that
    morning asked for a fault that was not there; others named lines since moved. Each card new
    in this change holds the three parts in words and quotes no code, file or line outside its
    note, whose `files:` and `check:` are held to main by the guards above."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    was = set(re.findall(r"\{id: ([a-z0-9-]+)", _plan(base)))
    plan = _plan()
    poor = {
        name: wrong
        for boxes in _open_work(plan).values()
        for text in boxes
        if (name := (_box_fields(text).get("id") or [text[:60]])[0]) not in was
        and (wrong := _stale_to_be(text))
    }
    assert not poor, (
        f"new cards lacking a part, or quoting code that will go stale: {poor}. Write "
        f"{', '.join(CARD_PARTS)} in plain words; the session finds the code when it starts."
    )


def _goal_faults(plan: str, was: str) -> list[str]:
    """What `plan` breaks of the goal rule against main's plan `was`: a new box (an id main does
    not have, as the card guard reads new) with no `goal:`, any open box whose goal is not exactly
    one of GOALS, and a lane whose enablers are over half its open boxes (two or more) when this
    change adds an enabler to it. A lane over half on main alone is not this change's doing."""
    old = set(re.findall(r"\{id: ([a-z0-9-]+)", was))
    faults, before = [], _open_work(was)
    for lane, boxes in _open_work(plan).items():
        fields = [_box_fields(text) for text in boxes]
        names = [(f.get("id") or [text[:60]])[0] for f, text in zip(fields, boxes, strict=True)]
        for name, f in zip(names, fields, strict=True):
            if f.get("goal", []) not in [[g] for g in GOALS] and ("goal" in f or name not in old):
                faults.append(f"{lane}: {name} goal: {f.get('goal', 'none')}")
        enablers = {n for n, f in zip(names, fields, strict=True) if f.get("goal") == ["enabler"]}
        was_enablers = {
            n
            for t in before.get(lane, [])
            if (f := _box_fields(t)).get("goal") == ["enabler"]
            for n in f.get("id", [])
        }
        if len(boxes) >= 2 and 2 * len(enablers) > len(boxes) and enablers - was_enablers:
            faults.append(f"{lane}: {len(enablers)} enablers of {len(boxes)} open boxes")
    return faults


def test_a_planted_box_without_its_goal_or_past_the_enabler_half_is_refused() -> None:
    """The goal rule's own proof, on planted books: an old box with no goal passes, a new one
    without it, a bogus goal and a lane pushed over half enablers are refused."""
    book = "### The paper lane's book\n\n"

    def box(name: str, goal: str = "") -> str:
        return f"- [ ] Card. {{id: paper-{name}; files: desk/x.py" + (
            f"; goal: {goal}}}\n" if goal else "}\n"
        )

    old = book + box("old")
    assert not _goal_faults(old, old)  # an old open box with no goal passes
    assert not _goal_faults(old + box("fl", "FL") + box("ag", "AG"), old)
    assert not _goal_faults(old + box("en", "enabler"), old)  # one of two is half, not over
    assert _goal_faults(old + box("new"), old)  # a new box without goal:
    for bogus in ("bogus", "fl", "FL, AG", "Enabler"):
        assert _goal_faults(old + box("odd", bogus), old), bogus
    assert _goal_faults(old + box("e1", "enabler") + box("e2", "enabler"), old)  # two of three
    alone = book + box("e1", "enabler")
    assert not _goal_faults(alone, alone)  # one open box: the half rule waits for two


def test_every_new_box_names_its_goal_and_enablers_are_at_most_half_a_lane() -> None:
    """WE ARE ADDING MORE AND MORE CARDS AND LOSING SIGHT OF THE GOALS (his Fri 18 Dec, O492 c).
    Every box new in this change names the goal it serves, `goal: FL` or `goal: AG` for the two
    numbers' own work, or `goal: enabler` for work that enables them; and a change may not leave a
    lane with more enablers than half its open boxes, once it has two. Old boxes are not asked."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    plan = _plan()
    faults = _goal_faults(plan, _plan(base))
    assert not faults, f"boxes with no goal or a wrong one, or too many enablers: {faults}"
