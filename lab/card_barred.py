"""card_barred - WHICH CARD'S ROW MAY HAVE NO PAPER TICKET, WHATEVER ITS PRICES SAY.

`barred` says why, in words, read from the row and the desk's own lines: the ticket
(`judge_ticket`), the hand-off and the places on trial (`judge_trial`) all ask it. It reads no
price, and nothing of the ticket's, so the code that judges may load it."""

from desk.lines import TRADED
from lab import card_board, card_rows
from lab.ladder_parts import PROXIES
from lab.universe_parts import BROAD

#: a United States fund -> the London one the desk buys for it: each kind's, and the S&P 500's
TWIN = dict(BROAD.values()) | {us: london for london, us in PROXIES.items()}
DESK_FILL = "next_open"  #: the one fill of a card's that the desk's rounds, after an open, can meet


def barred(strategy: str) -> str:
    """Why a card's row may have no ticket whatever its prices say: it is not confirmed or not
    frozen, or the desk cannot trade it as it was judged; "" when it may, or it is no card's."""
    if strategy not in card_board.names():
        return ""
    if why := card_board.gate(strategy):
        return why
    row = card_rows.one(strategy, card_rows.CARDS)
    if row.fill != DESK_FILL:
        done = card_board.TRADED_AT[row.fill]
        return f"it trades at {done}, and the desk buys only at the next open"
    london = {line.symbol: line for line in TRADED}
    for fund in row.lines:
        if card_board._listed(fund).factor != 1:
            return f"{fund} is leveraged or short"
        if fund not in TWIN:
            return f"no London fund on file stands for {fund}"
        if TWIN[fund] not in london:
            return f"{TWIN[fund]}, which stands for {fund}, is not a line the desk trades"
    return ""
