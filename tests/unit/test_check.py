"""The one check waits its turn on the operator's PC: at most N full checks at once."""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import threading
from collections.abc import Iterator, Mapping
from pathlib import Path

import conftest
import pytest

import check


@pytest.fixture(autouse=True)
def _own_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    """A builder's own check runs these tests: they never take a turn in the PC's shared folder."""
    monkeypatch.delenv("KESTREL_CHECK_TURNS_IN", raising=False)


@pytest.fixture(autouse=True)
def no_holder(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests run inside a check that holds a turn; each starts as if none did."""
    monkeypatch.delenv("KESTREL_CHECK_HOLDER", raising=False)


def test_a_check_started_by_one_that_holds_a_turn_never_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "1")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    with check.turn():
        assert (tmp_path / "check-turns" / "turn-0").is_file()
        with monkeypatch.context() as child:
            child.setenv("KESTREL_CHECK_HOLDER", "1")  # as a child reads its parent's
            took = threading.Thread(target=lambda: check.turn().__enter__(), daemon=True)
            took.start()
            took.join(5)
        assert not took.is_alive(), "it waited on the turn its own parent holds"
    assert "KESTREL_CHECK_HOLDER" not in os.environ


def test_at_most_n_full_checks_run_at_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "2")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    monkeypatch.setattr(check, "WAIT_SECONDS", 0.01)
    third = threading.Event()

    def another() -> None:
        with check.turn():
            third.set()

    with check.turn(), check.turn():
        waiting = threading.Thread(target=another, daemon=True)
        waiting.start()
        assert not third.wait(0.3), "a third check ran while two held both turns"
    assert third.wait(5), "the third check never got the turn that was freed"
    waiting.join(5)


def test_checks_with_data_folders_of_their_own_share_one_set_of_turns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """25 December: 28 sessions' data folders held 28 sets of turns, and four ships ran at once."""
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "1")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path / "shared"))
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path / "one"))
    monkeypatch.setattr(check, "WAIT_SECONDS", 0.01)
    second = threading.Event()

    def another() -> None:
        with check.turn():
            second.set()

    with check.turn():
        monkeypatch.setenv("KESTREL2_DATA", str(tmp_path / "two"))
        waiting = threading.Thread(target=another, daemon=True)
        waiting.start()
        assert not second.wait(0.3), "a second session's check ran beside the first"
    assert second.wait(5), "the second check never got the turn that was freed"
    waiting.join(5)


@pytest.mark.parametrize(
    "asked", [["--changed"], ["--fast"], ["--ship", "fix: x", "--claim", "check.py"]]
)
def test_a_builders_check_takes_a_turn(asked: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    held: list[str] = []

    @contextlib.contextmanager
    def turn() -> Iterator[None]:
        held.append("taken")
        yield
        held.append("freed")

    def judged(*_: object) -> int:
        held.append("checked")
        return 0

    monkeypatch.setattr(check, "turn", turn)
    monkeypatch.setattr(check, "_check", judged)
    monkeypatch.setattr(check, "_until_red", judged)
    monkeypatch.setattr(check, "_report", lambda _: 0)
    monkeypatch.setattr(check, "changed", list)
    for quiet in ("tidy", "fetch_seconds", "_keep_seconds"):
        monkeypatch.setattr(check, quiet, lambda *_: None)
    monkeypatch.setattr(check, "said_for", lambda *_: "Ticks: none")
    monkeypatch.setattr(check, "_quick", lambda: 0)
    monkeypatch.setattr(check, "ship", lambda *said: said[4]([]))
    monkeypatch.setenv("KESTREL2_TITLE", "")
    monkeypatch.setenv("KESTREL2_BODY", "")
    assert check.main(asked) == 0
    assert held == ["taken", "checked", "freed"]


def test_never_more_than_three_turns_whatever_is_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "9")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    with check.turn(), check.turn(), check.turn():
        assert len(list((tmp_path / "check-turns").iterdir())) == 3
        fourth = threading.Thread(target=lambda: check.turn().__enter__(), daemon=True)
        monkeypatch.setattr(check, "WAIT_SECONDS", 0.01)
        fourth.start()
        fourth.join(0.3)
        assert fourth.is_alive(), "a fourth check ran beside three"
    fourth.join(5)


def test_on_github_nothing_waits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KESTREL_CHECK_TURNS", raising=False)
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    monkeypatch.setenv("CI", "true")
    with check.turn(), check.turn(), check.turn(), check.turn():
        assert not (tmp_path / "check-turns").exists()


