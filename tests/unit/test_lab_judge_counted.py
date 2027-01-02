"""RB-359: an answer names its ladder, and none is proven before its pass rates are counted."""

from __future__ import annotations

import json
from datetime import datetime
from functools import cache, partial
from pathlib import Path

import pytest
from test_lab_proof_alone import _add, _said, tree  # noqa: F401 - asked for by name

from desk import orders
from lab import (
    history_bars,
    judge,
    judge_counted,
    judge_final,
    judge_path,
    judge_rates,
    judge_rung,
    proof_alone,
)
from lab import judge_board as jb
from lab.judge_final import Final, Verdict
from lab.judge_kept import Store

AT = datetime(2026, 12, 21, 14, 0)


def _finals(short: int = 0) -> judge.Finals:
    """Every kind answered as often as measured, the 1.0 edge passing `short` times fewer."""
    out = {}
    for kind, (passed, better) in judge_rates.MEASURED.items():
        yes = passed - (short if kind == "edge-1.0" else 0)
        trial, no = better - passed, judge_rates.PER_KIND - better + passed - yes
        out[kind] = (
            (Final(Verdict.PASSED, (), 0.3),) * yes
            + (Final(Verdict.PAPER_TRIAL, ("walk",), 0.3),) * trial
            + (Final(Verdict.REFUSED, ("luck",), None),) * no
        )
    return out


def test_the_ladders_mark_moves_with_every_rungs_file_and_with_no_strategys(tmp_path: Path) -> None:
    """Every landed rung's file, the final judge, the crash rung and the one book are in the mark,
    and one thing more that any of them does moves it, as the road from the store to the answer
    does (the strategies' files among it); the count is not in it."""
    files = judge_counted.files()
    names = {f.stem for f in files}
    rungs = {m.__name__.removeprefix("lab.") for m in judge_rung.modules()}
    assert len(rungs) >= 12 and names >= rungs
    assert names >= {"judge", "judge_final", "judge_board_crash", "judge_book", "judge_luck"}
    assert names >= {"judge_strategies", "judge_catalogue", "judge_board", "history_bars"}
    assert not names & {"judge_rates", "judge_told", "rulebook", "cell"}
    assert judge_counted.mark() == judge_counted.digest(files)
    for i, file in enumerate(files):
        changed = tmp_path / file.name
        changed.write_text(file.read_text(encoding="utf-8") + "\nMORE = 1\n", encoding="utf-8")
        moved = judge_counted.digest((*files[:i], changed, *files[i + 1 :]))
        assert moved != judge_counted.mark(), file.stem


def _edited(home: Path, stem: str, *edits: tuple[str, str]) -> str:
    """The mark of the ladder with one file's words changed."""
    (file,) = (f for f in judge_counted.files() if f.stem == stem)
    text = file.read_text(encoding="utf-8")
    for old, new in edits:
        assert old in text, (stem, old)
        text = text.replace(old, new, 1)
    changed = home / file.name
    changed.write_text(text, encoding="utf-8")
    return judge_counted.digest(changed if f == file else f for f in judge_counted.files())


