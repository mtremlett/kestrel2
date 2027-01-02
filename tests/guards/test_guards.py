"""THE GUARDS. Every one of these fails loudly, and each is proven by breaking it.

These are the mechanical answers to the three things that wrecked the first desk:
sprawl (code in places nobody owns), bloat (code that only grows) and doom looping
(fixes on fixes, tests set aside, guards loosened to get green).

Nothing here reads the operator's machine, his data or a broker. The whole check runs
on a clean computer with no access to any of it, which is WHY a test cannot quietly
start depending on live state.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PRODUCT_DIRS = ("desk", "lab")
LAB_DIR = "lab"

#: a file named after the session that wrote it: k1803_dqtomb, k205_box
SESSION_NAME = re.compile(r"k\d")

#: The complete document set. A file outside it fails, so "a summary of what I did"
#: has nowhere to land. The first desk reached 728 documents this way.
ALLOWED_DOCS = {
    "README.md",
    "CLAUDE.md",
    "CANON.md",
    "docs/NORTH_STAR.md",
    "docs/SCENES.md",
    "docs/PLAN.md",
    "docs/STATUS.md",
    "docs/SCOREBOARD.md",
    "docs/ARCHITECTURE.md",
    "docs/DECISIONS.md",
    "docs/FAILURE_PATTERNS.md",
}


#: Assembled from pieces, never spelt out: a guard that names the thing it forbids
#: flags its own source, and the cure for that must never be a whole-file excuse.
MACHINE_MARKS = (
    "C:" + "\\",
    "C:" + "/",
    "/c/" + "Users",
    "PYTHON/" + "kestrel",
    "mt" + "rem",
)


def _product() -> list[Path]:
    return sorted(p for d in PRODUCT_DIRS for p in (ROOT / d).rglob("*.py"))


def _tests() -> list[Path]:
    return sorted((ROOT / "tests").rglob("*.py"))


def _lines(paths: list[Path]) -> int:
    return sum(len(p.read_bytes().splitlines()) for p in paths)


def _tracked() -> list[str]:
    out = subprocess.run(  # noqa: S603
        ["git", "ls-files"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in out.stdout.splitlines() if line]


def _budget() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8"))
    return data


def _read(path: str, at: str) -> str:
    """A file of the tree: from the commit `at` when given, else from the working tree."""
    if not at:
        return (ROOT / path).read_text(encoding="utf-8")
    return subprocess.run(  # noqa: S603
        ["git", "show", f"{at}:{path}"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def _fragments(at: str) -> list[str]:
    """Every file in manifest/, at the commit `at` when given, untracked ones too if not."""
    if not at:
        return sorted(p.name for p in (ROOT / "manifest").iterdir())
    names = subprocess.run(  # noqa: S603
        ["git", "ls-tree", "--name-only", f"{at}:manifest"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return sorted(names.split())


def manifest(at: str = "") -> dict[str, Any]:
    """THE ONE LOADER of the manifest: manifest.toml (packages, lanes, the package markers)
    and one manifest/<lane>.toml per lane holding only that lane's [modules]. It returns them
    merged, with `owner`, each lane module's lane: the file it sits in. It fails loudly on a
    file in manifest/ not named for a lane, a lane without its file, a fragment holding more
    than [modules], a lane module in manifest.toml, and a module listed twice."""
    data: dict[str, Any] = tomllib.loads(_read("manifest.toml", at))
    lanes, modules = data["lanes"], dict(data["modules"])
    owner: dict[str, str] = {}
    loose = sorted(m for m in modules if Path(m).name != "__init__.py")
    assert not loose, f"manifest.toml lists lane modules {loose}: move each to its lane's file"
    names = _fragments(at)
    want = sorted(f"{lane}.toml" for lane in lanes)
    assert names == want, f"manifest/ holds {names}; exactly one file per lane: {want}"
    for name in names:
        lane, part = name.removesuffix(".toml"), tomllib.loads(_read(f"manifest/{name}", at))
        assert set(part) == {"modules"}, f"manifest/{name} holds {sorted(part)}; only [modules]"
        twice = sorted(set(part["modules"]) & set(modules))
        assert not twice, f"manifest/{name} lists {twice}, listed already: one home each"
        modules |= part["modules"]
        owner |= dict.fromkeys(part["modules"], lane)
    return {**data, "modules": modules, "owner": owner}


# ---------------------------------------------------------------- bloat


def test_the_tree_is_inside_this_phases_ceiling() -> None:
    """BLOAT. The ceiling was agreed before the phase started, so no build negotiates room."""
    spec = _budget()
    phase = str(spec["phase"])
    phases = spec["phases"]
    assert isinstance(phases, dict)
    assert phase in phases, f"BUDGET.json phase {phase!r} is not one of {sorted(phases)}"
    ceiling = phases[phase]

    core = [p for p in _product() if p.relative_to(ROOT).parts[0] != LAB_DIR]
    lab = [p for p in _product() if p.relative_to(ROOT).parts[0] == LAB_DIR]

    assert _lines(core) <= ceiling["product_lines"], (
        f"desk/ is {_lines(core)} lines, ceiling {ceiling['product_lines']} for {phase}. "
        "Delete something or ask the operator to raise the ceiling on the pull request."
    )
    assert (
        _lines(lab) <= ceiling["lab_lines"]
    ), f"lab/ is {_lines(lab)} lines, ceiling {ceiling['lab_lines']} for {phase}."


def test_no_file_is_a_monolith() -> None:
    cap = int(_budget()["max_lines_per_file"])
    too_big = {
        str(p.relative_to(ROOT)): len(p.read_bytes().splitlines())
        for p in _product() + _tests()
        if len(p.read_bytes().splitlines()) > cap
    }
    assert not too_big, f"over {cap} lines: {too_big}. Split it; one file, one job."


def test_no_function_is_a_monolith() -> None:
    cap = int(_budget()["max_lines_per_function"])
    long_ones: dict[str, int] = {}
    for path in _product():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                span = (node.end_lineno or node.lineno) - node.lineno + 1
                if span > cap:
                    long_ones[f"{path.relative_to(ROOT)}::{node.name}"] = span
    assert not long_ones, f"functions over {cap} lines: {long_ones}"


def test_tests_never_outgrow_the_product() -> None:
    """The first desk had 400,000 lines of test against 438,000 of product, and 2,221
    of those tests were set aside as known failures. Tests are code we carry too.

    What grows one test per bug is the unit tests, so they are what is held to the
    product, from the first line. The guards and the seven scenes are fixed in number
    and change only with the operator's approval. Counting them too turned this guard
    red the moment the scenes were written before their code, as the canon requires.
    Ruled by the operator, 13 November 2026 (docs/DECISIONS.md)."""
    ratio = float(_budget()["unit_test_lines_per_product_line"])  #: his ruling, 13 Nov
    product, unit = _lines(_product()), _lines(sorted((ROOT / "tests" / "unit").rglob("*.py")))
    assert unit <= ratio * product, f"unit tests {unit} lines > {ratio} x product {product}"


def test_the_rulebooks_stay_short() -> None:
    """BLOAT, in the rules. CLAUDE.md and CANON.md each promise a limit, and the first desk
    shows what a promise in prose is worth: 56 lessons and 64 deny rules that nobody read.
    A new rule replaces or merges an old one, or becomes a check like this one."""
    caps: dict[str, int] = _budget()["max_lines_per_rulebook"]
    assert set(caps) == {
        "CLAUDE.md",
        "CANON.md",
        "docs/FAILURE_PATTERNS.md",
    }, f"the rulebooks capped: {sorted(caps)}"
    over = {
        name: lines
        for name, cap in caps.items()
        if (lines := len((ROOT / name).read_bytes().splitlines())) > cap
    }
    assert not over, (
        f"over their limits {caps}: {over}. Merge a rule into another, or make it a check; "
        "never delete one to make room."
    )


def _loaded_every_session(root: Path) -> dict[str, int]:
    """CLAUDE.md and each file it loads with an @ line, in bytes, line ends counted once."""
    book = (root / "CLAUDE.md").read_text(encoding="utf-8")
    names = ["CLAUDE.md", *re.findall(r"^@(\S+)", book, re.MULTILINE)]
    return {name: len((root / name).read_bytes().replace(b"\r\n", b"\n")) for name in names}


def test_what_every_session_loads_stays_small(tmp_path: Path) -> None:
    """The line cap above let one rulebook grow from 14 to 67 KB in five weeks, its lines only
    longer, and every session paid for it. What CLAUDE.md loads by itself is counted in bytes."""
    cap = int(_budget()["max_bytes_every_session_loads"])
    (tmp_path / "CLAUDE.md").write_text("@LONG.md\nshort\n", encoding="utf-8")
    (tmp_path / "LONG.md").write_text("x" * cap, encoding="utf-8")  # one line, over in bytes
    assert sum(_loaded_every_session(tmp_path).values()) > cap, "the planted long line was missed"
    size = _loaded_every_session(ROOT)
    assert sum(size.values()) <= cap, (
        f"every session loads {size}, over {cap} bytes in all: name a file where it is needed, "
        "never load it with an @ line"
    )


#: a number as written, thousands split by commas or underscores, or a fraction; never in a word
NUMBER = re.compile(r"(?<![\w.])\d+(?:[,_]\d{3})*(?:\.\d+)?(?![\w]|\.\d)")
#: where a limit is restated: the guards that enforce limits, and the rulebooks
RESTATED = ("tests/guards/*.py", "CLAUDE.md", "CANON.md", "docs/FAILURE_PATTERNS.md")


def _limits(value: Any) -> set[float]:
    """Every number in BUDGET.json past a day of the month (a date is none), and any fraction."""
    if isinstance(value, dict):
        return {n for v in value.values() for n in _limits(v)}
    if isinstance(value, list):
        return {n for v in value for n in _limits(v)}
    number = isinstance(value, int | float) and not isinstance(value, bool)
    return {float(value)} if number and (value > 31 or value != int(value)) else set()


def test_each_limit_has_one_home() -> None:
    """TWO HOMES FOR ONE LIMIT (failure pattern 8; design item 7, 'every limit has one home that
    pre-flight reads'). A ceiling copied into a guard or a rulebook stays behind when BUDGET.json
    changes, and the copy is what a session reads (the runner's 8914 pin did this, 27 Nov). A guard
    reads the number from BUDGET.json; a rulebook names the file, never the figure."""
    limits = _limits(_budget())
    copies = [
        f"{path.relative_to(ROOT).as_posix()}:{row}: {token}"
        for path in sorted({p for pattern in RESTATED for p in ROOT.glob(pattern)})
        for row, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        for token in NUMBER.findall(line)
        if float(token.replace(",", "").replace("_", "")) in limits
    ]
    assert not copies, f"BUDGET.json's limits written again outside it: {copies}"


# ---------------------------------------------------------------- sprawl


def test_every_module_is_registered_in_the__manifest() -> None:
    """SPRAWL. Register the module, then write it. 'No new file without a search and a
    removal' was prose on the first desk; here the check refuses the file."""
    listed = set(manifest()["modules"])
    actual = {str(p.relative_to(ROOT)).replace("\\", "/") for p in _product()}
    assert actual - listed == set(), (
        f"not in the manifest: {sorted(actual - listed)}. "
        "Add it and the one thing it owns to manifest/<lane>.toml, in the same change."
    )
    assert listed - actual == set(), f"in the manifest but absent: {sorted(listed - actual)}"


#: a fragment's name: a module cut by size, not by what it owns (failure pattern 6)
FRAGMENT = re.compile(r"_(?:parts?|more|extra|rest|bits|helpers?|misc|aux)\d*$|[a-z]\d$")


def _git_out(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_every_desk_module_has_one_owner_and_one_job() -> None:
    """SPRAWL, held by ownership, not a file count (his 'Yes, all of it', 27 Nov). Each desk/
    module is a row of one lane's manifest file, saying the one thing it owns; a module two
    lanes list fails the loader."""
    spec = manifest()
    unowned = sorted(
        name
        for name in (str(p.relative_to(ROOT)).replace("\\", "/") for p in _product())
        if name.startswith("desk/")
        and Path(name).name != "__init__.py"
        and not (spec["owner"].get(name) and str(spec["modules"].get(name, "")).strip())
    )
    assert not unowned, (
        f"desk/ modules with no lane or no stated job: {unowned}. Each is a row of "
        'manifest/<lane>.toml: "desk/x.py" = "the one thing it owns".'
    )


def test_no_fragment_names_are_added() -> None:
    """SPRAWL, by name. A module split off because its parent is full (`book_parts.py`,
    `orders_parts2.py`) owns no concept of its own. Those on main may only fall; a change may
    add none: name the new module for what it owns."""
    base = _git_out("merge-base", "HEAD", "origin/main").strip()
    was = set(_git_out("ls-tree", "-r", "--name-only", base, "--", *PRODUCT_DIRS).split())
    added = sorted(
        name
        for name in (str(p.relative_to(ROOT)).replace("\\", "/") for p in _product())
        if FRAGMENT.search(Path(name).stem) and name not in was
    )
    assert not added, (
        f"fragment names added: {added}. Name a module for the one thing it owns, never its "
        "parent's name plus a suffix (failure pattern 6)."
    )


def _imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_the_wall_holds() -> None:
    """SPRAWL. desk/ sees the standard library and nothing else; it may never import
    lab/. This is the exact leak that absorbed the first desk's clean core back into
    352,000 lines: its day runner was put OUTSIDE the walled folder."""
    packages = manifest()["packages"]
    assert isinstance(packages, dict)
    breaches: dict[str, set[str]] = {}
    for path in _product():
        package = path.relative_to(ROOT).parts[0]
        rules = packages[package]
        allowed = set(sys.stdlib_module_names) | {package}
        if "desk" in rules["may_import"]:
            allowed.add("desk")
        allowed |= set(rules["allowed_third_party"])
        outside = _imports(path) - allowed
        if outside:
            breaches[str(path.relative_to(ROOT))] = outside
    assert not breaches, (
        f"imports outside the wall: {breaches}. Either it belongs inside, or the "
        "manifest's allowed_third_party needs the operator's approval."
    )


def test_no_versioned_copies_and_no_session_named_files() -> None:
    """SPRAWL. _v2, _new, _fixed, backup, and files named after the session that wrote
    them. The first desk carried 1,218 test files named test_k<number>."""
    bad = [
        name
        for name in _tracked()
        if any(
            mark in Path(name).stem.lower()
            for mark in ("_v2", "_v3", "_new", "_old", "_fixed", "_backup", "_copy", "-copy")
        )
        or SESSION_NAME.match(Path(name).stem.lower())
    ]
    assert not bad, f"versioned or session-named: {bad}. Edit the original; git is the archive."


def _lane_docs() -> set[str]:
    """One document per lane the manifest knows, for its own decisions: docs/lanes/<lane>.md."""
    return {f"docs/lanes/{lane}.md" for lane in manifest()["lanes"]}


def test_the_document_set_is_fixed() -> None:
    allowed = ALLOWED_DOCS | _lane_docs()
    docs = {
        n
        for n in _tracked()
        if n.endswith(".md") and not n.startswith(("docs/archive/", "docs/cards/"))
    }
    assert docs <= allowed, (
        f"documents outside the fixed set: {sorted(docs - allowed)}. "
        "Findings go in docs/STATUS.md, decisions in docs/DECISIONS.md or the lane's own."
    )


def test_each_lane_document_is_read_whole() -> None:
    """BLOAT, in the documents. A lane's decisions are read by every session of the lane;
    past a size nobody reads them whole, and a decision nobody reads is not one. Full, the
    scribe folds the oldest settled entries into a summary; git keeps every word."""
    cap = int(_budget()["max_lines_per_lane_doc"])
    over = {
        name: lines
        for name in sorted(_lane_docs())
        if (path := ROOT / name).exists() and (lines := len(path.read_bytes().splitlines())) > cap
    }
    assert not over, f"lane documents over {cap} lines: {over}. Fold the oldest entries."


def test_no_data_is_committed() -> None:
    """This repository is PUBLIC. Prices, positions and account records never enter it."""
    leaked = [
        n
        for n in _tracked()
        if (
            n.startswith("data/")
            or n.endswith((".parquet", ".csv", ".zip", ".txt"))
            and n != "requirements.txt"
        )
        and not n.startswith("tests/fixtures/")
    ]
    assert not leaked, f"data in a public repository: {leaked}"


#: Secret shapes (OPS-11), assembled from pieces so this file never matches itself (pattern 1):
#: a private key, and the keys of AWS, GitHub, OpenAI and Anthropic, Slack, Telegram and Google.
SECRETS = {
    kind: re.compile(shape)
    for kind, shape in (
        ("private key", "-----BEGIN " + r"(?:[A-Z]+ )*PRIVATE KEY-----"),
        ("AWS key", r"\b" + "AK" + r"IA[0-9A-Z]{16}\b"),
        ("GitHub token", r"\bgh" + r"[pousr]_[A-Za-z0-9]{36}|github" + r"_pat_\w{82}"),
        ("model key", r"\bsk" + r"-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}"),
        ("Slack token", r"\bxox" + r"[abprs]-[A-Za-z0-9-]{10,}"),
        ("Telegram bot token", r"\b\d{8,10}:" + r"[A-Za-z0-9_-]{35}\b"),
        ("Google key", r"\bAI" + r"za[0-9A-Za-z_-]{35}\b"),
    )
}


def _secrets(text: str) -> list[tuple[int, str]]:
    """Each secret-shaped string in a text, by its line and kind, judged one line at a time."""
    return [
        (n, kind)
        for n, line in enumerate(text.splitlines(), 1)
        for kind, shape in SECRETS.items()
        if shape.search(line)
    ]


def test_no_secret_is_committed() -> None:
    """This repository is PUBLIC (OPS-11, his Fri 11 Dec 'take all four recommendations'): a
    key, token or private key in any tracked file is published the moment it is pushed. The
    failure names the file, line and kind, never the secret, so the check's own log leaks
    nothing; a credential lives outside the repository (canon B1)."""
    found = [
        f"{name}:{n} ({kind})"
        for name in _tracked()
        if (path := ROOT / name).is_file()
        for n, kind in _secrets(path.read_text(encoding="utf-8", errors="replace"))
    ]
    assert not found, f"secret-shaped strings in tracked files: {found}. Remove and revoke them"


# ---------------------------------------------------------------- doom loops


def test_no_test_is_skipped_or_expected_to_fail() -> None:
    """DOOM LOOP. There is no known-failing list. A red test blocks everything, which is
    the only reason a red test ever gets fixed. The first desk set aside 2,221 of them."""
    offenders: dict[str, list[str]] = {}
    for path in _tests():
        text = path.read_text(encoding="utf-8")
        hits = [
            mark
            for mark in ("mark." + "skip", "mark." + "xfail", "skip" + "if", "pytest." + "skip(")
            if mark in text
        ]
        if hits:
            offenders[str(path.relative_to(ROOT))] = hits
    assert not offenders, f"set-aside tests: {offenders}"


def test_nothing_reaches_the_operators_machine() -> None:
    """DOOM LOOP. A test that reads live state is honestly green and proves nothing, and
    it is why the first desk's checks could not run anywhere but his PC."""
    offenders: dict[str, list[str]] = {}
    for path in _tests() + _product():
        text = path.read_text(encoding="utf-8")
        hits = [mark for mark in MACHINE_MARKS if mark in text]
        if hits:
            offenders[str(path.relative_to(ROOT))] = hits
    assert not offenders, f"machine-specific paths: {offenders}"


def test_live_trading_cannot_be_reached() -> None:
    """The broker's live port is 4001 and its paper port is 4002. Nothing in this tree
    may name 4001 only on a line that also says NEVER, in capitals. THIS GUARD WAS
    MISSED THE FIRST TIME IT WAS DRIVEN: it excused any file holding the word never
    anywhere, and the core package says it in ordinary prose. A whole-file escape
    hatch is not a guard."""
    offenders: dict[str, list[int]] = {}
    for path in _product():
        text = path.read_text(encoding="utf-8")
        bad = [
            number
            for number, line in enumerate(text.splitlines(), 1)
            if "4001" in line and "NEVER" not in line
        ]
        if bad:
            offenders[str(path.relative_to(ROOT))] = bad
    assert not offenders, f"the live port is named without a refusal: {offenders}"


#: a model client imported, or the model's command started, in one line: the words in pieces
MODEL_CALL = re.compile(
    r"^\s*(?:import|from)\s+" + "anth" + "ropic" + r"\b|[\"']" + "cla" + "ude" + r"[\"']"
)


def test_no_trading_code_calls_a_model() -> None:
    """TRADING NEEDS NO TOKENS (his Thu 10 Dec: 'normal trading processes must not require
    tokens'). The week's model budget ran out at 07:14 and the build stopped; the desk's day, its
    conformance and its keeper must never stop with it. No line of desk/ or lab/ imports a model
    client or starts the model's command, judged a line at a time (failure pattern 1)."""
    offenders = {
        f"{path.relative_to(ROOT)}:{number}": line.strip()
        for path in _product()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if MODEL_CALL.search(line)
    }
    assert not offenders, f"trading or research code reaches a model: {offenders}"


#: every outside address the desk may ask, all at no charge (NS-08): a free tier of a key he holds,
#: a public body or his phone. A new one is spending until it is shown to be free.
FREE_HOSTS = {
    "query1.finance.yahoo.com", "api.massive.com", "api.tiingo.com", "eodhd.com",
    "www.alphavantage.co", "finnhub.io", "api.marketaux.com", "gnews.io",
    "fred.stlouisfed.org", "api.stlouisfed.org", "api.bls.gov", "api.eia.gov", "apps.bea.gov",
    "en.wikipedia.org", "api.telegram.org",
}  # fmt: skip
#: THE NEXT FREE SOURCE joins here, by its exact host name, beside its whole record: his standing
#: yes of 28 Dec 2026 (docs/DECISIONS.md) is for a site free with no sign-up and no key, whose
#: robots file and terms, read on the day it says, allow a program to read it. Looked at that day
#: and left out: ishares.com (its terms refuse robots).
SOURCES: dict[str, dict[str, str]] = {
    "data.sec.gov": {
        "gives": "US companies' filed accounts and filing lists, as JSON",
        "sign_up": "none",
        "key": "none",
        "robots": "allows: no robots file (404)",
        "terms": "allows: with a named contact, which desk/sec.py alone gives",
        "rate": "at most 10 requests a second in all; the desk asks for 2",
        "looked": "2026-12-28",
    },
    "www.sec.gov": {
        "gives": "the list of US tickers and each company's filings",
        "sign_up": "none",
        "key": "none",
        "robots": "allows: /files/ and /Archives/edgar/data; /cgi-bin and /search are refused",
        "terms": "allows: with a named contact, which desk/sec.py alone gives",
        "rate": "at most 10 requests a second in all; the desk asks for 2",
        "looked": "2026-12-28",
    },
    "www.cftc.gov": {
        "gives": "the weekly Commitments of Traders reports, and each year's file",
        "sign_up": "none",
        "key": "none",
        "robots": "allows: every path to a general client; AI crawlers and AI training are refused",
        "terms": "allows: public domain, may be copied (WebPolicy page); no rule against programs",
        "rate": "none stated",
        "looked": "2026-12-28",
    },
    "mba.tuck.dartmouth.edu": {
        "gives": "Ken French's data library: factor and industry returns",
        "sign_up": "none",
        "key": "none",
        "robots": "allows: /pages/faculty/ken.french/ is not among the refused paths",
        "terms": "allows: use as academics would, for statistics and charts; never passed on, so "
        "no copy of the data enters this public repository",
        "rate": "none stated",
        "looked": "2026-12-28",
    },
}
RECORD = ("gives", "sign_up", "key", "robots", "terms", "rate", "looked")
HOST_NAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}")  #: one site, spelt out
#: the one way a file that names a source may ask: these two calls, and the words each may take
ASKS = {"urlopen": {"timeout"}, "Request": {"headers", "method"}}
#: other ways out, and what changes a request once it is made
WAYS_OUT = {"http", "socket", "ssl", "ftplib", "smtplib", "asyncio", "importlib", "subprocess"}
CHANGES = {"headers", "add_header", "add_unredirected_header", "putrequest", "putheader", "request"}
SEC_READER = "desk/sec.py"  #: judged by tests/guards/test_sec_door.py
#: the packages the desk stands on, none of them a vendor's or a cloud's client
FREE_PACKAGES = {
    "ruff", "mypy", "pytest", "numpy", "pyarrow", "pytest-xdist", "execnet", "tzdata",
}  # fmt: skip
FREE_RUNNER = "ubuntu-latest"  #: GitHub's standard machine, free to a public repository
BROKERS_OWN = "desk/t212.py"  #: a broker's account is no data vendor: one site alone, its own
ADDRESS = re.compile(
    r"\b(?:https?|wss?|s3|gs)://([^/\s\"'?]+)"
    r"|[\"']((?:[\w-]+\.)+(?:com|net|org|io|co|ai|dev|cloud|app|gov|uk|eu|us|de|fr|ch|edu|me|info|xyz|tech))(?=[\"'/:])"
)
NAMED_ABOVE = "{HOST}"  #: a constant put in an address: its own line is judged as any other
OPENS = re.compile(r"^\s*(?:import|from)\s+(?:urllib\.request|http\.client|socket|ssl)\b", re.M)


def _record_faults(host: str, record: dict[str, str]) -> list[str]:
    """Why a site may not stand on the list: its name is no single host, or its record is not
    whole, or says it asks for a sign-up or a key, or refuses a program."""
    faults = [] if HOST_NAME.fullmatch(host) else [f"{host!r} is not one exact host name"]
    faults += [f"no {part}" for part in RECORD if not record.get(part, "").strip()]
    faults += [f"unknown part {part}" for part in sorted(set(record) - set(RECORD))]
    faults += [f"{p} is not none" for p in ("sign_up", "key") if record.get(p) != "none"]
    for part in ("robots", "terms"):
        if not re.match(r"allows: \S", record.get(part, "")):
            faults.append(f"{part} does not say it allows a program, and how")
    if not re.fullmatch(
        r"20\d\d-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])", record.get("looked", "")
    ):
        faults.append("looked is not a day")
    return faults


def _plain(call: ast.Call) -> bool:
    """One address and nothing else, but a timeout, a literal GET, or the client's own name."""
    allowed = ASKS[call.func.id] if isinstance(call.func, ast.Name) else set()
    said = {k.arg: ast.unparse(k.value) for k in call.keywords}
    return (
        len(call.args) == 1
        and not isinstance(call.args[0], ast.Starred)
        and set(said) <= allowed
        and said.get("method", "'GET'") == "'GET'"
        and re.fullmatch(r"\{'User-Agent': '[^']*'\}", said.get("headers", "{'User-Agent': ''}"))
        is not None
    )


def _more_than_asks(text: str) -> list[str]:
    """What a file does beyond asking for a page, by line: `urlopen` and `Request` called by those
    names in the plain form, and no other way out of the machine that this file itself names."""
    tree, found = ast.parse(text), []
    plain = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id in ASKS and _plain(n)}  # fmt: skip
    for node in ast.walk(tree):
        bad = False
        if isinstance(node, ast.Import):
            bad = any(a.name.split(".")[0] in WAYS_OUT | {"urllib"} for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            home, names = node.module or "", {a.name for a in node.names}
            bad = home.split(".")[0] in WAYS_OUT or (home == "urllib" and "request" in names)
            bad = bad or (home == "urllib.request" and not names <= set(ASKS))
            bad = bad or any(a.name in ASKS and a.asname for a in node.names)
        elif isinstance(node, ast.Name):
            bad = node.id == "setattr" or (node.id in ASKS and id(node) not in plain)
        elif isinstance(node, ast.Attribute):
            kept = isinstance(node.ctx, ast.Load)
            bad = node.attr in CHANGES | set(ASKS) or (node.attr in {"data", "method"} and not kept)
        if bad:
            found.append(f"{getattr(node, 'lineno', 0)}: {ast.unparse(node)}")
    return found


def _listed(sources: dict[str, dict[str, str]]) -> set[str]:
    """Every host the desk may ask: the first list, and each source whose record is whole."""
    return FREE_HOSTS | {
        host for host, record in sources.items() if not _record_faults(host, record)
    }


def _unlisted(text: str) -> list[tuple[int, str]]:
    """Each address in a text that is not on the free list, by its line."""
    known = _listed(SOURCES) | {NAMED_ABOVE}
    return [
        (n, host)
        for n, line in enumerate(text.splitlines(), 1)
        for whole, bare in ADDRESS.findall(line)
        if (host := whole or bare) not in known
    ]


def _packages(text: str) -> set[str]:
    """The packages a requirements file asks for, however each is pinned."""
    lines = (line.partition("#")[0].strip() for line in text.splitlines())
    return {re.split(r"[^\w.-]", line, maxsplit=1)[0].lower() for line in lines if line}


def _spending(root: Path) -> dict[str, object]:
    """What a tree reaches that is not known to be free, by the file that names it."""
    found: dict[str, object] = {}
    for path in sorted(p for d in PRODUCT_DIRS for p in (root / d).rglob("*.py")):
        text, name = path.read_text(encoding="utf-8"), path.relative_to(root).as_posix()
        hosts = _unlisted(text)
        cites = name.startswith("lab/published") and not OPENS.search(text)
        own = name == BROKERS_OWN and len({h.split(".", 1)[-1] for _, h in hosts}) == 1
        if hosts and not cites and not own:
            found[name] = hosts
        elif (
            name != SEC_READER
            and (read := sorted(h for h in SOURCES if h in text))
            and (more := _more_than_asks(text))
        ):
            found[name] = f"more than a plain question, beside {read}: {more}"
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    asked = "\n".join(project.get("project", {}).get("dependencies", ()))
    for name, text in (
        ("requirements.txt", (root / "requirements.txt").read_text(encoding="utf-8")),
        ("pyproject.toml", asked),
    ):
        if extra := _packages(text) - FREE_PACKAGES:
            found[name] = extra
    for path in sorted((root / ".github/workflows").glob("*.y*ml")):
        machines = {m.strip() for m in re.findall(r"runs-on:(.*)", path.read_text("utf-8"))}
        if costly := machines - {FREE_RUNNER}:
            found[path.name] = costly
    return found


def test_no_paid_data_or_cloud_is_reached_before_the_a_gate(tmp_path: Path) -> None:
    """NS-08: paid data and cloud hosting come only after consistent profit, so nothing is spent on
    either while the A-GATE is open. Every address in desk/ and lab/, every package and every
    machine the check runs on is on a list of free ones; a new one is refused by name until it is
    shown to be free, and one that costs money waits for his words. Only the published rules'
    citations (lab/published*.py) name other sites, and those files may open no connection."""
    assert not (paid := _spending(ROOT)), f"not known to be free (NS-08): {paid}"
    feed = "paid" + "feed"
    opened = f'from urllib.request import urlopen\nA = "https://{feed}.com/v0"\n'
    planted = {
        "desk/address.py": f'A = "https://hist.{feed}.com/v0"\n',
        "desk/bare.py": f'HOST = "{feed}.de"\n',
        "desk/region.py": f'A = f"wss://{{region}}.{feed}.com"\n',
        "desk/bucket.py": 'A = "s3://desk-backups/x"\n',
        BROKERS_OWN: f'A = "https://api.broker.com/v0"\nB = "https://hist.{feed}.com"\n',
        "lab/published_x.py": opened,
        "requirements.txt": f"numpy==2.1.3\n{feed}>=0.40\n",
        "pyproject.toml": f'[project]\ndependencies = ["{feed}"]\n',
        ".github/workflows/check.yml": "runs-on: ubuntu-latest-16-cores\n",
    }
    free = {
        "desk/free.py": 'A = "https://gnews.io/api"\n',
        "lab/published_y.py": opened.splitlines()[1],
    }
    for name, text in (planted | free).items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    assert set(_spending(tmp_path)) == {name.removeprefix(".github/workflows/") for name in planted}


def test_a_free_source_is_listed_only_beside_its_whole_record(tmp_path: Path) -> None:
    """His words, 28 Dec 2026: "any free tier data source is approved" (docs/DECISIONS.md). So a
    free site joins SOURCES beside its record, and is refused while any part is missing or says no;
    a pattern is never a host, and a file that names a source may not send, log in or give a key."""
    assert not (bad := {h: f for h, r in SOURCES.items() if (f := _record_faults(h, r))}), bad
    host, whole = "data.freebody.org", dict(SOURCES["www.cftc.gov"])
    assert not _record_faults(host, whole)
    for name in ("*.freebody.org", "*", ".freebody.org", r"\w+.org", "", "127.0.0.1",
                 "org", "freebody.org:443", "freebody.org/data", "me@freebody.org"):  # fmt: skip
        assert _record_faults(name, whole), f"{name!r} stood as a host"
    broken = [{k: v for k, v in whole.items() if k != part} for part in RECORD]
    changes = {"robots": "refuses: all", "terms": "refuses: no robot", "sign_up": "free account",
               "key": "free key", "gives": " ", "rate": "", "looked": "lately"}  # fmt: skip
    broken += [{}, whole | {"terms": "allows:"}, whole | {"more": "x"}]
    broken += [whole | {part: said} for part, said in changes.items()]
    for record in broken:
        assert _record_faults(host, record), f"stood: {record}"
    whole_only = {host: whole, "data.halfbody.org": {}, "*.anybody.org": whole}
    assert _listed(whole_only) - FREE_HOSTS == {host}

    (tmp_path / "desk").mkdir()
    (tmp_path / ".github/workflows").mkdir(parents=True)
    for name in ("requirements.txt", "pyproject.toml"):
        (tmp_path / name).write_text("", encoding="utf-8")
    reads = 'A = "https://www.cftc.gov/x"\n'
    planted = [
        'A = "https://data.freebody.org/x"\n', 'A = "https://www.cftc.gov.freebody.org/x"\n',
        'A = "https://old.cftc.gov/x"\n', 'A = "freebody.edu"\n',
    ]  # fmt: skip
    planted += [f"{reads}{more}\n" for more in (
        "urlopen(A, data=form)", "urlopen(A, b'x')", "urlopen(*A)", "Request(A, **more)",
        "Request(\n    A,\n    data=form,\n)", 'Request(A, method="POST")',
        "Request(A, method=VERB)",
        "r = Request(A)\nr.data = form", "r = Request(A)\nr.method = VERB",
        "setattr(r, 'data', form)",
        "from urllib.request import urlopen as ask\nask(A, data=form)",
        "ask = urlopen\nask(A, form)",
        "import urllib.request\nurllib.request.urlopen(A, form)", "from urllib import request",
        "from http.client import HTTPSConnection", 'link.putrequest("POST", A)',
        "link.putrequest(VERB, A)", 'link.request("POST", A)', "import socket",
        'Request(A, headers={"Cookie": word})', 'Request(A, headers={"Authorization": word})',
        'Request(A, headers={"X-Api-Key": word})', "Request(A, headers=mine)",
        'Request(A, headers={**mine})', 'r.add_header("Cookie", word)',
        'r.headers["Cookie"] = word',
    )]  # fmt: skip
    for text in planted:
        (tmp_path / "desk/x.py").write_text(text, encoding="utf-8")
        assert set(_spending(tmp_path)) == {"desk/x.py"}, f"passed: {text}"
    asks = (
        "from urllib.request import Request, urlopen\n"
        'r = Request(A, method="GET", headers={"User-Agent": "research-desk/1.0"})\n'
        "urlopen(r, timeout=30)\nurlopen(Request(A), timeout=30)\nform = r.data\n"
    )
    (tmp_path / "desk/x.py").write_text(reads + asks, encoding="utf-8")
    assert not _spending(tmp_path)


#: a test a rulebook names, and the word for a check promised but never built
NAMED_TEST = re.compile(r"\btest_[a-z0-9_]+\b")
UNBUILT = re.compile(r"\b" + "OW" + r"ED\b", re.IGNORECASE)


def test_every_rule_names_a_check_that_exists() -> None:
    """A RULE EXISTS ONLY AS SOMETHING THAT FAILS (canon Part C). 42 of 76 rules did not bite on
    10 Dec, and the same five recommendations came back in review after review. Every test a
    rulebook names is a test file or a test defined in tests/, and no rulebook carries a check it
    says is still owed, in capitals or not (seven lower-case promises passed a capitals-only match,
    4-week review R11, 10 Dec): a rule with no check is deleted, never kept as a promise."""
    tests = _tests()
    defined = {path.stem for path in tests} | {
        m for path in tests for m in re.findall(r"def (test_\w+)", path.read_text(encoding="utf-8"))
    }
    missing, owed = {}, {}
    for name in ("CLAUDE.md", "CANON.md", "docs/FAILURE_PATTERNS.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        if gone := sorted({t for t in NAMED_TEST.findall(text) if t not in defined}):
            missing[name] = gone
        if lines := [n for n, line in enumerate(text.splitlines(), 1) if UNBUILT.search(line)]:
            owed[name] = lines
    assert not missing, f"rulebooks name tests no file defines: {missing}"
    assert not owed, f"rulebooks keep checks still owed (build or delete the rule): {owed}"


#: the two outcome numbers every report opens with (his Thu 10 Dec), and where each is read
OUTCOMES = ("FIRST-LIGHT", "A-GATE", "desk/streak.py", "lab.feasibility")


def test_status_and_scoreboard_open_with_the_two_outcome_numbers() -> None:
    """PROGRESS IS TWO NUMBERS (canon Part C): they head the Telegram, STATUS and SCOREBOARD. On
    10 Dec STATUS still opened 'Last updated: 14 November 2026 ... Five lanes' and SCOREBOARD with
    scenes and line counts (4-week review R21): an activity count where every session looks first.
    The first ten lines of each name FIRST-LIGHT, the A-GATE and the function each is read from."""
    missing = {
        doc: [w for w in OUTCOMES if not any(w in line for line in head)]
        for doc in ("docs/STATUS.md", "docs/SCOREBOARD.md")
        if (head := (ROOT / doc).read_text(encoding="utf-8").splitlines()[:10])
    }
    assert not any(missing.values()), f"documents not opening with the outcome numbers: {missing}"
