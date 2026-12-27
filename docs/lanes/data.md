# The data lane

The data lane's own decisions, each a dated `###` entry saying what was decided, the
options, why, and the evidence; newest last. Only this lane's scribe writes here, so no
other lane's pull request touches these lines. Held to a size a session reads whole
(`BUDGET.json`, `max_lines_per_lane_doc`): when it is full, the scribe folds the oldest
settled entries into one short summary entry; git keeps every word.

## Decisions

### 2026-11-13 to 14 — the first day's decisions, folded (the oldest settled entries)
Sixteen entries (some bullets since dropped), each settled and built, folded into one; git keeps every word (the file before this fold: `git log -p docs/lanes/data.md`).
- *Settled:* the scenes read fourteen months on each venue's calendar; one refused line parks alone with its reason; a frozen feed, a suspension and a crash each have a rule; the research list (1,065 tickers) is kept apart from the twenty trading lines;
  UK tax is a fact on each line; VUAG, EQQQ and IDTL are the twins (yardstick VUAG); the fast store is SQLite in WAL mode (#80-#96).

### 2026-11-14 to 15 — head start, currency, store rules, adjusted closes, folded (#175-#294)
Old five-minute bars and ibkr_store, Stooq and mark_the_trend files are a fill-only head start (#175-#254); currency steps judged by the day's pound (#217, #220); every `desk/store.py` rule pinned by a synthetic table (#225-#230); adjusted stores never overwrite raw (#286); closes within 39 minutes of close kept (#294). Git keeps the words.
VUAG's 2019 gap filled from a checked shelf, never forward-filled (R-RUNNER-104); every venue has a calendar and SimCity worlds are dated on trading days (R-RUNNER-107); `python -m lab.universe` refreshes research (R-RUNNER-116); a bar with only a bad high or low is kept and repaired, and an impossible low likewise (R-RUNNER-175, -185); the keeper cleans kept history again when the store rules change (R-RUNNER-182); a missing yardstick day is a named fault filled from a second source (R-RUNNER-179). Each took its recommended option; git keeps the full entries.

### 2026-11-16 — two databases, the free collector, SPY's history, the one calendar and eleven store rules, folded (#303-#571)
The store became two databases, long and short (#442); the free collector writes second-opinion prices, macro series, earnings dates and news once a day (#460); the archive's daily answers are kept raw (#458). SPY is kept from January 1993 as a reference series (#303, #475); the one calendar names market events (#453); the broker's daily bars stand first at the one writer (#517, #521); head-start jobs write both databases under their own sources (#520-#533); intraday rollup bars are a Candle type with source (#539), a pulled bar wins over a rolled one and any difference is a recorded fault (#571), a 4h bar starts at UTC multiples of 4h, and the adjusted twin is a separate tagged Line. Git keeps every full entry (`git log -p docs/lanes/data.md`).

### 2026-11-16 to 19 — SGLN, backfill, pull, keeper, archive and store rules, folded (#574-#863)
Settled: SGLN's 15 April 2013 close is a recorded real move, so SGLN clears; `desk/backfill.py` fills a missing daily bar for any named line and day; the calendar's sessions reach back to 1993. Git keeps the options.
Settled: history pulls pace one ask per 11 s (a fixed gap, no counter); `--live` rotates two of twenty lines a minute (a stateless rota), stale after two minutes, asking since the last held bar (floor 2 minutes, first run an hour), pacing counted by the word in a refusal; intraday candles read as epoch seconds; intraday bars fail loudly, never stored by day; the pound before December 2003 comes from FRED DEXUSUK under its own source label; `--roll` replaces on key (the live copy is the truth). Git keeps every word.
Settled: the keeper names lines parked live; pulled broker bars are written to the history database; calendars reach 2030; the archive is spared (slow, backing off, cached, obeys Retry-After) and its pace is a courtesy, not a probed limit; the keeper shows the source's delay and writes receipts with a stale-line alert; the history pull knows what the database holds; the research store has a home, a nightly refresh and a clear-out; 5QQQ starts 22 August 2024 (its jump a unit change), SGLN's garbled 2011 is handled by a start date, 3LGO's history is recorded; the keeper's command asks the broker first and each timeframe pulls as far back as IBKR gives in one ask. Git keeps each entry's detail.
Settled: a refused line is kept and parked, never wiped (withdrawal a table beside `bar`, R-RUNNER-309); arrival time lives in the receipt, no schema change (DQ-10, DQ-12); an unfillable short-timeframe gap is named red; six store rules (whole writes, `rollup:<from>` sources, HOURS_YEARS and SESSION_YEARS, volume 50%, one price grid, fault window 400 sessions). Git keeps every word.

### 2026-11-23 to 29 — withdraw rule, unmeasured members, keeper checks, folded (#2088-#2587)
Settled: a refused day is withdrawn only when the stored bar is the refused bar (#2088); unmeasured
member sources are named UNMEASURED, never bought (#2098); only held-but-behind spans are stale, a
missing old bar is named, the live-day copy silent (#2201-#2208); the keeper receipt is append-only,
a torn line skipped and said again, never lost (#2587). Git keeps every word.

## LADDER (until 13 November; since then GRID and RUNGS)

### 2026-11-13 — the ladder's unit of work: days only, the whole history, keyed by what it read

**Decided.** A cell is one strategy, one line and a window of days (`lab/cell.py`): its record is the days bought and sold, keyed by a code version and a data version.

**The choices, and why.**
- *What the record holds.* Options: days only; days with prices and a profit before costs;
  a profit after costs. Chosen: days only. The canon reports no result without its costs,
  and pricing a trade honestly needs the fill convention, the sizing and the exchange rate
  of each day, which are a rung of their own. Days are facts every later rung agrees on.
- *Where the rule starts.* Options: at the window's first day; at the line's first bar.
  Chosen: the line's first bar, with nothing after the window's end shown. A rule needs up
  to 200 days to warm up, and the money lane found that a decision depends on where the
  history starts; starting where the desk starts keeps the ladder's decisions the desk's.
- *Which trades are the window's.* A trade belongs to the window it was bought in, so
  windows laid side by side count each trade once.
- *The code version.* Options: the git commit; a hand-kept list of files; every file of the
  repository that `lab/cell.py` reaches through its imports. Chosen: the files reached,
  read once as the process loads them, Windows line endings ignored. A commit moves with
  any document, and a hand-kept list goes stale the day someone forgets it; following the
  imports cannot forget a file the result depends on.
- *The data version.* Every bar the rule was shown, so a bar changed years before the
  window moves the key, and one after the window does not.

**Evidence.** Nine contract tests, seen failing first. Seventeen deliberate breaks of
the module were driven against them; fifteen were caught at once. Two showed the test
itself was blind (Windows writes its own line endings, so the "same code on Windows" check
compared like with like; and the package files were never proven counted, which hid that
`lab/__init__.py` was not hashed at all): both fixed, and each break then caught. Two more
survived because the code was not needed (a filter on package names, and hashing file
names); that code was deleted, not tested. A blind review found nothing blocking; its
test gaps (a high or low changed alone; the pairing of each buy with its own sell) and
bars out of order being accepted were fixed, each break driven and caught.

### 2026-11-13 — the ladder's batch: a journal on disk, failures retried, one code per run

**Decided.** A batch runs a list of cells in turn (`lab/batch.py`) and appends each
outcome to a journal file, one line per cell, forced to disk before the next cell starts.
A cell that raises is recorded with its error and the batch carries on. On a restart the
journal's records made by the same code are kept and those cells are not run again.

**The choices, and why.**
- *Where progress lives.* Options: a journal of finished cells; one file per cell; a
  database. Chosen: one append-only journal of JSON lines. One file is the simplest thing a
  stop cannot corrupt: a line cut short by a stop is the one cell that never finished, and
  it is cut off and run again.
- *Is a failed cell done?* Options: done, so the next run repeats the failure; not done, so
  it is tried again. Chosen: tried again. The blind review showed why: what failed a cell
  may be a missing day of data since filled, or a reader outside the code the key covers,
  and a failure kept as done would hide the mend for ever. A cell that truly cannot run
  costs one failure line per start.
- *Which code's results count.* Only records made by the code this process runs. A batch
  refuses to start when the code on disk is no longer what it loaded, as its records would
  claim code it is not running: each batch runs in a fresh process.
- *What a restart trusts.* For now a kept record is trusted without re-reading its bars;
  checking the data version is the ladder's next item.

**Evidence.** Four contract tests, seen failing first (the module did not exist). Sixteen
deliberate breaks driven; fifteen caught. The one left is the forcing of each line to
disk, which only a killed process would show. A blind review found nothing blocking; its
two findings (failed cells never retried; cutting a torn line by emptying and rewriting
the whole journal, which a second stop could lose) were fixed, and each fix driven red.

### 2026-11-13 — the ladder keeps a result by what made it: its code and every bar it read

**Decided.** A batch keeps a result by its key, the code version and the data version, and
runs a cell again only when one of them has changed (`lab/batch.py`). Each run reads every
cell's bars again to find its key; a journal record with that key is the cell's result.

**The choices, and why.**
- *How a batch learns the bars changed.* Options: trust a kept record until told otherwise;
  a fingerprint per line kept by the store; read the cell's bars and hash them each run.
  Chosen: read and hash each run. The store keeps no version of its own yet, and a record
  from bars since corrected must never be kept; reading a line is cheap beside running the
  rules on it. A benchmark may later ask for the store's own fingerprint.
- *Which bars count.* Only those the rule is shown, up to the window's end, as in the key a
  cell already carries: a bar corrected after a window ends leaves that window alone.
- *Old records.* Records under other code or other bars stay in the journal, never matched;
  the journal is append-only, and growing it is cheaper than rewriting it.

**Evidence.** A contract test seen failing first (a corrected bar left the old result
kept). Nineteen deliberate breaks driven; thirteen caught at first, and the blind review
found the same gap: no test could tell a kept result from one worked out again. A count of
the rule's real runs was added; the five breaks it should catch were driven again and all
caught. Two remain, both in the unit of work's own fingerprint and owed to its contract
test: a change of volume alone, and two bars on one day (`docs/STATUS.md`).

### 2026-11-13 — the ladder's first rung: thirty trades, two standard errors, after costs

**Decided.** A strategy passes the first rung on a line (`lab/rung.py`) when it made at least
thirty judged trades and the average of their returns after costs is at least two standard
errors above nothing. Each trade is sized by the desk's own sizer at the close it was
decided on, bought at the next open through the desk's own pretend broker with its stop
resting there, and sold by that stop or at the open after the rule's sell. Both legs are
priced by the desk's one cost model, and every verdict names the broker whose schedule
priced it.

**The choices, and why.**
- *What is judged.* Options: total profit; the profit per day; the return of each trade.
  Chosen: each trade's return after costs, on the pounds paid. Trades are separate bets,
  so their spread measures how much of the average is luck; days inside one trade are not.
- *The bar.* Options: any profit after costs; two standard errors; a stricter bar now.
  Chosen: two standard errors and thirty trades, the textbook bar. Many cells tried at
  once will throw up chance winners at this bar (about one in forty), which is why AG-01
  asks for a luck correction for every trial: that is a rung of its own, in the book.
- *The fills.* Options: the rule's own days only; the desk's fills and stop. Chosen: the
  desk's. The blind review showed that leaving out the stop the desk always sets would
  judge trades the desk never makes. The stop is the pretend broker's own, never a copy.
- *A sale's cost.* The desk's cost model prices only a buy. Options: wait for the money
  lane; write a sale's fee in the ladder; charge a sale what a buy of the same shares costs
  beyond its value. Chosen: the last, through the one model; on dollars it charges a little
  more than the truth, never less. A sale's own cost is asked of the money lane.
- *Trades not judged.* One still held at the window's end, or sold on its last day, has
  no sale price inside the window, and the rung reads nothing after it.

**Evidence.** Five contract tests. On a hand-made trade every number is worked by hand, in
pounds and in dollars, and the stop sells it. A planted edge passes on eight random
histories (forty tried, all passed) and no edge fails on eight (forty tried, none passed,
the highest 0.51 standard errors); an edge the £3 least commission eats at a £500 capital
fails, though it stood over three standard errors before costs; and fixtures sit either
side of each bar (1.98 fails, 2.14 passes; 29 trades fail, 30 pass). Thirty-five deliberate
breaks were driven over two rounds; the first left six alive, showing the tests too loose,
and the fixtures were rebuilt. Every break is now caught but two that cannot differ ("over
2" for "2 or over", and the arithmetic setting). The blind review's two blocking findings
(the stop left out, the statistic left loose) are fixed; the rest is in `docs/STATUS.md`.
The tests were written after the module, not seen failing first; the breaks stand in.

### 2026-11-17 — the day's DATA decisions, folded (#671-#822; the oldest ladder-era entries)

Archive and pull: `archive.SINCE` moved to 1 Jan 2000, one home (#691); the alert is a pure line from `archive.json` and the clock, the runner sends it (#671). Pull depths follow IBKR's per-bar-size limits, pages, a refused page after data ends the walk quietly, a line with no listing is left out, never written in raw pence (#710, #725; R-RUNNER-216). A refusing archive ends the round, one line's 404 refuses that line alone (#732, data-archive-spared). The pull asks only timeframes on the store's marks; 1h, 4h, 1wk are rolled locally to the UTC marks (30m base for 1h/4h, daily for 1wk), a pulled bar beating a rolled one (#739, #760; R-RUNNER-216); a rolled bar disagreeing with a held one is a FAULT line on stderr, the held bar stays (#780). A bridge fills any session of the last 30 days that shelf, archive and broker all lack from five-minute bars, for every line (#747, R-RUNGS-16); one-minute bars reuse `paper._five` with a placeholder start (#757, R-RUNNER-290). A non-HTTP fault on one vendor exits 0 while others gave data, still named on stderr (#744, R-RUNNER-284).

Units and IBKR first: `history.in_currency` is the one place broker pence become the line's currency; an Unlisted line's broker bars are refused (#719, R-RUNNER-279). An untraded flat bar cannot hold a unit against a traded one (#721, R-RUNNER-274, -275; SGLN). IBKR is first for every line: a beyond-2% disagreement holds IBKR's bar and records the fault, `Kept.unasked` lines are asked again (#751, R-RUNNER-276). A shelf a hundredth of the archive's is a unit fault, the factor applying only on evidence of 5 or more shared sessions, never by venue (#753, R-RUNNER-272); UNIT_SHARE is 0.95 of shared days, days still apart named faults, no park (#768, R-RUNNER-307). The live round marks each due line started and has its own deadline (#727, #730; R-RUNNER-277, -280).

Structure and monitor: `history.daily`'s `home` stays optional until PAPER and MONEY pass it, then is required (#759, #769, #778; R-DATA-49, R-DATA-52). `desk/store.py` split to `desk/store_parts.py`, `product_files` raised to 81 under his standing 13 Nov ruling (#764, R-RUNNER-288); `lab/universe.py`'s reading rule and `matrix` moved to `lab/universe_parts.py` (#784, R-RUNNER-289). The quality monitor starts with the daily timeframe and skips a line with no 30-minute bars (#797, #811; R-RUNNER-217); the parked cap is 10% of lines (#795, DAT-03, DQ-01). Deep history: option B (`desk/store.py` uses `venues.SESSION_YEARS`) alone would park AAPL, NVDA and AMD, so nothing landed without the whole fix, `desk/bars_parts.py:24` included (#819, #821, #822; R-DATA-54).

### 2026-11-19 — a series' adjustment basis is read from its bars' sources (#870, R-RUNNER-217)

Options: add a basis column to the store (outside the claim) or derive the basis from each bar's recorded source (chosen, in
claim). IBKR and IBKR_DAILY form one basis, ARCHIVE and BACKFILL another, each old-desk source its own; a series mixing bases is
a named red fault that `monitor` prints. Restating a mixed series onto IBKR's basis is not built.

### 2026-11-19 to 20 — five settled entries, folded (#872-#935; git keeps every word)
R-DATA-58 declined, the fresh pull kept (#872; volume basis R-DATA-59 waits on him); the headstart
pass takes its lines as a parameter (#901); bars.py split along its schema into bars_schema.py
(#905); no separate backfill list, the park bounds it (#915); a session of today is closed once
its closing auction ends (#935). Each took its recommended option.

### 2026-11-20 — the rollup source waits for a claim naming desk/bars_schema.py (#940, R-RUNNER-217)
Options: (a) edit bars_schema.py anyway (the check refuses); (b) reuse an existing Source for the rollup (wrong provenance,
rejected); (c) land nothing and ask for the claim to include desk/bars_schema.py (chosen). Adding the member elsewhere would
make a second home for Source (#930 landed step 1 only).

### 2026-11-20 — no purchase of a breadth feed (#917, R-RUNNER-346, R-MONEY-35)
Options: buy a feed (NYSE, McClellan; spend is his hard line, refused); use unconfirmed scraped symbols (^ADVN/^DECN, no
free download, not re-checkable, rejected); leave the Zweig row out of the catalogue (chosen, as the request itself says).
Waits: operator.

### 2026-11-20 — the quality monitor goes red past the parked cap (#1037, DQ-01)
Options: report the coverage score only, or go red when more than 10% of lines stand parked. Chose red: the box asks for "a cap on the share of lines parked" and DQ-01 makes the desk unfit past it. Insufficient history on a line is reported in the score, not red, since new lines (3LGO) would alarm daily.

### 2026-11-20 — the coverage lookback has one home, the grid's sweeps (#1059)
Options: (a) keep `coverage.LOOKBACK` at a hand-written 200 (rejected: the grid's SWEEPS try settings up to 250, so it would
trade lines with too little history); (b) read the longest setting from `desk/strategy.py` SWEEPS (chosen): a line now needs 500
sessions, twice the longest lookback, before a rule may trade it, and the number is written once.

### 2026-11-20 — no blocking request; R-DATA-57's local Stooq step needs a move first (DATA, s1)
Options: (a) add local Stooq to `desk/backfill.py`'s order now (rejected: the Stooq readers live in `lab/headstart*.py`, which `desk/` may not import, so it needs the reader moved into `desk/` first, more than a ten-minute step and over the unit-test line balance); (b) record it and build nothing (chosen). Next step: move the daily Stooq reader into `desk/`, then add it to `backfill.ordered`.

### 2026-11-21 — no blocking request; nothing in the book fits ten minutes (DATA, s3)
Options: (a) build the disk roll-off (OPS-07) now (rejected: the disk watch is built in `desk/quality.py`; roll-off needs a rule on which research files age out, a business choice with no scene behind it); (b) start the pre-2010 window or survivorship boxes (rejected: each is a multi-module build, and the lane's open requests are all `later`); (c) note it and land nothing else (chosen). Every open request to DATA is `later` or waits on the operator (R-DATA-57, -59), so none was taken.

### 2026-11-20 — the quality monitor watches free disk as a share (DATA, #1098, #1107, OPS-07)
Options: (a) an absolute floor in gigabytes; (b) a floor of 10% free (chosen, recommended: it follows the drive). The check is called from `monitor` (#1107 fixed #1098, which built `quality.disk` but never called it) and tested through the monitor at 5% and 50% free; the command's entry checks it, not the monitor's inner tests, so they do not depend on the test machine's disk. Still owed: the roll-off rule for old research files (his yes before deleting), and the runner job reading the red.

### 2026-11-20 — daily advances and declines derived from our own bars (DATA, #1104, R-RUNNER-346, R-MONEY-35)
Options: (a) buy a vendor series (spend, a hard line); (b) derive from the store's own S&P 500 bars (free, survivorship-biased; chosen, per his "go with recommended"); (c) no row. `universe.breadth(root, lines)` reads each session's advances and declines through the same checks; no change of scale counts as a move, a line with no file is left out. Any verdict using it states the survivorship caveat (today's members only). Not yet wired into the Zweig rule, no stored series yet.

### 2026-11-21 — bars and faults in one file per line (DATA, #1210, R-DATA-55)
Options: (a) one CSV with fault rows in a `fault` column (chosen: a single replace, so a crash cannot part them); (b) a second table or sidecar kept in step (rejected, two files can part). `lab/sweep.py`'s `.faults` filter left alone (not DATA's file, harmless; asked of GRID). Older stores keep an orphan `*.faults.csv` until the next nightly prepare rewrites each line.

### 2026-11-21 — 15m and 30m bars rolled from five-minute bars; a never-held span is nothing to build (DATA, #1243, R-DATA-56 part)
Options: keep `LookupError` and skip all rolling; or tolerate a never-held span (chosen: each timeframe is independent, so weekly bars now build from daily alone). Whole runs only, a held bar stays, clashes recorded. Remains: 1m to 2m/5m/10m (needs a `rollup:1m` Source in `bars_schema.py`) and the filler writing them.

### 2026-11-21 — R-RUNNER-419 (desk/daily_local.py) not built (DATA, #1396, R-RUNNER-351)
desk/ is at its 100-file cap and stays stdlib (no pyarrow, his rulings 13/14 Nov), so moving the local-Stooq daily reader into desk/ needs a loosening of one of them. Options: (a) raise the desk file cap; (b) allow pyarrow in desk/; (c) keep the reader in lab/ and let backfill take a local-Stooq `Ask` passed in (already supported by `ordered`, #1356). Chosen: (c), nothing to build. data-headstart stays held (waits: operator): the catalog_v2 register tag (outside the repository) and the research list's bars remain.

### 2026-11-22 — old database timeframes enter by their marks; 1m left out (DATA, #1480, R-RUNNER-350 part 3)
Options for the 1m rows: (a) carry them through the five-minute bar type, losing most of them; (b) leave 1m until the store's checks take any span's bar. Chosen: (b), because `desk/bars_parts.checked` accepts only five-minute bars and lies outside the claim. 15m, 30m, 1h, 4h and 1wk rows enter through the existing vouch-and-check path as `Source.DATABASE`; off-mark rows (:30 hours, Friday weeks) are counted as refused, never re-stamped. Remains: the 1m rows (11,699 for SPY), asked as the next R-DATA request.

### 2026-11-22 — store_scope fold into coverage routed through runner ops (DATA, #1590, #1592)
Options: (1) raise the desk/ file cap to 101: loosens a guard, NO (hard lines default NO). (2) Delete `desk/store_scope.py` and its manifest line from the lane: NO, `test_lanes` refuses removed manifest lines. (3) Write the fold as a request (R-DATA-63) for runner ops to carry out on a non-lane branch, test first. Chosen: (3), on Coordinator 33's ruling and his "always go with recommended". Remains: the fold itself (waits: R-RUNNER-419).

### 2026-11-22 — a quote-currency change is dated on its line (DATA, #1609, R-RUNGS-20a)
Options: (a) infer the change from the bars (a step by the pound's rate): rejected, B3 says facts about a ticker come from reference data; (b) record the first day on the line as `requoted` and let the store's neighbour test keep that day (chosen); (c) leave the step refused and park the line. Chosen (b) because a real re-quoting is not a fault and an undated step still is: the contract test shows it refused undated and kept dated. Not done: the dates for HVPE (2015-09-09), NBPE (2017-05-02), VOF (2016-03-30) need a named home in the line master, as they are research-list members outside the twenty in `desk/lines.py` (R-RUNGS-20 remains); nor the eight real gaps. The fold of store_scope into coverage stays Coordinator 33's ruling, written as R-DATA-63; nothing here deletes a module.

### 2026-11-22 — SPY and QQQ stay in LINES only as price references (DATA, #1634, data-isa-twins)
Coordinator 54's ruling, honoured as written: his 13 November ruling is that SPY and QQQ leave the twenty traded lines; they stay only as price references (`lines.REFERENCE`), never traded. Options: remove them now (breaks `desk/keeper.py`, conformance, the Mansfield rule and ladder tests, all outside the claim) or reword and wait (chosen). Requests R-DATA-64 (GRID), -65 (RUNGS), -66 (MONEY) ask those callers to read `lines.REFERENCE`.

### 2026-11-22 — total return is the archive's adjusted twin (DATA, #1659, data-dividends)
Options: (a) the adjusted twin the keeper already holds, no new schema (chosen: smallest, uses data kept); (b) store dividend events beside bars, which needs `desk/bars_schema.py`, outside the claim. `bars.total_return(path, line)` gives a reference series' twin and any other line as held (VUAG, the yardstick, accumulates). Readers in RUNGS, PAPER and MONEY are not yet filed.

### 2026-11-22 — HOVER counts cells, not sessions (DATA, #1654, data-monitor)
Options: count sessions missing, or count cells (chosen: cheaper at a five-minute cadence). A fault is a cell held but behind the last session; a gap is a cell holding no bar. VUAG's unsupplied spans (1m, 15m, 30m, 4h) are exempt, per his note; each span is read from the database that holds it, so both databases are covered.

### 2026-11-22 — two research readers for one step (DATA, #1653, data-door-bars)
Callers (sweep, batch, grid, research refresh) pass the CSV root, so swapping `read` needs files outside the claim. Chosen: keep both readers for one step rather than derive the database path from the root by a hack.

### 2026-11-22 — EODHD first, rotated by day (DATA, #1663, data-collector)
EODHD answers plain JSON; rotation by day ordinal audits all 13 London lines in turn. Alpha Vantage earnings come as CSV and need their own reader, left for the next step.

### 2026-11-22 — note files chosen from each box's subject (DATA, #1623, #1649)
Files and ordering for the unnoted boxes chosen from each box's subject and wiring; boxes needing deletion or new spend are marked waits: operator.

### 2026-11-22 — alarm wired into the monitor, state kept, sending left to the runner (DATA, #1658, #1689)
Options: a new alarm path vs reading the existing `archive.alert` in `quality.monitor`; chosen the second (one home per rule). Hover state lives in KESTREL2_DATA, replaced whole; sending from desk code rejected because the runner owns Telegram (one client per external system).

### 2026-11-22 — collector: BLS by GET, EIA starts with WTI, earnings CSV deferred (DATA, #1712, #1728)
BLS through its GET endpoint with the key (option: POST body; GET keeps one asking path). EIA limited to WTI spot first (a series is one tuple). Alpha Vantage earnings come as CSV: bend the one reader or add a separate source kind; recommended the second, left for a later step.

### 2026-11-22 — survivorship measured on Members, no new module (DATA, #1715)
`Members.survived` is a property of the existing class (fewest lines). data-members box not ticked: FTSE 350 and the funds are still owed.

### 2026-11-22 — register is a report, not a red (DATA, #1699)
Options: (a) red when a newest bar came from a replacement, rejected: the archive filling a gap is the design working, red would be noise; (b) report only, chosen.

### 2026-11-22 — one price reader; breadth kept, moved (data-door-bars, non-lane PR)
Options: (a) delete `breadth` with the CSV reader, as the box said; (b) keep it, read through the door. Chose (b): R-RUNGS-32 owes it a caller, and moving it costs no new code. A line the database lacks raises FileNotFoundError, as a missing CSV did, so the ladder counts the cell as failed (`ladder.FAILED`; widening FAILED to LookupError would swallow KeyError bugs; blind review finding), and breadth leaves such a line out, as before.

### 2026-11-22 — span table and alarm line; the runner sends (DATA, #1736)
Options: a Telegram client in `desk/quality.py` (rejected: outside the claim, one client per external system) vs printing `ALARM <message>` and the `table` text for the runner to send (chosen). Supersedes #1689's `SEND:` wording.

### 2026-11-22 — survivorship bias stated, not full point-in-time lists (DATA, #1750)
Options: full past lists for FTSE 350 (no record exists) vs measuring and stating the bias per verdict (chosen, his standing ruling to take the recommended). `lab.members.bias` builds the line; verdict writers in RUNGS must print it (R-DATA-68).

### 2026-11-22 — BEA added, earnings CSV left to a later card (DATA, #1752)
Options: a CSV parse hook in the collector now vs a later card (chosen, smallest green step). Collector at 11 sources.

### 2026-11-22 — research refresh writes the database; shelf kept only under the archive (DATA, #1767)
Options: the whole database as shelf (rejected: it would park a ticker for any adjusted close); no shelf (rejected: a filled day would park the yardstick again); chosen: the database's held bars stand under the archive's only for days the archive lacks. REFLECTS.txt stays at data/grid/store; the clear-out of departed tickers is dropped (a database never deletes a bar).

### 2026-11-22 — hover prints SEND:, not ALARM (DATA, #1769, #1782)
Three documents and the runner request name `SEND:`; nothing reads `ALARM`. Printing both words rejected (two homes for one line). The command prints through `announce`.

### 2026-11-22 — pound noon rates fetched keyless (DATA, #1774, #1790)
FRED's public fredgraph.csv works without a key; the session-env key option adds moving parts for no gain, so no credential is read. The gap line lives in lab/universe.py because lab/universe_history.py is outside the claim.

### 2026-11-22 — scribe folds only the missing three (DATA, #1775)
Folded #1736, #1750, #1752 rather than redo closed #1761's conflicting diff.

### 2026-11-23 — stop the head-start change at the product step (DATA, #1798)
Options: rewrite about 400 lines of test_store*, scenes, keeper, batch and sweep tests onto judge in this PR, or land the product step first. Took the second (ten-minute card, unit-test line guard).

### 2026-11-23 — full universe waits on the grid's first pass (DATA, #1814)
Options: (a) add thousands of Russell tickers from memory, (b) wait for the grid's first pass. Took (b): his 13 November ruling puts the full list after the first pass, and a list from memory would be wrong names parked one by one. Waits: 2026-11-29.

### 2026-11-23 — hover's hole check covers golden lines only (DATA, #1809)
Options: all 1,000+ lines every five minutes (reads every daily file each time), or golden lines only. Took golden: it is what decides green.

### 2026-11-23 — the record check reuses store.AGREE (DATA, #1826)
One home per number: the 2% tolerance is not repeated in quality.py.

### 2026-11-23 — guarded test files left, rest of the store door landed (DATA, #1827)
Options for tests/scenes/test_scenes.py, test_lab_batch.py, test_lab_sweep.py, which the lane guard refuses DATA: (a) loosen the guard (his alone, no); (b) edit anyway (red on GitHub); (c) leave prepare/read and land the rest. Took (c). Request to RUNNER OPS: lend ownership for one PR or have a MONEY/GRID card edit them.

### 2026-11-23 — both databases count toward green (DATA, #1832)
Options: live database only, as before; both. Took both: his 22 Nov terms say both databases x every span, and a stale history store must not read green. HOVER will read red on the history database's stale spans until gap filling for 15m-1wk exists; that is true.

### 2026-11-23 — the daily record check is its own command (DATA, #1834)
Options: fold it into the monitor (rejected: the broker would be dialled twice a round) or keep `python -m desk.quality record` in quality.py. Took the second; the runner schedules it daily after the close.

### 2026-11-23 — unmeasured lists state it, never raise (DATA, #1839)
Options: keep raising for FTSE350 and ETFS (a verdict would crash), omit the line, or state "past members not recorded, bias unmeasured". Took stating it: BT-09 wants the bias on every verdict, and a missing measurement is said loudly, never hidden.

### 2026-11-23 — members waits for a fetcher card, free route only (DATA, #1841, #1858)
Options: wait, or build the FTSE fetcher outside the claim. Took waiting (the claim forbids the second); the fetcher is requested as R-DATA-72. His 22 Nov ruling: free data only, so funds and 2010-2014 stay unmeasured. data-deep-history stays held to 24 November.

### 2026-11-23 — HOVER's worst cell is the first golden fault (DATA, #1860)
Options: worst by age (rejected: needs a span-aware age scale), or first golden fault, else the first fault. Took the second, so the red alarm names the cell that made it red.

### 2026-11-23 — one hourly table for both databases (DATA, #1850)
Options: two commands or one table with database-prefixed rows. Took one table, so the runner posts one message.

### 2026-11-23 — the members feed lands in two steps, pure parsing first (DATA, #1870, #1885, #1899)
Options: wire the nightly refresh now (needs files outside the claim) or land the in-claim steps. Took the steps: parsing and URL building pure with one thin `fetch`, then `fetch_review` over a fixture getter. The wikitext rule "second cell is the ticker" is an assumption recorded in the module docstring; the live shape is unverified until the first real fetch, and a different shape raises.

### 2026-11-23 — the pound's noon rate is written unjudged (DATA, #1902)
Options: judge it through `store.judge` (rejected: one noon price has no high or low for the bar judge) or write it as `lab/universe_history` already does. Took the second; a day the Fed gives none is named, never invented.

### 2026-11-23 — kind is a function of the fault text, the pre-2010 refusal stays, the ramp is 25% (DATA, #1874, #1883, #1886)
HOVER's kind: a function of the fault text (rejected: a new tuple field, which breaks the runner's parse of the line). Pre-2010 five-minute bars: keep the named refusal (rejected: widen hours to older clock rules, no intraday history before 2010 exists, DECISIONS 17 Nov). Polling ramp: a clean round rises 25%, so the ramp is measured, not leapt; the rule landed alone since the wiring needs files outside the claim.

### 2026-11-23 — the Fed's pound is filled by a command; the polled round returns counts; the nightly docstring is fixed (DATA, #1910, #1916, #1922)
Pound: `desk/backfill.py` repeats the FRED URL because desk/ may not import lab/ (options: import from lab, or a second constant; took the constant, lab/universe_history should import it from desk/backfill later). Polled round: `pace` stays in keeper.py and `keeper_live` returns the refusal count (options: a late import of keeper, a cycle; or moving pace); no new module. Nightly target: move the write to market_history.db (rejected: the code already lands there) or fix the docstring (chosen); the test now pins the file.

### 2026-11-23 — no announcement scraper on an unverified shape; a generic User-Agent (DATA, #1948, #1962)
Announcement: options were to scrape the lseg.com HTML, or take the announcement from the page diff alone. The first guesses a shape (the regulatory-news address answers 404, no stable machine-readable source), the second drops the two-source check. Took neither: the box waits (operator) for a stable free announcement source; nightly wiring waits too, as FTSE lists are still owed in `lab.members`.
User-Agent: options were none (Wikipedia answers 403), or a contact email (would publish private details). Took a generic client name with no personal detail.

### 2026-11-23 — the polled round's rate is a one-integer file per interval (DATA, #1963)
Options: a database table, or a file. Took the file, `polled_<minutes>.rate`, written temp-then-replace: simplest, and no schema. No ruling needed from him.

### 2026-11-23 — the VUAG refusal stands; the reader's handling goes to its own request (DATA, #2028)
Options: (a) loosen `store.FROZEN` or exempt VUAG: refused, a frozen archive run (19 sessions at 39.915, no volume) is real bad data and a special case is forbidden; (b) make `keeper._dropped` withdraw only days whose held row is the refused bar: needs the held-with-withdrawn read in desk/bars.py, outside the claim; (c) leave as is and name the reader's handling as a request. Took (c): R-DATA-77.

### 2026-11-23 — the deleted store names are pinned in the store's own test (DATA, #2025)
Options: a guard over all imports in tests/guards (out of the card's claim; the names are gone so an import fails anyway), or one test in tests/unit/test_store.py. Took the test.

### 2026-11-23 — an undefined line is named untradeable, not dropped (DATA, #2031)
Option A name IDTL `untradeable` in keeper-live's words (taken); option B drop IDTL from the lines (no: it is the ISA twin). His 13 Nov "always go with recommended" settles it.

### 2026-11-23 — the history output drops its pound count; the keeper reuses the one roll; the weekly rule stays (DATA, #2063, #2083, #2080)
#2063: the output line dropped "N pound days added" (nothing is added now); chosen over keeping a zero count, which would say nothing.
#2083: the keeper rolls through `history_write.roll` (one owner); a new builder in rollup.py was rejected as a duplicate path. The 1h bar's label is rollup:30m, its schema source, as the store already names it.
#2080: tightening the weekly rule to the last complete week only was rejected: the weekly bar is rolled after the week ends, so one week of grace is needed or Friday evening reads stale.

### 2026-11-23 — #2088 (R-DATA-77) cannot land from a lane: desk/keeper.py needs a failure pattern (DATA)
Found, not fixed: `desk/keeper.py` has three fixes in its last ten changes, so `tests/guards/test_churn.py` stops a fourth until `docs/FAILURE_PATTERNS.md` names the file's mechanism. A lane cannot write that pattern, and a retitle to dodge the guard was refused. Branch lane/data-1123-145659-s2 holds the green fix (only the guards step is red); a session the operator starts records the pattern, then #2088 lands.
Options: retitle #2088 to dodge the guard (rejected, a relabel); close #2088 (rejected, the fix is correct and its only red is the missing pattern). Left open with a comment (#2089).

### 2026-11-23 — #2122 (data-disk-rolloff): a true duplicate is a byte-identical same-named copy (DATA)
"Held in the one store" is read as a byte-identical, same-named copy under the store folder; anything else is listed for his yes, never deleted (his 23 Nov ruling).
Options: a row-check against market.db (heavier, and a file with no byte twin may still be research); the byte check (chosen: the stricter proof of a true duplicate). The row-check stays open for files with no byte twin; the runner job calling `rolloff` is runner ops'.

### 2026-11-24 — roll-up differences are told as FAULT lines in the round (DATA, #2129)
A rolled bar that differs from a held one is a FAULT line in the keeper round's told lines, not an exit 1, as the box says "told". Checked after the roll so a fresh 30m-built hour is compared the same round.

### 2026-11-24 — market.db and bars.db are recorded as already in, no importer (DATA, #2143)
Options: A, build a market.db/bars.db importer; B, record that they are already in. Took B (recommended: every row is in market_history.db bar 156 of 32,124 mark_the_trend Stooq bars the store refused on entry; a copier would duplicate the writer and add code, no bars). His words: "please always go with recommended to avoid waiting for me to attend". Deleting the two files stays his alone.

### 2026-11-26 — a lone newest bar the size of the pound's step is judged as a normal move (DATA, #2167)
Options: (a) keep a lone newest pound-sized step as a lasting fault, (b) judge it as a normal move. Took (b): the next day's bar then confirms or refutes it and the existing step rule parks it; a real dollar bar among pounds is trusted for at most one day.

### 2026-11-26 — the keeper's RULES hashes every store module by glob (DATA, #2170)
Options: an explicit list of the three store modules (two more imports, more lines), or glob `desk/store*.py`. Took the glob: a future store module is covered without an edit.

### 2026-11-26 — a broker-answered daily bar is written in a second IBKR round (DATA, #2172)
Options: a per-day source in the one writer (bars_form is outside the claim, desk at its line ceiling), or a second IBKR round in the keeper. Took the second round, no new path; a bar already held is not rewritten, so the label never flips back.

### 2026-11-26 — pacing is recognised by the word in the broker's refusal (DATA, #2191)
Options: code 162 only, or the word "pacing". Took the word, which covers 162 and 420 wording. The refused ask is not retried: the pull moves on, slowed.

### 2026-11-26 — the golden row joins `table`, no new command (DATA, #2144)
One table, no new code path: `desk.quality table` carries one golden row per database.

### 2026-11-27 — the keeper's copy to history is silent in `keep` (DATA, #2208)
Options: add a report line, or stay silent. Took silent: the output the runner and tests read stays unchanged. The `--live` one-minute round does not copy by itself; the next five-minute round does.

### 2026-11-27 — the quality job names only held-but-behind spans (DATA, #2201)
Never-held spans are gaps, counted already; only a held span that is behind is a fault and is named. Cheapest option, no new command.

### 2026-11-27 — the old-store check names a missing bar without judging why (DATA, #2205)
Options: judge vouching again to tell never-vouched from lost (rejected: the check must not repeat the adoption); name every absent bar as missing (chosen). Checksums use 6-decimal prices.

### 2026-11-27 — daily rows reuse the five-minute Tally (DATA, #2274)
Options: a second type for days, or the same Tally with days shown as midnight UTC. Took the Tally, to stay small. A line absent from an old store is skipped; one absent from the one store counts all its days missing.

### 2026-11-27 — `quality.escalate` kept, not deleted (DATA, #2258)
A small tested step of data-monitor restored from an unfinished branch rather than deleted; it has no caller yet.

### 2026-11-27 — the unconfirmed-step pin row is named `_unconfirmed:1` (DATA, #2263)
The rule pin test names rules by function, so the row follows the function that holds the rule.

### 2026-11-27 — four boxes' waits on requests are written as a date (DATA, scribe)
The runner asked for `waits: R-DATA-64..66`, `-68`, `-73`, `-78..80` on data-isa-twins, data-survivorship, data-second-source and data-dividends. `tests/guards/test_requirements.py::test_every_id_the_plan_names_is_known` refuses two-digit R-DATA ids in a box (red on the first try). Options: write the ids (guard red; loosening it is his alone); drop the waits; write a date. Took the date 2026-12-04, the requests stay named in STATUS; the next scribe moves each wait to its request when the guard allows.

### 2026-11-27 — the waits stay a date, again (DATA, scribe)
The runner again asked for `waits: R-DATA-64..66`, `-68`, `-73`, `-78..80`; `test_every_id_the_plan_names_is_known` is red on them (two-digit ids), driven this run. Same options and choice as the entry above: the date 2026-12-04 stays, the requests stay named in STATUS.

### 2026-11-27 — a pound-sized newest bar parks its line until a later bar (DATA, #2301)
Options: A, park until a later bar removes the fault (chosen, per the request); B, park until the broker's bar for that day confirms it (left for a later step). The bar is still kept.

### 2026-11-27 — monthly bars start on the month's first day 00:00 UTC (DATA, #2304)
Options: start on the last session of the month, or on the first day as weekly starts on Monday (chosen). The store names a bar by its start, so a start on the last session was rejected. A month is written only when every session was held.

### 2026-11-27 — a daily bar served off IBKR's is a fault in every hover (DATA, O12)
His standing rule, IBKR first for every bar, had no check that read the store: 538 days sat relabelled `archive` for hours, seen only by a hand query. Options: A, a check inside the keeper's re-clean only (misses any other writer, as the old job copy was); B, the hover's daily cell reads the store itself: a day whose served bar is not IBKR's while `correction` holds IBKR's value replaced is a FAULT, kind `source` (chosen: every hour, whoever wrote it, 0.1 s on the real store). Driven red on the real store read-only, 27 Nov: 21 of 22 lines, 538 days (SPY 177, QQQ 157, AAPL 141).

### 2026-11-27 — old-file roll-off reads CSV `symbol,day,open,high,low,close,volume` (DATA, #2297)
Options: parquet of the old stooq store (needs a ticker-name map the store lacks); this CSV (chosen, the simple form). Other formats are kept and named, never called safe; nothing beyond byte twins is deleted.

### 2026-11-27 — a hole the whole venue's feed shows is red in the hover, so the greenkeeper asks for it (DATA, O12)
On 27 Nov every LSE line's bars stop at 15:45 (the old keeper's outage): 5m 15:50-16:25, 4h 12:00 and 16:00, 1m outside 11:54-15:46, and every US line's 1m at 17:59 before the early close. The hover called each cell fresh (its newest bar was of the last session), and no door asks again for a span already held, so the holes would never fill. Options: A, `history_write.plan` asks again a span held with holes (its done-set is per line and timeframe, it knows no session, and it is not the hourly door); B, fill the day by hand (A2: refused); C, the hover's intraday cell names the moments of the last ended session at which no line of the venue holds a bar, kind `hole`, so the greenkeeper, which works the hover's red cells, asks IBKR for that page (chosen: one judge, one door, IBKR first). A moment one line alone lacks is its own quiet spell, never a hole (2MU trades from 09:10), and one line holding the span alone cannot tell the two apart. Read on the real store, 27 Nov 20:2x: 166 cells red (51% fresh) until the greenkeeper's next run fills them: the hover was 98% only because it could not see them.

### 2026-11-27 — every withdraw rule of the keeper and the writer has a row (DATA, O12, pattern 13)
`desk/keeper.py` (#2389, #2394) and `desk/bars.py` (#2394, #2404) were each fixed twice in a day, each time for one live fault. Options: A, more rows by hand (the table had no way to say a rule was missing); B, a guard like `test_store_rules.py`: every function of keeper.py, bars.py and bars_form.py that is or uses a mark rule (WITHDRAW, RESTORE, UNDER, `_barred`, `_dropped`, `_upheld`) is named by a row's `SITES`, else red (chosen). Driven red 27 Nov: a planted keeper function reading `bars.UNDER` failed the guard; `_upheld` emptied failed three rows; `_dropped` emptied failed two tests. Next change to keeper.py or bars.py lands only with this guard green (the builders lead's ruling).

### 2026-11-27 — Shiller's table lives in lab/, not desk/ (DATA, #2308)
desk/ is at its 100-file ceiling, a guard, not loosened. The free CSV route (datahub s-and-p-500) was preferred over a library, as requested.

### 2026-11-27 — the hourly old-store check reuses headstart_hours' reader (DATA, #2317)
One owner for reading old hours rather than a second reader. Deleting the originals still waits on his yes, asked once the real run is clean (hard line).

### 2026-11-27 — a withdrawn day stays withdrawn only while the judge drops its held bar (DATA, O12)
2,975 daily bars of 14 lines (SPY 174, QQQ 154, IITU 326, VUAG 376 among them) sit withdrawn: IBKR's own bars, marked untrue by an earlier judgement and never judged again, because only a source giving the day afresh lifted a mark and no source gives 2022 again. Options: A, lift every mark by hand once (a one-line-at-a-time fix, pattern 13: refused); B, lift a mark only when a fresh source gives the day again (the rule until now: the marks never heal); C, each daily refresh judges the line's whole held history, its withdrawn days among it, with the one judge, and a day stays withdrawn only while that judgement drops its held bar, its bar and source otherwise kept as held (chosen: one judgement, nothing deleted or relabelled, and a corrected store rule heals the history it once marked). Pinned by `test_the_withdraw_rule_table`, one synthetic row per rule. Measured read-only on the store, 27 Nov: today's rules would restore 222 of the 2,975; the rest are held out by the pound rule (`same_as_pound` with the pound near $1.07 in late 2022 calls an ordinary day's move a change of currency), a store rule fixed in its own change.

### 2026-11-27 — a write the store refuses lifts no withdrawn mark (DATA, O12)
690 correction rows (538 days; AAPL, SPY, QQQ, MSTR, 3 on most others) show IBKR's daily bars rewritten as `archive`, prices alike, the archive's volume: the old job copy (5a2d74f0, without #2361) re-cleaned a held IBKR bar under a withdrawn mark as fresh, every such row before 19:02, none since. Main's writer refuses the archive over any IBKR day, marked or not, now pinned by a withdraw-table row. The same reading found a second fault: the refused day's mark was lifted anyway, so an IBKR bar the judge drops (a zero close) was served again. Options: A, let the archive take a withdrawn IBKR day (breaks IBKR first, refused); B, lift the mark for every day given (the rule until now); C, only a bar that lands, or the judge's own restore, lifts a mark (chosen: one judgement, IBKR first, nothing deleted). Pinned by `test_the_withdraw_rule_table`'s two new rows, both driven red with the archive filter removed.

### 2026-11-28 — the polled round's five extra names are watch-only US lines (DATA, #2307)

Decided: `lines.WATCHED` (MSFT, AMZN, GOOGL, META, AVGO, ISINs checked) beside LINES, `POLLED_LINES` = 27. Options: more LSE lines; add to LINES (rejected: makes them tradeable and ranked). No ticker list lives in the keeper. Evidence: test_keeper_pace.py red on main, green now.

### 2026-11-28 — a polled round is its own gateway client (DATA, #2321)

Decided: client ids 227, 228, 229 for the 5, 15 and 60 minute rounds. Option: reuse 226 (refused: two conversations on one id are refused by the gateway). Evidence: test_keeper_pace.py red without the keeper change.

### 2026-11-28 — the archive yields to a held IBKR day at the writer (DATA, #2361)

Decided: the one writer leaves a held IBKR daily bar when the ARCHIVE writes that day and writes no correction row. Options: a rank per line or day (rejected by the request); a rank for every source (wider than asked). BACKFILL already fills only where none is held. The 682 existing correction rows stay: repairing them is a separate job.

### 2026-11-28 — a roll-up bar follows its restated days (DATA, #2453)

Decided: the writer upserts a held bar of its OWN roll-up source when values differ; identical values write nothing; a pulled bar stays. Options: delete and re-roll in the keeper (rejected: two paths). Reason: derived data follows its source (B3).

### 2026-11-28 — an empty comparison does not prove an old store deletable (DATA, #2408)

Decided: `lab.headstart check` names a store 'deletable on his yes' only if every comparison matched with nothing missing, something was compared, and the restore drill read back clean; otherwise 'KEEP: not proven'. Options: count empty as proven (rejected: nothing compared proves nothing; fail loudly). Nothing is deleted; the yes is his.

### 2026-11-28 — the list of rollable files is one JSON in the data home (DATA, #2409)

Decided: `desk.quality rolloff-rows` writes rolloff_rows.json atomically so the runner reads one stable file. Option: stdout only (rejected).

### 2026-11-28 — the archive adapter lives in desk/archive.py; 1h waits (DATA, #2438, #2439, #2461)

Decided: `archive.five_pull` answers 5m, 15m, 30m and London 1h cells; the adapter sits in archive.py because the one-price-door guard lets only the writers read outside the databases. A US 1h cell is refused with its reason: the archive's US hour starts at :30, the store's mark is the UTC hour. Options: (a) re-anchor US 1h to the UTC hour (misdates bars, touches desk/spans.py outside the claim); (b) refuse loudly (chosen); (c) fill US 1h from the broker only (next); or roll 1h up from 5m (recommended for 4h and 1wk).

### 2026-11-28 — data in tiers: no placeholder for Tier B (DATA, #2267)

Decided: Tier B (vendor not bought, after the A-GATE) raises NotImplementedError; overflow goes to London's 15-minute broker feed or Tier C. Option: a placeholder feed (refused by A5, a fake). Allowance priority: held, signalled, watched. The module line is in manifest/data.toml.


### 2026-11-28 — market weather starts with realised volatility (DATA, #2470)

Decided: volatility first (strongest published evidence), as the box says; window 20 days (a trading month), the same std as `risk.volatility` (one home); storage a jsonl per line in a folder the caller names. Option: a database table (heavier, needs the writer), rejected for a recorded-only layer.

### 2026-11-28 — keeper split named by what it owns (DATA, #2462)

Decided: the split module is `keeper_round` (the round's judging), not parent plus suffix (`keeper_parts` fails the fragment-name guard, pattern 6); `_kept_in` and `pound_closes` are re-exported from `desk.keeper` rather than editing other lanes' files. Option: edit those callers (rejected, outside the claim).

### 2026-11-28 — the earnings cross-check tells, never fails (DATA, #2528)

Decided: when the two vendors share no earnings date the collector tells it on stderr and the exit code stays; it compares only the dates this run's vendors gave. Options: exit non-zero on any extra date (rejected: vendors legitimately list different dates in a window); window the stored rows (rejected: a date one vendor later moved is hidden by old rows; chose this run's answers, at the source).

### 2026-11-29 — the monitor's broker pull asks no 1h, 4h or 1wk bars (DATA, #2552)

Decided: `history.recent` pulls only finished 1m, 5m, 15m and 30m bars; 1h, 4h, 1wk and daily are rolled locally, following the 16 Nov ruling. Options: ask the broker for them (refused by the writer's marks); roll them up (chosen).

### 2026-11-29 — the first red names its model in plain code (DATA, #2575)

Decided: `kind()` already names a red's kind deterministically, so the first red message ends "(wakes opus: <kind>)" for a kind never seen and "(wakes sonnet: <kind>)" for one seen; no Haiku call. Options: a Haiku call to name the kind (spends tokens; his terms say plain code until red); the plain function (chosen).

### 2026-11-29 — the monitor fills stale cells only (DATA, #2585)

Decided: `fill_cells` pulls for a cell of kind gap or stale, never for a hole or a source fault. Options: fill every red cell (rejected: a pull cannot mend a day that moved off IBKR). #2578 chose a test-only step for a missing golden day because the rest needs the runner or a ruling outside the claim.

### 2026-11-29 — a short polled round keeps the rate (DATA, #2553)

Decided: `keeper.polled` keeps the rate unless the round asked it whole (a pacing refusal still halves). Options: also lower it to what was asked (rejected: a shut venue is no evidence of a lower capacity). Standing ruling "always go with recommended".

### 2026-11-29 — IAD and JMGI retired, IHG corrected (DATA, #2605)

Decided: IHG is London's pound line (ISIN GB00BHJYC057, published by the exchange and brokers' pages), where it was filed as dollars. IAD and JMGI are real London trusts but the broker names neither and no broker name or ISIN is on record, so `lab/universe.py` RETIRES them with the reason. Options: (a) keep and wait for the broker's name; (b) retire with reason (chosen: the box's own wording, standing ruling "always go with recommended"). They can return if the broker's name is recorded. Open: IHG resolving at the broker is seen at the next greenkeeper pass.

### 2026-11-29 — Shiller's .xls converted once outside the repository (DATA, data-shiller-line)
Options: a spreadsheet library in requirements.txt (rejected: one file, once); a one-off conversion (chosen). `raw/shiller_20261129/` keeps `ie_data.xls` (sha256 0df9392b…db68), `ie_data.csv` (b9e97220…ac1b) and the script (`xls_to_csv.py.txt`, system Python, xlrd 2.0.2, `-I`). July-September 2023 have a price and no dividend and are left out: a total return needs both.

### 2026-11-29 — Shiller's line held as one daily-span bar a month (DATA, #2631)
Options: a calendar-month span in desk/spans.py (rejected: spans are fixed-length, a store-wide change with many readers); one bar a month in the daily span on the 1st, source `Source.SHILLER` (chosen: smallest, reads through the one door, no new code path). His "always go with recommended". Remains: RUNGS reads `bars.daily(SPXTR)` in rungs-epon-first.

### 2026-12-03 — a roll-up clash is said once, in a file of lines (DATA, #2783)

Options: (a) a window by bar age, which re-says the clash until it ages out and misses long spans; (b) a database table, outside the claim; (c) a file of clash lines, `clashes_said.txt` beside the live database. Chose (c): each clash is recorded as text equal to the fault line and reported once; later rounds stay quiet. The held IBKR bar stays and no tolerance changed (pattern 13). A first blind review blocked on an unbounded list; the list is pruned to the roll-up's reach (6684667c) and the re-review approved. Remains: the quality audit still judges every clash nightly.

### 2026-12-03 — the keeper's roll writes only the difference (DATA, #2915)

Options: a longer timeout, retries or batching (batching alone still starved a waiting writer: 0.47 s of a 0.58 s roll in a test); or write only the bars the long database lacks or holds differently, read without a write lock (chosen: fixes the source, B3; timeouts and sleeps are ruled out by A2). A restated bar is still written.

### 2026-12-03 — a closing-price split is one stable finding (DATA, #2917)

Options: (A) a new stable wording the keeper already dedups, "closing price split, the broker's bar stands" (chosen); (B) drop it silently (hides a finding); (C) a tolerance (banned). Rule is general, off the venue's session close; a split in open, high or low still reads "rolled and held differ".

### 2026-12-03 — studied lines' ISA status left unknown, never guessed (DATA, #2920)

Options: guess from issuer type, or leave ISA/retail None until cited from an issuer page or contract details (chosen: the card says never guessed). 3ANT has no ISIN in the repo and none may be guessed; it waits for a contract-details read on paper port 4002.

### 2026-12-03 — local Stooq is read in lab/, plain bars handed to desk/ (DATA, #2852)

Options: pyarrow in desk/ (loosens the desk/ import guard; his words not on record, so no) or `lab/headstart_days.local` reading the parquet and handing plain bars to `desk/daily_local.py` (chosen). Open at wiring: a damaged parquet raises ValueError and would stop the fill; UK pence scaling is not applied in `local()`.

### 2026-12-04 — a database is locked at its first use, a roll a batch at a time (DATA, #2934, #2950, #2959)

Cause: `bars.writing` took BEGIN IMMEDIATE on both databases at entry, and a greenkeeper roll held the short database's lock for a whole history, so keeper rounds timed out ('database is locked'). Options: (A) lock each database at its first use, and have `roll` commit every BATCH = 2000 bars of one frame (chosen: fixed at the one writer, no timeout, retry or sleep); (B) a longer WAIT or a retry (refused by canon A2); (C) roll only `recent(now)` (loses old pulled history's roll-ups). #2959 only renamed the existing test to the box's check, since unit tests are capped at the product's lines. Open: a keeper round and a greenkeeper write on the same database still queue; the whole-history read cost.

### 2026-12-04 — 3ANT from the broker's words; ISA only where the issuer says so (DATA, #2941, #2958)

3ANT's facts come from the paper broker's contract details (read 3 Dec: "LS 3X L ANTHROPIC ETP", XS3556798455, LSE, GBP, 3x); underlying recorded as "ANTHROPIC" (the broker names no index); the alternative was to wait for an issuer page. ISA is marked only where the issuer's own page says so (the seven Leverage Shares ETPs); AJ Bell and HL pages were declined as not the issuer. Retail stays unknown for all (the Leverage Shares EU page says professionals only); the four iShares funds' pages say nothing of an ISA, so unknown, named.

### 2026-12-04 — the bills table names its source per month (DATA, #3037)

The rate table is `Date,Rate,Source`, so the proxy before 1929 and bills after name themselves per month. Options: a separate proxy table (two homes, rejected); reuse `Source.FED_NOON` or `SHILLER` for the store (a false label, rejected; his "always go with recommended"). Remains: a new `Source` member in desk/bars_schema.py, outside this claim.

### 2026-12-04 — a silent gateway is one day's refusal, not the job's death (DATA, #3053)

The broker's ask for one line's day (`desk/backfill.py` `_broker`) now turns a `TimeoutError` into that day's refusal naming the line, the day and the wait, so `fill` asks the next source. Options: (A) answer the silence as a refusal and move on (chosen; failure pattern 20, one line never stops the job); (B) retry or wait longer (banned: hides timing); (C) let it stop the job (what happened on 3 Dec). Scope, by the coordinator's order ("always go with recommended"): backfill.py and its test only; the pattern-15 twin line (pence, then silence) in docs/FAILURE_PATTERNS.md is the coordinator's, and is on main.

### 2026-12-04 — bills and index lines (#3055, #3059, #3069)

**Bills (#3055).** The store keeps one source per line, so each month's source text is validated non-empty at parsing and the bars carry `Source.BILLS`. Options: one Source per proxy era (rejected: more enum for no reader). Fetching the free table is not in the box.
**Bills command (#3059).** One dispatch table serves `shiller` and `bills` rather than a second main (one path per job).
**Index (#3069).** Before 1993 desk/venues.py has no calendar. Options: extend the venue calendar (outside the claim) or use the holiday rule in the loader; took the rule, recommended and in the claim. Source ARCHIVE rather than a new member (a member needs desk/bars_schema.py, outside the claim). Only empty days are written, so a day IBKR holds is never restated. The broker-silence note in the brief belongs to runner ops and the coordinator, left alone.

### 2026-12-04 — a line states its signed factor (DATA, #3090)

### 2026-12-04 — daily bars for every polled line (DATA, #3115)

`keeper.keep` takes `every`; main passes POLLED_LINES, so daily bars refresh for traded, watched and studied lines. Options: widen only the daily loop (chosen: least change; the polled rounds already cover five-minute bars); widen the five-minute round too (rejected: more broker load for no reader). The data-quality-broker-silence item is runner ops' and the coordinator's, not acted on. Remains: the 90 streams and the port-4002 ramp; `stale()` still judges TRADED only.

### 2026-12-04 — index trend and breadth: a 50-day window (DATA, #3126)

`desk/weather.py` records the index trend (close above the mean of its last 50 closes) and the breadth (share of lines above their own 50-day mean) daily. Options: window 50 or 200 (chosen 50: a reading sooner, one constant the REG-07 pass can tune). Breadth counts only lines with a reading that day; a day's reading never reads a later bar; a second call adds nothing. Remains: VIX term structure, credit spreads, yield curve, news, the keeper's daily call; the broker-silence fix in desk/backfill.py is outside this claim.

### 2026-12-04 — the roll's join order, kinds as sets, the Russell source (DATA, #3146, #3155, #3158)

Roll hang (#3146, #3156): SQLite scanned all 12.5 million hot bars for every roll. Options: a longer timeout (no, hides it), a second-writer fix (not the cause: the long database's write is already bounded by WAIT), fix the join order with `CROSS JOIN` in `keeper_live.NEW` (chosen: 14 s on the same data). Pinned by a test reading the query plan.

Stamp duty kinds (#3155): the 24 London lines are kept as two sets (fund, exchange-traded note) beside STAMP_DUTY, not a new `Line` field, which would touch every constructor. Chosen by the standing rule "always go with recommended".

Russell lists (#3158): source iShares IWB/IWM holdings CSV (options: Russell's own constituent file, needs a login; Wikipedia, partial). Taken as the free, complete, dated one. Class shares 'BF B' become BF-B.


### 2026-12-05 — a holiday is skipped, never named (DATA, #3232)

`backfill.fill` skips a day the one calendar (`venues.sessions`) names shut. Options: skip silently (chosen: the calendar is the one source of holidays), or name it NOT FILLED (rejected: the audit would list holidays as unnamed gaps). The claim gap of data-quality-broker-silence (FAILURE_PATTERNS.md) is the coordinator's to write.

### 2026-12-05 — a US hour is rolled, never pulled (DATA, #3223)

`fill_cells` never asks a pull for a US 1h cell; the monitor's roll (5m to 30m to 1h) fills it, and London hours stay pulled. Options: pull from the archive, or roll. Chosen: roll, because the archive's hour starts at :30 while the store marks the UTC hour, so a pulled hour would sit on the wrong anchor. His 13 Nov words "please always go with recommended". Recorded in docs/DECISIONS.md with its Check: a stale US 1h cell, the archive planted to answer, is filled from five-minute bars and the archive is never asked.

### 2026-12-05 — the floor round's check needed no change; the broker-silence ruling is not ours (DATA, #3283)

The check that a polled round at its floor asks every line of `POLLED_LINES` (38), his ten included, passes on main's code. Options: change the keeper (rejected: nothing failed), or pin it only (chosen). The runner-ops ruling for data-quality-broker-silence (pattern-15 twin, `desk/backfill.py` and `test_backfill.py`) lies outside this card's claim, so it was not acted on.

### 2026-12-05 — the held-back broker-silence item is the coordinator's (DATA, #3284)

The runner's data-quality-broker-silence item needs FAILURE_PATTERNS.md, outside every lane's claim, so DATA left it to the coordinator per the order (option: widen the claim, refused: a claim never moves). #3284 only renamed the weather test to the plan's check.

### 2026-12-05 — the hover asks the Gateway itself (DATA, #3362)

The keeper keeps no record of a failed round. Options: (A) the hover asks the Gateway directly (chosen, inside the claim); (B) read a keeper file (needs keeper.py, outside the claim). A restarting Gateway also reads UNKNOWN: the broker is unreachable then too. "Since when" is kept in the alarm's state file (key silent). Check: `test_an_unreachable_broker_makes_the_hover_unknown_never_fresh`.

### 2026-12-09 — the lifecycle watch is a pure alert function (DATA, data-lifecycle)

`desk/lifecycle.py`: a Notice (symbol, kind, day, source) on a held or researched line is one alert; others raise nothing. Options: (A) pure function over notices handed in (chosen: a vendor feed of notices is a boundary and a later box); (B) fetch issuer notices now (no free source named, refused). His standing "always go with recommended". data-quality-broker-silence stays held: it needs FAILURE_PATTERNS.md, outside the claim; the coordinator writes the pattern-15 twin line first.

### 2026-12-10 — a studied line's stale daily bars are one done line, never a miss (DATA, data-keeper-studied-stale-named)

Red record: 93 of 101 keeper runs failed on `MISSED: stale: AI3` alone (pattern 20, one line never stops the step). Options: (A) a traded line's stale bars stay a MISSED and a studied or watched line's become the done line `stale, not traded: <line>: daily bars end ...`, exit 0 (chosen: money lines keep their alarm, the hover still judges the cells); (B) drop the check for studied lines (refused: the gap would go unnamed). DECISIONS.md is outside the claim, so the options live here. His standing "always go with recommended". Check: `test_a_studied_lines_stale_daily_bars_are_named_and_never_fail_the_keeper`; a traded line's staleness stays pinned by `test_a_trading_day_is_kept...`'s three stale misses.

**London round side by side (11 Dec).** `keeper_live.together` asks the five-minute round's lines 7 at a time, each on its own client id (`live.ROUND_CLIENTS`: 226 and 234-239), so 13 slow lines cost two waits, not 13. Options: 13 ids (rejected: not "a few"), one id with many questions (rejected: each ask dials its own connection). The gate reads "within twice the wait" as two waves, asserted under three waits. His standing "always go with recommended". The claim gap of data-quality-broker-silence (FAILURE_PATTERNS.md) stays the coordinator's.

## 11 Dec: a silent line asks IBKR's history bar once (data-live-silent-line-named, first step)
Decided on his standing ruling ("always go with recommended"). Options: (a) a new bar Source for history bars (touches quality, the writer's restating rules, many files); (b) a typed `live.History` answer and a named `live.Gap` for a down farm (2103/2105, farm named), no bar written. Took (b): `live.ibkr` asks `history` once for a silent line. Not yet done: keeping the history mark in the store (needs a Source) and the PAPER lane's door passing 2105 news on (it passes FEED news over), so the box stays open.

## 12 Dec: a store read ends by the wall clock (data-stalled-read-ends-on-the-clock)
Decided on his standing ruling ("always go with recommended"). Options: (a) keep SQLite's progress handler and lower its step count (still never looked at by a read that takes no step); (b) run the read on a daemon thread, the caller waits `READ_SECONDS` by the wall clock, then interrupts the connection and raises `StoreWait` naming file and line. Took (b) (`bars_parts.within`); the progress handler is deleted. Not proved: what EPON's readers waited on at 23:20 (11 Dec): this bounds every caller whatever it was. Also ruled: the claim gap of data-quality-broker-silence (FAILURE_PATTERNS.md) stays the coordinator's; the box is reopened on `desk/backfill.py` and its test once the pattern-15 twin line is on main. Check: `test_a_read_blocked_before_its_first_step_ends_within_its_limit_and_names_its_line`.

## 12 Dec: the keeper's miss names both sources (data-daily-miss-names-both-sources; data-quality-broker-silence ruling)
Decided on his standing ruling ("always go with recommended"). Options: (a) keep blaming the archive alone; (b) name each refused line once with the archive's reason and IBKR's own words ("not asked this call" beyond ROOM) in the miss. Took (b): pattern 10, no retry, no new source. Also for data-quality-broker-silence (held, waits on operator): its claim gap names docs/FAILURE_PATTERNS.md, which no lane may change, so the coordinator writes the pattern-15 twin line naming desk/backfill.py and the box is reopened with desk/backfill.py and tests/unit/test_backfill.py as its files; this lane does not build it here.

**12 Dec, data-deep-minute-bars:** Decided on his standing ruling ("always go with recommended"). `python -m desk.history_write deep <5m|1m> <first year> [pages]` walks each of `DEEP_LINES` back from the oldest broker bar the store holds, a page (30 days of five-minute, 7 of one-minute) on a conversation of its own ended at `ANSWER_SECONDS`, each page rolled over its own days from the Monday before. Options: one conversation for the whole walk (rejected: `ask` checks its 45 s only after a read), a page-count store file (rejected: the store's oldest bar is the place). An unheard or refused page ends that line, named; a desk round ends the run. data-quality-broker-silence stays the coordinator's (FAILURE_PATTERNS.md outside the claim). Found, not fixed: `held` asks `bars.sources` with "5m", a KeyError its LookupError catch reads as "nothing held". Check: `test_a_deep_pull_stopped_part_way_goes_on_where_it_stopped_and_asks_no_page_twice`. 12 Dec, data-archive-refusal-asked-capped: Decided on his standing ruling ("always go with recommended"). Options: (a) keep asking an archive-refused line on every call (32 asks a day for 14 lines); (b) ask it on the same `TRIES` calls as a parked line, then leave it until tomorrow's first call. Took (b) in `keeper_round._due`; a line the broker alone never answered is still asked on every call. Also for data-quality-broker-silence: the pattern-15 twin line naming `desk/backfill.py` is on main and `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it` already passes there, so nothing was left to build. Check: `test_a_line_the_archive_refused_on_every_call_is_asked_no_more_after_its_tries_that_date`. 13 Dec, data-headstart-lock-one-line-at-a-time: Decided on his standing ruling ("always go with recommended"). Options: (a) one round for the whole old-store import (a keeper round refused "held by: job headstart" for all of it); (b) one round a line in `headstart.adopt`. Took (b). Cost, said: a crash between two lines leaves the earlier lines in and `held` (any line holds the source) skips the store on the re-run: found, not fixed. Check: `test_a_keeper_round_begins_between_two_lines_of_an_old_stores_import`.

## 13 Dec: a cell every pull answered empty rests the day (data-cell-answered-empty-not-asked-again)
`fill_cells` keeps a (line, span) cell all its pulls answered empty in `<db>.cells.jsonl` (backfill.keep_cell_empty) and skips it until tomorrow. Options: keep it in memory (rejected: each pass is a new process), or beside the database as the daily holes are (chosen); a refusal is no answer and is asked again. His standing "always go with recommended". data-quality-broker-silence stays held: it needs FAILURE_PATTERNS.md, outside every lane claim; the coordinator writes the pattern-15 twin line first.

**13 Dec, data-hover-venue-outage-bars-pulled:** `quality._wants` now asks the pulls for a cell the hover reads as "bars missing in its venue's feed" (it read as a hole, so no pull was ever asked and SPY's nine bars of 11 Dec kept the hover RED). Options: widen `kind` so the outage is a gap (rejected: its escalation kind "hole" is pinned); widen `_wants` only (chosen: least change). The data-quality-broker-silence item (FAILURE_PATTERNS.md, outside every lane's claim) stays the coordinator's pattern-15 line to write; on his standing "always go with recommended" it was not acted on here, since the one edit it needs is a file no lane may change.
**13 Dec, data-one-live-question:** `live.ibkr` and `live.minutes` are now two sizes (`BY_FIVES`, `BY_MINUTES`) of one asker (`_asker`, `_answered`): a down farm is a `Gap` and a spent wait "timed out after N seconds" in both rounds. Options: keep two copies (rejected, pattern 8). His standing ruling "always go with recommended" also takes the held data-quality-broker-silence box: the coordinator writes the pattern-15 twin line (docs/FAILURE_PATTERNS.md is no lane's), the box then claims desk/backfill.py and tests/unit/test_backfill.py. Check: `test_a_line_the_broker_fails_is_told_alike_by_the_five_minute_and_the_one_minute_question`.
## 13 Dec: held days in another unit are set aside and asked again (data-judge-held-days-one-unit)
`backfill.reset` puts each line's held days through `store.judge`; a day it calls a wrong unit is withdrawn (row kept, marked unread), then it and every day still set aside is asked of the sources in order and lands through the restating write, which lifts the mark and keeps the raw row in `correction`. A long stretch (a lasting fault) is named, never set aside. `python -m desk.backfill UNITS` runs it over the polled lines. Options: delete the raw rows (rejected: his hard line), reuse `fill`'s plain write (rejected: it never lifts the mark). Same change, his standing "always go with recommended" for data-quality-broker-silence: the coordinator writes the pattern-15 twin line (FAILURE_PATTERNS.md is no lane's); the box then claims desk/backfill.py and tests/unit/test_backfill.py; not acted on here.
13 Dec, data-judge-broad-funds-held (his 'always go with recommended'): ten kinds, each a US fund and a London twin in `lab/universe_parts.BROAD`, all on the list; the six London tickers and currencies are from the funds' names, not the broker's: `python -m lab.universe broad` refuses an unheld one by name and says first day, holes and pound agreement (under 0.95 it does not stand).
**13 Dec, data-silent-studied-line-said-apart:** options leave red, unpoll, name apart; took naming apart (his 'keep both green', 'go with recommended'): a studied-only line with every cell bad and daily 3 venue sessions old leaves the light, named in the hover, nothing deleted; 'every source answered' is read as that age; AI3 listing asked live next pass.

## 13 Dec: the store fill asks the archive for what the broker cannot give (data-store-fill-asks-yahoo-next)
Decided on his words, 13 Dec: "use ibkr and yf.download to access and store all this data", and his standing ruling ("always go with recommended"). Options: (a) the archive asked beside the broker (rejected: the broker is always first); (b) the archive asked once per line and span in a batch, only after the broker refused or answered empty (chosen; a silent broker is asked again, not passed on). Its bars are written as `archive, backfilled` (never over a held moment), vouched by the day's held daily bar, in the line's own venue's currency; a refusal or a reach short of the want is kept as `<venue>/<symbol>/<span>/archive` with why and date. The reach of each span is `archive.SHORT_REACH` (15m and 30m 59 days, 1h 729: Yahoo's documented limits, not yet measured live). The claim gap of data-quality-broker-silence (pattern-15 twin line) stays the coordinator's. Check: `test_a_span_the_broker_cannot_give_is_filled_from_the_archive_under_its_own_source_and_never_over_a_held_moment`.

## 14 Dec: the price store's reads have a home (data-price-reads-own-home; data-quality-broker-silence ruling)
Decided on his standing ruling ("always go with recommended"). `desk/bars.py` only writes; every read, the opener and the wall-clock limit (`within`) are in `desk/bars_read.py`, handed back by `bars.py` under the same names. Options: callers import `bars_read` (rejected: outside the claim, and tests patch `bars.*`); a bottom-of-file import in `bars.py` (rejected: a cycle). `bars.opened` stays a three-line wrapper so a patched `bars.WAIT` still reaches the opener. Tests that patched `bars.READ_SECONDS`, `bars.opened` or `bars._read` now patch `bars_read`, same meaning. data-quality-broker-silence is already ticked and its check `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it` is on main with pattern 15 naming `desk/backfill.py`: met, nothing built. Check: `test_the_prices_reads_have_a_home_of_their_own_and_the_writer_only_writes`.

## 14 Dec: old rows with dividends out are replaced by the archive's as-traded ones (data-old-rows-one-kind-of-price)
Decided on his standing ruling ("always go with recommended"). `python -m desk.backfill OLD [N]` takes the first N (20) polled lines still holding days from an old-desk source (the broker's own old rows, `ibkr_store`, excluded), asks the archive once for each whole history, and writes only those days through the one writer under the archive's source: the old value lands in `correction`, the broker's day is barred, a refused line or a day the archive lacks is named and the next line goes on. Options: delete the old rows (rejected: his hard line, nothing deleted); judge each day against its neighbours (rejected: the writer already does). Found, not fixed: only the 60-odd polled lines are reached, the 1,021 lines of the research list need the same call with their own list; a line whose old days the archive lacks is asked again each run. Check: `test_old_rows_with_dividends_out_are_replaced_by_the_archives_as_traded_ones_and_kept_as_corrections`.

## 14 Dec: the research list's old rows, so many a run (data-old-rows-research-list)
Decided on his standing ruling ("always go with recommended"). `python -m lab.headstart_days old [N]` takes the next N (20) research lines still holding old-desk days, none the desk trades, through `backfill.adopt`; each line taken is written to `old_rows_done.txt` beside the store, a refused one too, so the next run goes on past it. Options: ask a refused line again each run (rejected: it ate the run's share and the list never advanced); a refusal retried only on his word (chosen: delete the line from the file to ask again). Check: `test_the_research_lists_old_rows_are_replaced_so_many_a_run_and_the_next_run_goes_on`.

## 14 Dec: the store is hot or it fails (data-store-hot-check)
Decided on his standing ruling ("always go with recommended") and his "mandate that data is always hot". `python -m lab.store_hot` reads the `held` table of both databases, judges each held line and span through `quality.behind` (the one rule `quality.cell` already used for fresh/stale/gap, now split out), prints how many cells are short by span with the first five named, and exits 1 unless none is. Options for 'a line the fill named as having no source': the fill keeps no such record on disk, so (a) read the fill's printed words, (b) add a new record file, (c) the rule `silent_lines` already uses. Took (c): a line short on every held span, its daily stale by UNPRICED_SESSIONS sessions or more, neither traded, watched nor golden, is listed apart with its last day; a venue without a calendar is listed apart too, never skipped. Held back, not done here: the FAILURE_PATTERNS twin line for `desk/backfill.py` (no lane may change that file).

## 14 Dec: a century of month-end returns and cash rates (data-month-end-history-kept)
Decided on his standing ruling ("always go with recommended"). `lab/longrun.keep` reads French's monthly factor table (`Date,Mkt-RF,SMB,HML,RF`) from July 1926: shares return Mkt-RF+RF, cash RF, each kept as a growth index from 100 (a price-like, always-positive close the store accepts; a raw return can be negative) on the month's first day under Source.FRENCH, each month once (`universe_history.fill`); a missing, repeated or late-starting month is refused naming its date. Options: raw returns as closes (refused: negative closes), a desk/ module (outside the claim). The claim gap on `docs/FAILURE_PATTERNS.md` (data-quality-broker-silence) is the coordinator's, not done here.

### 2026-12-14 — the other kinds' month-end history (DATA, data-month-end-kinds-recut)
Decided on his standing ruling ("always go with recommended"). `lab/longrun_kinds.keep` holds shares outside the United States from French's free Developed ex US table (same columns as the US one, from July 1990) through the one writer; long and medium government bonds, gold, commodities and property have no free no-account source of month-end totals (only monthly averages or an account), so they are listed as missing and refused by name, nothing standing in. Options: Shiller's yields (averages, refused), FRED gold (account). The claim gap on `docs/FAILURE_PATTERNS.md` (data-quality-broker-silence) is the coordinator's. Lines freed in `lab/members.py`, `lab/headstart.py`, `lab/shiller.py` docstrings to stay under the lab ceiling.

## 14 Dec: the operator's tickers on the list (data-operator-tickers-14-dec; data-quality-broker-silence ruling)
Decided on his standing ruling ("always go with recommended"). Ten new lines (3LSI, 5SPY, MAG5, 3CON, 3TSL, SPLT, IISU, SMH, LPLA in London; ANT in New York, Anthropic PBC Class A) join `desk/lines.py` as `NAMED_14_DEC`, each read from the paper broker (contract details, client 241, questions only); all 21 named lines are WATCHED, so none is left out of the light. IHSU and ICSI (his typo of ICSU) are named in `UNKNOWN_TO_BROKER`, left off. Options: put them in STUDIED (rejected: studied-only lines are listed apart after silence); a parser of broker answers in lines.py (rejected: the listing door already reads them). SMH shares SMGB's ISIN in another currency, so "one ISIN, one line" is now one per currency; SPLT and LPLA are notes, SMH and IISU funds (nil duty). data-quality-broker-silence: the pattern-15 twin is on main and its check already passes (12 Dec), so nothing was left to build. Check: `test_each_ticker_named_on_14_december_is_a_line_with_its_facts_or_is_named_with_why_not`.

### 2026-12-14 — a refusing gateway ends the pass (DATA, data-greenkeeper-gateway-down-ends-pass)
Decided on his standing ruling ("always go with recommended"). Options: exit 1 or exit 0 on a gateway that refuses connections. Taken: exit 0 with one FAULT line naming the gateway down and the cells left untouched, as every other named fault; the pass dials once, makes no ask, lands and rolls nothing. Check: tests/unit/test_history_write.py::test_a_pass_whose_gateway_refuses_the_first_ask_makes_no_other_and_names_the_gateway_down.

## 14 Dec: a cell no source holds rests for the day (data-cell-no-source-holds-rests; data-quality-broker-silence ruling)
`fill_cells` rested a cell only when every source answered empty, so one archive refusal ("gave no answer", not holding the line) kept it asked on every pass. `store.Refused` now carries `holds_none`, set where a source says it keeps no such bars (the archive's ValueError answers and span it never keeps, the broker's rolled-up span and unlisted line); a link fault (network, timeout, gateway down) stays unset and is asked again at once. Options: read the refusal's words (rejected: pattern 8, each reader its own parse), or a typed flag (chosen). His standing "always go with recommended". The pattern-15 twin line naming `desk/backfill.py` is already on main, so the runner-ops ruling needs no claim change; recorded here.

- 14 Dec, data-stream-redials-after-farm-news (his standing ruling "always go with recommended"): news that a farm broke and came back (2157, 1101, 1102) no longer ends the resident stream; options: end the job (red, the old way), dial a new conversation, or stop and ask every line again on the same one. Took the last (least code, trades held kept). Check: test_a_stream_the_gateway_tells_a_farm_broke_asks_again_and_keeps_the_trades_it_held.

## 19 Dec: the store fill brings missing daily bars first (data-store-fill-brings-the-daily-first)
Decided as the desk's mentor. `desk/store_fill.py` gives each held line's ended sessions past its last daily bar to the one filler (`backfill.bring`: broker, then the free archive), traded lines first, inside the batch's time, before it works out the short bars. A line is asked once a day for its missing days, so a late source is asked again the next day. A day neither source gives stays empty, named in the notes. A line holding no daily bar at all is not covered here. An ended session is judged as closed, so tonight's bar can land tonight.

## 19 Dec: data-quality-broker-silence, what a lane can and cannot do
His standing ruling: "always go with recommended". The ruling taken: runner ops. The claim lacks `docs/FAILURE_PATTERNS.md`, which no lane may change; the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then the box's files become `desk/backfill.py` and `tests/unit/test_backfill.py` and the fix is reopened from 1b68873b. This session changes nothing for it.

After the blind review of #6077: a day no source gives is kept by line in the store-fill notes and asked again once a day, even when a later day has landed. A walk cut short by the batch's time is named, goes on from where it stopped, and goes behind the lines not walked that day.

## 19 Dec: the feeds ranked, the broker first (data-feeds-ranked-broker-first)
Decided as the desk's mentor. `bars_schema.RANKED` is the one recorded ranking. The one write statement refuses the archive over a broker bar at any span, the roll to the long database included. The data-quality-broker-silence ruling ("always go with recommended") is recorded above; no change here.

## 19 Dec: a drifted price store is refused (data-drifted-store-refused)
Decided on his standing ruling ("always go with recommended"). The one opener refuses (`bars_parts.drifted`) a writer's store whose `bar` table lacks a column the desk writes, naming the file and the columns, before any round begins; the columns are read from the one schema, never a second list. Options: refuse in `desk/bars_schema.py` or in `desk/bars.py` itself (rejected: bars.py is held a third shorter than 574 lines; bars_schema: a third fix there in ten changes needs a pattern line no lane may write, #6168); refuse readers too (rejected: a read never writes a column). A lacking `source` is still brought up to date. The data-quality-broker-silence ruling (runner ops: the coordinator writes the pattern-15 twin line naming `desk/backfill.py`; that line is on main; the box's files become `desk/backfill.py`, `tests/unit/test_backfill.py`, reopened from 1b68873b) is recorded above; this card changes nothing for it.

## 19 Dec: one ticker, one set of facts (data-one-ticker-one-set-of-facts)
Decided as recommended: `lines.one_each` joins lists by ticker and market; alike entries become one, differing ones are refused by ticker. `POLLED_LINES` and `UNIVERSE` are joined through it. The same ticker on two markets stays two lines. His standing ruling, "always go with recommended": the data-quality-broker-silence runner-ops item is the coordinator's pattern line and the reopened backfill box, recorded above; this card changes nothing for it.

## 19 Dec: a line records whether dividends are in (data-adjusted-twin-is-recorded)
Decided on his standing ruling ("always go with recommended"). `Line.adjusted` is the one fact the archive reads; the name's tag only names the stored series and what the archive is asked for. Options: (a) a recorded field (taken); (b) look the line up in the standing lists (rejected: a copy made in research would read traded prices). `lab/judge_board.py` (RUNGS's) makes its own tagged copies, which only read the store, so it is left. data-quality-broker-silence: already recorded above; nothing further for a lane to change.

## 20 Dec: the fill owes the finest spans (data-fill-owes-every-span-the-hot-check-counts)
Decided as the desk's mentor. The fill now counts 1m, 2m, five-minute and 10m. A stale 1m or five-minute is asked; a stale 2m or 10m asks 1m, or rolls when 1m is fresh. They rank after 15m. A want names the store's span (`five-minute`); an answer named `5m` is read the same. Not proven here: the asker is outside this repository, so whether it turns `five-minute` into the broker's `5m` is for the runner to show on its next batch.

## 20 Dec: the held box data-quality-broker-silence
Ruling taken under his standing words, "always go with recommended": "runner ops: claim gap data-quality-broker-silence lists docs/FAILURE_PATTERNS.md, which no lane may change; the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then the box's files become desk/backfill.py, tests/unit/test_backfill.py and the fix is reopened from 1b68873b". No lane file changes for it here; it waits on that line.

## 20 Dec: every short span is owed (data-greenkeeper-owes-every-short-span)
#6321 already owes them; this adds the box's named test. A stale 1-minute span is asked and 2m and 10m are rolled from it, so they are no asks of their own. Five minutes is `five-minute` in the store, never `5m`. The pattern-15 line the held broker-silence box waits on is on main (14 Dec entry above), so nothing is left to do for it.

## 20 Dec: the quality score's readers are one closed list (data-quality-score-readers-closed)
`quality.READERS` names them; a test compares it with every desk and lab import of `quality` or `coverage`. Found, not fixed: `desk/command.py`'s pre-flight reads the nightly `quality.record` file (no import) and a red one halts buying; that is not in the list and is not this lane's file. data-quality-broker-silence: the ruling under his words "always go with recommended" is recorded above; the pattern-15 line is on main; nothing further here.

## 20 Dec: each short span's depth has one home (data-span-depth-owed-in-its-own-home)
`desk/store_depth.py` holds 1-minute 30 days and 2-, 5-, 10- and 15-minute 60, counted in calendar days from today; five minutes is keyed `five-minute`, the store's name. This box states what is owed; nothing calls it yet, so the greenkeeper still has to read it. data-quality-broker-silence, ruled under his words "always go with recommended": as recorded above; the pattern-15 line is on main and nothing changes here.

### 2026-12-21 — two- and ten-minute bars built back from the one-minute bars (DATA)
`store_depth.owed_back` owes 2m and 10m back to the first held one-minute day (BUILT), asked as a `roll`, no vendor question. Options: ask the vendor 60 days (rejected: the bars are already held). His 20 Dec: "all tickers need to have all timeframes complete." The data-quality-broker-silence claim gap (FAILURE_PATTERNS.md) stays the coordinator's: no lane may change that file; the backfill.py/test_backfill.py reopening is a separate card, his "always go with recommended".

### 2026-12-22 — the evening collector asks the session just closed (data-collector-asks-closed-session-recut)
Already on main since #6621 (RB-468, 09:14), after the card was cut at c8f97be3: Monday 22:15 asks each market for Monday and, by design, the session before (a vendor not yet told is asked again). The card's check, as drafted, kept only each market's last address, so it failed on the Friday re-ask, not on the fault. Options: change the collector to ask only the newest session (rejected: it would lose a vendor's late Friday); end BLOCKED on premise (rejected: a MET needs the named check on main); write the check on the card's own words, each market's asked days (taken). Seen red on the collector before #6621, green on main. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, under the same words: the pattern-15 line naming `desk/backfill.py` is the coordinator's (FAILURE_PATTERNS.md, no lane's file); its reopening from 1b68873b in `desk/backfill.py` and `tests/unit/test_backfill.py` is its own box, not this one.

### 2026-12-22 — each timeframe has a turn in the store fill (data-fine-spans-turn-waits-on-nothing)
`store_fill.owed` now ranks, inside a tier, each timeframe asked (30m, 15m, five-minute, 1m, roll) by its turn, so every timeframe gets a first ask before any gets a second; then the old order (kind, least behind, symbol). Options: one turn per `_owes` kind (rejected: five-minute and 1m share kind 3, so 1m would still wait behind every 5m); a fixed share of each batch for fine spans (rejected: a second number to tune); one turn per timeframe (taken). Nothing owed is dropped; traded lines still come first. Seen red on main (the 1m ask 41st of 41), green after. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, under the same words: the pattern-15 twin line naming `desk/backfill.py` is the coordinator's to write (FAILURE_PATTERNS.md is no lane's file); once on main the box's files become `desk/backfill.py` and `tests/unit/test_backfill.py`, reopened from 1b68873b; nothing of it is built here.

### 2026-12-22 — the store fill's turns have one home (data-store-fill-turns-home-first)
`desk/store_turns.py` answers whether a line's ask has had its turn for a session (`taken`) and marks it (`mark`), told the kind of ask that finished: `NEWEST` or `OLDER` (back to a source's depth). `desk/store_fill.py` tags each `Want` with its kind and no longer reads or writes `notes["asked"]` itself; it is one line shorter (435 to 434). The record on disk reads as before and both kinds still share one turn; the older bars' own turn is the next box's. A mark told no kind, or an unknown one, is a fault, never a silent skip. Options: keep the kind on `Batch` by line and frame (rejected: a second home beside the wants); derive it in the home from the ask's first day (rejected: the depth rule would have two homes); carry it on the `Want` (taken). His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, under the same words: the pattern-15 twin line naming `desk/backfill.py` is the coordinator's to write (FAILURE_PATTERNS.md is no lane's file); its reopening from 1b68873b in `desk/backfill.py` and `tests/unit/test_backfill.py` is its own box; nothing of it is built here.

### 2026-12-22 — ruling taken for him: data-quality-broker-silence's claim gap
The box was held because its claim listed `docs/FAILURE_PATTERNS.md`, which no lane may change. Options: wait for him (rejected: not a hard line); widen the lane's claim to the rulebook (rejected: no lane writes it); the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, the box's files become `desk/backfill.py` and `tests/unit/test_backfill.py`, and the fix is reopened from 1b68873b (taken). His words (13 Nov): "please always go with recommended to avoid waiting for me to attend". Nothing of it is in this lane's files until the coordinator's line lands; the runner re-offers the box then.

### 2026-12-22 — the older bars have their own turn (data-older-bars-turn-in-the-turns-home)
`desk/store_turns.py` keeps each kind of ask's turn apart: the newest bars under the line's name as before, the older ones (back to a source's depth) under `name + " older"`. A batch with room for the newest bars only no longer uses up the older ask's turn, and each is still asked at most once a session. `desk/store_fill.py` is not touched. Options: one turn shared, the older ask first (rejected: the newest bars are what the desk trades on); a turn per kind (taken: his 20 Dec, "all tickers need to have all timeframes complete"). Check: `test_a_line_asked_for_its_newest_bars_by_a_small_batch_is_asked_back_to_its_sources_depth_by_the_next`, red with the fix undone.

### 2026-12-24 — data-quality-broker-silence's claim gap, handed again; the store fill says a blind broker (data-fill-stops-on-a-blind-broker)
The runner handed the 22 Dec ruling again, taken for him by his standing words ("please always go with recommended to avoid waiting for me to attend"). On main its box already names only `desk/backfill.py` and `tests/unit/test_backfill.py`, so nothing in this lane's claim was left to change; reopening its fix from 1b68873b is that box's own session (one objective a session). This session's box: a store batch whose first three pages are all left unanswered, with none answered before them, ends there and its row and words say `the broker is BLIND: 3 pages left unanswered, none answered`. Options: the whole batch asked as before (rejected: 22-23 Dec, 1,200 pages a batch into a broker giving nothing); a share of the batch (rejected: a large batch would still ask hundreds); three in a row from the start (taken: the card's figure; a broker that answers once is asked every page, so a slow page among good ones never ends a batch). Unanswered pages are never kept as refused or rested, so the next batch asks them again once the broker answers.

### 2026-12-24 — the ladder's funds have their old rows replaced first (data-judged-funds-old-rows-replaced-first)
`headstart_days.order` now runs the yardsticks, the traded lines, then `universe.BROADS` (EWU, DBC and the London funds the ladder judges), then the rest of the research list in its old order, each line once; so the first 20-line run of the old-row replacement takes EWU and DBC, which stood 3,552nd and 3,553rd. Nothing else in the replacement changes. Options: a second list of funds in `headstart_days` (rejected: two homes for the ladder's funds); move BROADS to the head of `universe.UNIVERSE` (rejected: every reader of the research list would change); put BROADS first in the one order (taken). Found, not fixed: whether a runner job runs the replacement is not known to this lane. data-quality-broker-silence, handed again under his words "please always go with recommended to avoid waiting for me to attend": as on 22 and 24 Dec, the pattern-15 line is the coordinator's and the box on main names only `desk/backfill.py` and `tests/unit/test_backfill.py`; reopening it from 1b68873b is that box's own session.

### 2026-12-24 — the evening collector ends red when it priced no line (data-collector-evening-red-when-no-line-priced)
`collector.evening`, the command's entry, runs the collection unchanged, then: when a price vendor had its key and no line of the newest ended session of those vendors' venues was priced (`collector.prices`, the one reader), it names the date, says it priced no line, and ends 1, so the job is red that evening. No price vendor's key, or one line priced: the collection's own exit. `run`'s exit is untouched, so the units test that pins it stays as it is. Options: change `run`'s exit (rejected: set aside before, a test no lane owns pins it); a check in the morning canary (rejected: too late to collect again); a verdict on the evening command (taken). Seen red on main (no `evening`), green after; the priced side is pinned through the first-run test. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, handed again under the same words: the pattern-15 twin naming `desk/backfill.py` is on main (the coordinator's file); its reopening from 1b68873b in `desk/backfill.py` and `tests/unit/test_backfill.py` is that box's own session; nothing of it is built here.

**24 Dec, data-fill-probes-once-after-a-blind-pass:** Decided on his standing ruling ("please always go with recommended to avoid waiting for me to attend"). A batch that ends BLIND keeps `blind` in the store fill's notes; the next batch ends at its first unanswered page ("still BLIND"), and any answered page (with bars, empty or refused) drops the mark and the batch goes on. Options: (a) a timed rest after a blind pass (rejected: a clock, not the broker, would decide); (b) one page asked first (chosen: the broker's own answer lifts it). Also, data-quality-broker-silence (held, waits on operator): its claim gap is docs/FAILURE_PATTERNS.md, which no lane may change, so the coordinator writes the pattern-15 twin line naming `desk/backfill.py`, and the box is reopened from 1b68873b on `desk/backfill.py` and `tests/unit/test_backfill.py`; nothing built here. Check: `test_the_pass_after_a_blind_one_asks_one_page_first_and_goes_on_only_if_it_is_answered`.

### 2026-12-24 — each traded line's five-minute feed is named green, LATE or MISSING (data-watch-names-late-by-the-clock)
`keeper.watch` replaces `keeper.delays`: each traded line in its venue's hours (open for 15 minutes, as parking reads) is named green under 7 minutes behind, LATE with its minutes from 7, MISSING with no ended bar this session; the command's receipt line says it. Parking at 15 is unchanged: told only. Options: lower the park to 7 (rejected: it stops trading, the card says told only); keep `delays` beside it (rejected: two readings of one delay). Seen red on main (no `watch`), green after. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, handed again under the same words: its gap is docs/FAILURE_PATTERNS.md, the coordinator's; its reopening from 1b68873b on `desk/backfill.py` and `tests/unit/test_backfill.py` is that box's own session; nothing of it built here.

### 2026-12-25 — the audit names a quarter move where a line's price source changes (data-audit-names-a-quarter-move-where-its-source-changes)
`audit._audited` names, for a plain line (leverage 1), each day its close moved over 25% (`audit.SPLICE`) from the kept day before when the two days' bars came from different sources, with the day and both sources; a day in `line.real_moves` is not named, nor a leveraged line (a 3x line can move 25% for real). Options: refuse such a day at the writer (rejected: a real 30% day exists, and the card asks the audit to name, not the store to drop); tighten the cleaner's 60% rule at a source change (rejected: it judges every reader, a wider change than the card). Seen red on main (0 of 1 named), green after; each guard broken in turn turned it red. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, handed again under the same words: its gap is docs/FAILURE_PATTERNS.md, which no lane may change; the coordinator writes the pattern-15 twin line naming `desk/backfill.py`, and the box is reopened from 1b68873b on `desk/backfill.py` and `tests/unit/test_backfill.py` as its own session; nothing of it built here. Check: `test_a_daily_line_that_moves_over_a_quarter_on_the_day_its_price_source_changes_is_named_by_the_audit`.

### 2026-12-25 — a late feed's forming five-minute bar is never kept as ended (data-broker-door-drops-its-forming-bar)
`live._ended`: a five-minute bar of the broker's answer is kept ended only once the answer holds a later bar of its session or that session has closed (`Size.later`, true for `BY_FIVES` alone); one-minute bars, the auction bar and a timely feed as before. Options: keep the clock rule and subtract the feed's lateness (rejected: the lateness is what is unknown; the answer's own next bar is the proof the broker gives); drop the answer's last bar always (rejected: after the close the last bar of the session has ended, and the card keeps 16:25). The history bar's test now hands a two-bar answer, its last forming, as IBKR's history answer does. Seen red on main (08:55 kept at 09:10), green after. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, handed again under the same words: its gap is docs/FAILURE_PATTERNS.md, which no lane may change; the coordinator writes the pattern-15 twin line naming `desk/backfill.py`, then that box is reopened from 1b68873b on `desk/backfill.py` and `tests/unit/test_backfill.py` as its own session; nothing of it built here. Check: `test_a_late_feeds_forming_bar_is_never_kept_as_ended_by_the_clock_alone`.

### 2026-12-25 — a spliced stretch is read again from one source (data-repair-stretch-from-one-source)
`store_repair.repair(store, line, first, last, answers, source)`: one round of the one writer; each answered day takes the source's bar through `Round.daily`, its old row kept in `correction`; a held day of another source the answer lacks is withdrawn and named `unavailable`; an answer outside the stretch, or one the writer will not let in (another unit, the archive over the broker's day), lands nothing and is named by line and day. Options: a new writer path that deletes and rewrites (rejected: B3, no row deleted; the restating writer already keeps corrections); leave an unanswered day read in the old basis (rejected: the splice is the fault); withdraw only (rejected: the judge needs the true rows). Fresh sources only (the broker, the archive): an old store restates nothing. The EWU, DBC and SGLN 2011 runs need the broker's answers and are the next step, run from outside the repository; the staged SGLN file is not loaded. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, handed a third time under the same words: its gap is docs/FAILURE_PATTERNS.md, which no lane may change; the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then that box's files become `desk/backfill.py` and `tests/unit/test_backfill.py` and it is reopened from 1b68873b as its own session; nothing of it built here. Check: `test_a_spliced_stretch_is_read_again_from_one_source_keeping_each_old_row`.

### 2026-12-25 — a repair is tried first, and a silent source withdraws nothing (data-repair-tries-first-and-refuses-a-silent-source)
`store_repair.repair(..., dry=True)` runs the whole round through the one writer, so a trial meets every refusal the real run would, then ends the round with nothing landed and returns the days it would change (old close, new) and withdraw. A source leaving more than `MOST_SILENT` (five) held days of the stretch unanswered is refused by the line's name before anything is written. Options: a trial that only compares answers with held rows (rejected: it would promise changes the writer refuses, another unit or the broker's day); refuse on a share of the stretch (rejected: the card names five days, and a share lets a long stretch lose years); withdraw nothing ever (rejected: the splice is the fault). The desk/ ceiling was raised on his words of 25 Dec (#7010), so no room was cut elsewhere. His words: "please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence, handed a fourth time under the same words: its gap is docs/FAILURE_PATTERNS.md, which no lane may change; the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then that box's files become `desk/backfill.py` and `tests/unit/test_backfill.py` and it is reopened from 1b68873b as its own session; nothing of it built here, for this session's objective is the kept branch. Check: `test_a_trial_repair_tells_each_change_and_writes_nothing_and_a_silent_source_withdraws_nothing`.

### 2026-12-25 — each old-store day the archive replaces is kept with its old and new close (data-old-rows-replaced-told-day-by-day)
`backfill.adopt` appends one row a replaced day to `replaced_at(path)` (the store's `.replaced.csv`): symbol, venue, day, old close, old source, new close, written only after the round lands; a day the archive lacks, the broker's day and an archive day add none, and a second run adds none. Options: a table in the store (rejected: a schema change in desk/bars.py, outside the claim) or a file beside it like `answered_at` (chosen). The close is kept as the store holds it (64.0000). Runner ops' ruling on data-quality-broker-silence, his words "please always go with recommended to avoid waiting for me to attend": the coordinator writes the pattern-15 twin line in FAILURE_PATTERNS.md (no lane may), then the box reopens on desk/backfill.py and its test from 1b68873b; nothing of it is this card's to build.

### 2026-12-25 — after the US close the day's minutes are folded (data-after-close-round-folds-the-days-minutes)
`keeper_live.streamed(hot, line, now)` reads a US line's one-minute bars from the open of
today's (UTC) session to now whenever that session has opened, so after the close they are
still folded rather than asked of the broker; before the next open it reads nothing of the day
before. The `settled` margin left `streamed` and `round_`: `rounds` alone decides when a round
runs. Options: widen `settled` (rejected: it also keeps whole rounds running all evening); read
the day's session (chosen: the minutes are the day's whatever the hour). Seen red on main (0 of
1 at 23:00), green after. Restored from the kept branch lane/data-1225-144831-s3. His words:
"please always go with recommended to avoid waiting for me to attend". data-quality-broker-silence,
handed again under the same words: its gap is docs/FAILURE_PATTERNS.md, which no lane may change;
the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then the box's
files become `desk/backfill.py` and `tests/unit/test_backfill.py` and it is reopened from
1b68873b as its own session; nothing of it built here. Check:
`test_after_the_us_close_the_days_kept_minutes_are_still_read_for_folding`.

### 2026-12-25 — the 33 American funds on the research list
(data-research-list-holds-the-missing-us-funds)
`universe.BROADS` now holds the country funds, UGA, BWX, RPV, the seven two times funds and the five
inverse ones as American lines in dollars, each once; the inverse funds carry their signed factor
(-1 or -3) as each ProShares fund page's daily objective states it, read 25 Dec 2026, so no inverse
fund is read as a long one. Options: plain lines for all (rejected: SPXU would size as +3); leave
the inverse funds out (rejected: the cards read them). His words: "please always go with recommended
to avoid waiting for me to attend". data-quality-broker-silence, handed again: as above. Check: `test_the_us_funds_the_waiting_cards_name_are_held_once_as_us_lines_in_dollars`.

### 2026-12-25 — #7159 closed: SGLN's dollar days stay turned into pounds, not withdrawn
#7159 renamed the ticked box data-repair-mends-dollar-days-at-the-days-rate's check (#7135) and
swapped its behaviour for withdrawing the days. Options: land it (rejected: unticks a met box, loses
seven days of SGLN), both paths (rejected: two paths, one job), close it (chosen: the repair already
lands, each dollar day in pounds at its rate). data-repair-names-dollar-days-by-the-pound-rate is a
duplicate. His words: "please always go with recommended to avoid waiting for me to attend".
data-quality-broker-silence, handed again: as above. Check: `test_a_pound_line_day_held_in_dollars_is_turned_into_pounds_at_its_rate`.

### 2026-12-26 — French's daily portfolios as reference lines
(data-french-daily-portfolios-held-as-reference)
`lab/french.py` keeps a daily file's first table, a line from 100 a portfolio, named by program
and column (his size and value files share columns). Fractions: values past his two decimals
(chosen), not a largest move under a tenth (a quiet file passes). His words: "please always go
with recommended to avoid waiting for me to attend". data-quality-broker-silence: as above. Check:
`test_french_daily_portfolios_are_kept_once_checked_on_entry_and_never_traded`.

### 2026-12-26 — a pound fund's dollar day: met by #7536, its named check added
(data-pound-fund-dollar-day-refused-on-entry) #7536's writer already refuses the card's 125 and 80
and keeps 110 and the dollar fund's 125 (seen on main d7f267e70). Tolerance: keep FX_STEP's 5 in
100 (chosen: a dollar day after a 3% market move still refused), not the card's 2 (it lets those
in). Its check sits beside #7536's, which an open box reads. data-quality-broker-silence:
the coordinator writes pattern 15's twin naming `desk/backfill.py`, then the box reopens from
1b68873b on desk/backfill.py and its test; nothing of it is this lane's to write. His words:
"please always go with recommended to avoid waiting for me to attend". Check:
`test_a_pound_funds_daily_close_given_in_dollars_is_refused_on_entry_and_a_real_move_kept`.

### 2026-12-27 — #7831 restored: its test's helper kept named for the types check
(data-archive-bar-of-an-open-session-never-kept-live) A lambda through `list.extend` failed
mypy's func-returns-value; the named helper calls `Rig.plan` direct, so the file stays under its
line cap. data-quality-broker-silence: held for the coordinator's pattern-15 twin naming
`desk/backfill.py`; the box then reopens from 1b68873b on desk/backfill.py and its test. His
words: "please always go with recommended to avoid waiting for me to attend". Check:
`test_no_archive_bar_of_a_session_still_open_enters_the_live_store_and_a_closed_ones_does`.

### 2026-12-27 — the one-minute run names each traded line's age and a stopped feed once
(data-minute-run-says-each-lines-age-and-stale-once) `--live` now adds the same feed line the
five-minute run prints, from one helper (`_fed`): the same watch, limits and kept alarm record,
so a line is said stale once across both runs. Options: one shared helper (chosen: one home), or
a second watch in the minute path (refused: two paths for one job). Its test narrows the polled
lines to its own: the receipt's newest-bar read of 110 lines cost 270 s. data-quality-broker-
silence: held for the coordinator's pattern-15 twin naming `desk/backfill.py`; the box then
reopens from 1b68873b on desk/backfill.py and its test. His words: "please always go with
recommended to avoid waiting for me to attend". Check:
`test_the_minute_run_says_each_traded_lines_age_and_a_stopped_feed_once`.

### 2026-12-27 — a no-trade hour counts fresh in the table and the light (RB-987)
(data-no-trade-cell-counts-fresh-in-table-and-light) Options: count a no-trade cell fresh and say
how many (chosen: the card's words, and none hidden), or drop it from the count (it would hide
the cell). One test, `_red`, decides for the table's rows, its golden list and the light; a
traded line's stale cell and the newest-bar age that guards a buy are untouched. Check:
`test_a_no_trade_cell_counts_fresh_in_the_table_and_the_light_and_a_stale_one_a_fault`.
