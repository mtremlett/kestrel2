"""The power table the ladder's marks are set from: planted edges of real size, never a real one."""

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from lab import judge_board, judge_rates, judge_rung_market
from lab import judge_power as power
from lab.judge_final import Verdict
from lab.judge_holdings import Holdings
from lab.judge_power import TODAY, Asked, Marks

STRONG = Asked("PASSED", (), True, 4.0, 4.0)


def _books(**some: list[Asked]) -> dict[str, list[Asked]]:
    """Every row refused but the ones given, each filled to 200 with refusals."""
    no = Asked("REFUSED", ("market",), False, None, None)
    return {
        k: (some.get(k.replace("-", "_").replace(".", ""), []) + [no] * 200)[:200]
        for k in power.POWER_ROWS
    }


def test_a_planted_edge_is_what_is_left_after_costs_and_the_market_and_the_market_pays() -> None:
    """Twenty years a book; what the market rung leaves of it earns the edge planted, whatever the
    market pays; the market itself pays its premium in every row but the fake's."""
    swing = 0.9 / 2 * 0.01 * 252**0.5  #: a year's swing of what is left
    for kind, edge in (("edge-0", 0.0), ("edge-0.4", 0.4), ("fake", 0.0)):
        gains, market = [], []
        for seed in range(60):
            closes, days = power.planted(kind, seed)
            assert closes.shape[0] == 20 * 252 == len(days)
            got = judge_rung_market.left(Holdings(judge_rates.ON_BOARD, closes, days))
            assert got is not None
            gains.append(got[1] / swing)
            moves = np.diff(closes[:, 0]) / closes[:-1, 0]
            market.append(float(moves.mean() / moves.std()) * 252**0.5)
        assert np.mean(gains) == pytest.approx(edge, abs=0.09), kind
        assert np.mean(market) == pytest.approx(0.0 if kind == "fake" else 0.5, abs=0.11), kind
    assert power.POWER_ROWS["edge-0.4"] == (0.4, 0.5) and power.POWER_ROWS["edge-0"] == (0.0, 0.5)


def test_the_board_answers_each_planted_book_and_todays_marks_are_its_own_answer() -> None:
    """The board's own path answers; at today's marks the table counts that answer and no other."""
    for job in (("edge-1", 2000), ("rider", 2000)):
        got = power.one(job)
        said = judge_board.asked_whole(judge_rates.ON_BOARD, *power.planted(*job)).final
        assert said is not None and (got.verdict, got.refused) == (said.verdict.name, said.refused)
        paper, real = power.reaches(got, TODAY)
        assert paper is (said.verdict is not Verdict.REFUSED)
        assert real is (said.verdict is Verdict.PASSED)


def test_no_candidate_lets_a_book_to_real_money_that_todays_marks_refuse() -> None:
    """A candidate may open the paper door; real money only ever gets harder."""
    trial = dataclasses.replace(STRONG, verdict="PAPER_TRIAL", refused=("market",))
    shut = dataclasses.replace(trial, verdict="REFUSED")
    assert TODAY in power.CANDIDATES and len(set(power.CANDIDATES)) == len(power.CANDIDATES)
    assert not any(power.reaches(x, m)[1] for x in (trial, shut) for m in power.CANDIDATES)
    assert power.reaches(shut, TODAY) == (False, False)
    assert power.reaches(shut, Marks(False, 2.0, None)) == (True, False)
    assert power.reaches(STRONG, Marks(True, 4.5, None)) == (False, False)
    unread = dataclasses.replace(STRONG, left=None)
    assert power.reaches(unread, Marks(True, None, 0.0)) == (False, False)


def test_the_targets_are_fixed_before_the_table_and_each_is_missed_by_name() -> None:
    """A fake 0 of 200 on paper and for real money, a rider at most 2, a true 0.4 at least 100."""
    good = _books(edge_04=[STRONG] * 100, rider=[STRONG] * 2)
    assert power.missed(good, TODAY) == []
    bad = _books(edge_04=[STRONG] * 99, rider=[STRONG] * 3, fake=[STRONG])
    said = " ".join(power.missed(bad, TODAY))
    assert all(w in said for w in ("fake paper 1", "fake real 1", "rider paper 3", "rider real 3"))
    assert "edge-0.4 paper 99" in said
    assert list(power.tell(bad))[-1].startswith("NO CANDIDATE MEETS THE TARGETS")
    assert "MEETS" in " ".join(power.tell(good)) and "NO CANDIDATE" not in " ".join(
        power.tell(good)
    )


def test_the_table_is_joined_whole_kept_once_under_its_code_and_read_only_under_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Twenty shards of ten seeds make one table; a missing one, or other code, is refused."""
    shards, data, code = tmp_path / "shards", tmp_path / "data", power.code()
    assert power.code() == code, "one code, one mark"
    monkeypatch.setattr(power, "code", lambda: code)  #: not parsed again a shard
    shards.mkdir()
    for first in range(2000, 2200, 10):
        books = {k: [list(dataclasses.astuple(STRONG))] * 10 for k in power.POWER_ROWS}
        row = {"code": power.code(), "first": first, "past": first + 10, "books": books}
        (shards / f"power-{first}.json").write_text(json.dumps(row), "utf-8")
    joined = power.join(shards)
    assert {k: len(v) for k, v in joined["books"].items()} == dict.fromkeys(power.POWER_ROWS, 200)
    assert power.kept(data) is None and power.kept(data, 2200) is None
    power.keep(data, joined)
    assert power.kept(data, 2200) is None
    found = power.kept(data)
    assert found is not None and power.books(found)["fake"][0] == STRONG
    with pytest.raises(SystemExit, match="already kept"):
        power.keep(data, joined)
    with monkeypatch.context() as changed:
        changed.setattr(power, "code", lambda: "other")
        assert power.kept(data) is None
        with pytest.raises(SystemExit, match="other code"):
            power.join(shards)
    (shards / "power-2100.json").unlink()
    with pytest.raises(SystemExit, match="not the 200 seeds"):
        power.join(shards)
