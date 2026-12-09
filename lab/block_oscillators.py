"""block_oscillators - the spec book's blocks that read an oscillator against its levels:
Lambert's CCI and the close's z-score, each compared on whole sums, never divided, so a
value exactly on its level is not beyond it; Wilder's RSI over its level, and Chande and Kroll's
Stoch RSI; Quong and Soudack's money flow index; and the family's one table for `lab.blocks`."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping
from decimal import MAX_EMAX, MAX_PREC, MIN_EMIN, ROUND_CEILING, Context, Decimal, Inexact, Rounded
from functools import cmp_to_key, partial

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class _Beyond(Block):
    """The last `n` values, this bar's included; `over` says which side of its level fires."""

    def __init__(self, n: int, over: bool) -> None:
        self._values: deque[Decimal] = deque(maxlen=n)
        self._over = over

    def value(self, bar: Bar) -> Decimal:
        """The number of the bar this oscillator reads."""
        raise NotImplementedError

    def beyond(self, gap: Decimal, total: Decimal) -> bool:
        """Whether `gap`, n times this bar's value less the window's sum on the side that
        fires, is beyond the level, the window's sum being `total`."""
        raise NotImplementedError

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._values.append(self.value(bar))
        n = len(self._values)
        if n < (self._values.maxlen or 0):
            return False
        total = sum(self._values, ZERO)
        gap = n * self._values[-1] - total
        return self.beyond(gap if self._over else -gap, total)


class Cci(_Beyond):
    """Lambert's Commodity Channel Index of the last `n` bars: the typical price (high, low and
    close over three) less its average, over 0.015 times their mean absolute deviation. Fires
    while it is over `level` (`over`) or under minus `level`; a window with no deviation has
    no CCI and does not fire."""

    def __init__(self, n: int, level: int, over: bool) -> None:
        super().__init__(n, over)
        self._level = level

    def value(self, bar: Bar) -> Decimal:
        """Three times the typical price: the sums compare the same."""
        return bar.high + bar.low + bar.close

    def beyond(self, gap: Decimal, total: Decimal) -> bool:
        """CCI beyond the level, as 200 n gap > 3 level times the sum of |n t - total|."""
        n = len(self._values)
        spread = sum((abs(n * t - total) for t in self._values), ZERO)
        return bool(spread) and 200 * n * gap > 3 * self._level * spread


class CciCrossOver(Cci):
    """Fires on the bar Lambert's `n`-bar CCI goes over `level`, having been read and not over
    it on the bar before (a window with no deviation reads not over): his CCI_TREND's buy."""

    def __init__(self, n: int, level: int) -> None:
        super().__init__(n, level, over=True)
        self._was: bool | None = None

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        read = len(self._values) == self._values.maxlen
        was, self._was = self._was, super().see(bar, holding)
        return read and was is False and self._was


class ZScore(_Beyond):
    """The close against its `n`-bar average in (population) standard deviations, this bar's
    included. Fires while it is over `z` (`over`) or under minus `z`; a flat window has no
    deviation and does not fire."""

    def __init__(self, n: int, z: Decimal, over: bool) -> None:
        super().__init__(n, over)
        self._z = z

    def value(self, bar: Bar) -> Decimal:
        """The close."""
        return bar.close

    def beyond(self, gap: Decimal, total: Decimal) -> bool:
        """The z-score beyond `z`, as gap > 0 and n gap^2 > z^2 times the squares about the sum."""
        n = len(self._values)
        squares = sum(((n * c - total) ** 2 for c in self._values), ZERO)
        return bool(squares) and gap > 0 and n * gap * gap > self._z * self._z * squares


#: Decimal arithmetic that never rounds: a sum or product it could not hold whole would raise.
_EXACT = Context(prec=MAX_PREC, Emax=MAX_EMAX, Emin=MIN_EMIN, traps=[Inexact, Rounded])
#: The RSI's held digits (rounded to nearest), and its doubt's (rounded up, so never short).
_RSI_DIGITS = Context(prec=40, Emax=MAX_EMAX, Emin=MIN_EMIN)
_UP = Context(prec=4, rounding=ROUND_CEILING, Emax=MAX_EMAX, Emin=MIN_EMIN)
_SHOW = Context(prec=6)
_HUNDRED, _ONE = Decimal(100), Decimal(1)
#: A number held exactly as a numerator over a positive denominator, never divided.
Ratio = tuple[Decimal, Decimal]


def _order(x: Ratio, y: Ratio) -> int:
    """-1, 0 or 1 as `x` is under, on or over `y`: cross-multiplied, exactly."""
    return int(_EXACT.compare(_EXACT.multiply(x[0], y[1]), _EXACT.multiply(y[0], x[1])))


