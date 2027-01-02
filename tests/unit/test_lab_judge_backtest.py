"""RB-739: one backtest of the library through the judge's own preparation, resumable."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from test_lab_card_board import Store, _write, cards  # noqa: F401 - cards is a fixture
from test_lab_judge_again_next_open import HEAD, PRICE_RULE, Prices, _cards  # noqa: F401 - the same

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_board,
    card_freeze,
    card_rows,
    history_bars,
    judge,
    judge_backtest,
    judge_book,
    judge_costs,
    judge_counted,
    judge_strategies,
    judge_told,
    search_door,
)
from lab import judge_board as jb
from lab.judge_holdings import AT_MONTH_ENDS_TAIL

DAYS = 700
NAMES = ("donchian_channel_breakout", next(iter(judge_strategies.THE_FOUR)), "no_such_rule")
Door = Callable[[Line], Sequence[Bar]]


@pytest.fixture(autouse=True)
def _given(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(jb, "_up", lambda: tuple(r for r in jb.BOARD_RUNGS if r.name == "luck"))
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    yield
    judge_strategies.REGISTERED.clear()


def _planted(seed: int = 2) -> dict[str, list[Bar]]:
    steps = np.random.default_rng(seed).normal(0.0003, 0.01, (DAYS, judge_strategies.KINDS))
    pence = np.round(10_000 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    days = [date(2020, 1, 1) + timedelta(n) for n in range(DAYS)]
    return {
        line.symbol + TAG: [
            Bar(d, *(Decimal(int(c)) / 100,) * 4, 0) for d, c in zip(days, pence[:, i], strict=True)
        ]
        for i, line in enumerate(jb.funds())
    }


def _opener(held: dict[str, list[Bar]]) -> Callable[[], Door]:
    return lambda: lambda line: held[line.symbol]


def _counted(monkeypatch: pytest.MonkeyPatch, stop_after: int = 99) -> list[str]:
    """The names backtested from here on; the run is stopped on the one after `stop_after`."""
    ran: list[str] = []
    one = getattr(judge_backtest.one, "real", judge_backtest.one)

    def counted(name: str, door: Any) -> dict[str, Any]:
        if len(ran) == stop_after:
            raise KeyboardInterrupt
        ran.append(name)
        return one(name, door)

    counted.real = one  # type: ignore[attr-defined]
    monkeypatch.setattr(judge_backtest, "one", counted)
    return ran


def test_a_stopped_run_resumes_to_the_unbroken_runs_results_and_redoes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opener = _opener(_planted())
    whole = judge_backtest.run(NAMES, opener, tmp_path / "whole")
    first = _counted(monkeypatch, stop_after=1)
    with pytest.raises(KeyboardInterrupt):
        judge_backtest.run(NAMES, opener, tmp_path / "cut")
    assert first == [NAMES[0]]
    then = _counted(monkeypatch)
    assert judge_backtest.run(NAMES, opener, tmp_path / "cut") == whole
    assert then == list(NAMES[1:])
    assert "refused" in whole[NAMES[2]] and len(whole[NAMES[0]]["returns"]) == DAYS


def test_the_engines_trades_and_daily_returns_are_the_judges_own_exactly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = _planted()
    names = (*NAMES[:2], f"{next(iter(judge_strategies.THE_FOUR))}{AT_MONTH_ENDS_TAIL}")
    got = judge_backtest.run(names, _opener(held), tmp_path)
    real, seen = judge_costs.read, []

    def spy(*args: Any, **kw: Any) -> Any:
        if "how" in kw:  # the row's own figures; the holding row says none
            seen.append(judge_book.run(args[0], args[1], args[2], args[3], how=kw["how"]))
        return real(*args, **kw)

    monkeypatch.setattr(judge_costs, "read", spy)
    for name in names:
        seen.clear()
        jb.command(_opener(held)(), date.today(), only=name)
        book = seen[0]  #: the judge's costed account of this row
        assert got[name]["returns"] == book.returns.tolist()
        assert got[name]["equity"] == list(book.equity)
        was = np.vstack([np.zeros((1, len(book.held[0])), np.int64), np.array(book.held)])
        moved = np.diff(was, axis=0)
        want = [[int(d), int(n), int(moved[d, n])] for d, n in zip(*moved.nonzero(), strict=True)]
        assert got[name]["trades"] == want and want
    assert got[NAMES[0]]["capital"] == judge.CAPITAL


def test_changed_prices_or_code_make_kept_results_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = judge_backtest.run(NAMES[:2], _opener(_planted()), tmp_path)
    ran = _counted(monkeypatch)
    assert judge_backtest.run(NAMES[:2], _opener(_planted()), tmp_path) == before and not ran
    after = judge_backtest.run(NAMES[:2], _opener(_planted(3)), tmp_path)
    assert ran == list(NAMES[:2]) and after[NAMES[0]] != before[NAMES[0]]
    monkeypatch.setattr(judge_backtest, "code_mark", lambda: "other code")
    ran.clear()
    assert judge_backtest.run(NAMES[:2], _opener(_planted(3)), tmp_path) == after
    assert ran == list(NAMES[:2])
    with pytest.raises(ValueError, match="at most 4"):
        judge_backtest.run(NAMES, _opener(_planted()), tmp_path, workers=5)


def test_the_library_is_every_name_the_board_can_be_asked_and_every_card_each_once() -> None:
    every = judge_backtest.library()
    assert len(every) == len(set(every))
    assert set(jb.askable()) | card_board.names() | set(search_door.names()) == set(every)


def test_the_board_hands_take_what_its_rungs_would_judge_and_judges_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    got: list[tuple[Any, ...]] = []

    def spy(*args: Any, **_: Any) -> tuple[str, ...]:
        got.append(args[:3])
        return ()

    door, today = _opener(_planted())(), date.today()
    assert jb.command(door, today, only=NAMES[0], take=spy) == ()
    with monkeypatch.context() as patched:  #: what the board's own rows are asked on
        patched.setattr(jb, "_rows", spy)
        jb.command(door, today, only=NAMES[0])
    (names, closes, days), own = got
    assert names == own[0] == (NAMES[0],) and days == own[2] and len(days) == DAYS
    assert np.array_equal(closes, own[1])

    card = sorted(card_board.names())[0]

    def register(name: str) -> None:
        judge_strategies.register(name, closes, np.zeros_like(closes))

    fed = SimpleNamespace(closes=closes, days=days, said="", register=register)
    monkeypatch.setattr(card_board, "gate", lambda _: "")
    monkeypatch.setattr(jb.RUNG_FILES["command"], "read_by", lambda *_: {})  #: a made-up fed
    monkeypatch.setattr(card_board, "read", lambda *_: fed)
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    monkeypatch.setattr(judge_told, "card_volumes", lambda *_: None)
    assert jb.command(door, today, only=card, take=spy) == ()
    assert got[-1] == ((card,), fed.closes, fed.days)


@pytest.mark.usefixtures("cards")
@pytest.mark.parametrize("name", ["g2", "g4"])
def test_a_cards_own_fill_and_fixed_sum_are_booked_as_the_judge_books_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """g2 trades at the next open; g4 does so in the same sum each trade; volumes are not zero."""
    _write(tmp_path, "g4", "SPY", "next_open", more='sum = "fixed"')
    store = Store()
    assert all(bar.volume for bar in store.held["SPY" + TAG])
    got = judge_backtest.run([name], lambda: store, tmp_path / "out")[name]
    real, seen = judge_costs.read, []

    def spy(*args: Any, **kw: Any) -> Any:
        if "how" in kw:
            book = judge_book.run(args[0], args[1], args[2], args[3], how=kw["how"])
            seen.append((book, kw["how"], args[:4]))
        return real(*args, **kw)

    monkeypatch.setattr(judge_costs, "read", spy)
    jb.command(store, date.today(), only=name)
    book, how, asked = seen[0]
    assert how.fills is not None and how.fixed == (name == "g4")
    assert judge_book.run(*asked).equity != book.equity, "its own fill must tell in the figures"
    assert got["equity"] == list(book.equity) and got["returns"] == book.returns.tolist()
    moved = np.diff(np.array(book.held), axis=0, prepend=0)
    want = [[int(d), int(n), int(moved[d, n])] for d, n in zip(*moved.nonzero(), strict=True)]
    assert got["trades"] == want and want
    ran = _counted(monkeypatch)  #: one volume, never priced, still makes the kept result stale
    judge_backtest.run([name], lambda: store, tmp_path / "out")
    assert not ran, "unchanged, the card's kept result is handed back"
    bars = store.held["SPY" + TAG]
    bars[-1] = replace(bars[-1], volume=bars[-1].volume + 1)
    judge_backtest.run([name], lambda: store, tmp_path / "out")
    assert ran == [name]


@pytest.mark.usefixtures("cards")
def test_a_refusal_is_never_kept(tmp_path: Path) -> None:
    """A card refused before it is frozen is backtested once it is: its row and freeze state are
    neither code nor bars in this made-up folder."""
    store, out = Store(), tmp_path / "out"
    row = (tmp_path / "g2.toml").read_text("utf-8")
    (tmp_path / "g9.toml").write_text(row, "utf-8")  #: written, not yet frozen
    first = judge_backtest.run(["g9"], lambda: store, out)["g9"]
    assert "NOT CONFIRMED" in first["refused"] or "NOT FROZEN" in first["refused"]
    assert not list(out.iterdir()), "a refusal is kept nowhere"
    _write(tmp_path, "g9", fund="SPY", fill="next_open")
    assert judge_backtest.run(["g9"], lambda: store, out)["g9"]["trades"]


class Falling(Prices):
    """Prices whose falls carry on, so a low is better bought a day late than at its own close."""

    def __init__(self) -> None:
        super().__init__()
        days, step, line = [bar.day for bar in self.held["SPY"]], 0.0, 0.0
        bars = []
        for day, shock in zip(
            days, np.random.default_rng(1).normal(0, 0.006, len(days)), strict=True
        ):
            step = 0.6 * step + shock
            line += step
            close = Decimal(str(round(100 * float(np.exp(line)), 2)))
            bars.append(Bar(day, close, close, close, close, 1000))
        self.held["SPY"] = self.held["SPY" + TAG] = bars


@pytest.mark.usefixtures("_cards")
def test_a_card_deciding_from_a_close_is_booked_at_both_fills_and_no_rung_is_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-1331: the run of 2 January put 13 cards through the whole ladder to choose their fill,
    while the operator's hold on the ladder stood. g1 decides from a close, g2 is the same rule at
    its own close alone and g4 the same at the next open, so g1's account is the worse of theirs."""
    late = (HEAD.format(name="g4") + PRICE_RULE).replace("same_close", "next_open")
    (card_rows.CARDS / "g4.toml").write_text(late, encoding="utf-8")
    frozen = card_freeze.FROZEN_ROWS.read_text(encoding="utf-8") + 'g4 = "abc"\n'
    mark = f'[rows]\ng4 = "{card_freeze.mark("g4")}"\n'
    card_freeze.FROZEN_ROWS.write_text(frozen.replace("[rows]\n", mark), encoding="utf-8")

    def asked(*_: Any, **__: Any) -> Any:
        raise AssertionError("a rung, a count or a luck figure was asked")

    for road in ("asked_whole", "extend", "_asked", "answered", "_rows"):
        monkeypatch.setattr(jb, road, asked)
    monkeypatch.setattr(judge_counted, "standing", asked)
    for prices, worse, better in ((Prices(), "g4", "g2"), (Falling(), "g2", "g4")):
        got = judge_backtest.run(["g1", "g2", "g4"], partial(_same, prices), tmp_path / worse)
        assert not [one for one in got.values() if "equity" not in one], got
        assert got[worse]["equity"][-1] < got[better]["equity"][-1]
        assert got["g1"] == got[worse]


