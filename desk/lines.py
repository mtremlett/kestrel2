"""lines - THE INSTRUMENT MASTER. Facts about a line come from here, never from its name."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from desk import venues

#: UK transaction tax on a purchase, by kind of instrument, the one table (NS-05); a sale
#: pays none. A fund or an exchange-traded product pays nil. A UK share pays stamp duty, half
#: of one per cent of what is paid (collected as stamp duty reserve tax when bought
#: electronically); a share of a company registered in Ireland, Ireland's stamp duty, one per
#: cent, in London too. Which a line is, is a fact recorded on it: its `uk_tax`.
NO_TAX, STAMP_DUTY, IRISH_DUTY = Decimal(0), Decimal("0.005"), Decimal("0.01")
#: A London share's duty by the country its ISIN names, where the company is registered: one
#: registered anywhere else (Jersey, say, whose register may sit in or out of the UK) has no
#: named duty, and is refused until it has (`named_duty`, data-stamp-duty-named).
SHARE_DUTY = {"GB": STAMP_DUTY, "IE": IRISH_DUTY}

#: Each London line's kind, the key to the table above (NS-05): a `fund` is exempt by regulation
#: (the issuer's UCITS fund); a `note` is an exchange-traded product, debt of an issuer outside
#: the UK, nil as the law reads and NOT YET SEEN on a broker's contract note (data-stamp-duty).
FUNDS = frozenset(
    "SMGB IITU VHYG ISF VUSA VUAG EQQQ IDTL ICDU IUSU ICSU IESU IISU SMH"
    " XMWX EIMI CBU7 CBU0 CMOD IWDP ERNS CSPX CNDX SEMI IGLT".split()
)
NOTES = frozenset(
    "3LGO 2MU 5QQQ IB1T SGLN AI3 3SMH SOX4 MUSK 3NVD 3AMD 3ANT"
    " 3LSI 5SPY MAG5 3CON 3TSL SPLT LPLA 3LUS QQQ3 2BUL 3SGO 3GOS 3SSI COPA 3BAS"
    " 1GIS 3XLF SGDX 3SLV 3PLT".split()
)


def valid_isin(isin: str) -> bool:
    """Twelve characters, two capital letters first, the last a Luhn digit over the rest."""
    if len(isin) != 12 or not (isin[:2].isalpha() and isin.isalnum() and isin.upper() == isin):
        return False
    if not isin[-1].isdigit():
        return False
    digits = "".join(str(int(c, 36)) for c in isin)
    total = sum(
        (d := int(c)) * 2 - 9 * (d * 2 > 9) if i % 2 else int(c)
        for i, c in enumerate(reversed(digits))
    )
    return total % 10 == 0


@dataclass(frozen=True)
class Line:
    symbol: str
    venue: str  #: "LSE" or "US"; each venue keeps its own calendar
    currency: str  #: the currency its prices are quoted in: "GBP" or "USD"
    leverage: int  #: how many times its market's daily move the line makes; 1 when plain
    uk_tax: Decimal = NO_TAX  #: the part of a purchase's value paid in UK tax, from the table
    #: Whether a UK stocks and shares ISA can hold the line, and whether a UK retail customer
    #: can buy it: yes or no once recorded, never assumed, and None until somebody has.
    isa: bool | None = None
    retail: bool | None = None
    #: Closes that moved further than the store believes a market moves, recorded as real,
    #: by day: a crash or a jump, confirmed, never a split (the archive must adjust those).
    real_moves: frozenset[tuple[date, Decimal]] = field(default_factory=frozenset)
    #: Splits and consolidations, confirmed by a second free source or a published notice, by
    #: the first day at the new price: the number the old price is multiplied by (500 for a
    #: consolidation of 500 to 1, 0.5 for a split of 2 to 1), outside a market's move. The
    #: store adjusts the older bars only if the bar's jump is that ratio; never a guessed one.
    splits: frozenset[tuple[date, Decimal]] = field(default_factory=frozenset)
    #: Sessions of its venue on which the line did not trade, recorded: a suspension,
    #: confirmed, so the store finds no gap there.
    suspended: frozenset[date] = field(default_factory=frozenset)
    #: The market the line tracks and the reference data that says so (the issuer's factsheet, or
    #: the company itself): lines on one index share one underlying (R-RUNNER-157, canon B3).
    underlying: str = ""
    source: str = ""
    #: The ISIN, the twelve-character international id the issuer and the broker both give
    #: (R-PAPER-3); None only for a reference series that is no security.
    isin: str | None = None
    #: The first day of each change of the currency its prices are quoted in, recorded from the
    #: issuer's notice, never inferred from the bars: the step that day is the unit, not a move.
    requoted: frozenset[date] = field(default_factory=frozenset)
    #: The first day whose bars the store keeps, where the archive's older ones are in another
    #: unit than its newer: earlier bars are dropped with one fault, never rescaled by a guess.
    starts: date | None = None
    #: `stated`: an inverse or leveraged fund's signed factor (never 0 or beyond 5), and the factor
    #: the broker's contract details or the issuer's page state (quoted in `source` with the date
    #: read, never from the name): they must agree. `leverage` is its magnitude; it sizes and stops.
    stated: int | None = None
    cited: int | None = None
    #: Its prices have dividends and splits added back: recorded, never read from the name.
    adjusted: bool = False

    @property
    def factor(self) -> int:
        """The signed factor: as recorded, else the plain leverage."""
        return self.leverage if self.stated is None else self.stated

    @property
    def inverse(self) -> bool:
        """Whether the line moves against its market (a negative recorded factor)."""
        return self.factor < 0

    def __post_init__(self) -> None:
        if self.venue not in venues.RULES:
            raise ValueError(f"{self.symbol}: no calendar for venue {self.venue!r}")
        if self.currency not in ("GBP", "USD"):
            raise ValueError(f"{self.symbol}: no price is quoted in {self.currency!r}")
        if type(self.leverage) is not int or self.leverage < 1:
            raise ValueError(
                f"{self.symbol}: leverage {self.leverage!r} is not a whole one or more"
            )
        if type(self.uk_tax) is not Decimal or self.uk_tax not in (NO_TAX, *SHARE_DUTY.values()):
            raise ValueError(f"{self.symbol}: no UK tax on a purchase is {self.uk_tax!r}")
        if self.uk_tax and self.venue != "LSE":
            raise ValueError(f"{self.symbol}: a {self.venue} line pays no UK tax")
        if not {type(self.isa), type(self.retail)} <= {bool, type(None)}:
            raise ValueError(
                f"{self.symbol}: whether an ISA can hold it and a retail customer buy it is"
                f" yes, no or unrecorded, not {self.isa!r} and {self.retail!r}"
            )
        if self.isin is not None and not valid_isin(self.isin):
            raise ValueError(f"{self.symbol}: {self.isin!r} is not an ISIN with a good check digit")
        self._factor()
        self._records()

    def _factor(self) -> None:
        if self.stated is None:
            if self.cited is not None:
                raise ValueError(f"{self.symbol}: source's factor {self.cited} is not stated")
            return
        if not 1 <= abs(self.stated) <= 5:
            raise ValueError(f"{self.symbol}: factor {self.stated} is 0 or beyond 5 times")
        if abs(self.stated) != self.leverage:
            raise ValueError(
                f"{self.symbol}: factor {self.stated} is not its magnitude {self.leverage}"
            )
        if self.cited != self.stated:
            raise ValueError(
                f"{self.symbol}: factor {self.stated} disagrees with its source's {self.cited}"
            )
        if not self.source:
            raise ValueError(f"{self.symbol}: factor {self.stated} cites no source")

    def holes(self, days: Collection[date], first: date, last: date) -> list[date]:
        """THE ONE RULE OF A HOLE (R-RUNGS-40): each session of the line's venue from first to
        last, read from the one calendar, on which it holds no bar (days) and is not suspended.
        The hover, the greenkeeper and the ladder's pre-flight (`lab/market.py` gaps) read it."""
        held = frozenset(days) | self.suspended
        return [d for d in venues.sessions(self.venue, first, last) if d not in held]

    def _records(self) -> None:
        if any(not r.is_finite() or r <= 0 or r == 1 for _, r in self.splits):
            raise ValueError(f"{self.symbol}: a split's ratio must be positive and not one")
        shut = [d for d in sorted(self.suspended) if venues.sessions(self.venue, d, d) != (d,)]
        if shut:
            raise ValueError(f"{self.symbol}: {shut[0]} is no {self.venue} session to suspend")


