"""universe - THE RESEARCH LIST: the tickers research may study. Being on it makes nothing
tradable: it lives in lab/, which desk/ may never import, and the desk trades only the lines of
its instrument master (ten of which are also here, to be studied).

Published lists as they stood on 13 November 2026, by the operator's ruling of that day: the
S&P 500, the Nasdaq 100, the FTSE 350 and 200 much-traded US funds; the S&P 400 and 600 were
added on 22 November, the rest of the Russell 1000 and 2000 on 4 December. A ticker is
named as the archive names it (BRK-B, BT-A). Every one is a member today: a study of the past
on this list sees only the survivors, and must say so.

Their bars are kept by the one store, under its checks, in a folder for each venue, because
one symbol can be two companies: BA is Boeing in New York and BAE Systems in London.

Research reads them through `read`, by a rule of its own for the large moves nobody has
confirmed. The store parks a ticker for one, as it parks a trading line, and that is not
loosened: the desk cannot import this module, so the rule can decide no trade."""

from __future__ import annotations

import contextlib
import functools
import hashlib
import importlib
import io
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import archive, bars, history, store
from desk.bars import Source
from desk.lines import (
    CURRENCY,
    LINES,
    NO_TAX,
    POLLED_LINES,
    POUND,
    STAMP_DUTY,
    STUDIED,
    TAG,
    Line,
    moves_of,
    one_each,
)
from desk.lines import REFERENCE as _KEPT_ELSEWHERE
from desk.store import Bar, Parked
from lab import (
    depth_due,
    source_audit,
    universe_broker,
    universe_dollars,
    universe_history,
    universe_london,
    universe_payers,
)
from lab.night_final import last_session
from lab.universe_parts import BROAD as BROAD
from lab.universe_parts import HEAVY as HEAVY
from lab.universe_parts import USUAL as USUAL
from lab.universe_parts import History as History
from lab.universe_parts import breadth as breadth
from lab.universe_parts import matrix as matrix
from lab.universe_parts import read as read
from lab.universe_parts import stand as _stand


def _lines(
    venue: str, symbols: str, tax: Decimal = NO_TAX, currency: str | None = None
) -> tuple[Line, ...]:
    """Each ticker as a line, a fund's leverage after a colon, its tax its list's, its true moves
    the master's. One the master holds is its own line; another, its venue's currency."""
    master = {(line.symbol, line.venue): line for line in POLLED_LINES}
    made = []
    for entry in symbols.split():
        symbol, colon, leverage = entry.partition(":")
        line = Line(symbol, venue, currency or CURRENCY[venue], int(leverage) if colon else 1, tax)
        made.append(master.get((symbol, venue), replace(line, real_moves=moves_of(symbol))))
    return tuple(made)


