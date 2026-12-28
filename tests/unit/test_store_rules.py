"""The store is designed once, not fitted to the data a line at a time (failure pattern 13):
every rule in desk/store.py is pinned by a row below, and a rule added without a row fails."""

from __future__ import annotations

import ast
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_store import DAY, LONG, POUND, US, _bars, _scaled

from desk import store, store_parts
from desk.lines import Line
from desk.store import Bar, Refused


def b_day(at: int) -> date:
    return _bars(US, LONG)[at].day


Make = Callable[
    [list[Bar]], Sequence[Bar] | Refused
]  #: the long run of clean bars in, the archive's answer out
SATURDAY = date(2025, 11, 8)
RULES: dict[str, tuple[Make, Line, str]] = {  # rule site -> (synthetic archive, line, fault seen)
    "_once:1": (lambda b: [*b, replace(b[5], close=b[5].close + 1)], US, "differently; none kept"),
    "_once:2": (lambda b: [*b, b[5]], US, " given 2 times"),
    "_entered:1": (lambda b: b, replace(US, suspended=frozenset({b_day(-5)})), "as suspended"),
    "_entered:2": (lambda b: [*b, replace(b[0], day=SATURDAY)], US, "not a closed session"),
    "_entered:3": (lambda b: [*b[:5], replace(b[5], low=Decimal(0)), *b[6:]], US, "cannot be"),
    "_entered:4": (lambda b: [*b[:5], replace(b[5], high=b[5].low - 1), *b[6:]], US, "outside its"),
    "_entered:5": (
        lambda b: [*b[:5], replace(b[5], high=b[5].high * 2), *b[6:]],
        US,
        "high repaired",
    ),
    "_entered:6": (
        lambda b: [*b[:5], replace(b[5], low=b[5].low / 2), *b[6:]],
        US,
        "low repaired",
    ),
    "_priced:1": (lambda b: [*b[:-8], _scaled(b[-8], Decimal(100)), *b[-7:]], US, "wrong unit"),
    "_untraded:1": (  # untraded bars in another unit cannot hold it against the traded bars after
        lambda b: [*(replace(_scaled(x, Decimal(100)), volume=0) for x in b[:2]), *b[2:]],
        US,
        "no volume",
    ),
    "_priced:2": (
        lambda b: [*b[:-8], replace(_scaled(b[-8], Decimal("1.7")), volume=0), *b[-7:]],
        US,
        "no volume",
    ),
    "_priced:3": (
        lambda b: [*b[:-9], *(_scaled(x, Decimal(100)) for x in b[-9:-7]), *b[-7:]],
        US,
        "unit",
    ),
    "_priced:4": (lambda b: [*b[:-8], _scaled(b[-8], Decimal("1.7")), *b[-7:]], US, "moved from"),
    "_opened:1": (
        lambda b: [*(_scaled(x, Decimal(100)) for x in b[:2]), *b[2:]],
        US,
        "wrong unit",
    ),
    "_unconfirmed:1": (  # newest bar, a pound-sized step: kept, told
        lambda b: [*b[:-1], _scaled(b[-1], 1 / POUND)],
        US,
        "unconfirmed",
    ),
    "_split:1": (
        lambda b: [*(_scaled(x, Decimal(1) / 500) for x in b[:30]), *b[30:]],
        replace(US, splits=frozenset({(b_day(30), Decimal(7))})),
        "split of 7",
    ),
    "_thawed:1": (
        lambda b: [
            *b[:5],
            *(Bar(x.day, b[4].close, b[4].close, b[4].close, b[4].close, 0) for x in b[5:10]),
            *b[10:],
        ],
        US,
        "frozen",
    ),
    "_clean:1": (lambda b: [*b[:5], replace(b[5], volume=-1), *b[6:]], US, "cannot be"),
    "_clean:2": (lambda _: [], US, "every session missing"),
    "_clean:3": (lambda b: [*b[:-6], *b[-5:]], US, "sessions missing"),
    "_joined:2": (  # the harness shelves the clean bars first
        lambda b: [*b[:5], replace(b[5], close=b[5].close * Decimal("1.05")), *b[6:]],
        US,
        "(shelf)",
    ),
    "_joined:1": (lambda b: b, US, "unit fault"),  # the harness shelves them a hundredth
    "judge:1": (lambda _: Refused("HTTP Error 404"), US, "the archive refused it"),
}
KNOBS = {  # every tuning constant of the store, with the value it is judged by
    "JUMP": Decimal("1.6"), "STRETCH": Decimal("0.03"), "RECENT": 60, "BLIP": 20, "FROZEN": 5,
    "FX_STEP": Decimal("0.05"), "FX_FAR": Decimal("0.10"), "RATE_AGE": timedelta(days=7),
    "SPLIT_NEAR": Decimal("0.25"), "AGREE": Decimal("0.02"),
    "PENCE": Decimal(100), "UNIT_DAYS": 5, "UNIT_SHARE": Decimal("0.95"),
}  # fmt: skip


