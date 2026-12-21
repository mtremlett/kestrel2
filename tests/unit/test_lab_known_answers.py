"""RB-385: books of known worth asked of the board's own rungs, never kept, counted or ticketed;
and the watch that says when a rung answers every real strategy alike."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk.lines import TAG
from desk.store import Bar
from lab import (
    answers_watch,
    judge_board,
    judge_catalogue_tries,
    judge_counted,
    judge_final,
    judge_results,
    judge_strategies,
    judge_ticket,
    judge_tries,
    known_answers,
)
from lab.judge_final import Verdict
from lab.known_answers import BOOKS_A_KIND, Answer, Answers, Prices

ASKED = tuple(rung.name for rung in judge_board.BOARD_RUNGS)
EDGE = known_answers.WORTH


@pytest.fixture(scope="module")
def market() -> Prices:
    """Ten made-up funds of eight years: nine risky, each its own, and cash."""
    steps = np.random.default_rng(3).normal(0.0002, 0.01, (2000, judge_strategies.KINDS))
    steps[:, -1] = 0.00005
    closes = np.round(1e6 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    return Prices(closes, tuple(date(2010, 1, 1) + timedelta(n) for n in range(2000)))


def _as_stated() -> Answers:
    """Every kind answered just as stated: each rung refuses its fewest, the most books pass."""
    out: Answers = {}
    for kind, stated in known_answers.SAID_BEFOREHAND.items():
        books = []
        for n in range(BOOKS_A_KIND):
            refused = tuple(r for r in ASKED if n < stated.refuses.get(r, (0, 0))[0])
            passed = n >= BOOKS_A_KIND - stated.passes[1]
            verdict = Verdict.PASSED if passed else Verdict.REFUSED
            books.append(Answer(verdict, refused, ASKED, EDGE.get(kind, 0.3)))
        out[kind] = tuple(books)
    return out


def _refusing(books: tuple[Answer, ...], rung: str, count: int) -> tuple[Answer, ...]:
    return tuple(
        a._replace(refused=(*a.refused, rung), verdict=Verdict.REFUSED) if n < count else a
        for n, a in enumerate(books)
    )


def test_a_book_peeks_as_often_as_told_and_holds_its_share_a_spell_at_a_time(
    market: Prices,
) -> None:
    """Always peeking holds just the spells that beat cash over the days the book earns; never
    peeking holds about half of them; cash is never held, and a book is the same on a longer day."""
    closes = market.closes
    seen, coin = (known_answers.planted(closes, p, 7) for p in (1.0, 0.0))
    assert set(np.unique(seen)) == {0, known_answers.BOOK_SHARE} and not seen[:, -1].any()
    moves = np.diff(np.log(closes), axis=0)
    held = np.vstack([seen[:1] * 0, seen[:-1]])[:-1] > 0
    over = moves[:, :-1] - moves[:, -1:]
    assert (np.where(held[:, :-1], over, 0).sum(axis=0) > 1).all(), "each fund's spells all rise"
    assert 0.4 < (coin[:, :-1] > 0).mean() < 0.6
    turns = np.flatnonzero(np.diff(seen[:, 0]))
    assert set(np.diff(turns) % known_answers.SPELL) == {0}
    whole = known_answers.SPELL * 90
    assert np.array_equal(known_answers.planted(closes[:whole], 0.0, 7), coin[:whole])


def test_a_true_edge_passes_what_a_coin_toss_does_not_and_neither_is_kept_counted_or_ticketed(
    market: Prices, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every rung of the board asked for real: the peeking book is refused by neither chance nor
    luck, the coin's by both. No writer of answers is called, no try counted, no file written, no
    name left; and the ticket's door refuses the name."""
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.chdir(tmp_path)

    def wrote(*_: object, **__: object) -> None:
        raise AssertionError("a planted book was kept")

    monkeypatch.setattr(judge_final, "record", wrote)
    monkeypatch.setattr(judge_results, "keep", wrote)
    monkeypatch.setitem(known_answers.PEEKS, "edge-1.5", 0.9)
    before = judge_tries.count(judge_catalogue_tries.tried())
    luck = known_answers.mark()
    edge, coin = (known_answers.ask(market, luck, (k, 100)) for k in ("edge-1.5", "no-skill"))
    assert edge.asked == coin.asked == ASKED, "a rung of the board was not asked"
    assert edge.sharpe > 2 > 1 > coin.sharpe
    assert "chance" not in edge.refused and {"chance", "luck"} <= set(coin.refused)
    assert coin.verdict is Verdict.REFUSED
    assert judge_tries.count(judge_catalogue_tries.tried()) == before
    assert known_answers.mark() == luck == judge_tries.mark(before)
    assert known_answers.BOOK_NAME not in judge_strategies.REGISTERED
    assert known_answers.BOOK_NAME not in judge_board.askable()
    bars = [Bar(date(2026, 12, 21), *(Decimal(100),) * 4, 0)]  #: refused by name, not for prices
    with pytest.raises(ValueError, match="no paper ticket, its newest answer"):
        judge_ticket.make(known_answers.BOOK_NAME, lambda _: bars, tmp_path, Decimal(1), tmp_path)
    assert not list(tmp_path.rglob("*"))


