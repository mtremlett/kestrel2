"""A sale the broker never answers, whose cancel it never answers either (18 Dec, 10:28 VHYG):
filled if its fills come to every share, else still an order of unknown fate."""

from __future__ import annotations

from pathlib import Path

import pytest
import test_placing as tp
from test_paper import FLAT, Said, _account, _but, _gateway
from test_reports import END


def test_a_sale_the_broker_never_answers_but_filled_whole_is_told_as_filled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = tp._paper(tp._ready(tmp_path))
    flat = _account([_but(FLAT, 14, "5")])  # another line's shares only: all 26 are sold
    none, sold = [("102",)], [tp.SOLD, END]  # the day's ended list naming nothing; its fills
    # the line's stop cancelled, the sale and its cancel each met with silence; then three
    # readings: the settling (orders, ended, fills), the report (the same), the shares held
    silence: list[Said] = [[*tp.MINE], [], flat, none]
    day: list[Said] = [flat, none, sold, flat, none, sold, flat, flat, flat]
    sent = _gateway(
        monkeypatch, [], tp.PROTECTED, [tp.ENDED_7], tp.BARE, *silence, *day, silent=True
    )
    report = broker.place(tp.SALE)
    assert (report.fills, report.reason) == ((tp.OUT,), None)
    assert not any(b"STP" in message for message in sent)  # no stop put back: none is held
    part: list[Said] = [flat, none, [_but(tp.SOLD, 19, "20"), END]]  # part filled
    heard: list[Said] = [[], tp.PROTECTED, [tp.ENDED_7], tp.BARE, *silence, *part, tp.BARE, []]
    sent = _gateway(monkeypatch, *heard, silent=True)
    with pytest.raises(TimeoutError):
        broker.place(tp.SALE)
    assert any(b"STP" in message for message in sent)  # unknown still: its stop goes back
