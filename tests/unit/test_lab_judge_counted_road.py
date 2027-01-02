"""The ladder's mark covers every file an answer passes through, and an answer says its prices."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_freeze,
    card_rows,
    judge_board,
    judge_counted,
    judge_final,
    judge_results,
    judge_trial,
)
from lab.judge_final import VERDICTS, Final, Said, Verdict

LAB = Path(judge_counted.__file__).parent
AT, RAN, NAME = datetime(2026, 12, 22, tzinfo=UTC), date(2026, 12, 22), "trend blend"
#: ten breaches the audit of 1 January planted one at a time, none of which moved the mark: the
#: file, what stands in it and what is put in its place
BREACHES = {
    "every rule holds the day it decides": (
        "judge_strategies",
        "return np.vstack([np.zeros((1, decided.shape[1]), dtype=np.int64), decided[:-1]])",
        "return decided",
    ),
    "every card is filled at the close it decides on": (
        "card_board",
        'same_close=row.fill == "same_close",',
        "same_close=True,",
    ),
    "the card engine counts one more day": (
        "card_board",
        "sum(bar.day < first for",
        "sum(bar.day <= first for",
    ),
    "month-end cards hold a day early": ("card_rows", "held[day:until,", "held[day - 1 : until,"),
    "the last year is not sealed": ("history_bars", "if bar.day <= self.end", "if True"),
    "prices are served without their dividends": (
        "history_bars",
        "partial(self._held, bars.total_return)",
        "partial(self._held, bars.daily)",
    ),
    "the catalogue's fills are a penny better": (
        "judge_catalogue",
        "fills, none = closes.copy(), set[date]()",
        "fills, none = closes.copy() - 1, set[date]()",
    ),
    "no card is asked whether it peeks": (
        "judge_again",
        "[bar for bar in bars if bar.day <= self._last]",
        "list(bars)",
    ),
    "no rule is asked whether it peeks": (
        "judge_again",
        "known = [bars[:sessions] for bars in funds]",
        "known = list(funds)",
    ),
    "the board fills in a fund's missing sessions": (
        "judge_board",
        "if odd or np.isnan(pence).any():",
        "if odd:",
    ),
}
ROW = """card = "reversal/made-up.md"
card_sha256 = "abc"
lines = ["SPY"]
when = "every_close"
fill = "next_open"
prices = "as_traded"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = { entry = { n = 3 }, exit = { n = 3 } }
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


class Prices:
    """A made-up store: one fund on a wave, its dividend twin the same, and cash that earns;
    `mended`, one close of the fund's corrected by a penny, as a store corrects one."""

    def __init__(self, mended: bool = False) -> None:
        days = venues.sessions("US", date(2003, 1, 2), date(2012, 12, 31))
        wave = 100 + 10 * np.sin(np.arange(len(days)) / 4)
        wave[1200] += 0.01 * mended
        self.held: dict[str, list[Bar]] = {}
        for fund, line in (("SPY", wave), ("SHY", 80 + np.arange(len(days)) * 0.01)):
            cents = [Decimal(str(round(float(p), 2))) for p in line]
            bars = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, cents, strict=True)]
            self.held[fund] = self.held[fund + TAG] = bars

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


def _on_paper(home: Path) -> None:
    """A paper trial given by the ladder as it is now, its pass rates counted."""
    code = judge_counted.mark()
    judge_counted.keep(home, code, {}, (), AT)
    luck = {"luck": Said(False, 3.1, 3.88)}
    judge_final.record(home, NAME, Final(Verdict.PAPER_TRIAL, ("walk",), 0.3), luck, AT, "", code)
    judge_results.keep(home, NAME, "paper trial", {"luck": [False, 3.1, 3.88]}, RAN, code)


def _prices_of(home: Path) -> list[object]:
    """What each kept answer of the made-up card says of the prices it was given on."""
    lines = (home / VERDICTS).read_text(encoding="utf-8").splitlines()
    return [(json.loads(line).get("told") or {}).get("prices") for line in lines]


def test_an_answer_stands_only_on_the_road_it_came_by_and_names_the_prices_it_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each of the ten breaches in turn: the mark moves, and a trial kept before it has no ticket.
    Then the board's own command on a made-up card: asked twice on the same prices it keeps one
    answer, which names them; asked once one close was corrected, it keeps another naming others."""
    _on_paper(tmp_path)
    assert judge_trial.on_trial(tmp_path) == (NAME,)
    now, files = judge_counted.mark(), judge_counted.files()
    missed = []
    for what, (stem, stood, put) in BREACHES.items():
        text = (LAB / f"{stem}.py").read_text(encoding="utf-8")
        assert text.count(stood) >= 1, f"{what}: the line it breaks is not in {stem}"
        changed = tmp_path / f"{stem}.py"
        changed.write_text(text.replace(stood, put, 1), encoding="utf-8")
        moved = judge_counted.digest([changed if f.stem == stem else f for f in files])
        with monkeypatch.context() as patch:
            patch.setattr(judge_counted, "mark", lambda moved=moved: moved)
            missed += [what] if moved == now or judge_trial.on_trial(tmp_path) else []
    assert missed == [], "the ladder was broken and its old answers still bought"
    with monkeypatch.context() as patch:  #: the seal's date is set in a file the mark is not of
        patch.setattr(judge_counted, "SEALED_TO", date(2030, 1, 1))
        assert judge_counted.digest(files) != now, "the sealed year moved and the mark did not"
    board = (LAB / "judge_board.py").read_text(encoding="utf-8")
    told = tmp_path / "judge_board.py"
    told.write_text(board.replace("; yearly gain", "; each year's gain", 1), encoding="utf-8")
    assert told.read_text(encoding="utf-8") != board
    same = judge_counted.digest([told if f.stem == "judge_board" else f for f in files])
    assert same == now, "a word of the board's row voided every answer"

    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", tmp_path)
    (tmp_path / "frozen").mkdir()
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen" / "rows.txt")
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    (tmp_path / "g1.toml").write_text(ROW, encoding="utf-8")
    frozen = f'[rows]\ng1 = "{card_freeze.mark("g1")}"\n[confirmed]\ng1 = "abc"\n'
    card_freeze.FROZEN_ROWS.write_text(frozen, encoding="utf-8")
    home = tmp_path / "answers"
    for prices in (Prices(), Prices(), Prices(mended=True)):
        judge_board.command(prices, RAN, only="g1", keep=home)
    said = _prices_of(home)
    assert len(said) == 2 and all(said) and said[0] != said[1], said
