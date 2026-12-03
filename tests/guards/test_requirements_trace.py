"""EVERY V2 REQUIREMENT IS TRACED. The predecessor's 248 ids (his ratified spec, 226 live rows
and 22 retired v1 ids) are data in `requirements_spec.tsv`: id, section, gate and a trace.
A trace is a box of the plan (`box:`), a step or the standing list of docs/PLAN.md
(`plan:`, `standing:`), a refusal ruled on 13 November (`refused:`), or the live ids a
retired v1 id was merged into (`retired:`). Only ids and tags are copied, never the
predecessor's wording: the text stays in the operator's private notes (O185 privacy review).
"""

from __future__ import annotations

import re
from pathlib import Path

from test_requirements import ROOT, ROSTER, homes

TABLE = Path(__file__).with_name("requirements_spec.tsv")
KINDS = {"box", "standing", "plan", "refused", "retired"}


def _rows() -> dict[str, tuple[str, str]]:
    lines = TABLE.read_text(encoding="utf-8").splitlines()[1:]
    cells = [line.split("\t") for line in lines]
    assert all(len(c) == 4 for c in cells), "a row of the table is not id, section, gate, trace"
    return {c[0]: (c[1], c[3]) for c in cells}


def test_every_v2_requirement_is_traced() -> None:
    rows = _rows()
    plan = (ROOT / "docs/PLAN.md").read_text(encoding="utf-8")
    boxes = set(re.findall(r"\{id: ([a-z0-9-]+)", plan))
    found = homes()
    bad: list[str] = []
    for ident, (_, trace) in rows.items():
        kind, _, target = trace.partition(":")
        ok = {
            "box": target in boxes,
            "standing": ident in found["standing"],
            "plan": ident in found["step"],
            "refused": ident in found[target] if target in found else False,
            "retired": bool(target) and all(t in rows and t in ROSTER for t in target.split(",")),
        }.get(kind, False)
        if not ok:
            bad.append(f"{ident} -> {trace or 'nothing'}")
    assert not bad, f"untraced or traced to nothing that exists: {bad}"


def test_the_table_holds_all_248_ids_once() -> None:
    rows = _rows()
    assert len(rows) == 248, f"{len(rows)} ids, not the 248 of the spec"
    assert {t.partition(":")[0] for _, t in rows.values()} <= KINDS
    assert not set(rows) & {"BIC-01"}, "the table holds the spec's ids only"
    live = {i for i, (s, _) in rows.items() if s != "v1 retired"}
    assert live <= ROSTER and len(live) == 226, "the live rows are the spec's 226"