def _same(door: Door) -> Door:
    return door


@pytest.mark.usefixtures("cards")
def test_each_refusal_says_its_reason_and_the_last_line_counts_them_by_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-1331: 171 of 299 were refused and the output never said why. Here one card's fund has no
    price held and two cards no second reader has read, beside one that runs."""
    store = Store()
    del store.held["GLD" + TAG]
    for name in ("g7", "g8"):
        (tmp_path / f"{name}.toml").write_text((tmp_path / "g2.toml").read_text("utf-8"), "utf-8")
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(history_bars, "reader", lambda *_, **__: store)
    judge_backtest.main([str(tmp_path / "out"), "g2", "g3", "g7", "g8", "--workers", "1"])
    _, ran, lacks, *unread, last = capsys.readouterr().out.splitlines()
    assert "g2: " in ran and "refused" not in ran
    missing = "WAITS DATA, GLD with its dividends in is not held"
    unconfirmed = "NOT CONFIRMED, no second reader has found its card faithful"
    assert "g3: " in lacks and f"refused: {missing}" in lacks
    assert len(unread) == 2 and all(line.endswith(f"refused: {unconfirmed}") for line in unread)
    assert last.startswith("4 names: 1 backtested, 3 refused, 0 failed, ")
    assert f"; refused 2: {unconfirmed}; refused 1: {missing}" in last


@pytest.mark.usefixtures("cards")
def test_a_kept_cards_result_is_run_again_when_its_row_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, out = Store(), tmp_path / "out"
    kept = judge_backtest.run(["g2"], lambda: store, out)["g2"]
    ran = _counted(monkeypatch)
    assert judge_backtest.run(["g2"], lambda: store, out)["g2"] == kept and not ran
    _write(tmp_path, "g2", fund="SPY", fill="next_close")  #: the same bars, another fill
    changed = judge_backtest.run(["g2"], lambda: store, out)["g2"]
    assert ran == ["g2"] and changed["equity"] != kept["equity"]


def test_a_change_to_a_module_no_judging_loads_keeps_every_account(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-904 step 2: the code mark moves for code the judging reads, never for a file it never
    loads (the kill board), so a kept account outlives an unrelated pull request."""
    before = judge_backtest.code_mark()
    real = Path.read_bytes

    def edited(target: str) -> Callable[[Path], bytes]:
        def read(self: Path) -> bytes:
            extra = b"\n# a line added\n" if self.as_posix().endswith(target) else b""
            return real(self) + extra

        return read

    monkeypatch.setattr(Path, "read_bytes", edited("lab/kill_board.py"))
    assert judge_backtest.code_mark() == before, "a file no judging loads moved the code mark"
    monkeypatch.setattr(Path, "read_bytes", edited("lab/judge_book.py"))
    assert judge_backtest.code_mark() != before, "the book every account is priced by did not"