#: The frozen lines, by the operator's rulings of 13 November 2026 (docs/DECISIONS.md). SPY,
#: QQQ and GLD, US funds a UK ISA cannot buy, leave for VUAG (the S&P 500), EQQQ (the Nasdaq
#: 100) and IDTL (US Treasuries of twenty years and more, which London prices in dollars):
#: thirteen in London and seven in the US. GLD is gone; SPY and QQQ stay only as price
#: references (REFERENCE below), never traded, until the callers outside this module read
#: REFERENCE instead of LINES (docs/PLAN.md, data-isa-twins).
#: Each row records whether an ISA can hold its lines and whether a retail customer can buy
#: them. IB1T, a note on bitcoin, has been open to retail since 8 October 2025 and shut out
#: of a stocks and shares ISA since 6 April 2026. The leveraged three are as their issuers
#: say, where an ISA's platform offers them.
#: Each with its leverage: 3LGO, 2MU and 5QQQ make three, two and five times their market's
#: daily move. None pays UK tax on a purchase: the thirteen in London are eight funds (SMGB,
#: IITU, VHYG, ISF, VUSA, VUAG, EQQQ, IDTL), exempt by regulation, and five exchange-traded
#: products, debt of an issuer outside the UK (3LGO, 2MU, 5QQQ, IB1T, SGLN), nil as the law
#: reads and still to be seen on a broker's contract note (docs/DECISIONS.md, the data lane's).
#: What a second free source confirms about the archive's bars (14 November 2026): the old
#: desk's Stooq daily bars (stooq_store_matrix) give the same closes and volumes on each of
#: these days, the closes exactly as the archive gives them. 2MU's and 5QQQ's days are real
#: moves of a leveraged line that the one-day range test cannot tell from a bad bar. 5QQQ's
#: 22 August 2024 is no consolidation (17 November 2026): Stooq's closes run on unbroken
#: from 28p in December 2022 to 111p in August 2024, and the archive's bars before the day
#: are exactly a hundredth of them, pounds where the later ones are pence; the archive's
#: jump (x489.5) is that hundred and a market that rose fivefold, over a gap of 432 sessions.
#: Scaled by 500 they stood 5 times too high; so the line starts on 22 August 2024.
#: 3LGO's history (17 November 2026): the archive's answer holds one bar, the latest, so the line
#: lives on its shelf: Stooq's daily bars from 4 June 2015, none before in any free source, and
#: 79 sessions missing in the seven months after (thin trading, volumes of hundreds; no second
#: source holds a bar on one of them, so none is recorded as a suspension). The shelf ends on the
#: day it was last made; each session since that the broker's and the archive's daily bars lack
#: is bridged from the five-minute bars the store holds (`bars.bridged`, 30 days back), else
#: it parks the line as missing, rightly. Enough has gathered when the archive's own bars alone
#: reach the ladder's `lab.verdict.MIN_BARS`; the line then needs no shelf, joined harmlessly.
#: 2MU's box (17 November 2026): the four moves below are the only ones the store parks it
#: for, and each is needed (without one, that day parks it). Stooq's closes of 26 September
#: and 19 December 2024 and 4 April 2025 are the archive's to the penny. 5 August 2024 is a
#: two-day fall: the archive dropped 2 August as a bad bar, where Stooq has it (close 20.99,
#: down 26%) and then 19.11 on the 5th. The "fifth" is 24 October 2025: the archive's bar
#: of no volume, 54% up, is dropped; Stooq has 66.50 that day, so the drop is right.
MOVES = {
    "2MU": (
        (2024, 8, 5, "19.10699951171875"),
        (2024, 9, 26, "27.74300048828125"),
        (2024, 12, 19, "17.080999755859375"),
        (2025, 4, 4, "8.165"),
    ),
    "5QQQ": ((2025, 4, 7, "0.345"), (2025, 4, 8, "0.4295000076293945")),
    "SGLN": ((2013, 4, 15, "17.870"),),  # gold's crash day: open 18.76, low 17.715, down 8%
    # 2000-2009 (17 November 2026), the archive's closes; Stooq has each day too, its closes a
    # constant factor off (dividend-adjusted: AAPL 1.19, NVDA 1.09; AMD exact): the same moves.
    "AAPL": ((2000, 9, 29, "0.4598209857940674"),),  # fell 52% on a profit warning
    "NVDA": ((2000, 4, 5, "0.19101600348949432"), (2004, 8, 6, "0.0785830020904541")),
    "AMD": ((2008, 9, 29, "4.289999961853027"), (2008, 9, 30, "5.25")),  # range 3 to 6, then up
}
#: Each line's ISIN, as the broker's contract details give it (the conformance tapes of 14
#: November 2026); IDTL's as IBKR lists it (23 November: IE00BSKRJX20 is E20Y).
ISINS = dict(
    pair.split(":")
    for pair in (
        "3LGO:IE00B8HGT870 2MU:IE00BKT66K01 SMGB:IE00BMC38736 IITU:IE00B3WJKG14"
        " VHYG:IE00BK5BR626 5QQQ:XS2399364152 ISF:IE0005042456 VUSA:IE00B3XXRP09"
        " SGLN:IE00B4ND3602 VUAG:IE00BFMXXD54 EQQQ:IE0032077012 IB1T:XS2940466316"
        " IDTL:IE00BSKRJZ44 AAPL:US0378331005 TSLA:US88160R1014 NVDA:US67066G1040"
        " SPCX:US84615Q1031 MSTR:US5949724083 AMD:US0079031078 MU:US5951121038"
        " SPY:US78462F1030 QQQ:US46090E1038"
    ).split()
)
#: Where each line's bars start, once the archive's older ones are in another unit (above).
STARTS = {"5QQQ": date(2024, 8, 22)}
#: Each line's underlying market and the factsheet (or company) that names it, never the ticker.
UNDERLYING = {
    "3LGO": ("GOLD", "WisdomTree 3x Daily Long Gold factsheet"),
    "SGLN": ("GOLD", "iShares Physical Gold ETC factsheet"),
    "2MU": ("MU", "Leverage Shares 2x Long Micron factsheet"),
    "MU": ("MU", "Micron Technology"),
    "SMGB": ("MVIS US LISTED SEMICONDUCTOR 25", "VanEck Semiconductor UCITS ETF factsheet"),
    "IITU": ("S&P 500 INFORMATION TECHNOLOGY", "iShares S&P 500 IT Sector UCITS ETF factsheet"),
    "VHYG": (
        "FTSE ALL-WORLD HIGH DIVIDEND YIELD",
        "Vanguard FTSE All-World High Div Yield factsheet",
    ),
    "5QQQ": ("NASDAQ 100", "WisdomTree NASDAQ 100 5x Daily Leveraged factsheet"),
    "EQQQ": ("NASDAQ 100", "Invesco EQQQ NASDAQ-100 UCITS ETF factsheet"),
    "QQQ": ("NASDAQ 100", "Invesco QQQ Trust factsheet"),
    "ISF": ("FTSE 100", "iShares Core FTSE 100 UCITS ETF factsheet"),
    "VUSA": ("S&P 500", "Vanguard S&P 500 UCITS ETF factsheet"),
    "VUAG": ("S&P 500", "Vanguard S&P 500 UCITS ETF Accumulating factsheet"),
    "SPY": ("S&P 500", "SPDR S&P 500 ETF Trust factsheet"),
    "IB1T": ("BITCOIN", "iShares Bitcoin ETP factsheet"),
    "IDTL": ("US TREASURIES 20+ YEAR", "iShares USD Treasury Bond 20+yr UCITS ETF factsheet"),
    "AAPL": ("AAPL", "Apple Inc."),
    "TSLA": ("TSLA", "Tesla Inc."),
    "NVDA": ("NVDA", "NVIDIA Corp."),
    "SPCX": ("SPCX", "Space Exploration Technologies Corp."),
    "MSTR": ("MSTR", "Strategy Inc."),
    "AMD": ("AMD", "Advanced Micro Devices Inc."),
}
LINES = tuple(
    Line(
        symbol,
        venue,
        currency,
        int(leverage),
        NO_TAX,
        isa,
        retail,
        frozenset((date(*day), Decimal(close)) for *day, close in MOVES.get(symbol, ())),
        frozenset(),
        frozenset(),
        *UNDERLYING[symbol],
        isin=ISINS[symbol],
        starts=STARTS.get(symbol),
    )
    for venue, currency, isa, retail, symbols in (
        ("LSE", "GBP", True, True, "3LGO:3 2MU:2 SMGB:1 IITU:1 VHYG:1 5QQQ:5 ISF:1 VUSA:1 SGLN:1"),
        ("LSE", "GBP", True, True, "VUAG:1 EQQQ:1"),
        ("LSE", "GBP", False, True, "IB1T:1"),
        ("LSE", "USD", True, True, "IDTL:1"),
        ("US", "USD", True, True, "AAPL:1 TSLA:1 NVDA:1 SPCX:1 MSTR:1 AMD:1 MU:1"),
        ("US", "USD", False, False, "SPY:1 QQQ:1"),
    )
    for symbol, leverage in (entry.split(":") for entry in symbols.split())
)
#: SPY and QQQ, which a UK retail customer cannot buy (VUAG and EQQQ are their tradeable twins):
#: readable as reference series, never traded (R-PAPER-16). They sit in LINES only until the
#: callers that still take them from there (conformance, the Mansfield rule) move to this.
REFERENCE = tuple(line for line in LINES if line.retail is False)