def test_a_change_that_only_tells_or_keeps_leaves_every_answer_standing_and_one_to_a_rung_does_not(
    tmp_path: Path,
) -> None:
    """RB-1051: on 27 Dec a planted count kept and read back voided 128 answers, and the 35 asked
    again were the same. A comment, a docstring, that very kept count, an import for it alone and
    what a file does as a command leave the mark as it is; so does a figure only printed. One mark,
    one sign or one number in what each rung answers by moves it, and a part named as only told
    moves it all the same once a rung reads it."""
    mark = judge_counted.mark()
    walk, final = "judge_rung_walk", "judge_final"
    sums = "import hashlib\n", "import hashlib\nimport statistics\n"
    same: dict[str, tuple[str, list[tuple[str, str]]]] = {
        "a comment": (walk, [("OWN_YEARS = 5", "OWN_YEARS = 5  # five\n#")]),
        "a docstring": (walk, [('"""judge_rung_walk', '"""Another word. judge_rung_walk')]),
        "the kept count": (walk, [('"kind": "walk-planted"', '"kind": "walk-counted"'), sums]),
        "a row printed": (final, [("beat holding: short by", "beat simply holding: short by")]),
        "the command": ("judge", [("chr(10).join([head, *lines, verdict])", "verdict")]),
    }
    for what, (stem, edits) in same.items():
        assert _edited(tmp_path, stem, *edits) == mark, what
    moved = {
        "judge_rung_span": ('("lacked", 0.0)', '("lacked", 1.0)'),
        "judge_rung_costs": ('("floor", 0.0)', '("floor", -1.0)'),
        "judge_rung_luck": ("TOO_GOOD = 2.0", "TOO_GOOD = 2.5"),
        "judge_rung_years": ('("worst", -2.0)', '("worst", -3.0)'),
        "judge_rung_survival": ("FALL_LIMIT = 0.15", "FALL_LIMIT = 0.16"),
        "judge_rung_stress": ('("most", 0.65)', '("most", 0.66)'),
        "judge_rung_alive": ("n >= most", "n > most"),
        walk: ("figure >= mark or not chosen", "figure > mark or not chosen"),
        "judge_rung_command": ('<= marks["refused"]', '< marks["refused"]'),
        "judge_rung_chance": ('("beaten", 0.99)', '("beaten", 0.98)'),
        "judge_rung_market": ("got[1] >= MIN_GAIN", "got[1] > MIN_GAIN"),
        "judge_rung_crash": ("> MOST_COST", ">= MOST_COST"),
        final: ("own - hold > SAME", "own - hold >= SAME"),
    }
    assert {m.__name__.removeprefix("lab.") for m in judge_rung.modules()} <= set(moved)
    for stem, edit in moved.items():
        assert _edited(tmp_path, stem, edit) != mark, stem
    read = ("def votes(", "ASKED_AT = planted_passes\n\n\ndef votes(")
    kept = same["the kept count"][1][0]
    assert _edited(tmp_path, walk, read) != _edited(tmp_path, walk, read, kept) != mark


def test_a_strategy_every_rung_passes_reads_unproven_until_the_ladder_as_it_is_now_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The planted strategy that passes every rung, on the board's real path: with no count, with
    a count from before a rung changed, or with a count that missed a band, its row reads UNPROVEN
    with the reason, is kept so and is counted nowhere; the ladder counted, it reads passed. Either
    way its prices stop a year short, and the row says that year is not seen."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    judge_path.plant(tmp_path)
    ladder, rates = judge_counted.mark(), judge_rates.MEASURED
    judge_counted.attacked(tmp_path, (), AT)  #: RB-1270: the attacks whole, the count is asked

    def row() -> str:
        read = history_bars.reader(tmp_path, sealed=True)
        with judge_path.facts_planted():  #: its own facts whole, as the path check plants them
            got = jb.command(read, judge_path.JUDGED, only=judge_path.STRATEGY, keep=tmp_path)[0]
        assert f"; ladder {ladder[:12]} " in got
        return got.removesuffix(f"; judged {judge_path.JUDGED}")

    unseen = "; last year not seen"
    unproven = f"{unseen}{jb.FINAL}UNPROVEN, none refused"
    assert row().endswith(f"not counted since a rung last changed{unproven}")
    judge_counted.keep(tmp_path, "0" * 64, rates, (), AT)  #: the ladder before a rung changed
    assert row().endswith(f"not counted since a rung last changed{unproven}")
    judge_counted.keep(tmp_path, ladder, rates, ("none misses its bands",), AT)
    assert row().endswith(f"outside its frozen bands: none misses its bands{unproven}")
    verdicts = tmp_path / judge_final.VERDICTS
    assert judge_final.passed_strategies(verdicts) == ()
    judge_counted.keep(tmp_path, ladder, rates, (), AT)
    assert row().endswith(f"counted inside its bands{unseen}{jb.FINAL}{jb.PASSED}")
    assert judge_final.passed_strategies(verdicts) == (judge_path.STRATEGY,)
    kept = [json.loads(line) for line in verdicts.read_text(encoding="utf-8").splitlines()]
    assert [(k["verdict"], k["ladder"]) for k in kept] == [("unproven", ladder), ("passed", ladder)]


def test_a_refusal_from_a_ladder_not_counted_is_unproven_too_and_still_names_its_rungs() -> None:
    """A refusal reads UNPROVEN with the rungs that refused; an answer still to come stays one."""
    refused = jb.Answered(Final(Verdict.REFUSED, ("luck", "walk"), None), {}, ())
    assert refused.unproven().words() == f"{jb.FINAL}UNPROVEN, refused by luck, walk"
    waits = jb.Answered(None, {}, ("later",))
    assert waits.unproven() == waits
    assert not judge_counted.standing(None).proven, "no folder: no count can be read"


