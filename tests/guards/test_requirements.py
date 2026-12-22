"""EVERY REQUIREMENT HAS A HOME. His spec (DESK_REQUIREMENTS_V2, 226 rows, ratified 31
October 2026) and the eleven best-in-class additions he took on 13 November (BIC-01 to
BIC-11) are held here as one roster. Each id must have a home: a step in a lane's book or
a phase of docs/PLAN.md, the plan's standing list, or the entry in docs/DECISIONS.md that
dropped or replaced it. An id that loses its home, or is dropped while a step still builds
it, fails the check. Ruled 13 November 2026 (docs/DECISIONS.md).

THE ONE BOOK (22 December 2026): docs/NORTH_STAR.md holds the requirements, at most 45 lines,
each with its check, its number and its tier, and a map from every old id (the 237, the
A-GATE's six terms and the 96 tenets) to its line or to where he dropped it. An old id with no
home there, a line with no check, or a requirement list in another document fails.
"""

from __future__ import annotations

import re
from pathlib import Path

from lab.plan_cards import rendered

ROOT = Path(__file__).resolve().parents[2]
ID = re.compile(r"\b[A-Z]{2,4}-\d{2}\b")
#: A checklist step: its first line and the indented lines that carry on from it.
STEP = re.compile(r"^- \[[ x]\] .*(?:\n {6}.*)*", re.MULTILINE)
ENTRY = "## 2026-11-13 — every requirement of his spec has a home"

ROSTER = frozenset(
    """
BIC-01 BIC-02 BIC-03 BIC-04 BIC-05 BIC-06 BIC-07 BIC-08 BIC-09 BIC-10 BIC-11 BT-04
BT-08 BT-09 BT-10 BT-15 CODE-01 CODE-02 CODE-03 CODE-04 CODE-05 CODE-06 CODE-07
CODE-08 CODE-09 DAT-01 DAT-02 DAT-03 DAT-04 DAT-05 DAT-06 DAT-07 DAT-08 DAT-09
DAT-11 DQ-01 DQ-02 DQ-03 DQ-04 DQ-05 DQ-06 DQ-07 DQ-08 DQ-09 DQ-10 DQ-11 DQ-12 DQ-13
EMG-01 EMG-02 EMG-03 EMG-04 EMG-05 EMG-06 FIL-01 FIL-02 FIL-03 FIL-04 FIL-05 FIL-06
FIL-07 FIL-08 GOV-01 GOV-02 GOV-03 GOV-04 GOV-05 GOV-06 GOV-08 GOV-09 GOV-10 GOV-11
GOV-12 GOV-13 GOV-14 LAD-01 LAD-02 LAD-03 LAD-04 LAD-05 LAD-06 LAD-07 LAD-08 LAD-09
LAD-10 LAD-11 LAD-12 LAD-13 LAD-14 LAD-15 LIV-01 LIV-02 LIV-03 LIV-04 LIV-05 LIV-06
LIV-07 LIV-09 MIG-01 MIG-02 MIG-03 MIG-04 MIG-05 MIG-06 MIG-07 MIG-08 MIG-09 MSG-01
MSG-02 MSG-03 MSG-04 MSG-05 MSG-06 MSG-07 MSG-08 MSG-09 MSG-10 MSG-11 MSG-12 MSG-13
NS-01 NS-02 NS-03 NS-04 NS-05 NS-06 NS-07 NS-08 NS-09 NS-10 NS-11 NS-12 NS-13 NS-14
OPS-01 OPS-02 OPS-03 OPS-04 OPS-05 OPS-06 OPS-07 OPS-08 OPS-09 OPS-10 OPS-11 OPS-12
OPS-14 OPS-15 OPS-16 REG-01 REG-02 REG-03 REG-04 REG-05 REG-06 REG-07 REG-08 REG-09
REG-10 REG-11 SIZ-01 SIZ-02 SIZ-03 SIZ-06 SIZ-07 SIZ-08 SIZ-09 SIZ-10 SIZ-11 STP-01
STP-02 STP-03 STP-04 STP-05 STP-06 STP-07 STP-08 STP-09 STP-10 STP-11 STR-01 STR-02
STR-03 STR-04 STR-05 STR-06 STR-07 STR-08 STR-10 STR-11 STR-12 STR-13 STR-14 STR-15
STR-16 STR-17 STR-18 STR-20 TRD-01 TRD-02 TRD-04 TRD-05 TRD-06 TRD-07 TRD-08 TRD-09
TRD-10 TRD-11 TRD-12 TRD-13 TRD-14 TRD-15 TST-01 TST-04 TST-05 TST-06 TST-08 TST-10
TST-11 TST-12 TST-13 TST-15 TST-17 TST-18 TST-19 TST-20 TST-21 TST-22 TST-23 UNI-01
UNI-02 UNI-03 UNI-04 UNI-06 UNI-07 UNI-08 UNI-09
""".split()
)