#: Five more US lines, watched and never traded (not in LINES, so no caller can buy, rank or
#: rehearse them): the polled round needs 27 lines to reach its floor (desk.keeper.POLLED).
WATCHED = tuple(
    Line(symbol, "US", "USD", 1, NO_TAX, None, None, underlying=symbol, source=name, isin=isin)
    for symbol, name, isin in (
        ("MSFT", "Microsoft Corp.", "US5949181045"),
        ("AMZN", "Amazon.com Inc.", "US0231351067"),
        ("GOOGL", "Alphabet Inc.", "US02079K3059"),
        ("META", "Meta Platforms Inc.", "US30303M1027"),
        ("AVGO", "Broadcom Inc.", "US11135F1012"),
    )
)
#: Ten London lines he named (his 12:4x, 29 Nov) and 3ANT (his 3 Dec),
#: studied and never traded (not in LINES): each
#: in pounds, ISIN from the broker's contract details (29 Nov, client 241), leverage and underlying
#: from the issuer's own page that day (leverageshares.com; BlackRock's): six exchange-traded notes
#: (no UK tax as the law reads, as 3LGO), four funds. ISA and retail
#: UNKNOWN (None) where no page or contract detail read shows it, never guessed. ISA, read 4 Dec
#: 2026 on leverageshares.com, each product's page: "is SIPP and ISA eligible, subject to
#: availability on your SIPP or ISA platform" and "ISA: Eligible" (ISA_CITED, the seven ETPs).
#: The four iShares pages say nothing of an ISA, so theirs stays unknown; retail is stated on
#: no issuer page, so it stays unknown for all.
ISA_CITED = frozenset("AI3 3SMH SOX4 MUSK 3NVD 3AMD 3ANT".split())
STUDIED = tuple(
    Line(
        symbol, "LSE", "GBP", leverage, NO_TAX, True if symbol in ISA_CITED else None,
        underlying=what, source=name, isin=isin,
    )
    for symbol, leverage, what, name, isin in (
        ("AI3", 3, "SOLACTIVE US ARTIFICIAL INTELLIGENCE", "Leverage Shares 3x Long AI ETP page",
         "XS2779861751"),
        ("3SMH", 3, "MVIS US LISTED SEMICONDUCTOR 25",  # through SMH, the ETF its page names
         "Leverage Shares 3x Long Semiconductors ETP page", "XS2399367502"),
        ("SOX4", 4, "NYSE SEMICONDUCTOR", "Leverage Shares 4x Long Semiconductors ETP page",
         "XS2779861082"),
        ("MUSK", 3, "SPCX", "Leverage Shares 3x Long SpaceX ETP page", "XS3388189477"),
        ("3NVD", 3, "NVDA", "Leverage Shares 3x Long NVIDIA ETP page", "XS2820604770"),
        ("3AMD", 3, "AMD", "Leverage Shares 3x Long AMD ETP page", "XS2337090422"),
        ("ICDU", 1, "S&P 500 CAPPED 35/20 CONSUMER DISCRETIONARY",
         "iShares S&P 500 Consumer Discretionary Sector UCITS ETF page", "IE00B4MCHD36"),
        ("IUSU", 1, "S&P 500 CAPPED 35/20 UTILITIES",
         "iShares S&P 500 Utilities Sector UCITS ETF page", "IE00B4KBBD01"),
        ("ICSU", 1, "S&P 500 CAPPED 35/20 CONSUMER STAPLES",
         "iShares S&P 500 Consumer Staples Sector UCITS ETF page", "IE00B40B8R38"),
        ("IESU", 1, "S&P 500 CAPPED 35/20 ENERGY", "iShares S&P 500 Energy Sector UCITS ETF page",
         "IE00B42NKQ00"),
        ("3ANT", 3, "ANTHROPIC", "IBKR contract details, read 3 Dec 2026: LS 3X L ANTHROPIC ETP",
         "XS3556798455"),
    )
)  # fmt: skip
#: The tickers he named on 14 Dec 2026 ("add ... ensure we have price data across all timeframes"),
#: each asked of the paper broker that day (contract details, client 241): symbol, venue, currency,
#: leverage, what it tracks, the broker's own name for it, ISIN. Studied and never traded; ISA and
#: retail unrecorded. SMH is VanEck's fund (SMGB's ISIN) in dollars, LPLA a Jersey note in dollars.
#: ANT, in New York only, is Anthropic PBC Class A. The broker lists no IHSU, and ICSI is ICSU.
NAMED_14_DEC = tuple(
    Line(
        symbol,
        venue,
        cur,
        lev,
        NO_TAX,
        underlying=what,
        source=f"IBKR contract details, read 14 Dec 2026: {name}",
        isin=isin,
    )
    for symbol, venue, cur, lev, what, name, isin in (
        ("3LSI", "LSE", "GBP", 3, "SILVER", "WT SILVER 3X DAILY LEVERAGED", "XS3306516876"),
        ("5SPY", "LSE", "GBP", 5, "S&P 500", "LS 5X LONG SPY ETP", "XS2399364582"),
        ("MAG5", "LSE", "GBP", 5, "MAGNIFICENT 7", "LEVERAGE SHARES 5X LONG MAGN", "XS2779861249"),
        ("3CON", "LSE", "GBP", 3, "COIN", "LS 3X LONG COIN", "XS2399367254"),
        ("3TSL", "LSE", "GBP", 3, "TSLA", "LEVERAGE SHARES 3X TESLA ETP", "XS2757381400"),
        ("SPLT", "LSE", "GBP", 1, "PLATINUM", "ISHARES PHYSICAL PLATINUM", "IE00B4LHWP62"),
        (
            "IISU",
            "LSE",
            "GBP",
            1,
            "S&P 500 CAPPED 35/20 INDUSTRIALS",
            "ISH S&P500 INDUSTRIALS",
            "IE00B4LN9N13",
        ),
        (
            "SMH",
            "LSE",
            "USD",
            1,
            "MVIS US LISTED SEMICONDUCTOR 25",
            "VANECK SEMICONDUCTOR ETF",
            "IE00BMC38736",
        ),
        ("LPLA", "LSE", "USD", 2, "PLATINUM", "WT PLATINUM 2X DLY LEVERAGED", "JE00B2NFV134"),
        ("ANT", "US", "USD", 1, "ANTHROPIC", "ANTHROPIC PBC-CL A", "US03703U1079"),
    )
)
UNKNOWN_TO_BROKER = {
    "IHSU": "the broker has no security definition for it",
    "ICSI": "the broker has no security definition for it; he meant ICSU",
}
#: The London line of six of the ten kinds the board judges (`lab.universe_parts.BROAD`), RB-396,
#: and CBU0: watched, so the desk's own round asks the broker's listing of each. Currency,
#: ISIN, ISA and fund (Irish UCITS, so no duty: FUNDS) are the issuer's own words, each page's
#: link in tests/unit/test_lines.py (ISSUERS).
#: NOT TRADED: XMWX, whose place in an ISA its issuer does not state; CBU7, Treasuries of 3 to 7
#: years, for which the broker gave no definition on 22 Dec; CBU0, Treasuries of 7 to 10 years as
#: IEF is, the board's fund, whose listing is not yet kept. Retail is stated for none.
BOARD = tuple(
    Line(
        symbol, "LSE", currency, 1, NO_TAX, isa,
        underlying=what, source=f"{page}, read 22 Dec 2026", isin=isin,
    )
    for symbol, currency, isa, what, page, isin in (
        ("XMWX", "GBP", None, "MSCI WORLD EX USA", "DWS factsheet of 30 Nov 2026",
         "IE0006WW1TQ4"),
        ("EIMI", "USD", True, "MSCI EMERGING MARKETS IMI", "iShares UK page 264659",
         "IE00BKM4GZ66"),
        ("CBU7", "USD", True, "US TREASURIES 3-7 YEAR", "iShares UK page 253744",
         "IE00B3VWN393"),
        ("CBU0", "USD", True, "US TREASURIES 7-10 YEAR", "iShares UK page 253745",
         "IE00B3VWN518"),
        ("CMOD", "USD", True, "BLOOMBERG COMMODITY", "Invesco UK factsheet of 30 Nov 2026",
         "IE00BD6FTQ80"),
        ("IWDP", "GBP", True, "FTSE EPRA NAREIT DEVELOPED DIVIDEND+", "iShares UK page 251801",
         "IE00B1FZS350"),
        ("ERNS", "GBP", True, "IBOXX GBP LIQUID IG ULTRASHORT", "iShares UK page 258120",
         "IE00BCRY6441"),
    )
)  # fmt: skip
#: Every studied line is one of his named: watched too, so none is left out of the light.
WATCHED = (*WATCHED, *NAMED_14_DEC, *STUDIED, *BOARD)
#: LINES STRATEGIES WAIT FOR (the notes' survey of 27 Dec 2026), data only: on the research list
#: (`lab.universe.UNIVERSE`), which the night refreshes and the greenkeeper fills, and in no list
#: above, so no round asks one in market hours, no rule buys one and none has a kept listing.
#: Currency as the archive quoted each on 27 Dec 2026 (pence is GBP). Factor and ISIN from the
#: issuer: Leverage Shares' and SDS's pages read that day; WisdomTree's, iShares' and
#: Direxion's as a web search of their own sites gave them. ISA and retail are unrecorded.
#: Left out: UVXY and SVXY, whose factor is no whole number; SARK, whose factor may have changed;
#: 3USL, 3UKL, 3LOI, 3LNV, 2OIG, 3XLE and SXLG, whose archive prices step 7 to 370 times in a day
#: or over a gap with no notice read that says why, so pence, pounds or a split is not known.
_PAGE = "issuer's site, read 27 Dec 2026"
AWAITED = tuple(
    Line(
        symbol, venue, currency, abs(factor), NO_TAX, underlying=what, source=f"{issuer} {_PAGE}",
        isin=isin, stated=None if factor == 1 else factor, cited=None if factor == 1 else factor,
    )
    for venue, issuer, rows in (
        ("LSE", "WisdomTree", (
            ("3LUS", "GBP", 3, "S&P 500", "IE00B7Y34M31"),
            ("QQQ3", "USD", 3, "NASDAQ 100", "IE00BLRPRL42"),
            ("2BUL", "GBP", 2, "GOLD", "JE00B2NFTL95"),
            ("3SGO", "GBP", -3, "GOLD", "IE00B6X4BP29"),
            ("3GOS", "USD", -3, "GOLD", "IE00B6X4BP29"),
            ("3SSI", "GBP", -3, "SILVER", "XS3306517924"),
            ("COPA", "USD", 1, "COPPER", "GB00B15KXQ89"),
            ("3BAS", "GBP", -3, "EURO STOXX BANKS", "XS2637076568"),
            ("1GIS", "GBP", -1, "UK LONG GILT FUTURE", "IE00BF4TW560"),
        )),
        ("LSE", "Leverage Shares", (
            ("3XLF", "GBP", 3, "XLF", "XS2399369540"),
            ("SGDX", "GBP", -3, "GDX", "XS3072228334"),
            ("3SLV", "GBP", 3, "SILVER", "XS2472195952"),
            ("3PLT", "GBP", 3, "PLTR", "XS2663694680"),
        )),
        ("LSE", "iShares", (
            ("CSPX", "USD", 1, "S&P 500", "IE00B5BMR087"),
            ("CNDX", "USD", 1, "NASDAQ 100", "IE00B53SZB19"),
            ("SEMI", "GBP", 1, "MSCI ACWI IMI SEMICONDUCTORS", "IE000I8KRLL9"),
            ("IGLT", "GBP", 1, "UK GILTS", "IE00B1FZSB30"),
        )),
        ("US", "ProShares", (
            ("SDS", "USD", -2, "S&P 500", None),
            ("VIXY", "USD", 1, "VIX SHORT-TERM FUTURES", None),
            ("VIXM", "USD", 1, "VIX MID-TERM FUTURES", None),
        )),
        ("US", "Direxion", (
            ("SPXS", "USD", -3, "S&P 500", None),
            ("SOXS", "USD", -3, "NYSE SEMICONDUCTOR", None),
            ("TZA", "USD", -3, "RUSSELL 2000", None),
            ("FAZ", "USD", -3, "FINANCIAL SELECT SECTOR", None),
        )),
    )
    for symbol, currency, factor, what, isin in rows
)  # fmt: skip
#: The plain American funds among them, each by the archive's own name for it that day.
AWAITED += tuple(
    Line(symbol, "US", "USD", 1, NO_TAX, underlying=what, source="the archive's name, 27 Dec 2026")
    for symbol, what in (
        ("FXB", "BRITISH POUND"),
        ("UDN", "US DOLLAR INDEX, BEARISH"),
        ("IWY", "RUSSELL TOP 200 GROWTH"),
        ("IWX", "RUSSELL TOP 200 VALUE"),
        ("IWP", "RUSSELL MID-CAP GROWTH"),
        ("IWS", "RUSSELL MID-CAP VALUE"),
        ("EIDO", "MSCI INDONESIA"),
        ("KSA", "MSCI SAUDI ARABIA"),
        ("QAT", "MSCI QATAR"),
        ("UAE", "MSCI UAE"),
        ("KWT", "MSCI KUWAIT"),
    )
)
#: EVERY LINE THE DESK MAY TRADE, the master's one list of them (O217): the desk's lines (the
#: references among them, sent only to be refused) and each line the zoo alone trades, every one
#: a typed line above, its ISA and retail status as recorded, never guessed. The zoo picks only
#: from it (desk/intraday.py zoo_lines), and what reads the book reads it (the gate's standing,
#: go-flat, the messenger, the rounds, the stop's move), so a fill on any line here blinds none.
#: The board's four beyond LINES (RB-396): the zoo's rules and a board ticket may buy them, the
#: desk's own rules never do, and the canary, which prices LINES alone, never asks them.
BOARD_TRADED = "EIMI CMOD IWDP ERNS".split()
TRADED: tuple[Line, ...] = (*LINES, *(line for line in BOARD if line.symbol in BOARD_TRADED))
#: Each traded line's listing as the desk kept it from the broker: the broker's number for it and
#: how many times the line's currency its prices are (100 is pence). These are the listings kept on
#: 21 Dec 2026 (desk/listings/2026-12-21.json, in the data folder), the last four on 22 Dec
#: (listings/2026-12-22.json); a line made tradable adds its own row from the newest day's file in
#: listings/, never a typed guess.
BROKER_LISTINGS = {
    symbol: (contract, int(unit))
    for symbol, contract, unit in (
        row.split(":")
        for row in (
            "3LGO:123981892:100 2MU:425171998:100 SMGB:458512497:1 IITU:212969319:100"
            " VHYG:385044561:1 5QQQ:532462978:100 ISF:13444223:100 VUSA:107968728:1"
            " SGLN:86656185:100 VUAG:366244330:1 EQQQ:35628280:100 IB1T:824113953:1"
            " IDTL:181150836:1 AAPL:265598:1 TSLA:76792991:1 NVDA:4815747:1 SPCX:890493863:1"
            " MSTR:272110:1 AMD:4391:1 MU:9939:1 SPY:756733:1 QQQ:320227571:1"
            " EIMI:153454131:1 CMOD:262067279:1 IWDP:46625972:100 ERNS:136370317:1"
        ).split()
    )
}


