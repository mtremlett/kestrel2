"""hand_choice - HIS RULE FOR EACH LINE, MEASURED (his Thu 3 Dec: "we need a strategy for each
ticker ... i need this for all the tickers"). Not a ladder promotion: it trades nothing, and a rule
it names is still machinery, unjudged.

Each candidate (`candidates`: his hand rules, and every rule of set EPON, whatever its verdict)
is run on each of his lines (`universe.WATCHLIST`) by the ladder's own cell, priced by its first
rung on the desk's one cost model and cut by its folds (`folds.judge`): no second backtester. The
walk goes forward: at each fold the rule standing the most standard errors above nothing IN-SAMPLE
(the history before the fold) is chosen, and judged on the fold alone, which it never saw; a fold
where no rule stood above nothing chooses none.
A line's rule is the newest fold's choice, kept only where the choices earned out of sample after
costs, pooled and in every fold that traded, the worst fold judged: else "no rule earns its costs
on <line>" and no rule at all (B6).
The rules tried on the line are its trial count (per line: the lines are not one search), and the
luck rung corrects the newest choice for them; a rule the first rung refuses (no publication on
file, an unknown name) counts as tried and is named, and stops no other rule. A line whose
sessions have holes is refused by the ladder's own pre-flight (`folds.preflight`, L20), never
walked. Fewer than FEW_TRADES out-of-sample trades are said thin, a chance over `luck.FAMILY`
not past luck: a rule named here is never proven by it.

`python -m lab.hand_choice <data home> <out>`: written whole, once a week, from market_history.db,
each line's data version, the code version and a run id beside its rows. The window ends at the
ladder's (`ladder.END`): the pound's rates reach no further (`history_bars.pounds`)."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import (
    cell,
    folds,
    hand_signals,
    history_bars,
    ladder,
    luck,
    market,
    published,
    reproduce,
    rulebook,
    universe,
)
from lab.cell import Cell
from lab.ladder_epon import eponymous
from lab.rung import Rates, Verdict
from lab.spec import Reads

SETTINGS = Settings(CAPITAL)  #: priced on the desk's one capital
FEW_TRADES = 5  #: under this many out-of-sample trades, a line's words say thin


class _Gains:
    """Out-of-sample trade returns after every cost, and their mean."""

    @property
    def gains(self) -> tuple[Decimal, ...]:
        """Each out-of-sample trade's return after every cost."""
        raise NotImplementedError

    @property
    def mean(self) -> Decimal:
        """The mean out-of-sample return a trade after costs; nothing without a trade."""
        return _mean(self.gains) if self.gains else Decimal(0)


@dataclass(frozen=True)
class Walk(_Gains):
    """One fold: the rule chosen on the history before it (None: none stood above nothing),
    its in-sample standard errors, and its out-of-sample verdict on the fold alone."""

    rule: str | None
    inside: Decimal | None
    outside: Verdict | None

    @property
    def gains(self) -> tuple[Decimal, ...]:
        """Each out-of-sample trade's return after every cost; none where no rule was chosen."""
        return tuple(p.gain for p in self.outside.trades) if self.outside else ()


