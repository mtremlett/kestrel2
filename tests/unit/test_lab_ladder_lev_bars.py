"""Contract: set LEV's bars are a leveraged line modelled from its index fund, or its own."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_leveraged import BILLS, INDEX, made

from desk.lines import Line
from desk.store import Bar
from lab import bills, history_bars, ladder_lev_bars, ladder_set_lev, universe
from lab.ladder_set_epon import Store

LINES = {one.symbol: one for one in universe.UNIVERSE}
TQQQ, QQQ = LINES["TQQQ"], LINES["QQQ"]


def _bars(closes: Sequence[tuple[object, Decimal]]) -> list[Bar]:
    return [Bar(d, c, c, c, c, 1) for d, c in closes]  # type: ignore[arg-type]


def _store(
    real: Sequence[tuple[object, Decimal]], index: Sequence[tuple[object, Decimal]] = INDEX
) -> Callable[[Path], Callable[[Line], list[Bar]]]:
    rates = [(m.day, m.rate) for m in BILLS]
    book = {TQQQ: _bars(real), QQQ: _bars(index), bills.RATE_LINE: _bars(rates)}
    return lambda _home: book.__getitem__


def test_a_leveraged_line_is_served_from_its_index_funds_first_day_and_a_refused_model_leaves_its_real_bars(  # noqa: E501
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = made(fee=Decimal("0.0145")).closes[100:]  # real from day 100, a half point dearer
    served, said = ladder_lev_bars.served(_store(real)(tmp_path), TQQQ)
    own = _bars(real)
    assert served[0].day == INDEX[0][0] and said.startswith("TQQQ modelled to 2020-04-10")
    assert list(served[100:]) == own  # the real fund's own bars stand from its first day
    scale = own[0].close / made().closes[100][1]
    assert [b.close for b in served[:100]] == [c * scale for _, c in made().closes[:100]]
    assert all(b.open == b.high == b.low == b.close and b.volume == 0 for b in served[:100])
    later = [*INDEX[:-1], (INDEX[-1][0], INDEX[-1][1] * Decimal("1.0001"))]
    again, _ = ladder_lev_bars.served(_store(real, later)(tmp_path), TQQQ)
    assert again[:100] == served[:100]  # no day reads a later close
    dear = made(fee=Decimal("0.019")).closes  # grows over a point a year apart: refused
    kept, refusal = ladder_lev_bars.served(_store(dear)(tmp_path), TQQQ)
    assert kept == _bars(dear) and "TQQQ on its own history" in refusal and "a year" in refusal
    assert ladder_lev_bars.served(_store(real)(tmp_path), QQQ) == (_bars(INDEX), "")
    monkeypatch.setattr(history_bars, "reader", _store(real))
    handed: list[object] = []
    monkeypatch.setattr(
        ladder_set_lev, "store", lambda home: Store(lambda: _store(real)(home), {}, (TQQQ,))
    )

    def pooled(make: Callable[[], object]) -> Callable[[], object]:
        handed.append(make)
        return make

    monkeypatch.setattr(ladder_set_lev, "pooled", pooled)
    monkeypatch.setattr(ladder_set_lev, "epon", lambda *_, **__: "table")
    told = ladder_set_lev.judge(tmp_path)
    assert (
        told.startswith("table; TQQQ modelled to 2020-04-10") and ladder_lev_bars.STOP_WORDS in told
    )
    assert handed[0]()(TQQQ)[0].day == INDEX[0][0]  # type: ignore[operator]
