"""judge_pot - A NAMED SET OF BOOKS JUDGED AS ONE POT: its luck, its gain over the market, its falls

The books are the ones given, by name, never chosen here. What cash paid each day is taken off
every book and off the market first. The books are weighed from the early days alone
(`judge_together.one_book`) and the pot is judged on the later days only: its luck figure against
the ladder's mark; the yearly gain left once its own share of the market is taken off, which must
stand that same mark of errors above nothing; and the share of a year's days drawn again in runs in
which the pot, as held, cash and all, falls no more than 20 per cent, against 95 in 100. It passes
only when all stand and the luck rung's own stop does not call it too good to be true. No rung,
mark or ticket reads it. Beside it the command tells how many different bets the books hold
(`real_bets`), which moves no answer.
Nor does the count, kept with the verdict, of judged days that came after the list was frozen.

With the data home given, only the list of names frozen there first (`freeze`) is judged, once at
each level of costs, and its verdict is kept beside the list. The command freezes it too:
`freeze NAME...`; `range FILE` tells the gain to expect over the A-GATE's sixty paper sessions, from
the frozen books at true costs, and writes nothing; otherwise it takes the file of books."""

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

from desk.streak import SIXTY
from lab import judge_book, judge_luck, judge_rung_luck, judge_survival, judge_together
from lab.real_bets import real_bets

POT_FALL = 0.20  #: the worst fall the pot may have
POT_INSIDE = 0.95  #: of the years drawn again, the share that must stay inside it
POT_DRAW = 1
LEFTOVER_IS_ROUNDING = 1e-9  #: of the pot's swing: less left over is rounding
FROZEN_LIST = Path("judge", "pot_list.json")  #: the list judged as the pot, under the data home
POT_VERDICTS = Path("judge", "pot_verdicts.jsonl")  #: a row each time it was judged


@dataclass(frozen=True)
class Verdict:
    """The pot's answers and whether all of them stand."""

    luck: float
    over_market: float
    errors: float  #: how many the gain over the market stands above nothing
    inside: float
    too_good: bool
    passed: bool


def _later(
    books: list[judge_book.Book], market: NDArray[np.float64], insample: int
) -> NDArray[np.float64]:
    """The pot's later days, its weights read from the first `insample` days."""
    if len(market) != books[0].returns.size or not 0 < insample < len(market) - 2:
        raise ValueError(f"market {len(market)} days, insample {insample}: no later days to judge")
    return judge_together.one_book(books, insample).returns[insample:]


def _paths(pot: NDArray[np.float64], seed: int) -> NDArray[np.float64]:
    """What one pound becomes, day by day, in each year of the pot's days drawn again."""
    drawn = judge_survival.calm(pot)[judge_survival.days_drawn(pot.size, 1, seed)]
    return np.cumprod(1 + drawn, axis=1)


def _errors(left: NDArray[np.float64], pot: NDArray[np.float64]) -> float:
    """Widened errors what is left of the pot stands above nothing; nothing where all that is left
    is the rounding of a pot that is its share of the market."""
    return judge_luck.stand(left) if left.std() > LEFTOVER_IS_ROUNDING * pot.std() else 0.0


def judge(
    books: list[judge_book.Book],
    market: NDArray[np.float64],
    cash: NDArray[np.float64],
    insample: int,
    seed: int = POT_DRAW,
) -> Verdict:
    """The pot of `books` (weights from the first `insample` days) judged on the later days."""
    if cash.shape != market.shape or not np.isfinite([cash, market]).all():
        raise ValueError(f"cash {cash.size} days, market {market.size}: one figure each day asked")
    over_cash = [judge_book.Book((), book.returns - cash) for book in books]
    pot = _later(over_cash, market - cash, insample)
    later = (market - cash)[insample:]
    mark = dict(judge_rung_luck.LUCK.marks)["mark"]
    book = judge_book.Book((), pot)
    read = judge_luck.read(book, 0.0, judge_luck.FEWEST_TRADES, mark)
    if not isinstance(read, judge_luck.Read):
        raise ValueError(f"the pot cannot be read: {read.why}")
    if float(later.std()) == 0.0:
        raise ValueError("the market does not move after the early days")
    share = np.cov(pot, later)[0, 1] / later.var(ddof=1)
    left = pot - share * later
    errors = _errors(left, pot)
    stopped = judge_rung_luck.too_good(book) or judge_rung_luck.paper_only(book)
    path = _paths(pot + cash[insample:], seed)
    peak = np.maximum(np.maximum.accumulate(path, axis=1), 1.0)
    inside = float(np.mean(np.max(1 - path / peak, axis=1) <= POT_FALL))
    passed = read.figure >= mark and errors >= mark and inside >= POT_INSIDE and not stopped
    over = float(left.mean()) * judge_survival.YEAR
    return Verdict(read.figure, over, errors, inside, stopped, passed)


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


def _frozen(data: Path, books: list[str]) -> date:
    """The day the list was frozen; books that are not that list are refused."""
    file = data / FROZEN_LIST
    if not file.exists():
        raise ValueError(f"no list is frozen in {file}: freeze it before judging")
    listed = json.loads(file.read_text(encoding="utf-8"))  # bounded: one frozen list
    if books != listed["books"]:
        raise ValueError(f"not the list frozen on {listed['frozen']}: {listed['books']}")
    return date.fromisoformat(listed["frozen"])


