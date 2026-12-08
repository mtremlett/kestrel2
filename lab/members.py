"""members - THE LISTS' PAST MEMBERS: who was on a published list on a past day, so that a
study of the past is not the survivors' alone. The research list (`lab/universe.py`) holds
today's members only; of the S&P 500 of January 2010, 279 of 500 are still on it.

A list on a past day is today's list with every change since undone, newest first. A member
then is either still on that list today, and is today's line; or it has left it, and is only
a name. A name that left may still be a line of another list (Oracle left the Nasdaq 100 and
is in the S&P 500), under that name or another: each list's record names its own. For most
that left, the free archive keeps no bars, so a study can count them and say so. Being
listed says nothing of bars either: a line's bars may begin after the day asked for.

The record is Wikipedia's table of each list's changes, read on 13 November 2026 and
corrected by hand where it contradicted itself, today's list or the news of the day (the
data lane's decisions, docs/DECISIONS.md). It is one unofficial source and nothing proves it
complete: a leaver it never saw join is taken as a member since 2010. Members are
securities, so two classes of one company's shares count twice. Four rules name a member:

- a company is named by the last ticker it carried on the list, so a change of ticker is no
  change of member (Facebook joined as META), and the company that survives a merger keeps
  its place under the ticker it took;
- a leaver whose ticker another member carried later is named with the year it left: Q.2011
  is Qwest, not the Q of today, so no stranger's bars are read as its own. The name is a
  label, never parsed;
- a change counts from its day: the joiner is a member on it, the leaver is not. The source
  mixes the day of effect with the day before and the day of the news, so a day here can be
  days out, and now and then weeks;
- changes of one day are undone in the order written.

The FTSE 350 is recorded from 5 October 2018, the first day both of Wikipedia's pages,
the FTSE 100's and the FTSE 250's, carry a ticker table: the members each day are the two
pages' last revisions of that day together, a change the pages undid within 14 days is not
one, and a ticker the pages changed for one company (RBS to NWG, BTEM written for Brewin
Dolphin) is that company's, corrected by hand (the data lane's decisions). Its members
quoted in euros, and two trusts the broker cannot name (`universe`), are left out of its past
too, under every ticker they carried. Before that day the record does not reach, and
`bias` says so. Still owed: the funds, a list this desk measured itself on one day: asked
for them, `on` refuses. The FTSE reviews' announcements have no reader (`reconcile` joins one
to the pages, `lab/members_feed.py`). No free source is known for the funds' past members
(an ETF publishes today's holdings, not its history), for the FTSE 350 before 2018 by
ticker, nor for a second 2010-2014 record of the S&P 500 and Nasdaq 100 (the index owners'
archives are paid): all stay unmeasured."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from desk.lines import Line
from lab import universe

#: The days a list can be asked for: from the start of the record to the day `universe`
#: gives for today's lists.
FIRST, LAST = date(2010, 1, 1), date(2026, 11, 13)
#: The lists of `universe` whose past members are not recorded yet.
OWED = ("ETFS",)


@dataclass(frozen=True)
class Change:
    """One member joining a list, or leaving it, from its day on."""

    day: date
    symbol: str
    joined: bool


@dataclass(frozen=True)
class Members:
    """A list's members on one day."""

    day: date
    listed: tuple[Line, ...]  #: still on the list today, in today's order: today's lines
    left: tuple[str, ...]  #: off this list since, in order of name: a name, not a line

    @property
    def survived(self) -> float:
        """The share of that day's members still on the list today: the survivors' bias."""
        return len(self.listed) / (len(self.listed) + len(self.left))


@dataclass(frozen=True)
class Record:
    """Today's list and every change that made it since first, newest first. One that
    contradicts the list, or itself, cannot be made: a member cannot join twice running or
    leave when out, and no change is later than the one before it, or than today's list."""

    today: tuple[Line, ...]
    changes: tuple[Change, ...]
    first: date = FIRST  #: the first day the record reaches

    def __post_init__(self) -> None:
        self.symbols(date.min)

    def symbols(self, day: date) -> set[str]:
        """The members on day, by name: today's, with every change after day undone."""
        names = {line.symbol for line in self.today}
        newer = LAST
        for change in self.changes:
            if change.day > newer:
                raise ValueError(f"{change.symbol} on {change.day}: out of order, after {newer}")
            if change.day <= day:
                break
            newer = change.day
            if change.joined != (change.symbol in names):
                does = (
                    "joins a list it is not on afterwards"
                    if change.joined
                    else "leaves a list it is on afterwards"
                )
                raise ValueError(f"{change.symbol} on {change.day}: {does}")
            names ^= {change.symbol}
        return names


