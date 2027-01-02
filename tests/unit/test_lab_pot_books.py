"""The file of books the whole-pot test judges, made from the holding's kept days (RB-1156)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest
from test_lab_balanced_replay import RATES, SWINGS, _bars, _door

from desk.lines import Line
from desk.store import Bar
from lab import balanced_replay, judge_pot

DAY = date(2026, 12, 31)


def test_the_pots_file_joins_the_holdings_days_to_the_markets_same_days_and_is_judged(
    tmp_path: Path,
) -> None:
    """The holding's kept days, the S&P 500 and cash funds' moves over the same days and the first
    half to weigh by, at each level of costs, in a file the pot's judge takes as it is."""
    from lab import pot_books

    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}
    held["ERNS"] = _bars(0.01)
    gone = held["IDTL"].pop(500).day  #: a session the market traded and the holding could not
    door, judged = _door(held), tmp_path / "judge"
    with pytest.raises(ValueError, match="no list is frozen"):
        pot_books.main([str(tmp_path), "2"], door=door)
    judge_pot.freeze(tmp_path, ["balanced"], DAY)
    with pytest.raises(ValueError, match="balanced"):  #: the holding's days are not kept yet
        pot_books.main([str(tmp_path), "2"], door=door)
    assert [p.name for p in judged.iterdir()] == ["pot_list.json"], "a refusal keeps nothing"

    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 0
    assert balanced_replay.main([str(tmp_path), "2"], door=door, rates=RATES) == 0
    true = json.loads((judged / "balanced_replay_days.json").read_text(encoding="utf-8"))
    twice = json.loads((judged / "balanced_replay_days_twice.json").read_text(encoding="utf-8"))
    first = json.loads((judged / "balanced_replay.json").read_text(encoding="utf-8"))["first"]
    close = {b.day.isoformat(): float(b.close) for b in held["VUAG"]}
    days = [first, *true]
    assert gone.isoformat() not in days and first < gone.isoformat() < days[-1]
    market = [close[b] / close[a] - 1 for a, b in zip(days, days[1:], strict=False)]
    paid = {b.day.isoformat(): float(b.close) for b in held["ERNS"]}
    cash = [paid[b] / paid[a] - 1 for a, b in zip(days, days[1:], strict=False)]
    files = {"1": judged / "pot_books.json", "2": judged / "pot_books_twice.json"}
    for times, gains in (("1", true), ("2", twice["gains"])):
        assert pot_books.main([str(tmp_path), times], door=door) == 0
        said = json.loads(files[times].read_text(encoding="utf-8"))
        assert set(said) == {"insample", "market", "cash", "books", "times_true_costs", "days"}
        assert said["times_true_costs"] == int(times)
        assert said["books"] == {"balanced": list(gains.values())}
        assert said["market"] == pytest.approx(market), "a day missed is in the next day's move"
        assert said["cash"] == pytest.approx(cash)
        assert said["insample"] == len(market) // 2, "the first half weighs, the later half judges"

    assert judge_pot.main(files["2"], tmp_path) in (0, 1), "the judge takes the file as it is"
    (row,) = (judged / "pot_verdicts.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(row)["books"] == ["balanced"] and json.loads(row)["times_true_costs"] == 2

    kept = files["2"].read_bytes()
    assert pot_books.main([str(tmp_path), "2"], door=door) == 0, "the same again changes nothing"
    whole, held["VUAG"] = held["VUAG"], _bars(0.5)
    assert pot_books.main([str(tmp_path), "2"], door=door) == 1, "other prices: told, not kept"
    assert files["2"].read_bytes() == kept
    held["VUAG"] = [b for b in whole if b.day.isoformat() != days[9]]
    with pytest.raises(ValueError, match=days[9]):  #: a day the market lacks is named
        pot_books.main([str(tmp_path), "2"], door=door)
    with pytest.raises(ValueError, match="costs"):
        pot_books.main([str(tmp_path), "3"], door=door)

    held["VUAG"], funds, held["ERNS"] = whole, held["ERNS"], []
    with pytest.raises(ValueError, match="ERNS"):  #: no cash fund, no file
        pot_books.main([str(tmp_path), "2"], door=door)
    held["ERNS"] = funds

    def bare(line: Line) -> Sequence[Bar]:
        if line.adjusted:
            raise ValueError(f"{line.symbol} is not held")
        return whole

    with pytest.raises(ValueError, match="VUAG"):  #: never its traded prices in their place
        pot_books.main([str(tmp_path), "2"], door=bare)


def test_a_listed_strategy_with_no_book_is_refused_by_name(tmp_path: Path) -> None:
    """A list naming a strategy whose days nobody keeps is never judged without it."""
    from lab import pot_books

    door = _door({symbol: _bars(swing) for symbol, swing in SWINGS.items()})
    judge_pot.freeze(tmp_path, ["balanced", "golden-cross"], DAY)
    for times in ([], ["2"]):
        assert balanced_replay.main([str(tmp_path), *times], door=door, rates=RATES) == 0
    with pytest.raises(ValueError, match="golden-cross"):
        pot_books.main([str(tmp_path), "2"], door=door)
    assert not (tmp_path / "judge" / "pot_books_twice.json").exists()
