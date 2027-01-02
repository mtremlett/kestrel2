"""Whose signal a fill was: the five's authors, apart from the desk's own stop (RB-489)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, messenger
from desk.broker import Fill
from desk.strategy import STRATEGIES


def test_each_of_the_five_names_its_author_apart_from_the_desks_stop_and_his_message_says_so(
    tmp_path: Path,
) -> None:
    """The five are credited, no more and no fewer; an RSI-2 buy names Connors and then the desk's
    own stop, the wiring rule's reads as it does today."""
    from desk import strategy_credits

    assert set(strategy_credits.CREDITS) == set(STRATEGIES)
    day = date(2026, 11, 30)
    fills = [
        Fill("E1", "20261130-rsi2_pullback-VUSA", "VUSA", 1, Decimal("80.5"), day),
        Fill("E2", "20261130-ema_9_21-ISF", "ISF", 1, Decimal("8.12"), day),
    ]
    book._record(tmp_path, fills)
    at = datetime(2026, 11, 30, 8, 5, tzinfo=UTC)
    (one,) = messenger.fills(tmp_path, at, Mock(return_value=200))
    ours, wiring = one.text.split("; ")
    assert "Connors" in ours and "the desk's own stop" in ours
    assert ours.index("Connors") < ours.index("the desk's own stop")
    assert wiring == "ISF · ema_9_21 · BUY · 1 share · 8.12"