def changes(text: str) -> tuple[Change, ...]:
    """The changes written as days, each followed by its joiners (+) and its leavers (-)."""
    made: list[Change] = []
    day: date | None = None
    for word in text.split():
        if word[0] not in "+-":
            day = date.fromisoformat(word)
        elif day is None:
            raise ValueError(f"{word}: a change before any day")
        else:
            made.append(Change(day, word[1:], word[0] == "+"))
    return tuple(made)


class Disagreement(ValueError):
    """The announcement and the page's revisions name different joiners or leavers."""


def _named(some: set[Change]) -> list[str]:
    return sorted(f"{'+' if c.joined else '-'}{c.symbol}" for c in some)


def reconcile(
    day: date, announced: tuple[Change, ...], before: frozenset[str], after: frozenset[str]
) -> tuple[Change, ...]:
    """A review's changes, once its announcement and the page's members before and after agree
    on every joiner and leaver; else a Disagreement naming each one only a source saw."""
    seen = {Change(day, s, joined=True) for s in after - before}
    seen |= {Change(day, s, joined=False) for s in before - after}
    said = set(announced)
    if said != seen:
        raise Disagreement(
            f"{day}: only the announcement has {_named(said - seen)}, "
            f"only the page has {_named(seen - said)}"
        )
    return tuple(sorted(said, key=lambda c: (not c.joined, c.symbol)))


