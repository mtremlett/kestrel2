"""Each researched strategy page counted in exactly one state, the furthest it has reached."""

from collections import Counter
from dataclasses import dataclass
from enum import Enum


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
