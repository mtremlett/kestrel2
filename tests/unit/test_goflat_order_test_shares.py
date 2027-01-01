"""goflat - the order tests' own shares are not the desk's to clear: with the book empty and only
theirs at the broker the account is flat; a share past theirs is still named as left."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import book, goflat
from desk.broker import Fill, Pretend
from desk.clearance import BESIDE
from desk.orders import Settings

ROOM = Settings(Decimal(100_000))
MON, NOON = date(2026, 11, 16), datetime(2026, 11, 16, 12, 5, tzinfo=UTC)


class Account(Pretend):
    """A pretend broker whose account lists the entries and the desk's own stops given."""

    entries: tuple[tuple[str, int], ...] = ()
    resting: tuple[tuple[str, int], ...] = ()
    mute = False

    def holdings(self) -> tuple[tuple[str, int], ...]:
        """The entries given, or silence."""
        if self.mute:
            raise TimeoutError("the broker did not answer")
        return self.entries

    def stops(self) -> tuple[tuple[str, int], ...]:
        """The desk's own stops given."""
        return self.resting


def _step(
    data: Path,
    *entries: tuple[str, int],
    ledger: str = "whole",
    resting: tuple[tuple[str, int], ...] = (),
    mute: bool = False,
) -> tuple[list[str], list[str]]:
    """Two steps of go flat, the book empty, five AAPL on the order tests' own ledger (or that
    ledger "torn", or "missing") and the entries and the desk's own stops given at the broker."""
    root, beside = data / "desk", data / BESIDE
    for made in (root, beside):
        made.mkdir(parents=True)
    bought = Fill("t.01", "20261116-conformance-AAPL", "AAPL", 5, Decimal(200), MON)
    book.record_rates(beside, MON, {"GBP": Decimal(1), "USD": Decimal("0.8")})
    book._record(beside, [bought])
    assert book.positions(beside) == {"AAPL": 5}
    if ledger == "torn":
        (beside / "ledger.csv").write_text("not a ledger\n", encoding="utf-8")
    elif ledger == "missing":
        (beside / "ledger.csv").unlink()
    (root / goflat.FLAG).touch()
    broker = Account({}, {})
    broker.entries, broker.resting, broker.mute = entries, resting, mute
    first, then = (goflat.step(root, broker, ROOM, NOON) for _ in range(2))
    assert broker.submitted() == (), "go flat sent an order for what the book does not hold"
    return first, then


def test_goflat_says_flat_beside_the_order_tests_shares_and_names_every_share_past_theirs(
    tmp_path: Path,
) -> None:
    said, then = _step(tmp_path / "theirs", ("AAPL", 5))
    assert len(said) == 1 and said[0].endswith("flat"), f"the order tests' own 5 as left: {said}"
    assert "AAPL: 5 shares" in said[0], f"the order tests' shares go unsaid: {said}"
    assert then == [], "flat said twice for one halt"
    for name, entries, left in (
        ("more", (("AAPL", 7),), "AAPL: 2 shares"),
        ("other", (("AAPL", 5), ("MSFT", 1)), "MSFT: 1 shares"),
        ("fewer", (("AAPL", 3),), "AAPL: 3 shares"),  #: their ledger is not the broker's: no guess
        ("short", (("AAPL", -5),), "AAPL: -5 shares"),
        ("twice", (("AAPL", 2), ("AAPL", 5)), "AAPL: 2 shares"),  #: two entries, never one line
    ):
        for said in _step(tmp_path / name, *entries):  # named again at the next step
            assert said[0].startswith(f"{left} still at the broker, held"), (name, said)
            assert not any(s.endswith("flat") for s in said), (name, said)
            apart = any(s.startswith("set apart") and "AAPL: 5 shares" in s for s in said)
            assert apart == (name in ("more", "other")), (name, said)
    for ledger in ("torn", "missing"):  # none set apart; unread is said, and no ledger is none
        for said in _step(tmp_path / ledger, ("AAPL", 5), ledger=ledger):
            assert said[0].startswith("AAPL: 5 shares still at the broker, held"), said
            assert any("ledger was not read" in s for s in said) == (ledger == "torn"), said
            assert not any(s.endswith("flat") for s in said), said
    for said in _step(tmp_path / "bare", ledger="torn"):  # nothing listed: unread, never flat
        assert len(said) == 1 and "ledger was not read" in said[0], said
    for said in _step(tmp_path / "stop", ("AAPL", 5), resting=(("AAPL", 5),)):
        assert said[0].startswith("AAPL: 5 shares still at the broker, under the desk's own"), said
        assert not any(s.endswith("flat") for s in said), said
    for said in _step(tmp_path / "mute", ("AAPL", 5), mute=True):  # silence is unknown, never flat
        assert len(said) == 1 and "silent" in said[0], said