def untradable(
    lines: Collection[Line], listed: Mapping[str, tuple[str, int]] | None = None
) -> list[str]:
    """Why each line that may not be traded may not (RB-450), by name: no kept listing of the
    broker's recorded, one in a unit its currency has not, or its ISA not confirmed."""
    known, why = BROKER_LISTINGS if listed is None else listed, []
    for line in lines:
        if line.symbol not in known:
            why.append(f"{line.symbol}: no kept broker listing, so its price unit is not known")
        elif (unit := known[line.symbol][1]) != 1 and (line.currency, unit) != ("GBP", 100):
            why.append(f"{line.symbol}: its kept listing prices {line.currency} in {unit}ths")
        elif line.isa is None:
            why.append(f"{line.symbol}: whether an ISA can hold it is not confirmed")
    return why


#: Refused as the master loads, so as the line is made tradable, not by a red check next morning.
if _REFUSED := untradable(TRADED):
    raise ValueError(f"not tradable: {'; '.join(_REFUSED)}")


def one_each(*lists: tuple[Line, ...]) -> tuple[Line, ...]:
    """The lists joined, each ticker once on each market: entries alike in every fact become
    one, and two that disagree are refused by the ticker's name, never one silently chosen."""
    held: dict[tuple[str, str], Line] = {}
    for line in (line for each in lists for line in each):
        if held.setdefault((line.symbol, line.venue), line) != line:
            raise ValueError(f"{line.symbol}: listed twice on {line.venue} with different facts")
    return tuple(held.values())


