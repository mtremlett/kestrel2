"""The path check: each step from the board to a paper ticket asked in order."""

import contextlib
import io
import json
import sys
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np

from desk import bars
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    feasibility,
    history_bars,
    judge_counted,
    judge_facts,
    judge_final,
    judge_fresh,
    judge_rates,
    judge_ticket,
    ladder,
    promotion,
)
from lab import judge_board as jb


class Broken(Exception):
    """A step of the path that does not answer, with the reason, and the box that owns it when
    that is not the step's own."""

    def __init__(self, why: str = "", owner: str | None = None) -> None:
        super().__init__(why)
        self.owner = owner


@dataclass(frozen=True)
class Step:
    """One step: its name, its question, and the box that owns its failure."""

    name: str
    ask: Callable[[Path], None]
    owner: str


@dataclass(frozen=True)
class Result:
    """One step asked: whether it answered, its time, why it failed and who owns the failure."""

    name: str
    answered: bool
    seconds: float
    why: str
    owner: str


@dataclass(frozen=True)
class Answer:
    """The walk: the steps asked, in order, and the first broken one if any."""

    asked: tuple[Result, ...]

    @property
    def broken(self) -> str | None:
        """The first step that did not answer."""
        return next((r.name for r in self.asked if not r.answered), None)

    @property
    def whole(self) -> bool:
        """True only when every step asked answered."""
        return self.broken is None


def walk(steps: Sequence[Step], home: Path) -> Answer:
    """Ask each step in order; stop after the first that is broken."""
    asked: list[Result] = []
    for step in steps:
        start = time.perf_counter()
        why, owner = "", step.owner
        try:
            step.ask(home)
        except Broken as broken:
            why, owner = str(broken) or "broken without a reason", broken.owner or step.owner
        asked.append(Result(step.name, not why, time.perf_counter() - start, why, owner))
        if why:
            break
    return Answer(tuple(asked))


def said(answer: Answer) -> str:
    """The one machine-readable answer, in the shape the runner's gate reads: whether the path
    is whole (`ok`), the first broken step, and each step asked with the box owning its failure."""
    steps = [
        {"name": r.name, "ok": r.answered, "seconds": r.seconds, "why": r.why, "box": r.owner}
        for r in answer.asked
    ]
    return json.dumps({"ok": answer.whole, "first_broken": answer.broken, "steps": steps})


FILE_A_ROW = "file a row"  #: a wired step that breaks is a new fault: no open box owns it
STRATEGY = "dual momentum"  #: the one real strategy of the board's four the market is planted for
SEED, FIRST = 1, date(2006, 1, 2)  #: every named crash inside
PLANTED_DAYS = (ladder.END - FIRST).days + 1  #: days to the window's end, its last year with them
DRAWN_DAYS = 5675  #: days to mid-2021, whose draws chose the drifts below; later ones are apart
DRIFT = (0.0004, 0.0, *(0.0,) * 7, 0.0001)  #: US shares rise; developed shares trend (`SPELLS`)
#: the night after the planted market's last session: when its ticket is made
PLANTED_NIGHT = datetime.combine(FIRST + timedelta(PLANTED_DAYS), datetime.min.time(), UTC)
SPELL, SPELLS = 1000, (0.0015, -0.0007)  #: up, then down, four years each: an edge in the order
#: of days chance sees (rising alike, chance passed 0 seeds of 10; walk and chance pass 11 of 11)
SPREAD = (0.0, *(0.01,) * 8, 0.001)  #: cash, last, rises slowly and barely moves
JUDGED = jb.FILED + timedelta(1)  #: the board's files are dated the day before
PLANTED_FX = Decimal("0.8")  #: the planted market's pounds a dollar
ROW, KILL = Path("board_row.txt"), "fall: 100; losers: 5"  #: the row said; the plan's condition


