"""The board's files: settings and marks dated before a strategy's first run (LAD-01)."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray
from test_lab_card_board import _write, cards, store  # noqa: F401 - asked for by name

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    history_bars,
    judge,
    judge_board_crash,
    judge_book,
    judge_costs,
    judge_counted,
    judge_final,
    judge_luck,
    judge_results,
    judge_rung_costs,
    judge_rung_luck,
    judge_rung_walk,
    judge_strategies,
)
from lab import judge_board as jb
from lab.judge_holdings import Holdings

RAN = date(2026, 12, 14)


@pytest.fixture(scope="module", autouse=True)
def _given() -> Iterator[None]:
    """The board's rungs, each proved by test_lab_judge.py and its proof's tests, handed over."""
    mp = pytest.MonkeyPatch()
    mp.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    #: the ladder counted: what an uncounted one says is test_lab_judge_counted.py's
    mp.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    yield
    mp.undo()


def test_the_board_tests_are_given_the_standing_rungs_and_never_prove_them_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every board test is handed the rungs test_lab_judge.py proves; none is proved again here."""
    proved: list[str] = []

    def stands(rung: judge.Rung) -> bool:
        proved.append(rung.name)
        return True

    monkeypatch.setattr(jb, "_stands", stands)
    getattr(jb._up, "cache_clear", lambda: None)()
    given = jb._up()
    assert proved == [], f"the board test proved {proved} again instead of being given them"
    assert [r.name for r in given] == [r.name for r in jb.BOARD_RUNGS]


def _file(day: date) -> dict[str, jb.Filed]:
    return {
        "trend blend": jb.Filed(
            "trend blend", day, (("lag", 21.0),), (("costs", (("floor", 0.0),)),)
        )
    }


def test_a_strategys_file_dated_after_its_first_run_is_refused() -> None:
    """Dated before the run: accepted. On or after it, or missing: refused with the name."""
    first = {"trend blend": RAN}
    early = _file(date(2026, 12, 13))
    assert jb.accept(early, first) == early
    for late in (RAN, date(2026, 12, 15)):
        with pytest.raises(jb.Refused, match="trend blend: file dated"):
            jb.accept(_file(late), first)
    with pytest.raises(jb.Refused, match="trend blend: no settings"):
        jb.accept({}, first)


def _only(line: int) -> Callable[[NDArray[np.int64]], NDArray[np.int64]]:
    return lambda c: np.where(np.arange(c.shape[1]) == line, 9000, 0) * np.ones(c.shape, int)


FOUR = {
    "strong": _only(2),
    "chance": _only(1),
    "died": _only(3),
    "cash": _only(9),
    "idle": _only(-1),
}
RUN = date(2026, 12, 14)
FROM = history_bars.SEALED_TO - timedelta(3699)  #: ten years, to the last day a history is due
DAYS = [d for d in (FROM + timedelta(n) for n in range(3700)) if d.weekday() < 5]
STAGGER = 3  #: the funds start on different days, the last latest


@dataclass
class Built:
    """The one board, built once for the file: the prices, the door's asks and the rows."""

    lines: tuple[Line, ...]
    prices: dict[str, NDArray[Any]]
    asked: list[str]
    rows: dict[str, str]
    holding: str
    reads: int = 0

    def door(self, line: Line) -> list[Bar]:
        """The funds' bars from each fund's own first day, dividends in only."""
        symbol = line.symbol
        if not symbol.endswith(TAG):
            raise AssertionError(f"{symbol}: read as traded, never with dividends")
        self.asked.append(symbol)
        i = STAGGER * [ln.symbol for ln in self.lines].index(symbol.removesuffix(TAG))
        p = self.prices[symbol.removesuffix(TAG)]
        return [
            Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0) for d, x in list(zip(DAYS, p, strict=False))[i:]
        ]

    def closes(self) -> NDArray[Any]:
        """The funds' closes in cents from the last fund's first day, as the board reads them."""
        s = STAGGER * (len(self.lines) - 1)
        return np.array(
            [
                [round(float(b.close) * 100) for b in self.door(ln) if b.day >= DAYS[s]]
                for ln in map(lambda x: replace(x, symbol=x.symbol + TAG), self.lines)
            ]
        ).T