RECORDS = {
    "SP500": Record(
        universe.SP500,
        changes(
            """
            2026-10-30 +OKTA -KVUE 2026-10-06 +TWLO -WBD -CTVA 2026-10-01 +VYLR 2026-09-21 +BE
            -TAP +P -TTD +ILMN -BLDR 2026-08-18 +RDDT -AVB 2026-08-05 +FERG -EA 2026-06-30 -CAG
            2026-06-29 +HONA 2026-06-22 +MRVL -POOL +FLEX -CPB 2026-06-02 -EPAM 2026-06-01 +FDXF
            2026-05-07 +VEEV -CTRA 2026-04-09 +CASY -HOLX 2026-03-23 +VRT -MTCH +LITE -MOH +COHR
            -LW +ECHO -PAYC 2026-02-09 +CIEN -DAY 2025-12-22 +CRH -LKQ +CVNA -SOLS +FIX -MHK
            2025-12-11 +ARES -K 2025-11-28 +SNDK -IPG 2025-11-04 -EMN 2025-11-03 +Q 2025-10-31
            -KMX 2025-10-30 +SOLS 2025-09-22 +EME -ENPH +HOOD -CZR +APP -MKTX 2025-08-28 +IBKR
            -WBA 2025-07-23 +XYZ -HES 2025-07-18 +TTD -ANSS 2025-07-09 +DDOG -JNPR 2025-05-19
            +COIN -DFS 2025-03-24 +DASH -BWA +TKO -TFX +WSM -CE +EXE -FMC 2024-12-23 +APO -QRVO
            +WDAY -AMTM +LII -CTLT 2024-11-26 +TPL -MRO 2024-10-01 -BBWI 2024-09-30 +AMTM
            2024-09-23 +PLTR -AAL +DELL -ETSY +ERIE -BIO 2024-06-24 +KKR -RHI +CRWD -CMA +GDDY
            -ILMN 2024-05-08 +VST -PXD 2024-04-03 -XRAY -VFC 2024-04-02 +GEV 2024-04-01 +SOLV
            2024-03-18 +SMCI -WHR +DECK -ZION 2023-12-18 +UBER -SEE +JBL -ALK +BLDR -SEDG
            2023-10-18 +HUBB -OGN +LULU -ATVI 2023-10-03 -DXC 2023-10-02 +VLTO 2023-09-18 +BX
            -LNC +ABNB -NWL 2023-08-25 +KVUE -AAP 2023-06-20 +PANW -DISH 2023-05-04 +AXON -FRC
            2023-03-20 +FICO -LUMN 2023-03-15 +BG -SBNY +PODD -SIVB 2023-01-05 -VNO 2023-01-04
            +GEHC 2022-12-22 +STLD -ABMD 2022-12-19 +FSLR -FBHS -MBC 2022-12-15 +MBC 2022-11-01
            +ACGL -TWTR 2022-10-12 +TRGP -NLSN 2022-10-03 +PCG -CTXS +EQT -DRE 2022-09-19 +CSGP
            -PVH +INVH -PENN 2022-06-21 -UA +KDP -UAA +ON -IPGP 2022-06-08 +VICI -CERN
            2022-04-11 -DISCK 2022-04-04 +CPT -PBCT 2022-03-02 +MOH -INFO 2022-02-15 +NDSN -XLNX
            2022-02-03 -GPS 2022-02-02 +CEG 2021-12-20 +SBNY -LEG +SEDG -HBI +FDS -WU 2021-12-14
            +EPAM -KSU 2021-09-20 +MTCH -PRGO +DAY -UNM +BRO -NOV 2021-08-30 +TECH -MXIM
            2021-07-21 +MRNA -ALXN 2021-06-04 -HFC 2021-06-03 +OGN 2021-05-14 +CRL -FLIR
            2021-04-20 +PTC -VAR 2021-03-22 +NXPI -FLS +PENN -SLG +GNRC -XRX +CZR -VNT
            2021-02-12 +MPWR -FTI 2021-01-21 +TRMB -CXO 2021-01-07 +ENPH -TIF 2020-12-21 +TSLA
            -AIV 2020-10-12 -NBL 2020-10-09 +VNT 2020-10-07 +POOL -ETFC 2020-09-21 +ETSY -HRB
            +TER -COTY +CTLT -KSS 2020-06-22 +BIO -ADS +TDY -HOG +TYL -JWN 2020-05-22 +WST -HP
            2020-05-12 +DPZ -CPRI +DXCM -AGN 2020-04-06 -M -RTN 2020-04-03 +OTIS +CARR
            2020-03-03 +IR -XEC 2020-01-28 +PAYC -WCG 2019-12-23 +LYV -AMG +ZBRA -TRIP +STE -MAC
            2019-12-09 +ODFL -STI 2019-12-05 +WRB -VIAB 2019-11-21 +NOW -CELG 2019-10-03 +LVS
            -NKTR 2019-09-26 +NVR -JEF 2019-09-23 +CDW -TSS 2019-08-09 +LDOS -APC +IEX -FL
            2019-07-15 +TMUS -RHT 2019-07-01 +MKTX -LLL 2019-06-07 +AMCR -MAT 2019-06-03 +CTVA
            -FLR 2019-04-02 +DOW -BHF 2019-03-20 -TFCFA -TFCF 2019-03-19 +FOXA +FOX 2019-02-27
            +WAB -GT 2019-02-15 +ATO -NFX 2019-01-18 +TFX -PCG 2019-01-02 +FRC -SCG 2018-12-24
            +CE -ESRX 2018-12-03 +LW -COL +MXIM -AET +FANG -SRCL 2018-11-13 +JKHY -EQT
            2018-11-06 +KEYS -CA 2018-10-11 +FTNT -EVHC 2018-10-01 +ROL -ANDV 2018-09-14 +WCG
            -XL 2018-08-28 +ANET -GGP 2018-07-02 +CPRT -DPS 2018-06-20 +CPAY -TWX 2018-06-18 +BR
            -RRC +HFC -AYI 2018-06-07 +TWTR -MON 2018-06-05 +EVRG -NAVI 2018-05-31 +ABMD -WYN
            2018-04-04 +MSCI -CSRA 2018-03-19 +TTWO -SIG +SIVB -PDCO +NKTR -CHK 2018-03-07 +IPGP
            -SNI 2018-01-03 +HII -BCR 2017-10-13 +NCLH -LVLT 2017-09-18 +CDNS -SPLS 2017-09-01
            +DD -DOW.2017 +SBAC -DD.2017 2017-08-29 +IQV -WFM 2017-08-08 +BHF -AN 2017-07-26
            +DRE -RIG +AOS -BBBY +PKG -MUR +RMD -MNK +MGM -RAI 2017-07-07 +BKR -BHI 2017-06-19
            +HLT -YHOO +ALGN -TDC +ANSS -R +EG -MJN 2017-06-02 +INFO -TGNA 2017-04-05 +IT -DNB
            2017-04-04 +DXC -SWN 2017-03-20 +AMD -URBN +RJF -FTR +ARE -FSLR 2017-03-16 +SNPS
            -HAR 2017-03-13 +DISH -LLTC 2017-03-02 +REG -ENDP 2017-03-01 +CBOE -PBI 2017-02-28
            +INCY -SE 2017-01-05 +IDXX -STJ 2016-12-02 +MAA -OI +EVHC -LM 2016-09-30 +COTY -DO
            2016-09-22 +COO -HOT 2016-09-08 +CHTR -EMC 2016-09-06 +MTD -JCI.2016 2016-07-05 +FTV
            -CPGX 2016-07-01 +LNT -GAS +ALB -TE 2016-06-22 +FBHS -CVC 2016-06-03 +TDG -BXLT
            2016-05-31 +AJG -CCE 2016-05-23 +LKQ -ARG 2016-05-18 +DLR -TWC 2016-05-13 +ALK
            -SNDK.2016 2016-05-03 +AYI -ADT 2016-04-25 +GPN -GME 2016-04-18 +ULTA -THC
            2016-04-08 +UA 2016-04-04 +FL -CAM 2016-03-30 +HOLX -POM +CNC -ESV 2016-03-07 +UDR
            -GMCR 2016-03-04 +AWK -CNX 2016-02-22 +CXO -PCL 2016-02-01 +CFG -PCP +FRT -BRCM
            2016-01-19 +EXR -CB.2016 2016-01-05 +WTW -FOSL 2015-12-29 +CHD -ALTR 2015-12-15
            -CMCSK 2015-12-01 +CSRA -CSC 2015-11-19 +ILMN -SIAL 2015-11-18 +SYF -GNW 2015-11-02
            +HPE -HCBK 2015-10-07 +VRSK -JOY 2015-09-18 +CMCSK +TFCF +NWS 2015-09-02 +UAL -HSP
            2015-08-28 +ATVI -PLL 2015-07-29 +SIG -DTV 2015-07-20 +PYPL -NE 2015-07-08 +AAP -FDO
            2015-07-06 +KHC -KRFT 2015-07-02 +CPGX -ATI 2015-07-01 +JBHT -TEG +BXLT -QEP
            2015-06-11 +QRVO -LO 2015-04-07 +O -WIN 2015-03-23 +AAL -AGN.2015 +EQIX -DNR +SLG
            -NBR +HBI -AVP 2015-03-18 +HSIC -CFN 2015-03-12 +SWKS -PETM 2015-01-27 +HCA -SWY
            +ENDP -COV 2014-12-05 +RCL -BMS 2014-11-05 +LVLT -JBL 2014-09-20 +URI -BTU +UHS -GHC
            2014-08-18 +MNK -RDC 2014-08-06 +DISCK 2014-07-02 +MLM -X 2014-07-01 +AMG -FRX
            2014-06-20 +XEC -IGT 2014-05-08 +AVGO -LSI 2014-05-01 +UAA -BEAM +NAVI -SLM
            2014-04-03 +GOOG 2014-04-02 +ESS -CLF 2014-03-21 +GMCR -WPX 2014-01-24 +TSCO -LIFE
            2013-12-23 +ADS -ANF +MHK -JDSU +META -TER 2013-12-10 +GGP -MOLX 2013-12-02 +ALLE
            -JCP 2013-11-13 +CPRI -NYX 2013-10-29 +RIG -DELL.2013 2013-09-20 +VRTX -AMD +AME
            -SAI 2013-09-10 +DAL -BMC 2013-07-08 +NLSN -S 2013-07-01 +NWSA -APOL 2013-06-21 +ZTS
            -FHN 2013-06-06 +GM -HNZ 2013-05-23 +KSU -DF 2013-05-08 +MAC -CVH 2013-04-30 +REGN
            -PCS 2013-02-15 +PVH -BIG 2013-01-02 +ABBV -FII 2012-12-21 +APTV -TIE 2012-12-11
            +GRMN -RRD 2012-12-03 +DG -CBE 2012-10-10 +PETM -SUN 2012-10-02 +KRFT -ANR
            2012-10-01 +ADT -LXK +PNR -DV 2012-09-05 +LYB -SHLD 2012-07-31 +ESV -GR 2012-07-02
            +STX -PGN 2012-06-29 +MNST -SLE 2012-06-05 +LRCX -NVLS 2012-05-21 +ALXN -MMI
            2012-05-17 +KMI -EP 2012-04-23 +PSX -SVU 2012-04-03 +FOSL -MHS 2012-03-13 +CCI
            -CEG.2012 2011-12-31 +WPX -CPWR 2011-12-20 +TRIP -TLAB 2011-12-16 +BWA -AKS +PRGO
            -MWW +DLTR -WFR 2011-12-12 +GAS -GAS.2011 2011-11-18 +CBE -JNS 2011-10-31 +XYL -ITT
            2011-10-14 +TEL -CEPH 2011-09-23 +MOS -NSM 2011-07-05 +ACN -MI 2011-06-30 +MPC -RSH
            2011-06-01 +ANR -MEE 2011-04-27 +CMG -NOVL 2011-04-01 +BLK -GENZ 2011-03-31 +EW
            -Q.2011 2011-02-28 +COV -MFE 2011-02-25 +JOY -AYE 2011-01-03 +MMI -MDP 2010-12-17
            +CVC -KG +FFIV -EK +NFLX -ODP +NFX -NYT 2010-11-17 +TT -PTV 2010-08-26 +JCI -SII
            2010-07-14 +CB -MIL 2010-06-30 +QEP -STR 2010-06-28 +KMX -XTO 2010-04-29 +CERN -BJS
            2010-03-15 +OKE -BDK 2010-03-01 +WBD -PBG 2010-02-26 +HP -RX 2010-02-16 +BRK-B -BNI
            2010-01-29 +NRG -JAVA
            """
        ),
    ),
    "NASDAQ100": Record(
        universe.NASDAQ100,
        changes(
            """
            2026-10-09 +MRNA -WBD 2026-09-14 -KHC 2026-08-04 -EA 2026-07-07 +SPCX 2026-06-29
            +HONA 2026-06-22 +ALAB -CHTR +CRWV -CTSH +NBIS -INSM +RKLB -VRSK +TER -ZS 2026-05-18
            +LITE -CSGP 2026-04-20 +SNDK -TEAM 2026-01-20 +WMT -AZN 2026-01-09 -VSNT 2026-01-05
            +VSNT 2025-12-22 +ALNY -BIIB +FER -CDW +INSM -GFS +MPWR -LULU +STX -ON +WDC -TTD
            2025-11-06 -SOLS 2025-10-30 +SOLS 2025-07-28 +TRI 2025-07-17 -ANSS 2025-05-19 +SHOP
            -MDB 2024-12-23 +PLTR -ILMN +MSTR -MRNA +AXON -SMCI 2024-11-18 +APP -DLTR 2024-07-22
            +SMCI -WBA 2024-06-24 +ARM -SIRI 2024-03-18 +LIN -SPLK 2023-12-18 +CDW -ALGN +CCEP
            -EBAY +DASH -ENPH +MDB -JD +ROP -LCID +SPLK -ZM 2023-12-14 +TTWO -SGEN 2023-07-17
            +TTD -ATVI 2023-06-20 +ON -RIVN 2023-06-07 +GEHC -FI 2022-12-19 +CSGP -VRSN +RIVN
            -SWKS -NTES +WBD -SPLK +GFS -BIDU +BKR -MTCH +FANG -DOCU 2022-11-21 +ENPH -OKTA
            2022-02-22 +AZN -XLNX 2022-02-02 +CEG 2022-01-24 +ODFL -PTON 2021-12-20 +ABNB -CDW
            +FTNT -FOXA -FOX +PANW -CERN +LCID -CHKP +ZS -TCOM +DDOG -INCY 2021-08-26 +CRWD
            -MXIM 2021-07-21 +HON -ALXN 2020-12-21 +AEP -BMRN +MRVL -CTXS +MTCH -EXPE +OKTA
            -LBTYA -LBTYK +PTON -TTWO +TEAM -ULTA 2020-10-19 +KDP -WDC 2020-08-24 +PDD -NTAP
            2020-07-20 +MRNA -CSGP 2020-06-22 +DOCU -UAL 2020-04-30 +ZM -WTW 2020-04-20 +DXCM
            -AAL 2019-12-23 +ANSS -HAS +CDW -HSIC +CPRT -JBHT +CSGP -MYL +SGEN -NLOK +SPLK -WYNN
            2019-11-21 +EXC -CELG 2018-12-24 +AMD -ESRX +LULU -HOLX +NTAP -QRTEA +UAL -SHPG
            +VRSN -STX +WTW -VOD 2018-11-19 +XEL -XRAY 2018-11-05 +NXPI -CA 2018-07-23 +PEP
            -DISH 2017-12-18 +ASML -AKAM +CDNS -WBD -DISCK +SNPS -NCLH +TTWO -TSCO +WDAY -VIAB
            2017-10-23 +ALGN -MAT 2017-06-19 +MELI -YHOO 2017-04-24 +WYNN -TRIP 2017-03-20 +IDXX
            -SBAC 2017-02-07 +JBHT -NXPI 2016-12-19 +CTAS -BBBY +HAS -NTAP +HOLX -SRCL +KLAC
            -WFM 2016-10-19 +SHPG -LLTC 2016-07-18 +MCHP -ENDP 2016-06-20 +XRAY -LMCA -LMCK
            -BATRA -BATRK 2016-04-18 +BATRA +BATRK 2016-03-16 +NTES -SNDK.2016 2016-02-16 +CSX
            -KLAC 2015-12-21 +TCOM -CHRW +ENDP -EXPD +EXPE -GMCR +MXIM -GRMN +NCLH -SPLS +TMUS
            -VIP +ULTA -WYNN -LILA -LILAK 2015-12-15 -CMCSK 2015-11-11 +PYPL -BRCM 2015-10-07
            +INCY -ALTR 2015-08-03 +SWKS 2015-07-31 -SIAL 2015-07-29 +JD 2015-07-27 +BMRN
            2015-07-24 -DTV -CTRX 2015-07-02 +KHC -KRFT +LILA +LILAK 2015-03-23 +WBA -EQIX
            2014-12-22 +AAL -EXPE +EA -FFIV +LRCX -MXIM +CMCSK +FOX +LBTYK +DISCK +LMCK
            2014-04-03 +GOOG 2013-12-23 +DISH -FOSL +ILMN -MCHP +NXPI -NUAN +TRIP -SHLD +TSCO
            -XRAY 2013-11-18 +MAR -GOLD 2013-10-29 +VIP -DELL.2013 2013-08-22 +GMCR -LIFE
            2013-07-25 +CHTR -BMC 2013-07-15 +TSLA -ORCL 2013-06-06 +NFLX -PRGO 2013-06-05 +LMCA
            -VMED 2013-03-18 +KRFT -STRZA 2013-01-15 +STRZA -LMCA 2012-12-24 +ADI -APOL +CTRX
            -EA +WBD -FLEX +EQIX -GMCR +LBTYA -LRCX +LMCA -MRVL +REGN -NFLX +SBAC -RIMM +VRSK
            -VRSN +WDC -WCRX 2012-12-12 +META -INFY 2012-07-23 +MDLZ -TCOM 2012-05-30 +VIAB
            -TEVA 2012-04-23 +TXN -FSLR 2011-12-19 +AVGO -FLIR +FOSL -ILMN +MNST -NIHD +NUAN
            -QGEN +GOLD -URBN 2011-12-06 +PRGO -JOYG 2011-07-15 +SIRI -CEPH 2011-05-27 +GMCR
            -MICC 2011-04-04 +ALXN -GENZ 2010-12-20 +AKAM -CTAS +TCOM -DISH +DLTR -FWLT +FFIV
            -HOLX +MU -JBHT +NFLX -LOGI +WFM -PDCO
            """
        ),
    ),
    "FTSE350": Record(
        universe.FTSE350,
        changes(
            """
            2026-10-19 +ENQ -HWG 2026-10-08 +YNGA -PINE 2026-10-07 +AMRQ -SNR 2026-09-30
            +ASC +MNO -BEZ -SDR 2026-09-18 +PINE +VLX -AML -GBG 2026-08-19 +NAIT -JTC
            2026-08-03 +ATG +HFD -BSIF -IPF 2026-06-19 +BMY +CORD +DATA +HANA +ROSE
            +SSIT -CCR -CHRY -IBST -IEM -MSLH 2026-06-10 -JII 2026-05-05 +XPP -CCL
            2026-04-21 +JCH -THRG 2026-03-31 +HFEL -JUST 2026-03-20 +CVSG +MNTN -FUTR
            -PINE 2026-02-27 +COST -AHT 2026-02-06 +PINE -SSON 2026-02-02 +JEMI -DWL
            2026-01-28 +FCH -ESP 2026-01-09 +SAGA -BAKK 2025-12-19 +APN +GBG +PAF +PRN
            +SHAW -EOT -FSFL -PAY -PINE -PRSR 2025-12-03 +RTW +UEM -PHLL -SXS 2025-11-21
            +PCGH -DEC 2025-10-29 +CWR -ALPH 2025-10-15 +IPF -SPT 2025-10-01 +ATR -ROO
            2025-09-30 +GFRD -HET 2025-09-23 +THG -OCN 2025-09-19 +BPCR +JSG +OCI +OXB
            -ASC -ATG -BMY -CRST -NESF -PCFT 2025-09-16 +AEP -APAX 2025-09-15 +PINE -WHR
            2025-08-15 +CSN -AGR 2025-07-01 +WHR -DLG 2025-06-20 +AAS +AIE +GAMA +PINT
            +WIX -BBH -FXPO -MCG -SHED -THG 2025-06-05 +AVON -RWI 2025-05-22 +RNK -BBGI
            2025-05-06 +ATYM -IDS 2025-04-14 +OCN -TIFS 2025-03-21 +CBG +CCEP +JEGI +THG
            -ESNT -HL -STEM -WG 2025-02-11 +ASL +FGEN -JLEN 2025-01-31 +ASC -SMDS
            2025-01-16 +POLN -BVIC 2024-12-20 +DEC +FXPO +ONT +ROO -CBG -CWR -PRTC -PZC
            2024-12-09 +MCG -EBOX 2024-11-21 +MTRO -CEY 2024-11-14 +PAY -BCPT 2024-10-13
            -APEO 2024-10-11 +CWR -WTAN 2024-10-08 +CHRY -ASCL 2024-09-30 +NCC -DARK
            2024-09-27 +PRSR -VMUK 2024-09-20 +RPI -DEC 2024-09-16 +HWG -NETW 2024-08-22
            +PCFT -RDW 2024-08-01 +BMY +HET -SONG -TYMN 2024-07-05 +GDWN -SKG 2024-06-21
            +ALFA +ALPH +RWI +XPS -FXPO -INDV -MCG -ORIT 2024-05-31 +BUT -TUI 2024-05-30
            +GROW +PPET -ASL -FLTR 2024-05-24 +ZIG -REDD 2024-05-15 +GNC -UKCM
            2024-04-26 +CMCX -WIN 2024-03-15 +KIE +WIN -FDM -TLW 2024-03-04 +BOWL -LXI
            2024-01-15 +USA -DPH 2023-12-15 +AO +HOC +PPH +TLW +TRST -888 -CABP -CLI
            -CWR -DGI9 -LIO 2023-09-22 +HTG -CRH 2023-09-15 +888 +BREE +CABP +CWR +FSG
            +MOON -CMCX -CPI -GROW -SYNT -VANQ -WHR 2023-06-16 +CPI +ESP +MEGP +NAS
            +TYMN -ASC -CNE -HTG -TLW -VID 2023-05-24 +BRGE -MDC 2023-04-25 +DWL -NCC
            2023-03-19 +ITH +VANQ -888 -MOON 2023-03-05 +STEM -SHB 2023-01-31 +HTG -MCRO
            2023-01-27 +PHI -BIFF 2023-01-20 +BAKK -RPS 2023-01-18 +SNR -AVV 2023-01-03
            +KLR -HSV 2022-12-17 +BAG +DGI9 +ESCT -GLO -HOME -PFC 2022-11-23 +ORIT -ERM
            2022-11-10 +RPS -CSP 2022-09-26 +JII -BRW 2022-09-17 +BSIF +GSCT +NESF +PRTC
            +TFIF +WHR -BGSC -CHRY -GNC -PFG -TYMN -XPP 2022-09-12 +EWG -MGGT 2022-09-09
            +VID -AVST 2022-08-04 +JGGI -SNN 2022-07-29 +FSFL -ULE 2022-07-22 +HOME -VVO
            2022-07-20 -HOC 2022-07-17 +HLN 2022-06-17 +ASC +BGEO +MRCH +SUPR +THRL -OXB
            -PRTC -RNK -TRST -USA 2022-05-24 +JLEN -CLG 2022-05-13 +PFC -FERG 2022-03-18
            +APEO +CLG +FEML +NBPE +RICA +SHED +TLW +TMPL -BGS -CINE -CPI -EVR -GSS -POG
            -POLY -RCH 2022-01-27 +BCPT -BHP 2021-12-21 +PFG 2021-12-18 +CGT -DIGS
            2021-12-17 +PHLL -AO -RTN 2021-10-26 +TBCG -MRW 2021-09-30 +EBOX -GYS
            2021-09-21 +SEIT -JLG 2021-09-20 +BHMG -VEC 2021-09-17 +BPT +DARK +EDV +GROW
            +THRG -AVON -CSH -JET -TLW -TMPL -WIX 2021-08-09 +DSCV -AGK 2021-08-06 +HBR
            +RCH -SMP -UDG 2021-06-21 +ATG +MOON +SPI +TRST -FSFL -JLEN -PFG -SBRE
            2021-05-28 +FAN +TYMN -RSA -SIG 2021-05-03 -TBCG 2021-04-29 +GEN +NCC -JII
            -PLP -PSSL 2021-04-28 +WIX 2021-04-14 +REDD -KAZ 2021-04-08 +RTN -GFS
            2021-03-31 +MTO -WMH 2021-03-19 +BYIT +CHRY +DOCS -BCPT -NESF -PFC
            2021-03-12 +TLW +TMPL -CLSN -TALK 2020-12-18 +ELM +HMSO -FSJ -SCIN
            2020-11-26 +MUT -PLI 2020-11-16 +JTC -HSTG 2020-11-14 +BGS -SDL 2020-09-18
            +CMCX +DEC +INDV +JEDT +PFD +SDL +USA +VEC -BAG -BGEO -EQN -GOG -HMSO -PAY
            -PPH -TMPL 2020-06-29 +IHP 2020-06-20 +888 +AO +BBH +CLSN +CSH +JLEN +LIO
            +OXB +SAIN -BAKK -ELM -FORT -HYVE -MARS -MCS -SGC -SNR 2020-05-06 +EWI -DJAN
            2020-04-24 +ATT -NMC 2020-03-20 +BIFF +CHG +FORT +GYS +IEM +POG +SONG +XPP
            -888 -FIN -GFRD -HTG -IHP -NRR -RTN -SHI -TLW 2020-03-17 +N91 -PMO
            2020-03-02 +AVON -EIG 2020-02-26 +MGNS -SOPH 2020-01-17 +HYVE -COB
            2020-01-06 +VTY -BVS 2020-01-03 +JUST -ETO 2019-12-21 +CCR +HTWS +LXI -CARD
            -NBLS -RSE 2019-12-05 +BRWM -ISAT 2019-11-06 +PSSL -BCA 2019-11-03 +888
            +BCPT +HSL -FCPT -MERL 2019-10-30 +ICGT -GNK 2019-10-21 +MNG -SXX 2019-10-04
            -CCFS 2019-09-20 +AAF +DIGS +FIN +FSFL +SOI +SRE +TRN +WOSG -ACA -AMGO -FCH
            -INTU -MLC -MTRO -TED -WPCT 2019-08-16 +PRTC -BTG 2019-06-28 +OXIG -RPC
            2019-06-22 +FOUR +FUTR +KNOS +MARS +NETW +PAY +PPH -888 -CSH -INDV -JUST
            -KIE -SAGA -STOB 2019-04-19 +NESF -DCG 2019-04-02 -FCS 2019-04-01 +LWDB +RTN
            -JLT 2019-03-16 +AJB +KIE +PETS -EFM -HFD -SDRY 2019-01-24 +APAX -SHP
            2018-12-31 +SBRE -RRS 2018-12-21 +ACA +AML +FCH +MCS +SSON +WPCT -AA -KIE
            -KLR -OTB -SPI -TCG 2018-12-20 +BGSC -ESUR 2018-11-14 +CSH 2018-11-06 -NXG
            2018-10-15 +HGT -VM 2018-10-12 +BBGI -SKY
            """
        ),
        date(2018, 10, 5),
    ),
}


def on(name: str, day: date) -> Members:
    """The members of the list `universe` calls name, as they stood on day."""
    if name in OWED:
        raise NotImplementedError(f"{name}: its past members are not recorded yet")
    record = RECORDS[name]
    if not record.first <= day <= LAST:
        raise ValueError(f"{name} on {day}: no record before {record.first} or after {LAST}")
    names = record.symbols(day)
    listed = tuple(line for line in record.today if line.symbol in names)
    return Members(day, listed, tuple(sorted(names - {line.symbol for line in listed})))


def bias(name: str, day: date) -> str:
    """The survivorship bias of a study of today's list from day on, as a verdict's line. A
    list whose past is not recorded says so: the bias is stated unmeasured, never left out; a
    day before its record reaches is measured from the record's first day, and says so."""
    if name in OWED:
        return f"survivorship: {name} on {day}: past members not recorded, bias unmeasured"
    first = RECORDS[name].first
    found = on(name, max(day, first))
    since = f" (recorded from {first} only, unmeasured before)" if day < first else ""
    return (
        f"survivorship: {name} on {day}{since}: {len(found.listed)} of "
        f"{len(found.listed) + len(found.left)} members still listed, {len(found.left)} left"
    )