def _section(text: str, heading: str) -> str:
    """The text under one heading, up to the next heading of the same level."""
    start = text.index(heading)
    level = heading.split(" ", 1)[0] + " "
    end = text.find("\n" + level, start + len(heading))
    return text[start : end if end != -1 else len(text)]


def homes() -> dict[str, set[str]]:
    """Where each kind of home names its ids, read from the plan and the decision."""
    plan = rendered(ROOT)
    entry = _section((ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8"), ENTRY)
    standing = _section(plan, "## The requirements")
    dropped_table = entry.split("**Decided, second", 1)[1].split("**Replaced by", 1)[0]
    replaced = entry.split("**Replaced by", 1)[1].split("**Decided, third", 1)[0]
    return {
        "step": set(ID.findall("\n".join(STEP.findall(plan)))),
        "standing": set(ID.findall(standing.split("**Standing", 1)[1])),
        "dropped": set(re.findall(r"^\| ([A-Z]{2,4}-\d{2}) \|", dropped_table, re.MULTILINE)),
        "replaced": set(ID.findall(replaced)) & ROSTER,  #: not the rulings that replaced them
    }


def test_the_roster_is_the_spec_and_the_additions() -> None:
    assert len(ROSTER) == 237, f"the roster holds {len(ROSTER)} ids, not 226 + 11"


def test_every_requirement_has_a_home() -> None:
    found = homes()
    homeless = sorted(ROSTER - set().union(*found.values()))
    assert not homeless, f"no step, standing line or decision for: {homeless}"


def test_nothing_dropped_or_replaced_is_still_built() -> None:
    found = homes()
    gone = found["dropped"] | found["replaced"]
    both = sorted(gone & (found["step"] | found["standing"]))
    assert not both, f"dropped or replaced, yet still planned or standing: {both}"


def test_every_id_the_plan_names_is_known() -> None:
    found = homes()
    named = found["step"] | found["standing"] | found["dropped"]
    rulings = {f"AG-0{n}" for n in range(1, 7)}  #: the A-GATE's own terms, his ruling
    unknown = sorted(named - ROSTER - rulings)
    assert not unknown, f"ids the spec does not have: {unknown}"


# ---------------------------------------------------------------- the one book

BOOK = "docs/NORTH_STAR.md"
MAP = "## The map of every old id"
MOST = 45  #: his 22 Dec: at most this many lines
A_GATE = frozenset(f"AG-0{n}" for n in range(1, 7))
#: the 96 tenets by number: the first of each run, and how many it holds
TENETS = frozenset(
    f"{int(run.split('+')[0]) + n:03d}"
    for run in """42+10 67+13 101+4 110+1 129+2 134+2 143+3 150+4 161+6 178+12 202+1 214+1
    219+3 265+1 385+4 393+14 413+15""".split()
    for n in range(int(run.split("+")[1]))
)
OLD = ROSTER | A_GATE | TENETS
OLD_ID = re.compile(r"\b[A-Z]{2,4}-\d{2}\b|\b\d{3}\b")
LINE_ID = re.compile(r"[A-Z]\d{1,2}")
NAMED = re.compile(r"`(tests/[\w/]+\.py)::(test_\w+)`")
OWES = re.compile(r"\bOWED: RB-\d+")
TIER = re.compile(r"(PAPER|REAL|LATER)\b")
#: where his words are: the decisions, or a ruling's own number
WORDS = re.compile(r"docs/DECISIONS\.md|OD-\d{4}-\d\d-\d\d")
#: a list item or table row that opens with an id, and the dated history that may keep its own
ROW = re.compile(r"^\s*(?:[-*]\s+|\|\s*)[*`]*((?:TEN-[A-Z-]+-)?[A-Z]*-?\d{1,3})\b", re.MULTILINE)
HISTORY = {
    "docs/PLAN.md": ("## The requirements",),
    "docs/DECISIONS.md": (ENTRY, "## 2026-11-13 — the A-GATE test"),
}


def _cells(text: str) -> list[list[str]]:
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    return [[c.strip() for c in re.split(r"(?<!\\)\|", row)[1:-1]] for row in rows]


def _lines(book: str) -> list[list[str]]:
    """The book's requirement rows: id, words, check, number, tier, old ids."""
    return [r for r in _cells(book.split(MAP, 1)[0]) if LINE_ID.fullmatch(r[0])]


def _defined(path: str, test: str) -> bool:
    file = ROOT / path
    return file.is_file() and f"def {test}(" in file.read_text(encoding="utf-8")


def _check_faults(check: str) -> list[str]:
    """What is wrong with one line's check: it names a test on main, or the row that owes it."""
    named = NAMED.findall(check)
    faults = [f"no such test {path}::{test}" for path, test in named if not _defined(path, test)]
    if not named and not OWES.search(check):
        faults.append("neither a check nor an owed row")
    if len(re.findall(r"\bOWED\b", check)) != len(OWES.findall(check)):
        faults.append("owed, with no row named")
    return faults


def line_faults(book: str) -> list[str]:
    """What is wrong with the book's own lines: their count, ids, checks, numbers and tiers."""
    lines = _lines(book)
    ids = [r[0] for r in lines]
    faults = [f"{i}: two lines" for i in sorted({i for i in ids if ids.count(i) > 1})]
    if not 0 < len(lines) <= MOST:
        faults.append(f"{len(lines)} lines, not 1 to {MOST}")
    for row in lines:
        if len(row) != 6 or not all(row):
            faults.append(f"{row[0]}: a cell is missing or empty")
            continue
        faults += [f"{row[0]}: {fault}" for fault in _check_faults(row[2])]
        if not TIER.match(row[4]):
            faults.append(f"{row[0]}: tier {row[4]!r}")
    return faults


def map_faults(book: str, dropped: set[str]) -> list[str]:
    """Every old id with no home, two homes, or a home its line does not say; and every one
    dropped without his words (`dropped`: the ids his 13 Nov table drops)."""
    if MAP not in book:
        return ["the book has no map"]
    column = {r[0]: set(OLD_ID.findall(r[-1])) for r in _lines(book)}
    homes_of: dict[str, list[str]] = {}
    faults = []
    for row in _cells(book.split(MAP, 1)[1]):
        old = row[0].strip("`").rsplit("-", 1)[-1] if "TEN-" in row[0] else row[0]
        if not OLD_ID.fullmatch(old):
            continue
        homes_of.setdefault(old, []).append(row[1])
        if row[1] == "dropped":
            if not WORDS.search(row[2]) or (old in ROSTER and old not in dropped):
                faults.append(f"{old}: dropped, and his words are not named")
        elif old not in column.get(row[1], set()):
            faults.append(f"{old}: line {row[1]} does not say it replaces it")
    faults += [f"{old}: no home" for old in sorted(OLD - set(homes_of))]
    faults += [f"{old}: not an old id" for old in sorted(set(homes_of) - OLD)]
    faults += [f"{old}: {len(h)} homes" for old, h in sorted(homes_of.items()) if len(h) > 1]
    for line, olds in column.items():
        lost = sorted(old for old in olds if line not in homes_of.get(old, []))
        faults += [f"{line}: says it replaces {old}, the map does not" for old in lost]
    return faults


def list_faults(name: str, text: str, lines: set[str]) -> list[str]:
    """A requirement list outside the book: three rows that open with a requirement's id, or ten
    ids on one line (not in the decisions, whose prose cites them). HISTORY is not read."""
    for heading in HISTORY.get(name, ()):
        text = text.replace(_section(text, heading), "")
    rows = [i.rsplit("-", 1)[-1] if i.startswith("TEN-") else i for i in ROW.findall(text)]
    known = [i for i in rows if i in ROSTER | A_GATE | lines]
    known += [i for i in ROW.findall(text) if i.startswith("TEN-")]
    faults = [f"{name}: rows for {known[:5]}"] if len(set(known)) >= 3 else []
    for line in [] if name == "docs/DECISIONS.md" else text.splitlines():
        if len(found := set(ID.findall(line)) & ROSTER) >= 10:
            faults.append(f"{name}: a line of {len(found)} ids, {sorted(found)[:3]}")
    return faults


def _book() -> str:
    path = ROOT / BOOK
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def test_every_line_of_the_book_has_a_check_a_number_and_a_tier() -> None:
    assert not (faults := line_faults(_book())), f"{BOOK}: {faults}"


def test_every_old_id_has_one_home_in_the_book() -> None:
    assert len(TENETS) == 96, f"{len(TENETS)} tenets, not 96"
    faults = map_faults(_book(), homes()["dropped"])
    assert not faults, f"{BOOK}: {faults}"


def test_no_requirement_list_lives_outside_the_book() -> None:
    lines = {r[0] for r in _lines(_book())}
    assert lines, f"{BOOK} holds no line"
    docs = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]
    names = {p.relative_to(ROOT).as_posix(): p for p in docs}
    faults = [
        fault
        for name, path in sorted(names.items())
        if name != BOOK
        for fault in list_faults(name, path.read_text(encoding="utf-8"), lines)
    ]
    assert not faults, f"a requirement lives in {BOOK} alone: {faults}"


def test_the_books_guard_refuses_each_planted_break() -> None:
    """Each break alone, planted in the true book: the guard names it."""
    book, dropped = _book(), homes()["dropped"]
    first = next(r for r in _lines(book) if NAMED.search(r[2]))
    row = next(line for line in book.splitlines() if line.startswith("| NS-05 |"))
    gone = next(line for line in book.splitlines() if line.startswith("| NS-13 |"))
    assert "NS-05: no home" in map_faults(book.replace(row + "\n", ""), dropped)
    unsaid = book.replace(gone, "| NS-13 | dropped | no reason | - |")
    assert "NS-13: dropped, and his words are not named" in map_faults(unsaid, dropped)
    unruled = book.replace(row, "| NS-05 | dropped | docs/DECISIONS.md | - |")
    assert "NS-05: dropped, and his words are not named" in map_faults(unruled, dropped)
    bare = line_faults(book.replace(first[2], "he looks at it"))
    assert f"{first[0]}: neither a check nor an owed row" in bare
    rowless = line_faults(book.replace(first[2], "OWED: no row found"))
    assert f"{first[0]}: owed, with no row named" in rowless
    ghost = line_faults(book.replace(first[2], "`tests/guards/test_gone.py::test_gone`"))
    assert f"{first[0]}: no such test tests/guards/test_gone.py::test_gone" in ghost
    listed = "| NS-01 | a |\n| NS-02 | b |\n| NS-03 | c |\n"
    assert list_faults("docs/STATUS.md", listed, set())
    assert list_faults("docs/STATUS.md", "- M1 a\n- M2 b\n- M3 c\n", {"M1", "M2", "M3"})
    assert list_faults("docs/STATUS.md", "- `TEN-CODE-202` a\n", set()) == []
    assert list_faults("docs/STATUS.md", " ".join(sorted(ROSTER)[:10]), set())
