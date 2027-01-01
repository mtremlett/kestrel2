"""THE CHECK ON GITHUB IS THE ONE CHECK, SPLIT, NEVER THINNED.

GitHub runs the steps of `python check.py` side by side, the unit tests in shares, and its
job named "check" (the one main's rules require) is green only when every step passed.
These guards hold the workflow to check.py: a step dropped from the list, a share of the
unit tests missing, or a "check" that could be green without its steps, is red here.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "check.yml"
#: The one form the list of machines takes: check.py's own, written once by the run's first job.
LISTED = """      matrix:
        include: ${{ fromJSON(needs.weights.outputs.machines) }}
    steps:
"""
Machines = list[dict[str, str]]
#: What a machine runs, word for word: each step its entry names, and one red step is its red.
SHARE = "${{ matrix.shard && format('--shard {0}', matrix.shard) || '' }}"
LOOP = f"""        run: |
          rc=0
          for step in ${{{{ matrix.step }}}}; do
            python check.py --only "$step" {SHARE} || rc=1
          done
          exit "$rc"
"""


def _check_py() -> ModuleType:
    spec = importlib.util.spec_from_file_location("the_check", ROOT / "check.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _job(name: str) -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    found = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", text, re.MULTILINE | re.DOTALL)
    assert found, f"the workflow has no job {name!r}"
    return found[1]


def _lists() -> list[Machines]:
    """Every list of machines check.py can ask for: the whole run's, and one for each weight a
    choice can have."""
    check = _check_py()
    one = ["tests/unit/test_check.py"]
    seconds = [0.0, *(check.ONE_SHARE * n + 1 for n in range(12))]
    return [check.machines(None, {}), *(check.machines(one, {one[0][11:]: s}) for s in seconds)]


def _short_of(listed: Machines, full: list[str]) -> list[str]:
    """What a list of machines leaves out or runs twice."""
    named = [n for m in listed if m["step"] != "unit" for n in m["step"].split()]
    shares = [m["shard"] for m in listed if m["step"] == "unit"]
    whole = [f"{n}/{len(shares)}" for n in range(1, len(shares) + 1)]
    short = sorted(named) != sorted(n for n in full if n != "unit")
    odd = any("shard" in m for m in listed if m["step"] != "unit")
    return ["steps"] * (short or odd) + ["shares"] * (not shares or shares != whole)


def test_github_runs_every_step_of_the_full_check() -> None:
    """Whatever the change, each step of check.py's list runs once, and the unit shares are 1 to N
    with no gap and never none."""
    job, full = _job("step"), [name for name, _ in _check_py().FULL]
    assert job.count(LISTED) == 1 and "exclude:" not in job, "the machines are not check.py's list"
    for listed in _lists():
        assert _short_of(listed, full) == [], listed
        for planted, said in ((listed[1:], "steps"), (listed[:-1], "shares")):
            assert _short_of(planted, full) == [said], f"not seen: {said} left out of {listed}"
    assert job.count(LOOP) == 1 and job.count('check.py --only "') == 1
    assert "fail-fast: false" in _job("step")


def _machines(text: str, listed: Machines) -> int:
    """How many machines one run of this workflow asks for: its jobs, and each entry of `step`."""
    jobs = re.findall(r"^  ([\w-]+):$", text.split("\njobs:\n")[1], re.MULTILINE)
    return len(jobs) - jobs.count("step") + len(listed)


def test_one_run_asks_for_at_most_twelve_machines() -> None:
    """GitHub gives the desk about 20 machines at once and one run asked for 24, each some 18 s of
    setting up: on 27 Dec the shares waited up to 7 minutes for a machine (O812 6.2 item 4)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    asked = [_machines(text, listed) for listed in _lists()]
    assert max(asked) <= 12, f"one run asks for {max(asked)} machines"
    assert min(asked) == 6, f"a small change asks for {min(asked)} machines, not two steps and one"
    planted = text + "\n  another:\n    runs-on: ubuntu-latest\n"
    assert _machines(planted, _lists()[0]) == asked[0] + 1, "a job of its own is not counted"


