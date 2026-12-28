"""The RSI alarm: finished fifteen-minute bars only, one alarm per entry, 70 and 40 exactly none."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import intraday, messenger, rsi_alarm
from desk.lines import Line
from desk.rollup import Candle
from desk.rsi_alarm import FIFTEEN, Zone, read

OPEN = datetime(2026, 12, 14, 14, 30, tzinfo=UTC)


def bars(*steps: int, start: int = 100) -> list[Candle]:
    """A line closing at `start`, then moving by each step, one fifteen-minute bar a step."""
    out, close = [], Decimal(start)
    for n, step in enumerate([0, *steps]):
        close += step
        out.append(Candle(OPEN + n * FIFTEEN, close, close, close, close, 1, "test"))
    return out


def after(series: list[Candle]) -> datetime:
    """The moment its last bar has just finished."""
    return series[-1].start + FIFTEEN


def zones(series: list[Candle], now: datetime | None = None) -> list[Zone]:
    return [a.zone for a in read("X", series, now or after(series)).alarms]


WAVE = [1, -1] * 8  #: sixteen bars wavering: RSI near 50, between the lines


def test_a_line_entering_overbought_or_oversold_on_a_finished_bar_alarms_once_until_it_comes_back(  # noqa: E501 - the check is named by the card
) -> None:
    climb, stay, back = [4] * 6, [1] * 3, [-4] * 3 + [1, -1] * 6  #: back is between the lines
    assert zones(bars(*WAVE, *climb, *stay)) == [Zone.OVERBOUGHT]  #: staying over 70: once
    assert zones(bars(*WAVE, *climb, *stay, *back)) == [Zone.OVERBOUGHT]
    assert zones(bars(*WAVE, *climb, *stay, *back, *climb)) == [Zone.OVERBOUGHT] * 2
    sink, rise = [-4] * 8, [8] * 3 + [1, -1] * 3
    assert zones(bars(*WAVE, *sink)) == [Zone.OVERSOLD]
    assert zones(bars(*WAVE, *sink, *rise, *sink)) == [Zone.OVERSOLD] * 2


def test_a_bar_alarmed_at_an_earlier_step_alarms_no_more() -> None:
    series = bars(*WAVE, *[4] * 6)
    first = read("X", series, after(series)).alarms
    assert len(first) == 1
    assert read("X", series, after(series), after=first[0].at).alarms == ()


def test_an_rsi_of_exactly_70_or_40_gives_no_alarm() -> None:
    seventy = bars(*[14, -6] * 7)  #: gains 98, losses 42: 7 to 3
    forty = bars(*[4, -6] * 7)  #: gains 28, losses 42: 2 to 3
    assert zones(seventy) == [] and zones(forty) == []
    assert zones(bars(*[0] * 16)) == []  # a line that never moved has no RSI to be over 70


def test_an_unfinished_short_or_stale_line_gives_no_alarm_and_is_named() -> None:
    series = bars(*WAVE, *[4] * 3)
    unfinished = read("X", series, series[-1].start + FIFTEEN - timedelta(seconds=1))
    assert [a.at for a in unfinished.alarms] == []  #: the last bar left out: still between
    short = read("X", series[:10], after(series[:10]))
    assert short.alarms == () and short.unread is not None and "10 finished" in short.unread
    stale = read("X", series, after(series) + timedelta(hours=1))
    assert stale.alarms == () and stale.unread is not None and "stale" in stale.unread


def test_the_rsi_alarm_reads_the_store_only_at_a_step_where_a_fifteen_minute_bar_has_just_finished(  # noqa: E501 - the check is named by the card
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    reads: list[str] = []

    def session(_hot: Path, line: Line, _span: intraday.Span, _day: date) -> tuple[()]:
        reads.append(line.symbol)
        return ()

    monkeypatch.setattr(intraday, "session", session)
    per_step = []
    for minute in (5, 10, 15):  # a London trading Monday's five-minute steps
        before = len(reads)
        now = datetime(2026, 12, 21, 10, minute, tzinfo=UTC)
        assert rsi_alarm.tell(tmp_path, tmp_path, now, lambda _words: 1) is None
        per_step.append(len(reads) - before)
    assert per_step[:2] == [0, 0], f"store reads at 10:05 and 10:10, no bar finished: {per_step}"
    assert per_step[2] > 0, "at 10:15 the 10:00 bar has finished: every open zoo line is read"


def _refuse(_words: str) -> int:
    raise messenger.Undelivered("refused")


def test_a_refused_alarm_goes_again_at_the_next_step_between_bars(tmp_path: Path) -> None:
    now = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
    name = rsi_alarm.RSI_NAME + "X@202612211000"
    with pytest.raises(messenger.Undelivered):
        messenger.send(tmp_path, now, name, "X overbought", _refuse)
    later = now + timedelta(minutes=5)
    assert rsi_alarm.tell(tmp_path, tmp_path, later, lambda _words: 7) is not None
    assert rsi_alarm.tell(tmp_path, tmp_path, later + timedelta(minutes=5), lambda _w: 8) is None


def test_between_bars_only_fresh_refused_alarms_go_again_and_all_of_them(tmp_path: Path) -> None:
    old = datetime(2026, 12, 21, 16, 0, tzinfo=UTC)
    for at, key in (
        (old, "A@202612211600"),
        (old + timedelta(hours=16), "B@202612220800"),
        (old + timedelta(hours=16), "C@202612220800"),
    ):
        with pytest.raises(messenger.Undelivered):
            messenger.send(tmp_path, at, rsi_alarm.RSI_NAME + key, "words", _refuse)
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent) + 10

    now = datetime(2026, 12, 22, 8, 5, tzinfo=UTC)
    assert rsi_alarm.tell(tmp_path, tmp_path, now, post) is not None
    assert len(sent) == 1, "B and C go again as one; A, a night old, is not told as if current"


def test_an_alarm_refused_again_keeps_its_bars_age_and_one_told_in_a_bundle_is_not_resent(
    tmp_path: Path,
) -> None:
    bar = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
    x = rsi_alarm.RSI_NAME + "X@202612211000"
    for minutes in (20, 25, 35):  # refused again and again: its age stays its bar's
        with pytest.raises(messenger.Undelivered):
            messenger.send(tmp_path, bar + timedelta(minutes=minutes), x, "x", _refuse)
    assert rsi_alarm.tell(tmp_path, tmp_path, bar + timedelta(minutes=70), lambda _w: 1) is None
    bundle = rsi_alarm.RSI_NAME + "X@202612211000 Y@202612211015"
    messenger.send(tmp_path, bar + timedelta(minutes=30), bundle, "xy", lambda _w: 2)
    assert rsi_alarm.tell(tmp_path, tmp_path, bar + timedelta(minutes=35), lambda _w: 3) is None


def test_alarms_his_phone_missed_go_again_as_one_message(tmp_path: Path) -> None:
    first = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)
    for at, key, words in (
        (first, "B@202612220800", "RSI overbought (London): B 71.2 at 08:00"),
        (first + timedelta(minutes=15), "C@202612220815", "RSI oversold (London): C 38.5 at 08:15"),
    ):
        with pytest.raises(messenger.Undelivered):
            messenger.send(tmp_path, at, rsi_alarm.RSI_NAME + key, words, _refuse)
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent) + 10

    now = first + timedelta(minutes=20)
    assert rsi_alarm.tell(tmp_path, tmp_path, now, post) is not None
    assert len(sent) == 1, sent
    assert sent[0].splitlines() == [
        "RSI overbought (London): B 71.2 at 08:00",
        "RSI oversold (London): C 38.5 at 08:15",
    ], sent
    assert rsi_alarm.tell(tmp_path, tmp_path, now + timedelta(minutes=5), post) is None
    assert len(sent) == 1, sent


def test_an_alarm_first_read_long_after_its_bar_is_not_told_as_if_new(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """His alarm is for now: a bar that ended over half an hour before the desk's first read of
    it is as old as a refused one that is no longer sent again, so it is not told either."""
    begins = datetime(2026, 12, 21, 8, 0, tzinfo=UTC)  # a London trading Monday
    climb, waver = [4] * 6, [1, -1] * 8
    series = [
        Candle(begins + n * FIFTEEN, bar.open, bar.high, bar.low, bar.close, bar.volume, "test")
        for n, bar in enumerate(bars(*WAVE, *climb, *waver))
    ]
    line = intraday.zoo_lines()[0]
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (line,))
    monkeypatch.setattr(intraday, "session", lambda *_: tuple(series[: int(held)]))
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent)

    enters = read(line.symbol, series[:24], after(series[:24])).alarms[0].at
    at_once = next(n for n, bar in enumerate(series, 1) if bar.start == enters)
    held = at_once + 6  # the desk was away: its first read is an hour and a half after the bar
    late = tmp_path / "late"
    late.mkdir()
    assert rsi_alarm.tell(late, late, after(series[:held]), post) is None, sent
    held = at_once  # read as the bar ends, it is told as now
    soon = tmp_path / "soon"
    soon.mkdir()
    assert rsi_alarm.tell(soon, soon, after(series[:held]), post) is not None
    assert len(sent) == 1 and "overbought" in sent[0]
