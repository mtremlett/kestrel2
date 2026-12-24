"""ladder_set_tens - WHICH catalogue rules a set can pool, and in which set of ten (his 12 Dec:
"create sets of 10 and then chain them all"). Reads the catalogue; `ten1` and `ten2` judge the
tens. A rule that decides on its own daily prices, stands in no other set and is no
measuring baseline is placed, in catalogue order; a rule no set can pool is named with the
reason the code gives, never forced in."""

from __future__ import annotations

from pathlib import Path

from desk.strategy import Timeframe as Span
from lab import rulebook
from lab.ladder import Plan
from lab.ladder_epon import eponymous
from lab.ladder_set_epon import epon, pooled, store
from lab.ladder_set_simple import WEATHER
from lab.spec import Reads, Spec

NIGHT_AND_DAY = ("overnight_baseline", "same_day_baseline")  #: controls, no published rule
SIZE = 10  #: most rules in one set
VIDEO = (
    "video_donchian_20",
    "video_ema_cross_9_21",
)  #: his video rules: a set of their own judges them


#: Sets TEN1 and TEN2: each the next ten rules `tens` places, on EPON's lines, judged on the pool.
PLANS = tuple(
    Plan(
        f"TEN{n}",
        f"set TEN{n}: does a catalogue rule earn on a line the store holds, judged on the pool?",
        f"TEN{n}",
        pooled=True,
    )
    for n in (1, 2)
)


def judge(home: Path, n: int) -> str:
    """Set TEN`n` (1 or 2) on the store's lines, on the pool, under its own register."""
    make, pounds, held = store(home)
    rules = tens()[n - 1]
    return epon(home, make(), pounds, held, rules=rules, go=pooled(make), plan=PLANS[n - 1])


def refusal(spec: Spec) -> str | None:
    """Why no set can pool this rule, or None when one can: the code's own reason."""
    if spec.reads is not Reads.OWN:
        return f"it reads {spec.reads.value} bars; the cell the pool feeds refuses all but its own"
    if spec.span is not Span.DAILY:
        return f"it reads {spec.span.value} bars, and no daily set judges it"
    if spec.name in VIDEO:
        return "a set of its own judges his video rules"
    if spec.name in WEATHER:
        return "set SIMPLE already judges it, in its weather"
    return None


def placeable(
    book: Path | None = None, folder: Path | None = None
) -> tuple[tuple[str, ...], dict[str, str]]:
    """The rules a new set can pool, in catalogue order, and each rule none can, with its reason.
    EPON's rules and the two baselines are neither."""
    specs, held = rulebook.specs(book, folder), set(eponymous(book=book)) | set(NIGHT_AND_DAY)
    left = {n: s for n, s in specs.items() if n not in held}
    named = {n: why for n, s in left.items() if (why := refusal(s))}
    return tuple(n for n in left if n not in named), named


def tens(book: Path | None = None, folder: Path | None = None) -> tuple[tuple[str, ...], ...]:
    """The placeable rules in sets of at most ten, in catalogue order."""
    rules = placeable(book, folder)[0]
    return tuple(rules[i : i + SIZE] for i in range(0, len(rules), SIZE))