@dataclass(frozen=True)
class Choice(_Gains):
    """A line's rule, and the walk that measured it."""

    line: Line
    end: date
    rule: str | None  #: None: no rule earns its costs out of sample
    tried: int  #: the rules tried at every fold, refused ones included: the trial count
    refused: tuple[str, ...]  #: the rules the first rung would not judge, with why
    walks: tuple[Walk, ...]  #: oldest first
    corrected: float  #: the newest choice's chance, corrected for `tried` (1: none chosen)
    data: str  #: sha256 of the bars shown to the window's end

    @property
    def gains(self) -> tuple[Decimal, ...]:
        """Every out-of-sample trade's return after every cost, oldest fold first."""
        return tuple(g for w in self.walks for g in w.gains)

    @property
    def trades(self) -> int:
        """How many out-of-sample trades the walk made."""
        return len(self.gains)

    @property
    def worst(self) -> Walk | None:
        """The fold whose chosen rule earned least a trade out of sample, of those that traded;
        of two equal, the older. None: no fold traded."""
        traded = [w for w in self.walks if w.gains]
        return min(traded, key=lambda w: w.mean) if traded else None

    @property
    def earned(self) -> bool:
        """Whether the walk earned out of sample after costs: on its trades pooled, and in every
        fold that traded, the worst judged (B6)."""
        return self.worst is not None and self.mean > 0 and self.worst.mean > 0

    @property
    def words(self) -> str:
        """His one line for it: the newest pick, and what the walk's picks earned out of sample,
        each fold's trades credited to that fold's own pick; thin and luck said plainly."""
        w, sym = self.worst, self.line.symbol
        worst = "none traded" if w is None else f"{w.mean:+.2%} a trade over {len(w.gains)}"
        made: Counter[str] = Counter()
        for walk in self.walks:
            made[walk.rule or "none"] += len(walk.gains)
        whose = ", ".join(f"{rule} {n}" for rule, n in made.items() if rule != "none")
        figure = (
            f"out of sample: {self.trades} trades ({whose or 'no pick'}), mean {self.mean:+.2%} "
            f"a trade after costs, worst fold {worst}; {self.tried} rules tried, luck-corrected "
            f"chance {self.corrected:.2f}{self._flags}"
        )
        if self.rule is None:
            return f"no rule earns its costs on {sym} (the walk's picks {figure})"
        return f"{sym}: {self.rule}, the newest in-sample pick; the walk's picks earned {figure}"

    @property
    def _flags(self) -> str:
        """Thin evidence, a chance not past luck, a kept rule with no trade of its own: said."""
        thin = self.trades < FEW_TRADES
        said = [f"; thin: under {FEW_TRADES} out-of-sample trades"] if thin else []
        said += ["; not past luck"] if self.corrected > luck.FAMILY else []
        newest = self.walks[-1] if self.walks else None
        if newest is not None and newest.rule and not newest.gains:
            said.append(f"; {newest.rule} made no out-of-sample trade in its own fold")
        return "".join(said)


def _mean(gains: Sequence[Decimal]) -> Decimal:
    """The mean of some returns, in the desk's arithmetic."""
    with localcontext(ARITHMETIC):
        return sum(gains, Decimal(0)) / len(gains)


def _refusal(rule: str) -> str | None:
    """Why the first rung would not judge the rule, or None: no publication on file, an author's
    figure not yet reproduced (`reproduce.settled`, the rung's own door), or a rule deciding on
    bars other than its line's own, which the cell does not serve it."""
    try:
        published.proven(rule)
        reproduce.settled(rule, ())
        if (spec := rulebook.specs().get(rule)) is not None and spec.reads is not Reads.OWN:
            raise ValueError(f"decides on {spec.reads.value} bars, and the cell serves its own")
    except ValueError as why:  #: the first rung's own refusal, named in the choice
        return f"{rule}: {why}"
    return None


def _best(sides: Mapping[str, Verdict]) -> str | None:
    """The rule standing most standard errors above nothing; the first named of equals."""
    above = {r: v.t for r, v in sides.items() if v.t is not None and v.t > 0}
    return max(above, key=above.__getitem__) if above else None


def choose(
    line: Line, bars: Sequence[Bar], rates: Rates, end: date, rules: Sequence[str]
) -> Choice:
    """The line's rule from its bars to `end`, walked forward over the ladder's count of folds
    (`folds.YEARS`); no bar after `end` is read (the cell shows none). No bar: refused."""
    if not bars:
        raise ValueError(f"{line.symbol}: no daily bars to walk")
    why = {r: _refusal(r) for r in rules}
    refused = tuple(w for w in why.values() if w)
    judged = [r for r in rules if not why[r]]
    if not judged:
        raise ValueError(f"{line.symbol}: no rule could be judged: {'; '.join(refused)}")
    start = bars[0].day
    read = market.reach(bars, start, end) or start  #: the cell reads to its last bar by end
    folds.preflight([(Cell(judged[0], line, start, read), bars)])  #: a hole: refused, by name
    walked = {
        r: folds.judge(Cell(r, line, start, end), bars, SETTINGS, rates, folds.YEARS)
        for r in judged
    }
    walks = []
    for n in range(folds.YEARS):
        pick = _best({r: walked[r].folds[n].inside for r in judged})
        out = walked[pick].folds[n].outside if pick else None
        walks.append(Walk(pick, walked[pick].folds[n].inside.t if pick else None, out))
    newest = walks[-1].rule
    newest_in = [walked[r].folds[-1].inside for r in judged]
    lucky = {c.verdict.key.cell.strategy: c for c in luck.correct(newest_in, len(refused))}
    made = Choice(
        line, end, None, len(rules), refused, tuple(walks),
        lucky[newest].corrected if newest else 1.0,
        cell.key(Cell(judged[0], line, start, end), bars).data,
    )  # fmt: skip
    return replace(made, rule=newest if made.earned else None)