def test_a_book_that_faults_leaves_no_name_behind(
    market: Prices, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rung that raises is a fault, never an answer, and the planted book is taken away."""

    def broken(*_: object, **__: object) -> bool:
        raise RuntimeError("rung")

    monkeypatch.setattr(judge_board, "extend", broken)
    with pytest.raises(RuntimeError, match="rung"):
        known_answers.ask(market, 3.16, ("no-skill", 100))
    assert known_answers.BOOK_NAME not in judge_strategies.REGISTERED


def test_neither_module_is_in_the_ladders_code_mark() -> None:
    """A change to this check never makes the ladder's pass rates uncounted."""
    names = {file.stem for file in judge_counted.files()}
    assert names and not names & {"known_answers", "answers_watch"}


def test_what_was_stated_is_green_and_each_fault_is_red_by_name() -> None:
    """Answers as stated are green. Red: any rung refusing one more true edge than stated, a coin
    toss passed or put on paper trial, too few edges passing, a book that earns something else
    (or nothing readable), and a kind short of its books."""
    good = _as_stated()
    assert known_answers.faults(good) == ()
    assert list(known_answers.tell(good))[-1].startswith("GREEN")
    for kind in EDGE:
        for rung in ASKED:
            most = known_answers._band(kind, rung)[1]
            if most < BOOKS_A_KIND:
                bad = good | {kind: _refusing(good[kind], rung, most + 1)}
                assert any(
                    f.startswith(f"{rung} refuses true edges: {most + 1} of")
                    for f in known_answers.faults(bad)
                ), (kind, rung)
    coin = good["no-skill"]
    for verdict in (Verdict.PASSED, Verdict.PAPER_TRIAL):
        bad = good | {"no-skill": (coin[0]._replace(verdict=verdict), *coin[1:])}
        assert known_answers.faults(bad) == ("1 of 20 books of no skill were let through",)
        assert list(known_answers.tell(bad))[-1].startswith("RED: 1 of 20")
    strong = good["edge-1.3"]
    none = tuple(a._replace(verdict=Verdict.REFUSED) for a in strong)
    assert "only 0 of 20" in known_answers.faults(good | {"edge-1.3": none})[0]
    for off in (0.2, float("nan")):
        moved = tuple(a._replace(sharpe=a.sharpe + off) for a in strong)
        assert "yearly Sharpe" in known_answers.faults(good | {"edge-1.3": moved})[0]
    assert known_answers.faults(good | {"no-skill": coin[1:]}) == (
        "no-skill: 19 books asked, not 20",
    )


def test_each_rung_has_one_line_with_what_was_stated_and_a_strange_count_is_said() -> None:
    """A rung new to the board needs no edit here: it may refuse the few any rung may."""
    good = _as_stated()
    lines = list(known_answers.tell(good))
    assert [line.partition(":")[0] for line in lines[1 : 1 + len(ASKED)]] == list(ASKED)
    assert "NOT AS STATED" not in "".join(lines)
    let = tuple(
        a._replace(refused=tuple(r for r in a.refused if r != "chance")) for a in good["no-skill"]
    )
    (chance,) = (
        line for line in known_answers.tell(good | {"no-skill": let}) if line.startswith("chance: ")
    )
    assert "no-skill 0 (18-20, NOT AS STATED)" in chance
    assert known_answers._band("edge-1.3", "a rung to come") == (0, known_answers.FEW_REFUSED)


def test_the_prices_are_the_funds_with_dividends_from_the_last_funds_first_day() -> None:
    """Every fund's twin is read, cash last, each on the same sessions."""
    funds = judge_board.funds()
    days = [date(2020, 1, 1) + timedelta(n) for n in range(400)]
    held = {
        fund.symbol + TAG: [
            Bar(d, *(Decimal(100 + i + n % 3),) * 4, 0) for n, d in enumerate(days[i:])
        ]
        for i, fund in enumerate(funds)
    }
    got = known_answers.prices(lambda line: held[line.symbol], funds)
    assert got.days == tuple(days[len(funds) - 1 :])
    last = len(funds) - 1
    assert got.closes[0].tolist() == [100 * (100 + i + (last - i) % 3) for i in range(len(funds))]


def _kept(data: Path, rows: dict[str, dict[str, bool]], ladder: str) -> None:
    path = data / judge_results.RESULTS
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        for name, said in rows.items():
            rungs = {rung: [yes, 1.0, 2.0] for rung, yes in said.items()}
            row = {"strategy": name, "verdict": "refused", "rungs": rungs}
            out.write(json.dumps(row | {"ladder": ladder, "judged": "2026-12-21"}) + "\n")


def test_the_watch_names_a_rung_that_answers_every_real_strategy_alike(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refused every one, passed every one, and neither, each with its count; the newest answer of
    a strategy is the one read, and how many came from the ladder as it is now is said."""
    old = {"luck": True, "costs": False, "years": True, "alive": True}
    _kept(tmp_path, {"a": old}, "before")
    new = {"luck": False, "costs": True, "alive": True}
    _kept(tmp_path, {"a": new | {"years": False}, "b": new | {"years": True}}, judge_counted.mark())
    _kept(tmp_path, {"c": {"luck": False, "costs": True, "years": True}}, "before")
    assert answers_watch.main([], tmp_path) == 0
    assert capsys.readouterr().out.splitlines() == [
        "3 real strategies' newest answers read, 2 from the ladder as it is now",
        "alive: passed every one of 2, as it should: it reads the funds alone",
        "costs: PASSED EVERY ONE of the 3 it was asked",
        "luck: REFUSED EVERY ONE of the 3 it was asked",
        "years: refused 1 of 3",
    ]


def test_the_watch_says_so_when_no_strategy_has_been_judged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert answers_watch.main([], tmp_path) == 0
    assert capsys.readouterr().out.startswith("0 real strategies' newest answers read, 0 from")
