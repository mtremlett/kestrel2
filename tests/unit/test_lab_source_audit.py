"""RB-1181 (O901): the night's daily bars are counted by source. A bar not from the broker needs
the broker's refusal on record, and 98 in 100 from the broker is the pass mark."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import bars, fallbacks, history
from desk.lines import Line
from desk.store import Bar
from lab import source_audit

DAY = date(2026, 11, 14)  #: a Saturday: the last session before it is Friday the 13th
SESSION = date(2026, 11, 13)
LINES = tuple(Line(f"AA{n:02}", "US", "USD", 1) for n in range(50))


def _keep(path: Path, line: Line, source: bars.Source) -> None:
    price = Decimal(10)
    with bars.writing(path, source) as opened:
        opened.days(line, [Bar(SESSION, price, price, price, price, 100)])


def test_98_in_100_from_the_broker_with_the_rest_explained_is_green(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    for line in LINES[:-1]:
        _keep(path, line, bars.Source.IBKR)
    _keep(path, LINES[-1], bars.Source.ARCHIVE)
    fallbacks.keep(path, LINES[-1], SESSION, bars.Source.ARCHIVE, ["ibkr: no such line"])
    green, said = source_audit.audit(path, DAY, LINES)
    assert green, said
    assert f"{SESSION} US: 49 of 50 daily bars from IBKR, 98.0 in 100" in said
    assert "AA49: ibkr: no such line" in said, "an exception is named with the broker's words"


def test_a_free_bar_with_no_refusal_on_record_is_red_and_named(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    for line in LINES[:-1]:
        _keep(path, line, bars.Source.IBKR)
    _keep(path, LINES[-1], bars.Source.ARCHIVE)
    green, said = source_audit.audit(path, DAY, LINES)
    assert not green and "no refusal on record: AA49" in said


def test_under_98_in_100_is_red_and_a_line_with_no_bar_is_not_counted_as_the_brokers(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    for line in LINES[:40]:
        _keep(path, line, bars.Source.IBKR)
    green, said = source_audit.audit(path, DAY, LINES)
    assert not green
    assert "40 of 50 daily bars from IBKR, 80.0 in 100" in said and "10 with no bar" in said


def test_a_missing_bar_is_red_unless_the_broker_itself_refused_it(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    for line in LINES[:-1]:
        _keep(path, line, bars.Source.IBKR)
    green, said = source_audit.audit(path, DAY, LINES)
    assert not green and "no refusal on record: AA49" in said
    silence = [f"ibkr: {history.HISTORY_SILENCE} 45 s of asking"]
    fallbacks.keep(path, LINES[-1], SESSION, bars.Source.ARCHIVE, silence)
    assert not source_audit.audit(path, DAY, LINES)[0], "a silence is no refusal"
    fallbacks.keep(path, LINES[-1], SESSION, bars.Source.ARCHIVE, ["ibkr: no such line"])
    green, said = source_audit.audit(path, DAY, LINES)
    assert green and "AA49: no bar, ibkr: no such line" in said


def test_under_98_in_100_is_red_though_every_exception_is_refused(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    for line in LINES[:-2]:
        _keep(path, line, bars.Source.IBKR)
    for line in LINES[-2:]:
        _keep(path, line, bars.Source.ARCHIVE)
        fallbacks.keep(path, line, SESSION, bars.Source.ARCHIVE, ["ibkr: no such line"])
    green, said = source_audit.audit(path, DAY, LINES)
    assert not green and "48 of 50 daily bars from IBKR, 96.0 in 100" in said
    assert ", no refusal on record:" not in said, "red by the share alone"