def test_on_the_pc_a_check_takes_a_turn_though_nobody_set_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("KESTREL_CHECK_TURNS", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    with check.turn():
        assert len(list((tmp_path / "check-turns").iterdir())) == 1


@pytest.mark.parametrize(("ci", "workers"), [("", 3), ("true", None)])
def test_three_workers_on_the_pc_and_xdists_own_count_on_github(
    ci: str, workers: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CI", ci)
    assert conftest.pytest_xdist_auto_num_workers() == workers


def test_a_turn_left_by_a_check_that_died_is_freed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL_CHECK_TURNS", "1")
    monkeypatch.setenv("KESTREL_CHECK_TURNS_IN", str(tmp_path))
    gone = subprocess.run(  # noqa: S603 - this python, a fixed one-liner
        [sys.executable, "-c", "import os; print(os.getpid())"],
        capture_output=True,
        text=True,
        check=True,
    )
    (tmp_path / "check-turns").mkdir()
    (tmp_path / "check-turns" / "turn-0").write_text(gone.stdout.strip(), encoding="utf-8")
    took = threading.Thread(target=lambda: check.turn().__enter__(), daemon=True)
    took.start()
    took.join(5)
    assert not took.is_alive(), "a dead check's turn was never freed"


#: Seconds each unit file took in GitHub's check on 29 Nov: a fixed input to the balance below,
#: no longer a table check.py reads. A file not named weighs its size, as check.py weighs it.
MEASURED = {
    "test_lab_ladder.py": 159, "test_lab_ladder_pool.py": 124,
    "test_lab_rung_known_answer_noise.py": 110, "test_lab_rung_known_answer.py": 107,
    "test_simcity_incidents.py": 101, "test_lab_ladder_epon.py": 85, "test_simcity.py": 50,
    "test_lab_shuffle.py": 43, "test_lab_tape.py": 33,
    "test_lab_ladder_known_answer.py": 31, "test_command.py": 31, "test_lab_rung_registry.py": 26,
    "test_lab_verdict.py": 21, "test_lab_ladder_sets.py": 19, "test_lab_rung_golden.py": 17,
    "test_lab_ladder_spec.py": 17, "test_lab_tune.py": 16, "test_lab_variants.py": 12,
}  # fmt: skip

#: the unit step's shares in GitHub's check (.github/workflows/check.yml)
SHARES = 8


def _unit_files() -> list[str]:
    return sorted(
        f.relative_to(check.ROOT).as_posix() for f in (check.ROOT / "tests/unit").glob("test_*.py")
    )


def _shares(weights: dict[str, float], parts: int) -> list[list[str]]:
    return [
        [a for a in check.shard([check.UNIT_DIR], part, parts, weights) if a.startswith("tests/")]
        for part in range(1, parts + 1)
    ]


def _took(arg: str, seen: Mapping[str, float]) -> float:
    """A share's argument in seconds: a whole file's, or one test's part of a split file's."""
    path, split, _ = arg.partition("::")
    whole = seen.get(Path(path).name, (check.ROOT / path).stat().st_size / 20_000)
    return whole / len(check._tests(path)) if split else whole


def test_no_unit_share_runs_a_quarter_over_the_mean_on_the_measured_seconds() -> None:
    shares = _shares(dict(MEASURED), SHARES)
    loads = [sum(_took(a, MEASURED) for a in share) for share in shares]
    mean = sum(loads) / len(loads)
    assert max(loads) <= mean * 1.25, f"shares' measured seconds {[round(x) for x in loads]}"


def test_no_share_holds_more_than_the_mean_and_the_heaviest_file() -> None:
    files = _unit_files()
    heavy = Path(files[0]).name
    seen = {Path(f).name: 1.0 for f in files} | {heavy: 400.0}
    total, parts = sum(seen.values()), 8
    for share in _shares(seen, parts):
        assert sum(_took(a, seen) for a in share) <= total / parts + 400.0


def test_a_file_heavier_than_a_share_is_split_by_its_tests_so_no_share_runs_a_quarter_over_the_mean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Main on 20 Dec: one file's 899 measured seconds sat in one of sixteen shares, 245 s of
    wall against 92 s for the lightest, so that one share set the whole check's time."""
    unit = tmp_path / "tests" / "unit"
    unit.mkdir(parents=True)
    for n in range(8):
        (unit / f"test_light{n}.py").write_text("def test_a() -> None:\n    pass\n")
    heavy = [f"test_{i}" for i in range(8)]
    (unit / "test_heavy.py").write_text("".join(f"def {t}() -> None:\n    pass\n" for t in heavy))
    monkeypatch.setattr(check, "ROOT", tmp_path)
    seen = {f"test_light{n}.py": 10.0 for n in range(8)} | {"test_heavy.py": 800.0}
    shares = _shares(seen, 4)
    args = [a for share in shares for a in share]
    assert "tests/unit/test_heavy.py" not in args, "the heavy file was handed whole to one share"
    assert sorted(a for a in args if "::" in a) == sorted(
        f"tests/unit/test_heavy.py::{t}" for t in heavy
    ), "each of the heavy file's tests is in exactly one share"
    assert sorted(a for a in args if "light" in a) == [
        f"tests/unit/test_light{n}.py" for n in range(8)
    ], "a light file stays whole, in one share"

    def took(arg: str) -> float:
        return 800.0 / len(heavy) if "::" in arg else seen[Path(arg).name]

    loads = [sum(map(took, share)) for share in shares]
    assert max(loads) <= sum(loads) / len(loads) * 1.25, f"shares' seconds {loads}"
    ran: list[tuple[str, int, float]] = []
    monkeypatch.setattr(check, "run", lambda name, _: (name, 0, 0.0))
    check._steps([("unit", [a for a in args if "::" in a])], ran)
    assert ran, "a share that opens with one test's name runs, never ABSENT"


def test_a_split_files_tests_weigh_their_own_measured_seconds_and_none_is_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-393: main on 21 Dec gave a 62 s test and a 1 s one of the same file the same weight, so
    shares of one size on paper took 84 to 349 s. Each long test weighs its own seconds; the rest
    share what is left; a kept name whose test has gone hands out nothing."""
    unit = tmp_path / "tests" / "unit"
    unit.mkdir(parents=True)
    names = [f"test_{i}" for i in range(6)]
    (unit / "test_heavy.py").write_text("".join(f"def {t}() -> None:\n    pass\n" for t in names))
    monkeypatch.setattr(check, "ROOT", tmp_path)
    own = {"test_heavy.py::test_0": 60.0, "test_heavy.py::test_1": 50.0}
    seen = {"test_heavy.py": 118.0, **own, "test_heavy.py::test_gone": 9.0}
    first, second = _shares(seen, 2)
    path = "tests/unit/test_heavy.py"
    assert sorted(first + second) == [f"{path}::{t}" for t in names], "a test lost or doubled"
    assert f"{path}::test_0" in first and f"{path}::test_1" in second, "the two long ones parted"
    assert len(second) == 5, f"the four short tests (2 s each) go to the lighter share: {second}"
    for report in ("", str(tmp_path / "seconds.json")):  # his PC sets none; GitHub's step does
        monkeypatch.setenv("KESTREL2_SECONDS_OUT", report)
        command = check.shard(["pytest", check.UNIT_DIR, "-n", "auto"], 1, 2, seen)
        at = command.index("--dist")
        assert command[at + 1] == "worksteal", "a share's idle workers take waiting tests"
        assert command[at + 2 :] == ([f"--junitxml={report}.xml"] if report else [])


def test_every_file_lands_in_exactly_one_share_across_parts() -> None:
    seen = {Path(f).name: float(i % 7 + 1) for i, f in enumerate(_unit_files())}
    for parts in (1, 2, 3, 8):
        got = [f for share in _shares(seen, parts) for f in share]
        assert sorted(got) == _unit_files(), f"{parts} shares: a file lost or doubled"


def test_every_test_pytest_collects_is_one_a_split_files_shares_hand_out() -> None:
    """RB-393, nothing is dropped for speed: a split file's shares hand out the tests check.py
    reads by name. They are pytest's own list, file by file, so a test it could not see (made in
    a loop, brought in from another file) is red here, never run in no share."""
    command = [sys.executable, "-m", "pytest", "tests/unit", "--collect-only", "-n0"]
    command += ["-o", "addopts=", "-q"]
    said = subprocess.run(command, cwd=check.ROOT, capture_output=True, text=True, check=True)  # noqa: S603
    collected = {ln.partition("[")[0] for ln in said.stdout.splitlines() if "::" in ln}
    assert len(collected) > 1000, f"pytest listed {len(collected)} tests: {said.stdout[-300:]}"
    named = [t for f in _unit_files() for t in check._tests(f)]
    assert len(named) == len(set(named)), "a test named twice"
    assert set(named) == collected, f"differ: {sorted(set(named) ^ collected)}"


def _gate(monkeypatch: pytest.MonkeyPatch, paths: list[str]) -> list[str]:
    """Every unit test a pull request of these changed paths runs on GitHub, all shares together,
    through check.py's own command line; a whole file is its tests."""
    monkeypatch.setenv("GITHUB_BASE_REF", "main")
    monkeypatch.delenv("KESTREL2_SECONDS_OUT", raising=False)
    monkeypatch.setattr(check, "changed", lambda *_: paths)
    return _ran(monkeypatch)


def _ran(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every unit test the shares run once --plan, GitHub's first job, has told them its choice."""
    said, asked = io.StringIO(), list[check.Step]()
    with contextlib.redirect_stdout(said):
        assert check.main(["--plan"]) == 0
    told = dict(x.split("=", 1) for x in said.getvalue().splitlines() if "=" in x)
    monkeypatch.setenv("KESTREL2_TESTS", told["tests"])
    monkeypatch.setattr(check, "_steps", lambda steps, _: asked.extend(steps))
    for machine in json.loads(told["machines"]):
        if machine["step"] == "unit":
            check.main(["--only", "unit", "--shard", machine["shard"]])
    args = [a for _, command in asked for a in command if a.startswith("tests/")]
    return sorted(t for a in args for t in ([a] if "::" in a else check._tests(a)))


def _every_test() -> list[str]:
    return sorted(t for f in _unit_files() for t in check._tests(f))


def _landing(monkeypatch: pytest.MonkeyPatch, home: Path, green: str) -> None:
    """GitHub's check of a landing on main: no base branch, but main's last green commit."""
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    monkeypatch.setenv("KESTREL2_GREEN", green)
    (home / "main.json").write_text('{"test_a.py": 7.5, "test_b.py": 2.0}', encoding="utf-8")
    monkeypatch.setenv("KESTREL2_WEIGHTS", str(home))
    monkeypatch.setenv("KESTREL2_SECONDS_OUT", str(home / "out" / "seconds.json"))
    (home / "out").mkdir()


DOC = "docs/DECISIONS.md"


@pytest.mark.parametrize(
    ("green", "since", "whole"),
    [
        ("abc", [DOC], False),
        ("abc", [DOC, "desk/day.py"], True),
        ("abc", [], True),
        ("", [DOC], True),
    ],
)
def test_a_landing_of_docs_alone_since_mains_last_green_check_runs_their_readers_alone(
    green: str, since: list[str], whole: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """His 27 Dec "yes": a plan edit landing on main skips the unit tests that do not read it. It
    is measured from main's last GREEN commit, so code landed since then unproven (its run red, or
    set aside for a newer one) still brings every test, and so does no green commit to go by."""
    _landing(monkeypatch, tmp_path, green)
    monkeypatch.setattr(
        check, "changed", lambda base=None: since if base == (green or None) else []
    )
    ran = _ran(monkeypatch)
    tests = {t.partition("::")[0] for t in ran}
    readers = set(check.changed_tests([DOC]))
    assert (ran == _every_test()) if whole else (readers <= tests and len(tests) < 50), tests


def test_a_docs_landing_hands_on_the_seconds_main_measured_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next run adds the shares' files up, so what was given is handed on from one share."""
    _landing(monkeypatch, tmp_path, "abc")
    kept = []
    for part in range(1, 17):
        check._keep_seconds(f"{part}/16", [])
        kept.append(json.loads((tmp_path / "out" / "seconds.json").read_text(encoding="utf-8")))
    assert kept == [{"test_a.py": 7.5, "test_b.py": 2.0}, *[{}] * 15]


@pytest.mark.parametrize("path", [".github/workflows/x.yml", "check.py", "tests/unit/conftest.py"])
def test_a_pull_request_runs_every_unit_test_even_when_none_is_named_for_the_changed_file(
    path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Premortem 1 (RB-393), a changed file whose tests are not selected: --changed finds none for
    these paths. What every test stands on brings every test, once; a module, what can read it
    (his 27 Dec "only test what was touched": test_check_affected.py)."""
    assert check.changed_tests([path]) == [], "the path must be one the inner loop misses"
    assert _gate(monkeypatch, [path]) == _every_test()


def test_no_kept_pass_and_no_stale_seconds_take_a_test_out_of_a_pull_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Premortem 2 (RB-393), a stale cached pass: with the changed file kept as passed here, and
    main's seconds naming a test long gone and weighing a split file's own at nothing, GitHub's
    shares still run each test once. Seconds order the tests; they never drop one."""
    files = _unit_files()
    passed = tmp_path / "passed.json"
    passed.write_text(json.dumps({files[0]: check.key(files[0])}), encoding="utf-8")
    monkeypatch.setattr(check, "PASSED", passed)
    heavy = Path(files[0]).name
    own = {t.removeprefix("tests/unit/"): 0.0 for t in check._tests(files[0])}
    stale = {heavy: 9000.0, **own, f"{heavy}::test_gone": 900.0, "test_gone.py": 900.0}
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "main.json").write_text(json.dumps(stale), encoding="utf-8")
    monkeypatch.setenv("KESTREL2_WEIGHTS", str(tmp_path / "weights"))
    assert _gate(monkeypatch, ["check.py"]) == _every_test()
    assert set(check._tests(files[0])) <= set(_gate(monkeypatch, [files[0]]))


@pytest.mark.parametrize("path", ["BUDGET.json", "pyproject.toml", "tests/unit/rows.csv"])
def test_a_changed_data_file_runs_every_unit_test_on_a_pull_request(
    path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Premortem 3 (RB-393), a test that depends on a data file: no import names one, so --changed
    cannot see its readers; one whose readers are not found brings every test (a row's or a
    manifest's are: test_check_affected.py)."""
    assert _gate(monkeypatch, [path]) == _every_test()
    assert _gate(monkeypatch, ["docs/PLAN.md", path]) == _every_test()


def test_the_measured_seconds_come_from_the_files_the_shards_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """One file per shard, merged from a folder; no folder means file size, said out loud."""
    (tmp_path / "unit-seconds-0").mkdir()
    (tmp_path / "unit-seconds-0" / "seconds.json").write_text(
        '{"test_a.py": 5.5}', encoding="utf-8"
    )
    (tmp_path / "unit-seconds-1").mkdir()
    both = '{"test_a.py": 1, "test_b.py": 7}'  # a split file is measured by two shares
    (tmp_path / "unit-seconds-1" / "seconds.json").write_text(both, encoding="utf-8")
    monkeypatch.setenv("KESTREL2_WEIGHTS", str(tmp_path))
    assert check.load_weights() == {"test_a.py": 6.5, "test_b.py": 7.0}
    monkeypatch.setenv("KESTREL2_WEIGHTS", str(tmp_path / "nothing"))
    assert check.load_weights() == {}
    assert "file size at 20 KB a second" in capsys.readouterr().out


def test_a_junit_report_becomes_seconds_per_file(tmp_path: Path) -> None:
    report = tmp_path / "r.xml"
    report.write_text(
        "<testsuites><testsuite>"
        '<testcase classname="tests.unit.test_a" name="t1" time="1.5"/>'
        '<testcase classname="tests.unit.test_a.TestK" name="t2" time="2.0"/>'
        '<testcase classname="tests.unit.test_b" name="t3" time="0.25"/>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    out = tmp_path / "seconds.json"
    check.write_seconds(report, out)
    assert json.loads(out.read_text(encoding="utf-8")) == {"test_a.py": 3.5, "test_b.py": 0.25}
    report.write_text(
        "<testsuites><testsuite>"
        '<testcase classname="tests.unit.test_a" name="t1[x-1]" time="4.0"/>'
        '<testcase classname="tests.unit.test_a" name="t1[y]" time="3.0"/>'
        '<testcase classname="tests.unit.test_a.TestK" name="t2" time="6.0"/>'
        '<testcase classname="tests.unit.test_a" name="t3" time="1.0"/>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    check.write_seconds(report, out)  # a long test is also named, its cases summed (RB-393)
    long = {"test_a.py::t1": 7.0, "test_a.py::TestK::t2": 6.0}
    assert json.loads(out.read_text(encoding="utf-8")) == {"test_a.py": 14.0, **long}


@pytest.mark.parametrize(("kept", "proof"), [("true", 1500.0), ("", 2.0)])
def test_a_proof_read_back_keeps_the_weight_of_the_run_that_made_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kept: str, proof: float
) -> None:
    """RB-975: on kept proofs the slow test looks light, and the next change of code, which makes
    them again, would get a share already full. Only the files that prove are held so."""
    board = "test_lab_judge_board_market"
    assert all((check.ROOT / "tests" / "unit" / name).is_file() for name in check.PROVES)
    cases = ((board, "t_proves", 2.0), (board, "t_new", 6.0), ("test_a", "t1", 3.0))
    rows = "".join(
        f'<testcase classname="tests.unit.{f}" name="{n}" time="{s}"/>' for f, n, s in cases
    )
    report, out = tmp_path / "r.xml", tmp_path / "seconds.json"
    report.write_text(f"<testsuite>{rows}</testsuite>", encoding="utf-8")
    was = {f"{board}.py": 1500.0, f"{board}.py::t_proves": 1500.0, "test_a.py::t1": 90.0}
    (tmp_path / "measured").mkdir()
    (tmp_path / "measured" / "main.json").write_text(json.dumps(was), encoding="utf-8")
    monkeypatch.setenv("KESTREL2_WEIGHTS", str(tmp_path / "measured"))
    monkeypatch.setenv("KESTREL2_PROOFS_KEPT", kept)
    check.write_seconds(report, out)
    told = json.loads(out.read_text(encoding="utf-8"))
    assert told[f"{board}.py"] == proof + 6.0 and told["test_a.py"] == 3.0
    assert told.get(f"{board}.py::t_proves") == (proof if kept else None)


def test_a_green_share_that_ran_no_pytest_writes_no_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plan-only share runs 0 reader files, so no junit report: it must not crash (#6292)."""
    out = tmp_path / "seconds.json"
    monkeypatch.setenv("KESTREL2_SECONDS_OUT", str(out))
    check._keep_seconds("2/16", [])
    assert not out.exists()


def test_the_workflow_runs_the_unit_step_in_sixteen_shares() -> None:
    """Every unit test is run in eight shares; a choice of them in as many as it weighs."""
    shares = [m["shard"] for m in check.machines(None, {}) if m["step"] == "unit"]
    assert shares == [f"{n}/8" for n in range(1, 9)], f"unit shares {shares}"


PLANTED = (
    "import time\n\n\ndef test_slow() -> None:\n    time.sleep(0.3)\n\n\n"
    "def test_slow_and_wrong() -> None:\n    time.sleep(0.3)\n    assert 1 == 2\n\n\n"
    "def test_quick() -> None:\n    pass\n"
    "\n\ndef test_unsets(monkeypatch: object) -> None:\n    time.sleep(0.3)\n"
    "    monkeypatch.delenv('CI', raising=False)\n"
)


@pytest.mark.parametrize("workers", ["0", "1"])
@pytest.mark.parametrize("ci", ["true", ""])
def test_a_test_over_the_ceiling_is_red_on_github_and_only_told_on_the_pc(
    ci: str, workers: str, tmp_path: Path
) -> None:
    """O655 (RB-566): the PC's load is not the test's fault; one that fails is red everywhere."""
    unit = tmp_path / "tests" / "unit"
    unit.mkdir(parents=True)
    own = (check.ROOT / "tests" / "unit" / "conftest.py").read_text(encoding="utf-8")
    (unit / "conftest.py").write_text(own, encoding="utf-8")
    (unit / "test_planted.py").write_text(PLANTED, encoding="utf-8")
    (tmp_path / "BUDGET.json").write_text('{"max_seconds_per_unit_test": 0.2}', encoding="utf-8")

    def ran(*asked: str) -> tuple[int, str]:
        command = [sys.executable, "-m", "pytest", "tests/unit", "-q", "-n", workers, *asked]
        done = subprocess.run(  # noqa: S603
            command,
            cwd=tmp_path,
            env={**os.environ, "CI": ci},
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout

    over = r"test_planted\.py::test_slow took [\d.]+ s, over the unit test ceiling of 0\.2 s"
    code, out = ran("-k", "not wrong")
    assert code == (1 if ci else 0), out
    assert len(re.findall(over, out)) == 1, out
    assert ran("-k", "unsets")[0] == (1 if ci else 0)  # a test that unsets CI escapes nothing
    code, out = ran("-k", "wrong")
    assert code == 1 and "assert 1 == 2" in out, out


def test_a_passed_unit_file_whose_reads_are_unchanged_is_not_run_again_and_a_failed_one_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check, "ROOT", tmp_path)
    (tmp_path / "lab").mkdir()
    (tmp_path / "tests" / "unit").mkdir(parents=True)
    beta, alpha = "tests/unit/test_lab_beta.py", "tests/unit/test_lab_alpha.py"
    for path, text in [
        ("lab/__init__.py", ""),
        ("lab/alpha.py", "X = 1\n"),
        ("lab/beta.py", "from lab import alpha\n\nY = alpha.X\n"),
        ("tests/unit/conftest.py", ""),
        ("pyproject.toml", "[tool.pytest.ini_options]\n"),
        (beta, "from lab.beta import Y\n\n\ndef test_y() -> None:\n    assert Y == 1\n"),
        (alpha, "from lab.alpha import X\n\n\ndef test_x() -> None:\n    assert X == 2\n"),
    ]:
        (tmp_path / path).write_text(text, encoding="utf-8")
    report = tmp_path / "r.xml"
    report.write_text(
        "<testsuites><testsuite>"
        '<testcase classname="tests.unit.test_lab_beta" name="test_y" time="0.1"/>'
        '<testcase classname="tests.unit.test_lab_alpha" name="test_x" time="0.1">'
        '<failure message="assert 1 == 2"/></testcase>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    kept = check.keep(report, {alpha: check.key(alpha)})
    assert kept == {beta: check.key(beta)}  # a failed file is forgotten, never kept
    changed, unit = ["lab/beta.py", "lab/alpha.py"], check.CHANGED_UNIT
    assert check.changed_steps(changed, kept)[-1] == ("unit", [*unit, alpha])
    assert check.changed_steps(changed, {})[-1] == ("unit", [*unit, beta, alpha])
    for path, text in [
        ("lab/alpha.py", "X = 2\n"),  # read by beta through lab/beta.py
        ("tests/unit/conftest.py", "# changed\n"),
        ("pyproject.toml", "[tool.pytest.ini_options]\naddopts = '-q'\n"),
        (beta, "from lab.beta import Y\n\n\ndef test_y() -> None:\n    assert Y\n"),
    ]:
        kept = {beta: check.key(beta)}
        (tmp_path / path).write_text(text, encoding="utf-8")
        assert check.changed_steps(["lab/beta.py"], kept)[-1] == ("unit", [*unit, beta]), path


def _planted(monkeypatch: pytest.MonkeyPatch, root: Path, codes: dict[str, int]) -> list[str]:
    """The four local steps with planted answers; the names of those that ran are returned."""
    ran: list[str] = []

    def answers(name: str, _command: list[str]) -> tuple[str, int, float]:
        ran.append(name)
        return name, codes.get(name, 0), 0.0

    unit = ("unit", ["pytest", "-q", "tests/unit/test_book.py"])
    monkeypatch.setattr(check, "ROOT", root)
    monkeypatch.setattr(check, "changed", lambda: ["desk/book.py"])
    monkeypatch.setattr(check, "fetch_seconds", lambda: None)
    monkeypatch.setattr(check, "changed_steps", lambda *_: [*check.FAST, unit])
    monkeypatch.setattr(check, "run", answers)
    (root / "tests" / "unit").mkdir(parents=True)
    (root / "tests" / "guards").mkdir()
    (root / "tests" / "unit" / "test_book.py").touch()
    return ran


@pytest.mark.parametrize(
    ("red", "ran"),
    [("lint", ["format", "lint"]), ("guards", ["format", "lint", "guards"])],
)
def test_the_local_check_ends_at_its_first_red_and_stays_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, red: str, ran: list[str]
) -> None:
    """RB-559: a lint red ran the guards and the unit tests too, 211 minutes in two days."""
    seen = _planted(monkeypatch, tmp_path, {red: 1})
    assert check.main(["--changed"]) == 1
    assert seen == ran


def test_the_whole_check_runs_every_step_past_a_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub's gate and a person's whole run still say everything that is wrong."""
    seen = _planted(monkeypatch, tmp_path, {"lint": 1})
    monkeypatch.setattr(check, "FULL", check.changed_steps([], None))
    monkeypatch.delenv("KESTREL_CHECK_TURNS", raising=False)
    assert check.main([]) == 1
    assert seen == ["format", "lint", "guards", "unit"]


def test_the_changed_files_are_put_in_format_first_and_no_other_file_is_touched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-559: 72 of 248 local runs were red on format or lint; the check mends those itself."""
    _planted(monkeypatch, tmp_path, {})
    ugly = "import os\nx = {  'a':1 }\n"
    (tmp_path / "desk").mkdir()
    for name in ("book.py", "other.py"):
        (tmp_path / "desk" / name).write_text(ugly, encoding="utf-8")
    assert check.main(["--changed"]) == 0
    assert (tmp_path / "desk" / "book.py").read_text(encoding="utf-8") == 'x = {"a": 1}\n'
    assert (tmp_path / "desk" / "other.py").read_text(encoding="utf-8") == ugly


def _small_desk(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A desk of three modules, one read through another, and their tests."""
    files = {
        "desk/store_parts.py": "PART = 1\n",
        "desk/store.py": "from desk.store_parts import PART\n",
        "desk/apart.py": "APART = 1\n",
        "tests/unit/test_store_parts.py": "from desk import store_parts\n",
        "tests/unit/test_store_shelf.py": "from desk.store import PART\n",
        "tests/unit/test_store_heavy.py": "import desk.store\n",
        "tests/unit/test_apart.py": "from desk.apart import APART\n",
        "tests/unit/test_far.py": "from desk.store import PART\n",
        "tests/scenes/test_scenes.py": "from desk.store import PART\n",
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(check, "ROOT", root)
    monkeypatch.setattr(check, "lived", lambda _: False)
    monkeypatch.setattr(check, "main_seconds", lambda: {"test_store_heavy.py": 400.0})
    monkeypatch.setattr(check, "IMPORTS", root / "imports.json")


def test_a_change_runs_the_tests_that_read_it_and_leaves_the_heavy_one_to_github_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-549: #6619 changed store_parts and failed test_store_shelf, a file no name led to and
    0.1 s long; and one test file of 400 s is not what a push waits for."""
    _small_desk(tmp_path, monkeypatch)
    run, left = check.reached(["desk/store_parts.py"], check.main_seconds())
    assert run == ["tests/unit/test_store_parts.py", "tests/unit/test_store_shelf.py"]
    assert left == ["tests/unit/test_store_heavy.py"]
    unit = dict(check.changed_steps(["desk/store_parts.py"]))["unit"]
    assert "tests/unit/test_store_heavy.py" not in unit
    assert "tests/unit/test_far.py" not in unit, "every reader of a hub module is run"
    assert "left to GitHub" in capsys.readouterr().out


def test_a_heavy_test_file_the_change_touches_still_runs_its_new_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The change's own test is never left to GitHub, however long the rest of its file takes."""
    _small_desk(tmp_path, monkeypatch)
    monkeypatch.setattr(check, "_git", lambda *_: ["base"])
    monkeypatch.setattr(check, "new_tests", lambda paths, base: [f"{paths[0]}::test_{base}"])
    run, left = check.reached(
        ["desk/apart.py", "tests/unit/test_store_heavy.py"], check.main_seconds()
    )
    assert run == ["tests/unit/test_apart.py", "tests/unit/test_store_heavy.py::test_base"]
    assert left == ["tests/unit/test_store_heavy.py"]


def test_a_ship_runs_the_guards_and_its_own_tests_and_leaves_the_rest_to_github(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-926: --ship took 45 of 121 builder hours on 26 Dec, on steps GitHub runs again."""
    _small_desk(tmp_path, monkeypatch)
    own = "tests/unit/test_apart.py"
    assert check.ship_steps(code := ["desk/store_parts.py", "desk/apart.py", own], None) == [
        ("added types", ["mypy", *code]),
        *check.FAST,
        ("unit", [*check.CHANGED_UNIT, own]),
    ]
    for path in ("manifest/money.toml", "docs/lanes/money.md"):
        assert check.ship_steps([path]) == check.FAST, f"{path} brings a step GitHub runs"
    lane = dict(check.changed_steps(["desk/store_parts.py"]))["unit"]  # --changed is as it was
    assert "tests/unit/test_store_shelf.py" in lane


def _said(seen: list[str]) -> int:
    seen += [os.environ["KESTREL2_TITLE"], os.environ["KESTREL2_BODY"]]
    return 0


def test_the_title_a_ship_is_about_to_commit_is_the_guards_to_judge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-549: #6555, #6616 and #6666 were a third fix the guards could not see: the check runs
    before the commit, and the guard read only the subjects of commits, and no Ticks line."""
    seen: list[str] = []
    monkeypatch.setenv("KESTREL2_TITLE", "")
    monkeypatch.setenv("KESTREL2_BODY", "")
    monkeypatch.setattr(check, "changed", lambda: ["docs/lanes/paper.md"])
    monkeypatch.setattr(check, "tidy", lambda _: None)
    monkeypatch.setattr(check, "fetch_seconds", lambda: None)
    monkeypatch.setattr(check, "ship", lambda *_: _said(seen))
    asked = ["--ship", "fix(paper): a third", "--claim", "*", "--ticks", "paper-x"]
    assert check.main(asked) == 0
    assert seen == ["fix(paper): a third", "fix(paper): a third\n\nTicks: paper-x\n"]


def test_a_changed_import_is_read_again_and_an_unchanged_file_is_not_parsed_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file's imports are kept under its bytes: a change of them is never hidden by the keep."""
    _small_desk(tmp_path, monkeypatch)
    monkeypatch.setattr(check, "_KNOWN", {})
    apart = tmp_path / "tests" / "unit" / "test_apart.py"
    assert "desk/apart.py" in check._reads("tests/unit/test_apart.py")
    apart.write_text("import desk.store\n", encoding="utf-8")
    assert "desk/store_parts.py" in check._reads("tests/unit/test_apart.py")
    check._keep_imports()
    monkeypatch.setattr(check, "_KNOWN", {})
    monkeypatch.setattr(ast, "parse", lambda _: pytest.fail("parsed again"))
    assert "desk/store_parts.py" in check._reads("tests/unit/test_apart.py")


def _change(root: Path, test: str) -> tuple[list[str], str]:
    """A desk of one module: main's code, then a change of it and its test; paths and the base."""

    def git(*args: str) -> str:
        command = ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args]
        done = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)  # noqa: S603
        return done.stdout.strip()

    taught = "from desk.fee import fee\n"
    files = {"desk/__init__.py": "", "desk/fee.py": "def fee(n: int) -> int:\n    return n\n"}
    files |= {"conftest.py": "", "tests/unit/test_fee.py": taught}
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    (root / "pytest.ini").write_text("[pytest]\npythonpath = .\n", encoding="utf-8")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "main")
    (root / "desk" / "fee.py").write_text("def fee(n: int) -> int:\n    return max(n, 0)\n")
    (root / "tests" / "unit" / "test_fee.py").write_text(taught + test)
    return ["desk/fee.py", "tests/unit/test_fee.py"], git("rev-parse", "HEAD")


PINS = "def test_a_fee_is_the_same() -> None:\n    assert fee(3) == 3\n"
FAILS = "def test_a_fee_is_never_under_nothing() -> None:\n    assert fee(-3) == 0\n"


def test_a_change_whose_new_tests_all_pass_on_the_old_code_is_not_shipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-642: 12 of 40 findings that sent work back on 22 Dec were a test that cannot fail."""
    paths, base = _change(tmp_path, PINS)
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "_kept", dict)
    monkeypatch.setattr(check, "ship_steps", lambda *_: [])
    did: list[list[str]] = []
    with pytest.raises(SystemExit, match="test_a_fee_is_the_same"):
        check.ship(
            "fix(desk): t",
            ["*"],
            paths,
            "Ticks: x",
            lambda _: 0,
            did.append,
            "b",
            lambda title, changed: check.seen_failing(title, changed, base),
        )
    assert did == [], "something was committed or pushed for a refused change"


def test_a_new_test_red_on_the_old_code_ships_and_one_that_pins_the_old_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The blind reader is told which new tests prove nothing of the change by themselves."""
    paths, base = _change(tmp_path, PINS + FAILS)
    monkeypatch.setattr(check, "ROOT", tmp_path)
    (line,) = check.seen_failing("fix: t", paths, base)
    assert "::test_a_fee_is_the_same" in line
    assert "never_under_nothing" not in line


def test_a_change_with_no_code_or_no_new_test_is_asked_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A change of tests alone, or of code alone, has nothing to be seen failing here."""
    paths, base = _change(tmp_path, PINS)
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert check.seen_failing("fix: t", paths[1:], base) == []
    assert check.seen_failing("fix: t", paths[:1], base) == []


CASES = (
    "import pytest\n\n\n@pytest.mark.parametrize('n', [3, -3])\n"
    "def test_a_fee_of_each(n: int) -> None:\n    assert fee(n) == max(n, 0)\n"
)


def test_a_test_with_one_case_red_on_the_old_code_counts_as_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fix that adds the failing case to a table of cases is seen failing, not refused."""
    paths, base = _change(tmp_path, CASES)
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert check.seen_failing("fix: t", paths, base) == []


def test_a_refactor_whose_tests_pass_on_the_old_code_ships_with_them_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A change of no behaviour has no test that could be red before it."""
    paths, base = _change(tmp_path, PINS)
    monkeypatch.setattr(check, "ROOT", tmp_path)
    (line,) = check.seen_failing("refactor(desk): t", paths, base)
    assert "::test_a_fee_is_the_same" in line


def test_a_test_that_hangs_on_the_old_code_is_red_there_and_its_run_is_ended(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fix of a deadlock brings a test that never ends without it: the ship must not wait."""
    hangs = "def test_a_fee_comes() -> None:\n    while fee(-3) != 0:\n        pass\n"
    paths, base = _change(tmp_path, hangs)
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "OLD_CODE_SECONDS", 5)
    assert check.never_red(paths, base) == ([], 1)