SP500 = _lines(
    "US",
    """
    MMM AOS ABT ABBV ACN ADBE AMD AES AFL A APD ABNB AKAM ALB ARE ALGN ALLE LNT ALL GOOGL GOOG
    MO AMZN AMCR AEE AEP AXP AIG AMT AWK AMP AME AMGN APH ADI AON APA APO AAPL AMAT APP APTV
    ACGL ADM ARES ANET AJG AIZ T ATO ADSK ADP AZO AVY AXON BKR BALL BAC BAX BDX BRK-B BBY TECH
    BIIB BLK BX XYZ BE BNY BA BKNG BSX BMY AVGO BR BRO BF-B BG BXP CHRW CDNS CPT COF CAH CCL
    CARR CVNA CASY CAT CBOE CBRE CDW COR CNC CNP CF CRL SCHW CHTR CVX CMG CB CHD CIEN CI CINF
    CTAS CSCO C CFG CLX CME CMS KO CTSH COHR COIN CL CMCSA FIX COP ED STZ CEG COO CPRT GLW CPAY
    CSGP COST CRH CRWD CCI CSX CMI CVS DHR DRI DDOG DVA DECK DE DELL DAL DVN DXCM FANG DLR DG
    DLTR D DPZ DASH DOV DOW DHI DTE DUK DD ETN EBAY ECHO ECL EIX EW ELV EME EMR ETR EOG EQT EFX
    EQIX ERIE ESS EL EG EVRG P ES EXC EXE EXPE EXPD EXR XOM FFIV FDS FICO FAST FRT FDX FDXF FERG
    FIS FITB FSLR FE FISV FLEX F FTNT FTV FOXA FOX BEN FCX GRMN IT GE GEHC GEV GEN GNRC GD GIS
    GM GPC GILD GPN GL GDDY GS HAL HIG HAS HCA DOC HSIC HSY HPE HLT HD HONA HON HRL HST HWM HPQ
    HUBB HUM HBAN HII IBM IEX IDXX ITW ILMN INCY IR PODD INTC IBKR ICE IFF IP INTU ISRG IVZ INVH
    IQV IRM JBHT JBL JKHY J JNJ JCI JPM KDP KEY KEYS KMB KIM KMI KKR KLAC KHC KR LHX LH LRCX LVS
    LDOS LEN LII LLY LIN LYV LMT L LOW LULU LITE LYB MTB MPC MAR MRSH MLM MRVL MAS MA MKC MCD
    MCK MDT MRK META MET MTD MGM MCHP MU MSFT MAA MRNA MDLZ MPWR MNST MCO MS MOS MSI MSCI NDAQ
    NTAP NFLX NEM NWSA NWS NEE NKE NI NDSN NSC NTRS NOC NCLH NRG NUE NVDA NVR NXPI ORLY OXY OKTA
    ODFL OMC ON OKE ORCL OTIS PCAR PKG PLTR PANW PH PAYX PYPL PNR PEP PFE PCG PM PSX PNW PNC PPG
    PPL PFG PG PGR PLD PRU PTC PEG PSA PHM Q QCOM PWR DGX RL RJF RDDT O REG REGN RF RSG RMD RVTY
    HOOD ROK ROL ROP ROST RCL RTX SPGI CRM SNDK SBAC SLB STX SRE NOW SHW SPG SKYD SWKS SJM SW
    SNA SOLV SO LUV SWK SBUX STT STLD STE SYK SMCI SYF SNPS SYY TMUS TROW TTWO TPR TRGP TGT TEL
    TDY TER TSLA TXN TPL TXT TMO TJX TKO TSCO TT TDG TRV TRMB TFC TWLO TYL TSN USB UBER UDR ULTA
    UNP UAL UPS URI UNH UHS VLO VEEV VTR VLTO VRSN VRSK VZ VRTX VRT VTRS VICI V VST VMRK VMC
    VYLR WRB GWW WAB WMT DIS WM WAT WEC WFC WELL WST WDC WY WSM WMB WTW WDAY WYNN XEL XYL YUM
    ZBRA ZBH ZTS
    """,
)
NASDAQ100 = _lines(
    "US",
    """
    ADBE AMD ABNB ALNY GOOGL GOOG AMZN AEP AMGN ADI AAPL AMAT APP ARM ASML ALAB ADSK ADP AXON
    BKR BKNG AVGO CDNS CTAS CSCO CCEP CMCSA CEG CPRT CRWV COST CRWD CSX DDOG DXCM FANG DASH EXC
    FAST FER FTNT GEHC GILD HONA HON IDXX INTC INTU ISRG KDP KLAC LRCX LIN LITE MAR MRVL MELI
    META MCHP MU MSFT MSTR MRNA MDLZ MPWR MNST NBIS NFLX NVDA NXPI ORLY ODFL PCAR PLTR PANW PAYX
    PYPL PDD PEP QCOM REGN RKLB ROP ROST SNDK STX SHOP SPCX SBUX SNPS TMUS TTWO TER TSLA TXN TRI
    VRTX WMT WDC WDAY XEL
    """,
)
#: The rest of the Russell 1000 and 2000, from iShares' published holdings of IWB and IWM, 3 Dec
#: (US-listed equities only; a class written 'BF B' there is BF-B here): what the S&P lists lack.
RUSSELL = _lines(
    "US",
    """
    AADX AAOI ABAT ABEO ABOS ABSI ABUS ABX ACCO ACDC ACEL ACHR ACIC ACNB ACR ACRE ACRS ACTG ACU
    ADCT ADPT ADTN ADV AEBI AEHR AEVA AFRI AFRM AGEN AGIO AGL AGM AHRT AI AII AIOT AIP AIRJ AIRO
    AIRS AKBA AKE AKTS ALCO ALEC ALH ALKT ALLO ALM ALMR ALMS ALMU ALNT ALOY ALRS ALT ALTG ALTI
    ALTO ALX ALXO AMAL AMBA AMBP AMBQ AMC AMCX AMLX AMPL AMPX AMPY AMRC AMSC AMTB AMTX ANAB ANGI
    ANGO ANIK ANNX ANRO ANTX AOMR AP APC APEI APLD APMD APPN APPS AQST ARCT ARDT ARDX AREC ARHS
    ARKO ARL ARMP AROW ARQT ARRY ARTV ARVN ARX AS ASAN ASC ASIC ASIX ASLE ASMB ASND ASPI ASPN
    ASST ASTS ASUR ASYS ATEC ATEX ATLC ATLO ATNI ATOM ATRC ATRO AU AUGO AUPH AUR AURA AVAH AVBC
    AVBH AVBP AVEX AVIR AVLN AVNW AVO AVPT AVR AVTX AVXL AXGN AXS AXSM AXTI BALY BAM BAND BATRA
    BATRK BBAI BBCP BBIO BBNX BBSI BBUC BBW BCAL BCAX BCBP BCML BCRX BDN BDTX BEAM BELFA BELFB
    BEPC BETA BETR BF-A BFC BFLY BFST BGS BH BH-A BHB BHR BHRB BHVN BIOA BIP BIRK BKD BKKT BKSY
    BKTI BKV BLBD BLDR BLMN BLND BLSH BLX BLZE BMBL BMNR BMRC BNAI BNED BNTC BOBS BOC BOKF BORR
    BPOP BPRN BRBR BRBS BRCB BRCC BRSL BRSP BRT BRUN BRZE BSRR BSVN BTBT BTDR BULL BUR BUSE BV
    BVFL BVS BW BWB BWFG BWIN BXC BXDC BY BZAI CABA CABO CAC CADL CAI CAL CAMP CAPR CARE CARL
    CARS CASK CASS CATX CBAN CBC CBFV CBIO CBK CBL CBLL CBNA CBNK CCB CCBG CCC CCCC CCNE CCSI CD
    CDNA CDNL CDRE CDXS CDZI CELC CERS CEVA CFBK CFFI CGEM CGON CHCI CHCT CHMG CHPT CHRS CIA
    CIFR CIM CIVB CIX CLB CLBK CLDT CLDX CLFD CLMB CLMT CLNE CLOV CLPT CLVT CLW CLYM CMCL CMCO
    CMDB CMP CMPR CMPX CMRC CMRE CMT CMTG CMTV CNA CNDT CNNE CNOB CNTB CNTN CNTX COAG CODI COFS
    COGT COLD COMP CORZ COSO COUR CPNG CPRI CPS CPSS CRAI CRBP CRBU CRCL CRCT CRD-A CRDO CRMD
    CRML CRNC CRSP CRVS CSIQ CSQR CSTL CSTM CSV CTBI CTEV CTGO CTKB CTMX CTNM CTO CTOS CTRI CTRN
    CURI CURV CV CVEO CVGI CVLG CVRX CWBC CWCO CWH CXDO CYH CYRX CZFS CZNC CZWI DAKT DBI DC DCO
    DCTH DDD DEC DFTX DGICA DHC DHT DIBS DIN DJCO DJT DK DKNG DLO DMAC DMRA DMRC DNA DNLI DNTH
    DNUT DOLE DOUG DOX DPC DRS DRUG DRVN DSGN DSP DTIL DUOT DX DYN EAF EBF EBS ECBK ECVT EDIT EE
    EFSC EFSI EGAN EGHT EGY EIKN ELA ELDN ELE ELMD ELMT ELTX ELVN EMBC ENTA ENVX ENVXW EOLS EOSE
    EPM EPSN EQBK ERAS ERII EROC ESCA ESOA ESP ESQ ESRT ESTA ESTC ETD ETON EU EVC EVCM EVER EVEX
    EVGO EVH EVI EVLV EVMN EWTX EYPT FBIZ FBLA FBYD FC FCAP FCBC FCBM FCCO FCEL FCNCA FDBC FDMT
    FEIM FENC FET FF FGBI FHTX FIG FIGR FIGS FINW FIP FISI FJET FLGT FLNC FLNG FLOC FLUT FLWS
    FLXS FLY FLYW FLYX FMAO FMBH FMNB FNKO FNLC FNRN FOA FOR FOSL FPI FPS FRAF FRBA FRD FRHC
    FRME FRMI FROG FRPH FRSH FRST FRVO FSBC FSBW FSLY FSTR FSUN FTAI FTK FUBO FULC FUNC FVCB FVR
    FWDI FWONA FWONK FWRD FWRG FXNC GABC GALT GBFH GCBC GCMG GCO GCT GDOT GDYN GEF-B GEMI GENB
    GENC GENI GERN GEVO GFL GFS GH GHM GIC GLIBA GLIBK GLNG GLOB GLRE GLSI GLUE GLXY GMRS GNE
    GNK GOGO GOLD GOOD GPGI GPRE GPRO GRAL GRC GRDN GRND GRNT GRPN GSAT GSBC GSIT GSM GTLB GTN
    GTX GTXI GWRS GYRE HAPN HAWK HBB HBCP HBNC HBT HCKT HDSN HEI HEI-A HELE HG HHH HIFS HIPO HLF
    HLIO HLLY HLMN HMH HNGE HNRG HNST HNVR HOS HOV HPK HPP HQI HRI HROW HRTG HRTX HSHP HTB HTFL
    HTZ HUCK HUN HURN HUT HVT HWBK HY HYLN HYMC HYPR IA IBCP IBEX IBRX IBTA ICFI IDN IDR IDT
    IDYA IE IHRT III IIIN IIIV IKT ILPT IMAX IMKTA IMMR IMMX IMNM IMRX IMVT IMXI INBK INBX INDI
    INFQ INFU INGM INGN INIO INN INNV INOD INR INSE INSG INSM INTA INTT INV IONQ IONS IOT IOVA
    IPI IPSC IRD IREN IRMD IRON IRTC IRWD ISBA ISTR ITG ITIC IVR IVVD JACK JAKK JAN JANX JBI
    JBIO JBS JCAP JILL JMKE JMSB JOBY JOUT JRVR KARD KE KEEL KELYA KFRC KGEI KIDS KINS KLC KLRA
    KLTR KMTS KNSA KOD KODK KOPN KOS KREF KRMD KRNY KRO KROS KRRO KRT KRUS KURA KVHI KVYO KWY
    KYMR KYTX LADR LAND LARK LASR LAW LBRX LBTYA LBTYK LCID LCLN LCNB LCTX LCUT LDI LE LEE LEGH
    LEN-B LENZ LFCR LFMD LFTO LGN LILA LILAK LIME LINC LIND LINE LION LLYVA LLYVK LMB LMND LMNR
    LMRI LNG LOAR LOB LOCO LODE LOVE LPTH LRMR LTBR LTRX LUCD LUNR LVWR LWAY LWLG LXEO LXRX
    LXU LYEL LYTS LZM MAGN MAMA MANE MASS MATV MAX MAZE MBI MBUU MBWM MBX MCB MCBS MCFT MCHB MCS
    MDB MDGL MDLN MDWD MDXG MEC MEI METC METCB MFA MFIN MG MGNI MGNX MGRC MGTX MH MIAX MIRM MITK
    MITT MKL MKTW MLAB MLP MLR MLYS MMED MNKD MNPR MNRO MNSB MNTK MNTN MOBI MOD MOV MPAA MPB
    MPLT MPTI MQ MRAM MRBK MRVI MRX MSBI MSGE MSGR MTRX MTW MUX MVBF MVST MWH MYE MYFW MYGN NAGE
    NAT NATR NAUT NAVN NB NBBK NBN NBR NC NCMI NCNO NECB NERV NESR NET NEWT NEXN NEXT NG NGNE
    NGS NGVC NHP NIQ NKSH NKTR NKTX NL NLOP NMAX NMRA NMRK NN NNE NNI NODK NP NPB NPCE NPKI NPWR
    NRC NRDS NREF NRGV NRIM NRIX NTB NTGR NTLA NTRA NU NUAI NUS NUTX NUVB NVAX NVCR NVCT NVEC
    NVGS NVRI NVTS NWFL NWPX NXDR NXDT NXH OABI OBIO OBMT OBT OCFC OCGN OCUL ODC ODD ODTX OEC
    OFIX OFLX OFRM OIS OKLO OKUR OLMA OLN OLP OMDA OMER OMF ONDS ONEW ONIT ONL ONON ONT OOMA
    OPAL OPBK OPEN OPFI OPK OPRT OPTU OPTX ORC ORGO ORIC ORKA ORMP ORN ORRF OSBC OSCR OSG OSPN
    OSS OSUR OUST OVBC OVID OVLY OWL OXM PACB PACK PACS PAGS PAL PALI PAMT PANL PAR PAX PAY PAYS
    PBFS PBLS PBYI PCB PCOR PCT PCVX PCYO PD PDEX PDLB PDLI PDM PDYN PEBK PEBO PESI PFIS PFSI
    PGC PGEN PHAT PHR PINE PKBK PKE PKOH PL PLAY PLBC PLBY PLGO PLOW PLPC PLSE PLTK PLUG PLX
    PMTS PNRG PNTG POWW PPHC PPIH PPTA PRAA PRAX PRCH PRCT PRLD PRM PRMB PRME PROK PRTA PRTH
    PSFE PSIX PSTL PTLO PTRN PUBM PUMP PURR PVLA PWP PXED QBTS QCRH QGEN QNT QS QSR QTRX QUAD
    QUBT QUIK QUIT QXO RAIL RAPP RARE RBB RBBN RBCAA RBKB RBLX RBRK RC RCAT RCKT RCKY RCMT RDNW
    RDVT RDW RDZN REA REAL REAX REF REFI REI RELL RENT REPL REPX RFIL RGCO RGNX RGR RGTI RHLD
    RICK RIG RIGL RILY RIOT RIVN RJET RKT RLAY RLGT RLJ RLMD RM RMBI RMNI RMR RNA RNAC RNGR ROOT
    RPAY RPC RPD RPRX RR RRBI RSVR RUM RUSHB RVLV RVMD RWT RXRX RXST RXT RYAM RYTM RYZ RZLT S
    SABS SAIL SAM SAMG SANA SATL SB SBC SBET SBGI SBMT SBT SCCO SCTX SD SDRL SEB SEG SENEA SENS
    SEPN SERV SES SEVN SFD SFIX SFL SFST SG SGC SGHC SGHT SGMT SGP SGRY SHAZ SHBI SHIM SHLS SHOE
    SI SIBN SIDU SIGA SION SITE SKWD SKYH SLDB SLDE SLDP SLNH SLS SMA SMBC SMBK SMC SMHI SMID
    SMMT SMR SMRT SMTI SND SNDA SNDX SNFCA SNOW SOC SOFI SOUN SPB SPCE SPFI SPIR SPOK SPOT SPRB
    SPRY SPT SPTX SRBK SRCE SRI SRRK SRTA SRZN SSMR SSNC SSP SSRM SSTK STGW STLN STNE STNG STOK
    STRO STRT STRW STRZ STTK STUB STXS SUJA SUNB SVC SVCO SVIA SVRA SVV SWBI SWIM SWMR SXC SYBT
    SYRE TAP TARA TARS TATT TAYD TBCH TBI TBLA TCBK TCBX TCI TCMD TCX TDAY TDOC TDUP TE TEAM
    TECX TEM TENB TENX TFSL TG TGLS TH THFF THRD THRY TIC TIGO TIPT TITN TK TKNO TLS TLSI TNET
    TNGX TNK TNXP TOWN TOYO TPB TPG TRAK TRAX TRC TRDA TREE TRNS TRON TROX TRS TRTX TRVI TSBK
    TSHA TSSI TTAM TTAN TTD TTGT TTI TVTX TW TWI TWIN TWST TXG TYGO TYRA U UAMY UEC UHAL UHAL-B
    UHT UI UIS ULCC ULH UMAC UMH UNCY UNTY UP UPB UPST URG URGN USAR USAU USCB USGO USNA UTMD
    UUUU UVE UVSP UWMC VABK VALU VATE VEL VELO VENU VERA VERI VERX VGZ VHI VIA VIK VISN VITL
    VKTX VLGEA VMD VNDA VOR VOXR VOYG VPG VRDN VREX VRNS VSTM VTS VUZI VYGR W WASH WATT WBTN
    WEST WEYS WGS WHG WHK WHWK WK WLDN WLFC WLTH WMK WNC WNEB WOLF WOOF WSBF WTBA WTI WTM WTTR
    WULF WVE WYFI XE XENE XERS XFOR XMAX XMTR XP XPER XPOF XPRO XRN XRX XZO YEXT YORW YSS YSWY Z
    ZBIO ZENA ZETA ZG ZGN ZIP ZM ZNTL ZS ZSQR ZUMZ ZURA ZVRA ZYME
    """,
)
#: The FTSE 100 and the FTSE 250, less the three members London quotes in euros (BCG, MTLN,
#: PEY), a currency no line can state yet; then the four it quotes in dollars. Each is
#: charged a UK share's stamp duty on a purchase, an assumption not confirmed name by name:
#: a member registered outside the UK may pay none, and one registered in Ireland pays
#: Ireland's 1%, a rate no line can state yet (docs/STATUS.md, the data lane's).
#: RETIRED, the broker naming neither (IAD Invesco Asia Dragon Trust, JMGI JPMorgan Emerging
#: Markets Growth & Income: real London trusts, but no broker name on record for either).
#: Likewise America's BLFS and TCBI (no contract at the broker), and CWEN-A, Clearway's class A,
#: for which the broker names none; its class C, CWEN, stays (O75, 29 Nov: EPON lost them silently).
NO_DEFINITION = "no security definition at the broker, 29 Nov"
RETIRED = {sym: NO_DEFINITION for sym in ("IAD", "JMGI", "BLFS", "CWEN-A", "TCBI")}
FTSE350 = _lines(
    "LSE",
    """
    III ABDN ADM AAF ALW AAL ANTO ABF AZN AUTO AV BAB BA BBY BARC BTRW BP BATS BLND BT-A BNZL
    BRBY CNA CCEP CCH CCC CTEC CRDA DCC DGE DPLM EZJ EDV EXPN FCIT FRES GAW GLEN GSK HLN HLMA
    HSX HWDN HSBA ICG IGG IMI IMB INF IAG ITRK INVP ITH JD BGEO KGF LAND LGEN LLOY LMP LSEG MNG
    MKS MRO NG NWG NXT PSON PSH PCT PRU RKT REL RTO RIO RR SGE SBRY SMT SGRO SVT SHEL SMIN SN
    SPX SSE STAN SDLF STJ TSCO BBOX ULVR UU VOD WEIR WTB WPP 3IN FOUR AAS ASL AEP ALFA ATT AMRQ
    AO APN ASHM AIE ASC ATYM ATG AGT AVON BME BGFD USA BNKR BAG AJB BWY BKG BHMG BYG BRGE BRSC
    BRWM BMY BOY BREE BPT BUT BYIT CLDN CGT CWR CHG CSN CTY CKN CBG CMCX COA CORD COST CWK CURY
    CVSG DLN DSCV DOM DRX DOCS DNLM EDIN EWI ELM ENOG ENQ ENT ESCT EWG FCSS FEML FEV FSV FGT FGP
    FGEN FSG FRAS FCH GFRD GAMA GCP GEN GNS DATA GSCT GDWN GFTU GRI GPE UKW GNC GRG HFD HMSO
    HANA HBR HVPE HAS HTWS HFEL HSL HRI HGT HICL HIK HILS HFG HOC BOWL HTG ICGT IHG INCH IHP INPP
    IWG IPO ITV JMAT JSG JAM JCH JEMI JEDT JEGI JGGI JFJ JUP KNOS KLR KIE LRE LWDB EMG
    MEGP MRC MRCH MNO MTRO PAGE MAB MTO GROW MNDI MNKS MONY MOON MGAM MGNS MUT MYI NCC NBPE N91
    NAIT NAS OCI OCDO OSB OXB OXIG ONT PHI PAF PINT PIN PAG PPET PNN PSN PNL PETS PTEC PLUS PCGH
    POLN PPH PFD PHP PRN QQ QLT RNK RPI RAT RSW RHIM RMV RCP ROSE ROR RS1 RICA SAFE SAGA SVS ATR
    SDP SOI SAIN SEIT SEQI SSIT SRP SHC SHAW SRE SCT SPI SSPG SUPR SYNC THRL TATE TW TBCG TEP
    TMPL TEM TRIG THG TCAP TRN TPK TRY TRST TFIF UTG UEM VSVS VCT VEIL VOF VTY VLX FAN WOSG JDW
    SMWH WIX WIZZ WKP WWH XPP XPS YNGA ZIG
    """,
    STAMP_DUTY,
) + _lines("LSE", "BPCR CPG MNTN RTW", STAMP_DUTY, currency="USD")
#: The 200 with the highest median value traded a day over sixty sessions to 12 November 2026,
#: from a field of 330 plain funds and funds built to make two or three times their market's
#: daily move. Not in the field: a fund that moves against its market (a line's leverage is
#: one or more), one whose multiple has changed, one on a single share, one tracking volatility.
ETFS = _lines(
    "US",
    """
    SPY QQQ SOXL:3 IWM VOO IVV SOXX TQQQ:3 HYG GLD LQD TLT EWY SGOV XLE IBIT GDX XLF DIA RSP
    XLV XLK XBI EEM XLI EFA EWZ VTI MUB XLU AGG KRE VTEB XLP SPYM BIL IEF SLV VCIT IGV QQQM IEMG
    IEFA SCHD USO BITO XLY BND EMB VEA XLC ETHA IYR VTV FXI XLB XOP IJH IWF GDXJ VUG USHY VGT
    EWT SPXL:3 BOXX VCSH IJR VXUS MDY IWD VWO ARKK VNQ MBB VT IAU GLDM QLD:2 JPST IBB KWEB EWJ
    JEPQ ACWI SHY VGIT SHV SCHX JNK XRT USFR VGSH SPTL SCHB XLRE UPRO:3 SCHG MTUM TNA:3 MAGS
    SPMO SPYG GOVT JEPI INDA VIG SCHF IUSB UNG BKLN FBTC ITOT SSO:2 ARKG SPIB TIP IVW IEI VEU
    BNDX COPX ITB QUAL VO TLH CIBR XHB BSV VGK ITA IGSB VGLT VTWO VYM USMV IWB XME MINT IGIB
    AVUV CGDV SCHP IYW ACWX IWR IWO TMF:3 VB BIV VTIP SPLV DYNF IXUS SPDW IVE URA IWN UDOW:3 EFV
    IHI SCHA CGGR SPYV VONG HDV DGRO SCHE FLOT SPMD JETS KBE OIH TECL:3 ICLN SGOL SCHV USIG BNO
    SCHO STIP ASHR EDV VMBS TFLO GBTC SILJ PFF PDBC VLUE SPSB TBIL EWC MCHI SIVR VDE QYLD SPHQ
    IUSG
    """,
)
#: The S&P MidCap 400 and, below it, the S&P SmallCap 600 as Wikipedia listed them on 22 November
#: 2026 (the 13 November ruling: the full list comes after the grid's first pass). Members today
#: only, like the lists above; a ticker on two lists is one line.
MIDCAP400 = _lines(
    "US",
    """
    AA AAL AAON ACI ACM ADC AEIS AFG AGCO AGNC AHR AIT ALGM ALK ALLY ALSN ALV AM AMG AMH AMKR AN
    ANF APG APPF AR ARMK ARW ARWR ASB ASH ATI ATR AVAV AVNT AVT AVTR AXTA AYI BAH BBWI BC BCO
    BDC BHF BILL BIO BJ BMRN BRKR BROS BRX BSY BTSG BURL BWA BWXT BYD CACI CAR CART CAVA CBSH
    CBT CCK CDE CDP CELH CFR CG CGNX CHDN CHE CHH CHRD CHWY CHYM CLF CLH CMC CNH CNM CNO CNX
    COKE COLB COLM CORT CR CRBG CROX CRS CRUS CSL CTRE CTVA CUBE CUZ CVLT CW CXT CYTK DAR DBX
    DCI DINO DKS DLB DOCN DOCS DOCU DT DTM DUOL DY EAT EEFT EGP EHC ELAN ELF ELS ENS ENSG ENTG
    EPR EQH ESAB ESNT EVR EWBC EXEL EXLS EXP EXPO FAF FBIN FCFS FCN FFIN FHI FHN FIVE FLG FLR
    FLS FN FNB FND FNF FORM FOUR FR FTI G GAP GATX GBCI GEF GGG GHC GKOS GLPI GME GMED GNTX GPK
    GWRE GXO H HAE HALO HGV HIMS HL HLI HLNE HOG HOMB HQY HR HRB HUBS HWC HXL HZN IBOC IDA IDCC
    IESC INGR IPGP IRT ITT JAZZ JEF JHX JLL KBH KBR KD KEX KNF KNSL KNX KRC KRG KRYS KTOS LAD
    LAMR LEA LECO LFUS LIVN LNTH LOPE LPX LSCC LSTR M MANH MAT MEDP MIDD MKSI MLI MMS MOG-A MOH
    MORN MP MSA MSM MTDR MTG MTN MTSI MTZ MUR MUSA MZTI NBIX NEU NFG NJR NLY NNN NOV NOVT NTNX
    NVST NVT NXST NXT NYT OC OGE OGS OHI OLED OLLI ONB ONTO OPCH ORA ORI OSK OVV OZK PAG PATH PB
    PBF PCTY PEGA PEN PFGC PII PINS PK PLNT PNFP POR POST PPC PR PRI PSN PVH QLYS R RBA RBC REXR
    RGA RGEN RGLD RH RLI RMBS RNR ROIV RPM RRC RRX RS RYAN RYN SAIA SAIC SANM SARO SBRA SCI SEIC
    SF SFM SGI SHC SIGI SIRI SITM SLAB SLGN SLM SMG SMTC SN SNX SOLS SON SPXC SR SSB SSD ST STAG
    STRL STWD SUI SWX SYNA TEX THC THG THO TKR TLN TNL TOL TOST TREX TRU TTC TTEK TTMI TXNM
    TXRH UBSI UFPI UGI ULS UMBF UNM USFD UTHR VAL VC VFC VIAV VICR VLY VMI VNO VNOM VNT VOYA VVV
    WAL WCC WEX WFRD WH WHR WING WLK WMG WMS WPC WSO WTFC WTRG WTS WWD XPO XRAY YETI ZION
    """,
)
SMALLCAP600 = _lines(
    "US",
    """
    AAMI AAP AAT ABCB ABG ABM ABR ACA ACAD ACHC ACIW ACLS ACMR ACT ADAM ADEA ADIG ADMA ADNT ADT
    ADUS AEO AESI AGNT AGO AGX AGYS AHCO AIN AIR AKR ALG ALGT ALHC ALKS ALRM AMN AMPH AMR AMRX
    AMSF AMTM ANDE ANIP AORT AOSL APAM APLE APOG ARCB ARLO AROC ARR ASO ASTE ASTH ATEN ATMU AUB
    AVA AWI AWR AX AZTA AZZ BANC BANF BANR BBT BCC BCPC BFAM BFH BFS BGC BHE BJRI BKE BKU BL
    BLKB BMI BNL BOH BOOT BOX BRC BTU BXMT CACC CAG CAKE CALM CALX CALY CARG CASH CATY CBRL
    CBU CC CCOI CCS CE CENT CENTA CENX CERT CFFN CHCO CHEF CLSK CNK CNMD CNR CNS CNXC CNXN COCO
    COHU COLL CON CORT COTY CPB CPF CPK CRC CRGY CRI CRK CRSR CRVL CSR CSW CTS CUBI CURB CVBF
    CVCO CVI CVSA CWEN CWK CWST CWT CXM CXW CZR DAN DAVE DBD DCH DCOM DEA DEI DFH DFIN
    DGII DIOD DLX DMC DNOW DORM DRH DV DXC DXPE EAT EBC ECG ECPG EFC EFOR EGBN EIG EMN ENOV ENPH
    ENR ENVA EPAC EPAM EPC EPRT ESE ESI ETSY EVTC EXTR EYE EZPW FA FBK FBNC FBP FBRT FCF FCPT
    FELE FFBC FG FHB FIBK FIVN FIZZ FLO FMC FORM FOXF FRPT FSS FTDR FTRE FUL FULT FUN GBX GEO
    GFF GIII GKOS GNL GNW GO GOLF GPI GPOR GRBK GSHD GT GTES GTM GTY GVA HAFC HASI HAYW HCC HCI
    HCSG HE HFWA HIW HLIT HLX HMN HNI HOPE HP HRMY HSTM HTH HTLD HTO HUBG HWKN HZO IART IBP ICHR
    ICUI IIPR INDB INDV INSP INSW INVA INVX IOSP IPAR IRDM ITGR ITRI IVT JBGS JBLU JBSS JBTM
    JJSF JOE JXN KAI KALU KFY KGS KLIC KMPR KMT KMX KN KNTK KOP KRMN KSS KTB KWR LAUR LAZ LBRT
    LCII LEG LEU LFST LGIH LIF LGND LKFN LKQ LMAT LNC LNN LPG LQDA LQDT LRN LTC LTH LUMN LW LXP
    LYFT LZ LZB MAC MAN MARA MATW MATX MBC MBGL MBIN MC MCRI MCY MD MDU MFP MGEE MGY MHK MHO MIR
    MKTX MLKN MMI MMSI MPT MRCY MRP MRTN MSEX MSGK MTCH MTH MTRN MTUS MTX MWA MXL MYRG NABL NATL
    NAVI NBHC NBTB NE NEO NEOG NGVT NHC NHI NIC NMIH NOG NPK NPO NSIT NSP NSSC NTCT NTST NWBI
    NWL NWN NX NXRT OFG OGN OI OII OMCL OPLN OSIS OSW OTTR OUT PAHC PARR PAYC PAYO PATK PBH PBI
    PCRX PDFS PEB PECO PENG PENN PFBC PFS PGNY PHIN PI PIPR PJT PLAB PLMR PLUS PLXS PMT POOL
    POWI POWL PPLI PRDO PRG PRGO PRGS PRIM PRK
    PRKS PRLB PRSU PRVA PSMT PTCT PTEN PTGX PTON PZZA QDEL QNST QRVO QTWO RAMP RAL RCUS RDN RDNT
    RELY RES REYN REX REZI RHI RHP RITM RNG RNST ROAD ROCK ROG RRR RSI RUN RUSHA RXO SAFE SABR
    SAFT SAH SBCF SBH SBSI SCHL SCL SCSC SDGR SEDG SEI SEZL SFBS SFNC SHAK SHEN SHO SHOO SIG SKT
    SKY SKYW SLG SLVM SM SMP SMPL SNDR SNEX SONO SPHR SPNT SPSC SRPT STAA STBA STC STEP STRA
    SUPN SXI SXT TALO TBBK TDC TDS TDW TFIN TFX TGTX THRM TILE TMDX TMP TNC TNDM TPC
    TR TRIP TRMK TRN TRNO TRST TRUP UA UAA UCB
    UCTT UE UFCS UFPT UNF UNFI UNIT UPBD UPWK URBN USLM USPH UTI UTL UVV VAC VCEL VCTR VCYT VECO
    VGNT VIR VIRT VRRM VRTS VSAT VSEC VSH VSNT VSTS VSXY VTOL VVX VYX WABC WAFD WAY WD WDFC WEN
    WERN WGO WHD WINA WKC WLY WOR WRBY WRLD WS WSBC WSC WSFS WT WU WWW XHR XNCR XPEL YELP YOU ZD
    ZWS
    """,
)
#: London's yardstick, the iShares FTSE 100, studied beside London lines, never traded here.
YARDSTICKS = _lines("LSE", "ISF")
BROADS = _lines("US", "EWU DBC DBA DBB DBE DBP FXF FXY FXE UUP FEZ PALL ICF RWX IEV GSG")
#: VUAG and EQQQ are the desk's own lines, listed so that a row in either is judged (RB-1219).
BROADS += _lines("LSE", "VUSA SGLN IWDP ERNS XMWX VUAG EQQQ")
BROADS += _lines("LSE", "IDTL EIMI CBU7 CMOD", currency="USD")
#: The plan's core, studied and never traded (RB-517): bonds hedged to the pound, gilt funds of
#: short, ordinary and index-linked kinds, and a sterling cash fund.
BROADS += _lines("LSE", "AGBP VAGP IGLS IGLT INXG CSH2")
#: The American funds waiting strategy cards read (root-blocker rows 515, 659, 660): country funds,
#: the petrol fund, two times funds and, signed as ProShares' fund pages state them, inverse ones.
BROADS += _lines("US", "UGA EWA EWD EWH EWK EWL EWM EWN EWO EWP EWQ EWS EWW EZA EPI EIS ECH TUR")
BROADS += _lines("US", "THD BWX RPV UWM:2 URE:2 UBT:2 UST:2 DDM:2 UGL:2 AGQ:2")
INVERSE_SOURCE = "ProShares fund page's daily objective, read 25 Dec 2026"
BROADS += tuple(
    replace(line, stated=-line.leverage, cited=-line.leverage, source=INVERSE_SOURCE)
    for line in _lines("US", "TBF SH PSQ SPXU:3 SQQQ:3")
)
#: Every ticker once: a share on two lists (most of the Nasdaq 100) is one line.
UNIVERSE = one_each(
    SP500, NASDAQ100, MIDCAP400, SMALLCAP600, RUSSELL, FTSE350, ETFS, YARDSTICKS, BROADS
)
stand = functools.partial(_stand, missing=universe_history.missing)
#: HIS LINES (his 29 Nov: "update all, greenkeeper to green them all"): the 22
#: he named, in his order, kept whole on every span. Not in UNIVERSE: watching widens no study.
WATCHLIST = tuple(
    map(
        {ln.symbol: ln for ln in (*UNIVERSE, *STUDIED, *LINES)}.__getitem__,
        """3LGO IBIT VUAG IITU 5QQQ AI3 3SMH SOX4 SPCX MUSK NVDA 3NVD MU 2MU AMD 3AMD VHYG
        ICDU IUSU ICSU IESU PLTR 3ANT""".split(),
    )
)
#: SPY, the S&P 500's history from 29 January 1993, never traded: a reference (R-RUNGS-5).
REFERENCE = tuple(line for line in ETFS if line.symbol == "SPY")