def test_the_shares_hold_every_unit_test_file_exactly_once() -> None:
    check = _check_py()
    every = sorted(
        f.relative_to(ROOT).as_posix() for f in (ROOT / "tests" / "unit").glob("test_*.py")
    )
    for parts in (1, 2, 3, 5, 8):
        got = [
            a
            for i in range(1, parts + 1)
            for a in check.shard(["pytest", "tests/unit", "-q"], i, parts)
            if a.startswith("tests/")
        ]
        assert sorted(got) == every, f"{parts} shares do not hold every unit test file exactly once"


#: The whole of what gives a rung's proof back and keeps one, word for word: any other form is red.
PROOF_LINES = (
    "if: matrix.step == 'unit'\n        id: named\n        run: |\n"
    "          name=$(python -m lab.proof_alone)\n"
    '          echo "name=$name" >> "$GITHUB_OUTPUT"',
    "key: rung-proofs-${{ runner.os }}-py${{ steps.python.outputs.python-version }}-"
    "${{ steps.named.outputs.name }}",
    "if: matrix.step == 'unit' && github.event_name == 'push' && "
    "steps.proofs.outputs.cache-hit != 'true'\n        id: proved",
    "made=$(find /tmp/kestrel2_rung_proofs -maxdepth 1 -name '*.piece' 2>/dev/null | wc -l)",
    'rungs=$(python -c "from lab.judge_board import BOARD_RUNGS; print(len(BOARD_RUNGS))")',
    'if [ "$made" -ge "$rungs" ]; then echo "all=true" >> "$GITHUB_OUTPUT"; fi',
    "if: steps.proved.outputs.all == 'true'\n        uses: actions/cache/save@v4",
    "key: ${{ steps.proofs.outputs.cache-primary-key }}",
    "KESTREL2_PROOFS_KEPT: ${{ steps.proofs.outputs.cache-hit }}",
)


def _loose_proofs(job: str) -> list[str]:
    """How the kept rung proofs could excuse a proof of other code, each by name (RB-975)."""
    found = [f"changed or gone: {line}" for line in PROOF_LINES if job.count(line + "\n") != 1]
    found += ["a near name is given back"] * ("restore-keys" in job)
    return found + ["another cache step"] * (job.count("uses: actions/cache") != 2)


def test_kept_rung_proofs_are_only_ever_of_the_same_code() -> None:
    """A proof is taken from an earlier run only under the name the proof itself is made and fenced
    by (`lab.proof_alone`: every file its making can read, the libraries and Python), never a list
    typed here, and only a green main run that made every one keeps them; each way to loosen it is
    planted and named."""
    job = _job("step")
    assert _loose_proofs(job) == []
    planted = {
        "$(python -m lab.proof_alone)": "${{ hashFiles('lab/judge*.py') }}",
        "name=$(python -m lab.proof_alone)\n": "name=$(python -m lab.proof_alone) || true\n",
        "-${{ steps.named.outputs.name }}": "",
        "-py${{ steps.python.outputs.python-version }}": "",
        "rung-proofs-${{ runner.os }}": "rung-proofs",
        "        id: proofs\n": "        id: proofs\n        # restore-keys: rung-proofs-\n",
        "matrix.step == 'unit' && github.event_name == 'push' && steps.proofs": "steps.proofs",
        "cache-hit != 'true'\n": "cache-hit != 'true' || true\n",
        "if: steps.proved.outputs.all == 'true'": "if: always()",
        "steps.proofs.outputs.cache-primary-key": "github.sha",
        '"$made" -ge "$rungs"': '"$made" -ge 1',
        "print(len(BOARD_RUNGS))": "print(1)",
        "        uses: actions/cache/save@v4\n": "        uses: actions/cache@v4\n",
        "          KESTREL2_PROOFS_KEPT: ${{ steps.proofs.outputs.cache-hit }}\n": "",
    }
    for old, new in planted.items():
        assert job.count(old) == 1 and len(_loose_proofs(job.replace(old, new))) == 1, old


