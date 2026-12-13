"""lab.chain: a published set table makes each rule's variants, fixed before any result."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from desk.lines import LINES
from lab import (
    basket,
    cell,
    chain,
    history_bars,
    ladder,
    ladder_pool,
    ladder_set_epon,
    rulebook,
    trials,
    variants,
)
from lab.cell import Cell

BOOK = rulebook.specs()
WINDOW = ["2012-01-03", "2016-12-30"]


def _table() -> dict[str, object]:
    def rule(name: str, symbol: str, venue: str) -> dict[str, object]:
        return {"rule": name, "cells": [{"cell": [name, symbol, venue, *WINDOW]}]}

    return {
        "rules": [
            rule("donchian_channel_breakout", "VUAG", "LSE"),
            rule("keltner_channel_trend", "SPY", "US"),
        ]
    }


def test_ranges_are_the_published_value_and_a_step_either_side() -> None:
    donchian = rulebook.ranges(BOOK["donchian_channel_breakout"])
    assert donchian == {("entry", "n"): (13, 20, 30), ("exit", "n"): (13, 20, 30)}
    assert rulebook.ranges(BOOK["keltner_channel_trend"]) == {
        ("entry", "n"): (7, 10, 15),
        ("exit", "n"): (7, 10, 15),
    }


def test_a_parameter_held_to_one_value_is_not_ranged() -> None:
    row = BOOK["donchian_channel_breakout"]
    pinned = replace(row, params={**row.params, "entry": {"n": 2}})  # 2 is the block's low
    assert ("entry", "n") not in rulebook.ranges(pinned)


def test_cells_are_every_variant_on_every_line(monkeypatch: pytest.MonkeyPatch) -> None:
    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    made = chain.cells(_table())
    assert len(made) == 18 and all(isinstance(c, Cell) for c in made)
    assert len({c.strategy for c in made}) == 18
    assert {c.line.symbol for c in made} == {"VUAG", "SPY"}
    assert all(str(c.start) == WINDOW[0] and str(c.end) == WINDOW[1] for c in made)
    assert "donchian_channel_breakout[entry.n=13,exit.n=13]" in {c.strategy for c in made}


def test_a_set_chains_into_its_variants_through_the_real_published_door(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import EDGE, ISF, NOISE, VUSA, _door

    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    book = _door({VUSA: EDGE, ISF: NOISE})
    own = [Cell("donchian_channel_breakout", VUSA, *map(date.fromisoformat, WINDOW))]
    own += [Cell("keltner_channel_trend", ISF, *map(date.fromisoformat, WINDOW))]
    ladder.run(tmp_path, book, {}, own, plan=ladder_set_epon.EPON)
    rows = [
        {
            "rule": c.strategy,
            "cells": [{"cell": [c.strategy, c.line.symbol, c.line.venue, *WINDOW]}],
        }
        for c in own
    ]
    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    (sets / "EPON.json").write_text(json.dumps({"rules": rows}))
    made = chain.cells({"rules": rows})
    said = chain.sweep(tmp_path, book, {}, "EPON", go=ladder.run)
    register = tmp_path / "ladder" / "EPON.trials.jsonl"
    assert trials.count(register, ladder_set_epon.EPON.question) == len(own) + len(made)
    assert len(list((tmp_path / "ladder" / "tapes").glob("*.tape"))) >= len(made)
    assert f"{len(made)} judged now" in said
    assert "0 judged now" in chain.sweep(tmp_path, book, {}, "EPON", go=ladder.run)


def test_a_chain_variant_is_judged_on_the_sets_trials_plus_the_chains_and_the_sets_files_stand(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import EDGE, VUSA, _door

    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    book, plan = _door({VUSA: EDGE}), ladder_set_epon.EPON
    own = [Cell("donchian_channel_breakout", VUSA, *map(date.fromisoformat, WINDOW))]
    ladder.run(tmp_path, book, {}, own, plan=plan)  # the set's pass: 1 trial
    folder = tmp_path / "ladder"
    beat = folder / f"{plan.tag}.heartbeat.json"
    at = datetime.now(UTC).isoformat()
    beat.write_text(json.dumps({"at": at, "done": 1, "planned": 1}))
    rows = [{"rule": own[0].strategy, "cells": [{"cell": ["d", "VUSA", "LSE", *WINDOW]}]}]
    (folder / "sets").mkdir()
    (folder / "sets" / "EPON.json").write_text(json.dumps({"rules": rows}))
    results = folder / f"{plan.stem}.jsonl"
    held = (results.read_bytes(), beat.read_bytes())
    seen: list[ladder.Plan] = []

    def go(*args: Any, **kw: Any) -> str:
        seen.append(kw["plan"])
        return ladder.run(*args, **kw)

    chain.sweep(tmp_path, book, {}, "EPON", go=go)
    added = len(chain.cells({"rules": rows}))
    assert (results.read_bytes(), beat.read_bytes()) == held
    assert seen[0].stem != plan.stem and seen[0].tag != plan.tag
    assert (folder / f"{seen[0].stem}.jsonl").exists()
    register = folder / f"{plan.stem}.trials.jsonl"
    assert trials.count(register, plan.question) == 1 + added
    assert not list(folder.glob("*-chain.trials.jsonl"))
    assert f"judged against {1 + added} trials" in ladder.run(tmp_path, book, {}, own, plan=plan)


def test_the_centre_of_a_block_is_reported_never_the_best_corner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_lab_plateau import _verdict

    spec = BOOK["donchian_channel_breakout"]
    ranged = replace(spec, ranges=rulebook.ranges(spec))
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: {spec.name: ranged})
    made = variants.variants(ranged)
    corner = made[0].setting
    firsts = {
        v.spec.name: _verdict("0.2" if v.setting == corner else "0.05", v.spec.name) for v in made
    }
    chosen = chain.centre(spec, firsts)
    assert corner == (13, 13) and chosen.setting == (20, 20) and chosen.passed
    lone = {k: _verdict("-0.5", k) if "=20,exit.n=20" not in k else v for k, v in firsts.items()}
    assert not chain.centre(spec, lone).passed


def _register(home: Path, count: int) -> None:
    """The EPON set's register with `count` trials entered, as its run leaves it."""
    plan = ladder_set_epon.EPON
    register = home / "ladder" / f"{plan.stem}.trials.jsonl"
    register.parent.mkdir(parents=True, exist_ok=True)
    trials.start(register)
    trials.ask(register, plan.question)
    trials.enter(register, plan.question, [f"t{n}" for n in range(count)])


