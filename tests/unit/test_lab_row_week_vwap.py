"""g735's page: a fund's first close 1 per cent under its weekly average price, till back."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_week_vwap import WEEK_VWAP_BLOCKS

FUNDS = {"g735-SPY": "SPY", "g735-QQQ": "QQQ", "g735-IWM": "IWM"}  #: each row and its fund
Shape = tuple[str, str, str]  #: a day's high, low and close
CALM: Shape = ("100", "100", "100")
MONDAY: Shape = ("101", "99", "100")
DAYS = tuple(date(2018, 1, 1) + timedelta(7 * (n // 5) + n % 5) for n in range(135))  #: weekdays


def _held(name: str, told: dict[int, Shape], heavy: int = 0) -> list[int]:
    """The days, the first being 1 and a Monday, as day 121 is, after whose closes the row is in;
    each day calm but those told, and one, `heavy`, of three times the volume."""
    bars = []
    for n, day in enumerate(DAYS, 1):
        high, low, close = (Decimal(part) for part in told.get(n, CALM))
        bars.append(Bar(day, close, high, low, close, 3000 if n == heavy else 1000))
    wants = card_rows.one(name).asked([bars], DAYS)[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_the_week_average_price_row_runs_its_pages_cases() -> None:
    """The page's cases A to D, then each edge: the distance, the sale and the first 120 days."""
    assert list(WEEK_VWAP_BLOCKS) == ["first_close_under_week_average"]
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    fell = {122: ("100", "97", "97.5"), 123: ("98", "96", "96.5"), 124: ("99.5", "97", "99")}
    begun = {119: ("100", "96", "96.5"), 120: ("97", "95", "96"), 121: ("103", "99.5", "99.6")}
    late = {124: ("100", "96", "96.5"), 125: ("97", "95", "96"), 126: ("96", "94", "95.5")}
    heavy = {121: MONDAY, 122: ("100", "97", "97.8")}
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        assert _held(name, {121: MONDAY} | fell) == [122, 123]
        assert _held(name, begun) == [], "a run begun in the first 120 days is no first day"
        assert _held(name, {121: MONDAY, 122: MONDAY, 123: MONDAY} | late) == [124, 125]
        assert _held(name, heavy, heavy=122) == [], "the average is not weighed by volume"
        assert _held(name, heavy) == [122]
        assert _held(name, {122: ("102", "99", "99")}) == [], "1 per cent under exactly is no buy"
        assert _held(name, {122: ("102.1", "99", "99")}) == [122, 123, 124, 125]
        assert _held(name, {120: begun[120]}) == []
        assert _held(name, {121: begun[121]}) == [121, 122, 123, 124, 125]
        assert _held(name, {125: ("102.1", "99", "99")}) == [125], "a close on the average sells"
