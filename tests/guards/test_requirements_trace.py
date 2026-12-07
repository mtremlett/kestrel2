"""THE PREDECESSOR'S REQUIREMENTS, TRACED (O185). The 248 ids its V2 spec names enter as data
(`requirements_v2.tsv`: an id and its trace, nothing else, so no private text is copied). Each
trace is `box:<id>` (a box of docs/PLAN.md), `plan` (a step of the plan), `standing` (its
standing list), `refused` (the 13 November decision dropped or replaced it) or `into:<id>` (a
retired v1 id, merged into a traced one). A trace that no longer holds fails the check.
"""

from __future__ import annotations

import re
from pathlib import Path

from test_requirements import ID, ROOT, homes

TABLE = Path(__file__).with_name("requirements_v2.tsv")
KINDS = {"plan", "standing", "refused"}


def _rows() -> dict[str, str]:
    lines = TABLE.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "id\ttrace", "the table's header is id, trace"
    rows = [line.split("\t") for line in lines[1:]]
    assert all(len(r) == 2 and ID.fullmatch(r[0]) for r in rows), "a row is an id and a trace"
    assert len({r[0] for r in rows}) == len(rows), "an id appears once"
    return {r[0]: r[1] for r in rows}


def test_every_v2_requirement_is_traced() -> None:
    rows = _rows()
    assert len(rows) == 248, f"the table holds {len(rows)} ids, the predecessor's V2 has 248"
    found = homes()
    boxes = set(re.findall(r"\{id: ([\w-]+);", (ROOT / "docs/PLAN.md").read_text("utf-8")))
    broken = []
    for req, trace in rows.items():
        kind, _, ref = trace.partition(":")
        if kind == "box":
            ok = ref in boxes
        elif kind == "into":
            ok = rows.get(ref, "into:").split(":")[0] != "into"
        elif kind in KINDS:
            home = {"plan": "step", "standing": "standing"}.get(kind)
            ok = req in (found[home] if home else found["dropped"] | found["replaced"])
        else:
            ok = False
        if not ok:
            broken.append(f"{req} {trace}")
    assert not broken, f"requirements with no valid trace to a box or a refusal: {broken}"
