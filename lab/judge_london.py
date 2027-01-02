"""judge_london - HOW THE JUDGE READS A LONDON ROW'S FUNDS.

A London fund's prices with its dividends in come from GRID's London rule (`card_london.bars`),
the row's answer says which of its funds pays nothing, and the true moves asked of it are its New
York funds' alone: the desk's record of them holds no London fund. A New York row is read as
it was."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from types import ModuleType

from desk.lines import TAG, Line
from desk.store import Bar
from lab import card_board, card_london, card_rows


@dataclass
class Door:
    """The command's price door, a London fund asked with its dividends in answered by the London
    rule; every other line, and every price as traded, as the door itself serves it."""

    inner: card_board.Door

    def __post_init__(self) -> None:
        if traded := getattr(self.inner, "traded", None):  #: only a door that serves them
            self.traded: card_board.Door = traded

    def __call__(self, line: Line) -> Sequence[Bar]:
        fund = line.symbol.removesuffix(TAG)
        if line.venue == "LSE" and fund != line.symbol:
            return card_london.bars(fund, self.inner)
        return self.inner(line)


def words(name: str) -> str:
    """What the row's answer says of each of its London funds that pays nothing."""
    row = card_rows.one(name, card_rows.CARDS)
    return "".join(
        f"; {fund} pays nothing, as its issuer says, so its traded prices are its whole return"
        for fund in dict.fromkeys((*row.lines, *row.reads))
        if fund in card_london.PAYS_NOTHING and card_board._home(fund) == "LSE"
    )


def read_by(
    name: str, door: card_board.Door, command: ModuleType
) -> dict[str, tuple[tuple[date, ...], list[float]]]:
    """The command rung's `read_by`, which looks every fund up in New York's list: a London row's
    prices are read here, and the true moves are asked of its New York funds alone."""
    row = card_rows.one(name, card_rows.CARDS)
    if all(card_board._home(fund) != "LSE" for fund in row.lines):
        return dict(command.read_by(name, door))
    whole, out = row.says["prices"] == "with_dividends", {}
    for fund in (f for f in row.reads if f not in card_board._published()):
        bars = card_board._bars(door, fund, whole)
        pence = [float(bar.close * 100) for bar in bars]
        out[fund + TAG * whole] = (tuple(bar.day for bar in bars), pence)
    funds = {*command.funds_of(name), *(fund.removesuffix(TAG) for fund in out)}
    ours = [f for f in sorted(funds) if card_board._home(f) == "US"]
    command.check(door, [card_board._listed(fund) for fund in ours])
    return out
