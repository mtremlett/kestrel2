"""golive - MAY GOING LIVE EVEN BE CONSIDERED? A pure answer from records handed to it: the
A-GATE three of three, FIRST-LIGHT ten of ten and no open fault of trading, messages or prices.
It opens no door, reads no live setting and sends nothing; going live stays the operator's alone.
A record that is missing is a no, never a yes, and the best answer is 'may be considered'."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

A_GATE_CRITERIA = 6  #: NORTH_STAR G2: the A-GATE has six criteria (his ruling of 22 Dec)
FAULT_KINDS = ("trading", "messages", "prices")  #: the faults that bar going live
STILL_NEEDS = (  #: what line M11 asks beyond the two gates
    "ISA allowance and transfer",
    "legal records kept",
    "rebuilt on a clean PC within 2 hours",
    "a second person who can sell",
    "a weekly cost line",
)


@dataclass(frozen=True)
class Count:
    """One gate's reading: what is met against what it asks; `have` None is no record."""

    have: int | None
    needed: int


@dataclass(frozen=True)
class Answer:
    """Whether going live may be considered, and each thing that is short."""

    short: tuple[str, ...]

    @property
    def may_be_considered(self) -> bool:
        """Nothing is short."""
        return not self.short

    def says(self) -> str:
        """The answer in plain English, for the operator."""
        if self.may_be_considered:
            return "Going live may be considered (the choice stays his alone)."
        return "No, going live may not be considered: " + "; ".join(self.short) + "."


def _gate(name: str, count: Count) -> list[str]:
    if count.have is None:
        return [f"{name}: no record"]
    if count.have < count.needed:
        return [f"{name}: {count.have} of {count.needed}"]
    return []


def answer(
    a_gate: Count,
    first_light: Count,
    open_faults: Mapping[str, Sequence[str]],
    needs_done: Mapping[str, bool],
) -> Answer:
    """The answer from the two gates, the open faults named by kind and the M11 needs.

    A kind absent from `open_faults`, or a need absent from `needs_done`, has no record
    and reads short; a need recorded False reads 'not done'."""
    asked = Count(a_gate.have, A_GATE_CRITERIA)  # the caller never says how many it asks
    short = _gate("A-GATE", asked) + _gate("FIRST-LIGHT", first_light)
    for kind in FAULT_KINDS:
        if kind not in open_faults:
            short.append(f"{kind} faults: no record")
        elif open_faults[kind]:
            short.append(f"{kind} fault open: {', '.join(open_faults[kind])}")
    for need in STILL_NEEDS:
        if need not in needs_done:
            short.append(f"{need}: no record")
        elif not needs_done[need]:
            short.append(f"{need}: not done")
    return Answer(tuple(short))