#: The ten funds the four strategies are scored on: the US fund of each kind in BROAD.
_US = {ln.symbol: ln for ln in UNIVERSE if ln.venue == "US"}
FUNDS_SCORED = tuple(_US[us] for us, _ in BROAD.values())
#: Twelve more held US funds the faithful cards read: bills, bonds, high yield, shares.
_READ_MORE = "XLB XLE XLF XLI XLK XLP XLU XLV XLY USO ACWI AGG GSG EMB SLV ICF RWX IEV"
#: The other plain US funds held ten years: commodity, currency, euro, country, bond, value.
_TEN_YEARS = """DBA DBB DBE DBP FXF FXY FXE UUP FEZ PALL UGA EWA EWD EWH EWK EWL EWM EWN EWO EWP
EWQ EWS EWW EZA EPI EIS ECH TUR THD BWX RPV"""
#: Plus every other held plain US fund (RB-857), and the funds strategies wait for.
FUNDS_READ = tuple(
    _US[s]
    for s in dict.fromkeys(
        "BIL HYG JNK TIP IWM DIA VNQ LQD EWJ VGK BND VWO".split()
        + _READ_MORE.split()
        + _TEN_YEARS.split()
        + [ln.symbol for ln in ETFS if ln.venue == "US" and ln.leverage == 1]
    )
    if _US[s] not in FUNDS_SCORED and _US[s] not in _KEPT_ELSEWHERE
)
#: The plain inverse funds a strategy that gains from a fall may hold (RB-1040), never a geared one.
INVERSE_READ = tuple(ln for ln in BROADS if ln.factor == -1)
#: Each of them again with its dividends in, kept under its own name beside the price as traded.
FUNDS_ADJUSTED = tuple(
    replace(ln, symbol=ln.symbol + TAG, adjusted=True, real_moves=frozenset())
    for ln in (*FUNDS_SCORED, *FUNDS_READ, *INVERSE_READ)
)
#: And every held S&P 500, Nasdaq 100 and MidCap 400 share the same way, once each, so
#: single-share strategies are judged on total returns.
SHARES_ADJUSTED = tuple(
    replace(ln, symbol=ln.symbol + TAG, adjusted=True, real_moves=frozenset())
    for ln in {
        ln.symbol: ln for ln in (*MIDCAP400, *NASDAQ100, *SP500) if ln.venue == "US"
    }.values()
)