_BY_SIZE = cmp_to_key(_order)


class Unsure(ArithmeticError):
    """An RSI decision its held digits cannot call: refused loudly, never guessed."""


def _held(exact: Decimal, doubt: Decimal) -> tuple[Decimal, Decimal]:
    """`exact` held to the RSI's digits, and its doubt grown by however far that moved it."""
    held = _RSI_DIGITS.plus(exact)
    return held, _UP.add(doubt, _EXACT.copy_abs(_EXACT.subtract(held, exact)))


class RsiValue:
    """An RSI held as its smoothed gain and loss on one scale, each within its doubt of the
    truth (none while exact), compared with a level and never divided: (100 - pct) gain against
    pct loss; 100 while nothing has been lost. `moves` counts the changes that were not flat:
    two values with the same count are the same RSI exactly, whatever their doubt."""

    __slots__ = ("gain", "gain_doubt", "loss", "loss_doubt", "moves")

    def __init__(
        self, gain: Decimal, loss: Decimal, gain_doubt: Decimal, loss_doubt: Decimal, moves: int
    ) -> None:
        self.gain, self.loss, self.gain_doubt, self.loss_doubt = gain, loss, gain_doubt, loss_doubt
        self.moves = moves

    def side(self, pct: int) -> int:
        """1 if this RSI is over `pct`, 0 on it, -1 under it; Unsure if its doubt reaches it."""
        if not self.loss:  # nothing lost is held exactly: no doubt
            return (pct < 100) - (pct > 100)
        gap = _EXACT.subtract(
            _EXACT.multiply(self.gain, 100 - pct), _EXACT.multiply(self.loss, pct)
        )
        doubt = _UP.fma(self.gain_doubt, 100 - pct, _UP.multiply(self.loss_doubt, pct))
        if doubt and _EXACT.copy_abs(gap) <= doubt:
            raise Unsure(f"an RSI within {doubt} of {pct} on its held digits")
        return (gap > 0) - (gap < 0)

    def __gt__(self, pct: int) -> bool:
        """Whether the RSI is over `pct`."""
        return self.side(pct) > 0

    def __le__(self, pct: int) -> bool:
        """Whether the RSI is at or under `pct`."""
        return self.side(pct) <= 0

    def bounds(self) -> tuple[Ratio, Ratio]:
        """The least and the most the RSI can be, each an exact ratio: one number while it is
        exact. Its loss is never 0, so the least's denominator never is."""
        if not self.loss:
            return (_HUNDRED, _ONE), (_HUNDRED, _ONE)
        add, sub = _EXACT.add, _EXACT.subtract
        least, most = max(sub(self.gain, self.gain_doubt), ZERO), add(self.gain, self.gain_doubt)
        lost, kept = add(self.loss, self.loss_doubt), max(sub(self.loss, self.loss_doubt), ZERO)
        low = (_EXACT.multiply(least, 100), add(least, lost))
        return low, (_EXACT.multiply(most, 100), add(most, kept)) if kept else (_HUNDRED, _ONE)


