"""day_send - a held line whose issuer closes it, or that an ISA may no longer hold, is named on
the day and bought no more, while its sales go: lived through London's own round (BIC-11)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import FOUR, RATES, ROOM, quiet
from test_balanced_first_day import EVE, FIRST, LINE, _prices
from test_running import _desk

from desk import balanced, book, halt, rounds
from desk import notices as listing
from desk.broker import Pretend
from desk.day_send import rule_refusal
from desk.orders import Order, Settings, stop_under
from desk.running_notes import Desk, notes

HEAD = "symbol,kind,day,source\n"
NOTICES = (
    f"{HEAD}CMOD,issuer closure,2027-01-29,the issuer's notice\n"
    "IDTL,ISA eligibility change,2027-01-15,the ISA manager\n"
    "VUAG,compulsory redemption,2027-02-12,the exchange's notice\n"
    "ISF,issuer closure,2027-01-29,a line nobody holds\n"
)
#: each line's shares against its aim, in parts of the capital: one to sell, three to top up
OFF = {"VUAG": "0.05", "SGLN": "-0.04", "CMOD": "-0.04", "IDTL": "-0.04"}
WIDE = Settings(ROOM.capital * 20, new_lines=20, lines=20)  #: the planted holdings' own room


def _morning(root: Path, notices: str) -> tuple[dict[str, int], Desk, Pretend]:
    """The year's first morning, when the month-end re-set trades: the four lines held off their
    aims, and a share of VUSA, which the master has since marked as one no ISA can hold. What
    London's round changed in each line's shares, the desk, and its broker."""
    barred = replace(LINE["VUSA"], isa=False)
    prices = {(barred if ln.symbol == "VUSA" else ln): s for ln, s in _prices().items()}
    broker, made = Pretend(prices, {}), _desk(root)[0]

    def kept(today: date) -> tuple[Mapping[object, object], set[str]]:
        return {ln: [b for b in s if b.day < today] for ln, s in prices.items()}, set()

    desk = Desk(made.root, ROOM, made.post, lambda _: RATES, made.hot, kept, made.door)  # type: ignore[arg-type]
    (root / balanced.BALANCED_SWITCH).write_text(" ".join(FOUR) + "\n", encoding="utf-8")
    book.record_rates(root, EVE, RATES)
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    broker.open(EVE)
    close = {ln.symbol: s[-1].close for ln, s in saved.items()}
    wants = {"VUSA": 1}
    for s, off in OFF.items():
        wants[s] = aims[s][0] + int(
            ROOM.capital * Decimal(off) / close[s] / RATES[LINE[s].currency]
        )
    for s, n in wants.items():
        line, at = barred if s == "VUSA" else LINE[s], close[s]
        name, fx = f"{EVE:%Y%m%d}-rsi2_pullback-{s}", RATES[line.currency]
        order = Order(name, line, n, at, fx, stop_under(line, at), session=EVE)
        assert book.send(root, broker, order, WIDE).filled == n
    (root / "notices.csv").write_text(notices, encoding="utf-8")
    broker.open(FIRST)
    quiet(root, FIRST)
    before = book.positions(root)
    _round(desk, broker)
    after = book.positions(root)
    return {s: after.get(s, 0) - n for s, n in before.items()}, desk, broker


def _round(desk: Desk, broker: Pretend) -> None:
    now = datetime(FIRST.year, FIRST.month, FIRST.day, 8, 5, tzinfo=UTC)
    rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type] # the pretend broker


def _named(root: Path) -> list[str]:
    return [n.words for n in notes(root) if "LIFECYCLE" in n.words]


def test_a_held_line_being_closed_or_barred_from_an_isa_is_named_and_bought_no_more(
    tmp_path: Path,
) -> None:
    plain, _, _ = _morning(tmp_path / "plain", HEAD)
    assert plain["VUAG"] < 0 < min(plain[s] for s in ("SGLN", "CMOD", "IDTL")), plain

    root = tmp_path / "desk"
    moved, desk, broker = _morning(root, NOTICES)
    assert moved["VUAG"] < 0, "a line being redeemed is still sold"
    assert moved["SGLN"] > 0, "a line with no notice is still topped up"
    assert (moved["CMOD"], moved["IDTL"]) == (0, 0), "a line with a notice was bought again"
    said = "\n".join(_named(root))
    for words in (
        "LIFECYCLE CMOD (held): issuer closure on 2027-01-29, per the issuer's notice",
        "LIFECYCLE IDTL (held): ISA eligibility change on 2027-01-15, per the ISA manager",
        "LIFECYCLE VUAG (held): compulsory redemption on 2027-02-12, per the exchange's notice",
    ):
        assert said.count(words) == 1, (words, said)
    assert "LIFECYCLE VUSA (held)" in said, "held, and the master says no ISA can hold it"
    isf = "LIFECYCLE ISF (researched): issuer closure on 2027-01-29, per a line nobody holds"
    assert isf in said, "nobody holds it, and it is researched"
    assert "ISF (held)" not in said, "nobody holds it"
    listed = {b.order_id: b.reason for v in halt.morning(root, FIRST).values() for b in v}
    assert "issuer closure" in listed[f"{EVE:%Y%m%d}-balanced-CMOD"]
    _round(desk, broker)
    assert "\n".join(_named(root)) == said, "told once a day, not once a round"
    left_out = list[str]()  #: a round with none of them in it: stopped trading, still held
    listing.tell_held(root, {}, FIRST, lambda _, words: left_out.append(words))
    assert [w.split()[1] for w in left_out] == ["CMOD", "IDTL", "VUAG", "ISF"], left_out

    torn, bad = _morning(tmp_path / "torn", "CMOD closes soon\n")[0], tmp_path / "torn"
    assert torn["VUAG"] < 0 and all(torn[s] == 0 for s in ("SGLN", "CMOD", "IDTL")), torn
    assert any("notices.csv" in n.words for n in notes(bad)), "a list it cannot read is told"


@pytest.mark.parametrize(
    "row",
    [
        b"CMOD,issuer closure,2027-01-29",
        b"CMOD,issuer closure,2027-01-29, ",
        b"CMOD,closing,2027-01-29,the issuer",
        b"CMOD,issuer closure,29/01/2027,the issuer",
        b"CMOD,issuer closure,2027-01-29,the issuer\xff",
        b'CMOD,issuer closure,2027-01-29,"the issuer\nSGLN,issuer closure,2027-01-29,the issuer',
        b'CMOD,issuer closure,2027-01-29,"the issuer\nSGLN,issuer closure,2027-01-29,the issuer"',
    ],
)
def test_a_row_that_is_not_whole_stops_every_buy_by_the_files_name(
    tmp_path: Path, row: bytes
) -> None:
    kept = tmp_path / listing.NOTICES_ON
    assert rule_refusal(tmp_path, "a", LINE["SGLN"], {}, ()) is None, "no list, no notice"
    kept.write_bytes(HEAD.encode() + b" cmod ,issuer closure,2027-01-29,the issuer\n\n")
    assert rule_refusal(tmp_path, "a", LINE["SGLN"], {}, ()) is None, "a whole list, another line"
    assert "issuer closure" in (rule_refusal(tmp_path, "a", LINE["CMOD"], {}, ()) or "")[0]
    kept.write_bytes(HEAD.encode() + row + b"\n")
    assert listing.NOTICES_ON in (rule_refusal(tmp_path, "a", LINE["SGLN"], {}, ()) or "")[0]
