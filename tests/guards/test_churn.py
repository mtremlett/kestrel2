"""THE CHURN GUARD. Fixes on fixes to one file are the doom loop the first desk died of: each
fix true, the mechanism never found. A product file whose last ten changes on main hold
three fixes, counting this change when it is one, fails the check until
`docs/FAILURE_PATTERNS.md` names the file beside the mechanism that keeps breaking it. Named
once, a file is not excused for ever: a third fix inside LATELY leaves it shorter, or the plan
holds the open card that replaces the part (his Sun 13 Dec, "fix at root not patch").

A fix is a change whose title starts `fix` (main's history is one squashed change per pull
request, titled as the pull request was). This change's title is its pull request's on
GitHub; a push run on GitHub leaves that to its pull request's run, so the two never disagree
on one commit; on the PC it is the subjects of the change's own commits, and the title
`check.py --ship` is about to commit it under (KESTREL2_TITLE): 3 of the 9 heads approved and
then red on 22 Dec were a third fix this guard could not see before the push.

Approved by the operator, 14 November 2026 (gate G-B, docs/DECISIONS.md).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from lab.plan_cards import rendered

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = ("desk/", "lab/")
WINDOW = 10  #: a file's last this many changes, this one included when it is a fix
FIXES = 3  #: this many fixes among them is a recurring problem
#: three fixes to one file inside this are patches on patches: 14 files on 13 Dec; three in ten
#: changes of any age were 78, most of them quiet for days
LATELY = timedelta(days=2)
FIX = re.compile(r"fix\b", re.IGNORECASE)
#: the note of an open box, never that of the box after one that has none
OPEN = re.compile(r"^- \[ \] (?:(?!^- \[).)*?\{(id: [^}]*)\}", re.MULTILINE | re.DOTALL)


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout


def _titles(base: str) -> list[str]:
    """This change's title: its pull request's on GitHub, none on a push run there (the
    pull request's run judges it), else its own commits' subjects."""
    event_name = os.environ.get("GITHUB_EVENT_NAME")
    if event_name == "pull_request":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        return [str(event["pull_request"]["title"])]
    if event_name:
        return []
    shipping = os.environ.get("KESTREL2_TITLE", "")
    return [*_git("log", "--format=%s", f"{base}..HEAD").splitlines(), *shipping.splitlines()]


def _churned(base: str, is_fix: bool) -> dict[str, int]:
    """Each product file this change touches, with its fixes in its last WINDOW changes,
    where those reach FIXES."""
    touched = _git("diff", "--name-only", "--no-renames", base).splitlines()
    out: dict[str, int] = {}
    for path in (p for p in touched if p.startswith(PRODUCT) and p.endswith(".py")):
        history = _git("log", f"-{WINDOW - int(is_fix)}", "--format=%s", base, "--", path)
        fixes = sum(bool(FIX.match(s)) for s in history.splitlines()) + int(is_fix)
        if fixes >= FIXES:
            out[path] = fixes
    return out


def test_a_file_fixed_again_and_again_names_its_mechanism() -> None:
    """DOOM LOOP. A third fix to one file within ten changes stops here until the reason
    it keeps breaking is written down, with the file's name, where every session reads."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    is_fix = any(FIX.match(t) for t in _titles(base))
    patterns = (ROOT / "docs" / "FAILURE_PATTERNS.md").read_text(encoding="utf-8")
    unnamed = {p: n for p, n in _churned(base, is_fix).items() if f"`{p}`" not in patterns}
    assert not unnamed, (
        f"fixed {FIXES} or more times in its last {WINDOW} changes, and no mechanism named: "
        f"{unnamed}. Stop fixing; find why it keeps breaking (CANON A2) and add a pattern to "
        "docs/FAILURE_PATTERNS.md naming the file in backquotes. A lane cannot: it writes "
        "the finding under 'Found, not fixed' in its STATUS section and its session ends, "
        "and a session the operator starts records the pattern."
    )


def _own_boxes() -> set[str]:
    """The boxes this pull request itself ticks: none is the card that comes after it."""
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        body = event["pull_request"]["body"] or ""
    else:  #: the text `check.py --ship` is about to open the pull request with; none elsewhere
        body = os.environ.get("KESTREL2_BODY", "")
    ticks = re.findall(r"^Ticks:(.*)$", body, re.MULTILINE)
    return set(re.findall(r"[a-z0-9-]+", " ".join(ticks)))


def _patched(base: str, plan: str, own: set[str]) -> dict[str, int]:
    """Each file this fix is the third or later inside LATELY to mend that it makes longer, no
    open box of the plan but its `own` naming the file: a patch, and no one to replace the part."""
    since = datetime.fromisoformat(_git("log", "-1", "--format=%cI", base).strip()) - LATELY
    notes = [n.split(";") for n in OPEN.findall(plan)]
    carded = {
        path.strip()
        for note in notes
        if note[0].removeprefix("id: ") not in own
        for field in note
        if field.strip().startswith("files:")
        for path in field.split(":", 1)[1].split(",")
    }
    out = {}
    for path in _git("diff", "--name-only", "--no-renames", base, "--", *PRODUCT).splitlines():
        late = _git("log", f"--since={since.isoformat()}", "--format=%s", base, "--", path)
        fixes = sum(bool(FIX.match(s)) for s in late.splitlines()) + 1
        added, gone, _ = _git("diff", "--numstat", base, "--", path).split("\t")
        if fixes >= FIXES and int(added) > int(gone) and path not in carded:
            out[path] = fixes
    return out


def test_a_third_fix_makes_its_file_shorter_or_its_replacement_is_carded() -> None:
    """NO THIRD PATCH (his Sun 13 Dec). A file named in the patterns could be patched for ever."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    if not any(FIX.match(t) for t in _titles(base)):
        return
    patched = _patched(base, rendered(ROOT), _own_boxes())
    assert not patched, (
        f"a third fix in {LATELY.days} days, and the file only grows: {patched}. Replace or delete "
        "the part that keeps breaking; or, when the fault cannot wait, card its replacement "
        "first: an open box of docs/PLAN.md whose `files:` name the file"
    )


def test_a_planted_third_fix_is_red_before_its_commit_and_pull_request_exist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`check.py --ship` judges, then commits: on 22 Dec #6555, #6616 and #6666 were pushed green
    and went red on GitHub, for the title was no commit yet and the box each ticks, naming the
    file, passed for the card that comes after it."""

    def git(*args: str) -> str:
        who = ["-c", "user.name=t", "-c", "user.email=t@t"]
        done = subprocess.run(  # noqa: S603
            ["git", *who, *args],  # noqa: S607
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    part = tmp_path / "desk" / "part.py"
    part.parent.mkdir()
    git("init", "-q")
    for n in range(2):
        part.write_text("x = 1\n" * (n + 1), encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", f"fix(paper): {n}")
    base = git("rev-parse", "HEAD")
    part.write_text("x = 1\n" * 3, encoding="utf-8")  # the planted third, grown, not committed
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    monkeypatch.delenv("KESTREL2_TITLE", raising=False)
    monkeypatch.delenv("KESTREL2_BODY", raising=False)
    plan = "- [ ] this one {id: paper-part; files: desk/part.py}\n"
    assert not any(FIX.match(t) for t in _titles(base)), "nothing says it is a fix yet"
    assert _patched(base, plan, _own_boxes()) == {}, "its own box passes for the next card"
    monkeypatch.setenv("KESTREL2_TITLE", "fix(paper): a third")
    monkeypatch.setenv("KESTREL2_BODY", "what it does\n\nTicks: paper-part\n")
    assert any(FIX.match(t) for t in _titles(base))
    assert _patched(base, plan, _own_boxes()) == {"desk/part.py": 3}
