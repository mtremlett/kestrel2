"""doubt - WHAT A RED PRICE CHECK FOUND, on paper (O848): kept for its day or until a green check.
A buy of a line it names is refused, and one priced far under its live price; all else goes."""

import csv
import re
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, date, datetime
from pathlib import Path

from desk.halt import Blocker, Stopped
from desk.orders import Order

DOUBTED = "prices_in_doubt-{}.txt"  #: in the desk's records, a day's: a row each red check
ROW_FRONT = "the quality record: "  #: how each row begins, as the pre-flight names that check
#: a finding on a price, as quality.against_record words it: nothing else said names a line
FOUND = "(?:held close|no daily bar held) "


def _today() -> date:
    return datetime.now(UTC).date()


def keep(root: Path, day: date, found: str) -> None:
    """Add what a red check found to the day's; nothing found is a green check, which ends it."""
    path = root / DOUBTED.format(day)
    if found:
        with path.open("a", encoding="utf-8") as kept:
            kept.write(f"{' '.join(found.split())}\n")
    else:
        path.unlink(missing_ok=True)


def _named(path: Path, symbol: str) -> str:
    """Why the line is not bought, each cause the day's red checks gave; "" for one not named."""
    rows = path.read_text(encoding="utf-8").splitlines()  # bounded: one day's checks
    if not rows or not all(row.startswith(ROW_FRONT) for row in rows):
        raise ValueError(f"{path}: not the desk's record of prices in doubt")
    wrong = re.compile(rf"(?<= ){re.escape(symbol)}(?: [-\d]+)?: {FOUND}[^;]*")
    causes = dict.fromkeys(cause for row in rows for cause in wrong.findall(row))
    return f"{symbol} is not bought today: {'; '.join(causes)}" if causes else ""


def ask(root: Path, order: Order, tell: Callable[[str, str], None]) -> None:
    """Refuse a buy the doubt reaches (Stopped). A named line is told once, and so is a record that
    cannot be read, which refuses nothing; neither telling ever fails the round."""
    path, symbol, live, lost = root / DOUBTED.format(_today()), order.line.symbol, order.market, ""
    if not path.exists():
        return
    try:
        why = _named(path, symbol)
    except (OSError, ValueError) as unread:
        why, lost = "", f"the prices in doubt cannot be read, which holds back no buy: {unread}"
    if why or lost:
        with suppress(OSError, ValueError, csv.Error):  #: the round's own note then fails by name
            tell(f"trouble price check {symbol if why else 'unread'}", why or lost)
    elif live is not None and live - order.price > live / 10:
        why = f"{symbol} sized on {order.price}, more than a tenth under the live {live}"
    if why:
        raise Stopped(Blocker.GATE, f"{order.order_id}: {why}")