def _unjudged(data: Path, books: list[str], costs: float) -> date:
    """The list's frozen day; refused as `_frozen` does, or once judged at these costs."""
    frozen = _frozen(data, books)
    kept = data / POT_VERDICTS
    rows = kept.read_text(encoding="utf-8") if kept.exists() else ""  # bounded: a row a cost level
    for row in map(json.loads, rows.splitlines()):
        if row["books"] == books and row["times_true_costs"] == costs:
            raise ValueError(f"the list is judged once: it was on {row['day']}, in {kept}")
    return frozen


def _unseen(days: list[str], judged: int, frozen: date) -> tuple[int, str]:
    """How many of the last `judged` days came after the list was frozen, and the line saying so;
    a file naming no days counts none."""
    count = sum(date.fromisoformat(day) > frozen for day in days[-judged:])
    none = "" if count else ": no unseen evidence" + ("" if days else " (the file names no days)")
    told = f"{count} of the {judged} judged days came after the list was frozen on {frozen}"
    return count, f"{told}{none}\n"


def main(file: Path, data: Path | None = None) -> int:
    """Judge the books of a JSON file (insample, market, cash, books by name); 0 if passed.

    With `data`, the file also says `times_true_costs`, and the verdict is kept there."""
    said = json.loads(file.read_text(encoding="utf-8"))  # bounded: one named file of books
    if "cash" not in said:
        raise ValueError(f"{file} says nothing of cash, what it paid each day: it is not judged")
    names = sorted(said["books"])
    frozen = None if data is None else _unjudged(data, names, said["times_true_costs"])
    market, cash = np.array(said["market"]), np.array(said["cash"])
    held = {name: np.array(said["books"][name]) for name in names}
    real_bets(held)  #: a book that never moves is refused before cash, taken off, makes it move
    today, crash = real_bets({name: days - cash for name, days in held.items()})
    books = [judge_book.Book((), days) for days in held.values()]
    insample, days = int(said["insample"]), said.get("days", [])
    if days and len(days) != len(market):
        raise ValueError(f"{file}: {len(days)} days named for {len(market)} gains")
    got = judge(books, market, cash, insample)
    unseen = ""
    if data is not None and frozen is not None:
        count, unseen = _unseen(days, len(market) - insample, frozen)
        row = {"day": str(datetime.now(UTC).date()), "books": names}
        row |= {"times_true_costs": said["times_true_costs"]} | asdict(got) | {"unseen_days": count}
        with (data / POT_VERDICTS).open("a", encoding="utf-8") as kept:
            kept.write(json.dumps(row) + "\n")
    sys.stdout.write(
        f"luck {got.luck:.2f}, yearly gain over the market {got.over_market:.4f} "
        f"({got.errors:.2f} errors){', too good to be true' if got.too_good else ''}, "
        f"years inside {POT_FALL:.0%} fall {got.inside:.1%} (need {POT_INSIDE:.0%}): "
        f"{'PASS' if got.passed else 'FAIL'}\n"
        f"real bets {today:.2f} of {len(books)}, {crash:.2f} in a crash\n"
        f"{unseen}"
    )
    return 0 if got.passed else 1


def expected(file: Path, data: Path) -> tuple[float, float]:
    """The ends of the middle `POT_INSIDE` of the frozen pot's gains over the sixty sessions, in
    per cent of the capital, from its file of books at the true costs."""
    said = json.loads(file.read_text(encoding="utf-8"))  # bounded: one named file of books
    names = sorted(said["books"])
    _frozen(data, names)
    if (costs := said.get("times_true_costs")) != 1:
        raise ValueError(f"paper pays the true costs once, {file} says times_true_costs {costs}")
    books = [judge_book.Book((), np.array(said["books"][name])) for name in names]
    pot = _later(books, np.array(said["market"]), int(said["insample"]))
    if pot.size < SIXTY or not np.isfinite(pot).all():
        raise ValueError(f"{file}: {pot.size} later days, {SIXTY} asked, each gain a number")
    gains = (_paths(pot, POT_DRAW)[:, SIXTY - 1] - 1) * 100
    low, high = np.quantile(gains, [(1 - POT_INSIDE) / 2, (1 + POT_INSIDE) / 2])
    return float(low), float(high)


def _tell_range(files: Sequence[str], home: str | None) -> int:
    """Say the range as the command that writes it down; 2 with the reason when refused."""
    try:
        if not home:
            raise ValueError("KESTREL2_DATA names no data home")
        if len(files) != 1:
            raise ValueError(f"takes one file of books, got {len(files)}")
        low, high = expected(Path(files[0]), Path(home))
    except (ValueError, OSError) as refused:
        sys.stderr.write(f"range refused: {refused}\n")
        return 2
    sys.stdout.write(f"python -m lab.feasibility range {low:.2f} {high:.2f}\n")
    return 0


def command(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`freeze NAME...` keeps the pot's list with today's day; `range FILE` tells the
    gain to expect over the sixty sessions; a file of books is judged by `main`.

    A refused freeze, range or judging is 2, and so is a freeze or range with no data home."""
    home = env.get("KESTREL2_DATA")
    if argv[0] == "range":
        return _tell_range(argv[1:], home)
    if argv[0] != "freeze":
        try:
            return main(Path(argv[0]), Path(home) if home else None)
        except (ValueError, OSError) as refused:
            sys.stderr.write(f"judge refused: {refused}\n")
            return 2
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