def test_the_deep_count_is_kept_for_the_ladder_it_asked_red_or_green_and_the_measured_one_never(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The count's own command: green, the ladder is proven; red, it is not, by the newest count;
    a ladder file changed while it ran, nothing is kept; the seeds the bands were measured on
    prove nothing; the rungs it asked are said and kept."""
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(judge_rates, "counted", lambda *_, **__: _finals())
    monkeypatch.setattr(judge_rates, "keep_rungs", lambda *_: "")  #: counted in its own test
    assert (
        judge_rates.main(["measured"]) == 0 and not (tmp_path / judge_counted.KEPT_COUNTS).exists()
    )
    with monkeypatch.context() as moved:
        moved.setattr(judge_counted, "digest", lambda _: "another")
        with pytest.raises(SystemExit, match="changed while it was counted"):
            judge_rates.main([])
    assert not judge_counted.standing(tmp_path).proven
    assert judge_rates.main([]) == 0 and judge_counted.standing(tmp_path).proven
    said = capsys.readouterr().out
    assert "rungs asked: span, " in said and "not asked by this count" not in said
    assert f"kept for ladder {judge_counted.mark()[:12]}" in said
    monkeypatch.setattr(judge_rates, "counted", lambda *_, **__: _finals(short=20))
    assert judge_rates.main([]) == 1
    assert "edge-1.0 misses its bands: passed 160" in judge_counted.standing(tmp_path).why
    row = json.loads(
        (tmp_path / judge_counted.KEPT_COUNTS).read_text(encoding="utf-8").splitlines()[0]
    )
    assert row["rates"]["edge-0.7"] == [92, 197] and row["faults"] == []
    assert row["asked"] == sorted(judge_counted.landed())


def test_a_count_that_asked_fewer_rungs_than_stand_proves_no_ladder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A green count of six rungs, and one kept before the rungs asked were, leave the ladder not
    proven and name what was not asked; the count's own command is red when it leaves one out."""
    ladder, rates = judge_counted.mark(), judge_rates.MEASURED
    six = tuple(n for n in judge_counted.landed() if n not in ("chance", "years"))
    judge_counted.keep(tmp_path, ladder, rates, (), AT, six)
    assert judge_counted.standing(tmp_path).why == "counted without asking chance, years"
    path = tmp_path / judge_counted.KEPT_COUNTS
    old = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({k: old[k] for k in old if k != "asked"}) + "\n", encoding="utf-8")
    assert judge_counted.standing(tmp_path).why.startswith("counted without asking alive, chance")
    judge_counted.keep(tmp_path, ladder, rates, (), AT)
    assert judge_counted.standing(tmp_path).proven
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(judge_rates, "counted", lambda *_, **__: _finals())
    monkeypatch.setattr(judge_rates, "keep_rungs", lambda *_: "")  #: counted in its own test
    said = {n: judge_final.Said(True) for n in six}
    part = jb.Answered(Final(Verdict.PASSED, (), 0.3), said, ())
    monkeypatch.setattr(judge_rates, "answered", lambda *_: part)
    assert judge_rates.main([]) == 1
    assert "years" in judge_counted.standing(tmp_path).why


def test_a_change_to_a_desk_fee_file_makes_the_proofs_that_charge_it_made_again(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    tree: Path,  # noqa: F811
) -> None:
    """RB-979: a proof's name covers the desk files its making imports, the fees among them; a
    desk file none reads renames none, so the tree it leaves reads every proof back. RB-1044: the
    desk's command is such a file, though a rung's door reaches it by import when told."""
    made: list[str] = []

    def stands(rung: judge.Rung) -> bool:
        made.append(rung.name)
        return True

    monkeypatch.setattr(jb, "_stands", stands)
    store, fees = Store(tmp_path / "kept"), "/".join(Path(str(orders.__file__)).parts[-2:])
    alone = {r.name for r in judge.WRITTEN}
    monkeypatch.setattr(proof_alone, "name", cache(partial(_said, tree)))
    jb._proved(store)
    assert sorted(made) == sorted(r.name for r in jb.BOARD_RUNGS)
    for changed, remade in (("desk/golive.py", set()), ("desk/command.py", set()), (fees, alone)):
        _add(tree, changed, "\n# a planted change\n")
        monkeypatch.setattr(proof_alone, "name", cache(partial(_said, tree)))  #: a new process
        made.clear()
        jb._proved(store)
        assert set(made) == remade, f"{changed} remade: {made}"