#: Every line the keeper's polled rounds ask: the traded lines, the watched, the studied, each once
#: (his 30 Nov, "add the other ten into the zoo"); `keeper.POLLED`'s floors count them.
POLLED_LINES = one_each(TRADED, WATCHED, STUDIED)
CURRENCY = {"LSE": "GBP", "US": "USD"}  #: each venue's own currency, the master's fact


def held(venue: str, symbol: str) -> Line:
    """The polled or waited line a held ticker is, else the plain one in its venue's currency."""
    plain = Line(symbol, venue, CURRENCY[venue], 1)
    known = (*POLLED_LINES, *AWAITED)
    return next((x for x in known if (x.venue, x.symbol) == (venue, symbol)), plain)


_BY_SYMBOL = {line.symbol: line for line in POLLED_LINES}
#: The seven easily traded lines whose years of five- and one-minute bars are pulled (`python -m
#: desk.history_write deep`), chosen on their spreads before any rule is run on them (his 12 Dec).
DEEP_LINES = tuple(_BY_SYMBOL[s] for s in "NVDA TSLA AAPL AMD MSFT MU ISF".split())


def named_duty(line: Line) -> Decimal:
    """The duty a purchase of the line pays by name (data-stamp-duty-named): none outside
    London; a London fund or note nil by its symbol (FUNDS, NOTES); a London share by the
    country of registration its ISIN names (SHARE_DUTY). A London share with no ISIN, or one
    registered anywhere else, has no named duty and is refused by name, never priced at a guess."""
    if line.venue != "LSE" or line.symbol in FUNDS | NOTES:
        return NO_TAX
    duty = SHARE_DUTY.get((line.isin or "")[:2])
    if duty is None:
        raise ValueError(f"{line.symbol}: a London share of ISIN {line.isin} has no named duty")
    return duty


