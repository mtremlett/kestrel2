"""RB-385: books of known worth asked of the board's own rungs, never kept, counted or ticketed;
and the watch that says when a rung answers every real strategy alike."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import bars, venues
from desk.lines import TAG
from desk.store import Bar
from lab import (
    answers_watch,
    judge_board,
    judge_catalogue_tries,
    judge_counted,
    judge_final,
    judge_fresh,
    judge_results,
    judge_strategies,
    judge_ticket,
    judge_tries,
    known_answers,
)
from lab.judge_final import Verdict
from lab.known_answers import BOOKS_A_KIND, Answer, Answers, Prices
from lab.universe_parts import SEALED_TO, due

ASKED = tuple(rung.name for rung in judge_board.BOARD_RUNGS)
EDGE = known_answers.WORTH


@pytest.fixture(scope="module")
def market() -> Prices:
    """Ten made-up funds of eight years of New York's sessions: nine risky, and cash."""
    steps = np.random.default_rng(3).normal(0.0002, 0.01, (2000, judge_strategies.KINDS))
    steps[:, -1] = 0.00005
    closes = np.round(1e6 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    return Prices(closes, due(date(2010, 1, 1), SEALED_TO)[-2000:])


def _store(home: Path) -> Path:
    """The ten funds and their twins as the desk keeps them, to Friday 18 December 2026."""
    with bars.writing(home / bars.LIVE) as opened:
        for fund in judge_board.funds():
            for line in (fund, replace(fund, symbol=fund.symbol + TAG)):
                days = venues.sessions("US", date(2026, 11, 2), date(2026, 12, 18))
                opened.days(line, [Bar(d, *(Decimal(100),) * 4, 0) for d in days])
    return home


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
    market: Prices,
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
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
    assert coin.verdict is Verdict.REFUSED, "its prices are whole: a verdict, not unproven"
    assert judge_tries.count(judge_catalogue_tries.tried()) == before
    assert known_answers.mark() == luck == judge_tries.mark(before)
    assert known_answers.BOOK_NAME not in judge_strategies.REGISTERED
    assert known_answers.BOOK_NAME not in judge_board.askable()
    name, now = known_answers.BOOK_NAME, datetime(2026, 12, 21, 20, tzinfo=UTC)
    door = judge_fresh.reader(_store(tmp_path_factory.mktemp("store")), now)
    assert judge_fresh.faults(door, now) == (), "refused by name, not for prices"
    with pytest.raises(ValueError, match="no paper ticket, its newest answer"):
        judge_ticket.make(name, door, tmp_path, Decimal(1), tmp_path, now)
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
    doubt = good | {"no-skill": (coin[0]._replace(verdict=Verdict.UNPROVEN), *coin[1:])}
    assert known_answers.faults(doubt) == (), "no verdict opens no door"
    assert list(known_answers.tell(doubt))[-2].endswith("refused 19, unproven 1")
    strong = good["edge-1.3"]
    none = tuple(a._replace(verdict=Verdict.REFUSED) for a in strong)
    assert "only 0 of 20" in known_answers.faults(good | {"edge-1.3": none})[0]
    for off in (0.2, float("nan")):
        moved = tuple(a._replace(sharpe=a.sharpe + off) for a in strong)
        assert "yearly Sharpe" in known_answers.faults(good | {"edge-1.3": moved})[0]
    assert known_answers.faults(good | {"no-skill": coin[1:]}) == (
        "no-skill: 19 books asked, not 20",
    )


def test_a_rung_that_refuses_fewer_than_stated_is_red_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other side of every band: coin tosses no longer refused though another rung still stops
    them, an edge refused less often, a rung gone from the board, and more edges passing."""
    good = _as_stated()

    def without(kind: str, rung: str) -> Answers:
        books = (a._replace(refused=tuple(r for r in a.refused if r != rung)) for a in good[kind])
        return good | {kind: tuple(books)}

    for kind, stated in known_answers.SAID_BEFOREHAND.items():
        for rung, (least, _) in stated.refuses.items():
            red = [f for f in known_answers.faults(without(kind, rung)) if f.startswith(rung)]
            assert len(red) == (least > 0), (kind, rung)
    assert known_answers.faults(without("no-skill", "chance")) == (
        "chance lets books of no skill by: refused 0 of 20 no-skill, at least 18",
    )
    gone = without("no-skill", "market")
    left = tuple(r for r in ASKED if r != "market")
    gone = gone | {"no-skill": tuple(a._replace(asked=left) for a in gone["no-skill"])}
    assert known_answers.faults(gone)[0].startswith("market lets books of no skill by")
    fewer = known_answers.SAID_BEFOREHAND["edge-1.0"]._replace(passes=(0, 9))
    monkeypatch.setitem(known_answers.SAID_BEFOREHAND, "edge-1.0", fewer)
    more = good | {"edge-1.0": tuple(a._replace(verdict=Verdict.PASSED) for a in good["edge-1.0"])}
    assert known_answers.faults(more) == ("20 of 20 edge-1.0 books pass, at most 9",)


def test_a_coin_toss_is_kept_from_real_money_by_a_rung_that_votes_and_its_silence_is_red() -> None:
    """What four rungs refuse of coin tosses is stated, and only the market and chance of them
    vote (O742, RB-1092). Once both let coin tosses by, the ladder's own join gives them real
    money: red. A walk that refuses them again, or a true 1.0 the market refuses, is red too."""
    refuses = known_answers.SAID_BEFOREHAND["no-skill"].refuses
    floors = {rung for rung, (least, _) in refuses.items() if least}
    assert floors == {"luck", "survival", "chance", "market"}

    def joined(refused: set[str]) -> judge_final.Final:
        said = {r: judge_final.Said(r not in refused, 1.0, 3.0, 0.5) for r in ASKED}
        return judge_final.final(ASKED, said)

    assert joined(floors).refused == ("chance", "market")
    assert joined(floors - {"market"}).refused == ("chance",), "a second lock"
    slipped = joined(floors - {"chance", "market"})
    assert slipped.verdict is Verdict.PASSED
    good = _as_stated()
    assert min(refuses[rung][0] for rung in floors) >= 17
    through = tuple(
        Answer(slipped.verdict, tuple(floors - {"chance", "market"}), ASKED, 0.3)
        for _ in good["no-skill"]
    )
    assert known_answers.faults(good | {"no-skill": through}) == (
        "chance lets books of no skill by: refused 0 of 20 no-skill, at least 18",
        "market lets books of no skill by: refused 0 of 20 no-skill, at least 18",
        "20 of 20 books of no skill were let through",
    )
    walked = good | {"no-skill": _refusing(good["no-skill"], "walk", 3)}
    assert known_answers.faults(walked) == (
        "walk refuses books of no skill: 3 of 20 no-skill books, at most 2",
    )
    held = good | {"edge-1.0": _refusing(good["edge-1.0"], "market", 3)}
    assert known_answers.faults(held) == (
        "market refuses true edges: 3 of 20 edge-1.0 books, at most 2",
        "only 17 of 20 edge-1.0 books pass, at least 18",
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


NIGHT = datetime(2026, 12, 22, 4, 30, tzinfo=UTC)
READ = datetime(2026, 12, 22, 7, 15, tzinfo=UTC)


@pytest.mark.parametrize("broken", [False, True])
def test_a_whole_run_keeps_its_faults_and_the_watch_reads_them(
    broken: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`main` itself, its books answered by hand: the watch exits as the run did, naming the rung;
    nothing but the run's own line is kept."""
    got = _as_stated()
    if broken:
        coin = tuple(a._replace(refused=("luck", "walk")) for a in got["no-skill"])
        got = got | {"no-skill": coin}
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(known_answers, "prices", lambda *_: None)
    monkeypatch.setattr(known_answers, "answers", lambda *_, **__: got)
    monkeypatch.setattr(judge_fresh, "faults", lambda *_: ())
    assert known_answers.main([]) == int(broken)
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == [tmp_path / known_answers.KEPT_RUNS]
    capsys.readouterr()
    assert answers_watch.main([], tmp_path) == int(broken)
    line = capsys.readouterr().out.splitlines()[-1]
    assert line.startswith(f"KNOWN ANSWERS {'RED' if broken else 'GREEN'}, last run 20")
    assert ("look at this rung: chance lets books of no skill by" in line) == broken


def test_a_paper_tickets_stale_prices_turn_a_run_right_in_every_answer_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-389: green while Monday trades on Friday's close, red once Monday is over and its bar is
    not held, by the run, its kept line and the morning's, each naming the fund and the day."""
    monkeypatch.setenv("KESTREL2_DATA", str(_store(tmp_path)))
    monkeypatch.setattr(known_answers, "prices", lambda *_: None)
    monkeypatch.setattr(known_answers, "answers", lambda *_, **__: _as_stated())
    trading, over = (datetime(2026, 12, 21, hour, tzinfo=UTC) for hour in (20, 21))
    assert known_answers.main([], trading) == 0
    assert capsys.readouterr().out.splitlines()[-1].startswith("GREEN")
    assert known_answers.main([], over) == 1
    assert (
        capsys.readouterr()
        .out.splitlines()[-1]
        .startswith(f"RED: {known_answers.NOT_FRESH}: VTI's")
    )
    assert answers_watch.main(["morning"], tmp_path, over) == 1
    said = capsys.readouterr().out
    assert "UTC; no paper ticket can be made: VTI's prices end on 2026-12-18" in said
    assert "2026-12-21 (and 9 more funds)" in said and "this rung" not in said


def test_a_run_whose_ladder_changed_under_it_is_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(known_answers, "prices", lambda *_: None)
    monkeypatch.setattr(known_answers, "answers", lambda *_, **__: _as_stated())
    monkeypatch.setattr(judge_counted, "digest", lambda _: "another")
    monkeypatch.setattr(judge_counted, "mark", lambda: "the one asked")
    with pytest.raises(SystemExit, match="not kept"):
        known_answers.main([])
    assert not list(tmp_path.rglob("*"))


def _unmeasured_cut(capsys: pytest.CaptureFixture[str]) -> str:
    """What was said, less the count of rungs measured alone while none is."""
    return re.sub("; 0 of 12 rungs measured alone.*", "", capsys.readouterr().out)


def test_the_morning_line_is_green_only_on_last_nights_run_of_this_ladder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Never run, a day old, dated ahead, or of another ladder: NOT RUN, with the last run's day."""

    def line(now: datetime = READ) -> tuple[int, str]:
        code = answers_watch.main(["morning"], tmp_path, now)
        return code, _unmeasured_cut(capsys)

    assert line() == (2, "KNOWN ANSWERS NOT RUN, last run never\n")
    known_answers.keep(tmp_path, judge_counted.mark(), (), NIGHT)
    assert line() == (0, "KNOWN ANSWERS GREEN, last run 2026-12-22 04:30 UTC\n")
    for off in (NIGHT + timedelta(days=1), NIGHT - timedelta(minutes=1)):
        assert line(off) == (2, "KNOWN ANSWERS NOT RUN, last run 2026-12-22 04:30 UTC\n")
    known_answers.keep(tmp_path, "another ladder", (), NIGHT)
    code, said = line()
    assert code == 2 and said.startswith("KNOWN ANSWERS NOT RUN") and "has changed since" in said


ALIKE = {"luck": False, "costs": True}
BY = {"luck": True, "costs": True}


def _morning(home: Path, capsys: pytest.CaptureFixture[str], day: int) -> tuple[int, str]:
    """The 07:15 read `day` days after the first, its planted books answered that night."""
    known_answers.keep(home, judge_counted.mark(), (), NIGHT + timedelta(days=day))
    code = answers_watch.main(["morning"], home, READ + timedelta(days=day))
    return code, _unmeasured_cut(capsys)


def test_a_rung_that_refused_every_real_strategy_is_a_look_never_green_nor_red(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """It has a code of its own, names rung and count, and goes when one strategy gets by."""
    _kept(tmp_path, {"a": ALIKE, "b": ALIKE}, judge_counted.mark())
    code, said = _morning(tmp_path, capsys, 0)
    assert code == answers_watch.LOOK_EXITS["LOOK"] and code not in (0, 1, 2)
    assert said == (
        "KNOWN ANSWERS LOOK, last run 2026-12-22 04:30 UTC; look at real strategies' answers: "
        "luck refused every one of 2 (TELL: the first day)\n"
    )
    _kept(tmp_path, {"b": BY}, judge_counted.mark())
    assert _morning(tmp_path, capsys, 1) == (
        0,
        "KNOWN ANSWERS GREEN, last run 2026-12-23 04:30 UTC\n",
    )


def test_a_look_is_told_the_first_day_on_a_change_and_once_a_week(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every other day it is still LOOK, with when it was told; a second read of a day says the
    same as the first; the plain command tells no one, so it keeps nothing."""

    def tells(day: int) -> str:
        code, said = _morning(tmp_path, capsys, day)
        assert code == 3
        return said.rpartition("(")[2].removesuffix(")\n")

    _kept(tmp_path, {"a": ALIKE}, judge_counted.mark())
    assert answers_watch.main([], tmp_path, READ) == 2 and capsys.readouterr()
    assert not (tmp_path / answers_watch.LOOKS_TOLD).exists()
    assert [tells(day) for day in (0, 0, 1, 6)] == [
        *("TELL: the first day",) * 2,
        *("told 2026-12-22",) * 2,
    ]
    assert [tells(day) for day in (7, 8)] == ["TELL: a week since it was told", "told 2026-12-29"]
    _kept(tmp_path, {"a": ALIKE | {"walk": False}}, judge_counted.mark())
    assert [tells(day) for day in (9, 10)] == ["TELL: the rungs changed", "told 2026-12-31"]
    _kept(tmp_path, {"a": BY}, judge_counted.mark())
    assert _morning(tmp_path, capsys, 11)[0] == 0
    _kept(tmp_path, {"a": ALIKE}, judge_counted.mark())
    assert tells(12) == "TELL: the first day"


@pytest.mark.parametrize("faults", [("chance lets books of no skill by",), ()])
def test_a_look_never_hides_a_red_or_a_night_not_run(
    faults: tuple[str, ...], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both hold: the word and the exit are the worse one's, and the look is still in the line."""
    _kept(tmp_path, {"a": ALIKE}, judge_counted.mark())
    known_answers.keep(tmp_path, judge_counted.mark(), faults, NIGHT)
    late = READ if faults else READ + timedelta(days=1)
    code = answers_watch.main(["morning"], tmp_path, late)
    said = capsys.readouterr().out
    assert code == (1 if faults else 2)
    assert said.startswith(f"KNOWN ANSWERS {'RED' if faults else 'NOT RUN'}, last run 2026-12-22")
    assert all(f"look at this rung: {fault}" in said for fault in faults)
    assert "luck refused every one of 1 (TELL: the first day)" in said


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
    assert answers_watch.main([], tmp_path) == 2
    assert capsys.readouterr().out.splitlines()[:-1] == [
        "3 real strategies' newest answers read, 2 from the ladder as it is now",
        "alive: passed every one of 2, as it should: it reads the funds alone",
        "costs: PASSED EVERY ONE of the 3 it was asked",
        "luck: REFUSED EVERY ONE of the 3 it was asked",
        "years: refused 1 of 3",
    ]


def test_the_watch_names_each_rung_whose_planted_rates_are_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing kept is none of twelve. Eleven rows, luck's from an older ladder and none for walk:
    ten, both named, and a measured rung's two figures in the long form."""
    assert answers_watch.main([], tmp_path) == 2
    said = capsys.readouterr().out
    assert said.startswith("0 real strategies' newest answers read, 0 from")
    assert "0 of 12 rungs measured alone" in said
    path = tmp_path / answers_watch.KEPT_RUNG_RATES
    path.parent.mkdir(parents=True, exist_ok=True)
    rates = {"refuse": [97, 101], "pass": [53, 103]}
    rows = [
        {"ladder": "older" if r.name == "luck" else judge_counted.mark(), "rung": r.name} | rates
        for r in judge_board.BOARD_RUNGS
        if r.name != "walk"
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    assert answers_watch.main(["morning"], tmp_path) == 2
    said = capsys.readouterr().out
    assert "10 of 12 rungs measured alone, not measured: luck, walk" in said
    answers_watch.main([], tmp_path)
    lines = capsys.readouterr().out.splitlines()[:-1]
    figures = "refused 97 of 101 planted to refuse, passed 53 of 103 planted to pass"
    assert f"chance measured alone: {figures}" in lines
    assert not any(x.startswith(("luck measured", "walk measured")) for x in lines)