def keep_scored_adjusted(
    root: Path,
    day: date,
    ask: Callable[..., tuple[Bar, ...]] = archive.fetch,
    lines: Sequence[Line] | None = None,
    bad: set[tuple[str, str]] | None = None,
) -> str:
    """Take each scored and read fund's dividend-adjusted history whole from the archive, in one
    answer, and restate it at root under its twin's name, never in place of the traded one. A fund
    the archive refuses is named, and the others are kept. Says nothing when all are kept.
    `lines`: only these twins; `bad`: filled with the plain line of each not kept."""
    answers = archive.gather(
        (*FUNDS_ADJUSTED, *SHARES_ADJUSTED) if lines is None else lines,
        day,
        functools.partial(ask, since=archive.REFERENCE_SINCE),
    )
    refused = []
    for line, answer in answers.items():
        if isinstance(answer, store.Refused):
            refused.append(f"{line.symbol} ({answer.reason})")
            if bad is not None:
                bad.add(universe_london.plain_of(line))
        else:
            archive.keep_reference(root / bars.LIVE, line, answer)
    return f"; with dividends refused: {', '.join(refused)}" if refused else ""


#: The London funds that pay, again with dividends in, kept only where the broker's prices agree.
LONDON_ADJUSTED = universe_london.paying((*BROADS, *LINES, *YARDSTICKS))
#: Eight currencies' dollar rates and eight US index closes, as the archive names them: kept
#: nightly as reference series, never in UNIVERSE, so no study or trade reads them as a line.
REFERENCE_SERIES = _lines(
    "US",
    "EURUSD=X JPYUSD=X CHFUSD=X AUDUSD=X CADUSD=X NZDUSD=X SEKUSD=X NOKUSD=X",
)
REFERENCE_SERIES += _lines("US", "^VIX ^VIX3M ^VVIX ^GSPC ^IXIC ^NDX ^DJI ^RUT")
#: Nine continuous front-contract futures (S&P 500, note, gold, soybeans, five currencies).
REFERENCE_SERIES += _lines("US", "ES=F ZN=F GC=F ZS=F 6A=F 6B=F 6C=F 6E=F 6S=F")
#: The US Treasury yield curve: three months, five, ten and thirty years, in percent.
REFERENCE_SERIES += _lines("US", "^IRX ^FVX ^TNX ^TYX")
#: Brent's front future, the dollar index, bond volatility and the nine-day VIX.
REFERENCE_SERIES += _lines("US", "BZ=F DX-Y.NYB ^MOVE ^VIX9D")


