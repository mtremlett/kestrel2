"""Every published research method has a home that does it and a test, or an open card."""

from pathlib import Path

from lab.plan_cards import rendered

ROOT = Path(__file__).resolve().parents[2]
CARD = "card"

# method: (module, symbol it holds, test file) or (CARD, open card id)
METHODS: dict[str, tuple[str, ...]] = {
    "check: costs and taxes": ("lab/judge_costs.py", "def read", "test_lab_judge_costs"),
    "check: luck over every trial": ("lab/judge_luck.py", "def read", "test_lab_judge_luck"),
    "check: the years": ("lab/judge_years.py", "def read", "test_lab_judge_years"),
    "check: the market's share": ("lab/judge_market.py", "def read", "test_lab_judge_market"),
    "check: block-drawn worst fall": (
        "lab/judge_survival.py",
        "def stays_inside",
        "test_lab_judge_survival",
    ),
    "walk-forward": ("lab/judge_walk.py", "def walk", "test_lab_judge_walk"),
    "trial register": ("lab/trials.py", "def ask", "test_lab_trials"),
    "effective trials": ("lab/trials.py", "def clusters", "test_lab_trials_clustered"),
    "deflated Sharpe": ("lab/deflated.py", "def deflate", "test_lab_deflated"),
    "shuffle test": ("lab/shuffle.py", "def share", "test_lab_shuffle"),
    "search on shuffled history": (
        "lab/shuffled_search.py",
        "def share",
        "test_lab_shuffled_search",
    ),
    "block bootstrap": ("lab/rung_ci.py", "def bootstrap", "test_lab_rung_ci"),
    "plateau": ("lab/plateau.py", "def choose", "test_lab_plateau"),
    "regimes": ("lab/rung_regimes.py", "def judge", "test_lab_rung_regimes"),
    "weather": ("lab/weather.py", "future-blind", "test_lab_weather"),
    "thin never a pass": ("lab/verdict.py", "def answered", "test_lab_verdict"),
    "planted edges at frozen rates": (
        "lab/judge_planted.py",
        "def planted_market",
        "test_lab_judge_planted",
    ),
    "noise pass rate": ("lab/rung.py", "noise_band", "test_lab_rung_known_answer_noise"),
    "future-blind tests": ("lab/tape.py", "future-blind", "test_lab_rung_known_answer"),
    "survivorship": ("lab/ladder_survivors.py", "def survivors", "test_lab_ladder_survivors"),
    "paper incubation": ("lab/promotion.py", "class Incubating", "test_lab_promotion"),
    "nightly Monte Carlo": ("lab/montecarlo.py", "def resample", "test_lab_montecarlo"),
    "purged cross-validation": ("lab/rung_cpcv.py", "def judge", "test_lab_rung_cpcv"),
    "capacity": ("lab/rung_liquidity.py", "def judge", "test_lab_rung_liquidity"),
    "unseen lines": ("lab/transfer.py", "def study", "test_lab_transfer"),
    "the vault": ("lab/judge_trial.py", "def open_last_year", "test_lab_judge_final"),
    "the filed grid": ("lab/trials.py", "def file_grid", "test_lab_trials"),
    "Holm, false discoveries, PBO": ("lab/search_pbo.py", "def tell", "test_lab_luck"),
    "Hansen's SPA": ("lab/shuffled_search.py", "def superior", "test_lab_shuffled_search"),
    "each condition taken out": ("lab/ablation.py", "def idle", "test_lab_ablation"),
    "edge-decay watch": ("lab/promotion.py", "def fading", "test_lab_promotion"),
    "one book": ("lab/judge_together.py", "def one_book", "test_lab_judge_together"),
}


def _open_cards() -> set[str]:
    """Ids of the PLAN's boxes that are still open."""
    open_ids: set[str] = set()
    is_open = False
    for line in rendered(ROOT).splitlines():
        if line.lstrip().startswith("- ["):
            is_open = line.lstrip().startswith("- [ ]")
        if is_open and "{id: " in line:
            open_ids.add(line.split("{id: ", 1)[1].split(";", 1)[0].split("}", 1)[0].strip())
    return open_ids


def test_every_published_method_has_a_home_that_does_it_and_a_test_or_an_open_card() -> None:
    assert len(METHODS) >= 28
    lost: list[str] = []
    cards = _open_cards()
    for method, home in METHODS.items():
        if home[0] == CARD:
            if home[1] not in cards:
                lost.append(f"{method}: card {home[1]} is not open and no module holds it")
            continue
        module, symbol, test = home
        path = ROOT / module
        if not path.is_file() or symbol not in path.read_text(encoding="utf-8"):
            lost.append(f"{method}: {module} no longer holds {symbol}")
            continue
        tests = ROOT / "tests" / "unit" / f"{test}.py"
        if not tests.is_file() or Path(module).stem not in tests.read_text(encoding="utf-8"):
            lost.append(f"{method}: {test} is gone or no longer tests {module}")
    assert not lost, "methods lost: " + "; ".join(lost)


def test_a_method_whose_cards_own_check_already_exists_is_pinned_to_its_module_not_the_card() -> (
    None
):
    plan = rendered(ROOT).splitlines()
    checks: dict[str, str] = {}
    for line in plan:
        if "{id: " not in line or "check: " not in line:
            continue
        card = line.split("{id: ", 1)[1].split(";", 1)[0].strip()
        checks[card] = line.split("check: ", 1)[1].split(";", 1)[0].split("}", 1)[0].strip()
    landed: list[str] = []
    for method, home in METHODS.items():
        if home[0] != CARD or home[1] not in checks:
            continue
        path, _, name = checks[home[1]].partition("::")
        test_file = ROOT / path
        if test_file.is_file() and f"def {name}" in test_file.read_text(encoding="utf-8"):
            landed.append(f"{method}: card {home[1]} already has its test {name} in {path}")
    assert not landed, "pin these to their module: " + "; ".join(landed)


def test_no_module_judges_the_deleted_wide_searchs_winners_or_sizes_by_a_second_judge() -> None:
    """The wide search was deleted (RB-621), so the judge of its winners' file has nothing to
    read; the second judge has no caller. Neither stands in lab nor in the lane's list."""
    gone = ("lab/judge_trawl.py", "lab/meta_label.py")
    listed = (ROOT / "manifest" / "rungs.toml").read_text(encoding="utf-8")
    assert not [p for p in gone if (ROOT / p).exists()], "a module nothing runs still stands"
    assert not [p for p in gone if p in listed], "a deleted module is still in the lane's list"
