"""london_dividends - THE PAYING LONDON FUNDS, KEPT WITH THEIR DIVIDENDS IN (RB-1219).

Each fund's second history is the desk's own traded price, raised or lowered only by the dividend
step the free archive shows (its adjusted close over its plain one, day to day), from the first
day both hold to the archive's last. A step of more than a tenth keeps nothing and is named. Each
fund is asked once a day, and what that ask came to is said again by every later call of the day."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import archive, bars
from desk.lines import TAG, Line
from desk.store import Bar, Refused
from lab import history_bars, universe

FUNDS = ("ISF", "VUSA", "EQQQ", "IDTL")  #: London's FTSE 100, S&P 500, Nasdaq 100, long US bonds
MOST = Decimal("0.1")  #: a dividend step above this is a misread price, as pence read as pounds


def stepped(
    traded: Sequence[Bar], plain: Sequence[Bar], adjusted: Sequence[Bar]
) -> list[Bar] | str:
    """The traded bars with the archive's dividend steps in; or why none can be made."""
    twin = {b.day: b.close for b in adjusted}
    factors = {
        b.day: twin[b.day] / b.close
        for b in plain
        if b.close > 0 and twin.get(b.day, Decimal(0)) > 0
    }
    both = [b.day for b in traded if b.day in factors]
    if not both:
        return "the archive and the store hold no day in common"
    scale, last = Decimal(1), factors[both[0]]
    steps: dict[date, Decimal] = {}
    for day in sorted(d for d in factors if d >= both[0]):
        step = factors[day] / last
        if abs(step - 1) > MOST:
            return f"a dividend step of {step:.2f} times on {day}"
        scale, last = scale * step, factors[day]
        steps[day] = scale
    out, scale = [], Decimal(1)
    for b in traded:
        if both[0] <= b.day <= max(factors):
            scale = steps.get(b.day, scale)  # a day the archive lacks takes no new step
            o, h, lo, c = (p * scale for p in (b.open, b.high, b.low, b.close))
            out.append(Bar(b.day, o, h, lo, c, b.volume))
    return out


def _made(home: Path, line: Line, traded: Sequence[Bar], day: date) -> str:
    """Ask the archive for one fund and keep its second history; what happened, in a line."""
    twin = replace(line, symbol=line.symbol + TAG, adjusted=True)
    got = archive.gather([line, twin], day, lambda ln, d: archive.fetch(ln, d, home))
    plain, adjusted = got[line], got[twin]
    if isinstance(plain, Refused) or isinstance(adjusted, Refused):
        why = "; ".join(a.reason for a in (plain, adjusted) if isinstance(a, Refused))
        return f"{line.symbol}: no dividends kept: {why}"
    made = stepped(traded, plain, adjusted)
    if isinstance(made, str):
        return f"{line.symbol}: no dividends kept: {made}"
    faults = archive.keep_reference(history_bars.database(home), twin, made)
    left = f"; {len(faults)} days left out, first {faults[0]}" if faults else ""
    kept = len(made) - len(faults)
    return f"{line.symbol}: {kept} days kept with dividends, to {made[-1].day}{left}"


def keep(home: Path) -> list[str]:
    """Each held fund's second history, made at most once a day; a line for each."""
    day = datetime.now(UTC).date()
    said = []
    for line in universe.UNIVERSE:
        if line.venue != "LSE" or line.symbol not in FUNDS:
            continue
        note = home / "london_dividends" / f"{line.symbol}.txt"
        if note.is_file() and (held := note.read_text(encoding="utf-8")).startswith(f"{day} "):
            said.append(held.removeprefix(f"{day} "))
            continue
        try:
            traded = bars.daily(history_bars.database(home), line)
        except (LookupError, FileNotFoundError):
            continue  # no traded price held: not asked for
        if not traded:
            continue
        said.append(_made(home, line, traded, day))
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(f"{day} {said[-1]}", encoding="utf-8")
    return said
