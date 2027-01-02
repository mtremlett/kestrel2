"""RB-384: the best five of each market weather go on paper trial by their own luck figure there;
no hard stop is waived, no place is filled for its own sake, and every run's row is kept."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import halt
from desk.command import PREFLIGHTS, ROOT
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    judge_board,
    judge_counted,
    judge_final,
    judge_rates,
    judge_results,
    judge_strategies,
    judge_ticket,
    judge_top,
    search_door,
)
from lab.judge_final import Final, Said, Verdict
from lab.judge_holdings import Holdings

NOW, FX = datetime(2026, 12, 21, 23, tzinfo=UTC), Decimal("0.8")
AFTER = datetime(2026, 6, 19, 2, tzinfo=UTC)  #: the night after the planted days' last session
DAYS = [d for d in (date(2024, 1, 1) + timedelta(n) for n in range(900)) if d.weekday() < 5]
BLEND, DUAL = "trend blend", "dual momentum"
NONE: dict[str, list[str]] = {"choppy": [], "high swing": []}


def _door(line: Line) -> Sequence[Bar]:
    """US and developed shares climb unevenly all the way, so the weather is up; the rest stand.
    Developed shares dip for thirty days, so a rule that follows them has trades of its own."""
    rising = line.symbol.removesuffix(TAG) in [f.symbol for f in judge_board.funds()[:2]]
    at = [Decimal(100) + (Decimal(k + k % 3) / 10 if rising else 0) for k in range(len(DAYS))]
    if line.symbol.removesuffix(TAG) == judge_board.funds()[1].symbol:
        at[400:430] = [close - 10 for close in at[400:430]]
    return [Bar(d, c, c, c, c, 0) for d, c in zip(DAYS, at, strict=True)]


def _answer(
    data: Path, name: str, *refused: str, verdict: Verdict = Verdict.REFUSED, luck: float = 1.0
) -> None:
    """One final answer of every landed rung, kept by the board's own two writers."""
    said = {rung: Said(rung not in refused) for rung in judge_counted.landed()}
    said["luck"] = Said("luck" not in refused, luck, 3.87)
    code = judge_counted.mark()
    judge_final.record(data, name, Final(verdict, refused, 0.5), said, NOW, None, code)
    rungs: dict[str, list[object]] = {n: [s.passed, s.figure, s.mark] for n, s in said.items()}
    judge_results.keep(data, name, verdict.value, rungs, NOW.date(), code)


@pytest.fixture
def home(tmp_path: Path) -> Path:
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), NOW)
    (tmp_path / ROOT).mkdir()
    return tmp_path


def _tickets(home: Path, name: str) -> list[int]:
    made = judge_ticket.make(name, _door, home / ROOT, FX, home, AFTER)
    return [o.quantity for o in made]


def _none(home: Path, name: str, why: str) -> None:
    with pytest.raises(ValueError, match=f"^{name}: no paper ticket, .*{why}"):
        _tickets(home, name)
    assert not (home / ROOT / judge_ticket.TICKETS).exists()


def test_each_weather_takes_its_own_best_five_and_never_a_filler() -> None:
    """Seven earn in up, two in down, none else; one at nothing and one below take no place."""
    got = {f"s{n}": {"up": n + 1.0} for n in range(7)}
    got["s0"]["down"], got["s6"]["down"] = 9.0, 0.5
    got |= {"flat": {"up": 0.0, "down": 0.0}, "loses": {"down": -1.0}}
    assert (
        judge_top.best(got) == {"up": ["s6", "s5", "s4", "s3", "s2"], "down": ["s0", "s6"]} | NONE
    )
    assert judge_top.best({}) == {"up": [], "down": []} | NONE


def test_only_the_hard_stops_and_an_unfinished_or_unproven_answer_keep_a_strategy_out() -> None:
    whole = {rung: [True, 1.0, 1.0] for rung in judge_counted.landed()}
    assert judge_top.why_out({"verdict": "passed", "rungs": whole}) == ""
    assert judge_top.why_out({"verdict": "unproven", "rungs": whole}) == "UNPROVEN"
    for rung in whole:
        no = {"verdict": "refused", "rungs": whole | {rung: [False, 1.0, 2.0]}}
        stopped = rung in ("survival", "crash", "costs", "market")
        assert judge_top.why_out(no) == (f"refused by {rung}" if stopped else "")
        lacks = {"verdict": "refused", "rungs": {n: a for n, a in whole.items() if n != rung}}
        assert judge_top.why_out(lacks) == f"no full answer: {rung}"


def test_a_ranked_strategy_buys_one_share_a_line_though_luck_refused_it(home: Path) -> None:
    """In the weather it is ranked for alone; not on another day's ranking; not once a newer answer
    is refused by a hard stop; never under a halt or a NO-GO."""
    _answer(home, BLEND, "luck", "walk")
    _answer(home, DUAL, "luck", "survival")
    month = f"{BLEND} at month ends"  #: kept, and in no weather's five
    _answer(home, month, "luck")
    _none(home, BLEND, "no pass and no trial")  #: refused by luck, and no ranking has run
    row = judge_top.rank(home, _door, NOW)
    assert (row["weather"], row["in"]["up"], row["in"]["down"]) == ("up", [BLEND], [])
    form = "a month-end form is ranked only as its daily strategy"
    assert row["out"] == {DUAL: "refused by survival", month: form}
    desk, kept = home / ROOT, home / judge_top.TOP_KEPT
    _none(home, DUAL, "no pass and no trial")
    called = halt.call(desk, NOW, "stopped")
    _none(home, BLEND, "a halt is in force")
    halt.lift(desk, called, NOW, "over")
    (desk / PREFLIGHTS).write_text("PREFLIGHT Mon 21 Dec: NO-GO. y.\n")
    _none(home, BLEND, "NO-GO")
    (desk / PREFLIGHTS).unlink()
    other = {"weather": "down"}, {"weather": "warming"}, {"day": "2026-06-17"}
    for change in other:
        kept.write_text(json.dumps(row | change) + "\n", encoding="utf-8")
        _none(home, BLEND, "no pass and no trial")
    kept.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert _tickets(home, BLEND) == [1, 1]
    (desk / judge_ticket.TICKETS).unlink()
    _answer(home, BLEND, "luck", "costs")
    _none(home, BLEND, "no pass and no trial")


