"""ladder_set_simple - SET SIMPLE (REG-01): the simple working rules, each judged only in the
weather it names (`lab/weather.py`), on EPON's lines, under its own register. A later simple rule
is one name in `WEATHER`; a rule whose weather is added or changed is a new trial (`looks`)."""

from __future__ import annotations

from collections.abc import Iterable

from lab import weather
from lab.ladder import Plan

SIMPLE = Plan(
    "SIMPLE", "set SIMPLE: does a simple rule earn in the weather it names?", "SIMPLE", True
)

#: Each rule by its catalogue name, at its catalogue settings, and the weather it is judged in.
WEATHER = {"triple_ema_stack": weather.UP}


def looks(judged: Iterable[tuple[str, str | None]]) -> int:
    """The trials of the (rule, weather) pairs given: one a pair, so a rule judged again in another
    weather, or in none, is a new one."""
    return len(set(judged))