def keep_series(root: Path, day: date, ask: Callable[[Line, date], tuple[Bar, ...]]) -> str:
    """Ask the archive for each reference series and keep its daily bars at root through the one
    checked writer under its own name. A series the archive refuses is named; the rest are kept."""
    refused = []
    for line, answer in archive.gather(REFERENCE_SERIES, day, ask).items():
        if isinstance(answer, store.Refused):
            refused.append(f"{line.symbol} ({answer.reason})")
        else:
            archive.keep_reference(root / bars.LIVE, line, answer)
    return f"; reference series refused: {', '.join(refused)}" if refused else ""


def _older(path: Path, line: Line) -> tuple[Bar, ...]:
    """The bars held for the line, under the archive's: a day it does not give keeps its bar."""
    try:
        return bars.daily(path, line)
    except (LookupError, FileNotFoundError):
        return ()


def keep(
    path: Path,
    day: date,
    lines: Iterable[Line] = UNIVERSE,
    ask: Callable[[Line, date], tuple[Bar, ...]] = archive.fetch,
    second: Callable[[Line, date], tuple[Bar, ...]] | None = None,
    top: universe_broker.Top | None = None,
) -> dict[Line, Parked]:
    """Fetch each ticker's bars before day, judge them by the one store's checks and let the
    sound ones into the history database at path through its one writer, one ticker at a time,
    so the whole list is never held at once. A day only the second source gives enters under
    its own source. A ticker whose bars hold a fault the store parks for is parked with its
    reason, its sound bars kept; one the archive refuses today adds nothing, so none from an
    earlier day is read as today's. The rest carry on. The broker's bars (top) stand first,
    kept as the broker's over a free one already held; a newest day the archive gives without
    them keeps the broker's words (desk/fallbacks.py). A line the broker gave in full is judged
    on the kept bars and the broker's, the archive not asked."""
    parked: dict[Line, Parked] = {}
    for line in lines:
        broker, held = (top or {}).get(line), _older(path, line)
        full = universe_broker.in_full(line, day, held, broker)
        answer = held if full else archive.gather([line], day, ask)[line]
        given = set() if isinstance(answer, store.Refused) else {bar.day for bar in answer}
        shelf = held if second is None else second(line, day)
        under = [bar for bar in shelf if bar.day not in given]
        kept, theirs, park = universe_broker.judged(line, answer, day, under, broker)
        universe_broker.write(path, line, [bar for bar in kept if bar.day in theirs], shelf)
        lower = [bar for bar in kept if bar.day not in given | theirs]
        universe_history.fill(path, line, Source.MATRIX_DAILY, lower)
        free = [bar for bar in kept if bar.day in given - theirs]
        universe_history.fill(path, line, Source.ARCHIVE, free)
        universe_broker.unfilled(path, line, day, theirs, broker)
        if park:
            parked[line] = park
    return parked