def _row(choice: Choice) -> dict[str, object]:
    """A choice as the file holds it."""
    return {
        "line": choice.line.symbol,
        "venue": choice.line.venue,
        "rule": choice.rule,
        "words": choice.words,
        "trades": choice.trades,
        "mean": str(choice.mean),
        "tried": choice.tried,
        "refused_rules": list(choice.refused),
        "corrected": choice.corrected,
        "thin": choice.trades < FEW_TRADES,
        "past_luck": choice.corrected <= luck.FAMILY,
        "folds": [
            {
                "rule": w.rule,
                "inside_t": None if w.inside is None else str(w.inside),
                "outside_t": None if w.outside is None or w.outside.t is None else str(w.outside.t),
                "outside_trades": len(w.gains),
                "outside_mean": str(w.mean),
            }
            for w in choice.walks
        ],
        "data": choice.data,
    }


def write(
    out: Path,
    lines: Sequence[Line],
    read: Callable[[Line], Sequence[Bar]],
    rates: Rates,
    end: date,
    rules: Sequence[str],
) -> str:
    """Each line's choice written whole to `out`, with the code version and a run id; a line that
    cannot be walked (not held, a hole, too few bars, a day without its rate) is a row naming why
    and never stops the rest (pattern 20). Its one line of counts is returned."""
    rows: list[dict[str, object]] = []
    for line in lines:
        try:
            rows.append(_row(choose(line, read(line), rates, end, rules)))
        except (ValueError, folds.Gaps) as why:  #: a refusal by its own words: the line's row
            said = {"rule": None, "refused": str(why)}
            rows.append({"line": line.symbol, "venue": line.venue, **said})
    code = cell.code_version(module="lab.hand_choice")  #: by name: as a command it is __main__
    run = hashlib.sha256(json.dumps([code, str(end), rows]).encode()).hexdigest()
    body = {"run": run, "code": code, "end": str(end), "rules": list(rules), "lines": rows}
    out.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    chosen = sum(row["rule"] is not None for row in rows)
    refused = sum("refused" in row for row in rows)
    return f"hand choice: {len(rows)} lines, {chosen} chosen, {refused} refused; run {run[:12]}"


def candidates(
    epon: Sequence[str], hand: Sequence[str] = hand_signals.TREND_RULES
) -> tuple[str, ...]:
    """The rules tried on every line: his hand rules, then every rule of set EPON, each once. No
    verdict picks them: a verdict read the folds the walk calls unseen, and the rules it was picked
    from would go uncounted. Each is chosen by its in-sample walk alone, a trial on every line."""
    return tuple(dict.fromkeys((*hand, *epon)))


def main(argv: Sequence[str]) -> int:
    """`python -m lab.hand_choice <data home> <out>`: a row for each of his lines, read only; one
    the database lacks is a row naming it (`history_bars.reader`'s refusal)."""
    if len(argv) != 2:
        sys.exit("usage: python -m lab.hand_choice <data home> <out>")
    home, out = map(Path, argv)
    read, rates = history_bars.reader(home), history_bars.pounds(home)
    rules = candidates(eponymous())
    sys.stdout.write(write(out, universe.WATCHLIST, read, rates, ladder.END, rules) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