def plant(home: Path, fall: float = 0.0) -> None:
    """The known-answer market: the ten funds' dividend-in twins, written by the store's one
    writer, on which the planted strategy passes every rung asked, its last year with it; or, told
    a `fall`, loses that share of US shares, which it then holds, in one night of that last year."""
    rng, later = np.random.default_rng(SEED), np.random.default_rng(SEED + 1)
    days = [d for d in (FIRST + timedelta(n) for n in range(PLANTED_DAYS)) if d.weekday() < 5]
    drawn = sum(d < FIRST + timedelta(DRAWN_DAYS) for d in days)
    crash = np.array([d == history_bars.SEALED_TO + timedelta(200) for d in days])
    spells = np.where(np.arange(len(days)) // SPELL % 2 == 0, *SPELLS)  #: EFA's trend
    with bars.writing(home / bars.LIVE) as opened:
        for fund, drift, spread in zip(jb.funds(), DRIFT, SPREAD, strict=True):
            noise = (rng.normal(0, spread, drawn), later.normal(0, spread, len(days) - drawn))
            trend = spells if fund == jb.funds()[1] else 0.0
            if fund == jb.funds()[0]:
                trend = crash * np.log(1 - fall)
            closes = 100 * np.exp(np.cumsum(drift + trend + np.concatenate(noise)))
            line = replace(fund, symbol=fund.symbol + TAG)
            opened.days(
                line,
                [Bar(d, *(Decimal(f"{c:.2f}"),) * 4, 0) for d, c in zip(days, closes, strict=True)],
            )


#: the planted strategy's own facts, whole: the planted market is its own ten-fund mix
PLANTED_FACTS = {"market": judge_facts.MIX, "fill": "next open", "figures": "none printed"}


@contextlib.contextmanager
def facts_planted() -> Iterator[None]:
    """The planted strategy's facts whole while the path asks the board, then as they were: they
    are never written down for the real one."""
    real = judge_facts.RULE_FACTS
    judge_facts.RULE_FACTS = {**real, STRATEGY: PLANTED_FACTS}
    try:
        yield
    finally:
        judge_facts.RULE_FACTS = real


@facts_planted()
def board(home: Path) -> None:
    """The board judges the planted strategy on the planted market through its one price door,
    keeping its final answer in the home as its own command does; its row is said to the next."""
    plant(home)
    ladder = judge_counted.mark()  #: the path is asked here, not the ladder's rates: count planted
    judge_counted.keep(home, ladder, judge_rates.MEASURED, (), datetime.now())
    judge_counted.attacked(home, (), datetime.now())  #: RB-1270: every attack refused, whole
    try:
        sealed = history_bars.reader(home, sealed=True)
        row = jb.command(sealed, JUDGED, only=STRATEGY, keep=home)[0]
        opened = jb._door(home, STRATEGY, opened=True)
        again = jb.command(opened, JUDGED, only=STRATEGY, keep=home)
        jb.keep_last_year(home, STRATEGY, again, JUDGED)
    except ValueError as why:  #: the board's refusal by name
        raise Broken(f"the board refused the planted market: {why}", FILE_A_ROW) from why
    (home / ROW).write_text(row, encoding="utf-8")


def final(home: Path) -> None:
    """The final judge's answer, as the board's own row says it: passed."""
    row = (home / ROW).read_text(encoding="utf-8")  # bounded: the one row the board step wrote
    row = row.removesuffix(f"; judged {JUDGED}")
    if jb.FINAL not in row:
        raise Broken(f"the board's row ends with no final answer: {row}", FILE_A_ROW)
    said = row.rpartition(jb.FINAL)[2]
    if said.startswith(jb.NONE_YET):
        raise Broken(f"{STRATEGY} has {said}: the board asks every rung but these", FILE_A_ROW)
    if said != jb.PASSED:
        raise Broken(f"{STRATEGY}, planted to pass, was given: {said}", FILE_A_ROW)


def kept(home: Path) -> None:
    """The final answer kept by its one writer in the home the board was given: once on the sealed
    prices and once on the last year opened, passed both times."""
    path = home / judge_final.VERDICTS
    mine: list[dict[str, object]] = []
    if path.exists():
        with path.open(encoding="utf-8") as rows:
            mine = [r for r in map(json.loads, rows) if r["strategy"] == STRATEGY]
    if [r["verdict"] for r in mine] != [jb.PASSED] * 2:
        raise Broken(f"{STRATEGY}'s kept answers: {mine}, two passed expected", FILE_A_ROW)


def agate(home: Path) -> None:
    """The A-GATE count's own command reads the kept answer and names the strategy passed."""
    with contextlib.redirect_stdout(io.StringIO()) as out:
        feasibility.main({"KESTREL2_DATA": str(home)}, [])
    said = out.getvalue()
    if STRATEGY not in said.partition(": ")[2].partition(" passed,")[0].split(", "):
        raise Broken(f"the A-GATE count does not name {STRATEGY}: {said.strip()}", FILE_A_ROW)


def candidate(home: Path) -> promotion.Judged:
    """Promotion's candidate for the planted strategy, named in a plan with its kill condition."""
    plan = f"{{graduate: {STRATEGY}; declared: {jb.FILED}; {KILL}}}"
    try:
        named = promotion.graduates(plan, home)
    except ValueError as why:
        raise Broken(f"promotion names no candidate: {why}", FILE_A_ROW) from why
    found = [c for c in named if isinstance(c, promotion.Judged) and c.strategy == STRATEGY]
    if not found:
        raise Broken(f"promotion names {named}, not {STRATEGY} from its kept answer", FILE_A_ROW)
    return found[0]


def promoted(home: Path) -> None:
    """Promotion names the planted strategy a candidate from its kept answer."""
    candidate(home)


def ticket(home: Path) -> None:
    """A paper ticket made, never sent, for the promoted candidate by the desk's own rule."""
    name = candidate(home).strategy
    read = judge_fresh.reader(home, PLANTED_NIGHT)

    def twin(line: Line) -> Sequence[Bar]:
        """The planted store holds only the dividend-in twins: they stand in for the funds too."""
        return read(replace(line, symbol=line.symbol.removesuffix(TAG) + TAG))

    try:
        made = judge_ticket.make(name, twin, home, PLANTED_FX, now=PLANTED_NIGHT)
    except ValueError as why:
        raise Broken(f"no paper ticket for the promoted {name}: {why}", FILE_A_ROW) from why
    if not made:
        raise Broken(f"the promoted {name}'s ticket holds no buy", FILE_A_ROW)


STEPS = (
    Step("board", board, FILE_A_ROW),
    Step("final", final, FILE_A_ROW),
    Step("kept", kept, FILE_A_ROW),
    Step("agate", agate, FILE_A_ROW),
    Step("promotion", promoted, FILE_A_ROW),
    Step("ticket", ticket, FILE_A_ROW),
)


def main() -> int:
    """Walk the real path in a temporary home and print the one answer; a red answer is data."""
    with tempfile.TemporaryDirectory() as home:
        sys.stdout.write(said(walk(STEPS, Path(home))) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
