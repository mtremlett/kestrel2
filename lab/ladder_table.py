"""ladder_table - a judged set's table: `ladder/sets/<tag>.md` and `.json`, each rule, line and
rung's answer with its reason, the trials, the author's result beside the desk's, its
survivorship, what goes forward, and the set's closing lines; `condense` rewrites it one row a
rule; with easing 2 each rule's lines are also judged pooled, one basket a rule.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from desk import keeper
from desk.lines import LINES
from lab import basket, batch, ladder, tape, trials, verdict
from lab.batch import Bars
from lab.cell import Cell
from lab.ladder import FOLDER, Plan
from lab.ladder_kept import Kept
from lab.ladder_parts import FAILED, _made, _resolve, faults
from lab.ladder_survivors import survivorship_said
from lab.published_epon import TESTED
from lab.reproduce import Reproduction
from lab.rung import Answer, Rates, Verdict

NL = chr(10)


def publish(
    home: Path,
    bars: Bars,
    pounds: Rates,
    judged: tuple[Sequence[Cell], Sequence[str], Sequence[str]],
    counts: str,
    plan: Plan,
    lines: int,
) -> str:
    """A judged set's table, `rungs built: n of 12` in its header, and the set's closing lines;
    `judged` is its cells, rules and survivorship notes, of `lines` lines."""
    todo, rules, notes = judged
    last = Kept(home / FOLDER / f"{plan.stem}.jsonl")
    todo, rules, rows, short = _whole(todo, rules, [last.get(tuple(batch.row(c))) for c in todo])
    if not rules:  #: no table of cells never judged: older rows would stand as this pass
        return counts  #: (a pass cut short by STOP never comes here: `ladder_pool.Stopped`)
    count = trials.count(home / FOLDER / f"{plan.stem}.trials.jsonl", plan.question)
    stop, shown = faults(rows)  #: over 1% of the cells FAULT, baskets aside: withheld (L20)
    if verdict.EASED:  #: easing 2: each rule's lines also judged pooled, one basket a rule
        rows += baskets(bars, pounds, todo, rules, plan)
    sets = home / FOLDER / "sets"
    table = verdict.write_table(
        sets, plan.tag, plan.question, rows, rules, count, ladder.rungs_built()
    )
    withheld = [] if shown else ["", "## NOT PUBLISHED", "", *(f"- {line}" for line in stop)]
    with table.open("a", encoding="utf-8") as out:
        out.write("\n## Survivorship\n\n" + "".join(f"- {note}\n" for note in notes))
        out.write(NL.join(_authors(rules) + withheld) + NL)
    said = survivorship_said(notes, lines)
    said += "" if shown else NL + stop[-1]
    passed = sum(any(map(verdict.goes, mine)) for mine in verdict.by_rule(rows, rules).values())
    last_line = f"SET {plan.tag}: {len(rules)} rules, {passed} passed, table {table}"
    return NL.join([counts, said, tapes_held(home), *short, last_line])


def _whole(
    todo: Sequence[Cell], rules: Sequence[str], kept: Sequence[verdict.Row | None]
) -> tuple[list[Cell], list[str], list[verdict.Row], list[str]]:
    """The cells, rules and kept rows of each rule whose lines are all judged (O314: a set cut
    short still tables, and baskets, each rule it finished), and a line naming those not yet."""
    left = {c.strategy for c, row in zip(todo, kept, strict=True) if row is None}
    pairs = [(c, row) for c, row in zip(todo, kept, strict=True) if row is not None]
    mine = [(c, row) for c, row in pairs if c.strategy not in left]
    whole = [rule for rule in rules if rule not in left]
    named = ", ".join(rule for rule in rules if rule in left)
    short = [f"cut short: {len(whole)} of {len(rules)} rules judged whole, {named} not yet"]
    return [c for c, _ in mine], whole, [row for _, row in mine], short if left else []


def _authors(rules: Sequence[str]) -> list[str]:
    """The table's lines for each rule's published test (`published_epon.TESTED`)."""
    tested = [f"- {rule}: {TESTED[rule].said()}" for rule in rules if rule in TESTED]
    return ["", "## The authors' tests, none yet reproduced", "", *tested]


def _furthest(rows: Sequence[verdict.Row]) -> tuple[verdict.Row, str, str]:
    """The rule's best line (one that goes forward, else the one that ran the most rungs), the
    last rung it ran and that rung's answer with its reason."""
    best = max(rows, key=lambda r: (verdict.goes(r), len(r.get("rungs", {}))))
    rungs = best.get("rungs", {})
    if not rungs:
        return best, "none", str(best.get("error", best.get("refused", "no rung run")))
    name, (answer, why) = list(rungs.items())[-1]
    return best, name, f"{answer}: {why}"


