"""The live session's source: the broker's ended bars in the line's own unit, paced, and its
silence said in words."""

from __future__ import annotations

import inspect
import io
import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import conformance, history, keeper_live, listing, live, paper
from desk.bars import Five
from desk.lines import POLLED_LINES, TRADED, Line
from desk.spans import Timed
from desk.store import Refused

BAR = live.BAR
UK, NOW = Line("BBB", "LSE", "GBP", 1), datetime(2026, 11, 16, 9, 10, tzinfo=UTC)
PENCE = listing.Listing(UK, "123", "LSE", 100, ((Decimal(0), Decimal("0.5")),))


def _bar(minute: int, price: str) -> Five:
    return Five(NOW.replace(minute=minute), *(Decimal(price),) * 4, 5)


def test_the_brokers_bars_are_ended_ones_in_pounds_and_its_silence_is_said(
    tmp_path: Path,
) -> None:
    waits: list[float] = []
    given = {"BBB": [_bar(0, "250"), _bar(5, "260"), _bar(10, "270")]}  # the last still forming
    ask = live.ibkr(
        tmp_path,
        waits.append,
        lambda line, _contract, _route, _count, _door: tuple(given[line.symbol]),
        lambda *_, **__: {"BBB": PENCE},
    )
    got = ask(UK, NOW)
    assert [b.close for b in got] == [Decimal("2.5"), Decimal("2.6")]
    close = datetime(2026, 11, 16, 16, 25, tzinfo=UTC)  # London's last bar ends at 16:30
    given["BBB"] = [Five(close + BAR * i, *(Decimal(250),) * 4, 5) for i in range(2)]
    assert [b.start for b in ask(UK, close + BAR * 2)] == [close]  # kept; the auction's is not
    given["BBB"] = []
    with pytest.raises(ValueError, match="IBKR history question.*for BBB.*no bars"):
        ask(UK, NOW)
    assert waits == [live.PACING] * 2  # the second ask waited, the first did not


def test_a_line_the_history_farm_leaves_unanswered_is_named_a_history_wait_never_real_time_data(
    tmp_path: Path,
) -> None:
    vuag = replace(UK, symbol="VUAG")

    def timed_out(*_: Any) -> Any:
        raise ConnectionError("timed out")

    def listed(*_: Any, **__: Any) -> dict[str, listing.Listing | listing.Unlisted]:
        return {"VUAG": PENCE, "NOPE": listing.Unlisted(vuag, "no definition")}

    ask = live.ibkr(tmp_path, lambda _s: None, timed_out, listed)
    with pytest.raises(ValueError, match="IBKR history.*5 mins.*VUAG.*timed out") as five:
        ask(vuag, NOW)
    minutes = live.minutes(tmp_path, tmp_path / "hot.db", lambda _s: None, timed_out, listed)
    with pytest.raises(ValueError, match="IBKR history.*1 min.*VUAG.*timed out") as one:
        minutes(vuag, NOW)
    with pytest.raises(live.Untradeable) as untradeable:
        ask(replace(vuag, symbol="NOPE"), NOW)
    for refusal in (five, one, untradeable):
        assert "real-time" not in str(refusal.value)


def test_a_silent_line_keeps_its_ibkr_history_bar_and_a_down_farm_is_a_named_gap(
    tmp_path: Path,
) -> None:
    asked: list[str] = []

    def silent(line: Line, *_: Any) -> tuple[Five, ...]:
        asked.append(f"real-time {line.symbol}")
        if line.symbol == "AAA":
            raise ConnectionError(
                "the gateway says 2105: HMDS data farm connection is broken:ushmds"
            )
        return ()

    def history(line: Line, *_: Any) -> tuple[Five, ...]:
        asked.append(f"history {line.symbol}")
        return (_bar(0, "250"), _bar(10, "251"))  # the broker's answer ends at the forming bar

    ask = live.ibkr(
        tmp_path, lambda _s: None, silent, lambda *_, **__: {"BBB": PENCE, "AAA": PENCE}, history
    )
    got = ask(UK, NOW)
    assert isinstance(got, live.History) and [b.close for b in got] == [Decimal("2.5")]
    with pytest.raises(live.Gap, match="ushmds reports 2105"):
        ask(replace(UK, symbol="AAA"), NOW)
    assert asked == ["real-time BBB", "history BBB", "real-time AAA"]  # a down farm: no bar asked