#: The master's own lines pay their named duty, read once as it loads: a line whose recorded
#: tax is not its named one stops the desk at its start, naming it, never trades at it.
_UNNAMED = [ln.symbol for ln in (*POLLED_LINES, *AWAITED) if ln.uk_tax != named_duty(ln)]
if _UNNAMED:
    raise ValueError(f"{', '.join(_UNNAMED)}: a UK tax on a purchase not the one it is named")

#: The pound in dollars at the archive, kept as a reference series (never traded), and the band
#: its close must lie in, in dollars, to be trusted (R-PAPER-22). The pound stood above two dollars
#: in 2007 (the archive's own closes), so the band is one to three: a pence figure or the dollar's
#: own inverse still lies outside it.
POUND, DOLLARS = Line("GBPUSD=X", "US", "USD", 1), (Decimal(1), Decimal(3))


TAG = "-ADJUSTED"  #: ends the symbol of a reference series' dividend-adjusted twin (R-RUNGS-9)
#: Each reference series again, its prices adjusted for dividends and splits by the archive, kept
#: beside the as-traded series under its own name, never in place of it.
ADJUSTED = tuple(replace(line, symbol=line.symbol + TAG, adjusted=True) for line in REFERENCE)


#: What "simply holding the market" means, the one yardstick the desk's profit is set beside
#: (AG-04): VUAG, the S&P 500 in pounds with its dividends kept in, where SPY stood.
YARDSTICK = next(line for line in LINES if line.symbol == "VUAG")
