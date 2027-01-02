"""An author who counts a position still held as his years begin or end: so does the desk."""

from __future__ import annotations

from dataclasses import replace

from test_lab_reproduce import DAYS, _bars, _figure

from lab import reproduce
from lab.reproduce import Figure, Fill, Measure


def _made(figure: Figure, last: int) -> list[str]:
    """Each number made of the figure on the bars up to `last`, to two places."""
    found = reproduce.reproduce(replace(figure, end=DAYS[last]), _bars()[: last + 1]).found
    return [f"{one.measured:.2f}" for one in found]


def test_a_figure_that_counts_open_positions_marks_them_at_the_first_and_last_close() -> None:
    """The Turtles' rule buys bar 20 at 11, sells bar 31 at 19 and buys bar 32 at 25. Its years
    ended on bar 30, the one trade is still held at 20: +81.82%, in the market at 10 closes of 31,
    the last ending the count as a sale does.
    Begun on bar 25 it was held already, from that day's close of 20 to 19: a loss of 5%."""
    numbers = (
        (Measure.TRADES, "1", "0"),
        (Measure.WINNERS, "100", "0"),
        (Measure.MEAN_GAIN, "81.82", "0.01"),
        (Measure.NET_POINTS, "9", "0"),
        (Measure.DRAWDOWN, "0", "0"),
        (Measure.INVESTED, "32.26", "0.01"),
    )
    held = replace(_figure(Fill.CLOSE, *numbers), held=True)
    assert _made(held, 30) == ["1.00", "100.00", "81.82", "9.00", "0.00", "32.26"]
    begun = replace(held, start=DAYS[25])
    assert _made(begun, 31) == ["1.00", "0.00", "-5.00", "-1.00", "5.00", "85.71"]
    #: both ends at once: held from bar 25 to 19, then bought at 25 and still held, unmoved
    assert _made(begun, 32)[:4] == ["2.00", "0.00", "-2.50", "-1.00"]
    #: sold at the close of his first day: nothing of it was held in his years
    assert _made(replace(held, start=DAYS[31]), 33)[:4] == ["1.00", "0.00", "-28.00", "-7.00"]
    #: filled at the next open: bought before his first day, still counted from that day's close,
    #: and the sale given on the last close fills on no bar, so it is held to that close
    opened = replace(held, fill=Fill.NEXT_OPEN, start=DAYS[25])
    assert _made(opened, 31)[:4] == ["1.00", "0.00", "-5.00", "-1.00"]
    #: a figure that does not say so is counted as today: only a trade bought and sold in its years
    plain = replace(held, held=False)
    assert _made(plain, 33)[:4] == ["2.00", "50.00", "22.36", "1.00"]
    assert _made(plain, 32)[:4] == ["1.00", "100.00", "72.73", "8.00"]
    assert _figure(Fill.CLOSE, *numbers).held is False
    kept = [figure.strategy for figure in reproduce.FIGURES if figure.held]
    assert kept == ["trend_50_200"], "the golden cross alone counts what he holds"