def test_every_module_a_listing_loads_is_in_the_code_mark() -> None:
    """A module the judging loads by name or inside a function is never missing from the mark."""
    import subprocess
    import sys

    root = Path(judge_backtest.__file__).resolve().parent.parent
    assert (root / "lab/kill_board.py").is_file()
    code = "import sys;from lab import judge_backtest as j;j.library();print(*sys.modules)"
    out = subprocess.run(  # noqa: S603 - our own interpreter and code
        [sys.executable, "-c", code], capture_output=True, text=True, cwd=root, timeout=300
    )
    loaded = {n for n in out.stdout.split() if n.split(".")[0] in ("lab", "desk")}
    marked = {
        p.relative_to(root).with_suffix("").as_posix().replace("/", ".")
        for p in judge_backtest._judged(root)
        if p.suffix == ".py"
    }
    marked |= {m.removesuffix(".__init__") for m in marked}
    assert loaded and loaded <= marked, sorted(loaded - marked)


def test_every_program_this_lanes_tests_start_is_given_a_time_limit() -> None:
    """A program a test starts with no limit can hang a whole batch silent (batch 8093, 27 Dec)."""
    import ast

    here = Path(__file__).resolve().parent
    names = ("test_lab_plan_cards.py", "test_lab_proof_alone.py", "test_lab_judge_backtest.py")
    bare: list[str] = []
    for name in names:
        for node in ast.walk(ast.parse((here / name).read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("run", "check_output", "check_call", "call")
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and not any(word.arg == "timeout" for word in node.keywords)
            ):
                bare.append(f"{name}:{node.lineno}")
    assert not bare, f"programs started with no time limit: {', '.join(bare)}"