def test_the_chain_report_counts_the_trials_its_variants_added(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import EDGE, VUSA, _door

    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    book = _door({VUSA: EDGE})
    own = [Cell("donchian_channel_breakout", VUSA, *map(date.fromisoformat, WINDOW))]
    ladder.run(tmp_path, book, {}, own, plan=ladder_set_epon.EPON)  # the set's table: 1 trial
    rows = [
        {"rule": "donchian_channel_breakout", "cells": [{"cell": ["d", "VUSA", "LSE", *WINDOW]}]}
    ]
    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    (sets / "EPON.json").write_text(json.dumps({"rules": rows, "trials": 1}))
    added = len(chain.cells({"rules": rows}))
    chain.sweep(tmp_path, book, {}, "EPON", go=ladder.run)
    path = chain.report(tmp_path, book, {}, "EPON")
    data = json.loads(path.with_suffix(".json").read_text())
    assert path.name == "EPON-chain.md" and data["trials"] == 1 + added > 1
    assert data["status"] == "PRE-REVIEW" and len(data["rows"]) == 1
    assert f"Judged against {1 + added} trials." in path.read_text() and "VUSA" in path.read_text()


def test_a_report_that_dies_before_its_page_leaves_the_set_to_chain_again(tmp_path: Path) -> None:
    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    rows = [
        {"rule": "donchian_channel_breakout", "cells": [{"cell": ["d", "ZZZZ", "LSE", *WINDOW]}]}
    ]
    (sets / "EPON.json").write_text(json.dumps({"rules": rows, "trials": 1}))
    _register(tmp_path, 1)
    (sets / "EPON-chain.md").mkdir()  #: the page cannot be written
    with pytest.raises(OSError):
        chain.report(tmp_path, lambda _: [], {}, "EPON")
    assert chain.stale(sets, "EPON")


def test_a_chain_names_the_code_that_made_it(tmp_path: Path) -> None:
    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    rows = [
        {"rule": "donchian_channel_breakout", "cells": [{"cell": ["d", "ZZZZ", "LSE", *WINDOW]}]}
    ]
    (sets / "EPON.json").write_text(json.dumps({"rules": rows, "trials": 1}))
    _register(tmp_path, 1)
    path = chain.report(tmp_path, lambda _: [], {}, "EPON")
    code = json.loads(path.with_suffix(".json").read_text())["code"]
    assert code == cell.code_version(module="lab.chain") and code in path.read_text()


def test_the_command_chains_a_new_table_once_and_a_newer_one_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from test_lab_ladder import EDGE, VUSA, _door

    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    rows = [
        {"rule": "donchian_channel_breakout", "cells": [{"cell": ["d", "VUSA", "LSE", *WINDOW]}]}
    ]
    table = sets / "EPON.json"
    table.write_text(json.dumps({"rules": rows, "trials": 99}))
    _register(tmp_path, 99)
    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    ran: list[str] = []

    def chained(*args: Any, **_: Any) -> str:
        ran.append(args[3])
        return ""

    monkeypatch.setattr(chain, "sweep", chained)
    monkeypatch.setattr(history_bars, "reader", lambda _: _door({VUSA: EDGE}))
    monkeypatch.setattr(history_bars, "pounds", lambda _: {})
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert chain.main(env) == 0 and ran == ["EPON"]
    assert "99 trials" in capsys.readouterr().out
    assert chain.main(env) == 0 and ran == ["EPON"] and not capsys.readouterr().out
    later = (sets / "EPON-chain.json").stat().st_mtime + 5
    os.utime(table, (later, later))
    assert chain.main(env) == 0 and ran == ["EPON", "EPON"]
    capsys.readouterr()
    os.utime(table, (later + 5, later + 5))
    (sets / "LEV.json").write_text(table.read_text())  #: both stale: a stop ends the run there

    def stopped(*_: Any, **__: Any) -> str:
        raise ladder_pool.Stopped("STOP")

    monkeypatch.setattr(chain, "sweep", stopped)  #: a pass cut short is never reported (I5)
    monkeypatch.setattr(chain, "report", lambda *_: ran.append("reported"))
    assert chain.main(env) == 0 and ran == ["EPON", "EPON"]
    assert capsys.readouterr().out == "EPON: not chained, stopped after a unit: STOP\n"


def test_the_book_resolves_every_variant_the_chain_names() -> None:
    names = {c.strategy for c in chain.cells(_table())}
    assert "donchian_channel_breakout[entry.n=13,exit.n=13]" in names
    for name in names:
        assert rulebook.rule(name).__name__ == "SpecRule"


def test_a_line_outside_the_desks_own_lines_is_chained_never_stops_the_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import EDGE, _door

    from lab import universe

    research = next(line for line in universe.UNIVERSE if line.symbol == "AZN")
    rule = "donchian_channel_breakout"
    rows = [{"rule": rule, "cells": [{"cell": [rule, s, "LSE", *WINDOW]} for s in ("AZN", "ZZZ9")]}]
    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    made = chain.cells({"rules": rows})
    assert len(made) == 9 and {c.line for c in made} == {research}
    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    (sets / "EPON.json").write_text(json.dumps({"rules": rows, "trials": 9}))
    _register(tmp_path, 9)
    chain.report(tmp_path, _door({research: EDGE}), {}, "EPON")
    said = json.loads((sets / "EPON-chain.json").read_text())["rows"]
    assert [r["line"] for r in said] == [["AZN", "LSE"], ["ZZZ9", "LSE"]]
    assert said[0]["centre"].startswith(rule) and "depth" in said[0]  # judged, never unjudged
    assert not said[0]["why"].startswith("unjudged")
    assert said[1]["why"] == "unjudged: ZZZ9 (LSE) is in no master the set judged from"
    desk = next(line for line in LINES if line.symbol == "AAPL")
    assert chain.MASTER["AAPL", "US"] == desk == chain.masters([desk], [desk])["AAPL", "US"]
    with pytest.raises(ValueError, match="AAPL"):
        chain.masters([desk], [replace(desk, leverage=3)])


def test_a_line_whose_bars_are_stale_is_named_unjudged_and_the_set_still_chains(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import EDGE, _door

    from desk import keeper
    from lab import universe, verdict

    stale, fresh = (next(x for x in universe.UNIVERSE if x.symbol == s) for s in ("AZN", "SHEL"))
    rule = "donchian_channel_breakout"
    rows = [{"rule": rule, "cells": [{"cell": [rule, s, "LSE", *WINDOW]} for s in ("AZN", "SHEL")]}]
    ranged = {k: replace(v, ranges=rulebook.ranges(v)) for k, v in BOOK.items()}
    monkeypatch.setattr(rulebook, "specs", lambda *_, **__: ranged)
    real = verdict.ready

    def ready(cell: Cell, *rest: Any) -> Any:
        if cell.line == stale:
            raise keeper.Stale("AZN bars are two sessions old")
        return real(cell, *rest)

    monkeypatch.setattr(verdict, "ready", ready)
    sets = tmp_path / "ladder" / "sets"
    sets.mkdir(parents=True)
    (sets / "EPON.json").write_text(json.dumps({"rules": rows, "trials": 9}))
    _register(tmp_path, 9)
    chain.report(tmp_path, _door({stale: EDGE, fresh: EDGE}), {}, "EPON")
    said = json.loads((sets / "EPON-chain.json").read_text())["rows"]
    assert said[0]["why"] == "unjudged: AZN bars are two sessions old"
    assert said[1]["centre"].startswith(rule) and not said[1]["why"].startswith("unjudged")


def test_a_five_minute_row_is_never_chained() -> None:
    row = {
        "rule": "vwap_mean_revert",
        "cells": [{"cell": ["vwap_mean_revert", "VUAG", "LSE", *WINDOW]}],
    }
    assert rulebook.ranges(BOOK["vwap_mean_revert"])  # ranged, so only its bars keep it out
    assert chain.cells({"rules": [row]}) == ()


def test_a_rule_its_set_failed_is_given_no_variant_and_no_trial() -> None:
    def rule(name: str, symbol: str, venue: str, answer: str) -> dict[str, object]:
        own = {"cell": [name, symbol, venue, *WINDOW]}
        pooled = {"cell": [name, *basket.NAME, *WINDOW], "answer": answer}
        return {"rule": name, "cells": [own, pooled]}

    failed = rule("donchian_channel_breakout", "VUAG", "LSE", "FAIL")
    kept = rule("keltner_channel_trend", "SPY", "US", "INCUBATE")
    made = chain.cells({"rules": [failed, kept]})
    assert made and {c.line.symbol for c in made} == {"SPY"}
    assert not any(c.strategy.startswith("donchian") for c in made)


def test_a_chain_asked_beside_a_live_pass_is_refused_by_name(tmp_path: Path) -> None:
    folder = tmp_path / "ladder"
    (folder / "sets").mkdir(parents=True)
    (folder / "sets" / "EPON.json").write_text(json.dumps({"rules": []}))
    beat = folder / "EPON.heartbeat.json"

    def beats(done: int, ago: timedelta) -> None:
        at = (datetime.now(UTC) - ago).isoformat()
        beat.write_text(json.dumps({"at": at, "done": done, "planned": 10}))

    def go(*_: object, **__: object) -> str:
        return "chained"

    beats(3, timedelta(minutes=1))
    before = sorted(p.name for p in tmp_path.rglob("*"))
    with pytest.raises(ValueError, match=r"set EPON's pass is running.*3 of 10 cells"):
        chain.sweep(tmp_path, {}, {}, "EPON", go=go)  # type: ignore[arg-type]
    assert sorted(p.name for p in tmp_path.rglob("*")) == before
    beats(10, timedelta(minutes=1))
    assert chain.sweep(tmp_path, {}, {}, "EPON", go=go) == "chained"  # type: ignore[arg-type]
    beats(3, timedelta(hours=1))
    assert chain.sweep(tmp_path, {}, {}, "EPON", go=go) == "chained"  # type: ignore[arg-type]
