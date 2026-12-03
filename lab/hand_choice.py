"""hand_choice - ONE HAND RULE A LINE, MEASURED (his Thu 3 Dec: "we need a strategy for each
ticker"): each of his hand rules (`hand_signals.TREND_RULES`) on each WATCHLIST line, judged by the
ladder's own cell and first rung after the desk's costs, walking forward over the ladder's folds.

At each fold (`folds.cut`) every rule is judged on the history before it, the best there is chosen
(`best`: a pass, then the standard errors after costs; of a tie, the first rule), and the chosen
rule alone is judged on the fold it never saw. A line's rule is the newest fold's choice. Its words
carry the choices' out-of-sample mean gain after costs and their trades, the worst fold, and each
rule tried with the luck rung's corrected chance (`luck.correct`, on the newest fold's in-sample
verdicts, the trials it was picked from). A line whose choices do not earn out of sample after
costs gets no rule. It trades nothing and promotes nothing: no ladder pass is claimed (B6)."""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

from desk.command import CAPITAL  #: every rule's gain is on the desk's one capital
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import cell, folds, history_bars, luck, rung, universe
from lab.cell import Cell
from lab.folds import Fold, Walked
from lab.hand_signals import TREND_RULES  #: his three trend rules, in their order
from lab.luck import Corrected
from lab.rung import Answer, Priced, Rates, Verdict


def tried(
    line: Line, start: date, end: date, series: Sequence[Bar], settings: Settings, rates: Rates
) -> tuple[Verdict, ...]:
    """Each hand rule judged by the first rung on [start, end], in its order: no bar after end is
    read (`cell.run`), so the choice made at end is blind to every later bar (B3)."""
    return tuple(
        rung.judge(cell.run(c, series), series, settings, rates)
        for c in (Cell(rule, line, start, end) for rule in TREND_RULES)
    )


def gained(verdict: Verdict) -> Decimal:
    """Pounds its trades made after costs, summed."""
    with localcontext(ARITHMETIC):
        return sum((p.gain for p in verdict.trades), Decimal(0))


def best(verdicts: Sequence[Verdict]) -> Verdict:
    """The verdict that earned best in-sample: a pass first, then one whose trades earned after
    costs, then the most standard errors (a missing t, under two trades, as nothing), then the most
    gained; of a tie, the first. Never `rung.standing`, the worst fold's key, which ranks a thin
    loser above a well-tried earner; nor t alone, which counts each trade's planted stop (G2)."""
    return max(
        verdicts, key=lambda v: (v.answer is Answer.PASS, gained(v) > 0, v.t or 0, gained(v))
    )


@dataclass(frozen=True)
class Choice:
    """One line's walk: each fold's chosen rule in-sample beside it out of sample, and the trials
    of the newest choice corrected for their number."""

    line: Line
    walked: Walked[Verdict]  #: oldest fold first; inside is the chosen rule's in-sample verdict
    luck: tuple[Corrected, ...]  #: every rule of the newest fold's in-sample trials
    data: str  #: sha256 of the line's bars read

    @property
    def trades(self) -> tuple[Priced, ...]:
        """Every out-of-sample trade of the chosen rules, fold by fold."""
        return tuple(p for fold in self.walked.folds for p in fold.outside.trades)

    @property
    def mean(self) -> Decimal | None:
        """The out-of-sample mean gain after costs; None with no trade."""
        with localcontext(ARITHMETIC):
            gains = [p.gain for p in self.trades]
            return sum(gains, Decimal(0)) / len(gains) if gains else None

    @property
    def rule(self) -> str | None:
        """The newest fold's choice, only if the choices earned out of sample after costs."""
        earned = self.mean is not None and self.mean > 0
        return self.walked.folds[-1].inside.key.cell.strategy if earned else None

    @property
    def words(self) -> str:
        """What the line's row says: its rule or none, and the figures behind it."""
        worst, sym = self.walked.worst.outside, self.line.symbol
        mean = "no trade" if self.mean is None else f"{self.mean * 100:.2f}%"
        luck_ = ", ".join(f"{c.key.cell.strategy} {c.corrected:.3f}" for c in self.luck)
        head = f"{sym}: {self.rule}" if self.rule else f"{sym}: no rule earns its costs on {sym}"
        return (
            f"{head}; out of sample {mean} mean gain after costs on {len(self.trades)} trades; "
            f"worst fold {worst.answer.name} ({worst.key.cell.start} to {worst.key.cell.end}, "
            f"t {'n/a' if worst.t is None else f'{worst.t:.2f}'}); {len(TREND_RULES)} rules tried, "
            f"corrected chance {luck_}; data {self.data[:12]}"
        )


def choose(line: Line, series: Sequence[Bar], settings: Settings, rates: Rates) -> Choice:
    """The line's whole history walked forward over the ladder's count of folds (`folds.YEARS`),
    each fold's choice made on the history before it and judged on the fold alone."""
    window = Cell(TREND_RULES[0], line, series[0].day, series[-1].day)
    steps, trials = [], tuple[Verdict, ...]()
    for inside, outside in folds.cut(window, series, folds.YEARS):
        trials = tried(line, inside.start, inside.end, series, settings, rates)
        chosen = best(trials)
        out = Cell(chosen.key.cell.strategy, line, outside.start, outside.end)
        steps.append(Fold(chosen, rung.judge(cell.run(out, series), series, settings, rates)))
    data = cell.key(window, series).data
    return Choice(line, Walked(tuple(steps)), luck.correct(trials, 0), data)


def report(home: Path) -> str:
    """Every WATCHLIST line's choice, whole: the code version and the run id first; a line the
    history lacks, or too short to fold, is named in its row and never stops the rest."""
    #: the ladder's door: bars to `ladder.END`, the last day its pounds per dollar are held
    read, rates, settings = history_bars.reader(home), history_bars.pounds(home), Settings(CAPITAL)
    rows = []
    for line in universe.WATCHLIST:
        try:
            rows.append(choose(line, read(line), settings, rates).words)
        except (LookupError, ValueError) as why:  #: named in its row (pattern 20)
            rows.append(f"{line.symbol}: not judged: {why}")
    run = hashlib.sha256("\n".join([cell.LOADED, *rows]).encode()).hexdigest()[:12]
    head = f"hand choice, run {run}, code {cell.LOADED[:12]}: machinery, not a ladder pass"
    return "\n".join([head, *rows]) + "\n"


def main(argv: Sequence[str]) -> int:
    """`python -m lab.hand_choice <data home> <out>`: the whole choice written to out."""
    if len(argv) != 2:
        sys.exit("usage: python -m lab.hand_choice <data home> <out>")
    home, out = map(Path, argv)
    out.write_text(report(home), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
