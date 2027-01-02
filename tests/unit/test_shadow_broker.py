"""The shadow desk's own pretend broker (RB-892): it trades, remembers and dials nothing."""

import ast
import socket
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import shadow_day
from desk.lines import LINES
from desk.orders import Leg, Order, Sale, charges
from desk.shadow_broker import Shadow

ROOT = Path(__file__).resolve().parents[2]
NEVER = {"socket", "subprocess", "desk.paper", "desk.placing", "desk.gateway", "desk.messenger"}


def _imported(module: str, seen: set[str]) -> set[str]:
    path = ROOT / (module.replace(".", "/") + ".py")
    if module in seen or not module.startswith("desk.") or not path.exists():
        seen.add(module)
        return seen
    seen.add(module)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for name in node.names:
                _imported(name.name, seen)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "desk":
                for name in node.names:
                    _imported(f"desk.{name.name}", seen)
            else:
                _imported(node.module, seen)
    return seen


def test_the_shadow_desks_broker_fills_rests_stops_remembers_and_reaches_no_broker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A buy, a moved stop, a sale, a stop sale and a cancel, each found again by a fresh one."""
    assert hasattr(shadow_day, "broker"), "the shadow desk has no broker to trade"

    def refuse(*_: object) -> None:
        raise OSError("no connection may leave the shadow desk")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    prices: dict[str, Decimal] = {"VUSA": Decimal("100")}

    def made() -> Shadow:
        return shadow_day.broker(
            tmp_path,
            prices.get,
            lambda _: Decimal("1"),
            lambda: datetime(2026, 12, 24, 10, 0, tzinfo=UTC),
        )

    vusa = next(line for line in LINES if line.symbol == "VUSA")
    on = date(2026, 12, 24)
    buy = Order("b1", vusa, 10, Decimal("99"), Decimal("1"), Decimal("90"), session=on)
    report = made().place(buy)
    assert report.reason is None
    assert [(f.quantity, f.price) for f in report.fills] == [(10, Decimal("100"))]
    assert made().report("b1") == report and made().report("never") is None
    assert made().holdings() == (("VUSA", 10),) and made().stops() == (("VUSA", 10),)
    model = charges(vusa, Leg.BUY, 10, Decimal("100"), Decimal("1")).total
    assert made().costs() == {report.fills[0].execution_id: model} and model > 0

    made().restop("VUSA", Decimal("95"))
    made().place(Sale("s1", vusa, 4))
    assert made().holdings() == (("VUSA", 6),) and made().stops() == (("VUSA", 6),)
    assert made().place(Sale("s2", vusa, 99)).reason
    assert made().holdings() == () and made().stops() == ()
    assert made().place(Sale("s3", vusa, 1)).fills == ()

    made().place(Order("b2", vusa, 10, Decimal("99"), Decimal("1"), Decimal("95")))
    assert made().look() == ()
    assert made().holdings() == (("VUSA", 10),)
    del prices["VUSA"]
    assert made().look() == ("VUSA",) and made().stops() == (("VUSA", 10),)
    prices["VUSA"] = Decimal("94")
    made().look()
    made().look()
    assert made().holdings() == () and made().stops() == ()
    sold = made().fills()[-1]
    assert (sold.price, sold.quantity) == (Decimal("94"), -10)
    stopped = charges(vusa, Leg.STOP, 10, Decimal("94"), Decimal("1")).total
    assert made().costs()[sold.execution_id] == stopped

    prices["VUSA"] = Decimal("100")
    made().place(Order("b3", vusa, 5, Decimal("99"), Decimal("1"), Decimal("90")))
    made().cancel_stop("VUSA")
    assert made().stops() == () and made().holdings() == (("VUSA", 5),)
    with pytest.raises(ValueError, match="no stop"):
        made().restop("VUSA", Decimal("95"))
    assert made().cancel() == ()
    low = Order("l1", vusa, 5, Decimal("99"), Decimal("1"), Decimal("90"), limit=Decimal("99"))
    assert made().place(low).fills == ()
    assert made().place(Sale("l2", vusa, 5, limit=Decimal("101"))).fills == ()

    made().place(Sale("s4", vusa, 5))
    for many, left in ((15, ()), (12, (("VUSA", 3),))):  # a desk sale that eats the zoo's shares
        made().place(Order("b5", vusa, 10, Decimal("99"), Decimal("1"), Decimal("90")))
        made().place(
            Order("20261224-zoo_a-VUSA", vusa, 5, Decimal("99"), Decimal("1"), Decimal("90"))
        )
        made().place(Sale("s5", vusa, many))
        assert made().stops() == left and made().holdings() == left
    made().place(Sale("20261224-zoo_s-VUSA", vusa, 3))

    made().place(Order("b6", vusa, 5, Decimal("99"), Decimal("1"), Decimal("90")))
    made().cancel_stop("VUSA")
    made().place(Order("20261224-zoo_b-VUSA", vusa, 3, Decimal("99"), Decimal("1"), Decimal("90")))
    assert made().sides() == ((), (("VUSA", 3),))  # never the desk's unstopped five
    made().place(Sale("s6", vusa, 5))
    prices["VUSA"] = Decimal("89")
    made().look()
    assert made().holdings() == () and made().stops() == ()
    prices["VUSA"] = Decimal("100")

    del prices["VUSA"]
    unfilled = made().place(Order("b4", vusa, 5, Decimal("99"), Decimal("1"), Decimal("90")))
    assert unfilled.fills == () and unfilled.reason

    assert (tmp_path / shadow_day.FOLDER).is_dir()
    assert [p.name for p in tmp_path.iterdir()] == [shadow_day.FOLDER]
    assert not _imported("desk.shadow_broker", set()) & NEVER
