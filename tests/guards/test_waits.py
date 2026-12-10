"""A WAIT NAMES A REAL REQUEST (failure pattern 20, a gate that can never open): every request
id an open box in docs/PLAN.md waits on is a request line in docs/STATUS.md, open or done
(`- [ ] R-X-n` or `- [x] R-X-n`), so the runner can see it close. A wait on a request no line
holds never lifts: rungs-reproduce waited on two requests done on 16 and 19 Nov but never
written as lines, and money-restop on one never written at all (seat 44, 22 Nov).

NOTHING WAITS ON HIM BUT HIS HARD LINES (his Thu 10 Dec ~16:40: "you must run unattended"):
a wait on the operator names, on its own line, going live, credentials, spending, deleting or
loosening a guard; and the desk's and the lab's text never asks him to act, its asks only
falling. The words are built from pieces, so these guards never flag their own source."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOX = re.compile(r"^- \[ \] (.*(?:\n[ \t]+\S.*)*)", re.MULTILINE)
WAITS = re.compile(r"waits:([^;}]*)")
REQUEST = re.compile(r"R-[A-Z]+-\d+")
#: his hard lines (CLAUDE.md), judged on the line that names the wait or the ask
HARD = re.compile(
    r"\bgo(?:ing|es)?[- ]live\b|\blive (?:money|mode|port)\b|\b4001\b|\bcredentials?\b|\bpassword\b"
    r"|\bspend\w*|\bdelet\w*|\bloosen\w*",
    re.I,
)
#: a wait on him: `waits: operator`, in a note or in prose
ON_HIM = re.compile(r"waits?:[^;}\n]*?\b" + "oper" + r"ator\b", re.I)
#: text that asks him to act (10 Dec: "Please look at the PC" in four alerts), after "\\n" too
ASK = re.compile("ple" + r"ase\b|\bneeds " + "you" + r"\b|\byour " + "decision" + r"\b", re.I)
#: the asks on main on 10 Dec, each carded to PAPER (paper-alerts-say-what-was-done): only falls
MAX_ASKS = 5


def test_every_request_a_box_waits_on_is_a_request_line() -> None:
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    lines = set(re.findall(r"^\s*- \[[ x]\] (R-[A-Z]+-\d+)\b", status, re.MULTILINE))
    waited = {
        rid for box in BOX.findall(plan) for w in WAITS.findall(box) for rid in REQUEST.findall(w)
    }
    assert sorted(waited - lines) == [], (
        "a box waits on a request with no line in docs/STATUS.md, so its wait never lifts: "
        f"{sorted(waited - lines)}. Write the request as '- [ ] R-X-n ...' (or '- [x]' if done)."
    )


def test_a_wait_on_him_names_his_hard_line() -> None:
    """Every line of docs/PLAN.md, and every open request line of docs/STATUS.md, that waits on
    the operator names a hard line beside it; anything else is decided by rule or a session."""
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8").splitlines()
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8").splitlines()
    lines = [("PLAN", n, t) for n, t in enumerate(plan, 1)] + [
        ("STATUS", n, t) for n, t in enumerate(status, 1) if t.lstrip().startswith("- [ ] R-")
    ]
    bad = [f"{doc}:{n}" for doc, n, t in lines if ON_HIM.search(t) and not HARD.search(t)]
    assert not bad, (
        f"a wait on him that names no hard line (live, credentials, spend, delete, loosen): {bad}."
        " Decide it by rule (CLAUDE.md, CANON.md, docs/DECISIONS.md) or route it to a session."
    )


def test_the_desk_and_the_lab_never_ask_him_to_act() -> None:
    """A line of desk/ or lab/ that asks him to act, naming no hard line, is counted; the count
    never passes MAX_ASKS. An alert says what the machine did, never what he must do."""
    asks = [
        f"{path.relative_to(ROOT).as_posix()}:{n}"
        for top in ("desk", "lab")
        for path in sorted((ROOT / top).rglob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if ASK.search(line) and not HARD.search(line)
    ]
    assert len(asks) <= MAX_ASKS, (
        f"{len(asks)} lines of desk/ and lab/ ask him to act, over {MAX_ASKS}: {asks}. Say what "
        "the machine did; only his hard lines (live, credentials, spend, delete, loosen) ask him."
    )