def test_a_line_whose_five_minute_question_runs_out_its_time_is_named_at_once_never_asked_again(
    tmp_path: Path,
) -> None:
    asked: list[str] = []

    def out_of_time(*_: Any) -> Any:
        raise TimeoutError

    def history(line: Line, *_: Any) -> tuple[Five, ...]:
        asked.append(line.symbol)
        return ()

    ask = live.ibkr(
        tmp_path, lambda _s: None, out_of_time, lambda *_, **__: {"BBB": PENCE}, history
    )
    with pytest.raises(ValueError, match="for BBB.*timed out"):
        ask(UK, NOW)
    assert asked == []


def test_a_line_the_broker_fails_is_told_alike_by_the_five_minute_and_the_one_minute_question(
    tmp_path: Path,
) -> None:
    def down(*_: Any) -> Any:
        raise ConnectionError("the gateway says 2105: HMDS data farm connection is broken:ushmds")

    def out(*_: Any) -> Any:
        raise TimeoutError

    for newest, match, kind in (
        (down, "ushmds reports 2105", live.Gap),
        (out, "timed out after 40 seconds", ValueError),
    ):
        ask = live.minutes(
            tmp_path, tmp_path / "hot.db", lambda _s: None, newest, lambda *_, **__: {"BBB": PENCE}
        )
        with pytest.raises(kind, match=match):
            ask(UK, NOW)


def test_the_one_minute_question_reaches_back_to_the_last_held_and_keeps_ended_minutes(
    tmp_path: Path,
) -> None:
    asked: list[int] = []
    price = Decimal("250")
    both = (Timed("1m", NOW - timedelta(minutes=1), price, price, price, price, 1),) * 2

    def newest(
        _line: Line, _contract: str, _route: str, seconds: int, _door: object
    ) -> tuple[Timed, ...]:
        asked.append(seconds)
        return (*both, replace(both[0], start=NOW))  # the last one still forming

    ask = live.minutes(
        tmp_path, tmp_path / "hot.db", lambda _s: None, newest, lambda *_, **__: {"BBB": PENCE}
    )
    assert [b.close for b in ask(UK, NOW)] == [Decimal("2.5")] * 2 and asked == [live.FIRST]


def test_a_minute_question_ends_within_the_live_jobs_limit_never_the_doors_120_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    within: list[float | None] = []

    def bars(*_: Any, within: float | None = None) -> tuple[Timed, ...]:
        seen.append(within)
        return ()

    seen = within
    monkeypatch.setattr(paper, "bars", bars)
    listed = live.minutes(
        tmp_path, tmp_path / "hot.db", lambda _s: None, listed=lambda *_, **__: {"BBB": PENCE}
    )
    listed(UK, NOW)
    assert within[0] is not None and within[0] <= live.MINUTE_SECONDS < 55


def test_a_minute_rounds_listing_lookup_ends_within_the_live_jobs_limit_beside_its_bars_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[float | None] = []

    def listed(
        *_: Any, within: float | None = None
    ) -> dict[str, listing.Listing | listing.Unlisted]:
        seen.append(within)
        return {"BBB": PENCE}

    monkeypatch.setattr(paper, "bars", lambda *_, **__: ())
    live.minutes(tmp_path, tmp_path / "hot.db", lambda _s: None, listed=listed)(UK, NOW)
    assert seen[0] is not None and seen[0] <= live.LISTING_SECONDS
    assert live.LISTING_SECONDS + live.MINUTE_SECONDS <= 50