def condense(
    table: Path, rows: Sequence[verdict.Row], rules: Sequence[str], notes: Sequence[str]
) -> None:
    """Rewrite the set's table as one row per rule (furthest rung, why, lines judged, best line)
    and keep every cell, whole, in `<tag>.cells.json` beside it."""
    cells = table.with_suffix(".cells.json")
    cells.write_text(json.dumps(list(rows), indent=1), encoding="utf-8")
    head = table.read_text(encoding="utf-8").split(NL + "## ")[0].rstrip()
    out = [head, "", f"Every cell, whole, is in `{cells.name}`.", ""]
    out += ["| rule | furthest rung | why | lines judged | best line | goes forward |"]
    out += ["|---|---|---|---|---|---|"]
    for rule, mine in verdict.by_rule(rows, rules).items():
        if not mine:
            continue
        best, rung, why = _furthest(mine)
        judged = sum("rungs" in r for r in mine)
        fields = [rule, rung, why, f"{judged} of {len(mine)}", best["cell"][1]]
        fields.append("yes" if any(map(verdict.goes, mine)) else "no")
        out.append("| " + " | ".join(f.replace("|", "/").replace(NL, " ") for f in fields) + " |")
    out += ["", "## Survivorship", ""] + [f"- {note}" for note in notes] + _authors(rules)
    table.write_text(NL.join(out) + NL, encoding="utf-8")


def baskets(
    bars: Bars, pounds: Rates, todo: Sequence[Cell], rules: Sequence[str], plan: Plan
) -> list[verdict.Row]:
    """One basket row for each rule that has a line to pool: the lines' first rungs (a line that
    cannot be read or that the sizing refuses is left out), each basket one look among the set's
    baskets, one a rule (L18: never every line the register ever held)."""
    behind: dict[str, tuple[Reproduction, ...]] = {}
    pooled = list[tuple[str, list[Verdict], Answer]]()
    for rule in rules:
        firsts, stresses = [], []
        for c in (one for one in todo if one.strategy == rule):
            try:
                made, own, _ = _resolve(c, bars)
                reproduced = _made(rule, behind, bars)
                first = verdict.ready(made, own, pounds, reproduced)
                firsts.append(first)
                if not first.refused:
                    stresses.append(verdict.stress_answer(made, own, pounds, reproduced))
            except FAILED:
                continue
        firsts = [first for first in firsts if not first.refused]
        stressed = min(stresses, default=Answer.PASS)  #: the least of its lines' stress
        pooled += [(rule, firsts, stressed)] if firsts else []
    return [  #: charged the baskets the set judges, never a rule that gave none
        basket.row(plan.tag, rule, firsts, len(pooled), stressed, _against(firsts[0], bars, pounds))
        for rule, firsts, stressed in pooled
    ]


def _against(first: Verdict, bars: Bars, pounds: Rates) -> basket.Against:
    """The market a basket is set beside: its first line's venue's (`ladder.MARKETS`), its bars
    and the pound rates; a market the keeper refuses is one with no bars, the retail rung's gap."""
    venue = first.key.cell.line.venue
    market = next(one for one in LINES if one.symbol == ladder.MARKETS[venue])
    try:
        held = bars(market)
    except keeper.Stale:  #: named by `basket.grade` as a market holding no bars, never dropped
        held = ()
    return basket.Against(market, held, pounds)


def tapes_held(home: Path) -> str:
    """The tapes the ladder keeps, measured on disk: how many, and their bytes in megabytes."""
    sizes = [p.stat().st_size for p in (home / FOLDER / tape.FOLDER).glob("*.tape")]
    return f"tapes on disk: {len(sizes)} files, {sum(sizes) / 2**20:.1f} MB"
