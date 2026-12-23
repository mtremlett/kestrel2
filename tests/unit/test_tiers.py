"""The tiers contract: the allowance fills held first, the rest fall by venue, and a name moves
with its position; Tier B is a loud refusal until its vendor is bought."""

from __future__ import annotations

import pytest

from desk import tiers
from desk.bars_schema import Source
from desk.spans import DAILY
from desk.tiers import (
    TIER_FEEDS,
    Feed,
    Tier,
)


def test_held_then_signalled_then_watched_fill_the_allowance_and_the_overflow_falls() -> None:
    names = ["AAA", "BBB", "CCC", "DDD", "EEE", "ZZZ"]
    got = tiers.place(
        names, held=["BBB"], signalled=["AAA", "CCC"], watched=["DDD"], london=["CCC"], allowance=2
    )
    assert [got[n].tier for n in names] == [Tier.A, Tier.A, Tier.C, Tier.C, Tier.C, Tier.C]
    assert got["AAA"].feed == tiers.TIER_FEEDS[Tier.A]  # signalled, name order after the held
    assert got["BBB"].feed.span == "1m" and got["BBB"].tier is Tier.A
    assert got["CCC"].feed == tiers.LONDON_FEED  # over the allowance, listed in London: 15 minutes
    assert (
        got["DDD"].feed == tiers.TIER_FEEDS[Tier.C] == got["ZZZ"].feed
    )  # watched, not London: daily


def test_a_line_moves_tier_as_it_gains_or_loses_a_signal() -> None:
    assert tiers.place(["AAA"], held=["AAA"])["AAA"].tier is Tier.A
    assert tiers.place(["AAA"], signalled=["AAA"])["AAA"].tier is Tier.A
    assert tiers.place(["AAA"])["AAA"].tier is Tier.C  # position and signal both gone


def test_a_stray_name_and_the_unbought_vendor_are_refused() -> None:
    with pytest.raises(ValueError, match="ZZZ"):
        tiers.place(["AAA"], held=["ZZZ"])
    with pytest.raises(NotImplementedError, match="A-GATE"):
        feed_of(Tier.B)
    with pytest.raises(ValueError, match="unknown span"):
        tiers.Feed(Source.IBKR, "7m")


def test_every_other_ticker_takes_its_daily_bars_from_the_broker_first() -> None:
    feed = tiers.place(["AAA"])["AAA"].feed  # IBKR first for every bar; the archive fills gaps only
    assert feed == feed_of(Tier.C) == tiers.Feed(Source.IBKR, DAILY)


def feed_of(tier: Tier) -> Feed:
    """The feed of a tier; Tier B's is not bought yet and says so."""
    if tier not in TIER_FEEDS:
        raise NotImplementedError(
            f"tier {tier.value} has no feed: the vendor is bought after the A-GATE"
        )
    return TIER_FEEDS[tier]