@pytest.fixture(scope="module")
def built() -> Iterator[Built]:
    """One market of ten funds, built once: VTI a smooth rise, one strong fund, a chance one, one
    whose edge died five years ago, the cash fund rising slowly, the rest flat noise."""
    mp = pytest.MonkeyPatch()
    mp.setattr(judge_strategies, "THE_FOUR", FOUR)
    mp.setattr(jb, "THE_FOUR", FOUR)
    mp.setattr(judge_final, "SAME", -math.inf)  #: the door's holding test has its own (O734)
    lines = jb.funds()
    rng = np.random.default_rng(7)
    cut = sum(d < DAYS[-1] - timedelta(5 * 365) for d in DAYS)
    drift = [0.0] * 10
    drift[2], drift[9] = 0.0016, 0.0001  # fund 2 clearly beats the market, fund 0
    sd = [0.01] * 9 + [0.001]
    sd[0] = 0.0
    prices = {}
    for i, ln in enumerate(lines):
        mu = np.full(len(DAYS), drift[i])
        if i == 3:
            mu[:cut], mu[cut:] = 0.0012, -0.0015
        if i == 0:
            mu[:] = 0.0004
        prices[ln.symbol] = 100 * np.exp(np.cumsum(rng.normal(mu, sd[i])))
    board = Built(lines, prices, [], {}, "")
    try:
        got = jb.command(board.door, RUN)
    finally:
        mp.undo()
    board.rows = dict(zip(FOUR, got, strict=False))
    board.holding = got[5]
    board.reads = len(board.asked)
    yield board