def test_the_nightly_note_says_who_is_in_who_came_and_went_and_keeps_every_run(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _answer(home, BLEND, "luck")
    _answer(home, DUAL, "survival", luck=2.2)
    judge_top.main(home, _door, NOW)
    first, one = capsys.readouterr().out, (home / judge_top.TOP_KEPT).read_text(encoding="utf-8")
    assert "UP (the weather now): 1 of 5 places taken" in first
    assert "counted inside its bands" in first.splitlines()[0]
    assert f"  entered: {BLEND}" in first
    assert "paper result: no fill yet" in first
    assert f"{BLEND}: REFUSED; FAILED ON luck 1 (errors above nothing, at least 3.87)" in first
    assert f"  {DUAL}: luck 2.20; stopped by survival; refused by survival" in first
    _answer(home, BLEND, "crash")
    judge_top.main(home, _door, NOW + timedelta(days=1))
    second, both = capsys.readouterr().out, (home / judge_top.TOP_KEPT).read_text(encoding="utf-8")
    assert f"0 of 5 places taken\n  entered: none\n  left: {BLEND}" in second
    assert both.startswith(one)
    assert both.count("\n") == 2


def test_a_days_weather_is_the_one_known_at_the_close_before_it() -> None:
    """The last day's own label moves no figure: it is not known until that day is over."""
    last = DAYS[-1]

    def said(other: str) -> object:
        _, now, got = judge_top.ranked(
            [BLEND], _door, lambda bars: {b.day: other if b.day == last else "up" for b in bars}
        )
        assert now == other
        return got

    assert said("up") == said("down")


@pytest.mark.parametrize(
    ("name", "at_opens"),
    [
        ("permanent trend", False),  #: the frozen list's, by `search_door`
        ("donchian_channel_breakout", True),  #: a catalogue row, at the next open
        ("ag08_macd_hook", True),  #: one of Grimes's, no row of its own
        ("turn of the month", False),  #: one of the board's other four
        (BLEND, False),
    ],
)
def test_the_ranking_books_every_family_of_name_exactly_as_the_board_judged_it(
    name: str, at_opens: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#6795's second blind review: a frozen rule was ranked at fills it was never judged on. On
    opens a tenth under the closes, the ranking's book is the board's own to the day."""
    frozen = tmp_path / "search_registered.toml"
    mark = search_door.code_mark("permanent trend")
    frozen.write_text(f'[code]\n"permanent trend" = "{mark}"\n', encoding="utf-8")
    monkeypatch.setattr(search_door, "FROZEN_CODE", frozen)

    def door(line: Line) -> list[Bar]:
        return [replace(b, open=(o := b.close * 9 / 10), low=o) for b in _door(line)]

    lines, whole = judge_top._funds(door)
    days = tuple(b.day for b in whole[0])
    closes = judge_board._whole({ln.symbol: b for ln, b in zip(lines, whole, strict=True)}, lines)

    def booked() -> tuple[list[float], bool]:
        h = Holdings(name, closes, days)
        return h.own_book()[0].returns.tolist(), h.how is not None

    judge_strategies.REGISTERED.clear()
    assert judge_board._catalogue(name, whole, closes, days)[0] is None
    judged = booked()
    judge_strategies.REGISTERED.clear()
    judge_top.ranked([name], door, lambda bars: {b.day: "up" for b in bars})
    assert booked() == judged
    assert judged[1] == at_opens
    judge_strategies.REGISTERED.clear()


def test_a_planted_strategy_that_only_rides_the_market_is_kept_out_by_the_market_rung() -> None:
    """Seed 202 clears survival, crash and costs with no edge of its own: the market rung alone of
    the hard stops keeps it out (measured on 200, docs/DECISIONS.md)."""
    closes, days = judge_rates.on_board("ride", 202)
    rungs = {name: [True, None, None] for name in judge_counted.landed()}
    for rung in judge_board.BOARD_RUNGS:
        if rung.name in judge_top.NEVER_WAIVED:
            said = judge_board._asked(judge_rates.ON_BOARD, rung, closes, days)
            rungs[rung.name] = [said, None, None]
    assert judge_top.why_out({"verdict": "refused", "rungs": rungs}) == "refused by market"


def test_the_nightly_note_opens_with_the_kinds_short_of_five(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _answer(home, BLEND, "luck")
    judge_top.main(home, _door, NOW)
    head = capsys.readouterr().out.splitlines()[0]
    assert "4 of 4 kinds of weather short of five: up needs 4, down needs 5, choppy needs 5" in head
    full = dict.fromkeys(judge_top.WEATHERS, [BLEND] * judge_top.PLACES) | {"down": []}
    assert judge_top.short(full) == "1 of 4 kinds of weather short of five: down needs 5"
    full["down"] = full["up"]
    assert judge_top.short(full) == "0 of 4 kinds of weather short of five"