def _mended(
    path: Path,
    day: date,
    line: Line,
    ask: Callable[[Line, date], tuple[Bar, ...]],
    second: Callable[[Line, date], tuple[Bar, ...]] | None,
    top: universe_broker.Top | None = None,
) -> tuple[dict[Line, Parked], str]:
    """Keep a line; a yardstick's missing sessions are filled from a second source, when given,
    and it is kept again. Returns the lines parked, and the days that stayed missing, named."""
    parked = keep(path, day, [line], ask, top=top)
    lost = universe_history.missing(path, line, day) if line in YARDSTICKS else ()
    if lost and second is not None:
        parked = keep(path, day, [line], ask, second, top)
        lost = universe_history.missing(path, line, day)
    return (
        parked,
        f"; yardstick {line.symbol} has no bar on {', '.join(map(str, lost))}" if lost else "",
    )


def refresh(
    path: Path,
    day: date,
    lines: Iterable[Line] = UNIVERSE,
    ask: Callable[[Line, date], tuple[Bar, ...]] = archive.fetch,
    second: Callable[[Line, date], tuple[Bar, ...]] | None = None,
    top: universe_broker.Top | None = None,
    parked: set[Line] | None = None,
) -> str:
    """Keep each line into the history database at path through the one writer, one at a time
    (a stopped run resumes by running again), and say what it did: lines refreshed, bars added
    (a line's gain on what it held; a bar is never invented or restated, so a day's second run
    adds none) and lines parked. A yardstick with a missing session is a named data fault,
    filled from the second source when one is given. Each parked line is added to parked."""
    refreshed = added = 0
    parked = set() if parked is None else parked
    faults = ""
    for line in lines:
        before = len(_older(path, line))
        more, note = _mended(path, day, line, ask, second, top)
        parked.update(more)
        faults += note
        added += max(0, len(_older(path, line)) - before)
        refreshed += 1
    done = f"{refreshed} lines refreshed, {added} bars added, {len(parked)} parked"
    return f"research refresh: {done}{faults}"


