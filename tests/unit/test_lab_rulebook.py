"""The lab's rule book: the five, the eponymous rules found by the folder, a planted rule's cell."""

from __future__ import annotations

import importlib
import os
import re
import sys
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import desk
from desk.lines import LINES
from desk.store import Bar
from desk.strategy import STRATEGIES, VARIANTS, Rule, _run
from lab import rulebook, spec, trials, universe, variants
from lab.cell import Cell
from lab.rulebook import CATALOGUE

rulebook.rules()  #: the desk's own rules load before any test here swaps sys.modules

PLANTED = """
from desk.strategy import STRATEGIES

EPONYMOUS = {"planted_rule": STRATEGIES["breakout_20_10"]}
"""


def test_the_book_has_the_five_and_a_planted_files_rules_and_refuses_the_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "eponymous_planted.py").write_text(PLANTED)
    monkeypatch.setattr(desk, "__path__", [*desk.__path__, str(tmp_path)])
    monkeypatch.setattr(sys, "modules", dict(sys.modules))  #: the planted file leaves no trace
    importlib.invalidate_caches()
    book = rulebook.rules(tmp_path)
    assert set(book) == {*STRATEGIES, *VARIANTS, "planted_rule", *rulebook.specs()}
    assert rulebook.rule("planted_rule", tmp_path) is STRATEGIES["breakout_20_10"]
    with pytest.raises(ValueError, match="no strategy is called 'best_ever'"):
        rulebook.rule("best_ever", tmp_path)
    monkeypatch.setattr(rulebook, "DESK", tmp_path)
    line, day = LINES[0], date(2026, 1, 5)
    assert Cell("planted_rule", line, day, day).strategy == "planted_rule"
    with pytest.raises(ValueError, match="no strategy"):
        Cell("best_ever", line, day, day)


