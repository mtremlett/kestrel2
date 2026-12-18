"""The register of trials: every trial ever tried on a question, kept from batch to batch."""

from __future__ import annotations

import json
import tracemalloc
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from test_lab_luck import DAY, _verdict

from desk import strategy
from desk.lines import LINES
from lab import deflated, luck, rulebook, trials
from lab.cell import Cell, Key
from lab.rung import Verdict

END = date(2024, 1, 1)
AAPL, NVDA = (next(line for line in LINES if line.symbol == s) for s in ("AAPL", "NVDA"))
FIVE = tuple(Cell(rule, AAPL, DAY, END) for rule in strategy.STRATEGIES)
NAMES = [trials.name(c) for c in FIVE]
ASKED, LONDON = "which daily rule earns on the twenty lines", "does it earn in London too"
DOORS = (lambda r, q, _: trials.count(r, q), trials.enter, lambda r, q, _: trials.correct(r, q, []))


def _on(cell: Cell, seed: int, edge: float) -> Verdict:
    """The luck rung's own made-up trial, as this cell's verdict."""
    return replace(_verdict(seed, edge), key=Key(cell, "code", str(seed)))


WINNER = _on(FIVE[0], 9, 0.008)  #: it stands picked from eight trials, and not from nine


@pytest.fixture
def register(tmp_path: Path) -> Path:
    trials.start(tmp_path / "trials.jsonl")
    trials.ask(tmp_path / "trials.jsonl", ASKED)
    return tmp_path / "trials.jsonl"


