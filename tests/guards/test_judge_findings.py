"""EVERY PAST FAULT OF A LADDER TEST IS CAUGHT BY A TEST IN THE NEW ONE (the operator, 13 Dec 2026:
"scan all previous reviews and findings for all ladder testing and then use those review findings
as further pre-mortem tests for plumb").

Both desks' reviews, fixes and lessons were read that day, 196 rows, and merged by cause into the
faults below. Each belongs to one step of PLUMB, the new ladder (docs/PLAN.md, the rungs book). The
step's card names its faults; from the day the step's own test exists, or its card has gone, some
test must name each fault by its number (PFnn) in its docstring, or this guard is red. So a step
cannot be built, dropped or folded away with a past fault left out.

A source is a pull request here (#n), a row of the notes' register (RB-n), a pattern of
docs/FAILURE_PATTERNS.md (P-n), the review of 13 Dec (REV), or the first desk's lessons (D1)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

#: a step of the new ladder, and the past faults its tests must each name
FAULTS: dict[str, tuple[str, ...]] = {
    "rungs-judge-world-kinds": (
        "PF01 one seed drew two markets on two machines, or in two processes (#2661, #4118)",
        "PF02 the planted market was kinder than life: two lines, one share a day (REV)",
        "PF03 the planted edge was stronger than it claimed, hidden by a wide margin (26 Nov)",
    ),
    "rungs-judge-answer-table": (
        "PF04 a planted market was refused by another rung, for another reason (26 Nov, D1)",
        "PF05 a rung was tried only on noise, so it refused every true edge too (D1 K118)",
        "PF06 a rung was named but never run, or stubbed to a pass in its own test (#402, D1)",
        "PF07 a default nobody had measured was read as a measured figure (D1 0.25)",
        "PF08 real prices were judged while a check was known to be faulty (RB-172, D1)",
    ),
    "rungs-judge-broken-worlds": (
        "PF09 the market's own history was a session short, late or holed (#3434, #2754, D1)",
    ),
    "rungs-judge-false-edges": (
        "PF10 ten copies of one line read as ten proofs, 0.76 as 2.41 (RB-167, D1)",
        "PF11 an edge dead for five years still passed on its early years (REV)",
        "PF12 tomorrow's price was used, or a close filled at that close (#2220, D1 L-0023)",
        "PF13 small steady gains hid a rare large loss and passed as an edge (#402, R-RUNNER-103)",
    ),
    "rungs-judge-inputs-proven": (
        "PF14 pounds and pence stood in one history, one trade at +9,478% (RB-166, D1)",
        "PF15 a real fall, or a move of the pound, was refused as a change of unit (#402, RB-171)",
        "PF16 a whole-number split nobody recorded was judged as a real fall (pre-mortem, 13 Dec)",
    ),
    "rungs-judge-histories-proven": (
        "PF17 a line too new was a fault, and enough of them withheld the table (#5251, #3551)",
        "PF18 a figure from traded prices was worked on adjusted ones (RB-170)",
        "PF19 the newest bar was dropped by how its date was compared (D1 L26)",
        "PF20 a line was left out and nobody was told (P-18, 28 Nov)",
        "PF21 one hole no source can fill stopped every line, not its own (#3447, P-20)",
    ),
    "rungs-judge-one-daily-book": (
        "PF22 each check read a different book, none the account could hold (REV, P-18)",
        "PF23 the whole gain was booked on the day of sale, hiding the falls before it (#4946)",
        "PF24 each line was given the whole capital, and a day could lose over 100% (#4814)",
    ),
    "rungs-judge-book-hard-days": (
        "PF25 a sale on a market's holiday stopped the set or took the wrong day (#2217, #5240)",
        "PF26 a day with no pound rate faulted every line, or was guessed (#3431)",
        "PF27 a cost in pounds was divided by a trade in dollars (D1 walk-forward)",
        "PF28 commission was charged on split-adjusted share counts (RB-171)",
        "PF29 lines that died were left out, so only survivors were judged (D1 K95, REV)",
    ),
    "rungs-judge-costs": (
        "PF30 costs stood at half what our own fills showed (3 Dec, D1)",
        "PF31 another broker's charges priced the verdict (D1 L-0011)",
        "PF32 a gain near nothing was read by its raw figure, not its error (#3432)",
    ),
    "rungs-judge-luck": (
        "PF33 cash had an edge, as its own rate was never taken off (D1 cash scores zero)",
        "PF34 a series that never moves scored without limit, or all scored 0.0 (D1 L10, L554)",
        "PF35 no trade, or under two, was read as a FAIL or a pass (#3443, D1)",
    ),
    "rungs-judge-tries-and-stop": (
        "PF36 every cell was counted as a try, so nothing could ever pass (19 Nov, D1 L306)",
        "PF37 a fold or a window was counted as a try, or one try twice (#3420, #3754)",
        "PF38 a rule changed and tried again was not a new try (#2262)",
    ),
    "rungs-judge-years": (
        "PF39 a trade held over New Year was sold on paper on 31 December (#3444)",
        "PF40 a line that ended early was judged to the year's end (19 Nov, #2278)",
        "PF41 halves too short to say anything failed a true edge, 192 of 300 (#3563)",
    ),
    "rungs-judge-walk-forward": (
        "PF42 lines were made to share one last day, and every cell faulted (#858, #4536)",
        "PF43 the best lone setting won, where its neighbours lost (D1 L-0031)",
        "PF44 nothing was chosen, and it was told as a second proof (D1 walk-forward)",
        "PF45 a few lucky late trades made unseen years beat the seen (D1 FABLE-9)",
    ),
    "rungs-judge-market": (
        "PF46 the yardstick held lines on days they could not be held (RB-168)",
        "PF47 a fund that moves twice the market passed as skill (D1 K71)",
        "PF48 a rising line passed luck on 92.5% of lines and must stop here (#402)",
    ),
    "rungs-judge-crash": (
        "PF49 a crash the strategy never lived through was read as survived (#2254, #3419)",
        "PF50 a smaller size rescued a strategy from the crash limit (REV)",
        "PF51 one line's worst was judged, not the account's worst day or gap (#4854, #3533)",
    ),
    "rungs-judge-survival": (
        "PF52 one size only was tried, the whole account, and nothing could pass (RB-169)",
        "PF53 size was set on the measured gain, and one in three broke the limit later (REV)",
        "PF54 costs were read at full size, not at the size passed (REV)",
    ),
    "rungs-judge-stop-and-resume": (
        "PF55 one key covered 147 files, so any edit threw a night's work away (REV, D1)",
        "PF56 a change of capital, costs or number library kept old answers (#1201, #2682)",
        "PF57 a run killed part-way was recorded as clean (D1 af9244b)",
        "PF58 another set's answers, or last week's, were read as this one's (D1 268a6fb)",
        "PF59 a half-written table was read (#868)",
        "PF60 an answer that errored was asked again for ever, or never again (#410, #419)",
        "PF61 one strategy that hung cost the whole pass (RB-69, #3479)",
    ),
    "rungs-judge-whole-ladder": (
        "PF62 each rung was proven alone, and together they passed nothing (REV, RB-159)",
        "PF63 a run that judged nothing said ok (19 Nov, #5076)",
        "PF64 a rung's answer was left out, with no fault shown (#3729, #3840, #4946)",
        "PF65 one bad line withheld every other strategy's answer (#5251, #3418)",
        "PF66 one figure stood in every row and nobody noticed (D1 18,471 zeros)",
        "PF67 nobody said what the test could find, so no pass read as no edge (REV, D1 L1163)",
        "PF68 an answer took days, so faults were met one at a time (P-11, RB-42, D1 L-0048)",
        "PF69 the published table held a figure no code made or measured (D1 L-0012, CPCV 8 Dec)",
    ),
    "rungs-judge-trend-strategies": (
        "PF70 a rule was fed the wrong kind of price (P-14 Mansfield, #3585)",
        "PF71 a rule was built wrong, its stop or its indicator not its author's (D1 turtle, RSI)",
        "PF72 a test's open equalled its close, so a day's head start could not show (D1 K95)",
    ),
    "rungs-judge-eight-strategies": (
        "PF73 strategies that are one bet were counted as many (REV, D1 letf pairs)",
        "PF74 a rule was judged where its author never ran it, and called a failure (D1 L-0044)",
    ),
    "rungs-judge-same-as-the-desk": (
        "PF75 the tester and the desk ran two engines, and a fix to one missed the other (D1 F41)",
    ),
    "rungs-judge-held-together": (
        "PF76 two strategies each inside the limit broke it together (REV)",
    ),
    "rungs-judge-one-strategy-alone": (
        "PF77 a good answer on one strategy waited for every other (EPON 10-13 Dec, 39,300 cells)",
        "PF78 every old answer was read at each start and filled the PC's memory (P-26, 21 Nov)",
    ),
}

#: a step whose speed is part of it, and the tests that fail when it is slow (his 13 Dec: "I need
#: rapid testing for each strategy. no more waiting multiple days")
LIMITS: dict[str, tuple[str, ...]] = {
    "rungs-judge-answer-table": (
        "test_one_rung_on_one_planted_market_answers_within_five_seconds",
        "test_one_rung_on_every_planted_market_answers_within_two_minutes",
    ),
    "rungs-judge-one-strategy-alone": (
        "test_one_strategy_on_forty_lines_of_twenty_years_is_answered_within_two_minutes",
    ),
}


def _ids(card: str) -> list[str]:
    return [fault.split()[0] for fault in FAULTS[card]]


def _check_of(plan: str, card: str) -> tuple[str, str] | None:
    """The file and name of the test that proves this card, or None when its card has gone."""
    found = re.search(rf"\{{id: {card};.*?check: ([\w/.]+)::(\w+)\}}", plan)
    return (found[1], found[2]) if found else None


def _built(plan: str, card: str, tests: dict[str, str]) -> bool:
    check = _check_of(plan, card)
    return check is None or f"def {check[1]}(" in tests.get(check[0], "")


def _proofs(text: str) -> dict[str, str]:
    """Each test of a file that checks something, by name, with its words: a comment beside it, a
    helper, or a test that asserts nothing proves no past fault."""
    return {
        node.name: ast.get_source_segment(text, node) or ""
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.FunctionDef)
        and node.name.startswith("test_")
        and any(
            isinstance(n, ast.Assert) or (isinstance(n, ast.Attribute) and n.attr == "raises")
            for n in ast.walk(node)
        )
    }


def _unnamed(plan: str, tests: dict[str, str]) -> list[str]:
    """Each fault of a built step that no test names, and of an open step whose card does not."""
    proofs = {n: words for text in tests.values() for n, words in _proofs(text).items()}
    named = "\n".join(proofs.values())
    missing = []
    for card in FAULTS:
        ids = _ids(card)
        if _built(plan, card, tests):
            missing += [
                f"{card}: no test names {i}" for i in ids if not re.search(rf"{i}\b", named)
            ]
            missing += [f"{card}: no {n}" for n in LIMITS.get(card, ()) if n not in proofs]
        elif f"Past faults {ids[0]} to {ids[-1]}" not in plan:
            missing.append(f"{card}: its card does not say 'Past faults {ids[0]} to {ids[-1]}'")
    return missing


def _tests() -> dict[str, str]:
    return {
        path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
        for path in (ROOT / "tests").rglob("test_*.py")
        if path.name != Path(__file__).name
    }


def test_every_past_fault_of_a_ladder_test_is_named_by_a_test_of_the_step_that_catches_it() -> None:
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")
    missing = _unnamed(plan, _tests())
    assert not missing, "a past fault of the ladder is left out:\n" + "\n".join(missing)


def test_the_faults_are_numbered_once_each_in_order() -> None:
    every = [i for card in FAULTS for i in _ids(card)]
    assert every == [f"PF{n:02d}" for n in range(1, len(every) + 1)]


@pytest.mark.parametrize(
    ("planted", "caught"),
    [
        ("card open, faults named", False),
        ("card open, faults not named", True),
        ("test built, faults not named", True),
        ("test built, faults named", False),
        ("test built, faults named in a comment", True),
        ("test built, faults named by a test that checks nothing", True),
        ("test built, its speed unproved", True),
        ("card gone, faults not named", True),
    ],
)
def test_a_step_built_or_dropped_with_a_past_fault_left_out_is_caught(
    planted: str, caught: bool
) -> None:
    """Driven on a planted plan and planted tests: every other step stands right."""
    slow = planted.endswith("speed unproved")
    card = "rungs-judge-answer-table" if slow else "rungs-judge-costs"
    home = "tests/unit/test_planted.py"
    ids = _ids(card)
    boxes = {
        c: f"Past faults {_ids(c)[0]} to {_ids(c)[-1]}\n{{id: {c}; check: {home}::test_{n}}}"
        for n, c in enumerate(FAULTS)
    }
    own = list(FAULTS).index(card)
    built = {home: f"def test_{own}() -> None: ..."}
    if planted == "card open, faults not named":
        boxes[card] = boxes[card].replace("Past faults", "Faults")
    if planted in ("test built, faults named", "test built, its speed unproved"):
        built[home] += f"\ndef test_faults() -> None:\n    assert {ids}\n"
    if planted.endswith("in a comment"):
        built[home] += f"\n# {ids}\n"
    if planted.endswith("checks nothing"):
        built[home] += f"\ndef test_faults() -> None:\n    print({ids})\n"
    if planted == "card gone, faults not named":
        del boxes[card]
    tests = {} if planted.startswith("card open") else built
    missing = _unnamed("\n".join(boxes.values()), tests)
    assert all(card in line for line in missing), missing
    assert bool(missing) is caught
