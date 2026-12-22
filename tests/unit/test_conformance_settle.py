"""R-RUNNER-569: a conformance run begins by settling what its own earlier runs left at the
broker: a resting stop of an earlier day is cancelled and recorded, the desk's order beside it is
untouched, and one the broker will not end stops the run before anything is sent."""

from __future__ import annotations

import csv
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_conformance import (
    FRI,
    MON,
    PRETEND,
    _run,
    _world,
)
from test_conformance import (
    test_an_own_book_share_the_broker_sold_is_settled_from_its_fills_and_the_run_begins as sold,
)

from desk import book, clearance, conformance, conformance_parts, listing, paper
from desk.broker import Fill
from desk.orders import Refused, Sale

OLD = "20261124-conf3lse1013-SMGB-stop"


def _rest(client: str, number: str, ref: str) -> paper.Resting:
    return paper.Resting(
        "1", number, client, "DU1", "SMGB", "SELL", Decimal(5), "STP", "9", ref, "PreSubmitted",
        Decimal(5), Decimal(100),
    )  # fmt: skip


def _broker(patch: pytest.MonkeyPatch, word: str) -> None:
    """The paper broker holds a conformance stop and a desk order, and answers every cancel the
    run asks with `word` for the stop (7) alone: the desk's order (9) has no word."""
    mine, desk = _rest("223", "7", OLD), _rest("222", "9", "d")
    patch.setattr(paper, "whole", lambda _door: paper.Account((), (mine, desk)))
    patch.setattr(conformance_parts, "paper", SimpleNamespace(dial=lambda _talk: {"7": word}))


def test_an_earlier_runs_resting_stop_is_cancelled_and_recorded_before_the_run_sends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)
    _broker(monkeypatch, "Cancelled")
    assert _run(tmp_path, MON, "london") == 0
    record = tmp_path / "conformance" / "trades-london-20261116-1005.csv"
    with record.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))[1:]
    assert [row[1] for row in rows[:-1]] == [conformance.LEFT_OVER, *PRETEND]
    assert OLD in rows[0][2]


def test_an_order_the_broker_will_not_end_is_named_and_nothing_is_sent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    _broker(monkeypatch, "Rejected")
    assert _run(tmp_path, MON, "london") == 1
    assert f"{OLD} (Rejected)" in capsys.readouterr().out
    assert not book.fills(tmp_path / "conformance")


