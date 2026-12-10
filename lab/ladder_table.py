"""ladder_table - a judged set's table: `ladder/sets/<tag>.md` and `.json`, each rule, line and
rung's answer with its reason, the trials, the author's result beside the desk's, its
survivorship, what goes forward, and the set's closing lines; `condense` rewrites it one row a
rule; with easing 2 each rule's lines are also judged pooled, one basket a rule.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from desk import keeper
from desk.store import Bar
from lab import basket, batch, history_bars, ladder, market, reproduce, tape, trials, verdict
from lab.batch import Bars
from lab.cell import Cell
from lab.ladder import FOLDER, Plan
from lab.ladder_kept import Kept
from lab.ladder_parts import FAILED, NOT_PUBLISHED, _made, _resolve, faults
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
    whole, left = _whole(todo, rules, [last.get(tuple(batch.row(c))) for c in todo])
    if not whole[1]:  #: only rules whose every cell is judged: older rows never stand as this pass
        return counts  #: (a pass cut short by STOP never comes here: `ladder_pool.Stopped`)
    todo, rules, rows = whole
    named = f"{len(rules)} of {len(rules) + len(left)} rules judged whole, {', '.join(left)}"
    short = [f"CUT SHORT: {named} not yet"] if left else []  #: said in the table and the reply
    count = trials.count(home / FOLDER / f"{plan.stem}.trials.jsonl", plan.question)
    stop, shown = faults(rows)  #: over 1% of the cells FAULT, baskets aside: withheld (L20)
    behind = [known(bars)] if plan.known else []  #: EPON's known answer, its line and its fate
    stop, shown = stop + [k for k, met in behind if not met], shown and all(m for _, m in behind)
    if verdict.EASED:  #: easing 2: each rule's lines also judged pooled, one basket a rule
        rows += baskets(bars, pounds, todo, rules, plan, len(left))
    sets = home / FOLDER / "sets"
    table = verdict.write_table(
        sets, plan.tag, plan.question, rows, rules, count, ladder.rungs_built()
    )
    withheld = [] if shown else ["", f"## {NOT_PUBLISHED}", "", *(f"- {line}" for line in stop)]
    with table.open("a", encoding="utf-8") as out:
        out.write("\n## Survivorship\n\n" + "".join(f"- {note}\n" for note in notes))
        out.write("".join(f"{NL}## The known answer{NL}{NL}- {k}{NL}" for k, _ in behind))
        out.write(NL.join(_authors(rules) + withheld + [f"{NL}## {s}" for s in short]) + NL)
    said = survivorship_said(notes, lines)
    said += "".join(NL + line for line in stop if not shown and line.startswith(NOT_PUBLISHED))
    passed = sum(any(map(verdict.goes, mine)) for mine in verdict.by_rule(rows, rules).values())
    last_line = f"SET {plan.tag}: {len(rules)} rules, {passed} passed, table {table}"
    return NL.join([counts, said, tapes_held(home), *short, last_line])


def _whole(
    todo: Sequence[Cell], rules: Sequence[str], kept: Sequence[verdict.Row | None]
) -> tuple[tuple[list[Cell], list[str], list[verdict.Row]], list[str]]:
    """The cells, rules and kept rows of each rule whose lines are all judged (O314: a set cut
    short still tables, and baskets, each rule it finished; a rule with no cell only when none is
    left), and the rules not yet judged whole."""
    out = {c.strategy for c, row in zip(todo, kept, strict=True) if row is None}
    mine = [(c, row) for c, row in zip(todo, kept, strict=True) if c.strategy not in out and row]
    held = {c.strategy for c, _ in mine}
    whole = [rule for rule in rules if rule not in out and (rule in held or not out)]
    left = [rule for rule in rules if rule in out]
    return ([c for c, _ in mine], whole, [row for _, row in mine]), left


def known(bars: Bars) -> tuple[str, bool]:
    """The known answer (`reproduce.KNOWN`) made afresh from the set's own door, said, and whether
    it was reproduced: missed, or its bars not held, the table is NOT PUBLISHED by that line, and
    the command ends 1 (`ladder.door`)."""
    try:
        made = _made(reproduce.KNOWN, {}, _priced(bars))
    except FAILED as refused:  #: named in the table and its reply, never a table behind nothing
        return f"{NOT_PUBLISHED}: {reproduce.KNOWN} not reproduced: {refused}", False
    (one,) = made  #: the known answer is one figure on file; none or two is a bug, raised
    said = reproduce.said(one)
    return (said, True) if one.reproduced else (f"{NOT_PUBLISHED}: {said}", False)


def _priced(bars: Bars) -> Bars:
    """The door the known answer is made from: the history's prices as traded where its figure
    says its author counted on them (`Figure.traded`), else the set's own; a traded figure
    handed a door holding no prices as traded is refused, never made on another series."""
    if not any(f.traded for f in reproduce.FIGURES if f.strategy == reproduce.KNOWN):
        return bars
    if not isinstance(bars, history_bars.Daily):
        raise ValueError(f"{reproduce.KNOWN}: its author counted prices as traded; none here")
    return bars.traded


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
    bars: Bars,
    pounds: Rates,
    todo: Sequence[Cell],
    rules: Sequence[str],
    plan: Plan,
    unjudged: int = 0,
) -> list[verdict.Row]:
    """One basket row for each rule that has a line to pool: the lines' first rungs (a line that
    cannot be read or that the sizing refuses is left out), handed the rule's folds pooled over
    those lines, their least stress and the rungs read on their pooled trades, each basket one look
    among the set's baskets, one a rule, and one for each of the set's `unjudged` rules (L18: never
    every line the register ever held; B6: a set cut short charges the looks it has yet to take)."""
    behind: dict[str, tuple[Reproduction, ...]] = {}
    pooled = list[tuple[str, list[Verdict], Answer, basket.LadderRungs]]()
    for rule in rules:
        held: dict[Cell, tuple[Verdict, Answer, Sequence[Bar]]] = {}  #: a proxy pooled once
        for c in (one for one in todo if one.strategy == rule):
            try:
                made, own, _ = _resolve(c, bars)
                if made in held:  #: its proxy's cell, pooled already
                    continue
                reproduced = _made(rule, behind, bars)
                first = verdict.ready(made, own, pounds, reproduced)
                if not first.refused:
                    stress = verdict.stress_answer(made, own, pounds, reproduced)
                    held[made] = (first, stress, own)
            except FAILED:
                continue
        if not held:
            continue
        firsts = [first for first, _, _ in held.values()]
        stressed = min(stress for _, stress, _ in held.values())  #: the least of its lines'
        lines = [(made, own) for made, (_, _, own) in held.items()]
        folded = verdict._folded(partial(verdict.pool, lines, pounds, behind.get(rule, ())))
        least = (stressed, "the least of its lines' stress")
        #: the folds and the stress are the rule's; the declared rungs read on the trades alone
        ran = (("folds", folded), ("stress", least), *basket.read_off(firsts))
        pooled.append((rule, firsts, stressed, basket.LadderRungs(ran)))
    looks = len(pooled) + unjudged
    return [  #: charged the baskets the set judges, never a rule that gave none
        basket.row(plan.tag, rule, firsts, looks, stressed, _against(firsts[0], bars, pounds), ran)
        for rule, firsts, stressed, ran in pooled
    ]


def _against(first: Verdict, bars: Bars, pounds: Rates) -> basket.Against:
    """The market a basket is set beside: its first line's venue's (`ladder.MARKETS`), its bars
    and the pound rates; a market the keeper refuses is one with no bars, the retail rung's gap."""
    venue = first.key.cell.line.venue
    beside = market.line_for(ladder.MARKETS[venue])
    try:
        held = bars(beside)
    except keeper.Stale:  #: named by `basket.grade` as a market holding no bars, never dropped
        held = ()
    return basket.Against(beside, held, pounds)


def tapes_held(home: Path) -> str:
    """The tapes the ladder keeps, measured on disk: how many, and their bytes in megabytes."""
    sizes = [p.stat().st_size for p in (home / FOLDER / tape.FOLDER).glob("*.tape")]
    return f"tapes on disk: {len(sizes)} files, {sum(sizes) / 2**20:.1f} MB"
