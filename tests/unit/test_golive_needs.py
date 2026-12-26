"""RB-597: the going-live answer names each thing line M11 still needs, never switched on."""

from __future__ import annotations

from desk import golive

WHOLE, LIGHT = golive.Count(3, 3), golive.Count(10, 10)
CLEAN: dict[str, tuple[str, ...]] = {kind: () for kind in golive.FAULT_KINDS}
SELLER = "a second person who can sell"


def test_each_thing_going_live_still_needs_is_named_until_its_record_says_done() -> None:
    assert golive.STILL_NEEDS == (
        "ISA allowance and transfer",
        "legal records kept",
        "rebuilt on a clean PC within 2 hours",
        SELLER,
        "a weekly cost line",
    )
    none = golive.answer(WHOLE, LIGHT, CLEAN, {})
    assert none.short == tuple(f"{need}: no record" for need in golive.STILL_NEEDS)
    some = golive.answer(WHOLE, LIGHT, CLEAN, {n: n != SELLER for n in golive.STILL_NEEDS})
    assert some.short == (f"{SELLER}: not done",)
    done = golive.answer(WHOLE, LIGHT, CLEAN, dict.fromkeys(golive.STILL_NEEDS, True))
    assert done.may_be_considered