def test_settle_never_leaves_its_own_held_line_without_a_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The book holds 33 SMGB with its stop resting: they are SOLD (the sale takes the stop), the
    stop is never cancelled by itself; a sale the gate refuses is said and the stop stays."""
    _broker(monkeypatch, "Cancelled")
    sent: list[object] = []
    monkeypatch.setattr(book, "positions", lambda _root: {"SMGB": 33})
    monkeypatch.setattr(book, "collect", lambda *_: None)

    def send(_root: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        sent.append(order)
        return SimpleNamespace(order_id=order.order_id, reason=None, filled=GOT[0])

    GOT = [33]
    monkeypatch.setattr(book, "send", send)
    account = paper.Account((), (_rest("223", "7", OLD),))
    door = paper.Door(223)
    said = conformance.settle(tmp_path, None, door, account, MON, "LSE")  # type: ignore[arg-type]
    assert [(o.line.symbol, o.quantity) for o in sent] == [("SMGB", 33)]  # type: ignore[attr-defined]
    assert said == ["20261113-conf8lse1005-SMGB: sold 33 of 33 SMGB"]
    monkeypatch.setattr(book, "send", lambda *_: (_ for _ in ()).throw(Refused("gate says no")))
    said = conformance.settle(tmp_path, None, door, account, MON, "LSE")  # type: ignore[arg-type]
    assert said == ["20261113-conf8lse1005-SMGB: not sold, gate says no"]  # held, its stop kept


def test_settle_sells_its_own_leftover_on_a_day_not_yet_checked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """33 SMGB of an earlier run's are held with no stop and nothing is checked today: the run
    checks first (its own line, about to be sold, is not named), so the gate lets the settling
    sale go, and the check after it finds the account quiet."""
    root, held = tmp_path / "conformance", {"SMGB": 33}
    smgb = paper.Account((paper.Holding("DU1", "SMGB", "STK", "GBP", Decimal(33)),), ())
    reads = {"account": smgb}
    monkeypatch.setattr(paper, "read", lambda _door: reads["account"])
    monkeypatch.setattr(listing, "kept", lambda *_: {})
    monkeypatch.setattr(book, "positions", lambda _root, *_: dict(held))
    monkeypatch.setattr(book, "collect", lambda *_: None)

    def send(at: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        clearance.require(at, MON, order.order_id)  # the desk's gate, as placing.Paper asks it
        held.clear()
        reads["account"] = paper.Account((), ())
        return SimpleNamespace(order_id=order.order_id, reason=None, filled=33)

    monkeypatch.setattr(book, "send", send)
    door = paper.Door(223)
    said = conformance._settled(root, None, door, smgb, MON, "LSE")  # type: ignore[arg-type]
    assert said == ("20261113-conf8lse1005-SMGB: sold 33 of 33 SMGB",)
    assert clearance.check(root, MON, door).found == ()


def test_a_sale_filled_while_its_read_timed_out_is_caught_up_and_the_next_run_begins(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sold(monkeypatch, tmp_path, capsys)  # the sale unread, the broker's fills tell of it
    assert "VUAG" not in book.positions(tmp_path / "conformance")  # the book is flat again


def test_shares_under_the_runs_own_stop_that_no_book_records_are_booked_and_sold(
    tmp_path: Path,
) -> None:
    """15 Dec: 486 held under the run's own client's stop, every book empty: booked to the run's
    own book (so the settling sale takes them); the same under another client's stop is left."""
    held = paper.Holding("DU1", "VUAG", "STK", "GBP", Decimal(486))

    def account(client: str) -> paper.Account:
        stop = paper.Resting(
            "1", "7", client, "DU1", "VUAG", "SELL", Decimal(486), "STP", "9", OLD,
            "PreSubmitted", Decimal(486), Decimal(100),
        )  # fmt: skip
        return paper.Account((held,), (stop,))

    root = tmp_path / "conformance"
    said = conformance_parts.booked(root, account("223"), paper.Door(223), MON.date())
    assert book.positions(root) == {"VUAG": 486}
    assert said == ("VUAG: 486 held under this run's own stop, booked from the broker",)
    quiet = tmp_path / "other"
    assert conformance_parts.booked(quiet, account("222"), paper.Door(223), MON.date()) == ()
    assert not book.positions(quiet)
    real = Fill("e9", "20261113-conf3lse1005-VUAG", "VUAG", 486, Decimal(99), FRI)
    again = tmp_path / "again"  # the buy is still told: its own fill is booked, once
    told = SimpleNamespace(fills=lambda: [real])
    said = conformance._caught_up(
        again,
        told,  # type: ignore[arg-type]
        account("223"),
        paper.Door(223),
        MON,
    )
    assert [(f.execution_id, f.price) for f in book.fills(again)] == [("e9", Decimal(99))]
    assert said == ("VUAG: 486 held under this run's own stop, booked from the broker",)
    assert book.positions(again) == {"VUAG": 486}
    odd = tmp_path / "odd"  # earlier fills that net to other than the 486 held: one stand-in
    early = [Fill("e1", "20261113-conf3-VUAG", "VUAG", 500, Decimal(98), FRI)]
    early.append(Fill("e2", "20261113-conf4-VUAG", "VUAG", -14, Decimal(98), FRI))
    early.append(Fill("e3", "20261113-conf5-VUAG", "VUAG", -100, Decimal(98), FRI))
    told = SimpleNamespace(fills=lambda: early)
    conformance._caught_up(odd, told, account("223"), paper.Door(223), MON)  # type: ignore[arg-type]
    assert book.positions(odd) == {"VUAG": 486}
    assert [f.execution_id for f in book.fills(odd)] == ["orphan-20261116-VUAG"]