def test_a_thousand_rule_lookups_glob_the_eponymous_folder_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-RUNGS-64: the rule files are read once per folder per process, not on every `rule()`
    (EPON's pre-flight globbed 650,000 times); a second folder is read on its own, its clash
    refused."""
    one, two, globbed, real = tmp_path / "one", tmp_path / "two", [0], Path.glob

    def counted(folder: Path, pattern: str) -> Iterator[Path]:
        globbed[0] += 1
        return real(folder, pattern)

    for folder, name in ((one, "planted_once"), (two, next(iter(VARIANTS)))):
        folder.mkdir()
        (folder / f"eponymous_{folder.name}.py").write_text(PLANTED.replace("planted_rule", name))
    monkeypatch.setattr(desk, "__path__", [*desk.__path__, str(one), str(two)])
    monkeypatch.setattr(sys, "modules", dict(sys.modules))  #: the planted files leave no trace
    monkeypatch.setattr(Path, "glob", counted)
    importlib.invalidate_caches()
    assert all(
        rulebook.rule("planted_once", one) is STRATEGIES["breakout_20_10"] for _ in range(1000)
    )
    assert globbed[0] == 1, f"the folder globbed {globbed[0]} times for a thousand lookups"
    with pytest.raises(ValueError, match="named twice"):
        rulebook.eponymous(two)


def test_the_catalogue_names_rules_each_proven_and_a_row_without_python_is_served(
    tmp_path: Path,
) -> None:
    named = rulebook.specs()
    assert named and set(named) <= set(rulebook.rules())
    assert all(spec.name == name and spec.cases for name, spec in named.items())
    text, book = CATALOGUE.read_text("utf-8"), tmp_path / "book.toml"
    book.write_text(text + "\n[no_such_rule]\nx = 1\n", "utf-8")
    with pytest.raises(ValueError, match="extra"):
        rulebook.specs(book)
    book.write_text(text.replace("wants = [0,", "wants = [1,", 1), "utf-8")
    with pytest.raises(ValueError, match="case 0 gives"):
        rulebook.specs(book)


def test_a_variant_is_a_rule_by_name_and_stays_out_of_the_book() -> None:
    made = next(v for v in variants.family(rulebook.specs()))
    assert made.spec.name not in rulebook.rules()
    assert rulebook.rule(made.spec.name).__name__ == "SpecRule"
    with pytest.raises(ValueError, match="no variant is called"):
        rulebook.rule("breakout_20_10[nope=1]")


def test_a_catalogue_row_with_no_python_file_is_served_and_equals_its_python_twin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = CATALOGUE.read_text("utf-8")
    one = text[
        text.index("[donchian_channel_breakout]") : text.index("[connors_three_day_high_low]")
    ]
    book = tmp_path / "book.toml"
    book.write_text(one.replace("donchian_channel_breakout", "planted_row"), "utf-8")
    monkeypatch.setattr(rulebook, "CATALOGUE", book)
    assert "planted_row" not in rulebook.eponymous()
    served = rulebook.rule("planted_row")
    assert served.__name__ == "SpecRule" and "planted_row" in rulebook.rules()
    bars = tuple(
        Bar(date(2020, 1, 1) + timedelta(n), c, c + 2, c - 2, c, 1000)
        for n, c in enumerate(Decimal(100 + (n % 60) * 3) for n in range(300))
    )
    twin = rulebook.eponymous()["donchian_channel_breakout"]
    mine, theirs = (tuple(_run("x", made(), "X", bars)) for made in (served, twin))
    assert mine == theirs and any(d.action.name == "BUY" for d in mine)


def test_a_catalogue_rule_asked_twice_is_one_class_read_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S1, R-RUNGS-64: the book's rows are parsed, proven and made into classes once per text of
    the file, not on every call (every cell asks), so a rule asked twice is one class; the cache
    is keyed by the file's bytes, so an edit is never served stale."""
    parsed, made, real, make = [0], [0], spec.Spec.parse, rulebook._made  # noqa: SLF001

    def counted(row: dict[str, object]) -> spec.Spec:
        parsed[0] += 1
        return real(row)

    def built(row: spec.Spec) -> type[Rule]:
        made[0] += 1
        return make(row)

    monkeypatch.setattr(spec.Spec, "parse", counted)
    monkeypatch.setattr(rulebook, "_made", built)
    book = tmp_path / "catalogue.toml"
    text = CATALOGUE.read_text(encoding="utf-8")
    book.write_text(text, encoding="utf-8")
    monkeypatch.setattr(rulebook, "CATALOGUE", book)
    first = rulebook.specs(book)
    once = parsed[0]
    asked = {rulebook.rule("connors_double_7") for _ in range(1000)}
    assert len(asked) == 1 and made[0] <= len(first), f"{made[0]} classes made for 1,000 asks"
    assert rulebook.specs(book) == first and parsed[0] == once, "the same text parsed again"
    book.write_text(text.replace('"Faith, Way', '"R. Faith, Way', 1), encoding="utf-8")
    assert rulebook.specs(book)["donchian_channel_breakout"].source.startswith("R. Faith")


def test_declared_cells_include_each_held_line_by_each_daily_rule(tmp_path: Path) -> None:
    first, last = date(2020, 1, 2), date(2026, 11, 27)
    made = rulebook.held_cells(first, last)
    daily = {n for n, r in rulebook.rules().items() if r.declared.bar.name == "DAILY"} - {*VARIANTS}
    assert {*STRATEGIES} <= daily
    assert {(c.line, c.strategy) for c in made} == {
        (ln, n) for ln in universe.WATCHLIST for n in daily
    }
    assert len(made) == len(universe.WATCHLIST) * len(daily) == len(set(made)), "each once"
    register = tmp_path / "trials"
    trials.start(register)
    trials.ask(register, "his 22")
    assert trials.enter(register, "his 22", [trials.name(c) for c in made]) == len(made)


FIVE_MINUTE = """
from dataclasses import replace
from desk.strategy import STRATEGIES

class Session(STRATEGIES["breakout_20_10"]):
    declared = replace(STRATEGIES["breakout_20_10"].declared, bar="five_minute")

EPONYMOUS = {"session_vwap": Session}
"""


def test_a_five_minute_row_never_reaches_a_daily_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "eponymous_session.py").write_text(FIVE_MINUTE)
    monkeypatch.setattr(desk, "__path__", [*desk.__path__, str(tmp_path)])
    monkeypatch.setattr(sys, "modules", dict(sys.modules))
    importlib.invalidate_caches()
    assert "session_vwap" in rulebook.rules(tmp_path), "the book holds it"
    assert "session_vwap" not in rulebook.daily(tmp_path)
    assert {*STRATEGIES} <= {*rulebook.daily(tmp_path)}
    day = date(2026, 1, 5)
    assert all(c.strategy != "session_vwap" for c in rulebook.held_cells(day, day, tmp_path))


def test_the_daily_door_leaves_out_a_row_on_five_minute_bars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = CATALOGUE.read_text("utf-8")
    one = text[
        text.index("[donchian_channel_breakout]") : text.index("[connors_three_day_high_low]")
    ]
    row = one.replace("donchian_channel_breakout", "planted_row")
    book = tmp_path / "book.toml"
    book.write_text(row.replace("]", ']\nspan = "5m"', 1), "utf-8")
    monkeypatch.setattr(rulebook, "CATALOGUE", book)
    assert rulebook.rule("planted_row").declared.bar.name == "FIVE_MINUTES"
    assert "planted_row" in rulebook.rules() and "planted_row" not in rulebook.daily()


