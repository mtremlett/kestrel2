"""Each researched strategy page counted in exactly one state, the furthest it has reached."""

import os
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from lab import judge_results
from lab.judge_final import Verdict


class State(Enum):
    """Where a page stands; later members are further along."""

    NEEDS_DATA = "needs data"
    NEEDS_BLOCK = "needs one block"
    RUNS_TODAY = "runs today"
    ROW_ON_MAIN = "row on main"
    FROZEN = "frozen"
    REFUSED = "refused at a rung"
    JUDGED = "judged"
    TICKET = "ticket"


_SORTS = {
    "DATA": State.NEEDS_DATA,
    "ONE BLOCK": State.NEEDS_BLOCK,
    "RUNS TODAY": State.RUNS_TODAY,
}


@dataclass(frozen=True)
class Page:
    """One researched page with what is known of it."""

    name: str
    sort: str = ""
    needs: str = ""
    row: str = ""
    frozen: bool = False
    judged: bool = False
    refused_at: str = ""
    ticket: str = ""


@dataclass(frozen=True)
class Tally:
    """Every page's state, the count of each state, and the pages in no state."""

    states: dict[str, State]
    counts: dict[State, int]
    stateless: tuple[str, ...]


def _state(page: Page) -> State | None:
    """The furthest state a page has reached, or None when nothing is known."""
    if page.ticket:
        return State.TICKET
    if page.judged:
        return State.JUDGED
    if page.refused_at:
        return State.REFUSED
    if page.frozen:
        return State.FROZEN
    if page.row:
        return State.ROW_ON_MAIN
    state = _SORTS.get(page.sort)
    if state is State.NEEDS_BLOCK and not page.needs:
        return None
    return state


def sort_pages(pages: list[Page]) -> Tally:
    """Give each page its one state; a page given twice is refused by name."""
    names = Counter(p.name for p in pages)
    twice = sorted(n for n, k in names.items() if k > 1)
    if twice:
        raise ValueError(f"page given twice: {', '.join(twice)}")
    states: dict[str, State] = {}
    stateless: list[str] = []
    for page in pages:
        state = _state(page)
        if state is None:
            stateless.append(page.name)
        else:
            states[page.name] = state
    return Tally(states, dict(Counter(states.values())), tuple(stateless))


def next_block(pages: list[Page]) -> str | None:
    """The block the most waiting pages need, ties by name; None when no page waits on one."""
    states = sort_pages(pages).states
    wanted = Counter(p.needs for p in pages if states.get(p.name) is State.NEEDS_BLOCK)
    if not wanted:
        return None
    return min(wanted, key=lambda b: (-wanted[b], b))


CARD_FOLDER = Path(__file__).parent / "cards"
FROZEN_BATCH = Path(__file__).parent / "cards_frozen.toml"
LIST_COLUMNS = ("id", "class", "what it needs")


def _listed(listing: Path) -> list[dict[str, str]]:
    """The list's rows by column; a list lacking a column is refused by its name."""
    with listing.open(encoding="utf-8") as fh:
        lines = [ln.rstrip("\n") for ln in fh]
    head = lines[0].split("\t") if lines else []
    for column in LIST_COLUMNS:
        if column not in head:
            raise ValueError(f"{listing} lacks the column {column!r}")
    return [dict(zip(head, ln.split("\t"), strict=False)) for ln in lines[1:] if ln.strip()]


def _rows(name: str) -> list[str]:
    """The page's rows on main: one file named by its id, or one a fund named `<id>-<fund>`."""
    whole = [name] if (CARD_FOLDER / f"{name}.toml").exists() else []
    return whole + sorted(p.stem for p in CARD_FOLDER.glob(f"{name}-*.toml"))


def _page(row: dict[str, str], frozen: set[str], kept: dict[str, dict[str, Any]]) -> Page:
    """One listed page with its rows, frozen marks and newest kept answers read in, its own
    or a fund's: the page stands at the furthest state any of them has reached."""
    name = row["id"]
    rows = _rows(name)
    names = {name, *rows, *(k for k in (*frozen, *kept) if k.startswith(f"{name}-"))}
    said = [kept[n] for n in sorted(names) if n in kept]
    verdicts = {str(s["verdict"]) for s in said}
    refused = [s for s in said if str(s["verdict"]) == Verdict.REFUSED.value]
    failed = [n for n, a in refused[0]["rungs"].items() if not a[0]] if refused else []
    return Page(
        name,
        sort=row["class"],
        needs=row["what it needs"],
        row=rows[0] if rows else "",
        frozen=bool(names & frozen) or Verdict.UNPROVEN.value in verdicts,
        judged=bool(verdicts & {Verdict.PASSED.value, Verdict.PAPER_TRIAL.value}),
        refused_at=(failed[0] if failed else "refused") if refused else "",
    )


def main(argv: list[str], data: Path) -> int:
    """Count the list's pages by state, name each in none and the freeing block; 1 while any."""
    with FROZEN_BATCH.open("rb") as batch:
        frozen = set(tomllib.load(batch).get("rows", {}))
    kept = judge_results.newest(data)
    pages = [_page(r, frozen, kept) for r in _listed(Path(argv[0]))]
    tally = sort_pages(pages)
    out = [f"{s.value}: {tally.counts.get(s, 0)}" for s in State]
    out.append(f"{sum(tally.counts.values()) + len(tally.stateless)} of {len(pages)} pages")
    out.extend(f"in no state: {name}" for name in tally.stateless)
    out.append(f"the block that frees the most pages: {next_block(pages) or 'none'}")
    sys.stdout.write("\n".join(out) + "\n")
    return 1 if tally.stateless else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"])))