def _sites() -> set[str]:
    """Every place the store (store.py, store_parts.py) finds a fault, as function:nth."""
    paths = (Path(store.__file__), Path(store.__file__).with_name("store_parts.py"))
    tree = ast.parse("\n".join(p.read_text(encoding="utf-8") for p in paths))
    found = set()
    for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef)):
        marks = sorted(
            n.lineno
            for n in ast.walk(fn)
            if (isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Fault")
            or (isinstance(n, ast.Return) and isinstance(n.value, ast.JoinedStr))
        )
        found |= {f"{fn.name}:{n}" for n, _ in enumerate(marks, 1)}
    return found


def test_every_rule_in_the_store_is_pinned_by_a_row_that_fires_it() -> None:
    assert _sites() == set(RULES), "a rule in desk/store.py has no row in RULES, or a row no rule"


def test_every_tuning_constant_of_the_store_is_pinned_to_its_value() -> None:
    names = {k for k in vars(store) if k.isupper() and not k.startswith("_")}
    names -= {"COLUMNS", "NO_RATES", "UNRECORDED", "ASTRAY", "FAR"}  # derived or wording
    assert names == set(KNOBS), "a constant was added or dropped without a row in KNOBS"
    assert {k: vars(store)[k] for k in KNOBS} == KNOBS


@pytest.mark.parametrize("site", sorted(RULES))
def test_each_rule_fires_on_its_synthetic_row(site: str) -> None:
    make, line, seen = RULES[site]
    clean = list(_bars(US, LONG))
    answer = make(clean)
    shelf = [_scaled(x, Decimal(1) / 100) for x in clean] if site == "_joined:1" else clean
    rates = {x.day: POUND for x in clean} if site == "_unconfirmed:1" else {}
    held = shelf if site.startswith("_joined") else None
    faults = store.judge(line, answer, DAY, rates, shelf=held)[1]
    assert any(seen in f.what for f in faults), site


@pytest.mark.parametrize("spike", [Decimal("1.7"), Decimal("1.2")], ids=["bad print", "wide day"])
def test_a_wide_day_among_quiet_ones_leaves_no_step_in_its_neighbours(spike: Decimal) -> None:
    """IDTL 17 March 2020 (a move of 0.03%) and VUAG 13-17 March: a day whose high stood far above
    its own prices once made its quiet neighbours 'a split'. A day past JUMP is no bar; a wider
    day than the market's is dropped on entry, so no step is found beside it; EQQQ's true jump
    (the _priced:4 row) is still refused."""
    clean = list(_bars(US, LONG))
    odd = replace(clean[-8], high=clean[-8].close * spike)
    faults = store.judge(US, [*clean[:-8], odd, *clean[-7:]], DAY)[1]
    assert not any("moved from" in f.what for f in faults)


def test_a_bad_high_is_repaired_and_kept_but_a_bad_close_is_refused() -> None:
    """VUAG 12 and 16 March 2020 (R-RUNNER-175): a bar whose only fault is an impossible high
    stays, open, close and volume standing, the high clamped and listed; a bad close is
    still refused."""
    clean = list(_bars(US, LONG))
    was = clean[5]
    bad = replace(was, high=was.high * 2)
    bars, faults, _ = store.judge(US, [*clean[:5], bad, *clean[6:]], DAY)
    kept = {b.day: b for b in bars}[was.day]
    assert (kept.open, kept.close, kept.volume) == (was.open, was.close, was.volume)
    assert kept.high == max(was.open, was.close)
    assert any("high repaired: was" in f.what for f in faults)
    wrong = replace(was, close=was.high * 2)
    assert was.day not in {b.day for b in store.judge(US, [*clean[:5], wrong, *clean[6:]], DAY)[0]}


def test_a_bad_low_is_repaired_and_the_line_not_parked_but_a_fall_the_close_shares_is_kept() -> (
    None
):
    """SETTLED (R-RUNNER-175, -185, -194): a low far under both open and close is a bad print,
    clamped and listed, the line not parked; a close that falls with its low is the market's."""
    clean = list(_bars(US, LONG))
    was = clean[5]
    bad = replace(was, low=min(was.open, was.close) / 3)
    bars, faults, _ = store.judge(US, [*clean[:5], bad, *clean[6:]], DAY)
    kept = {b.day: b for b in bars}[was.day]
    assert (kept.open, kept.close, kept.volume) == (was.open, was.close, was.volume)
    assert kept.low == min(was.open, was.close)
    assert any("low repaired: was" in f.what for f in faults)
    assert not any("moved" in f.what for f in faults)
    fall = replace(was, close=was.close / 3, low=was.close / 3)
    faults = store.judge(US, [*clean[:5], fall, *clean[6:]], DAY)[1]
    assert not any("low repaired" in f.what for f in faults)


def test_a_quiet_day_while_the_pound_sits_near_a_dollar_is_no_change_of_currency() -> None:
    """SPY, QQQ, IITU, VUAG and ten more, 28 September 2022 to mid-2023: with the pound at $1.03
    to $1.12, a close up 2% on the day before sat within FX_FAR of the pound's rate, so every
    ordinary move was a 'wrong unit' and about 2,750 true IBKR bars were withdrawn. A ratio is
    the pound's only when it is nearer the pound's rate than no move at all."""
    clean = [replace(x, close=x.close + n % 2) for n, x in enumerate(_bars(US, LONG))]  # +-2%
    for pound in (Decimal("1.07"), Decimal("1.03")):
        kept, faults, _ = store.judge(US, clean, DAY, {x.day: pound for x in clean})
        assert kept == clean and not any("unit" in f.what for f in faults), pound
    step = [*clean[:30], *(_scaled(x, 1 / POUND) for x in clean[30:])]  # IITU x0.662 still is
    assert any("unit" in f.what or "moved" in f.what
               for f in store.judge(US, step, DAY, {x.day: POUND for x in clean})[1])  # fmt: skip


def test_a_lines_first_days_in_dollars_are_the_days_named_never_the_pound_days_after_them() -> None:
    """XMWX, 27 and 28 August 2024 (root-blocker row 453): its first two closes are dollars, and
    the 314 pound closes after them were named as the wrong unit instead, until the line had
    risen a tenth. The days named are the two in dollars; every pound day after them is kept."""
    from decimal import Decimal

    from test_store import DAY, LONG, POUND, UK, _bars, _scaled

    from desk import store

    flat = _bars(UK, LONG)
    risen = tuple(_scaled(b, 1 + Decimal(n) / 1000) for n, b in enumerate(flat))
    bars = (*(_scaled(b, POUND) for b in risen[:2]), *risen[2:])
    kept, faults, _ = store.judge(UK, bars, DAY, {b.day: POUND for b in bars})
    named = {f.day for f in faults if store.ASTRAY in f.what}
    assert named == {b.day for b in bars[:2]}, f"{len(named)} days named, from {min(named)}"
    assert tuple(kept) == risen[2:]


def test_every_day_a_pound_fund_moves_by_the_pounds_rate_is_named_and_a_real_move_is_not() -> None:
    """IUSU, March 2017: a close a fifth up by the pound's 1.24 and back; a real 5% move is not."""
    start = date(2017, 3, 20)
    closes = ["30.00", "30.30", "37.60", "30.40", "31.90", "31.50"]
    kept = [
        Bar(start + timedelta(n), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 100)
        for n, c in enumerate(closes)
    ]
    rates = {date(2017, 3, 1) + timedelta(n): Decimal("1.24") for n in range(60)}
    pound = Line("IUSU", "LSE", "GBP", 1)
    jump, back = start + timedelta(2), start + timedelta(3)
    assert store_parts.pound_days(pound, kept, rates) == (jump, back)
    recorded = replace(pound, real_moves=frozenset({(jump, Decimal("37.60"))}))
    assert store_parts.pound_days(recorded, kept, rates) == (back,)
    assert store_parts.pound_days(Line("SPY", "US", "USD", 1), kept, rates) == ()
    assert store_parts.pound_days(Line("3LGO", "LSE", "GBP", 3), kept, rates) == ()
    assert store_parts.pound_days(pound, kept, {}) == ()


def test_a_move_that_is_not_in_the_closes_is_told_by_the_price_that_made_it() -> None:
    """The store judges a day by its whole range, and named two closes alike as 'moved from 1.03
    to 1.03: a split'. The words now name the price that is too far, and a move in the closes
    keeps its own words."""
    clean = list(_bars(US, LONG))
    calm = clean[-9]
    spike = calm.close * Decimal("1.7")
    odd = replace(clean[-8], open=spike, high=spike, low=calm.close, close=calm.close)
    kept, faults = store.judge(US, [*clean[:-8], odd, *clean[-7:]], DAY)[:2]
    told = [f.what for f in faults if f.day == odd.day and f.lasting]
    assert len(told) == 1, [f.what for f in faults]
    assert "moved from" not in told[0] and "a split" not in told[0], told[0]
    assert f"high of {spike}" in told[0] and f"close of {calm.close}" in told[0], told[0]
    assert odd.day in {bar.day for bar in kept}  # judged as before: kept, and a lasting fault
    stepped = store.judge(US, [*clean[:-8], _scaled(clean[-8], Decimal("1.7")), *clean[-7:]], DAY)
    assert any("moved from" in f.what for f in stepped[1])
