"""judge_listing - EVERY RULE THE DESK HAS WRITTEN: JUDGED BY THE BOARD, OR REFUSED AND WHY.

One line a rule, `python -m lab.judge_listing`: the board takes it by name, or the class of reason
it cannot and what would feed that class. A rule with neither stops the listing by name. It reads
no price and judges nothing."""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Iterable
from typing import NamedTuple

from desk.grimes import GRIMES
from desk.intraday import ZOO_RULES
from desk.strategy import WIRING
from lab import intraday, judge_board, judge_catalogue, rulebook, search_door, variants
from lab.judge_catalogue import Lacks
from lab.judge_strategies import EIGHT

FED_BY = {  #: what would feed each class of rule the board refuses
    Lacks.MINUTES: "a judge on bars of minutes, and years of such bars for the funds",
    Lacks.OPENS: "a judge's book that prices each fund's open as well as its close",
    Lacks.MARKET: "the market's own series, for Zweig the exchange's daily shares up and down",
    Lacks.FROZEN: "the frozen list's own one run (`search_run`)",
    Lacks.WIRING: "nothing: it is not to be judged",
}


class Listed(NamedTuple):
    """One rule: the class of reason it is refused for and its words, or neither, being judged."""

    name: str
    lacks: Lacks | None = None
    why: str = ""

    def line(self) -> str:
        """The rule's line."""
        if self.lacks is None:
            return f"{self.name}: judged{judge_catalogue.label(self.name)}"
        return f"{self.name}: refused, {self.why}; needs {FED_BY[self.lacks]}"


def written() -> dict[str, object]:
    """Every rule the desk has written, by name, with its class; the board's eight, written as
    functions, have none, nor has the frozen list's, a file each. The zoo's daily rules are
    these under other names."""
    every: dict[str, object] = dict.fromkeys(EIGHT)
    for home in (rulebook.rules(), GRIMES, WIRING, ZOO_RULES, intraday.RULES, intraday.UNSET_RULES):
        every.update(home)
    return every | dict.fromkeys(search_door.names())


def _lacks(name: str) -> tuple[Lacks, str] | None:
    """The class of reason the board does not list the rule and its words, or None."""
    if name not in search_door.names():
        return judge_catalogue.lacks(name)
    why = search_door.refusal(name) or "waits for that list's run"
    return Lacks.FROZEN, Lacks.FROZEN.value.format(why.removeprefix("it "))


def listing(names: Iterable[str] | None = None) -> tuple[Listed, ...]:
    """Each rule judged or refused with its reason, the judged first in the board's own order; one
    the board neither takes nor has a reason for is a fault, by name."""
    taken = judge_board.rules()
    every = tuple(written() if names is None else names)
    judged = [Listed(name) for name in taken if name in every]
    refused = []
    for name in sorted(set(every) - set(taken)):
        why = _lacks(name)
        if why is None or why[0] not in FED_BY:
            raise ValueError(f"{name}: neither judged by the board nor refused with a reason")
        refused.append(Listed(name, *why))
    return (*judged, *refused)


def told() -> tuple[str, ...]:
    """The listing as it is printed: the counts, a line a rule, then each class's count."""
    every = listing()
    classes = Counter(one.lacks for one in every if one.lacks)
    left = sum(classes.values())
    settings = len({v.spec.name for v in variants.family(rulebook.specs())})
    return (
        f"LISTED {len(every)}: judged {len(every) - left}, refused {left}",
        *(one.line() for one in every),
        *(f"{n} {kind.name.lower()}: needs {FED_BY[kind]}" for kind, n in classes.most_common()),
        f"SETTINGS {settings}: the catalogue's filed settings, each counted as a try, none listed",
    )


if __name__ == "__main__":  #: the command: `python -m lab.judge_listing`
    sys.stdout.write("\n".join(told()) + "\n")
