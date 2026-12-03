"""THE PREDECESSOR'S REQUIREMENTS, TRACED (O185, his Sun 29 Nov). The 248 ids of its v2 spec
(226 rows, ratified 31 October 2026, and 22 v1 ids it retired or merged) are data in
requirements_v2.tsv: the id, its gate tag and its trace. The table holds no requirement text
(a privacy review of the copy found none worth keeping: ids and gates only). A trace is
`box:<id>` (a plan box that names it), `step` (a plan step without a box id names it),
`standing` (the plan's standing list), `refused:dropped|replaced` (his decision of 13
November), or `via:<id>` (a retired v1 id, followed to the id that took it over).
"""

from __future__ import annotations

import re
from pathlib import Path

from test_requirements import ID, ROSTER, STEP, homes

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "tests/guards/requirements_v2.tsv"
RETIRED = 22


def table() -> dict[str, str]:
    """Each id of the table with its trace, read once from the file."""
    rows = [line.split("\t") for line in TABLE.read_text(encoding="utf-8").splitlines()[1:]]
    return {row[0]: row[2] for row in rows}


def test_every_v2_requirement_is_traced() -> None:
    traces = table()
    found = homes()
    plan = (ROOT / "docs/PLAN.md").read_text(encoding="utf-8")
    boxes = {
        m.group(1): set(ID.findall(s))
        for s in STEP.findall(plan)
        if (m := re.search(r"\{id: ([a-z0-9-]+)", s))
    }
    assert len(traces) == len(ROSTER) - 11 + RETIRED, f"{len(traces)} ids, not 248"
    assert (
        not ROSTER - set(traces) - {i for i in ROSTER if i.startswith("BIC")}
    ), "a v2 id is missing"
    bad = []
    for rid, trace in sorted(traces.items()):
        kind, _, arg = trace.partition(":")
        good = {
            "box": rid in boxes.get(arg, ()),
            "step": rid in found["step"],
            "standing": rid in found["standing"],
            "refused": rid in found.get(arg, ()),
            "via": traces.get(arg, "via:") != "" and not traces.get(arg, "via:").startswith("via:"),
        }.get(kind, False)
        if not good:
            bad.append(f"{rid} {trace}")
    assert not bad, f"untraced, or a trace its plan no longer bears out: {bad}"