def test_one_strategy_judged_alone_reads_no_other_and_gives_the_answer_it_gives_in_the_list(
    built: Built, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One strategy asked by name gets the very row it has in the whole list, then the holding row,
    and no other strategy's holdings are ever read; a name the list lacks is refused by name."""
    monkeypatch.setattr(judge_strategies, "THE_FOUR", FOUR)
    monkeypatch.setattr(jb, "THE_FOUR", FOUR)
    monkeypatch.setattr(judge_final, "SAME", -math.inf)  #: as the built rows were
    asked: list[str] = []
    real = judge_strategies.held

    def spied(name: str, closes: NDArray[np.int64], *rest: Any) -> Any:
        asked.append(name)
        return real(name, closes, *rest)

    monkeypatch.setattr(judge_strategies, "held", spied)
    got = jb.command(built.door, RUN, only="strong")
    assert got == (built.rows["strong"], built.holding)
    assert set(asked) == {"strong"}
    with pytest.raises(jb.Refused, match="no-such"):
        jb.command(built.door, RUN, only="no-such")


def test_the_board_built_once_for_the_file_answers_each_rung_as_it_did_built_per_test(
    built: Built,
) -> None:
    """One build serves every test below: ten funds each read once through the one door, every
    strategy has its row dated, and the holding row stands last."""
    assert built.reads == 10 and len(built.rows) == 5 and built.holding.startswith("holding")
    assert "strong: span yes (lacked 0.0); costs yes (floor 0.0)" in built.rows["strong"]


def test_the_board_judges_each_strategy_on_prices_read_through_the_one_door_and_dates_its_row(
    built: Built,
) -> None:
    """Each row is that strategy's own, every standing rung's answer, its day."""
    assert built.reads == 10
    assert all(row.endswith(f"judged {RUN}") for row in built.rows.values())
    assert built.rows["idle"].startswith("idle: span yes (lacked 0.0); costs no (floor 0.0)")


def test_a_new_rung_adds_its_column_without_judging_the_older_ones_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A second rung joins a judged board: only it is asked; the first keeps answer and day."""
    from lab import judge

    both = {"all in": 1, "idle": 2}
    old, new = date(2026, 12, 13), date(2026, 12, 14)
    second = judge.Rung("second", (("k", 1.0),), judge_rung_costs.COSTS.judge)
    asked: list[tuple[str, str]] = []

    def ask(strategy: str, rung: judge.Rung) -> bool:
        asked.append((strategy, rung.name))
        return strategy == "all in"

    board = jb
    monkeypatch.setattr(board, "THE_FOUR", both)
    first = board.extend({}, (judge_rung_costs.COSTS,), ask, old)
    assert asked == [("all in", "costs"), ("idle", "costs")]
    asked.clear()
    got = board.extend(first, (judge_rung_costs.COSTS, second), ask, new)
    assert asked == [("all in", "second"), ("idle", "second")]
    assert got["all in"]["costs"] == board.Cell(True, old)
    assert got["idle"]["costs"] == board.Cell(False, old)
    assert got["idle"]["second"] == board.Cell(False, new)


def test_the_command_prints_the_four_strategies_scores_from_settings_filed_before_the_run_and_names_a_missing_fund(  # noqa: E501 - the card names this check
    built: Built, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ten funds starting on different days: a row per strategy from the last first day, figures
    equal to the costs read by itself; a missing fund, a holed session, a run on the file's day:
    refused."""
    monkeypatch.setattr(judge_strategies, "THE_FOUR", FOUR)
    lines = built.lines
    closes = built.closes()
    for name, line in built.rows.items():
        read = judge_costs.read(
            closes, judge_strategies.held(name, closes), judge.CAPITAL, judge_book.Costs()
        )
        assert line.startswith(f"{name}: ") and line.endswith(f"judged {RUN}")
        assert jb._figures(read, len(closes)) in line
        assert f"costs {'yes' if read.doubled > 0 else 'no'} (floor" in line

    def refusing(ln: Line) -> list[Bar]:
        if ln.symbol == lines[3].symbol + TAG:
            raise ValueError("no such line")
        return built.door(ln)

    with pytest.raises(jb.Refused, match=f"not held: {lines[3].symbol}"):
        jb.command(refusing, RUN)
    with pytest.raises(jb.Refused, match=f"{lines[5].symbol}{TAG}: lacks 1 sessions"):
        jb.command(
            lambda ln: built.door(ln)[:60] + built.door(ln)[61:]
            if ln.symbol == lines[5].symbol + TAG
            else built.door(ln),
            RUN,
        )
    with pytest.raises(jb.Refused, match="file dated 2026-12-13"):
        jb.command(built.door, jb.FILED)


def test_a_setting_or_mark_changed_after_its_file_is_refused_by_name_and_growth_is_shown_compounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file is plain figures: a look-back or a mark changed since is refused by name with no
    row; the settings on main pass; capital doubling in two years reads 41.42% a year."""
    from lab import judge, judge_costs, judge_strategies

    jb.agree(jb.filed(), jb.live())
    with monkeypatch.context() as m:
        m.setattr(judge_strategies, "BLEND", (22, 63, 252))
        with pytest.raises(jb.Refused, match="trend blend: setting blend 21 is None, filed 21.0"):
            jb.command(lambda _: [], date(2026, 12, 14))
    with monkeypatch.context() as m:
        m.setattr(
            judge,
            "WRITTEN",
            tuple(
                r._replace(marks=(("floor", 1.0),)) if r.name == "costs" else r
                for r in judge.WRITTEN
            ),
        )
        with pytest.raises(jb.Refused, match="costs mark floor is 1.0, filed 0.0"):
            jb.command(lambda _: [], date(2026, 12, 14))
    with monkeypatch.context() as m:
        m.setattr(judge_strategies, "RANK", (63, 63, 126, 252))
        with pytest.raises(jb.Refused, match="setting rank 63 is 63.0, filed 63.0"):
            jb.command(lambda _: [], date(2026, 12, 14))
    with monkeypatch.context() as m:
        extra = judge.Rung("extra", (), judge_rung_costs.COSTS.judge)
        m.setattr(judge, "WRITTEN", (*judge.WRITTEN, extra))
        with pytest.raises(jb.Refused, match="rung extra is 0.0, filed None"):
            jb.command(lambda _: [], date(2026, 12, 14))
    days = 2 * 252
    read = judge_costs.Read(judge.CAPITAL / days, 0.0, 0.0)  # doubles the capital in two years
    assert jb.compounded(read, days) == pytest.approx(2**0.5 - 1)
    assert "compounded 41.42%" in jb._figures(read, days)


def test_the_command_scores_dividends_in_refuses_a_fund_without_them_and_prints_holding_us_shares(  # noqa: E501 - the card names this check
    built: Built,
) -> None:
    """A fund read as traded is refused by the door; one held only as traded is refused by name;
    holding US shares, a smooth rise of 0.04% a session, is worked by hand."""
    gain, fall = (
        float(x.split("%")[0]) / 100 for x in built.holding.split("compounded ")[1].split("fall ")
    )
    assert gain == pytest.approx(math.exp(0.0004 * 252) - 1, abs=0.01) and 0 <= fall < 0.005
    with pytest.raises(jb.Refused, match=f"not held: EFA{TAG}"):
        jb.command(lambda ln: [] if ln.symbol == "EFA" + TAG else built.door(ln), RUN)


def test_the_command_asks_the_luck_rung_of_each_strategys_own_book_with_cash_taken_off(
    built: Built, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the command, ten years: a strong strategy passes luck, a chance one fails, one that
    holds only the rising cash fund fails (its gain taken off; left in it would pass), one that
    never trades is nothing to judge."""
    monkeypatch.setattr(judge_strategies, "THE_FOUR", FOUR)
    got = built.rows
    assert "luck yes (mark 3.16)" in got["strong"] and "luck figure" in got["strong"]
    assert "luck no (mark 3.16)" in got["chance"] and "luck no (mark 3.16)" in got["cash"]
    assert "luck: nothing to judge (0 trades held" in got["idle"]
    closes = built.closes()
    own = judge_strategies.held("cash", closes)
    raw = judge_book.run(closes, own, judge.CAPITAL, judge_book.Costs())
    assert judge_rung_luck.stands(raw, 2, {"mark": 3.16}) and "luck no" in got["cash"]


def test_a_raised_count_of_tries_raises_the_luck_mark_the_command_judges_at(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Through the command: a strategy whose luck figure passes the 3.16 of one try fails once
    many rules were tried, and its row prints the raised mark. The market's mark, every other rung
    and the final answer are the same words as with none tried (O860)."""
    from datetime import timedelta
    from decimal import Decimal

    import numpy as np

    from desk.lines import TAG
    from desk.store import Bar
    from lab import judge, judge_strategies, judge_tries

    strong = lambda c: np.where(np.arange(c.shape[1]) == 0, 9000, 0) * np.ones(c.shape, int)  # noqa: E731
    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"strong": strong})
    monkeypatch.setattr(jb, "THE_FOUR", {"strong": strong})
    monkeypatch.setattr(
        judge, "standing", lambda rungs, _table: rungs
    )  #: the rungs' own faults are other tests
    lines = jb.funds()
    days = [d for d in (date(2010, 1, 1) + timedelta(n) for n in range(1300)) if d.weekday() < 5]
    rng = np.random.default_rng(7)
    prices = {
        ln.symbol: 100 * np.exp(np.cumsum(rng.normal(0.0025 if i == 0 else 0.0, 0.01, len(days))))
        for i, ln in enumerate(lines)
    }

    def door(line: object) -> list[Bar]:
        p = prices[line.symbol.removesuffix(TAG)]  # type: ignore[attr-defined]
        return [Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0) for d, x in zip(days, p, strict=True)]

    many = [judge_tries.Try("rule", (("n", float(n)),)) for n in range(100_000)]
    raised = jb.command(door, RAN, tries=many)[0]
    mark = judge_tries.mark(
        judge_tries.count(jb._tried_with(None, many))
    )  #: the four month-end too
    figure = float(raised.split("luck figure ")[1].split(" ")[0])
    assert 3.16 <= figure < mark  #: it would pass at one try
    assert (
        f"luck no (mark {mark})" in raised and f"luck figure {figure:.2f} (mark {mark})" in raised
    )
    alone = jb.command(door, RAN)[0]
    assert "(mark 3.16)" in alone and "(left 3.0)" in alone and "(left 3.0)" in raised
    assert raised.partition(jb.FINAL)[2] == alone.partition(jb.FINAL)[2] != ""


def test_the_command_fails_the_years_of_a_strategy_whose_edge_died_five_years_ago(
    built: Built,
) -> None:
    """Through the command, on the funds' own session dates: a strategy whose gain turned to a
    steady loss five years ago fails its years, one whose gain lasts passes them."""
    assert "years yes (floor" in built.rows["strong"] and "years no (floor" in built.rows["died"]


def test_the_board_asks_each_strategys_own_holdings_whether_they_keep_the_account_inside_its_fall_limit(  # noqa: E501 - the card names this check
    built: Built,
) -> None:
    """The survival rung stands on the board: the strong strategy keeps the account inside the
    fall limit at a size and is told yes, the chance and idle ones are told no, and the rung is
    no longer counted among those still to come."""
    assert "survival yes (limit 0.15)" in built.rows["strong"]
    assert "survival no (limit 0.15)" in built.rows["chance"]
    assert "survival no (limit 0.15)" in built.rows["idle"]
    assert "stress yes (most 0.65)" in built.rows["strong"]
    assert "alive yes (sessions 252.0)" in built.rows["strong"]
    assert "command yes (refused 0.0)" in built.rows["strong"]
    assert "(mark 3.16) [walk: of one setting nothing was chosen, no proof]" in built.rows["strong"]
    assert "0 rungs still to come" in built.rows["strong"]


def test_a_rule_whose_setting_the_walk_chose_is_not_said_to_have_chosen_nothing() -> None:
    up = tuple(r for r in jb.BOARD_RUNGS if r.name == "walk")
    closes = np.full((3, 2), 100, dtype=np.int64)
    asked, label = np.zeros_like(closes), "of one setting nothing was chosen"
    near = {"r[a]": ("r[b]",), "r[b]": ("r[a]",)}
    try:
        for name, chose in (("r", True), ("r[a]", False)):
            again = judge_strategies.Again(lambda k: asked[:k], near, lambda _: asked)
            judge_strategies.register(name, closes, asked, again=again)
            said = jb._cells(name, up, {"walk": jb.Cell(True, RUN)})
            assert "walk yes (" in said and (label in said) is not chose, said
    finally:
        judge_strategies.REGISTERED.clear()


def test_each_strategys_board_row_ends_with_its_final_answer_or_names_the_rungs_still_to_come(
    built: Built, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Each row ends, before its day, with the final judge's one answer: refused at once with each
    refusing rung named (costs among them where costs refuse), never passed or put on trial while a
    rung is still to come, a 'not yet' naming only the rungs it was not asked; each answer kept
    once by the final judge's one writer, a 'not yet' never."""
    for row in built.rows.values():
        assert row.count(jb.FINAL) == 1 and "no verdict yet" not in row, row
        last = row.removesuffix(f"; judged {RUN}").rpartition(jb.FINAL)[2]
        assert last.startswith("refused by " if "costs no" in row else (jb.TRIAL, "refused by "))
    assert f"{jb.FINAL}refused by costs, " in built.rows["idle"]
    paper = f"{jb.FINAL}{jb.TRIAL} (short of the mark: market"  #: held, crashes untested
    assert paper in built.rows["strong"]
    untold = judge_board_crash.said(tuple(DAYS[-len(built.closes()) :]))
    assert untold and untold in built.rows["strong"], "an untested crash is named, never silent"
    monkeypatch.setattr(judge_strategies, "THE_FOUR", FOUR)
    closes, up = built.closes(), jb.BOARD_RUNGS
    later = {**judge.OWNER, "later-world": "later"}  #: every rung stands: one planted to come
    monkeypatch.setattr(judge, "OWNER", later)
    to_come = sorted((set(judge.OWNER.values()) | {r.name for r in judge.WRITTEN}) - {"crash"})
    to_come = [n for n in to_come if n not in {r.name for r in up}]
    assert to_come, "the test needs a rung still to come"
    every = {r.name: jb.Cell(True, RUN) for r in up}
    monkeypatch.setattr(judge_final, "SAME", -math.inf)  #: holding is not asked here (O734)
    waits = jb.answered("strong", up, every, closes, tuple(DAYS[-len(closes) :]))
    assert waits.final is None and list(waits.to_come) == to_come
    assert waits.words() == f"{jb.FINAL}{jb.NONE_YET}{', '.join(to_come)}"
    high = tuple(r._replace(marks=(("mark", 8.0),)) if r.name == "luck" else r for r in up)
    shy = every | {"luck": jb.Cell(False, RUN)}  #: its figure 5.99 from 2 to the mark 8
    assert (
        jb.answered("strong", high, shy, closes, tuple(DAYS[-len(closes) :])).final is None
    ), "no trial while rungs come"
    assert (
        jb.answered("strong", up, shy, closes, tuple(DAYS[-len(closes) :])).words()
        == f"{jb.FINAL}refused by luck"
    )
    monkeypatch.setattr(judge, "OWNER", {w: n for w, n in judge.OWNER.items() if n not in to_come})
    monkeypatch.setattr(judge, "WRITTEN", tuple(r for r in judge.WRITTEN if r.name not in to_come))
    whole = jb.answered("strong", up, every, closes, tuple(DAYS[-len(closes) :]))
    assert whole.final is not None and whole.words() == jb.FINAL + jb.PASSED
    assert whole.final.size == whole.said["survival"].size and whole.to_come == ()
    trial = jb.answered("strong", high, shy, closes, tuple(DAYS[-len(closes) :])).words()
    assert trial == f"{jb.FINAL}{jb.PASSED}"  #: luck is a label (O742)
    monkeypatch.undo()
    monkeypatch.setattr(judge_strategies, "THE_FOUR", FOUR)
    monkeypatch.setattr(jb, "THE_FOUR", FOUR)
    for _ in range(2):
        jb.command(built.door, RUN, only="idle", keep=tmp_path)
    kept = (tmp_path / judge_final.VERDICTS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(k)["verdict"] for k in kept] == ["refused"]
    assert (
        json.loads(kept[0])["strategy"] == "idle"
        and json.loads(kept[0])["rungs"]["costs"] == "fail"
    )
    read: list[Path | None] = []

    def standing(at: Path | None) -> judge_counted.Standing:
        read.append(at)
        return judge_counted.Standing("c" * 64)

    monkeypatch.setattr(judge_counted, "standing", standing)
    month = jb.command(built.door, RUN, only="idle at month ends", keep=tmp_path)
    assert read == [tmp_path], "the ladder's proof is read under the data folder all the same"
    assert month[-1] == f"idle at month ends: {jb.KEPT_APART}"
    now = (tmp_path / judge_final.VERDICTS).read_text(encoding="utf-8").splitlines()
    assert now[:-1] == kept and json.loads(now[-1])["strategy"] == "idle at month ends"


def test_every_name_the_board_can_be_asked_leaves_its_own_row_in_the_verdicts_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-480's step 4: 93 judged leaves 93 rows, the four's month-end forms among them, in both
    files of kept answers."""
    names = jb.askable()
    got = judge_final.Final(judge_final.Verdict.REFUSED, ("costs",), None)
    said = {"costs": judge_final.Said(False)}
    monkeypatch.setattr(jb, "answered", lambda *_: jb.Answered(got, said, ()))
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    monkeypatch.setattr(judge_results, "figures", lambda *_: {"costs": [False, 0.0, 0.0]})
    monkeypatch.setattr(judge_results, "told", lambda *_: {"gain": 0.0})
    monkeypatch.setattr("lab.cell.code_version", lambda **_: "a" * 40)
    closes = np.full((2, judge_strategies.KINDS), 100, dtype=np.int64)
    for name in names:
        jb._told((), {name: {}}, closes, tuple(DAYS[:2]), tmp_path, RUN)
    for kept in (judge_final.VERDICTS, judge_results.RESULTS):
        rows = (tmp_path / kept).read_text(encoding="utf-8").splitlines()
        assert [json.loads(row)["strategy"] for row in rows] == list(names)
    assert len(names) >= 93 and sum(n.endswith(" at month ends") for n in names) == 4


def test_the_board_can_be_asked_each_of_the_four_at_its_authors_month_ends_beside_its_daily_form(
    built: Built,
) -> None:
    assert built.rows
    four = tuple(judge_strategies.THE_FOUR)
    asked = jb.askable()
    assert asked[: 2 * len(four)] == (*four, *(f"{name} at month ends" for name in four))


def test_a_month_end_form_is_costed_lucked_and_crashed_on_its_own_month_end_holdings(
    built: Built, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a strategy that changes its mind every day, the month-end name's cost figures and luck
    figure differ from the daily name's, and its crash rung is handed the month-end holdings."""
    flip = lambda c: np.where(np.arange(len(c))[:, None] % 2, _only(1)(c), _only(2)(c))  # noqa: E731
    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"trend blend": flip})
    monkeypatch.setattr(jb, "THE_FOUR", {"trend blend": flip})
    closes = built.closes()
    days = tuple(DAYS[-len(closes) :])
    month = "trend blend at month ends"
    assert jb._costed("trend blend", closes, days) != jb._costed(month, closes, days)
    assert jb._luck_figure("trend blend", closes, days, 3.2) != jb._luck_figure(
        month, closes, days, 3.2
    )
    seen: list[NDArray[np.int64]] = []

    book = Holdings.book

    def record(self: Holdings, *how: Any) -> Any:
        seen.append(self.held())
        return book(self, *how)

    monkeypatch.setattr(Holdings, "book", record)
    jb._asked(month, next(r for r in jb.BOARD_RUNGS if r.name == "crash"), closes, days)
    held = judge_strategies.held("trend blend", closes, np.array(days, dtype="datetime64[D]"))
    assert np.array_equal(seen[0], held)
    assert not np.array_equal(seen[0], judge_strategies.held("trend blend", closes))
    month_ends = {f"{n} at month ends" for n in judge_strategies.THE_FOUR}
    for asked in (month, "trend blend", None):  #: each form and the whole board count both
        assert {t.rule for t in jb._tried_with(asked, ())} == month_ends, asked
    told: Callable[[tuple[str, ...]], tuple[str, ...]] = lambda rows: (*rows, "told")  # noqa: E731
    assert jb.beside_traded(month, ("row",), told) == ("row", f"{month}: {jb.NOT_TRADED}")
    assert jb.beside_traded("trend blend", ("row",), told) == ("row", "told")