class _Rsi:
    """Wilder's `n`-bar RSI of the close, bar by bar: None until `n` changes have been seen.
    Each average is kept times one scale (n, times n each bar after), so a bar adds whole
    multiples, never a quotient: (n - 1) times the old plus the change times the scale. Each is
    held to 40 digits, its doubt kept, and the scale's power of ten moved out, so its numbers
    stay bounded in size; exact until the digits first round. Its `readers` (`share_rsi`) each
    `read` every bar once, in step: computed on the bar's first read, answered to the rest."""

    def __init__(self, n: int) -> None:
        self.n, self._seen, self._moves, self._scale = n, 0, 0, Decimal(n)
        self._gain = self._loss = self._gain_doubt = self._loss_doubt = self._doubt = ZERO
        self._last: Decimal | None = None
        self._value: RsiValue | None = None
        self._bar: Bar | None = None
        self.readers, self._read = 1, 0

    def read(self, bar: Bar) -> RsiValue | None:
        """The RSI with this bar's close, for one of its `readers`: computed on the bar's first
        read, answered to the rest. A read out of step (a reader that missed a bar or read one
        twice, or one shown another series) is refused, never answered from another bar."""
        first, self._read = not self._read, (self._read + 1) % self.readers
        if first == (bar is self._bar):
            raise ValueError(
                f"an RSI of {self.n} read by {self.readers} blocks out of step at {bar.day}"
            )
        if first:
            self._bar, self._value = bar, self.add(bar.close)
        return self._value

    def add(self, close: Decimal) -> RsiValue | None:
        """The RSI with this close, the last one."""
        last, self._last = self._last, close
        if last is None:
            return None
        change, n, self._seen = _EXACT.subtract(close, last), self.n, self._seen + 1
        gain, loss, self._moves = (
            max(change, ZERO),
            max(_EXACT.minus(change), ZERO),
            self._moves + bool(change),
        )
        if self._seen > n:  # each change weighted 1/n: the old (n - 1)/n
            scale, doubt = self._scale, self._doubt
            self._gain, self._gain_doubt = self._step(self._gain, self._gain_doubt, gain)
            self._loss, self._loss_doubt = self._step(self._loss, self._loss_doubt, loss)
            self._scale, self._doubt = _held(_EXACT.multiply(scale, n), _UP.multiply(doubt, n))
            shift = -self._scale.adjusted()  #: a power of ten, moved out of all six exactly
            self._gain, self._loss, self._scale, self._gain_doubt, self._loss_doubt, self._doubt = (
                _EXACT.scaleb(d, shift)
                for d in (
                    self._gain,
                    self._loss,
                    self._scale,
                    self._gain_doubt,
                    self._loss_doubt,
                    self._doubt,
                )
            )
        else:  # the plain average of the first n, times n
            self._gain, self._loss = _EXACT.add(self._gain, gain), _EXACT.add(self._loss, loss)
        if self._seen < n:
            return None
        return RsiValue(self._gain, self._loss, self._gain_doubt, self._loss_doubt, self._moves)

    def _step(self, average: Decimal, doubt: Decimal, change: Decimal) -> tuple[Decimal, Decimal]:
        """(n - 1) times `average` plus `change` times the scale, held, with its doubt."""
        exact = _EXACT.fma(average, self.n - 1, _EXACT.multiply(change, self._scale))
        return _held(exact, _UP.fma(doubt, self.n - 1, _UP.multiply(change, self._doubt)))


class RsiReader(Block):
    """A block reading Wilder's `n`-bar RSI of the close as `rsi`, which `share_rsi` may share."""

    def __init__(self, n: int) -> None:
        self.rsi = _Rsi(n)


def share_rsi(blocks: Iterable[Block]) -> None:
    """One RSI for each length the blocks of a rule read, made before any bar: an RSI row's
    entry and exit compute it once a bar, never once each. Its blocks must each see every bar
    of one series (`lab.spec.SpecRule.step`); `_Rsi.read` refuses one out of step."""
    readers = [block for block in blocks if isinstance(block, RsiReader)]
    one: dict[int, _Rsi] = {}
    for block in readers:
        block.rsi = one.setdefault(block.rsi.n, block.rsi)
    for rsi in one.values():  # counted afresh, so sharing twice counts no reader twice
        rsi.readers = sum(block.rsi is rsi for block in readers)


class RsiOver(RsiReader):
    """Fires while Wilder's `n`-bar RSI of the close, this bar's included, is over `pct`; with
    no loss yet it is 100, and an RSI of exactly `pct` is not over (`RsiUnder`'s mirror)."""

    _SIDE = 1  #: the side of `pct` the RSI fires on (`RsiValue.side`)

    def __init__(self, n: int, pct: int) -> None:
        super().__init__(n)
        self._pct = pct

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        value = self.rsi.read(bar)
        return value is not None and value.side(self._pct) == self._SIDE


class RsiUnder(RsiOver):
    """Fires while the RSI is under `pct`: `RsiOver`'s mirror on the same shared RSI, so an RSI
    row's entry and exit work it once a bar; exactly `pct` is not under, and a level its held
    digits cannot call is `Unsure`, never guessed."""

    _SIDE = -1