LISTS = {
    "sp500": SP500,
    "nasdaq100": NASDAQ100,
    "midcap400": MIDCAP400,
    "smallcap600": SMALLCAP600,
    "russell": RUSSELL,
    "ftse350": FTSE350,
    "funds": ETFS,
}


def pound_gaps(path: Path, day: date) -> str:
    """The pound's sessions with no rate held: their count and latest three; empty when none."""
    lost = universe_history.missing(path, POUND, day)
    last = ", ".join(map(str, lost[-3:]))
    return f"; the pound has no rate on {len(lost)} sessions, last {last}" if lost else ""


def leavers(data: Path) -> dict[str, date]:
    """Each share off the research list and the first night it was missing; its prices stay."""
    kept = data / "grid" / "store" / "LEAVERS.txt"
    if not kept.exists():
        return {}
    rows = kept.read_text(encoding="utf-8").splitlines()  # bounded: one row a share that left
    pairs = (row.split() for row in rows)
    return {name: date.fromisoformat(day) for name, day in pairs}


def _note_leavers(home: Path, day: date, names: list[str]) -> None:
    """Write down once each share the last night held and this one does not, with its day."""
    universe_broker.stage("the list's record")
    listed = home / "LISTED.txt"
    before = []
    if listed.exists():
        before = listed.read_text(encoding="utf-8").split()  # bounded: the list's own size
    found = leavers(home.parent.parent)
    found.update({name: day for name in before if name not in names and name not in found})
    left = (f"{name} {when}" for name, when in found.items())
    (home / "LEAVERS.txt").write_text(chr(10).join((*left, "")), encoding="utf-8")
    listed.write_text(chr(10).join((*names, "")), encoding="utf-8")


def _leavers_told(home: Path, day: date, names: list[str]) -> str:
    """On a week's first night: how many leavers still read from the database, naming each that
    holds none; nothing on other nights or when none has left."""
    told = home / "LEAVERS_TOLD.txt"
    week = day.isocalendar()[:2]
    if told.exists():
        said = told.read_text(encoding="utf-8").strip()  # bounded: one date
        last = date.fromisoformat(said)
        if last.isocalendar()[:2] == week:
            return ""
    gone = [name for name in leavers(home.parent.parent) if name not in names]
    if not gone:
        return ""
    every = {f"{ln.venue}:{ln.symbol}": ln for found in LISTS.values() for ln in found}
    path = home.parent.parent / bars.LIVE
    bare = [name for name in gone if name not in every or not _older(path, every[name])]
    told.write_text(f"{day}{chr(10)}", encoding="utf-8")
    kept = f"{len(gone) - len(bare)} of {len(gone)} leavers keep their prices"
    return f"; {kept}" + "".join(f", none held of {name}" for name in bare)


def _late(path: Path, day: date, line: Line, answer: store.Answer) -> None:
    """A line's late broker bars judged beside those held: the archive is not asked again."""
    keep(path, day, [line], lambda x, _: _older(path, x), top={line: answer})


def _with_dividends(
    data: Path,
    day: date,
    whole: Callable[..., tuple[Bar, ...]],
    wanted: Callable[[tuple[str, str]], bool],
    stage: str = "with dividends",
) -> tuple[str, set[tuple[str, str]]]:
    """Keep the wanted lines' copies with dividends: what to say, and the lines not kept."""
    us = [ln for ln in (*FUNDS_ADJUSTED, *SHARES_ADJUSTED) if wanted(universe_london.plain_of(ln))]
    london = [ln for ln in LONDON_ADJUSTED if wanted(universe_london.plain_of(ln))]
    bad: set[tuple[str, str]] = set()
    with universe_broker.asking(stage, len(us) + len(london), whole) as one:
        said = keep_scored_adjusted(data, day, one, us, bad)
        asked = functools.partial(one, since=archive.REFERENCE_SINCE)
        answers = archive.gather(london, day, asked)
        raw = functools.partial(whole, since=archive.REFERENCE_SINCE)  # no line of the count
        plainly = functools.partial(archive.gather, when=day, ask=raw)
        own, refused = universe_payers.at_own_price(data, answers, plainly)
        return said + refused + universe_london.kept(data, own, bad), bad


def _short(data: Path, day: date, of: set[tuple[str, str]]) -> dict[tuple[str, str], str]:
    """These lines' copies with dividends that lack their last session: line and copy's name."""
    short = {}
    for twin in (*FUNDS_ADJUSTED, *SHARES_ADJUSTED, *LONDON_ADJUSTED):
        if (plain := universe_london.plain_of(twin)) in of:
            held = _older(data / bars.LIVE, twin)
            if not held or held[-1].day != last_session(twin, day):
                short[plain] = twin.symbol
    return short


def _in_turn(
    data: Path, day: date, whole: Callable[..., tuple[Bar, ...]] | None
) -> tuple[Callable[[Sequence[Line]], set[tuple[str, str]]], Callable[[], str]]:
    """The night's copies with dividends in, in two turns, no whole one asked twice: the first call
    takes the tickets' lines' own (giving the lines whose copy was not kept or is a session short),
    the second all the others, then the short ones once more, and gives what every turn has to say,
    last the copies still short."""
    early, told = set[tuple[str, str]](), list[str]()

    def copies(first: Sequence[Line]) -> set[tuple[str, str]]:
        if not whole:
            return set()
        early.update((ln.symbol, ln.venue) for ln in first)
        stage = "tickets' copies with dividends"
        words, bad = _with_dividends(data, day, whole, early.__contains__, stage)
        told.append(words)
        return bad | _short(data, day, early).keys()

    def others() -> str:
        if whole:
            told.append(_with_dividends(data, day, whole, lambda x: x not in early)[0])
            if short := _short(data, day, early):
                # a home of its own: from the day's folder the first, short answer is read back
                home = data / archive.STORE / "again" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
                again = functools.partial(whole, home=home)
                stage = "tickets' short copies asked again"
                told.append(_with_dividends(data, day, again, short.__contains__, stage)[0])
                still = ", ".join(_short(data, day, early).values())
                told.append(f"; with dividends still a session short: {still}" if still else "")
        return "".join(told)

    return copies, others


def _timed(stage: str, run: Callable[[], str]) -> str:
    """Name one of the night's closing stages, run it and say its whole seconds."""
    universe_broker.stage(stage)
    began = time.monotonic()
    said = run()
    universe_broker.say(f"night: {stage} took {round(time.monotonic() - began)} s")
    return said


def _noon_and_members(
    live: Path,
    day: date,
    noon: Callable[[Path], str] | None,
    listed: Callable[[date], str] | None,
) -> str:
    """The night's last stage: the pound's noon rates, then the members by date."""
    rates = f"; {noon(live)}{pound_gaps(live, day)}" if noon else ""
    return rates + (f"; {listed(day)}" if listed else "")


def _london_funds(data: Path) -> str:
    """How many London funds answer, in the London funds command's own count (RB-1219)."""
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):  # by name, as `broad` loads: no import line
            command = importlib.import_module("lab.card_london")
            failed = command.main([], {"KESTREL2_DATA": str(data)})
    except (OSError, ValueError, LookupError, sqlite3.Error) as why:
        return f"; could not tell how many London funds answer: {why}"
    first = said.getvalue().partition(chr(10))[0]
    if failed:
        return f"; could not tell how many London funds answer: {first}"
    return f"; {first.partition(' have ')[0]} answer"