def test_the_required_check_is_green_only_when_every_step_is() -> None:
    job = _job("check")
    assert re.search(
        r"^    needs: \[weights, step\]$", job, re.MULTILINE
    ), "the check job must wait for the choice and every step"
    assert re.search(
        r"^    if: always\(\)$", job, re.MULTILINE
    ), "a failed step must still run the check, red"
    both = "${{ needs.weights.result }} ${{ needs.step.result }}"
    assert f'test "{both}" = "success success"' in job
    #: a list short of a step or of a share is red though every machine it asked for is green
    assert job.count("uses:") == 0 and job.count("continue-on-error") == 0
    asked = job.partition("          jq -en ")[2]
    assert "MACHINES: ${{ needs.weights.outputs.machines }}" in job
    assert " ".join(asked.split()) == (
        "'env.MACHINES | fromjson "
        '| ([.[] | select(.step != "unit") | .step | split(" ")[]] | sort) as $short '
        '| [.[] | select(.step == "unit") | .shard] as $unit | ($unit | length) as $n '
        '| $short == ["format", "guards", "lint", "scenes", "types"] '
        'and $n > 0 and $unit == [range(1; $n + 1) | "\\(.)/\\($n)"]\''
    )


def test_the_fast_check_runs_its_guards_on_every_core() -> None:
    """THE INNER LOOP STAYS QUICK (his 17 Dec: "the 'quick tests' are not quick"): the guards ran
    one at a time, near a minute of every fast check; on every core the same guards take 23 s."""
    steps = dict(_check_py().FAST)
    assert steps["guards"][-2:] == [
        "-n",
        "auto",
    ], f"the guards run one at a time: {steps['guards']}"


def test_a_changed_doc_runs_every_unit_test_that_reads_it() -> None:
    """A DOC'S READERS RUN WITH IT (his 17 Dec: "Plan-only changes skip the unit tests on GitHub,
    guarded so no unit test reads the docs"): the unit tests that read docs/<name>.md are its
    tests, as a module's are, so a plan-only change runs them and skips only the rest."""
    check, unit = _check_py(), ROOT / "tests" / "unit"
    for doc in ("PLAN.md", "DECISIONS.md", "STATUS.md"):
        readers = {
            f.relative_to(ROOT).as_posix()
            for f in unit.glob("test_*.py")
            if doc in f.read_text(encoding="utf-8")
        }
        got = set(check.changed_tests([f"docs/{doc}"]))
        assert readers <= got, f"docs/{doc}'s readers never run on its change: {readers - got}"
    plan = check.changed_tests(["docs/PLAN.md"])
    through = [f for f in unit.glob("test_*.py") if "plan_cards" in f.read_text(encoding="utf-8")]
    assert {f.relative_to(ROOT).as_posix() for f in through} <= set(plan), "a reader through render"
    assert (
        check.changed_tests(["docs/cards/data-lane/00001-data-x.md"]) == plan
    ), "a card is the plan's"
    assert "tests/unit/test_lab_promotion.py" in plan
    assert "tests/unit/test_keeper.py" not in check.changed_tests(["docs/PLAN.md"])


def test_only_a_change_of_docs_alone_is_plan_only() -> None:
    """On a pull request whose every path is a docs/*.md file, the unit step runs that change's
    readers and skips the other unit tests; any other path, or none, runs every unit test."""
    plan_only = _check_py().plan_only
    assert plan_only(["docs/PLAN.md"]) and plan_only(["docs/PLAN.md", "docs/DECISIONS.md"])
    assert plan_only(
        ["docs/PLAN.md", "docs/cards/data-lane/00001-data-x.md"]
    )  # O637: a card is a plan
    assert not plan_only(["docs/cards/x.md"]) and not plan_only(["docs/cards/data-lane/1-x.py"])
    for paths in ([], ["docs/PLAN.md", "desk/day.py"], ["CLAUDE.md"], ["docs/x/PLAN.md"]):
        assert not plan_only(paths), paths