def test_a_month_end_form_is_walked_forward_on_its_own_month_end_holdings(
    built: Built, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The walk rung reads a month-end name on its month-end holdings, which a later close never
    changes in an earlier row, and its daily form on its own."""
    closes = built.closes()
    days = tuple(DAYS[-len(closes) :])
    monkeypatch.setattr(judge_rung_walk, "OWN_YEARS", 1)
    monkeypatch.setattr(judge_rung_walk, "YEAR", len(closes) // 4)
    month = Holdings("trend blend at month ends", closes, days)
    figure, *_ = judge_rung_walk.read(month, {"mark": 3.16})
    year = len(closes) // 4
    assert figure == judge_luck.stand(month.own_book()[0].returns[year : 4 * year])
    assert figure != judge_rung_walk.read(month._replace(name="trend blend"), {"mark": 3.16})[0]
    n, dates = len(closes) // 2, np.array(days, dtype="datetime64[D]")
    got = Holdings(month.name, closes[:n], days[:n]).held()
    assert np.array_equal(got, judge_strategies.held("trend blend", closes, dates)[:n])
    assert not np.array_equal(got, judge_strategies.held("trend blend", closes[:n]))


def test_the_board_joins_a_rows_find_under_the_count_of_tries_its_own_record_holds(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """His 28 Dec (O860), over RB-923: one planted answer, luck short at 2.5. A row whose record
    lists no other setting passes, and so does the same row with 2 or 999 more tries on record,
    its own earlier runs among them; a record that is no count is still refused by name. (Its name
    is a ticked box's, kept.)"""
    folder, prices = map(request.getfixturevalue, ("cards", "store"))
    planted = {r.name: judge_final.Said(True) for r in jb.BOARD_RUNGS} | {
        "costs": judge_final.Said(True, 0.06, 0.05),
        "luck": judge_final.Said(False, 2.5, 3.16),
        "survival": judge_final.Said(True, size=0.25),
    }
    monkeypatch.setattr(jb, "_asked", lambda _name, rung, *_, **__: planted[rung.name].passed)
    monkeypatch.setattr(jb, "_said", lambda _name, rung, *_: planted[rung.name])
    for tried in (0, 2, 999):
        _write(folder, "g2", "SPY", "next_open", more=f"tried = {tried}")
        assert "; final: passed;" in jb.command(prices, RAN, only="g2")[0], tried
    _write(folder, "g2", "SPY", "next_open", more="tried = -1")
    with pytest.raises(ValueError, match="g2: tried: -1 is no whole number"):
        jb.command(prices, RAN, only="g2")