def test_a_five_minute_question_ends_within_the_keeper_jobs_limit_never_the_doors_120_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[float | None] = []

    def bars(*_: Any, within: float | None = None) -> tuple[Five, ...]:
        seen.append(within)
        return ()

    monkeypatch.setattr(paper, "bars", bars)
    ask = live.ibkr(tmp_path, lambda _s: None, listed=lambda *_, **__: {"BBB": PENCE})
    with pytest.raises(ValueError, match="no bars"):
        ask(UK, NOW)
    assert len(seen) == 2 and all(w is not None and w <= live.ROUND_SECONDS for w in seen)
    assert 2 * -(-13 // live.SIDE_BY_SIDE) * live.ROUND_SECONDS < 240


def test_the_polled_minute_question_asks_the_broker_for_a_studied_line(tmp_path: Path) -> None:
    studied = next(x for x in POLLED_LINES if x not in TRADED and x.venue == "US")
    noon = NOW.replace(hour=15, minute=10)
    price = Decimal("250")
    one = tuple(Timed("1m", noon - timedelta(minutes=m), *(price,) * 4, 1) for m in (1, 0))
    seen: list[tuple[Line, ...]] = []

    def listed(
        _home: Path, _now: datetime, lines: tuple[Line, ...], _door: object, **_: float
    ) -> dict[str, Any]:
        seen.append(lines)
        return {
            line.symbol: listing.Listing(line, "9", "SMART", 1, ((Decimal(0), Decimal("0.01")),))
            for line in lines
        }

    ask = live.minutes(tmp_path, tmp_path / "hot.db", lambda _s: None, lambda *_: one, listed)
    assert [b.close for b in ask(studied, noon)] == [price]
    assert seen == [POLLED_LINES]


def _answer(*minutes: int) -> io.BytesIO:
    feeds = (
        "176|20261117 10:40:00 UTC",
        "4|2|-1|2104|Market data farm OK:eu",
        "9|1|7",
        "15|1|DU0000001",
    )
    stamps = [int(datetime(2026, 11, 17, 10, m, tzinfo=UTC).timestamp()) for m in minutes]
    rows = "|".join(f"{t}|5|6|4|5|9|5|1" for t in stamps)
    told = [*feeds, f"17|1|20261117 10:30:00 UTC|20261117 10:40:00 UTC|{len(stamps)}|{rows}"]
    return io.BytesIO(b"".join(paper.message(*m.split("|")) for m in told))


def test_one_minute_bars_off_a_five_minute_mark_are_kept_and_the_five_minute_ask_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[bytes] = []
    monkeypatch.setattr(paper, "dial", lambda talk: talk(_answer(30, 31, 32), sent.append))
    got = live.newest_minutes(UK, "123", "LSE", 300, paper.Door(live.CLIENT))
    assert [(b.span, b.start.minute) for b in got] == [("1m", 30), ("1m", 31), ("1m", 32)]
    asked = ("123", UK.symbol, "STK", "", "0.0", "", "", "LSE", "", UK.currency, "", "", 0)
    ask = ("", "1 min", "300 S", 0, "TRADES", 2, 0, "")
    assert sent[-1] == paper.message(paper.ASK_BARS, 1, *asked, *ask)
    monkeypatch.setattr(paper, "dial", lambda talk: talk(_answer(30, 31), lambda _: None))
    with pytest.raises(ValueError, match="five-minute mark"):
        live.newest_fives(UK, "123", "LSE", 2, paper.Door(live.CLIENT))


def test_every_job_that_talks_to_the_gateway_has_its_own_client_id() -> None:
    """The five-minute round and the minute round once shared 226 and refused each other
    ('326: client id already in use'): each caller's id is read and no two are alike."""
    default = inspect.signature(live.minutes).parameters["clients"].default[0]
    ids = {
        "desk": paper.DESK,
        "zoo": paper.ZOO_CLIENT,
        "conformance": conformance.CLIENT,
        "history": history.CLIENT,
        "five-minute round": live.CLIENT,
        "minute round": default,
        **{f"polled {m}": c[0] for m, c in live.POLLED_CLIENTS.items()},
    }
    assert len(set(ids.values())) == len(ids), ids


def test_the_greenkeepers_client_id_is_in_the_one_table_and_no_two_jobs_share_one() -> None:
    """The greenkeeper dials as 231 and the resident stream held 231 through the US session,
    locking it out ('326'): the whole table is read, the greenkeeper's among it, no id twice."""
    ids = [
        paper.DESK,
        paper.ZOO_CLIENT,
        history.CLIENT,
        live.CLIENT,
        *live.MINUTE_CLIENTS,
        live.GREEN_CLIENT,
        live.STREAM_CLIENT,
        *conformance.CLIENTS.values(),
        *sum(live.POLLED_CLIENTS.values(), ()),
        *live.ROUND_CLIENTS[1:],
        *live.INTRADAY_CLIENTS,
    ]
    assert len(set(ids)) == len(ids), ids
    assert live.GREEN_CLIENT == 231 and live.ROUND_CLIENTS[0] == live.CLIENT


def test_a_round_whose_every_line_answers_slowly_ends_within_one_wait_and_keeps_every_line(
    tmp_path: Path,
) -> None:
    """A history farm that answers slowly cost a 13-line round 13 waits (08:04, 11 Dec: 0 of 13
    kept): the lines ask side by side, each on its own client id. The first SIDE_BY_SIDE questions
    each wait for all the others to be asked: a round that asks one line at a time never meets."""
    lines = [Line(f"L{n:02d}", "LSE", "GBP", 1) for n in range(13)]
    seen: list[int] = []
    meet, asked = threading.Barrier(live.SIDE_BY_SIDE, timeout=30), []

    def newest(line: Line, _c: str, _r: str, _n: int, door: Any) -> tuple[Five, ...]:
        asked.append(line.symbol)
        if len(asked) <= live.SIDE_BY_SIDE:
            meet.wait()
        seen.append(door.client)
        if line.symbol == "L07":
            raise ValueError("no market data")
        return (_bar(0, "250"),)

    ask = live.ibkr(
        tmp_path,
        lambda _s: None,
        newest,
        lambda *_, **__: {ln.symbol: PENCE for ln in lines},
        lambda *_: (),  # the history farm is as silent for L07, at once
    )
    got = keeper_live._answered(lines, NOW, ask, live.SIDE_BY_SIDE, None)
    assert [ln.symbol for ln, a in got.items() if isinstance(a, Refused)] == ["L07"]
    assert sum(not isinstance(a, Refused) for a in got.values()) == 12
    assert set(seen) <= set(live.ROUND_CLIENTS) and len(set(seen)) == live.SIDE_BY_SIDE


def test_a_bar_still_forming_in_a_late_feed_is_never_kept_as_ended(tmp_path: Path) -> None:
    line = Line("BBB", "LSE", "GBP", 1)
    pence = listing.Listing(line, "123", "LSE", 100, ((Decimal(0), Decimal("0.5")),))
    now = datetime(2026, 11, 16, 9, 10, tzinfo=UTC)

    def five(hour: int, minute: int, volume: int) -> Five:
        return Five(now.replace(hour=hour, minute=minute), *(Decimal(250),) * 4, volume)

    # the feed runs 15 minutes late: its newest bar, 08:55, is still forming (451 of its shares)
    given = [five(8, 45, 653), five(8, 50, 653), five(8, 55, 451)]
    ask = live.ibkr(
        tmp_path,
        lambda _s: None,
        lambda *_: tuple(given),
        lambda *_, **__: {"BBB": pence},
    )
    assert [b.start.minute for b in ask(line, now)] == [45, 50]  # the forming bar is not kept
    # the last bar of a closed session is ended though nothing follows it
    given[:] = [five(16, 20, 653), five(16, 25, 653)]
    late = datetime(2026, 11, 16, 16, 40, tzinfo=UTC)
    assert [b.start.minute for b in ask(line, late)] == [20, 25]