def test_the_count_is_kept_from_batch_to_batch(register: Path) -> None:
    assert trials.count(register, ASKED) == 0 and trials.enter(register, ASKED, NAMES[:3]) == 3
    #: a later batch: two tried before, two new. Nothing is counted twice, nothing forgotten
    assert trials.enter(register, ASKED, iter(NAMES[1:])) == 5
    assert trials.enter(register, ASKED, []) == trials.count(register, ASKED) == 5
    #: a candidate that is no cell, tried and dropped, counts as much as any
    assert trials.enter(register, ASKED, ["a hand-drawn rule, dropped"] * 2) == 6
    #: another question keeps its own count, and a trial asked of both counts in each
    trials.ask(register, LONDON)
    assert trials.enter(register, LONDON, NAMES[:1]) == trials.count(register, LONDON) == 1
    #: the same rule on another line, or from another day, or to another, is another trial
    rule = FIVE[0].strategy
    more = [Cell(rule, NVDA, DAY, END), Cell(rule, AAPL, DAY, DAY), Cell(rule, AAPL, END, END)]
    assert trials.enter(register, ASKED, [trials.name(c) for c in more]) == 9
    assert trials.count(register, ASKED) == 9 and trials.count(register, LONDON) == 1
    lines = [json.loads(line) for line in register.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 13 and lines[:2] == [{"register": "trials"}, {"question": ASKED}]
    trial = f"{rule} {trials.rule_hash(rule)} on AAPL on {AAPL.venue}, 2020-01-01 to 2024-01-01"
    assert lines[2] == {"question": ASKED, "trial": trial}


def test_a_winner_is_corrected_for_every_trial_the_register_holds(register: Path) -> None:
    trials.enter(register, ASKED, NAMES[1:])
    with pytest.raises(
        ValueError, match=f"never entered.*{FIVE[0].strategy} [0-9a-f]{{12}} on AAPL"
    ):
        trials.correct(register, ASKED, [WINNER])
    trials.enter(register, ASKED, [NAMES[0], "dropped one", "dropped two", "dropped three"])
    (eight,) = trials.correct(register, ASKED, [WINNER])
    assert eight.passed and eight.trials == 8 and eight == luck.correct([WINNER], 7)[0]
    #: the register's count is the one every named rung is judged on
    assert deflated.read([eight], None) == deflated.judge([WINNER], 7)
    #: a later batch tries one more and brings back the same winner alone: the count goes on
    trials.enter(register, ASKED, ["one more idea"])
    (nine,) = trials.correct(register, ASKED, [WINNER])
    assert not nine.passed and nine.trials == 9 and nine == luck.correct([WINNER], 8)[0]
    #: verdicts brought with it are counted once, as the trials they already are
    both = [_on(FIVE[1], 1, -0.01), WINNER]
    assert trials.correct(register, ASKED, both) == luck.correct(both, 7)
    with pytest.raises(ValueError, match="judged twice"):
        trials.correct(register, ASKED, [WINNER, _on(FIVE[0], 3, 0.008)])
    #: another question's trials are not this one's, and no verdicts is no winners
    trials.ask(register, LONDON)
    trials.enter(register, LONDON, NAMES[:2])
    assert [c.trials for c in trials.correct(register, LONDON, both)] == [2, 2]
    assert trials.correct(register, ASKED, []) == ()


RULE = """
LIMIT = 20
def high(x):
    return x + LIMIT
class Rule:
    def go(self):
        return high(1)
"""


def test_a_changed_rule_is_new_trials_and_a_reformatted_one_is_not(register: Path) -> None:
    same = trials.code_hash(RULE, "Rule")
    tidied = "# a note\n\n" + RULE.replace("(1)", "( 1 )") + "def low(x):\n    return x\n"
    assert same == trials.code_hash(tidied, "Rule")
    for old, new in (("20", "21"), ("x + L", "x - L"), ("1)", "2)")):
        assert trials.code_hash(RULE.replace(old, new), "Rule") != same
    with pytest.raises(ValueError, match="no class called 'Nothing'"):
        trials.code_hash(RULE, "Nothing")
    hashes = {trials.rule_hash(rule) for rule in strategy.STRATEGIES}
    assert len(hashes) == len(strategy.STRATEGIES) and all(len(h) == 12 for h in hashes)
    #: the hash is in the name, so a rule run again as changed adds a trial to the count
    one, now = trials.name(FIVE[0]), trials.rule_hash(FIVE[0].strategy)
    assert now in one and trials.enter(register, ASKED, [one, one.replace(now, same)]) == 2


def test_two_settings_of_one_catalogue_row_are_two_trials(
    register: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = "donchian_channel_breakout[entry.n=10,exit.n=10]"
    cell = Cell(row, AAPL, DAY, END)
    before = trials.name(cell)
    book = tmp_path / "catalogue.toml"
    book.write_text(
        rulebook.CATALOGUE.read_text(encoding="utf-8").replace(
            "exit = { n = [10, 20, 40, 80] }", "exit = { n = [10, 20, 40, 81] }", 1
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(rulebook, "CATALOGUE", book)
    trials.rule_hash.cache_clear()
    assert trials.name(cell) != before
    assert trials.enter(register, ASKED, [before, trials.name(cell)]) == 2
    trials.rule_hash.cache_clear()


def test_a_question_worded_anew_cannot_begin_the_count_again(register: Path) -> None:
    trials.enter(register, ASKED, NAMES)
    before = register.read_bytes()
    for reworded in (ASKED.capitalize(), ASKED + " ", "never asked"):
        for door in DOORS:
            with pytest.raises(ValueError, match="never asked.*which daily rule"):
                door(register, reworded, ["a trial"])
    for again in (ASKED, "", " ", ASKED + " "):
        with pytest.raises(ValueError, match="asked already"):
            trials.ask(register, again)
    for unnamed in ([""], ["good", " "], "bare"):
        with pytest.raises(ValueError, match="without a name"):
            trials.enter(register, ASKED, unnamed)
    assert register.read_bytes() == before, "a refusal writes nothing"


def test_a_lost_register_is_refused_and_never_quietly_begun_again(tmp_path: Path) -> None:
    lost = tmp_path / "trials.jsonl"
    for door in (*DOORS, lambda r, q, _: trials.ask(r, q)):
        with pytest.raises(FileNotFoundError, match="no register of trials"):
            door(lost, ASKED, ["a trial"])
        #: nor is an emptied file a register, nor one that lost its first line
        lost.write_bytes(b'{"question": "asked"}\n' * (door is not DOORS[0]))
        with pytest.raises(ValueError, match="not a register of trials"):
            door(lost, ASKED, ["a trial"])
        lost.unlink()
    trials.start(lost)
    trials.ask(lost, ASKED)
    trials.enter(lost, ASKED, ["a trial"])
    with pytest.raises(FileExistsError):
        trials.start(lost)
    assert trials.count(lost, ASKED) == 1, "starting over an old register wipes nothing"


def test_a_stop_part_way_loses_no_whole_line_and_damage_is_refused(register: Path) -> None:
    trials.enter(register, ASKED, ["one", "two"])
    whole = register.read_bytes()
    register.write_bytes(whole + b'{"question": "which dai')  #: the power went mid-line
    assert trials.count(register, ASKED) == 2
    assert trials.enter(register, ASKED, ["three"]) == trials.count(register, ASKED) == 3
    three = json.dumps({"question": ASKED, "trial": "three"}).encode()
    assert register.read_bytes() == whole + three + b"\n"
    #: a whole line that is no trial is damage, and is never counted around
    asked = three[: three.index(b", ")]
    damage = [b"not a trial", b"5", b'{"trial": "one"}', b'{"question": "never", "trial": "one"}']
    damage += [b'{"question": "f", "family": []}', b'{"question": "f", "family": [" x"]}']
    ends = b', "trial": null}|, "trial": " "}|, "trail": 1}|, "trial": "x", "more": 1}|}'
    for line in (*damage, *(asked + end for end in ends.split(b"|")), b'{"question": " "}'):
        register.write_bytes(whole + line + b"\n")
        with pytest.raises(ValueError, match="line 5: not a trial"):
            trials.count(register, ASKED)
    #: and a writer that finds the register changed under it adds nothing
    register.write_bytes(whole[:-1])
    seen = trials._read(register)[2]  # noqa: SLF001 - the stale read itself
    register.write_bytes(whole)
    with pytest.raises(RuntimeError, match="another process"):
        trials._append(register, seen, [{"question": "late"}])  # noqa: SLF001 - the stale read itself
    assert register.read_bytes() == whole


def test_the_register_of_trials_is_read_a_line_at_a_time_never_whole(register: Path) -> None:
    """A register of megabytes is read, and added to, a line at a time (pattern 26)."""
    trials.ask(register, LONDON, ["fam"])
    line = json.dumps({"question": ASKED, "trial": "one look, entered again and again"})
    with register.open("a", encoding="utf-8") as out:
        out.write(
            f"{line}\n" * 100_000 + '{"question": "which dai'
        )  #: 7 MB, a half line at its end
    tracemalloc.start()
    try:
        assert (
            trials.enter(register, LONDON, ["fam on AAPL"]) == 1 == trials.count(register, LONDON)
        )
        held = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert held < 1_000_000, f"{held} bytes held to read a 7 MB register"
    book, families, _ = trials._read(register)  # noqa: SLF001 - the book itself
    assert book == {ASKED: {"one look, entered again and again"}, LONDON: {"fam on AAPL"}}
    assert families == {LONDON: ("fam",)} and register.read_bytes().endswith(b'AAPL"}\n')


def test_a_preregistered_family_counts_only_its_own_trials(register: Path) -> None:
    trials.enter(register, ASKED, [f"rule{n} on a line" for n in range(400)])
    six = (*(c.strategy for c in FIVE[1:]), "hand_drawn", "hand_drawn[n=2]")
    trials.ask(register, LONDON, family=six)
    assert trials.enter(register, LONDON, [*NAMES[1:], "hand_drawn on VUAG", six[5]]) == 6
    (charged,) = trials.correct(register, LONDON, [_on(FIVE[1], 9, 0.008)])
    assert charged.trials == 6 and trials.count(register, ASKED) == 400
    #: a rule outside the family is never entered under it, and the family is fixed once
    with pytest.raises(ValueError, match="not of the family"):
        trials.enter(register, LONDON, [NAMES[0]])
    eleven = [f"r{n}" for n in range(11)]
    for late, why in ((["new", "rule3[n=9]"], "tried before"), (eleven, "1 to"), ("xyz", "1 to")):
        with pytest.raises(ValueError, match=why):
            trials.ask(register, "a family registered after its run", family=late)


def test_a_rule_in_one_family_is_refused_a_second_family(register: Path) -> None:
    #: B6: a rule is charged to one family only, so a second family naming it is never opened
    trials.ask(register, "A", family=["x", "y"])
    with pytest.raises(ValueError, match=r"\['y'\] tried before, or another family's"):
        trials.ask(register, "B", family=["y", "z"])
    trials.ask(register, "B", family=["z"])


def test_a_family_tried_in_another_sets_register_is_refused(register: Path, tmp_path: Path) -> None:
    #: B6 (#3081): the ladder keeps a register a set, so a rule looked at under EPON, or another
    #: set's family, opens no fresh family here; the caller hands the registers, none is guessed
    epon = tmp_path / "epon.jsonl"
    trials.start(epon)
    trials.ask(epon, "EPON", family=["kept"])
    trials.ask(epon, ASKED)
    trials.enter(epon, ASKED, ["turtle_soup 1a2b on VUAG"])
    for rules in (["turtle_soup"], ["kept", "fresh"]):
        with pytest.raises(ValueError, match=rf"\['{rules[0]}'\] tried before"):
            trials.ask(register, "q", family=rules, others=[epon])
    trials.ask(register, "q", family=["fresh"], others=[epon])


def test_a_family_rule_is_one_word_or_refused(register: Path) -> None:
    #: B6: a rule tried before never escapes its luck count by a trailing word in a new family
    trials.enter(register, ASKED, ["turtle_soup 1a2b on VUAG"])
    for rules, why in ((["turtle_soup"], "tried before"), (["turtle_soup extra"], "one-word")):
        with pytest.raises(ValueError, match=why):
            trials.ask(register, "q3", family=rules)


def test_a_fold_is_never_a_trial_of_its_rules_family(register: Path) -> None:
    #: O314: an old register's "fold n of 2" (about 2,130 a rule) is no trial (his 15 Nov), a line
    #: asked from the set's start and judged from its first bar is one look, never two
    rule, later = FIVE[0].strategy, trials.name(replace(FIVE[0], start=date(2021, 1, 4)))
    lines = (NAMES[0], trials.name(Cell(rule, NVDA, DAY, END)))  #: NVDA's folds alone
    folds = [f"{line}, fold {k} of 2" for line in lines for k in (1, 2)]
    trials.enter(register, ASKED, [NAMES[0], later, *folds, f"{rule}[entry.n=10]"])
    family = trials.family([register], rule)
    assert family == {NAMES[0], f"{rule}[entry.n=10]"}, "one look a line, no fold, a variant kept"
    assert trials.look(later) == trials.look(NAMES[0]) != trials.look(f"{rule}[entry.n=10]")


def test_a_grid_changed_after_its_run_is_refused_until_refiled_and_both_are_counted(
    register: Path,
) -> None:
    grid = [f"rule[n={n}]" for n in range(3)]
    assert trials.file_grid(register, ASKED, grid, date(2026, 12, 18)) == 3
    trials.run_grid(register, ASKED, grid)
    changed = [*grid[:2], "rule[n=9]"]
    with pytest.raises(ValueError, match="file it anew"):
        trials.run_grid(register, ASKED, changed)
    assert trials.file_grid(register, ASKED, changed, date(2026, 12, 19)) == 4
    trials.run_grid(register, ASKED, changed)
    with pytest.raises(ValueError, match="file it anew"):
        trials.run_grid(register, ASKED, grid)
    assert trials.count(register, ASKED) == 4