def test_a_thousand_rule_asks_read_the_books_bytes_once_and_an_edit_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Speed-up, pattern 26: an unmoved book is stat-ed, never read or hashed, on each ask."""
    book = tmp_path / "catalogue.toml"
    text = CATALOGUE.read_text(encoding="utf-8")
    book.write_text(text, encoding="utf-8")
    old = book.stat().st_mtime_ns - 10_000_000_000
    os.utime(book, ns=(old, old))
    monkeypatch.setattr(rulebook, "CATALOGUE", book)
    reads, real = [0], Path.read_bytes

    def counted(self: Path) -> bytes:
        reads[0] += self == book
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", counted)
    for _ in range(1000):
        rulebook.rule("connors_double_7")
    assert reads[0] == 1, f"the book's bytes were read {reads[0]} times in 1,000 asks"
    book.write_text(text.replace('"Faith, Way', '"R. Faith, Way', 1), encoding="utf-8")
    os.utime(book, ns=(old + 1, old + 1))
    assert rulebook.specs()["donchian_channel_breakout"].source.startswith("R. Faith")
    assert reads[0] == 2


def test_a_thousand_asks_for_a_variant_read_the_book_once_and_give_one_class(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A variant asked by name is made once, in any folder; an edited book makes it again."""
    book = tmp_path / "catalogue.toml"
    text = CATALOGUE.read_text(encoding="utf-8")
    book.write_text(text, encoding="utf-8")
    old = book.stat().st_mtime_ns - 10_000_000_000
    os.utime(book, ns=(old, old))
    monkeypatch.setattr(rulebook, "CATALOGUE", book)
    reads, real = [0], Path.read_bytes

    def counted(self: Path) -> bytes:
        reads[0] += self == book
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", counted)
    name = next(iter(variants.family(rulebook.specs()))).spec.name
    asked = {rulebook.rule(name, tmp_path if _ % 2 else None) for _ in range(1000)}
    assert len(asked) == 1, "a variant asked 1,000 times, in any folder, was made more than once"
    assert reads[0] == 1, f"the book's bytes were read {reads[0]} times in 1,000 asks"
    book.write_text(text.replace('"Faith, Way', '"R. Faith, Way', 1), encoding="utf-8")
    os.utime(book, ns=(old + 1, old + 1))
    assert rulebook.rule(name) is not asked.pop(), "an edited book gave back the old variant"


def test_the_catalogue_is_read_from_every_file_of_its_folder_and_a_row_named_twice_is_refused(
    tmp_path: Path,
) -> None:
    """Each `.toml` of the folder beside the book adds its rows, in name order; today's rows
    and keys are unchanged; a row named in two files is refused by name."""
    text = CATALOGUE.read_text("utf-8")
    starts = [m.start() for m in re.finditer(r"^\[[a-z0-9_]+\]", text, re.M)]
    head, first, others = text[: starts[0]], text[starts[0] : starts[1]], text[starts[1] :]
    book, folder = tmp_path / "book.toml", tmp_path / "book"
    folder.mkdir()
    book.write_text(head + first, "utf-8")
    (folder / "b.toml").write_text(others, "utf-8")
    assert rulebook.specs(book).keys() == rulebook.specs().keys()
    assert rulebook.row(next(iter(rulebook.specs())), book) == rulebook.row(
        next(iter(rulebook.specs()))
    )
    (folder / "a.toml").write_text(first, "utf-8")
    with pytest.raises(ValueError, match="named twice"):
        rulebook.specs(book)


def test_no_trading_rule_is_written_outside_the_places_strategies_live(tmp_path: Path) -> None:
    assert hasattr(rulebook, "strays"), "nothing looks for a rule written outside its home"
    assert rulebook.strays(Path(rulebook.__file__).parents[1]) == ()
    rule = "class Mine:\n    def step(self, bar, holding):\n        return holding\n"
    (tmp_path / "desk").mkdir()
    (tmp_path / "lab").mkdir()
    for name in (
        "desk/day.py",
        "lab/sweep.py",
        "desk/strategy.py",
        "desk/eponymous_mine.py",
        "lab/spec.py",
    ):
        (tmp_path / name).write_text(rule, encoding="utf-8")
    assert rulebook.strays(tmp_path) == ("desk/day.py:Mine", "lab/sweep.py:Mine")


class _Broken:
    def step(self, *_: object) -> bool:
        raise ZeroDivisionError("planted: divides by a zero range")


class _Never:
    def step(self, *_: object) -> bool:
        return False


def test_each_rule_that_crashes_or_never_buys_on_planted_bars_is_named_and_no_other() -> None:
    bars = tuple(
        Bar(date(2020, 1, 1) + timedelta(n), c, c + 2, c - 2, c, 1000)
        for n, c in enumerate(Decimal(100 + (n % 60) * 3) for n in range(300))
    )
    live = rulebook.eponymous()["donchian_channel_breakout"]
    book = {"donchian_channel_breakout": live, "planted_broken": _Broken, "planted_never": _Never}
    named = rulebook.silent(bars, book)
    assert set(named) == {"planted_broken", "planted_never"}
    assert "ZeroDivisionError" in named["planted_broken"]
    assert "never bought" in named["planted_never"]


def test_ranges_are_the_published_value_and_a_step_either_side() -> None:
    book = rulebook.specs()
    donchian = rulebook.ranges(book["donchian_channel_breakout"])
    assert donchian == {("entry", "n"): (13, 20, 30), ("exit", "n"): (13, 20, 30)}
    assert rulebook.ranges(book["keltner_channel_trend"]) == {
        ("entry", "n"): (7, 10, 15),
        ("exit", "n"): (7, 10, 15),
    }


def test_a_parameter_held_to_one_value_is_not_ranged() -> None:
    row = rulebook.specs()["donchian_channel_breakout"]
    pinned = replace(row, params={**row.params, "entry": {"n": 2}})  # 2 is the block's low
    assert ("entry", "n") not in rulebook.ranges(pinned)
