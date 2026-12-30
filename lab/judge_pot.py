"""judge_pot - A NAMED SET OF BOOKS JUDGED AS ONE POT: its luck, its gain over the market, its falls

The books are the ones given, by name, never chosen here. They are weighed from the early days alone
(`judge_together.one_book`) and the pot is judged on the later days only, three answers: the luck
figure against the ladder's mark, the yearly gain over the market scaled to the pot's own swing,
and the share of a year's days drawn again in runs in which the pot falls no more than 20 per cent,
against 95 in 100. It passes only when all three stand. No rung, mark or ticket reads it. Beside it
the command tells how many different bets the books hold (`real_bets`), which moves no answer.

With the data home given, only the list of names frozen there first (`freeze`) is judged, once at
each level of costs, and its verdict is kept beside the list. The command freezes it too:
`freeze NAME...`; otherwise it takes the file of books."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_luck, judge_rung_luck, judge_survival, judge_together
from lab.real_bets import real_bets

POT_FALL = 0.20  #: the worst fall the pot may have
POT_INSIDE = 0.95  #: of the years drawn again, the share that must stay inside it
POT_DRAW = 1
FROZEN_LIST = Path("judge", "pot_list.json")  #: the list judged as the pot, under the data home
POT_VERDICTS = Path("judge", "pot_verdicts.jsonl")  #: a row each time it was judged


@dataclass(frozen=True)
class Verdict:
    """The pot's three answers and whether all three stand."""

    luck: float
    over_market: float
    inside: float
    passed: bool


def judge(
    books: list[judge_book.Book], market: NDArray[np.float64], insample: int, seed: int = POT_DRAW
) -> Verdict:
    """The pot of `books` (weights from the first `insample` days) judged on the later days."""
    if len(market) != books[0].returns.size or not 0 < insample < len(market) - 2:
        raise ValueError(f"market {len(market)} days, insample {insample}: no later days to judge")
    pot = judge_together.one_book(books, insample).returns[insample:]
    later = market[insample:]
    mark = dict(judge_rung_luck.LUCK.marks)["mark"]
    read = judge_luck.read(judge_book.Book((), pot), 0.0, judge_luck.FEWEST_TRADES, mark)
    if not isinstance(read, judge_luck.Read):
        raise ValueError(f"the pot cannot be read: {read.why}")
    if float(later.std()) == 0.0:
        raise ValueError("the market does not move after the early days")
    gain = pot.mean() - later.mean() * pot.std() / later.std()
    drawn = judge_survival.calm(pot)[judge_survival.days_drawn(pot.size, 1, seed)]
    path = np.cumprod(1 + drawn, axis=1)
    peak = np.maximum(np.maximum.accumulate(path, axis=1), 1.0)
    inside = float(np.mean(np.max(1 - path / peak, axis=1) <= POT_FALL))
    over = float(gain) * judge_survival.YEAR
    return Verdict(
        read.figure, over, inside, read.figure >= mark and over > 0 and inside >= POT_INSIDE
    )


def freeze(data: Path, names: list[str], day: date) -> None:
    """Write the pot's list down with its day; the first stands, and another list is refused."""
    books = sorted(names)
    if not books or len(set(books)) != len(books):
        raise ValueError(f"a pot's list names one or more books, each once: {books}")
    file = data / FROZEN_LIST
    if file.exists():
        first = json.loads(file.read_text(encoding="utf-8"))  # bounded: one frozen list
        if first["books"] != books:
            raise ValueError(f"another list was frozen on {first['frozen']}: {first['books']}")
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"frozen": str(day), "books": books}), encoding="utf-8")


def _unjudged(data: Path, books: list[str], costs: float) -> None:
    """Refuse books that are not the frozen list, or that list already judged at these costs."""
    file, kept = data / FROZEN_LIST, data / POT_VERDICTS
    if not file.exists():
        raise ValueError(f"no list is frozen in {file}: freeze it before judging")
    listed = json.loads(file.read_text(encoding="utf-8"))  # bounded: one frozen list
    if books != listed["books"]:
        raise ValueError(f"not the list frozen on {listed['frozen']}: {listed['books']}")
    rows = kept.read_text(encoding="utf-8") if kept.exists() else ""  # bounded: a row a cost level
    for row in map(json.loads, rows.splitlines()):
        if row["books"] == books and row["times_true_costs"] == costs:
            raise ValueError(f"the list is judged once: it was on {row['day']}, in {kept}")


def main(file: Path, data: Path | None = None) -> int:
    """Judge the books of a JSON file (insample, market, books by name) and say it; 0 if passed.

    With `data`, the file also says `times_true_costs`, and the verdict is kept there."""
    said = json.loads(file.read_text(encoding="utf-8"))  # bounded: one named file of books
    names = sorted(said["books"])
    if data is not None:
        _unjudged(data, names, said["times_true_costs"])
    books = [judge_book.Book((), np.array(said["books"][name])) for name in names]
    today, crash = real_bets({name: np.array(days) for name, days in said["books"].items()})
    got = judge(books, np.array(said["market"]), int(said["insample"]))
    if data is not None:
        row = {"day": str(datetime.now(UTC).date()), "books": names}
        row |= {"times_true_costs": said["times_true_costs"]} | asdict(got)
        with (data / POT_VERDICTS).open("a", encoding="utf-8") as kept:
            kept.write(json.dumps(row) + "\n")
    sys.stdout.write(
        f"luck {got.luck:.2f}, yearly gain over the market {got.over_market:.4f}, "
        f"years inside {POT_FALL:.0%} fall {got.inside:.1%} (need {POT_INSIDE:.0%}): "
        f"{'PASS' if got.passed else 'FAIL'}\n"
        f"real bets {today:.2f} of {len(books)}, {crash:.2f} in a crash\n"
    )
    return 0 if got.passed else 1


def command(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`freeze NAME...` keeps the pot's list with today's day; a file of books is judged by `main`.

    A refused freeze is 2, and so is one with no data home to keep it in."""
    home = env.get("KESTREL2_DATA")
    if argv[0] != "freeze":
        return main(Path(argv[0]), Path(home) if home else None)
    if not home:
        sys.stderr.write("freeze refused: KESTREL2_DATA names no data home\n")
        return 2
    try:
        freeze(Path(home), list(argv[1:]), datetime.now(UTC).date())
    except ValueError as refused:
        sys.stderr.write(f"freeze refused: {refused}\n")
        return 2
    sys.stdout.write(f"the pot's list is frozen: {', '.join(sorted(argv[1:]))}\n")
    return 0


if __name__ == "__main__":
    sys.exit(command(sys.argv[1:], os.environ))