def _closing(
    live: Path,
    day: date,
    lines: Sequence[Line],
    broker: universe_broker.Broker,
    spent: list[float],
) -> str:
    """After the lines the broker missed: the dollar days' mend, then the source audit."""
    mended = _timed("the dollar days' mend", functools.partial(universe_dollars.mend, live, broker))
    universe_broker.say(f"night: the broker's asks took {round(spent[0])} s")
    audit = functools.partial(source_audit.audit, live, day, lines)
    return mended + "; " + _timed("the source audit", lambda: audit()[1])


Depth = Callable[[Path], int]  #: asks how far back prices go


def nightly(
    data: Path,
    day: date,
    lines: Sequence[Line] = UNIVERSE,
    ask: Callable[[Line, date], tuple[Bar, ...]] = archive.fetch,
    second: Callable[[Line, date], tuple[Bar, ...]] | None = None,
    noon: Callable[[Path], str] | None = None,
    listed: Callable[[date], str] | None = None,
    whole: Callable[..., tuple[Bar, ...]] | None = None,
    broker: universe_broker.Broker | None = None,
    depth: Depth | None = None,
) -> str:
    """The night's work, the broker asked first when given (history.daily): refresh every line's
    daily bars, the tickets' lines first and said final, into the history database (beside the
    live path, the door), and write REFLECTS.txt in data/grid/store: the day, each list's size
    and a fingerprint of the tickers, so a reader knows which day and list the database reflects.
    `noon`: the pound's noon rates; `listed`: the members by date; `whole`: dividends in."""
    home = data / "grid" / "store"
    top: universe_broker.Top = {}
    left, parked, spent = float(universe_broker.ASK_SECONDS), set[Line](), [0.0]  # spent asking
    broker = universe_broker.timed(broker, spent) if broker else None

    def heard(part: Sequence[Line]) -> None:
        if broker:
            top.update(universe_broker.heard(day, part, broker, lambda: left - spent[0]))

    copies, dividends = _in_turn(data, day, whole)
    ordered = universe_broker.tickets_first(data / bars.LIVE, day, lines, heard, parked, copies)
    counted = universe_broker.counted(ordered, len(lines), ask)
    said = refresh(data / bars.LIVE, day, *counted, second, top, parked) + dividends()
    series = functools.partial(whole, since=archive.REFERENCE_SINCE) if whole else ask
    with universe_broker.asking("reference series", len(REFERENCE_SERIES), series) as one:
        said += keep_series(data, day, one)
    if broker:
        late = functools.partial(_late, data / bars.LIVE, day)
        said += universe_broker.retried(day, top, broker, late, left - spent[0])
        said += _closing(data / bars.LIVE, day, lines, broker, spent)
    names = sorted(f"{line.venue}:{line.symbol}" for line in lines)
    finger = hashlib.sha256(" ".join(names).encode()).hexdigest()[:12]
    sizes = " ".join(f"{name}={len(found)}" for name, found in LISTS.items())
    held = (f"day {day}", f"lines {len(names)} {sizes}", f"fingerprint {finger}")
    home.mkdir(parents=True, exist_ok=True)
    _note_leavers(home, day, names)
    said += _leavers_told(home, day, names)
    (home / "REFLECTS.txt").write_text(chr(10).join((*held, "")), encoding="utf-8")
    said += _london_funds(data)
    last = functools.partial(_noon_and_members, data / bars.LIVE, day, noon, listed)
    said += _timed("noon rates and members", last)
    deep = functools.partial(depth_due.nightly, data, day, depth)
    return said + _timed("price depth", deep)


#: A page's note lacking only named funds' dividend-added series (RB-857), around their names.
LACKS_ONLY = ("no dividend-adjusted bars for ", "; every other part is there")
#: A page's note waiting on one reference series alone, word for word, and the series it names.
WAITS_ON = {"VIX index": "^VIX"}


def _first_held(live: Path, symbol: str) -> date | None:
    """The first day the store holds the American series; None when it holds none of it. No store
    there at all is a FileNotFoundError: that is not knowing, never a no."""
    try:
        kept = bars.daily(live, Line(symbol, "US", CURRENCY["US"], 1))
    except LookupError:
        return None
    return kept[0].day if kept else None


def _read_again(live: Path, needs: str) -> tuple[str, str] | None:
    """A waiting page's new class and need, read against the series kept now; None: as it was."""
    start, end = LACKS_ONLY
    names = needs[len(start) : -len(end)].split() if needs.startswith(start) else []
    if needs.endswith(end) and names and all(_first_held(live, s + TAG) for s in names):
        return "RUNS TODAY", ""
    series = WAITS_ON.get(needs)
    first = _first_held(live, series) if series else None
    return ("UNSURE", f"{series} held from {first}: read the page again") if first else None


def landed(data: Path, old: Path, new: Path) -> str:
    """Read the list's pages waiting for data (class DATA) again against the series kept at data,
    write the list to new (old is never written over) and say how many waited, how many still
    wait and which were freed. A note the reading does not know is left word for word."""
    if new.resolve() == old.resolve():
        raise ValueError(f"{old}: the list read is never written over; name a new list")
    waited, freed = 0, []
    with old.open(encoding="utf-8") as given, new.open("w", encoding="utf-8") as out:
        head = given.readline().rstrip("\n").split("\t")
        ident, kind, need = (head.index(n) for n in ("id", "class", "what it needs"))
        out.write("\t".join(head) + chr(10))
        for row in (ln.rstrip("\n").split("\t") for ln in given):
            waited += row[kind] == "DATA"
            again = _read_again(data / bars.LIVE, row[need]) if row[kind] == "DATA" else None
            if again:
                row[kind], row[need] = again
                freed.append(row[ident])
            out.write("\t".join(row) + chr(10))
    still, named = waited - len(freed), ", ".join(freed) or "none"
    return f"{waited} pages waited for data, {still} still wait; freed: {named}"


def import_history(data: Path, day: date) -> str:
    """The yardsticks' and reference lines' sessions the history database lacks, named."""
    return universe_history.run(
        data / bars.LIVE, (*YARDSTICKS, *REFERENCE), day, [*YARDSTICKS, *REFERENCE, *BROADS]
    )


if __name__ == "__main__":
    DATA = Path(os.environ.get("KESTREL2_DATA") or sys.exit("universe: no KESTREL2_DATA"))
    TODAY = datetime.now(UTC).date()
    if sys.argv[1:] == ["history"]:
        sys.stdout.write(import_history(DATA, TODAY) + chr(10))
    elif sys.argv[1:2] == ["nightly"]:
        other = matrix(Path(sys.argv[2])) if len(sys.argv) > 2 else None
        from lab import members_feed  # after the module is built: members_feed imports this one

        said = nightly(
            DATA,
            TODAY,
            second=other,
            noon=universe_history.noon,
            listed=members_feed.drift,
            whole=archive.fetch,
            broker=history.daily(datetime.now(UTC), home=DATA),
            depth=depth_due.command,
        )
        sys.stdout.write(said + chr(10))
    elif sys.argv[1:] == ["broad"]:
        # loaded by name: an import line would make the ladder reach this list's code (lab.cell)
        pounds = importlib.import_module("lab.history_bars").pounds(DATA)
        listed = {(ln.symbol, ln.venue): ln for ln in UNIVERSE}
        found = stand(DATA / bars.LIVE, TODAY, pounds, listed)
        sys.stdout.write(chr(10).join(s.says() for s in found) + chr(10))
    elif sys.argv[1:2] == ["landed"] and len(sys.argv) == 4:
        sys.stdout.write(landed(DATA, Path(sys.argv[2]), Path(sys.argv[3])) + chr(10))
    elif sys.argv[1:] == ["noon"]:
        sys.stdout.write(universe_history.noon(DATA / bars.LIVE) + chr(10))
    else:
        other = matrix(Path(sys.argv[2])) if len(sys.argv) > 2 else None
        sys.stdout.write(refresh(Path(sys.argv[1]), TODAY, second=other) + chr(10))