class StochRsi(RsiReader):
    """Chande and Kroll's Stoch RSI (The New Technical Trader, 1994): where the `n`-bar RSI
    stands in the range of its last `n` values, 0 at their lowest and 100 at their highest.
    Fires while it is over `pct` (`over`) or under it, compared as 100 (RSI - lowest) against
    `pct` (highest - lowest); a window whose RSIs are all equal has no Stoch RSI. Each RSI is
    known within its bounds: a decision they cannot settle is Unsure, never guessed."""

    def __init__(self, n: int, pct: int, over: bool) -> None:
        super().__init__(n)
        self._pct, self._over = pct, over
        self._values: deque[tuple[Ratio, Ratio, int]] = deque(maxlen=n)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        rsi = self.rsi.read(bar)
        if rsi is None:
            return False
        self._values.append((*rsi.bounds(), rsi.moves))
        if (
            len(self._values) < (self._values.maxlen or 0)
            or len({m for _, _, m in self._values}) == 1
        ):
            return False  # not yet full, or one RSI throughout: its gap is exactly 0
        lows, highs = [v[0] for v in self._values], [v[1] for v in self._values]
        least = self._gap(lows[-1], min(highs, key=_BY_SIZE), max(highs, key=_BY_SIZE))
        most = self._gap(highs[-1], min(lows, key=_BY_SIZE), max(lows, key=_BY_SIZE))
        if (most[0] <= 0) if self._over else (least[0] >= 0):
            return False
        if (least[0] > 0) if self._over else (most[0] < 0):  # a gap off 0 has a spread
            return True
        shown = (_SHOW.divide(*least), _SHOW.divide(*most))
        raise Unsure(f"a Stoch RSI between {shown[0]} and {shown[1]} of {self._pct}")

    def _gap(self, rsi: Ratio, lowest: Ratio, highest: Ratio) -> Ratio:
        """100 RSI - (100 - pct) lowest - pct highest, one ratio over the three's denominators."""
        (a, b), (c, d), (e, f), pct, mul = rsi, lowest, highest, self._pct, _EXACT.multiply
        bd, sub = mul(b, d), _EXACT.subtract
        top = sub(mul(mul(a, 100), mul(d, f)), mul(mul(c, 100 - pct), mul(b, f)))
        return sub(top, mul(mul(e, pct), bd)), mul(bd, f)


class Mfi(Block):
    """Quong and Soudack's Money Flow Index (1989) of the last `n` changes of the typical price
    (high, low and close over three): 100 times the money (typical price times volume) of the
    bars it rose on over that of the bars it rose or fell on; a bar it held on adds none. Fires
    while it is over `pct` (`over`) or under it, compared as 100 rising against `pct` moved; a
    window with no money moved has no MFI and does not fire."""

    def __init__(self, n: int, pct: int, over: bool) -> None:
        self._pct, self._over = pct, over
        self._flows: deque[Decimal] = deque(maxlen=n)  #: + rose, - fell, 0 held
        self._last: Decimal | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        typical = bar.high + bar.low + bar.close  #: three times it: the sums compare the same
        last, self._last = self._last, typical
        if last is None:
            return False
        flow = typical * bar.volume
        self._flows.append(flow if typical > last else -flow if typical < last else ZERO)
        if len(self._flows) < (self._flows.maxlen or 0):
            return False
        rose = sum((f for f in self._flows if f > 0), ZERO)
        moved = sum((abs(f) for f in self._flows), ZERO)
        gap = 100 * rose - self._pct * moved
        return bool(moved) and (gap > 0 if self._over else gap < 0)


_LEVEL, _Z = Param(int, 0, 300), Param(Decimal, 0, 4)
_UNDER, _OVER = Param(int, 1, 50), Param(int, 50, 99)
#: The family's blocks by name, spread into `lab.blocks.BLOCKS` once.
OSCILLATOR_BLOCKS: Mapping[str, Spot] = {
    "cci_under": Spot(Kind.ENTRY, partial(Cci, over=False), {"n": DAYS_RANGE, "level": _LEVEL}),
    "cci_over": Spot(Kind.EXIT, partial(Cci, over=True), {"n": DAYS_RANGE, "level": _LEVEL}),
    "cci_cross_over": Spot(Kind.ENTRY, CciCrossOver, {"n": DAYS_RANGE, "level": _LEVEL}),
    "zscore_under": Spot(Kind.ENTRY, partial(ZScore, over=False), {"n": DAYS_RANGE, "z": _Z}),
    "zscore_over": Spot(Kind.EXIT, partial(ZScore, over=True), {"n": DAYS_RANGE, "z": _Z}),
    "rsi_under": Spot(Kind.ENTRY, RsiUnder, {"n": DAYS_RANGE, "pct": _UNDER}),
    "rsi_over": Spot(Kind.EXIT, RsiOver, {"n": DAYS_RANGE, "pct": _OVER}),
    "stoch_rsi_under": Spot(
        Kind.ENTRY, partial(StochRsi, over=False), {"n": DAYS_RANGE, "pct": _UNDER}
    ),
    "stoch_rsi_over": Spot(
        Kind.EXIT, partial(StochRsi, over=True), {"n": DAYS_RANGE, "pct": _OVER}
    ),
    "mfi_under": Spot(Kind.ENTRY, partial(Mfi, over=False), {"n": DAYS_RANGE, "pct": _UNDER}),
    "mfi_over": Spot(Kind.EXIT, partial(Mfi, over=True), {"n": DAYS_RANGE, "pct": _OVER}),
}