def test_a_plan_only_pull_request_runs_every_reader_of_the_plan_and_only_those_unit_tests(
    tmp_path: Path,
) -> None:
    """THE PLAN-ONLY CHECK IS REAL ON GITHUB (O545 (4)): 17-19 Dec no unit share ever printed
    "plan-only change", because the workflow wrote its weights to measured/ inside the checkout
    and check.py counted that untracked file as a changed path (#6184: share 1 ran 4 min). The
    weights live outside the checkout; a PLAN-only branch is plan-only with them written; every
    unit test that reads docs/PLAN.md runs on share 1; guards and scenes (which read it too) run
    whole; any other path makes every unit test run."""
    step = _job("step")
    assert "KESTREL2_WEIGHTS: ${{ runner.temp }}/measured" in step, "weights inside the checkout"
    #: a landing, never a pull request, is measured from main's last green commit (his 27 Dec)
    told = "KESTREL2_GREEN: ${{ github.event_name == 'push' && needs.weights.outputs.green || '' }}"
    assert told in step and "green: ${{ steps.fetch.outputs.green }}" in _job("weights")
    first = _job("weights")
    assert told.replace("needs.weights.outputs", "steps.fetch.outputs") in first
    assert (
        "KESTREL2_WEIGHTS: ${{ runner.temp }}/measured" in first and '"$KESTREL2_WEIGHTS/' in first
    )
    assert step.count("KESTREL2_TESTS: ${{ needs.weights.outputs.tests }}\n") == 1
    made = re.findall(r"run: (mkdir .*)", step)
    assert made, "the step job writes the weights nowhere"
    for line in made:
        assert re.fullmatch(r'mkdir -p "\$RUNNER_TEMP/[^"]+" && .* > "\$RUNNER_TEMP/[^"]+"', line)
    check = _check_py()
    assert dict(check.FULL)["guards"][1] == "tests/guards" and "unit" not in dict(check.FAST)
    assert dict(check.FULL)["scenes"][1] == "tests/scenes"
    readers = sorted(
        f.relative_to(ROOT).as_posix()
        for f in (ROOT / "tests" / "unit").glob("test_*.py")
        if "PLAN.md" in f.read_text(encoding="utf-8")
    )
    assert readers and set(readers) <= set(check.changed_tests(["docs/PLAN.md"]))

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)  # noqa: S603, S607

    git("init", "-q")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "PLAN.md").write_text("a\n", encoding="utf-8")
    git("add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "main")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    (tmp_path / "docs" / "PLAN.md").write_text("b\n", encoding="utf-8")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "card")
    setattr(check, "ROOT", tmp_path)  # noqa: B010 - a loaded module, its root moved to the branch
    assert check.changed() == ["docs/PLAN.md"] and check.plan_only(check.changed())
    (tmp_path / "measured").mkdir()  # the old trap: one untracked file in the checkout
    (tmp_path / "measured" / "main.json").write_text("{}", encoding="utf-8")
    assert not check.plan_only(check.changed()), "an untracked file is a changed path"


def test_changed_runs_only_the_tests_of_the_changed_modules() -> None:
    check = _check_py()
    changed = [
        "desk/keeper.py",  # its tests: test_keeper*.py
        "lab/folds.py",  # a lab module's: test_lab_folds*.py
        "tests/unit/test_paper.py",  # a changed test runs itself
        "docs/SCOREBOARD.md",  # a doc no unit test reads: none
        "desk/gone.py",  # deleted, or no test of its own: none
    ]
    got = check.changed_tests(changed)
    unit = ROOT / "tests" / "unit"
    want = {
        *(f.relative_to(ROOT).as_posix() for f in unit.glob("test_keeper*.py")),
        *(f.relative_to(ROOT).as_posix() for f in unit.glob("test_lab_folds*.py")),
        "tests/unit/test_paper.py",
    }
    assert set(got) == want and len(got) == len(want), got
    assert "tests/unit/test_lab_ladder.py" not in got  # an unchanged module's tests never run
    assert check.changed_tests(["docs/SCOREBOARD.md"]) == []
    steps = check.changed_steps(["desk/keeper.py"])
    assert [name for name, _ in steps] == [name for name, _ in check.FAST] + ["unit"]
    assert "tests/unit/test_keeper.py" in steps[-1][1] and "tests/unit" not in steps[-1][1]
    assert [name for name, _ in check.changed_steps(["docs/SCOREBOARD.md"])] == [
        name for name, _ in check.FAST
    ]


def test_a_change_to_a_module_the_world_is_lived_on_runs_the_lived_world() -> None:
    """#5264 changed desk/broker.py and went red in test_simcity.py, which --changed never ran."""
    check = _check_py()
    world = "tests/unit/test_simcity.py"
    for module in ("broker", "book", "book_parts", "day_money", "kill", "simcity_world"):
        got = check.changed_tests([f"desk/{module}.py"])
        assert got.count(world) == 1, f"desk/{module}.py leaves the lived world unrun: {got}"
    for path in ("desk/quality.py", "lab/ladder.py", "docs/PLAN.md", "tests/unit/test_book.py"):
        assert world not in check.changed_tests([path]), f"{path} runs the lived world"


#: a session's own pull request text: what the runner's landing reads, Ticks first among it
BODY = "Ticks: money-x\nStatus: built\nScoreboard: MONEY +1\nDecisions: none\n"


def test_ship_refuses_a_path_outside_the_claim_and_a_red_fast_check() -> None:
    check = _check_py()
    claim = ["desk/keeper.py", "tests/unit/test_keeper*.py"]
    assert check.outside(["desk/keeper.py", "tests/unit/test_keeper_roll.py"], claim) == []
    assert check.outside(["desk/keeper.py", "desk/book.py"], claim) == ["desk/book.py"]
    did: list[list[str]] = []
    green, red = (lambda _steps: 0), (lambda _steps: 1)
    paths = ["desk/keeper.py"]
    assert check.ship("fix(keeper): x", claim, paths, BODY, green, did.append, "lane/x") == 0
    assert [c[:2] for c in did] == [
        ["git", "add"],
        ["git", "commit"],
        ["git", "push"],
        ["gh", "pr"],
    ]
    assert did[1][-2:] == ["--", "desk/keeper.py"]  # only the changed paths are committed
    did.clear()
    stray = [*paths, "desk/book.py"]
    assert check.ship("fix(keeper): x", claim, stray, BODY, green, did.append, "lane/x") == 1
    assert check.ship("fix(keeper): x", claim, paths, BODY, red, did.append, "lane/x") == 1
    assert did == []  # refused: nothing committed, pushed or opened


def test_a_unit_test_over_the_ceiling_fails_and_the_ceiling_only_falls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CI", "true")  # judged on GitHub, told on the PC (O655)
    spec = importlib.util.spec_from_file_location("unit_conftest", ROOT / "tests/unit/conftest.py")
    assert spec is not None and spec.loader is not None
    conftest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest)
    slow = pytest.TestReport("t::slow", ("t", 1, "slow"), {}, "passed", None, "call", [], 101.0)
    assert conftest.judged(slow, 100.0).outcome == "failed"
    assert "101.0 s, over the unit test ceiling of 100 s" in str(slow.longrepr)
    quick = pytest.TestReport("t::quick", ("t", 1, "quick"), {}, "passed", None, "call", [], 99.0)
    assert conftest.judged(quick, 100.0).outcome == "passed"
    main = subprocess.run(  # noqa: S603
        ["git", "show", "origin/main:BUDGET.json"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    was = json.loads(main).get("max_seconds_per_unit_test", float("inf"))
    assert was >= conftest.CEILING, f"the unit test ceiling rose: {was} -> {conftest.CEILING}"


def test_a_planted_test_that_hangs_is_named_in_the_log_before_its_job_is_cancelled(
    tmp_path: Path,
) -> None:
    """27 Dec, batch 8093: one unit share said nothing for eight minutes, was cancelled at its
    limit and named no test. Every stack is printed once a test outlives the unit ceiling."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    said = project["tool"]["pytest"]["ini_options"].get("faulthandler_timeout", 0)
    ceiling = json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8"))
    longest = max(map(int, re.findall(r"timeout-minutes: (\d+)", WORKFLOW.read_text("utf-8"))))
    assert ceiling["max_seconds_per_unit_test"] < said < longest * 60 / 2
    planted = tmp_path / "test_planted.py"
    planted.write_text("import time\ndef test_stuck():\n    time.sleep(1)\n", encoding="utf-8")
    ask = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--rootdir", str(tmp_path)]
    got = subprocess.run(  # noqa: S603
        [*ask, "-o", "faulthandler_timeout=0.2", str(planted)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert got.returncode == 0, "it names the test and ends nothing"
    assert re.search(r"test_planted\.py\W+line 3 in test_stuck", got.stdout + got.stderr)


def test_ship_opens_its_pr_with_the_sessions_body_and_no_label() -> None:
    check = _check_py()
    claim, paths, did = ["desk/keeper.py"], ["desk/keeper.py"], list[list[str]]()
    green = lambda _steps: 0  # noqa: E731 - a stand-in for the check
    assert check.ship("fix(keeper): x", claim, paths, BODY, green, did.append, "lane/x") == 0
    pr = did[-1]
    assert pr[:3] == ["gh", "pr", "create"] and "--label" not in pr  # the runner arms it
    body = pr[pr.index("--body") + 1]
    assert body.startswith("Claim: desk/keeper.py\n") and "Ticks: money-x" in body
    assert body.count("Claim:") == 1  # a body that names its Claim is not doubled
    assert (
        check.ship("t", claim, paths, "Claim: desk/keeper.py\n" + BODY, green, did.append, "lane/x")
        == 0
    )
    assert did[-1][did[-1].index("--body") + 1].count("Claim:") == 1
    did.clear()
    assert check.ship("t", claim, paths, "Status: built\n", green, did.append, "lane/x") == 1
    assert did == []  # no Ticks: line, so a landing could tick nothing: refused, nothing done


def test_ship_pushes_its_own_branch_without_u_and_names_it_as_the_head() -> None:
    check = _check_py()
    did: list[list[str]] = []
    paths = ["desk/keeper.py"]
    assert check.ship("t", paths, paths, BODY, lambda _s: 0, did.append, "lane/money-s1") == 0
    push, pr = did[2], did[3]
    assert push == ["git", "push", "origin", "HEAD:lane/money-s1"]  # never -u: the shared config
    assert pr[pr.index("--head") + 1] == "lane/money-s1"  # the PR names its branch, never guesses


def test_ship_without_a_body_file_opens_claim_title_and_the_ticks_line() -> None:
    check = _check_py()
    assert check.said_for("feat(x): y", None, "money-x", "") == "feat(x): y\n\nTicks: money-x\n"
    assert check.said_for("t", None, "", "money-env") == "t\n\nTicks: money-env\n"  # the runner's
    assert check.said_for("t", "own text", "money-x", "") == "own text"  # a body file wins
    assert "Ticks:" not in check.said_for("t", None, "", "")  # none named: ship then refuses
    did: list[list[str]] = []
    paths = ["desk/keeper.py"]
    said = check.said_for("feat(keeper): x", None, "money-x", "")
    assert check.ship("feat(keeper): x", paths, paths, said, lambda _s: 0, did.append, "b") == 0
    pr = did[-1]
    body = pr[pr.index("--body") + 1]
    assert body.startswith("Claim: desk/keeper.py\n") and "feat(keeper): x" in body
    assert "Ticks: money-x" in body and "--label" not in pr


def test_a_step_never_sees_the_setting_of_a_landing_on_main(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Main's check is given its last green commit and a pull request's is not, so a test that read
    it was green on every pull request and red on main (27 Dec 2026, #7935). A step runs the same
    on both: check.py keeps the setting to itself."""
    monkeypatch.setenv("KESTREL2_GREEN", "a-green-commit")
    monkeypatch.setenv("KESTREL2_WEIGHTS", "handed-on")
    seen: list[dict[str, str]] = []

    def started(*_: object, env: dict[str, str], **__: object) -> subprocess.CompletedProcess[str]:
        seen.append(env)
        return subprocess.CompletedProcess([], 0)

    monkeypatch.setattr(subprocess, "run", started)
    assert _check_py().run("unit", ["pytest", "tests/unit"])[1] == 0
    planted = dict(os.environ)  #: the breach: a step handed everything, as before
    assert ["KESTREL2_GREEN" in env for env in (*seen, planted)] == [False, True]
    assert seen[0]["KESTREL2_WEIGHTS"] == "handed-on"


GUARD_LIST = "tests/guards/guard_paths.list"


def _git(at: Path, *args: str) -> None:
    who = ["-c", "user.name=planted", "-c", "user.email=planted@example.invalid"]
    run = ["git", "-C", str(at), *who, *args]
    subprocess.run(run, check=True, capture_output=True)  # noqa: S603 - a planted repository


def _said_of(at: Path, patterns: str, changes: dict[str, str]) -> str:
    """The workflow's own guard step, run on a planted change to a planted repository."""
    script = _job("guards-cannot-be-loosened").split("run: |\n", 1)[1]
    script = script.replace("${{ github.base_ref }}", "main")
    (at / GUARD_LIST).parent.mkdir(parents=True)
    (at / GUARD_LIST).write_text(patterns, encoding="utf-8", newline="\n")
    _git(at, "init", "-q", "-b", "main")
    _git(at, "add", GUARD_LIST)
    _git(at, "commit", "-q", "-m", "base")
    _git(at, "remote", "add", "origin", ".")
    _git(at, "checkout", "-q", "-b", "planted")
    for name, text in changes.items():
        (at / name).parent.mkdir(parents=True, exist_ok=True)
        (at / name).write_text(text, encoding="utf-8", newline="\n")
        _git(at, "add", name)
    _git(at, "commit", "-q", "-m", "planted")
    git = Path(shutil.which("git") or "git")
    windows = git.parents[1] / "bin" / "bash.exe"  #: Git's own bash, never WSL's
    bash = str(windows) if windows.is_file() else "bash"
    ran = subprocess.run(  # noqa: S603 - the workflow's own step
        [bash, "-e", "-c", script], cwd=at, check=True, capture_output=True, text=True
    )
    return ran.stdout


def _unnamed(patterns: list[str], paths: list[str]) -> list[str]:
    """The paths no line of the guard list names."""
    return [path for path in paths if not any(re.search(p, path) for p in patterns)]


def test_the_guard_list_has_one_home_naming_every_guard_the_rulebook_names() -> None:
    patterns = (ROOT / GUARD_LIST).read_text(encoding="utf-8").splitlines()
    assert all(p.startswith("^") for p in patterns), "a blank or open line would match any path"
    for line in patterns:
        re.compile(line)  # one line grep cannot read fails the workflow's step for every change
    rule = re.search(r"\*\*A guard\*\* \((.*?)\)", (ROOT / "CLAUDE.md").read_text("utf-8"))
    assert rule
    paths = [*re.findall(r"`([^`]+)`", rule[1]), "pyproject.toml", GUARD_LIST]
    assert _unnamed(patterns, paths) == [], f"a guard is on no line of {GUARD_LIST}"
    planted = [p for p in patterns if "BUDGET" not in p]  #: the breach: a line taken off the list
    assert _unnamed(planted, paths) == ["BUDGET.json"]


@pytest.mark.parametrize(
    ("listed", "changes", "named"),
    [
        ("^planted/\n", {"planted/rule.py": "x\n"}, "planted/rule.py"),
        ("^check\\.py\n", {"check.py": "x\n", GUARD_LIST: "^nothing\n"}, "check.py"),
        ("^check\\.py\n", {"desk/paper.py": "x\n"}, ""),
    ],
    ids=["the-list-is-what-is-read", "a-line-taken-off-still-counts", "no-guard"],
)
def test_the_guard_step_names_what_the_one_list_says(
    tmp_path: Path, listed: str, changes: dict[str, str], named: str
) -> None:
    said = _said_of(tmp_path, listed, changes)
    if named:
        assert "TOUCHES A GUARD" in said and named in said.splitlines()
    else:
        assert "No guard touched." in said


@pytest.mark.parametrize(
    ("listed", "changes"),
    [
        ("^check\\.py\n", {"check.py": "x\n", GUARD_LIST: "^check\\.py\n^[\n"}),
        ("^[\n", {"check.py": "x\n", GUARD_LIST: "^check\\.py\n"}),
    ],
    ids=["in-the-change", "in-main"],
)
def test_an_unreadable_line_fails_the_guard_step_and_never_says_no_guard(
    tmp_path: Path, listed: str, changes: dict[str, str]
) -> None:
    planted = changes  #: the breach: a guard changed beside a line grep cannot read
    with pytest.raises(subprocess.CalledProcessError) as failed:
        _said_of(tmp_path, listed, planted)
    assert "No guard touched." not in failed.value.stdout