def test_a_share_the_broker_holds_with_no_book_and_no_stop_is_booked_from_its_own_fills_and_sold_and_one_not_its_own_is_left_named(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """17 Dec: 486 held, no stop, no book, fills of a conformance run's own: booked, sold, the
    account quiet; 5 SMGB whose fills are no conformance run's are left held, and named."""
    root = tmp_path / "conformance"
    mine = Fill("e9", "20261113-conf3lse1005-VUAG", "VUAG", 486, Decimal(99), FRI)
    other = Fill("e8", "20261113-desk-SMGB", "SMGB", 5, Decimal(99), FRI)
    both = (
        paper.Holding("DU1", "VUAG", "STK", "GBP", Decimal(486)),
        paper.Holding("DU1", "SMGB", "STK", "GBP", Decimal(5)),
    )
    said = conformance_parts.booked(
        root, paper.Account(both, ()), paper.Door(223), MON.date(), [mine, other]
    )
    assert said == ("VUAG: 486 held under this run's own stop, booked from the broker",)
    assert book.positions(root) == {"VUAG": 486}
    reads = {"account": paper.Account(both[:1], ())}  # the stray SMGB is another test's, below
    monkeypatch.setattr(paper, "read", lambda _door: reads["account"])
    monkeypatch.setattr(listing, "kept", lambda *_: {})
    monkeypatch.setattr(book, "collect", lambda *_: None)

    def send(at: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        clearance.require(at, MON, order.order_id)
        reads["account"] = paper.Account((), ())
        book._record(at, [Fill("s1", order.order_id, "VUAG", -486, Decimal(99), MON.date())])
        return SimpleNamespace(order_id=order.order_id, reason=None, filled=486)

    monkeypatch.setattr(book, "send", send)
    door = paper.Door(223)
    sold_ = conformance._settled(root, None, door, reads["account"], MON, "LSE")  # type: ignore[arg-type]
    assert sold_ == ("20261113-conf8lse1005-VUAG: sold 486 of 486 VUAG",)
    assert clearance.check(root, MON, door).found == ()
    reads["account"] = paper.Account(both[1:], ())  # the stray stays held and is named
    assert any("SMGB" in f for f in clearance.check(root, MON, door).found or ())
    assert not book.positions(root)


def test_shares_a_died_run_bought_whose_stop_was_since_cancelled_are_booked_from_its_own_kept_fills(  # noqa: E501 the card names this check
    tmp_path: Path,
) -> None:
    """15 Dec 20:06 a US run bought 486 NVDA and died before its book was written; the next run
    cancelled its stop, so no stop and no fill of today speaks for them. The run kept its own
    trail of the buy and its fills: the shares are booked to the run book from it."""
    root = tmp_path / "conformance"
    root.mkdir()
    ref = "20261214-conf3us2005-NVDA"
    trail = [("order_id", "event", "at", "shares"), (ref, "sent", "2026-12-15T20:06:02+00:00", "")]
    trail += [(ref, "fill", f"2026-12-15T20:06:0{s}+00:00", n) for s, n in ((3, "100"),) * 3]
    trail += [(ref, "fill", "2026-12-15T20:06:04+00:00", "186")]
    with (root / "order_times.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(trail)
    now = datetime(2026, 12, 18, 15, 5, tzinfo=UTC)
    held = paper.Account((paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(486)),), ())
    quiet = SimpleNamespace(fills=lambda: ())  # the broker tells only the fills of today
    said = conformance._caught_up(root, quiet, held, paper.Door(232), now)  # type: ignore[arg-type]
    assert book.positions(root) == {"NVDA": 486}
    assert any("NVDA" in s and "486" in s for s in said)


def test_a_share_the_book_holds_beyond_the_runs_own_stop_is_sold_and_the_account_found_quiet(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """17 Dec: the book holds 1372 SMGB, the run's own stop is for 1371: the run sells the lot
    (the stop goes with the sale) and finds the account quiet."""
    root, held = tmp_path / "conformance", {"SMGB": 1372}
    stop = paper.Resting(
        "1", "7", "223", "DU1", "SMGB", "SELL", Decimal(1371), "STP", "9", OLD,
        "PreSubmitted", Decimal(1371), Decimal(100),
    )  # fmt: skip
    smgb = paper.Account((paper.Holding("DU1", "SMGB", "STK", "GBP", Decimal(1372)),), (stop,))
    reads = {"account": smgb}
    monkeypatch.setattr(paper, "read", lambda _door: reads["account"])
    monkeypatch.setattr(listing, "kept", lambda *_: {})
    monkeypatch.setattr(book, "positions", lambda _root, *_: dict(held))
    monkeypatch.setattr(book, "collect", lambda *_: None)

    def send(at: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        clearance.require(at, MON, order.order_id)
        held.clear()
        reads["account"] = paper.Account((), ())
        return SimpleNamespace(order_id=order.order_id, reason=None, filled=1372)

    monkeypatch.setattr(book, "send", send)
    door = paper.Door(223)
    said = conformance._settled(root, None, door, smgb, MON, "LSE")  # type: ignore[arg-type]
    assert said == ("20261113-conf8lse1005-SMGB: sold 1372 of 1372 SMGB",)
    assert clearance.check(root, MON, door).found == ()


def test_every_way_a_conformance_run_can_end_leaves_the_shares_booked_once_from_its_own_trail(
    tmp_path: Path,
) -> None:
    """18 Dec: an earlier run bought 50 NVDA and sold them out, today's run bought 50 more and
    died before its book was written; the broker holds 50. The earlier round trip must not hide
    them: the buy and its sale are told apart, and the 50 are booked once, never twice."""
    root = tmp_path / "conformance"
    root.mkdir()
    trail = [("order_id", "event", "at", "shares")]
    trail += [("20261215-conf3us2005-NVDA", "fill", "2026-12-15T20:06:03+00:00", "50")]
    trail += [("20261215-conf9us2006-NVDA", "fill", "2026-12-15T20:07:03+00:00", "50")]
    trail += [("20261218-conf3us2053-NVDA", "fill", "2026-12-18T20:54:03+00:00", "50")]
    with (root / "order_times.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(trail)
    now = datetime(2026, 12, 18, 20, 56, tzinfo=UTC)
    held = paper.Account((paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(50)),), ())
    quiet = SimpleNamespace(fills=lambda: ())
    for _ in range(2):
        conformance._caught_up(root, quiet, held, paper.Door(232), now)  # type: ignore[arg-type]
    assert book.positions(root) == {"NVDA": 50}


def test_the_486_nvda_a_died_run_left_are_booked_from_its_own_run_never_from_the_runs_its_stop_sold(  # noqa: E501 the card names this check
    tmp_path: Path,
) -> None:
    """18 Dec 21:40: the broker holds 486 NVDA, no book, no stop. Each run of the line bought one
    share and sold it, bought the zoo's share and sold it, and bought the desk's size, which its
    stop sold (a stop's sale is never in the trail). The last, 14 Dec 20:05, died after its 486
    filled: they are booked from that run's own fills, never the earlier runs' summed."""
    root = tmp_path / "conformance"
    root.mkdir()
    at = "2026-12-14T20:05:00+00:00"
    trail: list[tuple[str, ...]] = [("order_id", "event", "at", "shares")]
    for run in ("us1733", "us1800", "us2005"):
        for step in ("conf1", "conf2", "zoo_conf4", "zoo_conf5"):
            trail.append((f"20261214-{step}{run}-NVDA", "fill", at, "1"))
        for n in ("100", "100", "100", "186"):
            trail.append((f"20261214-conf3{run}-NVDA", "fill", at, n))
    with (root / "order_times.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(trail)
    now = datetime(2026, 12, 21, 14, 35, tzinfo=UTC)
    held = paper.Account((paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(486)),), ())
    quiet = SimpleNamespace(fills=lambda: ())
    said = conformance._caught_up(root, quiet, held, paper.Door(232), now)  # type: ignore[arg-type]
    assert book.positions(root) == {"NVDA": 486}
    assert any("NVDA" in s and "486" in s for s in said)


def test_two_runs_of_one_line_at_the_same_minute_on_different_days_are_two_runs_and_only_the_latest_is_booked(  # noqa: E501 the card names this check
    tmp_path: Path,
) -> None:
    """A run of NVDA at 20:05 on 11 Dec ended clean (its 486 sold by its stop); one at 20:05 on
    14 Dec died after its 486 filled. The broker holds 486, no book, no stop: only the latest's."""
    root = tmp_path / "conformance"
    root.mkdir()
    trail: list[tuple[str, ...]] = [("order_id", "event", "at", "shares")]
    for day in ("20261211", "20261214"):
        for step in ("conf1", "conf2", "zoo_conf4", "zoo_conf5"):
            trail.append((f"{day}-{step}us2005-NVDA", "fill", "2026-12-15T20:05:00+00:00", "1"))
        for n in ("100", "100", "100", "186"):
            trail.append((f"{day}-conf3us2005-NVDA", "fill", "2026-12-15T20:05:00+00:00", n))
    with (root / "order_times.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(trail)
    now = datetime(2026, 12, 21, 14, 35, tzinfo=UTC)
    held = paper.Account((paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(486)),), ())
    quiet = SimpleNamespace(fills=lambda: ())
    said = conformance._caught_up(root, quiet, held, paper.Door(232), now)  # type: ignore[arg-type]
    assert book.positions(root) == {"NVDA": 486}
    assert any("NVDA" in s and "486" in s for s in said)


def test_the_one_vusa_a_run_died_buying_is_booked_from_its_accepted_buy_and_a_clean_line_is_not(  # noqa: E501 the card names this check
    tmp_path: Path,
) -> None:
    """15 Dec 08:57: a London run sent its zoo's one-share VUSA buy, the broker accepted it, and
    the run died before any fill was kept; the next run cancelled its stop, so the broker holds
    1 VUSA on no book under no stop. The run's own trail is the proof: that share is booked.
    VUAG, whose last run ended clean, is left for the day's check to name."""
    root = tmp_path / "conformance"
    root.mkdir()
    at = "2026-12-14T14:19:00+00:00"
    trail: list[tuple[str, ...]] = [("order_id", "event", "at", "shares")]
    for symbol, run, big in (("VUSA", "lse1418", ("348", "99")), ("VUAG", "lse1420", ("40",))):
        for step in ("conf1", "conf2", "zoo_conf4", "zoo_conf5"):
            trail.append((f"20261211-{step}{run}-{symbol}", "fill", at, "1"))
        for n in big:
            trail.append((f"20261211-conf3{run}-{symbol}", "fill", at, n))
        whole = str(sum(int(n) for n in big))
        trail.append((f"20261211-conf9{run}-{symbol}", "fill", at, whole))
    died, then = "20261214-zoo_conf4lse0857-VUSA", "2026-12-15T08:57:52+00:00"
    trail += [(died, "sent", then, ""), (died, "accepted", then, "")]
    with (root / "order_times.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(trail)
    now = datetime(2026, 12, 21, 9, 5, tzinfo=UTC)
    both = (
        paper.Holding("DU1", "VUSA", "STK", "GBP", Decimal(1)),
        paper.Holding("DU1", "VUAG", "STK", "GBP", Decimal(1)),
    )
    account, quiet = paper.Account(both, ()), SimpleNamespace(fills=lambda: ())
    said = conformance._caught_up(root, quiet, account, paper.Door(223), now)  # type: ignore[arg-type]
    assert book.positions(root) == {"VUSA": 1}
    assert any("VUSA" in s for s in said)


def test_leftover_orders_are_cancelled_alone_and_nothing_is_sold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    left = _rest("223", "7", "left-over-stop")
    held = replace(_rest("223", "8", "held-lines-stop"), symbol="IITU")
    account = paper.Account((), (left, held, _rest("222", "9", "desks-own")))
    asked = list[str]()

    def ended(_wire: object, _send: object, numbers: list[str], _door: object) -> dict[str, str]:
        asked.extend(numbers)
        return {"7": "Cancelled"}

    monkeypatch.setattr(conformance_parts, "cancel", ended)
    monkeypatch.setattr(
        conformance_parts, "paper", SimpleNamespace(dial=lambda talk: talk(None, None))
    )
    monkeypatch.setattr(book, "send", lambda *_: pytest.fail("a sale was sent"))
    said = conformance_parts.cancel_leftovers(paper.Door(223), account, {"IITU"})
    assert asked == ["7"]
    assert len(said) == 1 and "left-over-stop" in said[0]


def test_a_leftover_sale_the_broker_never_fills_is_tried_once_more_as_a_limit_under_the_last_price(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 Dec 08:45 and 08:53: the market sale of the one VUSA share a died run left was
    accepted and never filled, so the share stayed and barred every London run. One share an
    earlier run's own book holds; its market sale ends unfilled; the settling tries once more,
    a limit sale of that one share under the line's last price, and when it fills says so."""
    root, held = tmp_path / "conformance", {"SMGB": 1}
    smgb = paper.Account((paper.Holding("DU1", "SMGB", "STK", "GBP", Decimal(1)),), ())
    monkeypatch.setattr(paper, "read", lambda _door: smgb)
    monkeypatch.setattr(listing, "kept", lambda *_: {})
    monkeypatch.setattr(book, "positions", lambda _root, *_: dict(held))
    monkeypatch.setattr(book, "collect", lambda *_: None)
    monkeypatch.setattr(conformance_parts, "_live", lambda *_: Decimal("5.000"))
    sent: list[Sale] = []

    def send(_at: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        sent.append(order)
        if order.limit is None:  # accepted, never filled in its time, then cancelled
            return SimpleNamespace(order_id=order.order_id, reason="not filled", filled=0)
        held.clear()
        return SimpleNamespace(order_id=order.order_id, reason=None, filled=order.quantity)

    monkeypatch.setattr(book, "send", send)
    said = conformance._settled(root, None, paper.Door(223), smgb, MON, "LSE")  # type: ignore[arg-type]
    assert [s.limit is None for s in sent] == [True, False], f"one market, one limit: {sent}"
    retry = sent[1]
    assert retry.quantity == 1 and retry.order_id != sent[0].order_id, retry
    assert retry.limit is not None and Decimal(0) < retry.limit < Decimal("5.000"), retry
    assert any("sold 1 of 1 SMGB" in s for s in said), said
