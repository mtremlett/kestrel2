# The plan

**Current objective:** the money lane's — the kill switch and its drill (his ruling: first
of its own book); then the costs whole, then the day's record, with which scenes 6 and 7
pass together.

Scenes passing: **8 of 8**. Phase: **3-money-paper**.

The two lines above belong to the money lane: it alone moves the scenes count. The other
lanes' objectives are in their own books below. The operator's Telegram line
reads the ticked boxes under each `## Phase N` heading, so each lane's book sits inside its
phase.

---

## The five lanes

Five lanes of sessions run side by side on the operator's PC, day and night, up to twelve
sessions at once: MONEY and DATA three each, PAPER, GRID and RUNGS two each (his rulings,
13 November 2026, `docs/DECISIONS.md`). A lane's session edits only the files its lane
owns, and of those only its claim. Each lane's parts of the shared documents are its
section of `docs/STATUS.md`, its book here, its table in `docs/SCOREBOARD.md` and its own
decisions in `docs/lanes/<lane>.md`, which only it may change. Each lane's book sits inside
the phase it belongs to: DATA in
phase 1, MONEY in phase 2, PAPER in phase 3 (begun alongside phase 2, his ruling), GRID
and RUNGS in phase 4. So two lanes' pull requests never touch the same lines, and GitHub
merges neither until it holds the other.

| lane | owns |
|---|---|
| MONEY | `desk/strategy.py`, `orders.py`, `broker.py`, `book.py`, `day.py`; `tests/scenes/test_scenes.py`; their unit tests |
| PAPER | the paper-broker modules it registers in `desk/`; their unit tests |
| DATA | `desk/lines.py`, `venues.py`, `archive.py`, `store.py`, and the research list it registers; `tests/scenes/rehearsal.py`; their unit tests |
| GRID | `lab/cell.py`, `lab/batch.py` and the grid engine it registers; their `tests/unit/test_lab_*.py` |
| RUNGS | `lab/rung.py` and the rungs it registers; their `tests/unit/test_lab_*.py` |

The table is a summary; `manifest.toml` is the source the check enforces (its `[lanes]`
table, and each lane's heading over its modules). A lane's branch that changes any other
file fails the check (`tests/guards/test_lanes.py`), and no change adds more than 300 net
lines to `desk/` and `lab/` together.

**The runner hands out the work, and a claim holds it.** A box of a book carries a note at
the end of its text: `{id: money-kill; files: desk/kill.py, tests/unit/test_kill.py; after:
money-costs}`. The id is unique; `files` names every file the box changes (globs allowed,
`docs/PLAN.md` only for a box that moves the scenes count, `*` for one that must hold all
the lane's files); `after` names the boxes, of any lane, done first; `waits` names what
the box waits on outside the lane: a request (`R-RUNGS-6`), a date (`2026-11-21`) or
`operator`. The runner gives a session the first box whose `after` boxes are done, whose
waits are met and whose files no running session holds; its files are the session's claim.
A box blocked outside the lane is never handed out again: the session says `Waits: ...` in
its pull request, or the doctor finds it, and the runner holds it back until the request is
done or the date comes, freeing the boxes after it that do not truly need it. A box with no note is serial work: one session,
alone in its lane, claim `*`. A lane whose next five boxes are not all noted is asked to
note them first. The claim is in the session's pull request as `Claim: ...`, and the check
refuses a change outside it and a lane's pull request without one
(`tests/guards/test_lanes.py`, which also refuses a note it cannot read).

**Sessions do not write the shared documents; the lane's scribe does.** A session's pull
request carries `Ticks:` (the ids it finished), its status, scoreboard line, decisions,
what remains and its requests to other lanes. About every two hours a small scribe session
per lane folds the landed descriptions into the lane's parts of the four documents: it
ticks the boxes, numbers the requests and keeps the STATUS section under 50 lines.

**A lane that needs another lane's file changed does not touch it.** Its request is folded
into its own STATUS section, under `### Requests to <LANE>`:
`- [ ] R-<ITS LANE>-<n> (blocking|later, opened YYYY-MM-DD HH:MM): what is needed and why`.
The owning lane names the request in its `Ticks:` line (or declines it, saying why), its
scribe records it under `### Done for other lanes`, and the asker's scribe ticks it. The
runner puts each lane's open requests at the top of its next session; a blocking one is
that session's objective, before its own book. The 07:00 line counts the open requests,
and one open for more than a day is sent to the operator.

A new module is registered in `manifest.toml` under its lane's heading. A file no lane owns
(`check.py`, the guards, `BUDGET.json`, `CLAUDE.md`, `CANON.md`,
`docs/SCENES.md`, `docs/FAILURE_PATTERNS.md`, the shared parts of the documents) is changed
only by a session the operator starts himself. A lane that needs one changed, or finds a
new recurring failure, writes it in its STATUS section and carries on with what it can.

---

## Phase 0 — foundations

The machinery that refuses, before any desk code.

- [x] Repository created, public, with main protected on GitHub
- [x] Direct push to main proven to be refused
- [x] The one check: format, lint, strict types, guards
- [x] Twelve guards, each driven against a deliberate violation
- [x] GitHub runs the check on a clean machine with no access to the operator's PC
- [x] A phase-by-phase size ceiling, and a module manifest that walls the core
- [ ] The documents: this one, the canon, the scenes, the architecture
- [x] The scenes approved by the operator
- [x] The scenes written as failing tests
- [ ] A git hook running the fast check before each commit
- [ ] An independent reviewer that never sees the reasoning
- [x] One Telegram line to the operator for each change that lands on main (his request,
      13 November: he follows progress without reading GitHub)
- [ ] **Self-contained and portable** (his ruling, 14 November): the desk runs only from its
      own folders (this repository, its runner, its data folder and its notes) and reads
      nothing in any other repository or store at run time. Whatever it needs from the old
      desks is copied in through the one store's checks or ported as code under its own
      test. Every path comes from one setting; the database has a generic name (`market.db`)
      behind the one store, so it can later be a server database. A guard fails a change that
      names a folder outside these (OPS-15)
- [ ] Standing guards still owed, each built by a session he starts (the spec's NOW rows):
      a secret scan on every change (OPS-11); a number with a second home caught (CODE-04);
      dead modules and duplicates caught (TST-11); a stale green treated as red (GOV-13);
      the deliberate breaks automated as mutation tests on the money path (TST-20)

## Phase 1 — data

One store, one writer, cleaned on entry.

- [x] The twenty lines chosen and in the instrument master (his ruling, 13 November)
- [x] Daily bars for the twenty lines, from a free archive, re-fetched and re-checked:
      sixteen clean, four parked with named reasons (`docs/STATUS.md`)
- [x] Cleaning on entry: units, duplicates, gaps, impossible prices; a split the archive
      did not adjust parks the line, it is not adjusted
- [x] Market calendars per venue; a UK holiday is not a US holiday (2010 to 2027)
- [x] Parking a bad line, with a reason, a date and a way back out
- [x] **Scene 1 passes**

### The data lane's book — the research universe first, then the parked lines and the store's findings

**Lane objective:** the research list's parked fifth. The list is built and fetched (1,065
tickers: the S&P 500, the Nasdaq 100, the FTSE 350 and 200 most-traded US funds, daily since
2010, through the one store's checks, apart from the twenty trading lines), and 201 of them
park for a large one-day move nobody has recorded, most on real days of a real market.
Decide and build how research reads them, without loosening the store the desk trades on.
The grid lane needs it. The money lane's blocking requests are done: R-MONEY-1 (each line's
UK tax) and R-MONEY-2 (the scenes on the whole fourteen months).
Retiring `desk/eponymous_*.py` (R-RUNNER-127) waits until all the rules are spec rows in
`lab/catalogue.toml` (6 of about 25 on 15 Nov); deleting earlier would delete rules, not copies.
R-RUNGS-6 and R-RUNGS-12 (the public `strategy.rsi` and `strategy.lower_band`) were done in #185 and
are pinned by `tests/unit/test_strategy.py`; the open lines in STATUS are stale (the scribe ticks them from the Ticks line of #497 and its successor).
Checked again 15 Nov late: still 6 rows of 19 files, so R-RUNNER-127 stays held (it needs spec-epon first).
Checked 16 Nov: 6 catalogue rows of 21 eponymous rules (15 unexpressed: bollinger_squeeze, connors_*, dan_zanger_breakout, darvas_box, demark_sequential, dual_momentum, faber_tactical, kell_breakout, keltner_channel_trend, mansfield_rs_momentum, minervini_breakout, raschke_swing, weinstein_stage, zweig_breadth_thrust); lab/ladder, rulebook, published, blocks and 8 tests still import the files. Waits: spec-epon.
Checked again 16 Nov (MONEY session): still 15 unexpressed; R-RUNGS-6 and R-RUNGS-12 re-verified done on main (`tests/unit/test_strategy.py` green).

Checked 16 Nov (MONEY, third session): R-RUNGS-8 (`orders.strategy_of` refuses an unreadable id, pinned in `tests/unit/test_orders.py`) and R-RUNGS-11 (`orders.GAP_LOSS`, one named number) are already on main; no blocking request is open.

Checked 16 Nov (MONEY, later session): R-RUNNER-127 still held (15 rules unexpressed, 19 files); R-RUNGS-6 and R-RUNGS-12 ticked (public `strategy.rsi`, `strategy.lower_band`, `tests/unit/test_strategy.py` green).
Checked 16 Nov (MONEY, third session): unchanged; the scribe has not yet folded the ticks for R-RUNGS-6 and R-RUNGS-12 (done in #185); R-RUNNER-127 waits on spec-epon.

Checked 16 Nov (MONEY, fourth session): R-RUNGS-6 and R-RUNGS-12 re-verified on main (`tests/unit/test_strategy.py` green); R-RUNNER-127 is the coordinator's own branch now (ops note 19:3x), declined here.
Checked 17 Nov (MONEY, s2): no blocking request to MONEY is open and every unticked box in the book carries an id (other sessions') or waits (money-connors7: operator); nothing built.

Checked 17 Nov (MONEY): R-RUNGS-12 re-verified on main (`strategy.rsi`, `strategy.lower_band` public since #185; `tests/unit/test_strategy.py` green); no code change.

Fold request (DATA, 22 Nov, Coordinator 33's ruling: a lane may not delete its own module or manifest line; runner ops folds on a non-lane branch, test first): `desk/store_scope.py` (41 lines) folds into `desk/coverage.py`: `window_start` and `judge` move over, `keeper.py` imports `coverage.judge`, `tests/unit/test_store_scope.py` moves into `tests/unit/test_coverage.py`, and the `desk/store_scope.py` manifest line goes. Its behaviour is already pinned by that test.
Checked 17 Nov (MONEY, s6): R-DATA-53 is on main (`desk/command.py:387` passes `home=root.parent`, #798) and R-PAPER-29 is on main (`book.conformance_cost`, #763); no blocking request is open; nothing built.
Checked 20 Nov (MONEY, s2): R-PAPER-35's field is on main (#1102) and set in day, kill, simcity, orders; what is left is PAPER's files (`desk/goflat.py`, `desk/conformance_parts.py`, `desk/placing.py` `_cleared`), outside MONEY's claim; nothing built.
Checked 20 Nov (MONEY, s7): no blocking request is open; R-PAPER-30 (size the 0.05% half-spread, `orders_parts.HALF_SPREAD`/`SLIPPAGE` from one real VUAG buy 0.09 and sale 0.14 below the pretend close) needs a day of fills and moves golden numbers (B5), so it waits for more conformance tapes; nothing built.
Checked 20 Nov (MONEY, s8): no blocking request is open. R-RUNGS-7's desk half is on main (`day.run(killed=...)` refuses a killed strategy's buys); what is left is reading `promotion.standing` into that set, which `desk/` may not import (lab wall) and whose caller `desk/running.py` is PAPER's; nothing built.

- [ ] **A resident keeper holds the US lines' trade streams** (O404, his Tue 8 Dec 20:5x 'Go ahead, fix US trading
      first'; the probe evidence is on paper-us-rtvolume-door): every US five-minute round since 23 Nov kept 0 of 9
      lines because the gateway's US history farm is broken, while RTVolume streams every trade. `keeper_live.built`
      folds trades into one-minute bars and `streamed_round` takes a `Stream`, but nothing in desk/ supplies one, and
      the keeper is a short process (killed at 240 s / 55 s), so it cannot hold a stream. `keeper --stream` is a
      resident process on its own gateway client id (a new row of `live.py`'s id table, 231, free on main), holding
      RTVolume through the paper door for each US line in session and, each minute, calling `streamed_round` with an
      in-memory `Stream` of the trades held since. One path for live US minutes. Gate, written first: a fake door
      streams trades for two US lines; each ended minute is kept as a one-minute bar, the forming one is not, and the
      stream asks on its own client id
      {id: data-us-stream-keeper; files: desk/keeper.py, desk/keeper_live.py, desk/live.py, tests/unit/test_keeper_live.py; after: paper-us-rtvolume-door; check: tests/unit/test_keeper_live.py::test_a_resident_stream_keeps_each_us_lines_ended_minutes_on_its_own_client_id}
- [ ] **In session a US line's five-minute bars come from its streamed minutes** (O404; after the stream keeper): in a
      US session the keeper's five-minute round asks the broken history farm and keeps 0 of 9. In session, a US line's
      five-minute bars are folded through `rollup` at the one writer from its streamed one-minute bars, never asked
      of the history farm; after the close and for backfill the history path is unchanged. Gate, written first: a
      planted US session where every history ask times out and the stream has trades keeps every line's five-minute
      bars, marked rollup:1m; out of session the history path is asked as today
      {id: data-us-five-from-stream; files: desk/keeper.py, desk/keeper_live.py, tests/unit/test_keeper_live_rounds.py; after: data-us-stream-keeper; check: tests/unit/test_keeper_live_rounds.py::test_a_us_session_whose_history_times_out_keeps_every_line_from_its_streamed_minutes}

- [x] **The data hover says UNKNOWN when the broker cannot be reached** (O296 row 33, chat 505 Sat 5 Dec 12:5x;
      pattern 10, a check that cannot fail): on 5 Dec the Gateway was down 09:18-12:40 and the hover still said
      "100% fresh, 0 gaps". When the keeper's last round could not reach the broker, the hover's line says UNKNOWN,
      naming the broker's own words and since when, and is never green; the alarm speaks once. Gate, written first:
      a planted unreachable broker gives an UNKNOWN line and no green, and a reachable one gives today's line
      {id: data-hover-unknown; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_an_unreachable_broker_makes_the_hover_unknown_never_fresh}

- [x] **The data hover is never green while the keeper's last round kept no line** (coordinator 787, O347;
      pattern 10 twin of data-hover-unknown): on 7 Dec from 09:59 the gateway answered but IBKR's history farm was
      broken ('HMDS data farm connection is broken:ushmds', 10:42); every London five-minute round kept 0 of 13
      lines, timed out, and the hover still said '100% fresh, 0 faults' at 10:20. A round that kept none of its
      lines makes the hover's line UNKNOWN, naming the keeper's own words (and the gateway's farm news when it
      gave one) and since when; never green. Gate, written first: a planted round of 0 of 13 kept with the broker
      reachable gives UNKNOWN, and a round that kept its lines gives today's line. Model: sonnet.
      {id: data-hover-round-empty; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_round_that_kept_no_line_makes_the_hover_unknown}
- [x] The rehearsal data in a file of its own (`tests/scenes/rehearsal.py`)
- [x] The rehearsal data lengthened to about fourteen months, the five rules buying and
      selling in it on every clean line, its UK and US holidays respected; the spoilt line's
      faults kept within the last sixty sessions (`docs/DECISIONS.md`, the data lane's)
- [x] The scenes moved onto the whole fourteen months, each line on its own venue's
      calendar; the six-week window is gone (R-MONEY-2)
- [x] One line the archive refuses is parked, not the whole fetch stopped (`archive.gather`, `store.Refused`)
- [x] The research list: 1,065 tickers with their venue and currency (the four lists
      overlap, so not 1,500), kept apart from the instrument master's twenty trading lines;
      being on it makes nothing tradable (`lab/universe.py`)
- [x] The research list's daily bars since 2010, fetched and kept through the one store's
      checks, a bad ticker parked with its reason (`universe.keep`): 864 clean, 201 parked
- [x] **Hot every five minutes, paramount (his ruling, 13 November evening):** during each
      venue's trading hours the keeper fetches every clean line's newest five-minute bar
      every five minutes, checks it on entry, and updates every indicator the rules and the
      crash watch read; a line whose bar is late, missing or out of line is parked at once
      and not traded, and the other lines carry on; a line that comes clean comes back by
      itself. The source's delay is measured and shown, never hidden (DQ-12, DAT-07, DAT-11)
      {id: data-keeper; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py, manifest.toml; after: data-five-minute, data-hours}
- [x] The research list's parked fifth: 201 tickers' large one-day moves confirmed, or a
      rule for research that needs no confirmation (rule built in `universe.read`, #80; remains:
      the grid reads through it (R-DATA-7) and the rungs count the named moves (R-DATA-8); the
      2.5 times re-measured on the full universe; WWH, SHC and three windfalls settled by a
      second source; a home for the research store)
      {id: data-parked-fifth; files: lab/universe.py, tests/unit/test_lab_universe_parked.py}
- [x] **ONE DOOR FOR PRICES, bars** (his 22 Nov ~10:00, "paramount": every price is read from market_history.db or market_live.db alone): `lab/universe_parts.read` reads `bars.daily` of the history database,
      keeping its rescale cut, never the `grid/store` CSV files (`store.read`, line 63), so the grid, sweep, batch,
      transfer, montecarlo and the research refresh read the database; wire: the research refresh and the grid
      job; gate: a contract test where a bar present only in a CSV is never read
      Built (#1653, then one non-lane PR, 22 Nov): `universe_parts.read(path, line)` is the one reader (CSV `read` deleted, a line the database lacks raises LookupError); batch.stored, sweep (the grid job reads DATA/market_live.db's history beside it), transfer, montecarlo's grid jobs and breadth read it. store.read stays only in the CSV writer, its importer and headstart: data-door-writer deletes them.
      {id: data-door-bars; files: lab/universe_parts.py, tests/unit/test_lab_universe*.py}
- [x] One door, one writer: `universe.nightly` and the Stooq files write into the history database through
      `bars.writing`, never the CSV store; `store.read`, `faults`, `shelve` and the CSV half of `prepare` are
      deleted with their tests; wire: the research refresh job; gate: the deleted names import nowhere.
      Built (#1767): the research refresh writes the history database through `bars.writing`, no CSV; `universe_history.enter` deleted. Also built (#1798, #1827): headstart judges through `store.judge` (no scratch CSV store); `store.shelve`, `faults`, `HISTORY` deleted, seven store tests rewritten onto judge. Remains: delete `store.prepare`, `read`, `_bar`, `_FAULT` and `_write`'s CSV use; their MONEY and GRID callers are split to their owners (runner ops 112, 23 Nov: money-door-writer, grid-door-writer); once both land, the deletions and the gate that the deleted names import nowhere
      Done (#2015, #2025): the deleted store names stay gone, pinned by a test in test_store.py.
      {id: data-door-writer; files: lab/universe.py, lab/universe_parts.py, lab/universe_history.py, lab/headstart.py, lab/headstart_days.py, desk/store.py, desk/store_scope.py,
      tests/unit/test_lab_universe*.py, tests/unit/test_store*.py, tests/unit/test_lab_headstart*.py, tests/unit/test_keeper.py; after: data-door-bars, money-door-slippage, money-door-writer, grid-door-writer}
- [x] THE NIGHT REFRESH WRITES THE DATABASE IT NAMES: `universe.nightly`'s docstring says the history
      database but it writes `bars.LIVE` (market_live.db); STATUS says research reads the history database
      alone. Settle which is meant, make code and docstring agree, and pin the target file in a test
      (coordinator 110, 23 Nov 03:1x: J2, found with research-refresh's 02:30 failure)
      Done (#1922): the code already wrote market_history.db (`bars.files` sends dailies beside the live file); the docstring now says so and the nightly test pins that file
      {id: data-nightly-target; files: lab/universe.py, tests/unit/test_lab_universe*.py}
- [x] **The old desk's stores as a head start, now** (his ask, 14 November): its daily and
      five-minute bars (Stooq and IBKR stores, and its per-ticker matrices) read in through
      the one store's checks, every bar re-checked, each kept with its source; where a fresh
      bar from the archive or the broker differs, the fresh one wins and the difference is
      counted. Its stored indicators are not copied: indicators are recomputed from bars, and
      the old values serve only as a cross-check of the recomputation (DAT-03, DAT-01).
      Remains after #175 (five-minute bars built, not yet run on the real store): run it once
      R-RUNNER-10 has landed; daily bars (calendar before 2010, adjusted against as-traded);
      the parquet stores; the old indicators as a cross-check
      Built: `python -m lab.headstart` (#190, resumable, 245,593 old five-minute bars tried in
      on the real stores); `--daily 3LGO` (#209, 2,816 clean bars); four Sources (#203).
      Built since: the parquet and raw-zip readers (#236, #238, #591), the old database's daily rows (#245, #254),
      adjusted against as-traded closes recognised and never written over raw (#286), daily rows from Stooq,
      ibkr_store and mark_the_trend (#527-#545). Remains: the catalog_v2 tag in the data register (outside the
      repository); a matching rule for adjusted against as-traded closes, a new module not on its list (headstart.py
      is at 400 lines); the research list's bars
      Settled (coordinator 54, 22 Nov: not his: the catalog_v2 tag is runner-side notes work; the matching rule is a new lab module registered in manifest.toml inside the lab/ ceiling; the research list's bars come from the keeper)
      Met (runner ops 106, 23 Nov, coordinator 103's D1): catalog_v2 retagged CROSS-CHECK in the data register (names and venues, no bars); the adjusted-close rule is `lab/headstart_days.py` (adjusted days refused whole); the research list's bars are in market_history.db (2000-2009 daily for 820 of 1,084 lines, below)
      {id: data-headstart; files: lab/headstart.py, tests/unit/test_lab_headstart.py, desk/bars.py, tests/unit/test_bars*.py, manifest.toml}
- [x] The archive spared: fetching slow and resumable, with backoff, each raw answer cached
      in the folder `KESTREL2_DATA` names (outside the repository and every worktree); while
      the archive refuses, `{"refusing_since": <time>}` written to `KESTREL2_DATA/archive.json`
      (null once it answers), so the runner tells the operator after six hours, and other work
      done meanwhile rather than retrying
      {id: data-archive-spared; files: desk/archive.py, tests/unit/test_archive*.py}
- [x] One fast store for hot and deep data, standard library only: SQLite in WAL mode with
      one writer and many readers, held to benchmarks set now: a five-minute round for every
      line written in under a second, a line's last week read in under 50 ms, a line's daily
      history read in under 200 ms (DAT-04)
      {id: data-fast-store; files: desk/bars.py, tests/unit/test_bars*.py, manifest.toml}
- [x] Half-days and auction times in the calendars (DQ-11)
      {id: data-hours; files: desk/venues.py, tests/unit/test_venues*.py}
- [x] A five-minute store, started now because the free archive keeps only about sixty days
      of five-minute bars: each evening the twenty lines' five-minute bars are saved through
      the same checks; the last week kept hot for reading, everything older archived, none
      thrown away (DAT-11)
      {id: data-five-minute; files: desk/archive.py, tests/unit/test_archive*.py, desk/bars.py, tests/unit/test_bars*.py; after: data-fast-store}
- [x] The lists' members year by year, so a study of the past is not the survivors' alone
      (S&P 500 and Nasdaq 100 built in #96, `lab/members.py`; remains: the FTSE 350 and the funds,
      joining the lists' records up, a second source for 2010 to 2014)
      Remains (#638): the FTSE 350's changes, the funds' records and a 2010-2014 second source.
      Re-carded to a free route (his ruling 22 Nov ~10:05: no paid data until the desk earns consistently):
      the FTSE 100 and 250 changes from FTSE Russell's published quarterly-review announcements, joined to
      the revision history of Wikipedia's FTSE 100 and FTSE 250 pages read through the MediaWiki API; a change
      the two disagree on is a named fault, never a guess; the funds and the 2010-2014 second source by the same
      rule, or the box says which free source is missing and why
      wire: the nightly research refresh reads the lists' members by date; gate: a contract test on a committed
      fixture of one review's announcement and the page revision either side finds the joiners and leavers, and a
      planted disagreement is a named fault
      Built (#1651): `lab/members.reconcile` joins one FTSE review's announced changes to the page revisions either side; disagreement is a named `Disagreement`; feeds not wired. Also (#1715): `Members.survived` measures the share of a day's members still listed (279 of 500 on 1 Jan 2010). Remains: the fetcher module (FTSE Russell announcements, MediaWiki API; a request to RUNNER in STATUS), the nightly refresh reading members by date; no free source exists for the funds' past members or a second 2010-2014 record, so they stay unmeasured (#1841, #1858).
      Re-carded (runner ops 106, 23 Nov, coordinator 103's D1: the remainder was a new file outside the claim): the fetcher is `lab/members_feed.py`, registered in manifest.toml, its test `tests/unit/test_lab_members_feed.py` on committed fixtures, no network; count lab/ room against BUDGET first
      Built (#1870, #1885, #1899): `lab/members_feed.py` parses a review's page table and announcement, `fetch_review(page, day, text)` reads the two revisions and hands them to `reconcile`; offline fixtures only; the page side fetched live (#1948, #1962: FTSE 100 and 250 give 100 and 250 tickers; a generic User-Agent, no personal detail). Remains: the FTSE Russell announcement reader (needs a stable free source: lseg.com has none machine-readable), the funds and a 2010-2014 source (no free one), the nightly refresh reading members by date (done, #2098: `lab.members_feed.drift`; the unmeasured sources are named in the nightly line, no free feed).
      (widened by runner ops 114, 23 Nov: six runs ended with no change because the nightly wire sits in lab/universe.py; after data-nightly-target, which holds that file now. The bias on verdicts is RUNGS', its request in STATUS)
      Ruled by the desk (23 Nov, his 22 Nov 'nothing parks on him but hard lines'; DECISIONS): build the nightly refresh reading members by date from the free page revisions; a source with no free
      feed (FTSE Russell announcements, the funds, 2010-2014) is named UNMEASURED in the table, never bought (no paid data before profit)
      {id: data-members; files: lab/members.py, lab/members_feed.py, lab/universe.py, tests/unit/test_lab_members*.py, tests/unit/test_lab_universe*.py, manifest.toml}
- [x] Kept hot, always: the runner runs the store's keeper after the US close and before the
      London open on every trading day, a dated receipt each time; a line staler than one
      session raises an alert, and a keeper that misses its slot raises one too (DQ-12,
      DAT-07)
      {id: data-kept-hot; files: desk/keeper.py, tests/unit/test_keeper*.py; after: data-keeper}
- [x] Polite fetching: the archive's limits measured, slow and resumable requests, backing
      off on refusals, raw responses cached, an alert after six hours refused (DAT-08)
      {id: data-polite; files: desk/archive.py, tests/unit/test_archive*.py; after: data-archive-spared}
- [x] The store's keeper: its cadence, a dated receipt for each run, a restart drill; each
      bar's source and arrival time kept (DQ-12, DQ-10)
      Built (#820): desk/keeper_receipt.py; each receipt line names the newest bars that arrived, with moment and source; restart drill pinned.
      {id: data-keeper-receipts; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py, desk/keeper_receipt.py; after: data-kept-hot}
- [x] The keeper's receipt is written and read under one lock: a reader holding the day's
      receipt open while the keeper writes it is never refused, and no line is lost (pattern
      19; the incident job:keeper:PermissionError of 23 Nov, whose SimCity replay waits on it) (DQ-12, R-RUNNER-484)
      Built (#2587): append-only, no lock, no replace; each line carries what the call saw, the next call reads the last whole line from the tail; a torn line is skipped (arrivals said again, never lost). Accepted: a line over 32 KB, the first call after deploy, a clock set back over midnight (repeats only).
      {id: data-keeper-receipt-lock; files: desk/keeper_receipt.py, tests/unit/test_keeper*.py; check: tests/unit/test_keeper_receipt.py::test_a_reader_holding_the_receipt_never_refuses_the_keeper}
- [x] The keeper never fails beside the greenkeeper (O205; coordinator 497, Thu 3 Dec 12:3x; his Telegram 2 and 3 Dec):
      while a greenkeeper run lives, keeper rounds fail ('no end after 240 seconds' in `keeper_live.roll`, 'market_live.db
      no round begun: database is locked'), so five-minute bars stop, the crash watch goes blind (VUAG unheard from 10:45
      UTC, 3 Dec) and data quality reads RED (IITU 15m, SPY 5m one bar short). greenkeeper.jsonl's runs 10:47-11:01 and
      12:01-12:30 cover every failure on 3 Dec; its run grew from 114 s to 833 s. Reproduce first (A2): a test holds a
      greenkeeper-shaped write in flight (`history_write.keeper` answering page after page) beside a keeper round on the
      same store, and the round must land; the holder named from the code, never guessed. Fixed at the source (one
      writer, no lock held across a wait; B3), never a longer timeout, a retry or a sleep
      Built (#2934, #2950, #2959): a round takes each database's write lock at its first use, a roll holds it one batch of 2000 bars, the check is named. Open beyond the box: a keeper round and a greenkeeper write on the SAME database still queue; confirm on the next greenkeeper run.
      {id: data-keeper-beside-greenkeeper; files: desk/history_write.py, desk/bars.py, desk/keeper_live.py, tests/unit/test_history_write.py, tests/unit/test_bars*.py, tests/unit/test_keeper*.py; check: tests/unit/test_history_write.py::test_a_keeper_round_lands_while_a_greenkeeper_write_is_in_flight}
- [x] The keeper's roll never hangs on the hot database (O250 (a), O254 (i); coordinator 571, Fri 4 Dec): 17 keeper
      rounds ended 'no end after 240 seconds' in `keeper_live.roll` today (08:06 .. 16:48), at minutes with no greenkeeper
      run (it ran 13:23 and 14:33 only), so the ticked box above did not find this holder. Reproduce first (A2): a test
      plants a second writer on the ATTACHed hot db, or a hot table grown past a day (NEW scanning it, pattern 26), and
      the roll ends inside its budget or names the holder; the holder found from the code, never a longer timeout, a retry
      or a sleep. A third fix on `keeper_live.roll` (G13): the session records the mechanism in FAILURE_PATTERNS 13
      Done in #3146 (roll searches hot bars by key, 65 s to 14 s) and #3156 (second-writer check). Watch for 'no end after 240 seconds'; a smaller roll window is next if 14 s under load is too slow.
      {id: data-keeper-roll-hang; files: desk/keeper_live.py, tests/unit/test_keeper*.py; check: tests/unit/test_keeper_live.py::test_a_roll_beside_a_second_writer_ends_inside_its_budget_or_names_the_holder}
- [ ] **The keeper's five-minute round never touches the long database** (O349 desk faults, chat 507 21:1x): the keeper
      FAILED 81 times on 7 Dec; 5 were its 240 s kill inside `keeper_live.roll`'s NEW query on the long database while the
      greenkeeper held it (the greenkeeper itself died at 3,300 s in `bars.daily`, 18:36 and 20:52). A third fix on the
      roll after #2934/#2959 and #3146/#3156 (pattern 13), so the mechanism moves: the round (`keeper.keep`) stops calling
      `keeper_live.roll`; only `--roll` copies the short database to the long one, and it copies from the oldest day the
      long database lacks (O333's rule), never from 1970, so it can run every five minutes (runner ops sets the
      keeper-roll job's cadence). Never a longer timeout and never a skip when locked: readers of the long database lag
      one roll. Two steps, each its gate written first. Model: opus.
  - [x] `--roll` copies from the oldest day the long database lacks of each line and span, never from 1970.
      (coordinator 821, Tue 8 Dec 06:3x: #3602 closed unlanded after two blind reviews each reproduced a dropped bar: a filled-in recent hole, and the daily audit writing bars up to 59 days back. The mechanism belongs to the store's one writer: it marks the days it changed per line and span, and `--roll` copies exactly those days (never a date guess, never from 1970). Claim widened to the writer, as the run asked. Gate, written first: a bar written 59 days back after the last roll, and a filled recent hole, both reach the long database on the next roll; an untouched day is never re-read. Model: opus.)
      {id: data-roll-from-lacking; files: desk/keeper_live.py, desk/bars.py, desk/bars_schema.py, tests/unit/test_keeper_live.py, tests/unit/test_bars.py; check: tests/unit/test_keeper_live.py::test_the_roll_copies_from_the_oldest_day_the_long_database_lacks}
  - [x] The round never rolls: a planted held write lock on the long database never stops a keeper round, and the
      round's bars still land in the short database.
      {id: data-round-no-roll; after: data-roll-from-lacking; files: desk/keeper.py, tests/unit/test_keeper_round_lock.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_keeper_round_lock.py::test_a_held_lock_on_the_long_database_never_stops_a_keeper_round}
- [x] **The greenkeeper never holds the long database across a pass** (pattern 26, chat 507 21:1x): it ran 3,300 s
      and died in `bars.daily` (bars.py:306, a line's whole daily history) at 18:36 and 20:52 while keeper rounds queued
      behind it. Reproduce first (A2): name, from the code, what the greenkeeper holds open across lines. Then each
      line's read and write ends before the next line's begins, so a writer waits at most one line, never a pass.
      Never a longer timeout. Model: opus.
      {id: data-greenkeeper-line-at-a-time; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_greenkeeper_pass_never_holds_the_long_database_between_lines}
- [x] **A greenkeeper pass ends inside its limit on the long database** (O359, coordinator 819 Tue 8 Dec 05:1x; pattern
      11 and 26: data-greenkeeper-line-at-a-time ticked #3588, yet the greenkeeper still died at 3,300 s in `bars._read`
      at 23:40, 02:29 and 04:18). Found from the code: `history_write._held` reads a line's WHOLE daily history through
      `bars.daily` for every roll and keeps only the days since its start, so each line's read grows with its years.
      Profile one pass from outside the repository first (A2); then each read asks the store for the days it needs
      only. Never a longer timeout. Model: opus. Gate, written first: a long-database-sized fixture line's roll reads
      only the bars from its start, counted at the store's door (no wall clock)
      Done in #3648 (1b53f456): its check passes on main (coordinator 821, Tue 8 Dec 06:3x, run on origin/main). Proof live: 24 h with no 'greenkeeper FAILED: no end'.
      {id: data-greenkeeper-reads-its-days; files: desk/history_write.py, desk/bars.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_greenkeeper_roll_reads_only_the_days_since_its_start}
- [x] A bar rolled up that differs from the bar held for its moment is a finding said once, never a
      FAULT every five minutes: QQQ's 5m bar of 27 Nov 17:55 UTC (the US half day's last bar; IBKR's own
      close 650.76, rolled from its five 1m bars 650.75) was raised by the keeper's roll-up round every
      run from 06:15 on 30 Nov (done in #2783; check moved to the test #2783 extended, coordinator 499). The held IBKR bar stays and no tolerance is loosened (pattern 13: a
      general rule pinned by a fixture row, never tuned on the live line) (DQ-12)
      {id: data-clash-said-once; files: desk/history_write.py, desk/keeper.py, tests/unit/test_history_write.py, tests/unit/test_keeper*.py; check: tests/unit/test_keeper_roll.py::test_a_round_writes_the_hour_the_five_minute_bars_complete_and_no_partial_span}
- [x] **First, by his ruling of 13 November:** SPY, QQQ and GLD leave the twenty for their
      UK-listed twins an ISA can hold: VUAG (S&P 500), EQQQ (Nasdaq 100) and IDTL (US
      Treasuries 20+ years), each on the London venue; every line carries an ISA and
      retail-buyable flag; the "simply holding the market" yardstick re-pointed (UNI-09)
      (built in #85: the three twins, both flags, yardstick VUAG, GLD out; remains: SPY and QQQ
      leave the master once GRID's and RUNGS's tests stop naming them (the requests to GRID and RUNGS);
      IB1T is not ISA-holdable, for the operator)
      Remains (#640): SPY and QQQ leave LINES only when the callers outside the claim read `lines.REFERENCE`
      (the requests to GRID, RUNGS and MONEY) and the tests name lines that stay; they are kept as price references (#455, #543)
      Settled (coordinator 54, 22 Nov: not his: his 13 November ruling is that SPY and QQQ leave the twenty traded lines; kept only as price references in `lines.REFERENCE`, never traded, they honour it; remains: the callers outside the claim read `lines.REFERENCE` and the tests name lines that stay)
      Waits for the three requests to GRID, RUNGS and MONEY (STATUS) to read `lines.REFERENCE`; their ids are two-digit, which the requirements guard refuses in a box, so the wait is dated and the next scribe moves it to the request when it lands. Not the operator's (coordinator 54, 22 Nov).
      {id: data-isa-twins; files: desk/lines.py, tests/unit/test_lines.py, tests/unit/test_lab_universe.py; after: rungs-epon-first, data-stamp-duty; check: tests/unit/test_lines.py::test_spy_and_qqq_are_price_references_never_traded_lines}
- [x] A home for the research store on his PC, refreshed nightly, a ticker that left a list
      cleared out, and the day and list it reflects written beside it
      {id: data-research-home; files: lab/universe.py, tests/unit/test_lab_universe*.py; after: data-parked-fifth}
- [x] The hot bars' first source is the broker: he already pays for IBKR's market data, so
      the five-minute keeper reads live bars through IB Gateway's paper port, read-only, and
      the free archive is the second source and the check on it; first prove, read-only,
      that the paper account sees his live data and not the delayed kind, and if it does
      not, say which setting he must turn on (DAT-02, DAT-07)
      Built: the broker's daily bars first at the one writer (#517, #521), the keeper asks it for lines the
      archive lacks (#701), one-minute bars from IBKR (#629). Remains: a bar's own source label (a request to MONEY)
      Proved 19 Nov (#903): the paper Gateway serves live, not delayed, bars. Remains: a bar's own source label (MONEY's, #844).
      {id: data-broker-bars; files: desk/keeper.py, tests/unit/test_keeper*.py; after: data-keeper-receipts; waits: R-DATA-9}
- [x] **An ingest that cannot pile up, by construction:** one slot per ticker per minute, so a
      round never holds more than its tickers; a late round is replaced by the next, and its
      gap goes to a bounded backfill list; writes are upserts on ticker, bar size and time, so
      a retry never duplicates; each round's lag, size and refusals recorded and alerted on.
      Finished months of intraday history are sealed into compressed files for the lab to
      read, when a benchmark shows SQLite slowing (DAT-07, DQ-12)
      Verified on main (#915): slots, upserts, parked list, receipts. Remains: sealing into compressed files, only if the benchmark ever reds.
      {id: data-ingest; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py; after: data-keeper-receipts}
- [x] **Two databases, both owned by the one store** (his ruling, 14 November), in the desk's
      data folder, never in this public repository: `market_history.db`, long-term, every timeframe
      from an hour up plus all imported intraday history; and `market_live.db`, live 1-minute
      bars for the twenty lines and a watchlist of up to 100 within his IBKR line allowance.
      The hot keeper runs every minute in each venue's hours, IBKR first, with the free
      archive as a check; each night the day's live bars roll into `market_history.db`. Every useful
      store on C: (`kestrel2_notes\data_register.md`, tagged IMPORT) is consolidated into
      `market_history.db`, each source marked verified there. One consistent snapshot of both
      databases and the ledger is written each night for his own backup to carry (DAT-11,
      DQ-12, DQ-05)
      Built: the two databases (#442, #510), the keeper and reference series on them (#486, #524), the
      imports of Stooq, ibkr_store and mark_the_trend daily, hourly and 15/30-minute rows (#527-#566), the
      history pull and its writer (#636, #674), pages back and keeps the line's currency (#710, #725). Remains: the rest of R-RUNNER-10 (5-minute parquet, market.db,
      bars.db, per-source counts), paging back (R-RUNNER-216; #739: pull asks only 1m-30m and 1d; remains rollup of 1h, 4h, 1wk (#1243 15m/30m from 5m; #1301, #1305 2m/5m/10m from 1m; remains the monitor's filler writing them)
      into the history database as rollup:<from>; #780: a rolled bar differing from a held one is a FAULT line on stderr; #797: `python -m desk.quality` audits, backfills and re-audits the daily timeframe; remains the other timeframes, market_live.db, local Stooq and rollup sources, the runner job; #930: backfill.fill takes one ordered source list, the rollup step needs Source.ROLLUP_5M in desk/bars_schema.py, outside the box's claim; #935: the audit counts a closed session of today), the long database for daily and up
      Re-carded (coordinator 54, 22 Nov: claim scope, not his: the claim now holds desk/bars_schema.py, which the rollup step's Source.ROLLUP_5M needs; inside the desk/ ceiling)
      Remainder (runner ops 106, 23 Nov, coordinator 103's D1: the rollups and both audits are on main, #1832; the runner reads the alarm every 5 min since runner c2dd0be): the five-minute parquet, market.db and bars.db imported with per-source counts, in `lab/headstart.py`, now claimed
      Met (#2143, 23 Nov, read-only on market_history.db): every market.db and bars.db row is in the history database bar 156 the store refused on entry; per-source counts in #2143; no importer built; ticked on #2143's evidence
      {id: data-two-stores; files: desk/coverage.py, desk/history_write.py, desk/quality.py, tests/unit/test_coverage.py, tests/unit/test_history_write.py, tests/unit/test_quality.py, desk/bars.py, tests/unit/test_bars*.py, desk/keeper.py, tests/unit/test_keeper*.py, desk/bars_schema.py, lab/headstart.py, tests/unit/test_lab_headstart.py; after: data-ingest}
- [x] **THE DATA MONITOR, FIRST (his priority, 22 Nov: "data quality needs to be top priority"; "the data monitor
      should always be running"):** measured 22 Nov 09:4x, both databases: daily 1,083 of 1,084 lines fresh and
      five-minute 43 of 44, but every other span stale: 1h 0 of 1,074 (newest 23 Oct), 4h 0 of 546 (29 Jul), 1wk
      none, live 15m/30m/1m 4 of 2,097. `desk.quality` audits the daily span alone, once a night, weekdays.
      It becomes the one monitor: every database x span (5m, 15m, 30m, 1h, 4h, 1d, 1wk) x line judged against the
      venue calendar's last ended session, each gap filled (IBKR, then Yahoo named, then rollup), audited again, and
      one line printed: `data quality: <fresh>% fresh, <faults> faults, <gaps> gaps, worst <db/span/line>`
      Named HOVER (a kestrel hovers over the field watching). His 22 Nov 09:5x terms: HOVER checks every 5
      minutes, 7 days, as plain code that spends no tokens; green means no action. Only red wakes a model,
      cheapest first: Haiku reads the fault and names its kind, Sonnet fixes a kind already seen, Opus only a
      new kind. Every hour a Telegram table: both databases x every span (1m to 1wk), % fresh, faults, gaps.
      And an alarm that tells only of change (his 22 Nov ~10:00): the first red check sends one Telegram
      naming the database, span, line and why; while red, one reminder every 30 minutes; the first green
      check after it sends one "back to green, red for <minutes>" and the alarm falls silent
      The golden lines are always green or the table says why: SPY and QQQ, with VUAG (LSE) standing in for SPY
      and IITU (LSE) for QQQ, in both databases at every span (measured 09:5x: all four present, daily and
      five-minute fresh, other spans stale like the rest; VUAG has no 15m, 30m, 1m or 4h). Daily bars are read
      from ONE store: the ladder's daily files miss SPY 2022-09-28 that market_history.db holds
      wire: a runner job every 5 minutes, 7 days, and the hourly Telegram table; gate: a contract test where a
      planted stale span, missing day and stale golden line each turn the line red, and the alarm sends red once and green once
      Built (#1654): `desk.quality.hover` (freshness line, exit 0/1) and `alarm` (red once, 30-minute reminder, one green). Also built (#1658, #1689): the monitor reads the archive's six-hour outage alarm; `hover` keeps its alarm state in hover_alarm.json and prints `SEND: <message>` (the runner's line, via `announce`) when it speaks (#1736, #1769, #1782), and `table` gives the per-span line for the hourly report; #1699 adds `register` (a report, not a red); #1809 reds a missing day inside a golden line's history (golden lines only); #1832 judges both databases (market_history.db and market_live.db), the worst cell naming its database, a missing database fails loudly (history reads red on stale spans until gap filling exists). Also #1850: `table` covers both databases (one table, db-prefixed rows, each database's register); #1860: the worst cell names a golden line's fault first. Also #2285: `quality.fill_cells` asks broker first, archives behind, for each empty intraday cell; the real pull adapters (desk/history.py, desk/archive.py) are not yet passed from `__main__`. Left: the 5-minute runner job posting SEND lines and the hourly table to Telegram (runner; see STATUS), the Haiku/Sonnet/Opus escalation (#2258: `quality.escalate` names the model per red kind, Opus for a kind never seen, Sonnet for one seen; no caller yet, and Haiku's naming of the kind is open); gap filling for 15m-1wk and the two-store daily read are done. #2201: the one line also names each stale span (held but behind, e.g. "stale spans live/1h"; never-held spans stay counted as gaps). #2144: the hourly table also carries one row per database naming each red golden cell and why (SPY, QQQ, VUAG, IITU).
      Built (#2438, #2439, #2461): `archive.five_pull` answers 5m, 15m, 30m and London 1h cells for `fill_cells` (bars still forming never written); a US 1h cell is refused with its reason (archive hour starts at :30, the store's mark is the UTC hour). Built (#2552): `history.recent`, the broker's finished 1m-30m bars, passed first to `fill_cells` by `python -m desk.quality` (1h, 4h, 1wk, daily rolled locally, never asked). Built (#2575, #2578, #2585): `quality.watch` keeps the red kinds seen in hover_alarm.json and the first red message ends "(wakes opus: <kind>)" or "(wakes sonnet: <kind>)" (the escalation's caller; no Haiku call, `kind()` is plain code); `fill_cells` also fills a stale intraday cell, and the box's check test now exists; a missing SPY day turns `hover` red. The monitor already rolls 1h/4h/1wk up (`history_write.roll`). Left: runner 5-minute job and hourly table (runner).
      (coordinator 557, Fri 4 Dec: its old check passed on main, so the runner never handed it out; re-cut to the next
      remaining step, DATA's own: the US 1h anchor decided by rule in DECISIONS with its Check:, then the two-store daily
      read; the 5-minute job and hourly table are the runner's)
      (coordinator 581, Fri 4 Dec, re-cut after 4 endings without a tick, the last BLOCKED on the ladder's daily read:
      DECIDED, the US 1h anchor: the archive never writes a US hour (it starts one at :30, the store marks the UTC
      hour; refused in its words, tests/unit/test_archive.py's intraday pull test); a US 1h cell is filled only by
      rolling its twelve five-minute bars. The two-store daily read is MET on main: the ladder's daily read (its lab module) reads
      market_history.db alone through desk.bars.daily (#2853, #3132), so no lab/ step is left. What is left, DATA's
      own: the ruling in DATA's part of docs/DECISIONS.md with its Check:, and the check below, written first: a
      stale US 1h cell, the archive planted to answer, is filled from its five-minute bars and the archive is never
      asked for it. Model: sonnet)
      Done (#3223): a US 1h cell is rolled, never pulled. Left to the runner: the 5-minute job and hourly table; the Haiku escalation caller.
      {id: data-monitor; files: desk/quality.py, tests/unit/test_quality.py, desk/archive.py, tests/unit/test_archive.py, desk/history.py, tests/unit/test_history.py, desk/bars.py, desk/spans.py, tests/unit/test_bars*.py, tests/unit/test_spans.py, docs/DECISIONS.md; check: tests/unit/test_quality.py::test_a_us_hour_cell_is_rolled_from_its_five_minute_bars_never_asked_of_the_archive}
- [x] Derived spans rolled, never fetched: 15m, 30m, 1h and 4h rolled from five-minute bars and 1wk from daily,
      into the history database as `rollup:<from>` on every keeper round, so they are as fresh as their base;
      a rolled bar that differs from a held one is a FAULT, never a silent overwrite (canon B3)
      wire: every keeper round; gate: a rolled hour equals its twelve five-minute bars, and a differing held bar is a FAULT
      Built (#2083, #2129): the keeper's five-minute round rolls each line's five-minute and daily bars up, and tells a rolled bar that differs from a held one as a FAULT line every round. Pinned (#2171): a rolled hour equals its twelve five-minute bars; a keeper round leaves the 15m, 30m and 1h spans ending at the base's newest bar. Remains: data-hover's (data-monitor's, desk/quality.py), the line showing the history database's 15m, 30m, 1h, 4h and 1wk fresh
      {id: data-rollup-hot; files: desk/rollup.py, desk/keeper.py, desk/history_write.py, tests/unit/test_rollup.py, tests/unit/test_keeper*.py, tests/unit/test_history_write.py}
- [x] Every line's newest daily bar comes from IBKR when the broker answered that day (his 'IBKR always primary';
      coordinator 165, 23 Nov 21:4x): the data table says 'sources: archive 22' in both stores, so every newest daily
      bar is the free archive's though IBKR-first is ticked. The session first names the mechanism (the keeper's room
      per call, the writer's order between sources, or a failed ask passed over silently) and fixes it where the wrong
      source wins, never by a second path
      wire: every keeper round; gate: a line whose newest daily bar is the archive's while the broker fake answered that day fails the keeper's contract test
      Built (#2172): the keeper writes the bars equal to the broker's answer in a second round as IBKR; a held bar is not rewritten.
      {id: data-ibkr-daily-newest; files: desk/keeper.py, desk/bars.py, tests/unit/test_keeper*.py, tests/unit/test_bars*.py; after: data-rollup-hot}
- [x] The history database keeps the live day's five-minute and one-minute bars from every keeper round, not once at
      21:30, so research and the monitor read them as fresh as the live store
      wire: every keeper round; gate: a round over a planted live store leaves its newest five-minute bar in the history database
      Built (#2208): every keeper round copies the live day's one- and five-minute bars (sources kept) into the history database after the fast five-minute round, silent in `keep`; the `--live` one-minute round does not copy by itself, the next five-minute round does. Also (O12, 27 Nov): the copy carries the 15m and 30m bars too, so the history database's quarter and half hours are as fresh as the live store's (42 hover cells, IITU/15m among them).
      {id: data-history-fine; files: desk/keeper.py, desk/keeper_live.py, tests/unit/test_keeper*.py; after: data-ibkr-daily-newest}
- [x] The history pull paces by bar size (coordinator 165, 23 Nov 21:4x): IBKR's sixty-requests-in-ten-minutes limit binds
      only bars of thirty seconds and under; one-minute and longer bars are held back only by open requests, so the
      pull asks them as fast as the broker answers, and slows only where the broker says pacing
      wire: the history pull; gate: a planted pull of one-minute and daily asks is never held by the small-bar count, and a planted pacing refusal still slows it
      Built (#2191): no wait between asks; only a refusal naming pacing slows the pull.
      {id: data-history-pacing; files: desk/history.py, tests/unit/test_history*.py; after: data-rollup-hot}
- [x] No missing trading day: a line's gap on a day its venue traded (SPY 2022-09-28, ISF 2012-05-28 among
      6,788 market FAULTs in the ladder) is filled from IBKR, then Yahoo, or the one calendar names it a
      holiday; a line's audit lists no unnamed gap
      wire: HOVER's filler; gate: SPY's 2022-09-28 planted missing is filled, and a named holiday stays empty
      Built (#3232): the filler skips a day the one calendar names shut.
      {id: data-no-missing-day; files: desk/backfill.py, desk/venues.py, tests/unit/test_backfill.py, tests/unit/test_venues*.py; after: data-monitor; check: tests/unit/test_backfill.py::test_a_planted_missing_traded_day_is_filled_and_a_named_holiday_stays_empty}
- [x] One silent broker step never stops the quality job (coordinator 523, 4 Dec; failure pattern 20): on 3 Dec
      23:18 the nightly job died after 18 minutes on one gateway step that gave no answer in 30 s
      (`TimeoutError`), so no gap was filled and no audit was written. The broker's ask for one line's day
      answers a gateway that does not reply as that day's refusal, in words naming the line, the day and the
      wait, and the next source (local Stooq, then the archive) is asked; no retry, no longer wait. Gate,
      written first: a planted broker that times out on one line's day, beside a second line it answers,
      leaves the first named and filled from the next source, and the second filled from the broker. The churn
      guard holds a third fix to desk/backfill.py (#612, #630) until docs/FAILURE_PATTERNS.md names it: add it
      to pattern 15's twins (the broker's answers met one live fault at a time: pence, then silence), one line
      {id: data-quality-broker-silence; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it}
- [x] One pounds-per-dollar history back to the earliest bar held, so no fold reads FAULT for a missing rate
      (about 5,300 in the ladder); conversion stays in its one place
      Source (his ruling 22 Nov ~10:05, free data only): FRED's DEXUSUK daily series (US dollars to one pound),
      fetched with the FRED key handed to the job by the runner's session environment alone, stored in
      market_history.db as a reference series beside the bars, through the one writer and its checks
      wire: the nightly research refresh and HOVER's filler; gate: a fold whose rate was missing reads it
      from the stored series, and a planted missing day is a named gap, never a FAULT
      Built (#1774, #1790): the nightly refresh fetches FRED's DEXUSUK (keyless) through the one writer (Source.FED_NOON) and names the pound's sessions with no rate. Built (#1902, #1910): `python -m desk.backfill POUND` fills the sessions with no rate from FRED's DEXUSUK (Source.FED_NOON, unjudged, one writer); a day the Fed gives none is named on stderr, exit 1. The ladder's half is RUNGS's own (rungs-pound-gap); lab/universe_history should import the FRED URL from desk/backfill (one home) box, rungs-pound-gap
      {id: data-pound-history; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py, lab/universe.py, tests/unit/test_lab_universe*.py, desk/backfill.py, tests/unit/test_backfill.py}
- [x] **Data in tiers, for 4,000+ tickers** (research of 14 November, kept in the notes
      folder as `data_stack_2026-11-14.md`). Tier A: held, signalled and watched names, live
      1-minute from IBKR within his line allowance (100 now). Tier B: US breadth at 1 minute
      from one vendor feed, bought only when a strategy needs it, after the A-GATE. Tier C:
      every ticker daily. Each tier's source sits behind one adapter, so a vendor can change
      without touching a strategy. London breadth beyond IBKR's lines runs at 5 or 15
      minutes. A name moves between tiers as it gains or loses a signal or position (DAT-01,
      DAT-05)
      Open, not this box (#2932, check named): the keeper reading placements and the Tier B vendor feed, both after the A-GATE.
      Built (#2267): `desk/tiers.py`: Tier A held, signalled, watched names at 1 minute from the broker up to the 100-line allowance (an over-allowance London name at 15 minutes), Tier B vendor not bought (NotImplementedError, never a fill), Tier C daily from the archive; each tier's source one Feed. Left for after the A-GATE: the keeper reading placements, the Tier B vendor feed.
      Check named and passing (#2932). Remains, after the A-GATE: the keeper reading placements and the Tier B vendor feed.
      {id: data-tiers; files: desk/tiers.py, tests/unit/test_tiers.py; after: data-two-stores, money-epon-room; check: tests/unit/test_tiers.py::test_a_line_moves_tier_as_it_gains_or_loses_a_signal}
- [x] The calendars carried past 2027, before 2027 ends
      {id: data-calendar-years; files: desk/venues.py, tests/unit/test_venues*.py}
- [x] Deep history: daily bars back to 2000 wherever the archive has them, the calendars
      carried back first; the old desk's Stooq store used only as a head start, every bar
      re-checked on entry (DAT-03, BT-09)
      Built: the calendar reaches 1993 (#594), the archive is spared (#637, #665, #668, #685). Remains: the
      bars before 2010 through the head start, once its remains (data-headstart) are met
      Built (#691): `archive.SINCE` is 1 January 2000, so the keeper's next daily round asks 2000-2009.
      Checked on main (#1101): venues.SESSION_YEARS 1993-2029, archive.SINCE 2000-01-01; nothing left to build.
      Built (#841): venues.KNOWN split into HOURS_YEARS and SESSION_YEARS, the store keeps bars from 2000, five real moves recorded. Remains: the first keeper round to fill 2000-2009 for all twenty lines and read any park. (coordinator 54, 22 Nov: not his: the keeper round is a runner job)
      Earlier (#819, #821, #822): the old Stooq store holds nothing before the archive's first bar, so no head start is left to write. `desk/store.py:152` and `desk/bars_parts.py:24` read `venues.KNOWN` (hours years, 2010-2029) as the sessions years (`venues.SESSION_YEARS`, 1993-2029), so every bar before 2010 is dropped; the US calendar's 2000-2009 sessions are pinned (#819). One session claiming desk/venues.py, store.py, bars_parts.py, lines.py and their tests: split KNOWN, point store at the sessions years, record five real moves in `real_moves` (AAPL 2000-09-29; NVDA 2000-04-05, 2004-08-06; AMD 2008-09-29, -30; confirm each on the archive's bars), then `python -m lab.headstart_days` and the keeper fill 2000-2009
      Met (runner ops 106, 23 Nov, read on market_history.db): the keeper's rounds hold 2000-2009 daily bars for 820 of 1,084 lines (559 US, 261 LSE): AAPL, NVDA, AMD, SPY, QQQ 2,515 bars each from 3 Jan 2000; lines listed later (ISF 2009, VUSA, 3LGO) start at their listing
      {id: data-deep-history; files: desk/bars_parts.py, desk/store.py, tests/unit/test_bars*.py, tests/unit/test_store*.py, desk/venues.py, tests/unit/test_venues*.py, lab/headstart.py, tests/unit/test_lab_headstart.py, desk/archive.py, tests/unit/test_archive*.py; after: data-calendar-years, data-polite}
- [x] A frozen feed: a week of one bar repeated is dropped and parks a recent line
- [x] A suspension recorded on its line is no gap
- [x] A one-day crash is kept and parks until recorded; only a hundredfold bar is a wrong unit
- [ ] The old stores consolidated, never lost: once the one store holds their bars, verified by
      counts and checksums per ticker and timeframe and by one restore drill, the originals
      are deleted from C: with his explicit yes, asked then (never copied to E:, his backup
      drive). His mark_the_trend programs are retired (his word, 14 November), so
      `C:\mtt_cache` is treated like the other stores (DQ-05, OPS-07)
      Built (#2205): `python -m lab.headstart check` sets each IMPORT-tagged old store beside the one store per ticker (five-minute bars: counts, price checksum at shared moments, first missing moments named) and drills a restore on a scratch copy; nothing written or deleted. Daily rows compared too (#2274, `compare_days`). Hourly bars compared too (#2317). Remains: the real run's output; deletion waits on his yes, asked once both pass
      Built (#2408): `lab.headstart check` ends with a verdict per old store, 'deletable on his yes' only when every five-minute, daily and hourly comparison matched, something was compared, and the restore drill read back clean; else 'KEEP: not proven'. Remains: the real run on the PC, then his yes.
      {id: data-consolidated; waits: operator; files: lab/headstart.py, tests/unit/test_lab_headstart.py; after: data-deep-history, data-two-stores; check: tests/unit/test_lab_headstart.py::test_an_old_store_is_named_deletable_only_once_counts_checksums_and_the_drill_pass}
- [x] 2MU's five real moves recorded from a second source, or its reason confirmed
      {id: data-2mu; files: desk/lines.py, tests/unit/test_lines.py, desk/store.py, tests/unit/test_store.py}
- [x] 5QQQ's consolidation of 22 August 2024 handled, or its reason confirmed
      {id: data-5qqq; files: desk/lines.py, tests/unit/test_lines.py, desk/store.py, tests/unit/test_store.py; after: data-2mu}
- [x] SGLN's garbled weeks of 2011 handled, or its reason confirmed
      {id: data-sgln; files: desk/lines.py, tests/unit/test_lines.py, desk/store.py, tests/unit/test_store.py; after: data-5qqq}
- [x] 3LGO's missing history, and a rule for when enough has gathered
      {id: data-3lgo; files: desk/lines.py, tests/unit/test_lines.py, desk/store.py, tests/unit/test_store.py; after: data-sgln}
- [x] A stretched bar's changes recorded beside it
      {id: data-stretched; files: desk/store.py, tests/unit/test_store.py; after: data-3lgo}
- [x] A line's bars and its fault record written together, so a crash cannot part them
      Built (#832, #1210): one CSV per line, fault rows in a `fault` column, swapped in with one replace. Older stores keep an orphan `*.faults.csv` until the next nightly prepare. (coordinator 54, 22 Nov: not his: nothing here needs money, a credential, spend, a guard loosened or his machine's settings)
      {id: data-written-together; files: desk/store.py, tests/unit/test_store.py; after: data-stretched}
- [x] A pence history the archive calls pounds caught
      Built (#630, #725): every pull reaches the store through `history_write.keeper`, which turns pence to pounds once on entry; `history.run` and `pull` hand out the broker's unit by design (#1065)
      {id: data-pence; files: desk/store.py, tests/unit/test_store.py; after: data-written-together}
- [x] The full research universe, 5,000 and more, once the grid's first pass works
      Built (#1788): 1,066 lines after the S&P 400 and 600 (docstring corrected, #1814). Left at the time: the Russell 1000/2000 lists from a published source, added in lab/universe.py once the grid's first pass runs clean (grid-week showed 2,810 cells failing an hour on 22 Nov); no ticker is written from memory.
      Done in #2605: IHG corrected to the London pound line; IAD and JMGI retired (broker names neither). Left at the time: IHG resolving at the broker, seen at the next greenkeeper pass.
      Done in #3158: RUSSELL adds 1,481 US lines from iShares' IWB/IWM holdings (3 Dec 2026), the research list 3,541. Left at the time: the broker's answer for each new line (greenkeeper); the 5,000 target is not reached.
      (coordinator, Wed 9 Dec 07:xx: ticked: its check (the Russell 1000 and 2000 from iShares' holdings) landed in #3158; the 5,000 target and each new line's broker answer are under DATA's found, not fixed.)
      {id: data-full-universe; files: lab/universe.py, tests/unit/test_lab_universe*.py; after: data-research-home; check: tests/unit/test_lab_universe.py::test_the_universe_holds_the_russell_1000_and_2000_from_a_published_list}
- [x] Every research line is one the broker can name
      The broker answers "No security definition" for three research lines (IAD, IHG, JMGI; 29 Nov), so their
      missing days are never asked and the ladder leaves those lines out of every set (coordinator 356, O142).
      Each such line is corrected from a published source (its venue, currency or present name) or retired with
      its reason, so no line stays out of the sets by our own mistake; no ticker is written from memory.
      {id: data-unlisted-lines; files: lab/universe.py, tests/unit/test_lab_universe*.py; check: tests/unit/test_lab_universe.py::test_a_line_the_broker_cannot_name_is_corrected_or_retired_with_its_reason}
- [x] Each line's UK tax a fact on the line, from one table of two rates: nil for a fund or
      an exchange-traded product, stamp duty for a UK share; the twenty lines each state nil,
      and one London line of the rehearsal data pays it (R-MONEY-1)
- [x] The window before mid-April 2010 prepared (#1883: SESSION_YEARS 1993-2029 pinned; a five-minute bar before 2010 is refused by name, hours stay 2010-2029)
      {id: data-pre-2010; files: lab/headstart.py, tests/unit/test_lab_headstart.py; after: data-deep-history}
- [x] Coverage and quality measured: history at least twice the longest lookback for every
      line, five years by the A-GATE; a quality score per line and desk-wide, and a cap on
      the share of lines parked (DAT-03, DQ-01)
      Built (#795): `desk/coverage.py`, pure and tested. Built (#1037): `quality.monitor` feeds it the store's real counts and the parked list, prints "coverage 0.xx", and goes red past 10% of lines parked. Built (#1059): `coverage.LOOKBACK` reads the grid's longest setting from SWEEPS (a line needs 500 sessions). Built (#3770, 8 Dec): the second-source part, a line short at the broker covered from the second source's filled days
      {id: data-coverage-second; files: desk/coverage.py, tests/unit/test_coverage*.py; after: data-second-source; check: tests/unit/test_coverage.py::test_a_line_short_in_the_store_is_covered_from_the_second_source}
- [x] A second source: a gap filled and a failing feed replaced from a ranked second
      source, with a staleness alarm and a register of sources; the twenty lines' bars
      checked against the broker's price of record each day once PAPER connects (DQ-03,
      DAT-07, DAT-01, DAT-02)
      Built (#1658, #1699): the staleness alarm is read by the monitor; `quality.register` names each line's newest-bar source (a report, not a red). Built (#1826): `quality.against_record(path, line, record)` reds a close more than store.AGREE (2%) from the broker's, or a missing day; `quality.check_records` and `python -m desk.quality record` ask the broker for each line's last ended session and judge it (#1834; kept in quality.py, not the monitor, to dial the broker once). Left at the time: the runner scheduling `record` daily after the close, PAPER answering with broker bars for the twenty lines (a request to PAPER in STATUS), a ranked second source beyond the three.
      (coordinator, Wed 9 Dec 07:xx: ticked: #3766 landed its check; scheduling `record` (DATA's request 74) and the broker's daily bars (DATA's request 73) are their own requests; a source beyond the three is under DATA's found, not fixed.)
      {id: data-second-source; files: desk/archive.py, tests/unit/test_archive*.py, desk/quality.py, tests/unit/test_quality*.py; after: data-polite; check: tests/unit/test_quality.py::test_a_failing_feed_is_replaced_from_the_ranked_second_source}
- [x] The broker's replaced days are found by key, never by walking every correction (O367, Fable audit 8 Dec: desk/bars.py
      OFF_IBKR, run by moved_off for each daily cell, walks the whole 164,484-row `correction` table, no key or index, twice
      a line: it kills the keeper at 240 s in trading hours, data-hover, and the greenkeeper's last share()). Root: an index
      on correction's lookup columns, made once by the store's one writer; the query plan reads it, never SCAN.
      {id: data-correction-index; after: data-roll-from-lacking; files: desk/bars_schema.py, desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_the_broker_replaced_days_are_read_by_the_corrections_index_never_a_scan}
- [x] Dividends and corporate actions: total-return history for the ladder, the paper
      profit and the hold-the-market yardstick (UNI-07)
      DATA's part landed (#1659): `desk.bars.total_return(path, line)` returns a reference series' dividend-adjusted twin, any other line as held (the archive's twin, no new schema). Built (#3768, 8 Dec): total return keeps a dividend's payout and hides a split. Other lanes' part, DATA's requests 78, 79 and 80 in STATUS: the ladder, paper profit and yardstick call it (RUNGS, PAPER, MONEY files; filed in DATA's STATUS requests by runner ops 171, 23 Nov, after six empty runs; the runner holds the box on them); dividend events and a split table only if wanted.
      {id: data-dividends; files: desk/bars.py, tests/unit/test_bars*.py; check: tests/unit/test_bars.py::test_total_return_holds_dividend_events_and_splits}
- [x] A bar the broker sent and the same bar built from its minutes, split only by the session's closing price, is
      one finding, held once, never a fault every run (his Mon 30 Nov 07:5x "card it and wait for Thursday";
      coordinator 405; failure patterns 10 and 13): QQQ's five-minute bar of Fri 27 Nov 17:55 UTC, the last of the US
      half day, closes 650.76 at IBKR and 650.75 built from its five one-minute bars; the keeper has reported it
      every few minutes since, burying real faults. The broker's bar stands, and the bars built from either one keep
      one close for that moment. A general rule, never a tolerance widened or an exception for one line or date.
      Gate, written first: a fixture line whose closing bar splits by one tick between its broker bar and its minutes
      is reported once, its broker bar kept and the bars built above it agreeing; a split in open, high or low still faults.
      {id: data-close-split; files: desk/history_write.py, tests/unit/test_history_write.py; waits: 2026-12-03; check: tests/unit/test_history_write.py::test_a_split_in_the_sessions_closing_price_is_one_finding_and_the_brokers_bar_stands}
- [x] Survivorship: the research list taken as it stood on each past date, with the names
      that left it, or the bias measured and stated on every verdict (BT-09)
      Built (#1715, #1750): `Members.survived` and `members.bias(name, day)` give the stated line; not wired into verdicts (a request to RUNGS in STATUS). #1839: `members.bias` answers for every list (FTSE350 and ETFS state "past members not recorded, bias unmeasured", never raise). Left at the time: FTSE 350 and funds' past members. Waits for RUNGS printing the bias on verdicts (request in STATUS; the plan guard refuses two-digit ids here, so the wait stays a date).
      (coordinator, Wed 9 Dec 07:xx: ticked: #3785 landed its check (the FTSE 350's past members, the bias measured); funds' past members and the bias printed on verdicts (DATA's request 68) are under DATA's found, not fixed.)
      {id: data-survivorship; files: lab/members.py, tests/unit/test_lab_members*.py; check: tests/unit/test_lab_members.py::test_ftse350_past_members_are_recorded_and_the_bias_measured}
- [x] UK stamp duty and taxes confirmed line by line, in one table by instrument type
      (NS-05): the table is built, the five London funds confirmed, and every London line named a fund (exempt by
      regulation) or a note (nil as the law reads), #3155; its check passes on main 0f1e6cd5. What the session left
      waiting on him (contract notes, shares by name, Ireland's 1%) is the next box, outside EPON's gate (coordinator 579)
      {id: data-stamp-duty; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_every_london_line_has_its_confirmed_stamp_duty}
- [x] **Stamp duty seen on a contract note, shares by name, Ireland's 1%** (R-DATA-4, split from data-stamp-duty by
      coordinator 579, #3155's own Remains): the twelve London notes seen at nil on a broker contract note, the research
      list's London shares each named with its 0.5%, and Ireland's 1%. Gate, written first: a London share and an Irish
      line with no named duty are refused by the table's test
      (coordinator 837, 8 Dec: the wait lifted by his 8 Dec 'nothing waits on a person': no hard line here; the rates are
      the law's, the notes the paper account's)
      {id: data-stamp-duty-named; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_every_london_share_and_irish_line_has_its_duty_by_name}
- [ ] UK stamp duty's default removed, so a line with no confirmed duty is refused by name, never priced at a
      guess (R-DATA-5): step 1 names every caller that reads the default, one card per module group
      {id: data-stamp-duty-default; files: desk/lines.py, tests/unit/test_lines.py; after: data-stamp-duty; check: tests/unit/test_lines.py::test_a_london_line_with_no_confirmed_stamp_duty_is_refused_by_name}
- [x] Leveraged-product lifecycle watched: an issuer's closure, a compulsory redemption or
      an ISA eligibility change on any line held or researched raises an alert (BIC-11)
      {id: data-lifecycle; files: desk/lifecycle.py, tests/unit/test_lifecycle.py; after: data-isa-twins; check: tests/unit/test_lifecycle.py::test_an_issuer_closure_on_a_held_line_raises_an_alert}
- [x] Disk watched; old research files roll off by rule (OPS-07)
      Built (#1098, #1107, #2122): `python -m desk.quality` goes red under 10% free on the store's drive; `quality.rolloff(old, kept)` / `python -m desk.quality rolloff <folder>` deletes only a file whose same-named copy in the store matches byte for byte; every other file is listed for his yes. The rest was carved out (coordinator 173): the job calling rolloff on red is runner work; the row-check is the box below.
      {id: data-disk-rolloff; files: desk/quality.py, tests/unit/test_quality*.py}
- [x] Old research files with no byte twin in the store are checked row by row against market.db before any
      roll-off (carved from data-disk-rolloff, coordinator 173): a file whose every row the store holds is listed
      as safe to roll; any other is kept and named. Deletion beyond byte twins keeps his wait. Gate, written
      first: a file with no byte twin whose rows the store holds is listed safe; one with a row the store lacks
      is kept and named
      Built (#2297, R-RUNNER-523): `quality.rolloff_rows` lists a CSV of daily bars whose rows the store holds as safe to roll, any other file kept; parquet stores always kept. `quality rolloff-rows <folder>` writes the list to `rolloff_rows.json` in the data home (#2409); its check verified on main bbe8c837 by coordinator 281. The runner job that reads it is runner work, outside this repository.
      Built (#2409): the command writes `rolloff_rows.json` atomically; remains: the runner job that calls it.
      {id: data-rolloff-rows; files: desk/quality.py, tests/unit/test_quality*.py; after: data-disk-rolloff; check: tests/unit/test_quality.py::test_rolloff_rows_writes_its_list_where_the_runner_job_reads_it}
- [x] **IBKR's capacity, no new spend, 10% kept spare** (research of 14 November,
      `free_data_2026-11-14.md` in the notes folder): 90 tickers streamed live, 1-minute bars
      built from quotes; polled 1-minute bars for 27 tickers every 5 minutes, 81 every 15 and
      324 hourly as the guaranteed floor, rising toward 270, 810 and 3,240 only as far as a
      measured ramp on the paper port allows (every request counted with its error codes;
      any pacing refusal halves the rate); daily bars for every ticker (DAT-01, DAT-05)
      (runner ops 112, 23 Nov: claim adds desk/keeper_live.py, where the polled rounds must use keeper.pace and count each request, for the lines beyond today's twenty (the master's part is carded apart, coordinator 555); two runs stopped on it, real_loop)
      Built (#1886): `keeper.pace` and the `POLLED` floor/ceiling table (a pacing refusal halves the rate, never below the floor; a clean round rises 25%, never above the ceiling); nothing calls it yet. Also (#1916): `keeper_live.polled_round` asks a rota's next `rate` lines for one-minute bars, counts requests and pacing refusals for `pace`; not yet in keeper.main (the rate must persist between runs). Left at the time: wire it into the polled 1-minute rounds in keeper_live.py with every request counted, the 90 streams and lines beyond twenty, the measured ramp on port 4002, daily bars for every ticker.
      Built (#2553): a polled round short of its rate (a venue shut) keeps the rate; only a whole round raises it, a pacing refusal still halves. Left at the time: lines beyond 27 (54 and 297 more verified instruments for the 15- and 60-minute floors; reference data to supply), the 90 streams, the measured ramp on port 4002, daily bars for every ticker. Built (#2307, #2321): the polled 5-minute round asks 27 lines (LINES plus five watch-only US names in `lines.WATCHED`, never traded) and each polled round opens its own gateway client id (227 to 229).
      NEXT, first (coordinator 423, Mon 30 Nov; his words 09:5x, "Please add the other ten into the zoo please", for
      AI3 3SMH SOX4 MUSK 3NVD 3AMD ICDU IUSU ICSU IESU, superseding his 29 Nov 12:4x "studied ... never traded"):
      each `STUDIED` line in the master records its ISA status from a cited source (the issuer's page or the
      broker's contract details, quoted with the date read; never guessed: a line that cannot be shown is marked
      unknown and named); `POLLED_LINES` takes the studied lines so their bars are hot; `keeper.POLLED`'s floors come
      from len(POLLED_LINES), not the hand-kept 27 (pattern 18). The old check (polled round counts every request)
      passes on main f64696fd. MONEY's money-zoo-his-ten trades the lines marked ISA. His words: docs/DECISIONS.md
      Also 3ANT (his Thu 3 Dec, "3ANT went up 43% today"): it joins `STUDIED`, cited the same way, and
      `universe.WATCHLIST`, so the keeper greens it and the hand signals (rungs-hand-door) read it Left at the time (#2920): cited ISA status per studied line (their ISA/retail stay unknown); 3ANT joined STUDIED and WATCHLIST (#2941, broker contract details 3 Dec); the seven Leverage Shares ETPs are cited ISA from issuer pages (#2958); retail unknown, the four iShares funds' ISA status unread (contract-details read on port 4002 or the factsheet); the 90 streams, the port-4002 ramp and daily bars for every ticker remain.
      (coordinator 549, Fri 4 Dec: set aside 5 endings holding the master's lines file, one of its 3 slots, so R-RUNGS-21 could not be carded;
      narrowed to the keeper's part (the 90 streams, the port-4002 ramp, daily bars for every ticker). The four iShares funds'
      ISA status is lines.py work and is carded again when a lines.py slot frees.)
      (coordinator 581, Fri 4 Dec, re-cut after 6 endings BLOCKED on its own id, the last 15:05: the 90 live streams
      and the port-4002 ramp cannot be built or measured in one session, so they are the box below, after EPON. This
      box's one step: its check, written first, pins that a polled round at its floor asks every line of
      POLLED_LINES, his ten studied lines among them (floors from len(POLLED_LINES), already on main). Model: haiku. Left at the time after #3283 (check passes, no product change): the 90 live streams, the port-4002 ramp, daily bars for every ticker (the box after EPON); the four iShares funds' ISA status)
      (coordinator 803, 7 Dec 20:4x: its keeper step is met, #3283; data-ibkr-streams no longer waits on it. Left
      open for the four iShares funds' ISA status, a lines.py card for the DATA book.)
      (coordinator, Wed 9 Dec 07:xx: ticked: its keeper step is met (#3283); the 90 streams, the port-4002 ramp and daily bars for every ticker are data-ibkr-streams; the four iShares funds' ISA status is under DATA's found, not fixed.)
      {id: data-ibkr-capacity; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/keeper_live.py; after: data-broker-bars; check: tests/unit/test_keeper_pace.py::test_a_polled_round_at_its_floor_asks_every_polled_line_his_ten_too}
- [x] **IBKR's 90 live streams and the measured ramp** (split from the box above, coordinator 581): 90 lines
      streamed live, 1-minute bars built from quotes, and the polled rates raised from their floors only as far as
      a ramp measured against the paper port (4002) allows, every request counted with its error codes; a pacing
      refusal halves the rate. Measured on a trading day, never guessed. Not on EPON's gate
      {id: data-ibkr-streams; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_ninety_streamed_lines_build_minute_bars_and_a_pacing_refusal_halves_the_ramp}
- [x] **The keeper's five-minute round and the minute round never share a gateway client id** (coordinator 785,
      Mon 7 Dec, a trading day): both open the paper gateway as `live.CLIENT` 226 (`keeper.keep` through
      `live.ibkr`, `keeper --live` through `live.minutes`), so when they overlap, or a minute round hangs on its
      socket, the other is refused '326: client id already in use': 08:03-09:05 London's five-minute round kept 0
      of 13 lines and keeper-live halted. Each job that talks to the gateway takes its own id from the one table in
      `desk/live.py` (beside 222-229), and a test reads every caller's id and refuses two alike. Model: sonnet.
      {id: data-keeper-own-client; files: desk/live.py, desk/keeper.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_every_job_that_talks_to_the_gateway_has_its_own_client_id}
- [x] **A free collector, started now, before anything uses it:** once a day, about 300 calls
      across the free tiers he already has, each response kept raw and timestamped: a US
      second opinion on every bar (Massive's whole-market daily), a third (Tiingo), a rotating
      London audit sample (Alpha Vantage and EODHD), US macro series and release dates (FRED,
      BLS, BEA, EIA), earnings calendars (Finnhub and Alpha Vantage, cross-checked), and news
      with timestamps (Finnhub, Marketaux, GNews). NewsAPI is not used: its free terms forbid
      it. History that free tiers do not keep cannot be bought back later (BIC-06, DAT-01)
      Built (#1663, #1712, #1728, #1752): EODHD, Alpha Vantage London sample, BLS, EIA, BEA (11 sources); the Alpha Vantage earnings CSV's own reader (#1791).
      (plan steward, 28 Nov, coordinator 277: NOT met: #1791 keeps both sources' dates but nothing compares them; the named check never existed, so check: names the test to write, red while two dates disagree unflagged)
      Built (#2426): the named check exists and passes: both vendors' earnings dates kept, agreeing on one date, an unheld ticker and a date past 14 days left out; 13 sources.
      Built (#2528): the check compares only the dates this run's vendors gave (not stored history); a disagreement is told on stderr, exit code unchanged.
      {id: data-collector; files: desk/collector.py, tests/unit/test_collector.py; after: data-polite; check: tests/unit/test_collector.py::test_earnings_dates_that_disagree_between_finnhub_and_alpha_vantage_are_flagged}
- [x] **Every hole in the research store's daily history listed by one rule** (R-RUNGS-40; his
      28 Nov: "if there are gaps then the greenkeeper process needs to backfill them all"): a
      session of a line's venue between its first and last bar with no bar and no suspension is
      a hole, judged once (`Line.holes`), read by the hover, the ladder's pre-flight and
      `history_bars.holes`, which lists every research line's holes for the greenkeeper (runner)
      to ask of IBKR through the one writer. Real store, 28 Nov: 32,856 holes on 470 lines
      (EPON's own pre-flight: 26,268 on 347).
      {id: data-history-holes; files: desk/lines.py, desk/quality.py, lab/market.py, lab/history_bars.py, tests/unit/test_quality.py, tests/unit/test_lab_history_bars.py; check: tests/unit/test_lab_history_bars.py::test_every_research_lines_old_holes_are_listed_by_the_preflights_own_rule}
- [x] **Market weather recorded before it acts:** realised-volatility sizing researched first,
      the one effect with strong published evidence; index trend and breadth from the desk's
      own bars next; VIX term structure, credit spreads and the yield curve recorded each day
      but acting only once each passes REG-07; news for event awareness, never a signal until
      proven (REG-01, REG-07, STR-20)
      Built (#2470): realised volatility (20-day std, `desk/weather.py`) recorded daily per line, nothing reads it. Still to build: VIX term structure, credit spreads, yield curve; news; the keeper calling record daily; each acting only after REG-07.
      (coordinator 557: re-cut to the next remaining step, index trend and breadth from the desk's own bars, recorded
      daily and read by nothing until REG-07; its old check passed on main)
      Built (#3284): the index trend and breadth check is named and green. Still to build: VIX term structure, credit spreads, yield curve; news; the keeper calling record daily; each acting only after REG-07.
      {id: data-weather; files: desk/weather.py, tests/unit/test_weather.py; after: data-tiers; check: tests/unit/test_weather.py::test_index_trend_and_breadth_are_recorded_each_day_from_the_desks_bars}
- [x] Daily Stooq reader into desk (card stooq-into-desk, R-RUNNER-419; design re-cut 3 Dec, docs/DECISIONS.md):
      desk/ stays on the standard library: lab/headstart_days.stooq_rows keeps the parquet read and hands a line's
      OK rows to desk/daily_local.py, which answers backfill's ask of one day (#2852; backfill.ordered's local
      source is #1356), pence scaled to pounds by the days held. manifest.toml is NOT widened. What remains: the
      nightly entry `python -m lab.headstart_days gaps` runs the quality monitor's gap fill with that local source
      (`desk.quality.monitor` takes an optional `local`; `quality.run(home, now, local)` is the one body of the
      quality job), its output line and exit code those of `python -m desk.quality`, so the job can be repointed;
      a line with no Stooq file is named, never a stop. Gate, written first: over a fixture store missing a
      London day the broker lacks and a fixture Stooq file in pence, the gaps entry writes that day in pounds
      through the one writer
      {id: stooq-into-desk; after: money-epon-room; files: desk/daily_local.py, lab/headstart_days.py, tests/unit/test_daily_local*.py, tests/fixtures/stooq/*, desk/quality.py, tests/unit/test_quality*.py, tests/unit/test_lab_headstart*.py; check: tests/unit/test_lab_headstart_days.py::test_the_nightly_gaps_entry_fills_a_broker_missing_london_day_from_local_stooq_in_pounds}
- [x] **The S&P 500 total-return line from 1901 held for research** (R-RUNGS-38, R-RUNGS-39; BT-15):
      `python -m lab.universe_history shiller <table.csv>` lets Shiller's free monthly table in through the one writer,
      source Shiller, and reads it back. Run on the real store 29 Nov (his yes): 1,470 months, January 1901 to June
      2023 (his file's last month with a dividend), converted once from `ie_data.xls` beside it. Gate: the command puts
      the line from January 1901 in the store, and a second run adds nothing
      {id: data-shiller-line; files: lab/shiller.py, tests/unit/test_lab_shiller.py, lab/universe_history.py, tests/unit/test_lab_universe_history.py; check: tests/unit/test_lab_universe_history.py::test_the_command_puts_the_line_from_january_1901_in_the_store}
- [x] **The S&P 500 total-return line on month-end closes from 1901** (R-RUNGS-38, BT-15; coordinator 839, O398): Faber judged
      each month's last close, but `shiller.LINE` holds Shiller's monthly AVERAGES of daily closes, so Faber's reproduction misses
      (11.40% and 47.40% against 10.18% and 42.24%). A second research line beside it, each month's LAST close with a twelfth
      of the yearly dividend reinvested, from free sources only (Welch-Goyal's monthly table, fetched by chat 507; no paid
      tier), through the one writer, source named on every bar. Gate, written first: from a fixture of month-end closes and
      dividends, January 1901's bar is the month's last close, never its average, and a month missing its last
      session is refused with its date
      {id: data-sp500-month-end; files: lab/shiller.py, tests/unit/test_lab_shiller.py, lab/universe_history.py, tests/unit/test_lab_universe_history.py; check: tests/unit/test_lab_shiller.py::test_a_month_end_bar_is_the_months_last_close_never_its_average}
- [x] Cash that earns, from 1901 (R-RUNGS-57, coordinator 527, 4 Dec; EPON's last gate with R-RUNGS-56): a
      monthly US short-rate line from January 1901 through the one writer, from a free source, so Faber's
      reproduction earns on cash as his did (his 42.24% drawdown is met with cash earning, 47.53% at nothing).
      Treasury bills began in 1929; before then the line is a named proxy (a free historical short rate), and
      every month says its source. Pure parsing beside the Shiller line; the store's one writer lets it in.
      Gate, written first: a planted monthly rate table reads into the store as a monthly line from January
      1901, each month naming its source, and a missing month is refused by its date
      Still to do outside the box: running `python -m lab.universe_history bills <table.csv>` once on the real store with a named free proxy table (a data run; #3055 enter_bills and Source.BILLS, #3059 the command).
      {id: data-bills-1901; files: lab/bills.py, tests/unit/test_lab_bills.py, lab/universe_history.py, tests/unit/test_lab_universe_history.py, desk/bars_schema.py; check: tests/unit/test_lab_universe_history.py::test_the_bills_command_puts_the_rate_line_from_january_1901_in_the_store}
- [x] **The S&P 500 index's daily closes from 1983 held for research** (R-RUNGS-13; coordinator 539, Fri 4 Dec,
      O223: rungs-reproduce waits on it, so EPON's judge does): the index itself (not SPY) from January 1983 to
      February 2013 at least, daily closes on US sessions, held for research as the Shiller line is (R-RUNGS-38),
      IBKR first and a free archive for what IBKR lacks, each day naming its source,
      in through the one writer. Gate, written first: a planted daily table reads into the store as the index
      line from 1983-01-03, and a missing US session is refused by its date.
      Built (#3069): `python -m lab.universe_history index <table.csv>` enters the index as line SPX, source archive, on empty days only; a missing US session is refused by its date. Still to do outside the box: extend desk/venues.py SESSION_YEARS back to 1983 (incl. 1985-09-27) then delete `_us_sessions`; its own Source member; fetch and enter the real 1983-2013 table.
      {id: data-index-1983; files: lab/universe_history.py, tests/unit/test_lab_universe_history.py; after: data-bills-1901; check: tests/unit/test_lab_universe_history.py::test_the_index_command_puts_the_sp500_from_1983_in_the_store}
- [x] **A line states an inverse fund, its factor from the broker's record** (R-RUNGS-21; coordinator 549, Fri 4 Dec,
      O233 (3), O234 (1); his ruling: leveraged ETFs for the £1,000/day phase): a `Line` may be inverse (a factor of
      -1 to -3, sized and stopped by its magnitude, never by its sign), the factor and inverse recorded from the
      broker's contract details or the issuer's page, quoted with the date read, never from the name. The old desk's
      kestrel\data\leverage_declaration.json (9 levered of 126, from reqContractDetails) is a quarry only: its rows are
      ported under this test, never trusted. Unblocks rungs-leveraged (set LEV's inverse half) and R-RUNGS-22.
      Gate, written first: a planted inverse line states factor -3 and magnitude 3; a line whose recorded factor
      disagrees with its cited source is refused by its symbol; a factor of 0 or beyond 5 is refused.
      {id: data-inverse-lines; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_an_inverse_line_states_its_factor_and_is_sized_by_its_magnitude}
- [x] **TRAWL, the 2h bar** (his backtest ask, 29 Nov 18:3x, `kestrel2_notes/backtest-gap-map.md`; LAD-13, STR-03):
      a 2h span in `desk/spans.py`, rolled from the hour in `desk/rollup.py` on the venue's session, so the
      trawl sweeps all eight of his timeframes (5m 15m 30m 1h 2h 4h 1d 1wk; the rest exist). Gate: two London
      hours roll to one 2h bar, and a 2h bar never crosses the session break
      {id: data-trawl-2h; files: desk/spans.py, desk/rollup.py, tests/unit/test_spans.py, tests/unit/test_rollup.py; waits: 2026-12-03; check: tests/unit/test_rollup.py::test_two_hour_bars_roll_from_the_hour_inside_the_session}
- [ ] The predecessor's requirements traced (O185, his Sun 29 Nov 19:0x): its 248 V2 requirement ids enter as data,
      a table each id's trace to a box or a refusal, read by a test that fails on any untraced id; a privacy review
      of the copy first; no eleventh document
      {id: data-v2-trace; files: tests/guards/test_requirements_trace.py, tests/guards/requirements_v2.tsv; check: tests/guards/test_requirements_trace.py::test_every_v2_requirement_is_traced}

- [x] **The 2027 central-bank decision days in the one calendar** (Q8, BIC-06; card factory 804): `venues.events`
      holds 2026 only, so from 1 January any new-entry check on events raises. Add 2027's FOMC and BoE decision
      days from each bank's published 2027 calendar, the source and the day read in a comment, never from memory.
      Gate, written first: a 2027 FOMC day and a 2027 BoE day are named; 2028 still raises
      {id: data-events-2027; files: desk/venues.py, tests/unit/test_venues.py; check: tests/unit/test_venues.py::test_the_calendar_names_2027s_decision_days_from_the_banks_published_lists}
- [x] **The 2024 and 2025 central-bank decision days in the one calendar** (Q8, BIC-06; re-cut by chat 507, 8 Dec, for
      money-no-entry-into-event, whose rule turns the desk's 2025 test days red while `venues.events` raises for a year not
      listed): add 2024's and 2025's FOMC and BoE decision days from each bank's published calendar, the source and the
      day read in a comment, never from memory. Gate, written first: a 2025 FOMC day and a 2024 BoE day are named; 2023
      still raises
      {id: data-events-2024-2025; files: desk/venues.py, tests/unit/test_venues.py; check: tests/unit/test_venues.py::test_the_calendar_names_2024s_and_2025s_decision_days_from_the_banks_published_lists}
- [x] **Each line's earnings dates as the collector knew them at a moment** (Q8, BIC-06 point in time; 804):
      `collector.known(root, symbol, moment)` returns the earnings dates from the `raw` answers fetched at or
      before that moment, re-read through each source's own `read`; a date first told later is never seen
      before it. Gate, written first: two planted runs a week apart, the second adding a date; asked between
      them, only the first run's dates
      {id: data-earnings-as-known; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_an_earnings_date_told_after_a_moment_is_unknown_at_that_moment}
- [x] **One events calendar, point in time, for rules and stops** (Q8, BIC-06, PLAN Phase 6 'the universe';
      804): a new module `desk/events.py`, `ahead(line, day, moment)`: the venue's events (`venues.events`) and
      the line's earnings as known then (`collector.known`), each named; a venue or year with no calendar
      raises, never an empty answer. Gate, written first: a planted earnings day and an FOMC day both named,
      a plain day ()
      {id: data-events-calendar; files: desk/events.py, tests/unit/test_events.py; after: data-earnings-as-known; check: tests/unit/test_events.py::test_a_day_with_earnings_and_a_bank_decision_names_both_as_known_then}
- [ ] **A canary bar compared across two sources before the open** (Phase 3 pre-flight, OPS-04, DQ-03; 804):
      `audit.canary(data, day)` sets each line the collector priced that day (`fact` kind `price`) beside the
      store's daily close at `store.AGREE`: all agree is green with its count, one apart is RED naming the line
      and both prices, no second opinion is UNKNOWN, never green (pattern 10). Gate, written first: a planted 3% gap
      (coordinator cards, Wed 9 Dec 06:5x, O405/O406): its BLOCKED ending (tests/guards/test_o231_register.py) was a carried branch's (lane/data-1207-203852-s3, the
      O231 register, a guard no lane writes), never this box's work. Start from main, in desk/audit.py alone.
      {id: data-canary-two-sources; files: desk/audit.py, tests/unit/test_audit.py; check: tests/unit/test_audit.py::test_a_canary_close_apart_from_its_second_source_is_red_naming_both}
- [ ] **The morning audit re-reads only what changed** (pattern 26, coordinator 829 Tue 8 Dec): store-audit, every
      held line's whole history through `store._clean` each morning, grew with the store (21 Nov 2,943 lines 17 M bars;
      7 Dec 19,350 lines 90.6 M bars, 06:30-08:39) and on 8 Dec hit its 3 h limit (09:18, `store._entered`). `audit.audit`
      keeps each line's counts and faults keyed by the line's held rows and the store rules' code, and re-judges a line
      only when that key moved; a change to the store's rules still re-judges every line (C7). Same one-line answer.
      Gate, written first: a second audit with nothing changed reads no line's bars; a changed rule reads them all
      {id: data-audit-unchanged; after: data-canary-two-sources; files: desk/audit.py, tests/unit/test_audit.py; check: tests/unit/test_audit.py::test_a_second_audit_with_nothing_changed_reads_no_lines_bars}
- [x] **Every price database whole before the open** (Phase 3 pre-flight, OPS-04, TST-21; 804): `audit.whole(data)`
      runs SQLite's integrity check, read only, on each database of `snapshot.DATABASES` present, naming any that
      fails; a missing data folder raises. `command.preflight` calls this and the canary in PAPER's own box
      afterwards. Gate, written first: a planted corrupted page is named RED
      {id: data-checksums-whole; files: desk/audit.py, tests/unit/test_audit.py; check: tests/unit/test_audit.py::test_a_corrupted_price_database_is_named_red_by_the_whole_check}

- [x] **A stale store names the sessions it lacks** (found 7 Dec, chat 507): `keeper.saved` raises `Stale` with words only,
      so a caller cannot tell 'the session that closed minutes ago is not readied yet' from a real hole. `Stale` carries
      the sessions missing, typed (`venues.sessions` from its last ready to the day), its words unchanged. Gate written first.
      Why (desk-day 21:39 7 Dec FAILED 'Stale: AAPL: no US bars before 2026-12-08 are held: last readied for 2026-12-07',
      done at 21:47: the day rolled to tomorrow before the keeper readied today's US close; a false DESK DOWN on his phone).
      Next, PAPER's caller in the desk's command: a step lacking only the session that closed today waits for the keeper's
      close and ends ok, an older gap still fails; carded when one of that file's two open PAPER boxes lands (slots).
      {id: data-stale-sessions; files: desk/keeper.py, tests/unit/test_keeper.py; check: tests/unit/test_keeper.py::test_stale_names_each_session_the_store_lacks}

- [x] **A hole every source answers empty is named once, never a nightly RED** (pattern 20, O231 (4); coordinator 811):
      the nightly quality job has read RED every night since 4 Dec on one cause, '3LGO: 7 sessions missing, the first
      2015-06-08' (thin trading, no free source and no IBKR bar on those days, the instrument master's 3LGO note), so it can
      never open; PAPER's pre-flight NO-GO on a red quality record (O231 (4)) would then stop every day. A session that
      the backfill asked of every source in rank and each answered empty is kept as answered, with the sources and the
      date asked, and the audit names it once (a line of its own, not RED); a hole never asked, or asked before a
      source was added, stays RED. Gate written first: a planted line whose only holes every source answered empty
      audits green and lists them; an unasked hole beside them still reads RED
      Done in #3642 (ace169c5): its check passes on main (coordinator 821, Tue 8 Dec 06:2x, run on origin/main).
      {id: data-hole-answered-empty; files: desk/quality.py, desk/backfill.py, tests/unit/test_quality.py, tests/unit/test_backfill.py; check: tests/unit/test_quality.py::test_a_hole_every_source_answered_empty_is_named_never_red}

- [x] A history ask that hears no bars within its own wait is that line's named fault, and the round keeps the lines
      already answered (O370: the keeper killed at its 240 s limit, 8 Dec 06:22 and 06:31, inside socket readinto while
      the US history farm was broken): desk/history.py:191-198 reads with no deadline of its own; each piece of feed news
      passed by (`paper.other`, :198) restarts paper.dial's 30 s per-read wait (paper.py:321), so a broken farm keeps
      the ask reading until the job is killed, unnamed. Root: `ask` holds one deadline over its whole read; past it the
      line is a Refused naming it and the wait, and the call's unasked lines are refused by name; never a longer job
      timeout.
      {id: data-history-ask-deadline; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_a_history_ask_that_hears_no_answer_in_its_wait_is_that_lines_named_fault}
- [x] Backfill's broker ask refuses that line and day, and the next source fills it, whenever the broker cannot be asked,
      not only when it is silent (pattern 15 twin, #3039): desk/backfill.py:155-160 catches only TimeoutError, so a closed
      Gateway (ConnectionRefusedError) or a desk round (history.Busy, history.py:65) ends the whole fill with no archive
      asked. Root: catch (history.Busy, OSError) as history.daily does at :303.
      {id: data-backfill-broker-refusal; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_a_closed_gateway_or_a_desk_round_refuses_the_broker_and_the_next_source_fills_it}
- [x] The nightly snapshot copies every record the desk keeps in its folder (records, stops, switch, halts, checks, order
      times) beside the ledger, so a lost disk loses no day's record (DAT-11): desk/snapshot.py:21 and :51-52 copy
      `desk/ledger.csv` alone; tonight's backup/20261208T013034Z holds only ledger.csv of 670 KB of desk csv files. Root:
      the snapshot copies `desk/*.csv` (the top level, never the rehearsal folders), one home for the records' nightly
      copy.
      {id: data-snapshot-desk-records; files: desk/snapshot.py, tests/unit/test_snapshot.py; check: tests/unit/test_snapshot.py::test_snapshot_copies_every_record_of_the_desk_beside_the_ledger}
- [x] The collector's lock wait on the history store is named (StoreWait: the waiter, the database, the seconds) and the
      other vendors still land (#856, STATUS DATA found, not fixed): desk/collector.py:315-317 connects and runs the
      schema outside any handler, so a locked store ends the run as a bare OperationalError, and inside the loop
      (:328-336) a lock is told only as "OperationalError". Root: the store's work runs under bars_parts.named(root /
      bars.HISTORY, bars.WAIT), and a StoreWait's words are told whole.
      {id: data-collector-lock-named; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_a_locked_history_store_is_named_with_its_wait_and_the_other_vendors_still_land}
- [x] Bars from an old store half or more of which differ from those held are not kept, as compare's own rule says (canon
      B3, clean on entry): desk/compare.py:118 tests `len(differ) * 2 > met`, so exactly half differing is kept, though
      its docstring (:111-112) says "half or more"; the caller is headstart.py:147. Root: the comparison is `>=`.
      {id: data-compare-half-differ; files: desk/compare.py, tests/unit/test_compare.py; check: tests/unit/test_compare.py::test_bars_half_of_which_differ_from_those_held_are_not_kept}

- [x] A traded line the broker lists no unit for is named as a FAULT by the history command, never left unpulled without a
      word (IBKR first for every bar; pattern 10): history_write.py:228 keeps `[line for line in TRADED if line.symbol in
      units]  # else its unit is unknown`, dropping the `Unlisted` reason `listing.kept` returns, and its "N asks made, M
      to go" counts only the listed lines. Root: `main` writes `FAULT <symbol>: <reason>` to stderr for each line left
      out, beside the clash faults.
      {id: data-history-unlisted-named; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_line_the_broker_lists_no_unit_for_is_named_as_a_fault_never_left_out_silently}
- [x] Each day's market breadth row says how many of the lines given it was read on, so a day read on 1 of 20 lines is
      never written as the market's breadth (canon B3): `breadth` (weather.py:54-63) divides by the lines that held that
      day, so early days read on a few lines give 0% or 100%, and `_append` (:66-76) keeps a day's first row for good.
      Root: `breadth` returns the count read beside the share, and `record_market` writes `read` and `of` in each row.
      {id: data-breadth-read-count; files: desk/weather.py, tests/unit/test_weather.py; check: tests/unit/test_weather.py::test_each_days_breadth_names_how_many_of_the_lines_given_it_was_read_on}
- [x] Tier C's daily bars come from the broker first, the archive filling gaps only (CLAUDE.md: IBKR first for every bar):
      tiers.py:44 `Tier.C: Feed(Source.ARCHIVE, DAILY)` names the archive as the tier's one feed. Root: Tier C's Feed is
      `Source.IBKR` at DAILY; the archive stays the writer's gap filler.
      {id: data-tier-c-ibkr-first; files: desk/tiers.py, tests/unit/test_tiers.py; check: tests/unit/test_tiers.py::test_every_other_ticker_takes_its_daily_bars_from_the_broker_first}
- [x] Rollup refuses a base timeframe it does not know, never reading it as one-minute bars (canon A2): rollup.py:48
      `MINUTES.get(base, 1)`, so "1d", "30s" or a typo silently builds bars as if from minutes. Root: one table of bar
      lengths holding "1m" at 1, indexed directly, so an unknown base raises a ValueError naming it.
      {id: data-rollup-base-known; files: desk/rollup.py, tests/unit/test_rollup.py; check: tests/unit/test_rollup.py::test_a_base_timeframe_the_store_does_not_know_is_refused_never_read_as_one_minute_bars}
- [ ] **The Fed's and the Bank of England's decision days from 2019** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; Q8): SimCity lives every trading day
      from 2019 and `venues.DECISIONS` holds 2024 on, so money-no-entry-into-event's gate refused every SimCity buy before
      2024 (its runs of 8 and 9 Dec: 0 round trips in 29 days). Each year 2019 to 2023 of each bank's scheduled decision
      days, from federalreserve.gov's FOMC historical calendars and the Bank of England's MPC dates, its source and read
      date beside it as the years now; a year not listed is still refused, never guessed. Gate, written first: `events`
      names FOMC on 31 Jul 2019 and 13 Dec 2023 and BoE on 1 Aug 2019 and 14 Dec 2023, and each of those years holds
      eight scheduled days a bank. Model: sonnet.
      {id: data-decision-days-2019; files: desk/venues.py, tests/unit/test_venues.py; check: tests/unit/test_venues.py::test_the_fed_and_boe_decision_days_are_known_from_2019}
- [ ] **The quality record keeps its line for the pre-flight** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-PAPER-52, O231 (4)): `python -m desk.quality
      record` prints its verdict and keeps nothing, so the pre-flight's line (`command.JOB_RECORDS`, `quality.record`)
      says "not run" every morning and a red record never stops a buy. The record run appends its one line to
      `quality.record` where `command._record` reads it (the desk's root, as `simcitycmd` keeps `deep.record`): `RED: `
      and its reasons first when red, else `green`. Gate, written first: a red record run leaves `RED: ...` as the file's
      last line and a green one `green`. Model: sonnet.
      {id: data-quality-record-line; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_record_run_keeps_its_one_line_for_the_preflight}

## Phase 2 — the money path, in simulation

- [x] One strategy template; the five frozen daily strategies (his choice: five textbook
      rules, 13 November) - **scene 2 passes**
- [x] Sizing from one capital number; stops set at entry; a leveraged line sized by what
      it controls (his rulings, 13 November: a fifth each, a stop where the market has
      fallen 10%) - **scene 3 passes**
- [ ] **Scenes 2 to 7 pass in simulation**, by the money lane's book below; the data
      lane's lengthened rehearsal data (phase 1) comes first

### The money lane's book — scenes 4 to 7, in order

- [x] **One line sold short never stops the desk** (DESK FAULT, rank 0 in MONEY; coordinator 837, 8 Dec 15:1x; his 4 Dec
      "this must never happen again"; pattern 20): desk-day failed every round from 14:52 'the ledger sells more than it
      bought of [MSTR]: the desk is long only' (`book.positions`), so ALL paper trading stopped for one line. The ledger
      holds two sells for one one-share stop, `20261207-zoo_micro_pullback_5m-MSTR-1920B-stop`, at 64.04 and 64.06, two
      execution ids. Gate, written first, red on main: a ledger with one line sold beyond its buys names that line as a
      typed per-line fault in the day's record and every other line trades; the record says whether the broker holds the
      short (two executions) or the ledger booked one twice. Fix where positions is summed, never a symbol case. Opus A6
      blind review (money path)
      {id: money-short-line-fault; files: desk/book.py, tests/unit/test_book.py, desk/day.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_line_sold_beyond_its_buys_is_named_and_every_other_line_trades}
- [ ] **A long-only line found short is bought back by the desk's own step, once** (coordinator 837, 8 Dec 15:3x, under
      his 'I trust your judgement'; chat 507's ruling): a line the book holds below zero (the money-short-line-fault) is
      bought back to flat by the day's own step through the one pre-trade risk gate, once, traceable signal to fill, and
      that line alone halts until its record is clean; never a hand order. Rejected: a hand order at the broker (no trace,
      beside the book); leaving the short open (a long-only desk carrying unbounded risk). Gate, written first, red on main:
      a ledger short one MSTR share gives one gated buy of one share, recorded, and no second buy the next round. Opus
      build, A6 blind review (money path)
      (coordinator cards, Wed 9 Dec 06:5x, O405/O406): its 23:34 run built it (kept branch lane/money-1208-225910-s1) and its blind review found two PAPER
      faults: the clearance counts long holdings only, and placing rests a stop on the flattened line. They are
      paper-clearance-short-line and paper-buyback-no-stop; this box lands its kept branch after them, with the zoo side's
      -1 credited back (its third finding) inside desk/book.py.
      {id: money-short-buyback; after: money-short-line-fault, money-recover-per-side, paper-clearance-short-line, paper-buyback-no-stop; files: desk/day.py, desk/book.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_line_found_short_is_bought_back_once_through_the_risk_gate}
- [x] **SimCity's desk keeps a record for every session again** (DESK FAULT, rank 1 in MONEY; coordinator 813, 8 Dec 01:5x,
      chat 507's find): the deep run went RED on 9db84590 (01:52), 'the desk stops on no day' in world 1, day 252: '2020-05-11:
      no record yet for [2020-05-08], and each session has its own' (`day._kept`); GREEN at 00:33 on 6941344d. #3535 is in
      the green run, so it is not the cause. Hypothesis: #3468's new incident (`one_line_store`, cuts a held line's history for
      a night) lives a night whose record is never kept, and every later day refuses (pattern 20). Gate, written first:
      world 1's seed lived to day 252 with every session recorded; find where the missing record is lost and fix it there,
      never by loosening `_kept` (one record per session). Model: opus.
      (coordinator 821, Tue 8 Dec 06:4x, O364 from chat 507's Fable audit: the cause is NOT #3468 (one_line_store is in neither
      incidents.DRAWN nor simcity.EVENTS, so it never ran: do NOT revert it). `desk/simcity_checks.py:36` `_through` returns
      'still owed' WITHOUT living the day when no resting stop is on a line with a bar that day: world 1's gap event drawn on
      Fri 2020-05-08 (LSE shut for VE Day, US open), stops resting on London lines only, so no record for 05-08 and
      2020-05-11 `day._kept` refuses. Every other event lives the day before saying False; this one must too. Re-claimed.)
      {id: money-deep-every-session; files: desk/simcity_checks.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_gap_night_drawn_on_a_holiday_of_its_stopped_lines_still_keeps_the_days_record}

- [x] **A line the desk and the zoo both hold, each under its own stop, reconciles** (DESK FAULT, FIRST-LIGHT clean days;
      O366, coordinator 821 Tue 8 Dec 06:4x from chat 507's root cause): 7 Dec published no profit, 'book differs from
      broker on VHYG', yet book and broker both hold 25: the pretend broker's stops() (and PAPER's door, alike)
      list the desk's stop (24, client 222) and the zoo's (1, client 224) as two entries, and the book's
      differences name any line seen twice, while the clearance sums the sides by its own rule: one rule,
      two homes (pattern 8). Fix at the source: one helper in `desk/broker.py` sums each line's stops ACROSS the two sides
      (a side's own two stops on one line stay two entries, still a fault), used by the pretend broker's stops(); PAPER's
      door and clearance take it next (a PAPER card when its slot frees; coordinator 823: K1 refused the words naming them). Never summing inside the book's differences (hides two desk stops).
      Model: opus. Gate, written first: on the pretend broker the desk buys 24 and the zoo 1 of one line, each stop resting
      on its own side, and the book's reconcile against that broker is empty (('VHYG',) on main today); test_broker.py's stops() reads (('A', 11),)
      {id: money-stops-one-sum; files: desk/broker.py, tests/unit/test_book.py, tests/unit/test_broker.py; check: tests/unit/test_book.py::test_a_line_the_desk_and_the_zoo_both_hold_each_under_its_own_stop_reconciles}

**Lane objective:** the kill switch, by his ruling of 13 November ("kill switch first"):
one command stops all new orders and cancels the open ones, the desk says so, and the drill
is run against the pretend broker (the step below, EMG-02). The paper lane sends no order
until it is drilled. Cancelling is a sixth question of any broker (`broker.Broker`), so the
paper adapter answers it too. After it, in order: the costs whole in the desk's one cost model
(`desk/orders.py`): what a sale itself costs, and spread and slippage on both legs, the
stop's sale included, each a stated assumption recorded in `docs/DECISIONS.md`; the rungs
lane waits for them too. Then the day's record (`day.run`), once the data lane has put
each line's UK tax on the line: scenes 6 and 7 read the same record, so they pass together
(`docs/DECISIONS.md`, the money lane's). The pretend broker, the send path, the book, the
day's trading and reconciliation are built, and any broker can stand behind them.

- [x] **A five-minute zoo fill replays from its own bars** (desk fault, chat 507 22:3x; B5 every order traceable): fills-replay
      FAILED 22:30:50 on 4f40cdfa, 'fill 00025b45.6b177da3.01.01: rule recorded zoo_micro_pullback_5m, replayed no decision
      from today()'. Read on main: `simcity_fills._one` asks `strategy.today` (the daily rules, from daily bars before the
      fill's day) for every fill, while an intraday zoo rule is decided by `intraday.today` from five-minute candles, so
      none of its fills can replay. A fill whose rule is intraday is decided again by `intraday.today` from that line's
      five-minute bars before the fill's moment, read from the one store; a daily fill as now. Never skip an intraday
      fill (pattern 10). Gate written first, with a planted 5m zoo buy. Model: opus; Fable blind review (money path).
      {id: money-replay-intraday-fills; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_an_intraday_zoo_fill_replays_from_its_own_five_minute_bars_before_its_moment}
- [x] **His trend rules in the zoo for Monday** (his 'add these as zoo strategies for monday?' Sun 29 Nov 12:5x, O161):
      the desk's supertrend_10_3, trend_50_200 and breakout_20_10 enter the zoo as daily MACHINERY TESTS (one share,
      one switch, off by default, canon B6: never evidence) on the desk's own lines, each with its source; a read-only
      study (29 Nov) found them the steadiest of 33 rules at cutting falls, never proven. Gate, written first: each of the
      three is in the zoo by name and decides on daily bars; the SimCity census names them
      Ticked 29 November: the named check passes; SimCity's census pins no zoo name (it already runs the three as
      desk rules), so no SimCity file changed; test_day_standing's daily count went 23 to 26
      {id: money-zoo-his-trend; files: desk/intraday.py, tests/unit/test_day_standing.py, tests/unit/test_intraday_zoo.py, desk/simcity*.py, tests/unit/test_simcity*.py; check: tests/unit/test_intraday_zoo.py::test_his_three_trend_rules_trade_in_the_zoo_on_daily_bars}
- [x] FIRST-LIGHT: the day's rate is kept once (coordinator 169, 22:1x; tag: the first governor slot, coordinator 173): desk-day FAILED 21:43 and 21:48 Mon 23 Nov,
      'USD was kept at 0.764701, not 0.764175': each step fetches the rate again and the day's record refuses
      a second figure, so no paper trade is placed. The day's rate is fixed at its first record and later steps
      price at the kept one; a different fetched rate later that day is neither an error nor an overwrite.
      Gate, written first: two steps of one day with different fetched rates both pass and both price at the
      first (a running-level test; claim narrowed off test_book*.py, which MONEY-s3 holds, coordinator
      173). Money path: A6 blind review
      Ticked (ro205, coordinator 203 17:0x): met by #2166 (R-RUNNER-486); the gate on main is the test in tests/unit/test_running.py that two steps of one day with different fetched rates both price at the first
      {id: money-rate-once; files: desk/book_parts.py, desk/running.py, tests/unit/test_running*.py, docs/lanes/money.md}
- [x] The zoo's costs and open trades stay on the zoo's side of the day's loss (coordinator 491, 2 Dec, O209; his 22 Nov
      ruling, the zoo stands apart): Wed 2 Dec 09:04 the desk's own ISF buy was refused 'no buy past the day-loss limit',
      296.29 pounds 'lost in the last session', while Tuesday's record lost 328.07 of which the zoo's 100 one-share fills
      cost 138.65; only the zoo's closed round trips leave the desk's standing, so its commissions and its trades still
      open are charged to the desk, and a zoo of a hundred fills a day spends the desk's 200-pound limit by itself
      (pattern 20). Gate, written first: a day whose only trades are zoo buys still open, and zoo round trips, leaves
      the desk's day loss at 0 and the zoo's at their full cost; the limit is never raised.
      Re-planned (coordinator 493, 2 Dec 10:2x): #2803 closed on its blind BLOCK: only closed trips left the desk, so an
      open zoo buy marked 40 pounds down still cost the desk 40.00. The zoo's day (its holdings' change in worth, its cash,
      its costs) is known only where the record is written with the archive's closes, so the record carries the zoo's part
      and standing reads it; one pricing path (the book's), never a second; read once, not per fill per call (pattern 26)
      RE-PLANNED as one box (coordinator 505, 3 Dec, O213): #2819 STOPPED under A8 after three BLOCKs (a double count;
      an opening worth of 0; then SAFETY: a zoo-only refused close withheld the day and counted 0 for the desk, so the
      desk could buy past its 200-pound limit). Root: a holding's side has no typed home: `book.side` splits zoo from
      desk by a yes/no (`orders.is_zoo`), day_zoo keeps a second list of the zoo's lines, and an INCUBATE rule's
      `inc_` fills fall on the desk's side. One mechanism: a typed side (desk, zoo, incubation) decided once in
      `book.side` from the order id, read by the record and by standing, nowhere else; a refused worth on any side
      fails safe for the desk (its limit counts the desk's own whole loss, or its buys are refused), never as 0.
      Gate, written first: a mixed day (desk, zoo and incubation fills, one zoo close refused) leaves the desk's loss
      its own alone and never under it; the limit is never raised. #2819 is closed, its tests a quarry
      {id: money-zoo-costs-apart; files: desk/book.py, desk/day.py, desk/day_parts.py, desk/day_money.py, tests/unit/test_day_standing.py, tests/unit/test_day.py, tests/unit/test_book.py; after: money-incubation-wired; check: tests/unit/test_day_standing.py::test_a_mixed_day_with_a_refused_zoo_close_never_lowers_the_desks_own_loss}
      Done in #2896, #2953; the mixed-day gate is named as the check in #2987; incubation is its own side in #2997. Later, separate cards: carry a #2896-header record's zoo figure into the new column; delete `_zoo_made` and the legacy path once the first new record's week has rolled.
- [x] An emergency parks its own line (his Telegram Thu 3 Dec 10:02, IB1T 11.9% under its last close): the watch says
      'NOT DONE: its rules may still buy this one until the line is parked: park the line by hand', so a line in an
      emergency stays buyable until he edits parked.csv (EMG-01; pattern 20). The emergency's PARK response parks the
      line through the one parking door (`desk/handpark.py`) for that day; the stops and the rules' sales stand as ever
      Done in #2836: the park comes off once a later session of the line's own ends clear (an unread end keeps it).
      {id: money-emergency-parks; files: desk/watch.py, desk/handpark.py, tests/unit/test_watch.py, tests/unit/test_emergency.py; check: tests/unit/test_watch.py::test_an_emergency_parks_its_line_with_no_hand}
- [x] One line's fault never stops the round (his Fri 4 Dec 15:2x, "this must never happen again ... fix at root once
      and for all"; pattern 20; O247): on 4 Dec one line, IDTL, failed desk-day's every round from 14:40 and stopped ALL
      paper trading. Each per-line step of a round (`desk/rounds.py`, `desk/day.py`) gives a typed per-line Fault for the
      line it could not do; the round finishes with every other line traded, and the fault is named once in the day's
      record (a typed value, never a caught-and-ignored exception, never a symbol special case). Opus review (money path).
      Step 1 done (#3136: day.trade names a line with no rate in pounds as a typed day.Fault under Blocker.UNREAD, every other line trades; test_one_lines_fault_is_named_and_every_other_line_trades). Still to do: restop.move (desk/restop.py, tests/unit/test_restop*.py, needs claiming) still ends a round on a held line with no recorded buy or one refused stop; the strategy step per line (desk/strategy.py); the Opus review.
      {id: money-one-line-fault; files: desk/rounds.py, desk/day.py, tests/unit/test_day.py, tests/unit/test_rounds.py,
      docs/DECISIONS.md; check: tests/unit/test_day.py::test_one_lines_fault_is_named_and_every_other_line_trades}
- [x] **One line never stops the desk, proven nightly: a fault in its prices** (his Fri 4 Dec 15:4x, O250 (A): "we must not ever have this issue again where 1 ticker stops trading ... widen the
      tests that simcity does overnight"; pattern 20). One SimCity
      incident module (registered in manifest/money.toml and the incidents registry) lives three nights: no bar this round; a price of 0, negative, or a tenfold jump; its currency's rate missing.
      Each promises the faulty line is named once, paged, and every other line trades its round.
      Gate, written first: each of the three nights names its line and every other line trades
      All three nights built and drawn (#3159, #3230; desk/day.py's `_priced` Fault was already on main), registered in incidents.DRAWN by #3298, its check green on main (coordinator 680). Lowering EVENTFUL (8 to 7) moved to money-simcity-gap-stops: at 7 world 7 meets that box's bug.
      {id: money-incident-one-line-prices; files: desk/incidents/one_line_prices.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py, desk/day.py, desk/simcity.py, tests/unit/test_day.py, tests/unit/test_simcity.py; after: money-one-line-fault; check: tests/unit/test_simcity_incidents.py::test_one_lines_prices_three_nights_are_drawn_and_registered}
- [x] **A held line with no rate never stops the day** (his Sat 5 Dec 14:4x, "fix this at root"; O302; pattern 20). SimCity's
      no-rate night crashed world 2 on 8144874f: a dollar line HELD on a day the dollar had no rate reached the gate's
      exposure (`day_money.exposure`, KeyError 'USD') at the first buy and the whole day died; then the record (`day_money.worth`, heat). A missing rate is now a typed
      `risk.Unrated` per underlying: a buy in that market is refused with the reason, every other buy is sent; the zoo's
      total (`day_zoo._zoo_full`) refuses alike; the record names the line (NO_RATE_OWED) and withholds that day's profit. Never a default rate. Opus blind review (money path).
      {id: money-no-rate-held; files: desk/risk.py, desk/day_money.py, desk/day_parts.py, desk/day.py, desk/day_zoo.py, desk/day_send.py, desk/orders.py, desk/orders_parts2.py, desk/book.py, tests/unit/test_day.py, tests/unit/test_bar_rounds.py, docs/PLAN.md, docs/STATUS.md, docs/lanes/money.md;
      check: tests/unit/test_day.py::test_a_held_line_with_no_rate_refuses_only_the_buys_its_market_cannot_count}
- [x] **A fill on a day with no rate never stops the book** (coordinator 783, deep RED 7 Dec 04:28 on aaaf42e1; O302's
      twin, pattern 20). SimCity's world 35 stopped on day 35: "X00020: no USD rate kept for 2019-07-05": the book's
      fill pricing raises when a fill lands on a day its currency has no kept rate, and since the fill stays in the ledger
      every later day is refused too. money-no-rate-held fixed the gate and the record; the book is the third place. The
      fill is booked in its own currency, named once as owed (no pounds, no default rate) and priced the day its rate is
      kept; every other line's money is counted. Also judge "a line with no bar this round is named once and every other
      line trades" (BROKEN in 2 worlds, first world 31, same night): this fault or its own; if its own, say so and stop.
      Opus blind review (money path).
      REST (#3480 landed the book half; coordinator 797, 7 Dec): `desk/day.py` publish and `desk/day_parts.py` still count
      the owed fill (`counted`, `dealt` beside `worth`): the day's record is withheld while `book._rate_owed` is non-empty,
      and the owed fill is named to him once. Opus blind review (money path).
      {id: money-fill-no-rate; files: desk/day.py, desk/day_parts.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_day_with_a_fill_owed_its_rate_withholds_its_record_and_names_it}
- [x] **One line's prices night drawn on a London holiday is owed, never broken** (his Sat 5 Dec "loop on simcity until green").
      SimCity's 20-world night on 1d8773f3 (17:01 UTC) was RED in world 5 only: one_line_prices drew its no-bar and bad-price
      nights on Easter Monday 2020 and 3 May 2021, London shut, the US open: no sterling line to hurt, read as a broken promise.
      A night whose currency trades nowhere that day lives it plainly and stays owed (False), as the other London incidents do;
      a trading day with nothing to hurt still breaks it. World 5 lived again: no break.
      {id: money-prices-shut-london; files: desk/incidents/one_line_prices.py, tests/unit/test_simcity_incidents.py, docs/PLAN.md, docs/STATUS.md;
      check: tests/unit/test_simcity_incidents.py::test_a_london_incident_drawn_on_a_day_london_keeps_shut_is_owed_and_the_day_lived}
- [x] **One line never stops the desk, proven nightly: a fault in its orders at the broker** (O250 (A), the promise as in money-incident-one-line-prices). One SimCity
      incident module (registered in manifest/money.toml and the incidents registry) lives three nights: the broker refuses its order (no permission, minimum size, odd lot); a part fill then the rest cancelled; suspended mid-day with an order working.
      Each promises the faulty line is named once, paged, and every other line trades its round.
      Gate, written first: each of the three nights names its line and every other line trades
      Met on main by #3332 (ee20f806): its check passes on origin/main 0439c46d (coordinator 716, Sat 5 Dec 14:3x), so it is ticked and its chain moves.
      {id: money-incident-one-line-orders; files: desk/incidents/one_line_orders.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py; after: money-incident-one-line-prices; check: tests/unit/test_simcity_incidents.py::test_a_fault_in_one_lines_orders_names_it_and_every_other_line_trades}
- [x] **A SimCity day costs the same however many days lie behind it, in the rules' replays too** (coordinator 743
      Sun 6 Dec 05:0x, pattern 26). The deep --full night of Sat 5 Dec (23:00, c81f36d5's parent) gave no verdict: it
      died at its 6 h limit inside `copy.deepcopy` (runner state/job-deep.err), and `desk/strategy.py`'s `_resumed` is
      main's one `deepcopy` in desk/ and lab/: every line, rule and day it copies the whole rule it keeps for tomorrow, so
      a rule whose state grows with the bars it has seen costs more each day (#2410 made the day flat; this copy was
      left). Reproduce first (A2): count the copied size on day 10 and day 1,000 of one fixture line; fix at the source
      (keep only what the next step reads, or a state that never grows), never a longer timeout. Money path: a blind
      review. Model: sonnet. Gate, written first, red on main: over a long fixture line the work `_resumed` does to keep
      a rule for tomorrow on its last day equals its work on day ten (counted, no wall clock)
      {id: money-replay-copy-flat; files: desk/strategy.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_keeping_a_rule_for_tomorrow_costs_the_same_whatever_the_days_behind}
- [x] **Clenow's score is one rolling formula, held by the desk and the lab alike** (T0, coordinator 729 Sat 5 Dec
      20:2x, from rungs-score-quick's BLOCKED run c7d76c66; A1 one home per rule, B2): `desk/eponymous_clenow_momentum._scored`
      and `lab/blocks_parts.LogSlope.score` are one formula written twice, each walking its whole window in 28-digit
      decimals on every bar, so the lab's three rows of 135-165 settings take the engine parity test past its 80 s.
      A running sum cannot reproduce the walk's roundings (313 of 991 bars differ in the last digit at n=10), so the
      formula gets one home here: a rolling score of window n that keeps its sums as each close's log arrives (sxx fixed
      by n, worked once) and the desk's rule decides on it; `score` keeps its name and callers and returns the same
      formula. Every in/out decision on the fixture bars is unchanged (a score's sign is its slope's); a pinned score
      digit that moves is re-pinned with its reason in DECISIONS (B5, the desk approves). It adds a class and
      changes no member. Money path: a blind review. Model: sonnet. Gate, written first: over a thousand fixture bars
      the rolling score equals `score` of the same window within one unit in the 25th digit and every decision is the
      same, and adding a bar does no work that grows with n (counted operations, no wall clock)
      {id: money-clenow-rolling-score; files: desk/eponymous_clenow_momentum.py, tests/unit/test_eponymous_clenow_momentum.py; check: tests/unit/test_eponymous_clenow_momentum.py::test_the_rolling_score_is_the_score_and_a_bar_costs_the_same_whatever_its_window}
- [x] **One line never stops the desk, proven nightly: a fault in its stops and fills** (O250 (A), the promise as in money-incident-one-line-prices). One SimCity
      incident module (registered in manifest/money.toml and the incidents registry) lives three nights: its stop resting only on the other side (IDTL, 4 Dec); two stops resting for it; a fill for a line the book does not know.
      Each promises the faulty line is named once, paged, and every other line trades its round.
      Gate, written first: each of the three nights names its line and every other line trades
      {id: money-incident-one-line-stops; files: desk/incidents/one_line_stops.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py; after: money-incident-one-line-orders; check: tests/unit/test_simcity_incidents.py::test_a_fault_in_one_lines_stops_names_it_and_every_other_line_trades}
- [x] **A held line missing from LINES is one named fault, and every other stop still moves** (pattern 20, a desk
      fault; coordinator 821, Tue 8 Dec 06:4x, from MONEY-20261207T233423's ending): `desk/restop.py` reads
      `named[symbol]` and raises for a held line the list no longer names, so the whole round stops, not that line.
      It becomes a typed fault naming the line (as `day.Fault` does, #3136), its stop left where the broker holds it, and
      the round moves every other stop. Never a skip with no word. Model: sonnet. Gate, written first: a planted book
      holding a line missing from LINES names it once and moves the other lines' stops
      {id: money-restop-unlisted-line; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_held_line_missing_from_lines_is_named_and_every_other_stop_moves}
- [ ] **One line never stops the desk, proven nightly: a fault in its reference and store** (O250 (A), the promise as in money-incident-one-line-prices). One SimCity
      incident module (registered in manifest/money.toml and the incidents registry) lives three nights: a split overnight while held; leaving LINES while held; its history read timing out or its rows locked.
      Each promises the faulty line is named once, paged, and every other line trades its round.
      Gate, written first: each of the three nights names its line and every other line trades
      (coordinator 821: its run asked for the census re-pin (tests/unit/test_simcity.py, added) and for restop's per-line fault first (money-restop-unlisted-line, after:). The split night needs a split source of truth from reference data: if still missing, the run ends `Waits:` naming it, never a price-ratio guess.)
      (coordinator cards, Wed 9 Dec 06:5x, O405/O406): cut. Its 23:35 run found a held line missing from LINES stops the day's record (worth, then heat:
      pattern 20), now money-record-held-line-missing, first. The split night leaves this box: the day and the pretend broker
      read no split yet (found, not fixed). This box lives the two other nights; if a seeded SimCity test loses a night's
      turn, the session re-pins it in tests/unit/test_simcity.py with its reason (canon B5), never adds a morning.
      {id: money-incident-one-line-store; after: money-record-held-line-missing; files: desk/incidents/one_line_store.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py, tests/unit/test_simcity.py; after: money-incident-one-line-stops, money-restop-unlisted-line; check: tests/unit/test_simcity_incidents.py::test_a_fault_in_one_lines_store_names_it_and_every_other_line_trades}
- [x] The zoo's stops checked (his Thu 3 Dec: "check the zoo strategy stops logic, as we are losing a lot of paper
      money"): every buy, the zoo's five-minute rules' included, rests its stop at `orders.STOP_FALL`, 10% under its
      fill (3 Dec: SGLN 54.96 to 49.46, EQQQ 513.39 to 462.05, IITU 34.66 to 31.19), the daily rules' figure. Measure
      first (A2), from the ledger, stops.csv and the records since 30 Nov: each zoo round trip's exit by kind (its
      rule's sale, its stop, still open) and its result before and after costs (records: -328.07 on 1 Dec with 138.65
      commission over 100 fills; -124.52 on 2 Dec with 106.01 over 150), written in DECISIONS with the loss split into
      prices and costs. Then each zoo rule rests the stop its own rule declares; a rule that declares none rests 2 ATR(14)
      of its own bar span under its fill, a trend rule trails a chandelier (highest high since entry less 3 ATR(22)), an
      intraday rule is flat by its session's close; 10% stays the floor no stop passes (his Thu 3 Dec 'correlate to ATR
      instead of blind 10%? chandelier stops?'); no stop is loosened (B6: the zoo stays a machinery test, never evidence)
      Step 1 done (#2999): the zoo's stops measured, 0 of 66 exits by a stop since 30 Nov, the loss is fee floor (DECISIONS); the per-rule stop build held. Step 2 (#3067): order recorded, no code. Then remained (met by 816, below): side-aware restop.move (a zoo-held line's stop moves, the desk's untouched), then Order carrying the rule's level, then each rule in desk/intraday.py declaring one; behind money-fees-measured.
      (coordinator 686, Sat 5 Dec 07:1x: #3303 met the old check, so READY could not hand the rest; the remaining step, bar_rounds._order passing `orders.zoo_level` for a zoo rule, is now the check, its two files claimed; after money-take-profit-thirds, the EPON gate box that shares them)
      Step 3 done (#3079 side-aware restop). Step 4 stopped under A8 (#3096) and twice more on the same wall (doctor: real loop, 18:57 4 Dec). Ruled (coordinator 579): `orders.stop_under(line, price)` stays as it is, the 10% floor every caller keeps; the zoo's rule level is a new function in desk/orders.py whose floor is stop_under, called only on the zoo's path, so the RUNGS stop study is never touched; SimCity's promises and the emergencies that pin a zoo buy's stop at 10% are claimed here. {id: money-zoo-stops; files: desk/day.py, desk/day_zoo.py, desk/intraday.py, desk/orders.py, desk/restop.py, desk/book.py, desk/book_parts2.py, desk/simcity_checks.py, desk/simcity_night.py, desk/simcity_fills.py, desk/emergency.py, tests/unit/test_simcity.py, tests/unit/test_simcity_fills.py, tests/unit/test_simcity_gaps.py, tests/unit/test_emergency.py, tests/unit/test_intraday_zoo.py, tests/unit/test_day.py, tests/unit/test_orders*.py, tests/unit/test_restop*.py, tests/unit/test_book*.py, docs/DECISIONS.md, desk/bar_rounds.py, tests/unit/test_bar_rounds.py; after: money-zoo-costs-apart, money-take-profit-thirds; check: tests/unit/test_bar_rounds.py::test_a_zoo_rules_five_minute_buy_rests_two_atrs_of_its_own_candles}
      Step 3 of the level done (#3106: orders.size takes an optional `level`, the stop rests at the tighter of it and the 10% floor, a level outside 0 to the price raises ValueError; no caller passes one yet). Then remained (met by 816, below): each rule in desk/intraday.py declares a level, day_zoo.py / bar_rounds.py pass it, restop.move keeps a declared level.
      Step 4 done (#3190): `orders.zoo_level` (2 ATR(14) of the line's daily bars, `stop_under`'s 10% the floor, under 15 bars keeps 10%) called only by the zoo's daily buy; `restop.move` keeps a zoo buy's tighter kept level while under the fill. Then remained (met by 816, below): the zoo's five-minute rules (own span, flat by session close, desk/intraday.py) and the chandelier trail (money-stop-ratchet); a restop of an intraday zoo buy also keeps its tighter signal-based level.
      Step 5 done (#3357): a zoo rule's five-minute buy rests 2 ATR(14) of its own candles under the close (`bar_rounds._order` passes `orders.zoo_level`), 10% the floor. Then remained (met by 816, below): a zoo buy in a session's first 14 bars keeps the 10% floor; each rule's own declared level and flat-by-close; the chandelier trail (money-stop-ratchet).
      Ticked by coordinator 816, Tue 8 Dec 04:3x, on main 45362c16 (the runner 03:58: its check passes on main, never handed out): every zoo buy rests `orders.zoo_level` (2 ATR(14) of its own bars, 10% the floor, under 15 bars the floor; daily #3190, five-minute #3357, called by day_zoo, bar_rounds and SimCity's checks); flat by the close is `intraday.run`'s `flat`/`_closing`; no rule declares its own level, so each rests 2 ATR, as this box says of one that declares none; the chandelier trail is money-stop-ratchet's.
- [x] The fees questioned (his Thu 3 Dec: "question the fee/charges logic, as it seems to be very high"): the desk
      never hears IBKR's charge; it prices every leg by `orders_parts.FEES`, IBKR UK's FIXED plan (a London order at
      least 3 pounds, a US one at least 1 dollar), so a one-share zoo trade of IITU (34.66) pays 6 pounds a round trip,
      17% of it. Measured once from outside the repository (A3: scaffolding's output is the evidence): a day's
      executions on the paper account and the commission report IBKR sends with each, read-only questions at 4002,
      set fill by fill beside the model's in DECISIONS with the plan the account is on; FEES then follows the
      measured plan, one home, never a quiet change. HIS SWITCH, Thu 3 Dec 14:1x (IBKR Client Portal, 'Stocks
      (ETFs, Warrants) - Tiered', processed for the next business day): from Fri 4 Dec the account is IBKR Pro
      TIERED, so FEES becomes IBKR UK's published tiered schedule (read on the day, its source and date in the
      comment, exchange and clearing fees included) and the measure uses Friday's fills; the golden figures it moves
      are re-pinned with their reason in DECISIONS (B5)
      {id: money-fees-measured; files: desk/orders_parts.py, tests/unit/test_orders.py, docs/DECISIONS.md; check: tests/unit/test_orders.py::test_the_fee_schedule_is_the_plan_the_paper_account_charges}
      (#2829: 47 London fills all charged 3.00 GBP, FEES["LSE"] exact, unchanged; found, not fixed: a London line quoted in dollars (IDTL) is charged 3 of its currency, a quarter short, R-MONEY-84 in desk/orders.py)
- [x] FAULT, deep SimCity FAILED 02:15 Sat 28 Nov, 'stuck in the worlds, no end in 7200 s' (coordinator 284; the
      fourth time after #1813, #2400, #2410): nobody can tell a hang from a slow night, because `within` keeps the
      last three frames of one thread, and the runner's own dump of every thread (15 s before its 6 h limit) never
      fires behind SimCity's 7,200 s. At the limit, every thread's whole stack is named, so the
      next fix is made from evidence. Gate, written first: a planted work that waits inside a
      nested call times out naming its outermost and innermost frames. No new desk/ file (done, #2440)
      (coordinator 349, 29 Nov 03:5x, O139 e: its runs ended MET, but its check: test does not exist on main; remains only
      that test, written, seen failing with the behaviour planted out, and the tick in the same change; never MET)
      {id: money-deep-stack; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_stuck_phase_names_every_threads_whole_stack}
- [x] FAULT, deep SimCity RED 23:06 Mon 23 Nov (coordinator 173, item 4a): all 20 worlds stop on day 5,
      '2019-05-23: no close of VUAG ... the day has no record' (VUAG 2019 is the keeper's withdrawn day,
      #2088, pattern 13), so 14 scenarios never happen and SimCity proves nothing. A day the store withdrew is
      a scenario the world meets (R-RUNNER-246's hole), never the end of the world. Carded in MONEY, which owns
      the SimCity modules (manifest.toml, the money lane; the lanes guard refuses DATA there). Gate, written
      first: a world whose line has a withdrawn day still lives past it and meets its later scenarios. Check:
      the next deep run's verdict has no 'stops on' line
      (#2187, #2287: a world's market lives every session of a line's venue between its first and last bar; a withdrawn one is a still day at the close before, pinned by a test. Still to read: the next deep run's verdict, which needs the nightly run)
      (coordinator 349, 29 Nov 03:5x, O139 e: its runs ended MET, but its check: test does not exist on main; remains only
      that test, written, seen failing with the behaviour planted out, and the tick in the same change; never MET)
      {id: money-simcity-withdrawn-day; waits: 2026-11-29; files: desk/simcity_incidents.py, desk/simcity_night.py, tests/unit/test_simcity_incidents.py; after: money-rate-once; check: tests/unit/test_simcity_incidents.py::test_a_world_lives_past_a_withdrawn_day_and_meets_its_later_scenarios}
- [x] FAULT, fills-replay FAILED 22:30 Mon 23 Nov (chat 174, verified by coordinator 173, item 5): StopIteration at
      desk/simcity_fills.py:78, next() finds no decision of the fill's strategy name in strategy.today.
      Hypothesis, unproven: the first zoo fill (SPCX 20:41, #2105) is replayed through the daily rule set, which
      has no zoo rule. Gate, written first: a fill by a rule today() does not decide is a named mismatch in the
      replay's verdict, never a crash. Check: the next fills-replay says done
      {id: money-fills-replay-unknown-rule; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py}
- [x] Room in desk/ first (coordinator 165, 21:5x, his 21:3x "Keep cap, auto room-keeper"): the seven
      eponymous rule files no desk or lab module imports leave desk/ with their tests and manifest rows,
      about 550 lines, so the 08:00 data fix and the zoo's own-side card fit under the 18,000 ceiling
      (main 17,951, room -26 with riding PRs). The eleven the zoo imports stay. Gate: the whole check green and
      the desk/ line count on main falls by the deleted lines; a rule the ladder still needs has its catalogue row
      (if one has none, keep that file and say so).
      Two things the deletion meets (read on main by runner ops 168): the ladder's eponymous list reads a
      catalogue row whose Python rule file is gone through the rulebook's spec maker (met on main by #2295,
      R-RUNNER-485, so nothing of it is left to this box); and the swing test file also holds the check that
      every eponymous module declares unique runnable rules, which moves to the Connors test file, never lost.
      Written first (chat 167, 22:0x: today the seven gone raise KeyError weekly_reversal_jegadeesh): the EPON rule
      list is unchanged without the seven files, and each served row gives the same decisions as its Python twin on
      a fixture (the donchian twin test's way), so EPON's book does not change.
      Done in #2830: the seven files, their tests and manifest rows deleted (about 560 lines); the EPON list is unchanged.
      Re-carded (coordinator 475, 1 Dec): R-MONEY-82 met on main (test_lab_ladder_epon.py:163 floor 12); #2710's blocker, test_lab_published_wiring.py:13 reading `rulebook.eponymous()` where spec-only rows need `rulebook.specs()`, is RUNGS's box rungs-published-specs, which this box is after.
      {id: money-epon-room; after: rungs-epon-spec-only, rungs-published-specs; files: tests/unit/test_eponymous_connors.py, desk/eponymous_dan_zanger.py, desk/eponymous_demark_sequential.py, desk/eponymous_kell_breakout.py, desk/eponymous_mansfield_rs_momentum.py, desk/eponymous_minervini_breakout.py, desk/eponymous_swing.py, desk/eponymous_weinstein_stage.py, tests/unit/test_eponymous_dan_zanger.py, tests/unit/test_eponymous_demark_sequential.py, tests/unit/test_eponymous_kell_breakout.py, tests/unit/test_eponymous_mansfield_rs_momentum.py, tests/unit/test_eponymous_minervini_breakout.py, tests/unit/test_eponymous_swing.py, tests/unit/test_eponymous_weinstein_stage.py, docs/lanes/money.md; check: tests/unit/test_eponymous_connors.py::test_every_eponymous_module_declares_unique_runnable_rules}
- [x] The desk's stop and the zoo's stop on one ticker rest apart (coordinator 284, 28 Nov; for zoo-own-side):
      the pretend broker and the Broker interface keep each resting stop by ticker and side, so moving or
      cancelling the zoo's stop never touches the desk's. The paper door has them first (paper-side-stops); its
      contract case in the paper door's contract test is PAPER's, after this box. On main (#2479): the pretend broker rests them apart; the Protocol gains the side methods when PAPER adds them to the door. Edits only, no new desk/ file
      {id: money-side-stops; after: paper-side-stops; files: desk/broker.py, tests/unit/test_broker*.py; check: tests/unit/test_broker.py::test_the_zoos_stop_and_the_desks_stop_on_one_ticker_rest_apart}
- [x] The Broker interface names the side of a stop it moves or cancels (coordinator 358, 29 Nov; for
      zoo-own-side): the pretend broker (#2479) and the paper account (paper-side-moves) each move and cancel
      one side's stop; the interface the day's step stands on says so, and its one contract test runs both, the
      zoo's stop moved and cancelled while the desk's rests (R-RUNNER-437). Edits only, no new desk/ file
      Its only caller names the side too (coordinator 366, 29 Nov; #2608's blind BLOCK, reproduced on main
      ccf65b2d): desk/restop.py moves every line's stop on the desk's side, so a line the zoo alone holds
      raises 'no stop rests to be moved' and stops the whole day's step (pattern 20), and the zoo's one share
      beside the desk's holding sets the desk's stop from the zoo's fill. Each line's stop is moved on its
      own buyer's side, with tests for a zoo-only line and a desk-plus-zoo line; the paper account is held
      to the interface by mypy, not by reading its parameter names. `Restopping.restop` names the side; its callers
      are desk/restop.py and SimCity's check (runner ops 387, K1). Before Mon 08:00
      #2713 (29 Nov) closed on its blind BLOCK: the paper account rests no zoo stop on the zoo's side; re-issued after paper-zoo-stop-rests (coordinator 403)
      {id: money-side-protocol; after: paper-zoo-stop-rests; files: desk/broker.py, desk/restop.py, desk/simcity_checks.py, tests/unit/test_broker*.py, tests/unit/test_restop*.py, tests/unit/test_rounds*.py, tests/unit/test_day*.py; check: tests/unit/test_broker.py::test_every_restopping_broker_moves_one_sides_stop_alone}
      MET on main (coordinator 465, 1 Dec 10:1x): its check passes; the runner found it met and never handed it out
- [ ] The zoo's one-share orders are judged on the zoo's own side (coordinator 163's ruling, 23 Nov 20:3x, his
      'one share each' and 'trade freely across uk and us'; paper only, a MACHINERY TEST): 'held already' reads what
      the zoo holds, never the desk's whole book (the mechanism #2105 fixed for sizing), and the per-line room never
      refuses one share while it is within the zoo's 1,000 pounds and the zoo's total stays within it; the one risk
      gate still judges every order. desk/ is at 100 of its 100 files (18,859 of 30,000 lines): edits only, no new file
      Remains (#2137, #2152): the daily round's pounds-room and total on main; per-side share counts in desk/book.py, once the stops rest apart by side (paper-side-stops, then money-side-stops; coordinator 284, 28 Nov: stops are keyed by ticker alone, so the zoo's one share beside the desk's holding has no stop of its own)
      wire: the desk-day job's zoo round; gate: the evening's 36 refusals (AAPL, TSLA, NVDA among them) replayed as a
      test pass, written first with their refusal words; an A6 blind review before the train
      Blocked (#2379, blind review, reverted): per-side counts need per-side stops and holders first (one broker stop per line under the newest buy's id; day._holders is 'last buyer'; zoo counts can go negative); the intraday round's refusal, PAPER's when this was written (R-MONEY-76), is MONEY's own since the hub split of 28 Nov, in the intraday rounds' module. Waits: operator
      (hub-split 3, 29 Nov, O79: the day's module split, which only re-exports these now; the zoo's round is desk/day_zoo.py, 'held already' and the last buyer desk/day_send.py)
      (coordinator 803, Mon 7 Dec 21:0x, chat 507: its seven-file claim held MONEY's book and orders while MONEY waited
      10 times since 20:00 on 'no work free of the running claims'; pattern 21, cut into its pieces. #3503 lands the
      room half as a test (passes on main, no product change). The rest, read on main: `book.side` gives each line ONE
      side, its opening buy's (`book._hold`), and the zoo's sale sells `held[symbol]`, the whole book's shares, which is
      why `day_zoo`'s buy is refused on any line the desk holds. Three ten-minute pieces, each its own file. Model: opus;
      a Fable blind review each (money path).)
  - [x] Per-side shares: `book.side` counts a line held by the desk and the zoo at once as each side's own shares
      (from each fill's side, a stop's sale on the side that left it), never the opening buy's side for all of them.
      {id: zoo-own-side-counts; files: desk/book.py, tests/unit/test_book_side.py; check: tests/unit/test_book_side.py::test_a_line_held_by_the_desk_and_the_zoo_counts_each_sides_own_shares}
  - [x] The zoo's sale sells the zoo's shares only: a zoo rule's or stop's sale of a line the desk also holds is sized
      from the zoo's side (`book.side`), never `held[symbol]`; the desk's shares and stop are untouched.
      {id: zoo-own-side-sale; after: zoo-own-side-counts; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_sale_of_a_line_the_desk_holds_sells_only_the_zoos_share}
  - [x] The zoo's buy is judged on the zoo's holding: 'held already' for a zoo buy reads the zoo's own shares, so the
      zoo buys a line the desk holds (one share, within its pounds, the one risk gate judging it).
      {id: zoo-own-side; after: zoo-own-side-sale; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_buy_of_a_line_the_desk_holds_is_judged_on_the_zoos_own_holding}
- [x] The pretend broker: fills at the day's prices, rejects, partial fills, disconnection,
      a crash, resting stops, positions, and a position injected behind the desk's back
- [x] The send path: every order through the one gate, sent once however often the desk
      restarts, its fills recorded under the broker's ids - **scene 4 passes**
- [x] The book built from the broker: what is held and what is left, so the gate enforces
      at most five holdings and two buys of one line share one fifth
- [x] The day run: decisions dated that day only, a rule's position read from the book,
      round trips with commission and conversion - **scene 5 passes** (on the fourteen
      months; spread, slippage and UK tax come with the day record)
- [x] Reconciliation, before every order: the desk's book against the broker's positions
      and resting stops, each line that differs named; nothing bought, and no such line
      sold, while they differ (`book.reconcile`, on the send path)
- [x] One rule for "is the book the broker's?", for the pretend broker and the paper account
      alike, entry by entry, the resting stops through it too (`book.differences`; the
      paper lane's R-PAPER-1)
- [x] Any broker behind the send path and the day run, not the pretend one by name, giving
      its holdings and stops as entries, read once for each order (`broker.Broker`; the
      paper lane's R-PAPER-2)
- [x] **The kill switch, before the paper lane sends any order:** one command stops all new
      orders and cancels the open ones, and the desk says so; drilled before FIRST-LIGHT's first
      day and then monthly (EMG-02, canon B1) {id: money-kill; files: desk/kill.py,
      desk/broker.py, desk/book.py, tests/unit/test_kill*.py, tests/unit/test_broker*.py,
      tests/unit/test_book*.py, tests/unit/test_day*.py, manifest.toml}
- [x] The costs whole: a sale's own cost, and spread and slippage on both legs, the stop's sale
      included, in the one cost model; UK tax from a fact on each line (asked of the data lane)
      {id: money-costs; files: desk/orders.py, desk/book.py, tests/unit/test_orders*.py,
      tests/unit/test_book*.py, tests/scenes/test_scenes.py; after: money-kill}
- [x] The day's record (`day.run`): the day reconciled at its end, a mismatch named and its
      profit withheld; else the profit after every cost line, to one rounding policy, beside
      what holding the market earned; the same days replayed to the same records. Scene 6's days
      moved onto the fourteen months, its book checked against the broker's every day - **scenes
      6 and 7 pass** {id: money-record; files: desk/day.py, desk/book.py, desk/orders.py,
      tests/unit/test_day*.py, tests/unit/test_book*.py, tests/unit/test_orders*.py,
      tests/scenes/test_scenes.py, docs/PLAN.md; after: money-costs}
- [x] SimCity, small: one command runs the whole desk's day over all fourteen months of
      rehearsal data against the pretend broker with its faults, every night, and writes one
      record; a census names every part of the money path and turns red when one has no scenario.
      Done in #134; its first night is RED (six lines held against five). Remains: a nightly
      run on his PC with its records kept (the runner's owner); code and data version in the record
      {id: money-simcity; files: desk/simcity.py, tests/unit/test_simcity*.py,
      tests/scenes/test_scenes.py, manifest.toml; after: money-kill, money-record}
- [x] **First, from SimCity's red night:** the send path counts orders still working, so a desk
      that died mid-send never holds more than five lines; any broker says which of the desk's
      own orders are still working; a sale left working by a dead desk with its stop resting under
      it sells twice (the desk ends short): cover that too; SimCity's night turns green and its pin (`SIX_HELD`) goes.
      Done in #163 (a note before each send; after a death the broker cancels what is working;
      night green); remains: a desk not restarted before the next open can still end short (the
      pretend broker should lapse a working order at the day's end, SimCity gain an overnight death);
      the send path's cancels are told only by the leftover order's answer; simcity.py is 399 of 400 lines
      {id: money-working; files: desk/book.py, desk/broker.py, desk/orders.py, desk/kill.py,
      desk/simcity.py, tests/unit/test_book*.py, tests/unit/test_broker*.py,
      tests/unit/test_orders*.py, tests/unit/test_kill*.py, tests/unit/test_simcity*.py;
      after: money-simcity}
- [ ] A holding whose stop was cancelled by hand gets it back the same day, or he is told at
      once (found by SimCity: 98 sessions held with no stop). First step done in #191 (the desk keeps
      every stop's level; a lost stop is on the day's list with stop, shares, level); remains: the
      put-back itself (a way to rest a stop at a level in `desk/broker.py`; `running.recover` on paper),
      the list reaching him (R-MONEY-18); the SimCity census is split (#590). The put-back on paper is on main (#657, running.recover) and the day's list names each bare line (#191); remains: nothing of MONEY's (the Pretend put-back door, `put_stop_back`, is on main; the list reaching him was re-homed to PAPER as R-RUNNER-291 and landed there, #805, the evening message naming each lost stop)
      (plan steward, 27 Nov, builders lead's order: wide globs narrowed to the files the box names: the put-back in day/book/broker, SimCity's census in simcity.py, the check in test_day.py)
      (hub-split, 28 Nov, O79/O77 A5's split (3): SimCity's census is its own box, money-restop-census, after this one)
      {id: money-restop; files: desk/day.py, desk/book.py, desk/book_parts2.py, tests/unit/test_day.py, tests/unit/test_restop.py,
      tests/unit/test_book.py, desk/broker.py, tests/unit/test_broker.py;
      after: money-working; waits: R-MONEY-53; check: tests/unit/test_day.py::test_a_stop_cancelled_by_hand_is_put_back_the_same_day}
- [ ] SimCity's census counts no session held with no stop once a stop cancelled by hand is put back the same day (found by
      SimCity: 98 sessions held with no stop; split from money-restop by hub-split, 28 Nov)
      {id: money-restop-census; after: money-restop; files: desk/simcity.py, desk/simcity_world.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_the_census_finds_no_session_held_with_no_stop}
- [x] A stop is moved only on its buy's own side: one line whose side rests no stop never stops
      the round (O247, 4 Dec 14:40: IDTL's zoo share guarded by the desk side's stop stopped every
      line's day; chat 503, #3128)
      {id: money-restop-own-side; files: desk/restop.py, desk/broker.py, desk/placing.py, tests/unit/test_restop.py, tests/unit/test_rounds_restop.py, tests/unit/test_day.py, tests/unit/test_day_standing.py; check: tests/unit/test_restop.py::test_a_buy_whose_side_rests_no_stop_is_left_and_every_other_line_still_moves}
- [x] Emergencies in numbers: an emergency, a crash and a black swan each defined by measured
      falls, each with its action (EMG-01) {id: money-emergencies; files: desk/emergency.py,
      tests/unit/test_emergency*.py, manifest.toml}
- [x] Halts: a halt is a typed record; while one is in force the desk buys nothing and says so
      every day until it is lifted, and the day's verdict reads it; each morning one list of
      every blocker and every signal it blocked (FIL-08, NS-06, FIL-04, TRD-01). Done in #148;
      remains: a halt cancels no working buy (money-watch), SimCity lives no halted day, NS-10 reads `Record.counts`
      {id: money-halts; files: desk/halt.py, desk/day.py, desk/book.py,
      tests/unit/test_halt*.py, tests/unit/test_day*.py, tests/unit/test_book*.py,
      manifest.toml; after: money-kill, money-record}
- [x] The gate's other limits from canon B1: a day's and a week's loss and an order rate,
      refused at the gate (EMG-04 when live). Built (#467, #564, #478): loss and new-line limits, underlying cap, correlation and volatility sizing in `desk/risk.py`; Standing, per-underlying exposure and the drawdown alert reach the gate on the send path (#632, #661); correlation cap 0.90 reaches the send path (#698); remains: volatility sizing into `orders.size` with its risk-per-trade setting, after the weather box and the golden run {id: money-limits; files: desk/orders.py,
      desk/book.py, desk/day.py, tests/unit/test_orders*.py, tests/unit/test_book*.py,
      tests/unit/test_day*.py, tests/scenes/test_scenes.py,
      desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-record, money-working}
- [x] Each strategy's declaration typed: its bar, holding period, test universe and data; a
      short sale cannot be built at all (STR-03, STR-06); remains: a sale made only from the
      book's holding (orders, day, broker) {id: money-declared;
      files: desk/strategy.py, tests/unit/test_strategy*.py}
- [x] The money invariants property-tested, seeded: positions equal the sum of fills, equity
      equals cash plus market value, profit equals realised plus unrealised less costs, orders
      move only through valid states, sending is idempotent (TST-04, canon B4). Done in #132,
      25 seeded worlds; remains: a fault that can reach a sale or fill in two executions
      {id: money-invariants; files: tests/unit/test_book*.py, tests/unit/test_orders*.py,
      tests/unit/test_broker*.py; after: money-record}
- [x] **The crash watch, on the five-minute data (done in #172, `desk/watch.py`; nothing calls it yet; remains: his word against the market, the sale of every position STP-07, parking one line, a halt cancelling working buys):** every five minutes in trading hours it
      reads the newest bars of every held and watched line and the market's own; a fall that
      crosses the emergency thresholds halts all buying at once, alerts him immediately at
      any hour, and records why; the protective sell across every position (STP-07) acts on
      it once built (EMG-01, EMG-03)
      {id: money-watch; files: desk/watch.py, desk/halt.py, tests/unit/test_watch*.py,
      tests/unit/test_halt*.py, manifest.toml; after: money-halts}
- [x] A position the desk did not make is named and then sold on paper (TRD-06); no signal
      is left half-processed at the day's end (TST-08). Done in #683; open: Pretend takes a stranger sale's shares off the line's stop (R-MONEY-50)
      {id: money-stranger; files: desk/day.py, desk/book.py, desk/orders.py,
      tests/unit/test_day*.py, tests/unit/test_book*.py, tests/unit/test_orders*.py,
      desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-halts, money-working}
- [x] SimCity widened: a hundred seeded worlds with faults and drills, not one rehearsal
      world (TST-05, TST-22). Done in #150; remains: a nightly run on his PC with its records, worlds
      that deal every line's months alike, which worlds and code/data versions in the record
      {id: money-worlds; files: desk/simcity.py, tests/unit/test_simcity*.py;
      after: money-simcity}
- [x] Small and illiquid trades: a trade whose expected gain is under twice its round-trip
      cost is flagged, and no position is above 1% of its line's twenty-day traded value
      (SIZ-10, TRD-10). On main: the 1% cap in `orders.size` (`orders.traded_value`, `LIQUIDITY`, #1690) and in `orders.gate`, which takes `traded` (#1796), fed by `day._buy` (#1918), its check in test_day.py (#2580); the expected-gain flag (TRD-10) is the box money-thin-gain (`orders.thin`, #1891)
      (runner ops 108, 23 Nov, stall watch 01:0x: claim adds tests/unit/test_restop.py; the two running tests' fixtures are PAPER's, set first by paper-small-volume)
      (plan steward, 27 Nov, builders lead's order: wide globs narrowed: orders.size/gate/thin, day._buy, the gain's source in strategy.py, SimCity's traded_value in simcity.py, and the fixtures the box names)
      (hub-split, 28 Nov, O79/O77 A5's split (2): this box keeps the 1% cap fed by `day._buy`, its check in test_day.py;
      SimCity's file and test dropped, which its check does not need; the expected-gain flag is money-thin-gain)
      (coordinator 337, 29 Nov 00:5x, the doctor's real loop: the cap is fed on main (#1918, `day._buy` calls `size` with
      `traded_value`), so a session ends MET and nothing ticks: its named check does not exist. Owed then: that check,
      written in tests/unit/test_day.py, seen failing with the feed planted out, and the tick in the same change; never MET)
      {id: money-small; waits: 2026-11-29; after: paper-running-move; files: desk/orders.py, desk/day.py, tests/unit/test_orders.py,
      tests/unit/test_day.py, tests/unit/test_restop.py; check: tests/unit/test_day.py::test_a_buy_is_cut_to_one_percent_of_the_lines_twenty_day_traded_value}
      (coordinator 354, 29 Nov 04:2x, the doctor's real loop 04:20: #2580 wrote the check under another name; it is the same proof,
      seen failing with day._buy's feed planted out (#2580's body), passing on main b126fd4e; the check points at it and the box ticks)
      (runner ops, 27 Nov: claim gap, strategy.py and its tests are MONEY files (manifest/money.toml:5), no RUNGS request needed)
      (coordinator 54, 22 Nov: not his: SIZ-10 and TRD-10 fix the numbers, a flag under twice the round-trip cost and a cap at 1% of the twenty-day traded value)
- [x] A trade whose expected gain is under twice its round-trip cost is flagged (TRD-10; split from money-small by
      hub-split, 28 Nov): `orders.thin` is on main (#1891) and called in the day's buy with `orders.expected_gain` (#2591); it flags and still sends
      {id: money-thin-gain; waits: 2026-11-29; after: money-small; files: desk/strategy.py, tests/unit/test_strategy.py, desk/orders.py,
      tests/unit/test_orders.py, desk/day.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_buy_whose_expected_gain_is_under_twice_its_round_trip_cost_is_flagged}
- [ ] **`day._stand_down` deleted: a gapped stop sale is judged once, at `book.collect`** (STP-10; re-cut by chat 507,
      8 Dec, from "Time and gaps", whose other parts landed as money-hold-limits and money-gapped-collect): every
      collecting path passes lines, settings and tell (#2555, #2788; running_parts' collect passes them), so `day.trade`
      calls `book.collect(root, broker, archive, settings, tell)` itself and `_stand_down` (desk/day.py:196 call, :295 def)
      and its second gap judgement go. Its five endings never reached this work: two waited on money-gapped-collect (since
      ticked), one on conformance_parts' bare collect (its own records, never the desk's), two ran other cards' carried
      branches. Gate, written first: a gapped stop sale halts buying and is told once, by collect, and `desk.day` holds
      no `_stand_down`
      (coordinator cards, Wed 9 Dec 06:5x, O405/O406): this box is `_stand_down`'s deletion alone. Its last ending (22:03) worked money-no-entry-into-event's carried
      branch and asked for 2019-2023 decision days: that need is money-no-entry-into-event's, now after data-decision-days-2019.
      Start from main; the event-day gate is not this box's.
      {id: money-time-gaps; after: money-gapped-collect; files: desk/day.py, tests/unit/test_day.py, tests/unit/test_day_tell.py, tests/unit/test_day_standing.py, desk/book.py, desk/book_parts2.py, tests/unit/test_book.py; check: tests/unit/test_day.py::test_a_gapped_stop_sale_is_judged_once_by_collect_never_by_the_day}
- [x] Each rule's hold limit from its own sell logic (STP-11, SIZ-09; split from money-time-gaps by hub-split, 28 Nov):
      his ruling Sat 21 Nov 21:33; moves golden days (his yes recorded, R-MONEY-62), B5; eight more rules declared none
      in #2224, #2276, #2288; the Grimes rules' hold limits move what they need into its parts file (runner ops 168, below)
      {id: money-hold-limits; waits: 2026-11-29; after: money-epon-room; files: desk/strategy.py, tests/unit/test_strategy.py, tests/unit/test_strategy_hold.py,
      desk/eponymous_*.py, tests/unit/test_eponymous*.py, desk/grimes.py, desk/grimes_parts.py, tests/unit/test_grimes*.py,
      tests/scenes/test_scenes.py; check: tests/unit/test_strategy_hold.py::test_every_rule_declares_a_hold_limit_from_its_own_sell_logic}
      (runner ops 168, 23 Nov 22:0x, chat 167's order: desk/grimes.py holds 799 of its 800 lines, so the Grimes rules' hold
      limits move what they need into desk/grimes_parts.py (manifest row claimed); desk/ room comes from money-epon-room, above it in this book)
      (runner ops 106, 23 Nov, coordinator 103's D1: claim widened to the files its Remains name, the rules' sell logic and book.collect; the golden days move on his recorded yes)
      (coordinator 54, 22 Nov: settled: his yes to the golden days moving is recorded in STATUS, R-MONEY-62)
- [x] A gap that jumps the stop is judged at `book.collect` by `orders.gapped` (STP-10; split from money-time-gaps by
      hub-split, 28 Nov): once the callers pass lines, settings and tell, `orders.gap_loss`/`gapped` read at `book.collect`,
      and SimCity's gap scenario holds it against the loss limit
      (hub-split 3, 29 Nov, O79: SimCity's gap scenario is desk/simcity_checks.py)
      Done in #2788: SimCity's gap scenario holds a stop sold past the loss limit as halting buying. `day._stand_down` stays until money-time-gaps.
      {id: money-gapped-collect; waits: 2026-11-29; after: paper-collect-callers; files: desk/orders.py, tests/unit/test_orders.py, desk/simcity_checks.py,
      tests/unit/test_simcity.py, tests/unit/test_simcity_gaps.py, desk/book.py, tests/unit/test_book.py; check: tests/unit/test_simcity_gaps.py::test_a_gap_past_the_stop_is_judged_at_collect_against_the_loss_limit}
- [x] Fills realistic: spread and slippage in every fill, from the one cost model (TRD-09)
      {id: money-fills; files: desk/broker.py, desk/orders.py, desk/book.py,
      tests/unit/test_broker*.py, tests/unit/test_orders*.py, tests/unit/test_book*.py,
      tests/unit/test_day*.py, tests/scenes/test_scenes.py,
      desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-invariants, money-working}
- [x] The golden reference run committed; a change to a size, a stop or a threshold is
      replayed on it before it lands (TST-21, GOV-09, canon B5)
      {id: money-golden; files: *; after: money-fills, money-limits, money-halts}
- [x] Every trade's whole story: signal, intent, risk decision, order, fill and the bar it
      read, linked by ids; profit attributed by strategy, line, holding time and cost
      (TRD-11, TRD-12, DQ-08) On main: `book.story`/`attributed` (#1468); `book.told` trade stories with strategy, bar read and days held, run in SimCity (#1486); `book.chain` decision-time id chain in story.csv (#1509). Step 1 on main (#1716): chain kept before the send (`book.intend`), strangers chained. Step 2 on main (#1777): the sized shares as `Link.asked` beside `filled`. Step 3 on main (#1805): SimCity's trips scenario attributes profit by strategy, line, holding time and cost (`book.attributed`).
      {id: money-story; files: desk/story.py, desk/book.py, desk/day.py,
      tests/unit/test_story*.py, tests/unit/test_book*.py, tests/unit/test_day*.py,
      desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-fills, money-limits}
      (coordinator 54, 22 Nov: settled: its Remains were rewritten to name the real jobs, #1573)
- [x] Money honestly counted: interest on idle cash, with the risk-free rate in every
      Sharpe; currency gains and losses on dollar holdings reported apart from trading
      profit; a fall from the book's highest point alerted on paper (BIC-03, BIC-04, BIC-05). BIC-05 on main (#1516); BIC-04 on main for closed trades (#1542, #1569) and open holdings (#1596); BIC-03 interest told daily at `RISK_FREE` beside profit (#1560, #1584), its own column beside profit (#1861, #3488); `RISK_FREE` in every Sharpe is R-MONEY-65, ticked; the saved record is money-saved-fx. Ticked by chat 507, 8 Dec: its check passes on main
      (plan steward, 27 Nov, builders lead's order: SimCity globs dropped, the box names no SimCity work; interest is the day's column, its check in test_day.py)
      (hub-split, 28 Nov, O79/O77 A5's split (3): the book's file and test dropped: its last steps named the day's column and lab/'s Sharpe, no book work)
      (hub-split 3, 29 Nov, O79: the day's module split; RISK_FREE and the told drawdown, currency and interest are desk/day_told.py)
      {id: money-honest; waits: R-MONEY-65; files: desk/day_told.py, tests/unit/test_day.py,
      tests/scenes/test_scenes.py; check: tests/unit/test_day.py::test_interest_is_its_own_column_beside_profit_at_risk_free}
- [x] Currency and interest kept in the day's saved record, beside profit, so a later day
      reads them back unchanged; no golden day's numbers move (R-MONEY-66, split from
      money-honest by runner ops Sun 22 Nov 08:5x: that box's claim lacked these files and
      ended red twice; its other remains wait on the operator's golden ruling and on lab/).
      {id: money-saved-fx; files: desk/day.py, desk/day_parts.py, desk/day_money.py,
      tests/unit/test_day*.py, desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml;
      after: money-fills}

- [x] **ONE DOOR FOR PRICES, slippage** (his 22 Nov ~10:00, "paramount": every price is read from market_history.db or market_live.db alone): `lab/slippage.py:104` reads `bars.daily(home / keeper.HOT, line)`,
      not the `daily/*.csv` files nothing writes any more; wire: its study; gate: its contract test on a database fixture
      {id: money-door-slippage; files: lab/slippage.py, tests/unit/test_lab_slippage*.py}
- [x] **The day's money prices at the rate it is handed** (one door for the pound, step 1 of 2; re-cut by chat 507, 8 Dec:
      money-door-pound ended six times BLOCKED, each run threading `home` through callers outside its claim):
      `day_money.worth`, `heat`, `fx_split` and `idle_interest` take `rate: book.Rate` from their caller in place of
      `book.rate(root, ...)` and `book.rates_kept`, a day with no rate still that rate's ValueError (NO_RATE_OWED, the heat
      None, the split and the interest None); day.py's record, `beside`, day_parts' two calls and day_told's `_currency`
      and `_interest` hand `book.pounds_per(root)`, so only where the read is made moves. Gate, written first: a planted
      rates file says one rate and the handed rate another; the worth, heat, split and interest use the handed one
      {id: money-pound-day-money; files: desk/day_money.py, desk/day.py, desk/day_parts.py, desk/day_told.py, tests/unit/test_day_money.py; check: tests/unit/test_day_money.py::test_the_days_money_prices_at_the_rate_it_is_handed_never_the_rates_file}
- [ ] **One door, the desk's pound** (step 2 of 2; his 22 Nov "paramount": every price from the databases alone): the rate
      the day hands down comes from the database (`keeper.pound`, the Desk's `rates` door), never `rates.csv`, which stays
      an audit record: `day.run` and `day.trade` take `rate: book.Rate` from their callers (rounds, SimCity's world and
      command, the scenes) and hand it to step 1's readers and the book's priced fills. SimCity's own rates already
      come from `keeper.pound` (#2149). Gate, written first: rates.csv disagreeing with the database loses
      {id: money-door-pound; after: money-pound-day-money, money-time-gaps; files: desk/day.py, desk/day_parts.py, desk/day_told.py, desk/book.py, desk/book_parts.py, desk/rounds.py, desk/simcity_world.py, desk/simcitycmd.py, desk/simcity_fills.py, tests/scenes/test_scenes.py, tests/unit/test_day.py, tests/unit/test_book.py, tests/unit/test_simcity.py; check: tests/unit/test_day.py::test_rates_csv_disagreeing_with_the_database_loses}
- [x] **Fault, the deep run (A3: a red deep test is a fault):** (#1813: ledger opened once per change, 50,412 -> 228 opens on the fixture night) deep SimCity on 067062cd ended 22 Nov 22:37
      "stuck in the worlds: no end in 7200 s" at `desk/book_parts2.py:48` (`_ledger`). The ledger file is read and
      parsed whole on every `book.fills` and `book.found` call, and the day and the book call them about twenty
      times a simulated day (desk/day.py:94-491, desk/book.py:145-441, desk/day_money.py:36, 79), so a world's
      fourteen months re-read a growing file thousands of times: the twin of #1755 and #1704 (failure pattern 26).
      Fix at the source: the ledger is read once per change of the file, never once per call; no retry, no longer
      timeout, no second reader. Gate: a test, written first, where a planted ledger of 2,000 fills is opened at
      most once across a simulated day's calls with no fill written, and once more after `_record` adds one
      {id: money-ledger-once; files: desk/book_parts2.py, desk/book.py, desk/day.py, desk/day_money.py,
      tests/unit/test_book*.py, tests/unit/test_day*.py, tests/unit/test_simcity*.py}

- [x] **Grimes's ten in the zoo (coordinator 103 G1 ruling, 22 Nov 23:5x; G27):** (met by #1696: `desk/intraday.py` imports `GRIMES` and `test_intraday_zoo.py` names all ten; found by #1900's run, test run on main by runner ops 112, 23 Nov) `manifest.toml:107` says the zoo
      holds "Grimes's ten among the daily", but `desk/intraday.py` imports nothing of `desk/grimes.py`, so that line is
      false and #1783's guard (every desk rule reached by the rulebook or the zoo) is red on main. Wire the zoo in
      `desk/intraday.py` to reach `desk/grimes.py`'s ten setups (the AG catalogue) as daily rules; the zoo stays OFF
      (ZOO_ON off by default; Z2 and a zoo-on rehearsal GO unchanged), one share, a paper MACHINERY TEST, never
      evidence (CANON B6). No exemption in the guard (a loosening). Gate: a test, written first, red on main, where
      the zoo's listing names all ten setups. Opus, A6 blind review (money path). #1783 relabels after this lands
      desk/grimes.py is at 799 lines: what moves out goes to desk/grimes_parts.py, registered in the manifest first
      (money-grimes-zoo waits to 2026-11-24: 2 sessions in a row landed no change, the doctor asks why)
      {id: money-grimes-zoo; files: desk/intraday.py, desk/grimes.py, desk/grimes_parts.py, manifest.toml, tests/unit/test_intraday*.py,
      tests/unit/test_grimes*.py}
- [x] **SimCity's gaps on lines before their first bar** (coordinator 107 E1, deep 23 Nov 00:44, SIMCITY RED):
      the night's gap scenarios pick 2MU, 5QQQ, IB1T, SMGB, SPCX and VHYG on days before their first bar ("no bar
      before the gap day, its gap is unrunnable", 8-9 of 20 worlds, first world 1), and its conformance scenario
      stops on a line with no bar the session before ("the desk stops on no day", 20 of 20 worlds, world 0 day 56:
      SMGB has no bar of 2019-08-02). Hypothesis: the scenarios choose lines unlike the trading day, which leaves a
      line out until its first bar; the trading day itself is not affected. Also judge here "a gap down to the low
      leaves a stop's loss inside the gap limit" (3 worlds, first world 1) and say whether "0 round trips, five rules
      never held a line" is these halts or a fault of its own. Fix where the line is chosen, never a special case per
      line; if the fix needs a file outside this claim, stop and say so. Gate: a test, written first, red on main,
      replaying world 0 to day 56 and world 1's gap scenario on a fixture with a late-starting line
      Remains: world 0 halts at day 870 (no close of VUAG) and the world-1 gap-limit finding needs a replay (#1909).
      {id: money-simcity-firstbar; files: desk/simcity*.py, tests/unit/test_simcity*.py}
- [x] **Shares under a broker stop, taken in and sold** (coordinator 107 E1, deep 23 Nov 00:44): "shares the book
      lacks, under a stop at the broker, are taken into the book and sold" in 6 of 20 worlds, first world 4: the
      stranger path adopts shares that already sit under a working stop and sells them, which can sell twice. Find
      where the adoption reads the broker's stops; a stranger under a stop is booked with that stop, never sold on
      top of it. Opus, A6 blind review (money path). Gate: a test, written first, red on main, replaying world 4
      {id: money-stranger-stopped; files: desk/book.py, desk/book_parts2.py, tests/unit/test_book*.py,
      desk/simcity*.py, tests/unit/test_simcity*.py}
      (#2298: shares the desk's own resting stop covers are no stranger, several stop entries summed, only the excess beyond max(book, stop) is sold. Open, not this box: booking the stop-covered shares with their stop needs desk/day.py)
- [x] **Scenarios for four book parts** (coordinator 107 E1, deep 23 Nov 00:44 census: 67 parts, 4 with no
      scenario): `book.attributed`, `book.chains`, `book.conformance_cost` and `book.told` are run by no SimCity
      scenario; give each one in the night's census, no change to the parts themselves. Gate: the census test
      names zero parts without a scenario. That gate holds the standing rule too: every box adding a public
      function to strategy, orders, broker, book, day or kill also claims `desk/simcity*.py` and
      `tests/unit/test_simcity*.py`, one session at a time
      {id: money-census-book; files: desk/simcity*.py, tests/unit/test_simcity*.py}
- [x] THE STORE'S CSV HALF UNUSED BY MONEY: `desk/halt.py` writes its file without `store._write`, and the
      scenes read their prices through the history database (`bars.writing`, `universe_parts.read` or `store.judge`),
      never `store.prepare` or `store.read`; gate: neither file names those three
      (split from data-door-writer by runner ops 112; moved from DATA's book to MONEY's by runner ops 122, 23 Nov:
      manifest.toml gives these files to the money lane)
      {id: money-door-writer; files: desk/halt.py, tests/unit/test_halt*.py, tests/scenes/test_scenes.py}
- [x] **The loss limit says which session** (coordinator 128 DL1 ruling (iii), 23 Nov 08:4x): London's buys were
      refused at 08:13 by the one-session cool-off working as built (Friday's session lost 386.17 pounds), but the
      refusal said "lost this day". Words only, no behaviour change, golden unchanged, line-neutral: the refusal and
      the alert from `risk.loss_limit` say "lost in the last session" (with its date where the caller has it), and
      the `Standing.day_loss` comment and `day_parts.standing` docstring say "the last published session's loss",
      never "since the day's open". Gate: a test, written first, red on main, pins the new words
      Remains: none (#2009; the caller has no session date, so none is added).
      {id: money-loss-words; files: desk/risk.py, desk/day_parts.py, tests/unit/test_risk.py, tests/unit/test_day_standing.py}
- [x] The zoo counts its own 20 lines (card money-zoo-cap-20, R-RUNNER-506; his 24 Nov 11:4x 'Yes zoo cap to 20'
      and 11:5x 'this is a test environment that paper trades so you can loosen the [n]umber of trades and
      portfolio sizes as required'): in desk/orders.py's ZOO_ROOM the zoo counts its own lines apart from the
      desk's holdings (which stay 5): at most 20 zoo lines, 20 new a day (was 10), 5,000 pounds (was 1,000), one
      share per order (B6). The desk's own rules, the risk gate and the kill switch do not change. His words
      quoted in docs/DECISIONS.md in the same PR; money path: A6 blind review. Gate, written first: one test per
      zoo setting; the zoo refused at its 21st line and not at the desk's 6th; the desk still refused at its 6th
      Remains (#2177): the intraday zoo round passes no round cap to day._send (desk/running.py:336, up to 20 one-share buys a step; R-MONEY-78).
      {id: money-zoo-cap-20; files: desk/orders.py, tests/unit/test_orders*.py, tests/unit/test_day_standing.py, docs/DECISIONS.md; check: tests/unit/test_orders.py::test_the_zoo_is_refused_at_its_21st_line_and_the_desk_at_its_6th}
- [x] One order cap per desk step, MONEY's half (card money-step-round, R-RUNNER-576; coordinator 333, Sat 28 Nov,
      before Mon 30 Nov 08:00, pattern 24): a day round and the again round take the step's one round list, as the
      intraday round does, so every send of a step counts against the one paper.MAX_ORDERS (7 market orders, 120 s
      each, under the step's 900 s); unhanded, a round keeps its own list as today. Money path: A6 blind review.
      Gate, written first: a day round handed a list already holding MAX_ORDERS sends nothing and carries its orders
      Done (#2547): day.trade takes the step's list; remains in PAPER's paper-step-one-cap (running.py hands it to _round, again rounds, _intraday).
      {id: money-step-round; files: desk/rounds.py, desk/day.py, tests/unit/test_rounds_again.py; check: tests/unit/test_rounds_again.py::test_a_round_handed_a_full_step_list_sends_nothing_and_carries_its_orders}
- [x] A round the step's list carried is owed again (card money-again-carried, R-RUNNER-576; coordinator 339, Sun 29
      Nov 01:1x, before Mon 30 Nov 08:00): #2556's blind review BLOCKED paper-step-one-cap on two roots here. An
      again round that meets the step's list spent still records 'orders <venue> again' (desk/rounds.py), so the
      orders it carried never go that day (London 10 and New York 6 on the first clean step: 2 lost); and intraday
      orders, sells too, carried by a spent list never reach the morning's list. A round records itself made only
      for what it sent; what it carried stays owed. Money path: A6 blind review. Gate, written first, through the
      real cap (no stubbed round): a step whose list is spent by the day round leaves the again round owed, and the
      next step sends its carried orders
      Done (#2569): an again round that carried orders records 'again, carried' and stays owed. Still open elsewhere: intraday orders carried by a spent list never reach the morning's list (desk/bar_rounds.py, R-MONEY-80 to PAPER).
      {id: money-again-carried; files: desk/rounds.py, tests/unit/test_rounds_again.py; after: money-step-round; check: tests/unit/test_rounds_again.py::test_an_again_round_the_step_list_carried_is_owed_next_step}
- [x] SimCity covers four data faults (card simcity-data-gaps, R-RUNNER-336; his Thu 19 Nov 13:00 ask 5): (1) a
      keeper window cutting a line's full history; (2) a unit change, pence against pounds; (3) a rolled bar
      that disagrees with a held one; (4) the hourly P&L on mixed bases. The desk refuses or names each, never
      trades on it; the night's census names the four, RED before their fixes and GREEN after
      Done (#2603): the four data faults are one of `simcity.EVENTS`, so the night lives them and the census names them.
      {id: simcity-data-gaps; files: desk/simcity.py, desk/simcity_incidents.py, tests/unit/test_simcity.py, tests/unit/test_simcity_incidents*.py; check: tests/unit/test_simcity.py::test_the_nights_events_live_the_four_data_faults}
- [x] SimCity's full run outlives its limit (card simcity-full-phase-limit, R-RUNNER-438; coordinator 225, 27 Nov
      02:5x: LIMIT is NOT raised, pattern 24): a weekend `desk.simcity --full` ends inside the runner's 6 h and
      SimCity's own phase limit still names a real hang. Time one deep world on #2187's parent and merge, same
      seed and prices; profile one world's own body and fix the biggest cost at its source, or let the limit
      follow the worlds asked (one named per-world allowance, never a bigger constant). No clamp, no try/except
      Remains (#2474, per-world allowance on main: PER_WORLD 360 s x worlds asked; a night of 20 keeps 7200 s): on a machine with the store, time ONE world on #2187's parent and merge, profile its body, fix the biggest cost red-first, find why the book is not the broker's on 1,638 of 1,939 days; then lower PER_WORLD to what a world takes.
      {id: simcity-full-phase-limit; files: desk/simcitycmd.py, desk/simcity.py, desk/strategy_parts.py, tests/unit/test_simcity_cmd.py; check: tests/unit/test_simcity_cmd.py::test_the_full_run_ends_inside_its_time_and_the_limit_still_names_a_hang}

- [x] A round never sends more orders than its step's time allows (coordinator 93's 20:5x ruling, option 2;
      failure pattern 24): each market order waits for its fill and the runner ends the desk step at its time, so a
      round sends at most the step's time over the fill wait, the desk's own orders first; the rest are not sent, each
      kept in the day's record as carried and sent once more at the next step as <id>-r1. Rejected: zoo orders that do
      not wait (a second send path), a longer timeout. Built: the cap in the day's send and its carried list (#1823,
      #2036, #2084), its constants in paper's module beside the fill wait (#1906, #2008), the carried ids resent by the
      round owed again (R-RUNNER-473). Left at the time: an A6 blind review of the money path, then a zoo-on rehearsal that says
      GO before the zoo returns (waits: operator)
      (hub split, 28 Nov: the daily rounds and the round owed again left the step's file for desk/rounds.py, MONEY's,
      so this box is back in MONEY's book, its check beside the resend's tests)
      (coordinator 837, 8 Dec: the wait lifted by his 8 Dec 'nothing waits on a person': no hard line here, paper only; the
      rehearsal's own GO is the gate, never a person)
      (coordinator, Wed 9 Dec 07:xx: ticked: #3813 landed its check; its A6 blind review of the whole cap and a zoo-on rehearsal's GO are under MONEY's found, not fixed.)
      {id: money-round-cap; files: desk/rounds.py, tests/unit/test_rounds*.py;
      check: tests/unit/test_rounds_again.py::test_carried_orders_are_resent_once_at_the_next_step}
- [ ] His ten London lines trade in the zoo (his words, Mon 30 Nov 09:5x: "Please add the other ten into the zoo
      please"). `zoo_lines()` takes each studied line the master marks ISA (DATA's data-ibkr-capacity records
      them, cited), by the master's facts as today; a line not marked ISA stays out and is named. Paper only, one
      share each, behind the zoo's one switch: a MACHINERY TEST, never evidence (B6). The zoo's 20-line room (money-zoo-cap-20's)
      is unchanged (it counts holdings). The zoo-count pins (test_intraday_zoo, test_day_standing,
      SimCity's) read the count from the master, never a fixed number, so DATA's record moves none of them. Money
      path: A6 blind review. Gate, written first: the zoo names every studied line the master marks ISA, none other
      {id: money-zoo-his-ten; files: desk/intraday.py, desk/simcity*.py, tests/unit/test_intraday_zoo.py, tests/unit/test_day_standing.py, tests/unit/test_simcity*.py, docs/DECISIONS.md;
      check: tests/unit/test_intraday_zoo.py::test_the_zoo_takes_every_studied_line_the_master_marks_isa}
- [x] ONE INSTRUMENT MASTER FOR THE MONEY PATH (O217; the blind review of #2859, 3 Dec): the zoo may trade a line
      outside the desk's own, yet the money path reads the desk's lines alone, so a paper fill on such a line stops
      the risk gate on every later send ('the ledger trades lines the desk was not given'), leaves go-flat unable to
      sell anything (safety B1), and fails the evening message, the round owed again and each step's stop move.
      `desk/lines.py`, the one instrument master, names every line the desk may trade, its own and the zoo's, each
      the master's typed line with its venue, currency, and ISA and retail status as recorded, never guessed; the
      zoo picks only from it, and the gate's standing, go-flat, the messenger, the rounds and the stop's move read
      it. Widens nothing today. The master's list (DATA's file) and go-flat's and the messenger's reads (PAPER's)
      ride in the coordinator's one build, never a lane's. Paper only; money path: A6 blind review. Gate, written
      first: a fill on a zoo line outside the desk's lines is read by the gate, sold by go-flat, and fails no
      message, round or stop move
      {id: money-instrument-master; files: desk/intraday.py, desk/day_parts.py, desk/rounds.py, desk/bar_rounds.py, tests/unit/test_day_standing.py, tests/unit/test_intraday_zoo.py;
      check: tests/unit/test_day_standing.py::test_a_fill_on_a_zoo_line_outside_the_desks_own_blinds_neither_the_gate_nor_go_flat} Met by #2876 (coordinator 541, 4 Dec: its check passes on main)
- [ ] The zoo's room grows with its lines, so the soak test takes every line it may trade (his Tue 01 Dec
      20:2x "Yes, card it", to "stretch zoo trades and conformance trades to more and more fills to soak test the
      desk"; his 24 Nov 11:5x "you can loosen the number of trades and portfolio sizes as required", paper only):
      the zoo's room names at most 20 lines, while the zoo takes 19 today and 29 once money-zoo-his-ten lands, so
      the room, not the rules, caps the fills. The room's line count is read from the zoo's own lines, never a
      hand number; one share each, the one risk gate and its order-rate limit unchanged; a MACHINERY TEST.
      Gate, written first: a zoo of more lines than 20 is given room for each of them.
      {id: money-zoo-room-lines; files: desk/orders.py, tests/unit/test_orders.py; after: money-zoo-his-ten; check: tests/unit/test_orders.py::test_the_zoos_room_names_every_line_the_zoo_may_trade}
- [x] EVERY READER OF THE LINE LIST READS THE MASTER'S TRADED LINES (O217; the builder of money-instrument-master,
      3 Dec, named them): the master's list of traded lines (`lines.TRADED`) is read by the zoo and the gate, yet the
      keeper's daily save and polled rounds, the day's own line list (its archive, read by the ledger's sums, the
      day's worth and heat and the stop's move), the paper broker's listings and the ledger's collection of fills
      still read the desk's own lines; so once the master widens, a zoo line gets no daily bars, no listing to be
      sent on, a held one stops the whole day's record (pattern 20) and its gap past the loss limit is never checked.
      Each reads the master's list; the desk's own rules still decide only on the desk's own lines. Widens nothing
      today. The keeper and the bar pulls (DATA's files) and the running step, the day's check and the price door
      (PAPER's) ride in the coordinator's one build, never a lane's. Paper only; money path: A6 blind review. Gate,
      written first: with one more traded line planted, the keeper saves and polls it, its listing is asked, its
      fills are collected, and a day holding it runs and publishes, no desk rule deciding on it
      {id: money-traded-readers; files: desk/day.py, desk/simcity_fills.py, desk/simcitycmd.py, tests/unit/test_day_standing.py, tests/unit/test_simcitycmd.py;
      check: tests/unit/test_day_standing.py::test_a_line_the_master_trades_beyond_the_desks_gets_bars_a_listing_and_a_day} Met by #2884 (coordinator 541, 4 Dec: its check passes on main)
- [x] Easing 3's desk side (O193; his 16 Nov 19:20 yes, kestrel2_notes/archive/ladder-easing-16nov.md): a cell the
      ladder calls INCUBATE trades on paper at its small fixed size on its own book line, apart from the desk's and
      the zoo's, through desk/incubation.py (on main since #2386, called by nothing but its test). Paper only, behind
      its own switch, never evidence (B6). Money path: A6 blind review. Gate, written first: an incubated rule's
      paper fill lands on its own book line and nowhere else
      No caller hands day.trade a rule until money-incubation-side is done (blind review of #2843).
      {id: money-incubation-wired; files: desk/incubation.py, desk/day.py, tests/unit/test_incubation.py; waits: 2026-12-03;
      check: tests/unit/test_incubation.py::test_an_incubated_rules_fill_lands_on_its_own_book_line}
- [x] Incubation is a third side at the gate (blind review of #2843): the book knows two sides, so an `inc_` buy
      takes one of the desk's five holdings, is judged on the desk's loss standing, and its profit lands in the
      desk's day record (B6: never evidence); and a line it holds refuses the desk's own buy, where the zoo yields.
      Money path: A6 blind review. Gate, written first: an incubated holding takes none of the desk's room, loss
      standing or profit, and yields its line to a desk buy
      Done in #2997 (#2978 landed the side and yield first). Later, separate cards: incubation.held and day_send._holders go by the last buy while book.side goes by the opening buy (differ only when shares are adopted onto an incubated line); day_parts._part's fallback for a record with own withheld puts incubation's pounds in the desk's part; the inc stop shares the desk's side in desk/broker.py (zoo-own-side).
      {id: money-incubation-side; files: desk/book.py, desk/day_parts.py, desk/day_send.py, desk/day_zoo.py, desk/incubation.py, tests/unit/test_book.py, tests/unit/test_day_standing.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_an_incubated_holding_stands_apart_from_the_desks_room_loss_and_profit}
- [x] Easing 8 (O193): the cost model checked against the paper ledger's real fills: `lab.slippage` run on the
      ledger, its measured slippage recorded in DECISIONS beside the model's; a gap over the model is a named
      MONEY box, never a quiet change to the charges
      Done (3 Dec): 150 fills measured 0.2721% against the model's 0.1340%, gap +0.1381% (one standard error); charges unchanged, the gap named money-slippage-at-the-fill in DECISIONS
      {id: money-costs-calibrated; files: lab/slippage.py, tests/unit/test_lab_slippage.py, docs/DECISIONS.md; waits: 2026-12-03; check: tests/unit/test_lab_slippage.py::test_the_ledgers_measured_slippage_is_set_beside_the_cost_model}
- [x] Each paper fill's slippage measured at its own moment (Easing 8's gap, +0.14% over the model on 3 Dec): set
      each fill against the market's price at the moment it was made, not the day's close, with the spread and standard
      error of the gap computed by lab.slippage itself, never by scaffolding; the charges kept or changed only by that figure.
      Each fill's moment is its order's first fill time from paper-fill-moments' reader (landed #3580), joined on the
      fill's order id: no fill gains a field, an order with no kept time is named and left out, never given a moment
      {id: money-slippage-at-the-fill; files: lab/slippage.py, tests/unit/test_lab_slippage.py, docs/DECISIONS.md; check: tests/unit/test_lab_slippage.py::test_each_fill_is_measured_at_its_own_moment}
- [x] The day's record leaves conformance's shares out (405/459, his 06:1x Tue 1 Dec "investigate and fix"):
      the records of 26, 27 and 30 Nov name SMGB as differing and withhold the profit, so the ten-clean-days
      verdict has counted 0 since: the broker holds 33 SMGB, conformance's own buy of 25 Nov, and the day's
      reading (book.reckon, used by day.publish) sets the desk's book against every holding at the broker. The
      morning check already sets conformance's own holdings apart (the book kept in the folder beside the desk's
      records). Reproduce first (A2): a test plants a broker holding owned by conformance's book beside the desk
      and none in the desk's; the day's record then names no line and carries its profit, while a holding nobody's
      book owns is still named. One home for whose shares are whose; no special case for SMGB. Money path: A6
      blind review. #2767 went red on unit 5/8: test_simcity_incidents._masked stands in for book._compare with
      (root, broker) only, so the new beside argument breaks it; that test file is claimed so the mask passes every argument
      {id: money-day-beside; files: desk/book.py, desk/day.py, tests/unit/test_book.py, tests/unit/test_day.py, tests/unit/test_simcity_incidents.py;
      check: tests/unit/test_day.py::test_the_days_record_leaves_out_the_shares_conformances_own_book_holds}
- [x] SimCity's stops in gaps (O200, coordinator 469; deep run on ccc8ef39, 1 Dec 00:13, RED): "a gap down to the
      low leaves a stop's loss inside the gap limit" broke in 13 of 20 worlds (first world 0; first seen 23 Nov,
      left as money-simcity-firstbar's remainder, never carded) and "a gap through a stop sells at the open below
      it" in 1 (world 6). Reproduce first (A2): replay world 0's and world 6's gap days on a fixture and say which
      is wrong, the desk's stop or the promise's judging of it (a line held from before the gap day, its stop
      moved since). Fix where the wrong value is made, never a special case per world or line; if the fix needs
      a file outside this claim, stop and say so. Money path: A6 blind review. Gate, written first, red on main
      Half done in #2799: the gap-limit promise now judges a held line against its buy price (was the prior close, 13 of 20 worlds). Left at the time: "a gap through a stop sells at the open below it" (world 6) did not reproduce on fixtures; cause unproven. #3196 pinned the gap-limit half with a test (worlds 0-2, no breaks); the gap-through scenario over 20 worlds of the short fixture broke nothing. Left at the time: the deep run of 4 Dec 23:02 still breaks "a gap through a stop sells at the open below it" in 2 of 20 worlds (first world 10, data/desk/simcity.csv); reproduce world 10's gap day from the deep market first (A2), then fix at the source (coordinator 650: the old check passed on main, so the box was never handed out).
      Done in #3293: the gap-through scenario skips lines shut for a holiday (`_trading`); worlds 1, 2, 8, 17 clear. Left at the time: lower EVENTFUL in desk/simcity.py from 8 to 7 and repin tests/unit/test_simcity.py's seeded worlds (#3298's remainder, coordinator 680); found, not fixed: `_told` breaks "each trade is told..." in nearly every world on today's store.
      T0 again (coordinator 716, Sat 5 Dec 14:3x, chat 505): SimCity deep RED Fri 4 Dec 23:02 on 7678a3b0 with "a gap through a stop sells at the open below it"; its wait is dropped.
      Done (5 Dec, his "fix at root ... loop on simcity until green"): the 4 Dec red ran on 7678a3b0, before #3293; world 10 lived again on the real store meets no gap-through break. The `_told` break behind it is fixed: BIC-03's interest promise read a capital of 10,000 while the desk lives on 234,000, so a first day spending over 10,000 earned nothing (worlds 2, 10); it is judged at the room's capital (test_the_first_days_interest_is_judged_at_the_desks_own_capital). Left at the time only: EVENTFUL 8 to 7 and test_simcity's seeded worlds re-pinned; the box stays open for it.
      (coordinator, Wed 9 Dec 07:xx: ticked: #3293 and #3377 landed its check and world 10 lives clean; EVENTFUL 8 to 7 with the seeded worlds re-pinned is under MONEY's found, not fixed.)
      {id: money-simcity-gap-stops; files: desk/simcity_night.py, desk/simcity_checks.py, desk/orders.py, tests/unit/test_simcity_gaps.py, tests/unit/test_orders*.py, desk/simcity.py, tests/unit/test_simcity.py;
      check: tests/unit/test_simcity_gaps.py::test_a_gap_through_a_stop_in_the_deep_markets_world_10_sells_at_the_open_below_it}
- [x] SimCity's cancelled order (O200, coordinator 469): "an order cancelled unfilled is named that day, and the
      book stays the broker's" broke in 1 of 20 worlds (world 15) on the same deep run; 11,065 days of 38,800 had a
      book that was not the broker's. Reproduce world 15 first (A2) and say whether the desk or the incident is
      wrong; fix at the source. Money path: A6 blind review. Gate, written first, red on main
      {id: money-simcity-cancelled; files: desk/incidents/cancelled.py, tests/unit/test_simcity_incidents.py;
      check: tests/unit/test_simcity_incidents.py::test_an_order_cancelled_unfilled_is_named_and_the_book_stays_the_brokers}
      Done in #2790 (coordinator 481, 2 Dec: its check green on main 4f1483a8; blind APPROVE e5e31b90).
- [x] SimCity's incidents that plan a conformance run hold a price of today (for paper-conformance-no-price, Thu
      3 Dec): MSTR's stop was sized from yesterday's close with no price of today and sold at once, so the plan is
      to refuse a line with no price of today. Three incidents (slow_reason, gateway_silent, unbarred) plan a run
      from a store of daily bars alone and would then die mid-night. Each writes the line's five-minute bar of the
      day (the world's open) beside its daily bars, as the live keeper would: the world's fact, never a loosened
      promise; unbarred's sabotage still turns it red. No behaviour of the desk changes. Gate, written first
      {id: money-simcity-price-of-today; files: desk/simcity_incidents.py, desk/incidents/gateway_silent.py, desk/incidents/unbarred.py, tests/unit/test_simcity_incidents.py;
      check: tests/unit/test_simcity_incidents.py::test_every_incident_that_plans_a_conformance_run_holds_a_price_of_today} Met by #2881 (coordinator 541, 4 Dec: its check passes on main)
- [x] With no one to tell, a place that disagrees pulls the kill switch only when its line may not be as found (his
      Thu 3 Dec, conformance "always progress and proceed"; the PAPER box paper-conformance-progress waits on it): at
      15:25 MSTR's buy filled and its stop sold at once, the account read 0 -> 0, and `_disagreed` pulled the switch
      though book and broker agreed on the line, flat. Now, with no tell, the send path reads the line once more:
      the book the broker's on it and every share under its stop, the disagreement is raised (Unprotected) for the
      caller to name, the switch off; else, or any other failed place (an order the broker may hold, pattern 23),
      the switch is pulled as before. The desk's own path (tell given: buying halted, he is told) is unchanged.
      Money path: A6 blind review
      {id: money-unprotected-line-found; files: desk/book.py, desk/incidents/unreachable.py, tests/unit/test_book_disagree.py, docs/DECISIONS.md; check: tests/unit/test_book_disagree.py::test_with_no_one_to_tell_a_line_found_under_its_stop_raises_and_the_switch_stays_off} Met by #2880 (coordinator 541, 4 Dec: its check passes on main)
- [x] Four copied bodies in the money lane merged into one each (coordinator 523, 4 Dec; runner health BREACH; A1.3):
      desk/eponymous_bands.py's two equal __init__, and its step (= desk/strategy.py's); desk/eponymous_breakouts.py's
      _raise_stop and _forming (copied in the rungs lane, which then imports them from here); desk/incidents/locked.py's
      ask (= desk/incidents/unheld.py's); desk/intraday.py's reset (= desk/strategy.py's __init__). Each copy calls
      or inherits the one kept, behaviour unchanged, the contract tests already covering it. Gate, written first: a
      test that no two of these modules share one function body (the ratchet then holds the lower count)
      {id: money-copied-bodies; files: desk/eponymous_bands.py, desk/eponymous_breakouts.py, desk/strategy.py, desk/intraday.py, desk/incidents/locked.py, desk/incidents/unheld.py, tests/unit/test_eponymous_bands.py, tests/unit/test_eponymous_breakouts.py, tests/unit/test_strategy.py, tests/unit/test_intraday.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_strategy.py::test_no_two_strategy_modules_share_a_function_body}
      MET (#3042, coordinator 535): the gate reads strategy, bands, breakouts, intraday and incidents; green on main (3 of 4 copies merged; remains: the lab/block_box.py Darvas pair is RUNGS's, R-MONEY-88; the check's name is test_no_two_strategy_modules_share_a_function_body, runner ops to align; the gate's identity is path:name, same-named twins in one file slip by)
- [x] Faber's month-end on a monthly line (R-RUNGS-56, coordinator 527, 4 Dec; EPON's last gate with R-RUNGS-57):
      the tactical rule judges a month-end only when the next month's first bar arrives, so on a monthly line
      (US:SPXTR, one bar a month) it acts a month late: 7.82% a year against Faber's printed 10.18%. A bar
      that is its month's only bar is that month's end, judged at its own close; on daily bars every decision
      is unchanged (its tests stay as they are). Point in time: no bar after the month is read. Gate, written
      first: on monthly bars the rule buys at the close of the first month-end over the ten-month average,
      not a month later
      {id: money-faber-month-end; files: desk/eponymous_faber_tactical.py, tests/unit/test_eponymous_faber_tactical.py; check: tests/unit/test_eponymous_faber_tactical.py::test_a_monthly_line_buys_at_the_first_month_end_over_the_average}
- [x] **The deep run's locked-store promise holds in every world** (O227 (a), coordinator 543, 4 Dec): the night
      of 3-4 Dec ended SIMCITY RED, BROKEN: "a store another writer holds refuses the round by name, loses nothing,
      serves the next" in 1 world of 20 (world 13), the second red night running. Find why world 13 breaks it
      (desk/incidents/locked.py: the round must be refused by name with nothing landed, and the next run go
      through) and fix it where the wrong value is made; if that is the store's one writer (DATA's), ask
      DATA by request and stop. Gate, written first: world 13's seed lives the locked night and the
      promise holds
      {id: money-locked-world-13; files: desk/incidents/locked.py, desk/simcity_incidents.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_the_locked_store_promise_holds_in_world_13}
- [x] **The deep line names every part of the night's run** (O227 (c), coordinator 543, 4 Dec; Phase 3's "one
      deep run each night"): the line SimCity's command prints names the stress scenarios, the rungs' null and
      power calibration, the round trip of every order type through the pretend broker and, on a weekend, the
      deliberate breaks of the money path: each by its result, or "not built" when it is not, never left out.
      Gate, written first: a night's line missing any of the four names is refused by the test
      {id: money-deep-line-names-all; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_the_deep_line_names_stress_calibration_round_trip_and_breaks}
- [x] **A fall of 15% from the high refuses every new entry** (O233 (2), his ruling 4 Dec 11:5x, coordinator 547; AG-05
      as amended: "at most 15% below the high", "limit drawdown with excellent use of stops"): on paper a fall from the
      book's highest point is told to him only (desk/day_told.py PEAK_FALL, a fixed 1,500 pounds) and never stops a buy
      (test_risk.py's drawdown test). The fall becomes a share of the one capital in orders.Settings (15%, 35,100 pounds
      on his 234,000), the pounds below the high are part of the book's Standing, read once from the records where the
      high is already summed, and the one pre-trade gate refuses every new desk entry while the fall is at or past it;
      stops and sales still go through. The zoo's side keeps its own standing (it is never charged the desk's fall).
      Gate, written first: a book 15% of its capital below its high is refused a new entry, one pound less is not
      Step 1 done (#3093: fall in Standing, 15% in Settings.peak_fall). Step 2 done (#3130: `_within_standing` in orders.py refuses a buy at 1500, 1499 passes, sales pass; golden re-pinned with its DECISIONS entry; PEAK_FALL retired; test_simcity planted under the limit). The rest is the box below. {id: money-drawdown-stop; files: desk/day_told.py, desk/risk.py, desk/orders.py, desk/day_parts.py, desk/day.py, tests/unit/test_simcity.py, tests/unit/test_risk.py, tests/unit/test_day_standing.py, tests/scenes/test_scenes.py, docs/DECISIONS.md; check: tests/unit/test_risk.py::test_a_book_15_percent_below_its_high_has_reached_the_fall_limit_and_a_pound_less_has_not}
- [x] **The fall halt can be lifted, and the zoo is never held by it** (R-RUNNER-593, the audit's split of money-drawdown-stop):
      #3130's halt on a 15% fall has no release. A release he can give lifts it (the halt stays until he lifts it, DECISIONS,
      his words quoted); the zoo's standing has a fall of 0; the live book's fall (about 966 of 1,500 pounds on the 16 Nov to
      3 Dec records) is read before the first trading day after landing.
      Done (#3325). Left to the operator: reading the live book's fall before the first trading day; wiring the release into halt.py is optional.
      Gate, written first: the zoo's standing has fall 0 beside a desk book past its limit
      {id: money-fall-release; files: desk/orders.py, desk/day_parts.py, tests/unit/test_day_standing.py; after: money-drawdown-stop; check: tests/unit/test_day_standing.py::test_the_zoos_standing_has_a_fall_of_zero_beside_a_desk_book_past_its_limit}
- [x] **Every desk-book stop ratchets up and never down** (O235 (2), his 4 Dec 12:1x "poor stops values. why are we
      losing so much money?", coordinator 551): a desk-book stop is set once at the fill (desk/restop.py, 10% times the
      line's leverage under it: 3LGO 9 @ 68.74 rests at 48.118, 30% under, unmoved since 18 Nov). Each step raises a held
      line's resting stop to the chandelier, the highest daily high since its entry less 3 x ATR(22) (the trail the hand signals already tell
      him; the ATR read from the desk's one home that money-atr-stop-risk-size builds, never a second copy; desk/ may
      not import lab/, coordinator 553), sent only when higher than the
      stop resting, never lower; the zoo's stops stay the zoo's (money-zoo-stops; its wait dropped by coordinator 589, 4 Dec 21:2x: the side-aware restop it needed landed in #3079, its remaining steps touch only the zoo's rules). Sizing from the stop's distance is
      O234's box, after EPON. Gate, written first: a planted 3LGO position whose high rose 10% has its stop raised to the
      chandelier, and a fall afterwards never lowers it; a position held before it lands is re-stopped to the higher of its stop and the rule on the first round (O236 (c), (e))
      {id: money-stop-ratchet; files: desk/restop.py, tests/unit/test_restop.py; after: money-atr-home; check: tests/unit/test_restop.py::test_a_held_lines_stop_ratchets_up_to_the_chandelier_and_never_down}
- [x] **The desk's one ATR, read by every stop** (coordinator 591, 4 Dec 21:3x, his O255 "start epon tonight"): the
      chandelier (money-stop-ratchet) and the entry stop (money-atr-stop-risk-size) both read ATR from one home in
      desk/orders.py, never a second copy (A4); until it exists the ratchet waited on the whole capital chain. desk/orders.py
      gains `atr(line, bars, window)`: the mean of the last `window` true ranges of a line's daily bars, in Decimal, a line
      short of window + 1 bars refused naming that line (the desk's own body; the 23:23 run copied the stop study's
      `atr` whole and the duplicate-bodies ratchet refused it: never a copy, never a relabel; the lab study's copy folds
      onto this one in rungs-stop-rules-desk-atr, after this box, coordinator 605). Gate, written first: planted bars whose
      true ranges are each 2 give ATR 2 over 14 and over 22, a gap day's range taken from the prior close, and 14 bars
      refused with the line's name
      {id: money-atr-home; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_the_desks_atr_is_the_mean_true_range_of_its_window}
- [x] **A desk stop is two ATRs under the entry and a buy risks half a percent of the capital** (O236 (a), (b), his 4 Dec
      12:3x "make use of ATR values to set the stops value. having a 30% stop is huge"; coordinator 551): desk/orders.py
      stop_under is a fixed 10% times the line's leverage (30% on 3LGO) and size() fills the line's room, not its risk;
      his 26 Nov ruling (R-RUNNER-543, risk-based sizing, book 0.5%, zoo 0.1%, 2 x ATR stop) never reached main. The
      initial stop becomes the entry less 2 x ATR(14) of the line's own daily bars (no leverage multiplier: a 3x line's
      ATR carries it), and shares = 0.5% of CAPITAL (zoo 0.1%) / (entry - stop), capped by the line's room; his "£1000"
      is the money at risk per trade, never a fixed-pound stop. Gate, written first: a 3LGO buy at 68.74 with ATR 5.04
      rests its stop at 58.66 and buys 116 shares (1,170 / 10.08) on a capital of 234,000
      {id: money-atr-stop-risk-size; files: desk/orders.py, tests/unit/test_orders.py; after: money-drawdown-stop, paper-capital-234k, money-atr-home; check: tests/unit/test_orders.py::test_a_3lgo_buy_rests_two_atrs_under_and_risks_half_a_percent_of_capital}
- [x] **Each held line's pounds at risk are known from its kept stop** (O236 (d), cut by coordinator 836 Tue 8 Dec from
      money-heat-cap, set aside after 4 endings, O387): `book_parts2.rest` keeps each buy's stop and the rate it was sized at;
      `at_risk` prices each desk-held line as shares x (newest buy - kept stop) in pounds, an unknown rate a typed
      `risk.Unrated`; nothing calls it yet, so no order changes. Start from branch lane/money-1208-122200-s9 (83d0bcc8), its
      book_parts2 and risk parts only. Gate, written first: two held lines at risk 1,170 and 2,000 sum to 3,170; a line with no rate is Unrated
      {id: money-heat-cap-at-risk; files: desk/book_parts2.py, desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_each_held_line_is_at_risk_its_shares_times_buy_less_kept_stop}
- [ ] **Open risk across the desk's book stays within 3% of the capital** (O236 (d), coordinator 551; re-cut 836, O387):
      `book.send` passes `at_risk` to the one pre-trade gate, which refuses a new entry taking open risk past 3% of CAPITAL;
      stops and sales still go through. The cap refuses the room-sized buys (10% stops, 2% each) that fixtures and the
      golden run make, so they are re-pinned here with the reason in the MONEY part of DECISIONS (B5), from branch
      lane/money-1208-122200-s9's book, orders and restop parts. Gate, written first: a fourth position past 3% is refused, one under is not
      {id: money-heat-cap; after: money-heat-cap-at-risk; files: desk/book.py, desk/orders.py, tests/unit/test_book.py, tests/unit/test_day.py, tests/unit/test_restop.py, tests/scenes/test_scenes.py, tests/unit/test_day_standing.py, tests/unit/test_simcity.py, tests/unit/test_simcity_incidents.py, docs/DECISIONS.md; check: tests/unit/test_book.py::test_a_buy_past_three_percent_open_risk_never_reaches_the_broker}
- [x] **Every holding takes its profit in thirds at 1R and 2R** (O237 (2), his 26 Nov 13:30 R-RUNNER-545 "TP1/TP2/TP3
      take-profits", DECLINED 29 Nov "needs risk-based sizing first" and never re-carded; coordinator 553): no code in
      desk/ takes a profit; the levels live only as messages to him (the hand signals). With R the buy price less its
      first stop (money-atr-stop-risk-size), TP1 sells a third at +1R and moves the rest's stop to the buy price, TP2
      sells a third at +2R, the last third leaves by its rule or its stop; R from the stop the desk rested (one
      home, never a second copy), the book stays the sum of fills, the stop never moves down. Gate, written
      first: one holding walked through +1R (a third sold, stop at the buy price), +2R (a third sold) and the rule's
      exit, its shares and stop matching at each step
      Re-carded (coordinator 666, 5 Dec 05:3x): #3279 stopped under A8 after two blind-review BLOCKs on one wall; the third sale needs its dated session, so `restop.move` takes the day and its three callers (desk/day.py, desk/rounds.py, desk/bar_rounds.py) are claimed with their tests; Refused as well as Stopped is caught per line (pattern 20); a third re-sent as `<id>-r1` (pattern 25) counts as sold once. Start from lane/money-1205-051012-s4 (f8a8bdc2)
      Step done (#3313, 08:00 Sat 5 Dec): `restop.move` sells the thirds and raises the stop to the buy when handed bars, settings, a refused list and the day; no caller hands them yet. Remains (coordinator 698, 08:1x: the old check passes on main, so it now names the remaining step's gate): desk/rounds.py, desk/bar_rounds.py and desk/day.py pass the line's bars, the settings, the day and a refused list, and each refused sale is told in the round's words, one line never stopping another (pattern 20)
      Claim widened (coordinator 707, 5 Dec 09:1x): the 08:39 run (branch lane/money-1205-083944-s8) wired desk/day.py and the golden run moved from 30 to 54 fills, its file unclaimed, so it reverted and ended BLOCKED; tests/scenes/test_scenes.py and docs/DECISIONS.md are claimed, the golden re-pinned with its plain-English reason (the thirds' sales are new fills; desk approves, his 22 Nov). Its blind review's findings are the next run's steps: date each sale with the decision session (`_fit`'s `last`), send it through `day._send` so the order cap counts it, catch Refused per line with a `tell`, filter the intraday bars by venue, test through `placing.Paper`
      Done (#3335, Sat 5 Dec): the daily and intraday rounds hand restop their bars, the room, the step's answers and the session; each third dated as placing.Paper asks, sent by day_send._send with the round's tell, counted once in the cap; R kept before a stop first trails; the fills replay reads a raised stop's first (fill less R). day.run left to money-thirds-backtest (DECISIONS 5 Dec: SimCity's replay)
      {id: money-take-profit-thirds; files: desk/restop.py, tests/unit/test_restop.py, desk/day.py, desk/rounds.py, desk/bar_rounds.py, tests/unit/test_day.py, tests/unit/test_rounds_restop.py, tests/unit/test_rounds_again.py, tests/unit/test_bar_rounds.py, tests/scenes/test_scenes.py, docs/DECISIONS.md, desk/simcity_fills.py, tests/unit/test_simcity_fills.py; after: money-atr-stop-risk-size, money-stop-ratchet, money-incident-one-line-prices; check: tests/unit/test_rounds_restop.py::test_a_round_sells_a_third_of_a_desk_holding_at_1r_and_tells_a_refused_one}
- [x] **The backtest's day sells the thirds as the rounds do** (DECISIONS 5 Dec, money-take-profit-thirds): `day.run` hands
      restop.move its bars, the room, its answers and the decision session, so the backtest trades as paper does (canon B2);
      SimCity's world (`desk/simcity*.py`) is lived with the thirds' sales and the trail, its promises re-pinned with their reason.
      Gate, written first: a backtest day sells a holding's third at +1R as the round does; the golden re-pinned with its reason
      Claim widened (coordinator 809, 7 Dec 23:3x, pattern 21): set aside 23:29 after two runs, the last BLOCKED on desk/restop.py and tests/unit/test_simcity_fills.py; both claimed
      {id: money-thirds-backtest; files: desk/day.py, desk/simcity.py, desk/simcity_incidents.py, desk/simcity_checks.py, desk/restop.py, tests/unit/test_simcity.py, tests/unit/test_day.py, tests/unit/test_simcity_fills.py, tests/scenes/test_scenes.py, docs/DECISIONS.md; after: money-take-profit-thirds; check: tests/unit/test_day.py::test_a_backtest_day_sells_a_third_at_1r_as_the_round_does}
- [x] **The cost model is never below the measured paper cost** (O231 (3), coordinator 545, 4 Dec; canon B4): the model
      charges 0.05% spread and 0.05% slippage (desk/orders_parts.py) while paper fills measured 0.27% (#2842). Gate,
      written first: the model's round-trip cost on the measured fills is at least what they cost
      Claim widened (coordinator 586, 4 Dec 20:4x): the 19:35 run's cost fix turns four pinned costs in test_lab_rung.py red (RUNGS owns it: rungs-rung-costs-from-rates lands first, so they follow the rates) and moves the golden run, re-pinned with its reason in DECISIONS (desk approves, his 22 Nov); nothing loosened
      Claim widened again (coordinator 642, 5 Dec 02:4x): the 01:39 run (branch lane/money-1205-013910-s10, cb9c0ee6) raised the rates and ended BLOCKED on test_day.py and test_book_conformance.py, whose pinned costs follow the rate, and it edited test_book.py; all three claimed. Its carry rewrote whole files' line endings (test_book.py 1300 lines, 10 real): the next run commits only the real lines
      Held (coordinator 647, 5 Dec 04:0x): #3263 (branch lane/money-1205-031746-s10) is right and red only in RUNGS' and PAPER's tests, 17 of them, which pin figures at the old rate; those lanes make them follow the rates first (rungs-tests-follow-rates, paper-pnl-follows-rates), then this box re-runs on #3263's branch, merged with main
      {id: money-cost-not-below-measured; files: desk/orders_parts.py, tests/unit/test_orders.py, tests/unit/test_lab_slippage.py, tests/scenes/test_scenes.py, docs/DECISIONS.md, tests/unit/test_book.py, tests/unit/test_day.py, tests/unit/test_book_conformance.py; after: rungs-rung-costs-from-rates, rungs-tests-follow-rates, rungs-paid-edge-any-cost, paper-pnl-follows-rates; check: tests/unit/test_orders.py::test_the_cost_model_is_never_below_the_measured_paper_cost}
- [x] **IBKR UK Tiered fees, the London minimum in pounds** (his 3 Dec switch to Tiered from Fri 4 Dec; R-MONEY-84; chat
      501, his 14:0x "rungs must be best in class and all ready before we start ladder testing with the epon set"): the
      desk's schedule is IBKR UK fixed pricing (desk/orders_parts.py:33) and a dollar-quoted London line pays the 3-pound
      minimum as 3 of its own currency. Gate, written first: a London buy priced on the Tiered schedule, and a dollar
      London line's minimum charged as 3 pounds at the day's rate
      Claim widened (chat 504, 5 Dec 10:3x): the schedule moved London costs pinned in 12 test files (book, day, pnl, the lab's rung, stress, holding, ladder, spec, market and golden, the golden scene); each follows the schedule or, a world worked by hand at 3 pounds, is judged at test_orders.FIXED; the golden re-pinned with its reason. A dollar line's minimum is its published 1.70 dollars; the venue's pound-defined fees are charged at the day's rate (DECISIONS)
      {id: money-fees-tiered; files: desk/orders_parts.py, desk/orders.py, tests/unit/test_orders.py, docs/DECISIONS.md, tests/unit/test_book.py, tests/unit/test_book_conformance.py, tests/unit/test_day.py, tests/unit/test_pnl.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_holding.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_spec.py, tests/unit/test_lab_market.py, tests/unit/test_lab_rung_golden.py, tests/scenes/test_scenes.py, docs/PLAN.md; after: money-cost-not-below-measured; check: tests/unit/test_orders.py::test_the_fee_schedule_is_ibkr_uk_tiered_with_its_minimum_in_pounds}
- [x] **The Mansfield rule's US index is read from the references** (DATA's request 65 of 22 Nov in STATUS, #1634;
      coordinator 551: held 12 days in no lane's book, so data-isa-twins, stamp duty and lifecycle could not finish):
      desk/trend.py names SPY as the US index line (INDEX); SPY and QQQ leave LINES and stay only in lines.REFERENCE, so
      the trend rule reads its index line from REFERENCE, never LINES. Gate, written first: with SPY absent from LINES
      and present in REFERENCE, the US index line is still found and read through the one price door
      {id: money-trend-reference; files: desk/trend.py, tests/unit/test_trend.py; check: tests/unit/test_trend.py::test_the_us_index_line_is_read_from_the_references}
- [x] **SimCity counts its unreconciled days against a limit** (O231 (5), coordinator 545, 4 Dec): 11,158 of 38,860
      lived days ended with the book unlike the broker. Each such day is counted by cause and a world above the limit
      is RED by name. Gate, written first: a planted world with one unreconciled day in ten is red
      {id: money-simcity-unreconciled-limit; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_world_past_the_unreconciled_day_limit_is_red_by_name}
- [ ] **desk/orders.py split by concept: sizing, costs, stop levels** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): "split these right now to save future issues ... think ahead". Seven open boxes name desk/orders.py, so the money
      chain queues one box at a time (chat 507, 8 Dec: its `after: rungs-epon-first` dropped, as coordinator 668 ruled for
      the ladder's speed-up: it shares no file with EPON, which is held). Pure restructuring:
      behaviour pinned by the tests that exist, each new module registered first. Gate, written first: every caller
      imports sizing, costs and stop levels from the concept's own module
      {id: money-split-orders; files: desk/orders.py, desk/orders_size.py, desk/orders_cost.py, desk/orders_stop.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_sizing_costs_and_stop_levels_each_live_in_their_own_module}
- [x] **desk/day.py and desk/book.py split before they queue the lane** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): day.py is named by six open boxes, book.py by five and is 765 lines of an 800-line cap. Split along the seams
      the open boxes name (the round, the told day; the book's fills, its standing), pure restructuring, after the
      orders split (chat 507, 8 Dec: its `after: money-split-orders` dropped, the two share no file). Gate: the book's
      fills live in their own module. Its 18:14 8 Dec run worked money-heat-cap's old branch, never this box (O402), so it
      was set aside on no run of its own (O401)
      {id: money-split-day-book; files: desk/day.py, desk/book.py, desk/book_parts2.py, desk/day_round.py, desk/book_fills.py, tests/unit/test_day.py, tests/unit/test_book.py, desk/simcity.py, tests/unit/test_simcity.py; check: tests/unit/test_book.py::test_the_books_fills_live_in_their_own_module}

- [x] **A day with a known market event is a limit named by its event** (Q8, canon B1; card factory 804): a pure
      `risk.event_limit(events)` gives the refusal's words for a non-empty tuple of named events, None for none.
      Gate, written first
      {id: money-event-limit; files: desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_a_day_with_a_known_event_is_a_limit_named_by_its_event}
- [ ] **The pre-trade gate refuses a new buy on a known event day** (Q8; 804): `orders_parts2._within_limits`
      raises `Refused` naming the event, the day from `order.session`; an order with no session is refused by
      name, never passed; sells and stops untouched. It reads `venues.events` now, `events.ahead` once
      data-events-calendar lands. Gate, written first (chat 507, 8 Dec: its 00:44 run built the rule on its branch; it waits
      on data-events-2024-2025, since the desk's tests trade 2025 days, which `venues.events` refuses)
      {id: money-no-entry-into-event; files: desk/orders_parts2.py, tests/unit/test_orders_parts2.py; after: money-event-limit, data-events-2024-2025, data-decision-days-2019; check: tests/unit/test_orders_parts2.py::test_a_buy_dated_on_an_fomc_day_is_refused_naming_it}
- [ ] **Each paper day lived again at the pretend broker gives its expected profit** (Q1; 804): a new module
      `desk/expected.py`: the day's bars and the ledger's holdings before it, run through `day.run` against
      `Pretend` in a scratch root, give the profit the engine expected. Gate, written first: a day whose buy
      filled above the close expects more than its record, by the slip
      {id: money-expected-day; files: desk/expected.py, tests/unit/test_expected.py; check: tests/unit/test_expected.py::test_a_day_whose_buy_filled_above_the_close_expects_more_than_its_record_by_the_slip}
- [ ] **The gap between the real and the expected day, tracked** (Q1; 804): for each record, real less expected,
      with its running sum and the worst day, in pounds. Gate, written first
      {id: money-expected-gap; files: desk/expected.py, tests/unit/test_expected.py; after: money-expected-day; check: tests/unit/test_expected.py::test_the_gap_is_real_less_expected_each_day_with_its_running_sum_and_worst_day}
- [x] **An intraday buy meets the exposure and correlation caps** (Q4 desk-wide risk, R-PAPER-36; 804):
      `bar_rounds.py` passes no exposure or moves to the gate, so the daily caps (`risk.fall_limit`,
      `risk.correlated_with`) never meet an intraday buy. Gate, written first
      {id: money-intraday-caps; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_correlated_past_the_cap_with_a_held_line_is_refused}
- [x] **A black swan read twice sells every position** (Phase 5 deferred stops, STP-07, EMG-01, the 3LGO lesson;
      804): `watch.look` reads it (`Look.cash`) but says 'NOT DONE: nothing is sold'. On `cash` it calls
      `halt.call(root, now, why, by=goflat.BY)`, his to lift, so the step's go-flat sells everything; its words
      say what was done. Paper only. Gate, written first
      {id: money-swan-goes-flat; files: desk/watch.py, tests/unit/test_watch.py; check: tests/unit/test_watch.py::test_a_black_swan_read_twice_calls_go_flat_and_says_the_sale_is_owed}
- [x] **The INCUBATE file names the rules incubation trades** (Phase 5 small-size paper, B6 machinery: one share,
      off by default; 804): `incubation.handed(root)` reads a file in the desk folder (name and symbols) into
      `Incubated`, names resolved through the desk's own rule tables, an unknown name refused by name; no file
      is off. Gate, written first
      {id: money-incubate-file; files: desk/incubation.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_the_incubate_file_hands_each_named_rule_and_refuses_an_unknown_one}
- [x] **A round hands the day its incubated rules** (Phase 5 small-size paper; 804): `rounds._trade` passes no
      `incubating=` to `day.trade`, so incubation never trades. Gate, written first
      {id: money-incubate-handed; files: desk/rounds.py, tests/unit/test_rounds_incubated.py; after: money-incubate-file; check: tests/unit/test_rounds_incubated.py::test_a_round_hands_the_day_the_rules_the_incubate_file_names_and_none_without_it}
- [x] **The deep run writes its verdict on deep.record** (Phase 3 deep run, R-PAPER-53, TST-22; 804): nothing writes
      `desk/deep.record`, which the pre-flight reads. A `--full` night appends a dated line, `RED: ` first when red.
      Gate, written first
      {id: money-deep-record; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_red_full_night_writes_red_on_the_deep_record_and_a_green_one_its_words}
- [x] **A synthetic round trip of every order type through the pretend broker** (Phase 3 deep run, TST-20; 804):
      a buy, a rested stop, a moved stop, a triggered stop, a sale and a cancel on a fresh `Pretend`; an order
      type ending otherwise is named. Gate, written first
      {id: money-order-types-trip; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_every_order_type_makes_its_round_trip_through_the_pretend_broker}

- [x] A crash-watch look whose message his phone did not take still hands back what it read, so a phone door that is down
      never holds a trading round (R-PAPER-26): `watch.look` sends what he is owed last and `messenger.send` raises
      `Undelivered` (desk/watch.py:305-306), so `running.step` has no look and `rounds._pending` holds every round
      (running.py:258-267, rounds.py:38); one refused message also leaves the later ones untried. Root: `look`
      tries every owed message, names the ones not taken in a typed `Look.unsent` (each stays asked on the messenger's
      record) and returns the look; PAPER's paper-running-tells-unsent raises it after the rounds.
      {id: money-watch-phone-down; files: desk/watch.py, tests/unit/test_watch.py; check: tests/unit/test_watch.py::test_a_message_his_phone_did_not_take_still_returns_the_look_so_the_rounds_go}
- [x] An intraday buy of a line whose currency has no rate in pounds today is refused by name and the venue's other lines
      still trade, as the daily round does with `day.Fault` (#3136, pattern 20): `bar_rounds._order` indexes
      `desk.rates(today)[line.currency]` (desk/bar_rounds.py:195), so a missing rate raises a bare KeyError out of
      `_rule_round` and ends that rule's whole bar round. Root: `_order` returns the refusal "no rate in pounds for
      <currency> today" beside its other refusals, before sizing.
      {id: money-intraday-no-rate; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_on_a_line_with_no_rate_today_is_refused_by_name_and_the_others_trade}
- [x] One order answered twice in a round spends one slot of the round's 7-order cap, never two, so a desk buy is not
      carried for a slot the broker never saw (STATUS MONEY found, not fixed): `day_send._send` counts every answer whose
      blocker is None or BROKER (desk/day_send.py:70), and the zoo's yield sale and the zoo rule's own sell carry one id,
      `<day>-zoo_in-<symbol>` (day_zoo.py:52-58, :91), the second returning the old fill unasked. Root: the cap
      counts distinct order ids among the answers that asked the broker, as bar_rounds does (:139-145).
      {id: money-cap-counts-ids; files: desk/day_send.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_one_order_answered_twice_in_a_round_spends_one_slot_of_the_cap}
- [x] The incubation's day loss is the pounds its trips lost in the session before today, not on the last day a trip
      closed this week, so one Monday loss cannot refuse its buys until Friday (pattern 27, "a loss has no date"):
      `incubation.standing` sets `last = weekly[max(weekly)]`, the latest close day this ISO week (desk/incubation.py:92),
      which `risk.loss_limit` reads as the loss "in the last session" (risk.py:43). Root: the day loss sums only the trips
      closed on the session before the day; the week keeps every trip.
      {id: money-incubation-day-loss; files: desk/incubation.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_a_trip_lost_two_sessions_ago_counts_in_the_week_never_the_day}
- [x] A blank line in his hand-kept parked.csv is no row, and a row not of three fields (symbol, who, why) is refused
      naming the file and the row, never a bare unpacking error that stops every buy (R-RUNNER-397, canon A4):
      `handpark.parked` unpacks every csv row into three (desk/handpark.py:39); a trailing blank line raises "not enough
      values to unpack (expected 3, got 0)", and every buy's refusal passes through it (day_send.py:49). Root: `_rows`,
      the one reader at the boundary, drops empty rows and raises on any other row not of three fields, naming the path
      and the row.
      {id: money-parked-row-named; files: desk/handpark.py, tests/unit/test_handpark.py; check: tests/unit/test_handpark.py::test_a_blank_line_in_the_parked_file_is_no_row_and_a_short_row_is_named}

- [ ] A buy whose venue's index line is missing from the day's prices is refused naming the index, never passed by the
      market filter without a word (his 26 Nov ruling R-RUNNER-544; canon A2): trend.py:34 `_under(archive.get(index,
      ()))` reads a missing ISF or SPY as too young and refuses nothing, for the day, zoo and incubation rounds alike.
      Root: `trend.refusal` tells an index absent from the archive apart from one too young, and refuses with a GATE
      reason naming it.
      {id: money-trend-index-absent; files: desk/trend.py, tests/unit/test_trend.py; check: tests/unit/test_trend.py::test_a_buy_with_its_venues_index_line_missing_from_the_archive_is_refused_naming_the_index}
- [x] A line the book holds under supertrend whose served bars are too few for a band is held (its stop guards it) and
      every other line still decides (pattern 20, one line never stops the desk): strategy.py:231-233 raises
      RuntimeError("holding with no lower band") whenever `holding` is true with no band; `strategy.today` runs every line
      in one tuple and day.py:208 calls it outside any per-line guard, so one held line read short ends the round for all.
      Root: with no band `_Supertrend.step` keeps the position it is given, as `WilliamsR` does with no range.
      (chat 507 re-cut, 8 Dec: both its endings ran other cards' carried branches, money-heat-cap's and the zoo's #3649;
      this box's own work was never started, so it is offered again in its own claim)
      {id: money-supertrend-held-no-band; files: desk/strategy.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_a_line_the_book_holds_under_supertrend_with_too_few_bars_for_a_band_is_held_and_every_other_line_decides}
- [ ] The zoo's VWAP scalp buys nothing in a session whose first held bar is not the venue's opening bar, so its VWAP
      never leaves out the opening volume (canon B3): `_VwapReversion.step` (intraday.py:262-270) builds `_paid` and
      `_volume` from whatever bars arrive and never reads `self.whole`, which the open-dependent rules (`_OpeningRange`,
      `_Rsi2Scalp`, the gap rules) do check. Root: `_VwapReversion` answers False while `not self.whole`.
      {id: money-vwap-whole-session; after: money-zoo-his-ten; files: desk/intraday.py, tests/unit/test_intraday.py; check: tests/unit/test_intraday.py::test_the_vwap_scalp_buys_nothing_in_a_session_whose_opening_bar_is_missing}
- [x] Grimes's wide bar needs the 10 bars before it with some range among them; with fewer, or all ranges zero, it is no
      reading, never the bar's range divided by 1 against 1.25 (catalogue AG setups, canon A2): grimes.py:388 `/
      (_mean(...) or Decimal(1))`, and `_mean` returns ZERO for no bars (grimes_chart.py:42); read at grimes.py:406 and
      :615. Root: `_wide` returns None when it cannot read, and its two callers treat None as neither wide nor narrow.
      {id: money-grimes-wide-unread; files: desk/grimes.py, tests/unit/test_grimes.py; check: tests/unit/test_grimes.py::test_a_bar_with_fewer_than_ten_bars_before_it_or_none_with_a_range_is_never_read_as_wide}
- [x] The emergencies' ranking has one home, the crash watch's own (canon A1.3, pattern 8): `emergency.alarms`
      (emergency.py:197) has no caller in the product, only its own tests, and keeps a second unused ordering of the
      falls; the watch calls `emergency.measure` and orders the falls itself. Root: `alarms` and its test go, and a test
      pins that the module offers only what the watch reads.
      {id: money-alarms-one-home; files: desk/emergency.py, tests/unit/test_emergency.py; check: tests/unit/test_emergency.py::test_emergency_offers_only_what_the_crash_watch_reads}
- [ ] **The desk reads the strategies the ladder killed** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-RUNGS-7, STR-17, LAD-11): `day.trade(killed=...)`
      refuses a killed strategy's buys (#519), but its one caller, `rounds._trade`, never passes it, so a strategy past
      its kill numbers would still buy. desk/ may not import lab/, so the numbers cross in a file: rungs-killed-file keeps
      `KILLED` (one strategy name a line) beside `INCUBATE`; `rounds._trade` reads it as it reads INCUBATE
      (`incubation.handed`), tells him once when the file is unreadable, and passes the set. No file is no strategy
      killed. Gate, written first: a round hands `day.trade` exactly the names the KILLED file holds. The PR's Ticks: line
      names R-RUNGS-7 too. Opus build, A6 blind review (money path).
      {id: money-rounds-read-killed; files: desk/rounds.py, tests/unit/test_rounds_killed.py; check: tests/unit/test_rounds_killed.py::test_a_round_hands_the_day_the_strategies_the_killed_file_names}
- [ ] **A held line missing from LINES never stops the day's record** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; pattern 20; money-incident-one-line-store's
      23:35 run): the day's record (its worth, then its heat; the FX, interest and per-side parts read the same way) looks
      each held line up in LINES and raises on one that has left, so one line ends every line's record. The record names
      that line once, as a fault on its own row, and keeps every other figure; one place, never a patch per function
      (`desk/day_money.py`, `desk/book_fills.py`). Gate, written first: a book holding a line no longer in LINES records
      its day with that line named and every other line's money as before. Opus build, A6 blind review.
      {id: money-record-held-line-missing; files: desk/day_money.py, desk/book_fills.py, tests/unit/test_day_money.py; check: tests/unit/test_day_money.py::test_a_held_line_missing_from_lines_is_named_and_the_days_record_kept}
- [ ] **SimCity's hourly-message promise hands the report its own day figure** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; paper-pnl-one-day-figure's 16:10
      run): `simcity_incidents._bases` calls `pnl.report` with no `own`, the one caller left that leans on pnl's second
      sum. It passes the day figure from its own record, as `running` does, so PAPER can make `own` required. Gate,
      written first: the promise's call to `pnl.report` carries a day figure. Model: sonnet.
      {id: money-incident-day-figure; files: desk/simcity_incidents.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_the_bases_promise_hands_the_hourly_report_its_own_day_figure}

## Phase 3 — the money path, on paper

Begun alongside phase 2 by his ruling of 13 November: "Five lanes, phase 3 now".

- [ ] **FIRST-LIGHT: ten consecutive clean trading days**
- [ ] **FIRST-LIGHT's first day is Monday 16 November, 08:00 London** (his ruling: the date
      holds; blockers get workarounds, never a later date). It starts on every one of the
      twenty lines that is clean that morning; a line that joins later (an ISA swap still in
      hand, a line parked) joins without restarting the count. Each blocker has a workaround
      that keeps every safety rule: until the working-orders count is built, the send refuses
      any line with an open order at the broker (the paper account is read before every
      round); until the supervisor is built, the runner itself runs the desk's day on
      schedule; the twenty lines' daily bars come from the store, refreshed from the archive
      each morning, with the broker's bars as the fallback. Sunday 18:00: a dry rehearsal of
      the whole day, and one go/no-go line to him naming any blocker still open and its
      workaround (NS-10, TRD-01)
- [ ] **One pre-flight each trading morning, before the open:** the whole check green on main;
      one SimCity world lived; each rung's known-answer cases (a planted edge passes, noise
      fails); the paper Gateway's handshake; every line's data fresh and its checksums whole;
      a canary bar compared across two sources; the messenger's delivery proven; a halt in
      force named. One record, one go/no-go line; a no-go halts buying for the day, never
      silently (OPS-04, GOV-13, TST-21)
- [ ] **One deep run each night after the US close, and a full one each weekend:** the hundred
      SimCity worlds with faults and drills, the stress scenarios, the rungs' null and power
      calibration, a synthetic round trip of every order type through the pretend broker,
      every trade's lifecycle traced end to end; the weekend run adds the deliberate breaks
      of the money path. One record each, folded into the morning line (TST-05, TST-22,
      TST-20, TRD-11)

### The paper lane's book

**Lane objective:** the real paper-broker adapter behind the same interface as
`broker.Pretend`, through the one door (`desk/paper.py`) with the standard library alone,
built from what it reads towards what it sends. The account and each of the twenty lines as
the broker lists it are read (`desk/listing.py`). Next, first a short step: the account
check moved onto the money lane's one comparison (`book.differences`, R-PAPER-1, done in
#52), so "is the book the broker's?" has one home. Then the fills and orders the broker
reports, read-only, each fill's price turned from the broker's unit (pence on six London
lines) back into the line's currency, and the desk's own orders told from anyone else's;
then placing. It sends no order until that day's read-only check (`clearance.check`) has
come back clean, and the check has been taught the desk's own resting stops. The account is
the old desk's (his ruling, 13 November), reached through IB Gateway's paper port 4002 on
his PC with the desk's own client id (222), never 4001.

- [ ] **The paper door reads a US line's every trade, read-only** (O404, his Tue 8 Dec 20:5x 'Go ahead, fix US trading
      first'; the first of three, DATA's data-us-stream-keeper and data-us-five-from-stream follow; PAPER's because
      `desk/paper.py` is PAPER's file): probes on paper port 4002, 8 Dec 20:4x-21:05, found the gateway's US history
      farm broken (2105 'ushmds broken', euhmds OK, so London works), AAPL's five-minute history timing out (162
      'query cancelled') and real-time bars silent; so every US five-minute round 14:30-21:00 UK since 23 Nov kept 0
      of 9 lines and US conformance trades nothing. Market data with generic tick 233 (RTVolume) streamed every US
      trade with its millisecond moment ('353.06;20;1796763864310;...'), empty-price entries among them
      (';0E-16;...'). `paper.READ_ONLY` and `other()` refuse tick message kinds 1, 2 and 46 today. The door gains one
      read-only market-data question for RTVolume, each tick parsed into a `keeper_live.Quote` (moment UTC, price in
      the line's unit, size); an empty-price entry is skipped by rule, never a zero price; the gateway's refusal is a
      named fault in its own words, never silence. Gate, written first: a fake gateway sends RTVolume ticks, an
      empty-price one among them, and a refusal: the door yields the priced trades only, and the refusal by name
      {id: paper-us-rtvolume-door; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_rtvolume_ticks_are_read_as_trades_an_empty_price_skipped_and_a_refusal_named}

- [x] **A restart re-stops each side apart, never a second stop on the zoo's shares** (DESK FAULT, rank 0 in PAPER, after
      money-short-line-fault; O394, coordinator 837, 8 Dec 15:3x; pattern 20): at 12:23 `running_parts.recover` read only
      client 222's stops but all shares held, so each zoo-only share (stops under 224 since #3365) got a second stop:
      checks.csv 'stop for 2, book 1' on MSTR and NVDA, 26 for 25 on VHYG, and MSTR's two stops both sold. Fix: recover
      settles each side apart (its own shares, own stops, own newest buy), one helper for a side's uncovered shares shared
      with Paper.restop's covered sum (one home). Gate, written first, red on main: the two tests below (MSTR 1 zoo-bought
      under its 224 stop: recover sends nothing; VHYG 24 desk + 1 zoo: the 222 stop is for 24). Opus build, A6 blind review
      {id: money-recover-per-side; after: money-short-line-fault; files: desk/running_parts.py, desk/paper.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_line_only_the_zoo_holds_under_its_own_stop_is_left_as_it_is_after_a_restart}
- [x] **A cancel the broker already holds as pending never stops the rehearsal** (O298 T0, Monday 08:00 NO-GO: the
      rehearsal of Sat 5 Dec 11:50 FAILED, `desk.placing.NotCancelled`: the paper broker listed Friday's zoo order
      20261204-zoo_vwap_reversion_5m-MSTR-1555B as PendingCancel and refused a second cancel, 10148). An order in
      PendingCancel has its cancel already asked, so it is not working for the cancel question: the order states'
      one home (`desk/placing_parts.py`, beside OVER and GONE) says so, and the cancel names it waiting by its order
      id, sending nothing and raising nothing; one still Submitted or PreSubmitted after a refused cancel is still an
      error raised; a pending one that later fills is in the day's fills as any other. the cancel's own module, desk/placing.py,
      is claimed here too (lent by paper-conformance-beside-zoo, 718). Gate, written first: an order the
      account lists as PendingCancel is sent no cancel and raises nothing; a Submitted one refused still raises
      Claim widened (coordinator 718, 5 Dec 15:5x): its 15:21 run ended BLOCKED on desk/placing.py (pattern 21); the file lent by paper-conformance-beside-zoo.
      {id: paper-pending-cancel-waits; files: desk/placing.py, desk/placing_parts.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_cancel_already_pending_is_named_waiting_never_refused}
- [x] The read-only check of the paper account's positions and open orders against the
      desk's book, every mismatch named (`desk/paper.py`); run on the real account on 13
      November: quiet, no shares held and no order resting
- [x] Each of the twenty lines as the broker lists it, read-only: its number there, its
      exchange, pence or pounds, and its price steps, with a price put down onto the
      broker's step in the broker's unit (`desk/listing.py`); run on the real gateway on 13
      November: twenty of twenty listed, six London lines priced in pence
- [x] The fills and the orders the broker reports, read-only: each fill under the broker's
      id with its price back in the line's currency, and the desk's own orders and stops
      told from anyone else's (`desk/reports.py`, #86; real gateway 13 November: 21 fills,
      none the desk's, no order open; before real fills are written, the broker's later
      corrections of a fill, R-PAPER-5; the true shape of an open order is seen on the first
      real one) {id: paper-reports; files: desk/reports.py, desk/paper.py,
      tests/unit/test_reports.py, tests/unit/test_paper.py, manifest.toml}
- [x] The Gateway known before any order: its daily restart and the weekly re-login handled
      unattended. A re-login that needs his phone or password is his: a reminder line at the
      right time, never a workaround. The old desk's gateway alarms are a quarry only. (Done in #100; remains:
      the messenger sends his lines, the adapter asks `gateway.known`, Sunday 15 Nov seen live.) (The
      runner already watches port 4002 and the account, read-only, and tells him when it stops
      answering.) {id: paper-gateway; files: desk/gateway.py, tests/unit/test_gateway.py,
      manifest.toml}
- [x] The check run every day and before any order: the adapter refuses to send until
      that day's check is clean, and tells the desk's own resting stops from anyone else's (`desk/clearance.py`, #104; remains: the
      adapter's send asks `clearance.require`, done in #113; a daily run and a message when unclean)
      {id: paper-check; files: desk/clearance.py, desk/paper.py,
      tests/unit/test_clearance.py, tests/unit/test_paper.py, manifest.toml;
      after: paper-reports}
- [x] The real paper-broker adapter behind the same interface as `broker.Pretend`, speaking
      to IB Gateway with the standard library alone (`desk/` imports nothing else). All six
      answers done (#110, #113, #123); remains: nothing to build, each "unproven at the real
      Gateway" item is for paper-conformance
      {id: paper-adapter; files: desk/placing.py, desk/paper.py, desk/reports.py,
      tests/unit/test_placing.py, tests/unit/test_paper.py, tests/unit/test_reports.py,
      manifest.toml; after: paper-reports, paper-check}
- [x] Stops resting at the broker, each rounded down to its line's price step (done in #123)
      {id: paper-stops; files: desk/placing.py, desk/listing.py,
      tests/unit/test_placing.py, tests/unit/test_listing.py; after: paper-adapter}
- [x] No paper order before the kill switch is drilled, held by the code (done in #113; remains: the
      drill run at each desk start): the adapter's
      send refuses unless a drill record of the kill switch from the last 31 days exists,
      and a contract test proves the refusal (owed: name the money lane's kill-switch box in
      `after` once it has an id) {id: paper-drill; files: desk/placing.py,
      tests/unit/test_placing.py; after: paper-adapter, paper-stops}
- [x] Morning and evening messages, and an alarm on silence (#142; remains: paper-running calls it, something outside the desk runs `messenger.watch`, his bot key in the desk's environment)
      {id: paper-messages; files: desk/messenger.py, tests/unit/test_messenger.py,
      manifest.toml}
- [x] Unattended running, and recovery from a restart (#152; remains: the process that asks for a step, the price store's door, DATA's rates)
      {id: paper-running; files: desk/running.py, desk/placing.py,
      tests/unit/test_running.py, tests/unit/test_placing.py, manifest.toml;
      after: paper-adapter, paper-stops, paper-messages}
- [x] **No paper order until the money lane's kill switch has been drilled** (EMG-02) (#155: drilled once each day at the step's first work)
      {id: paper-kill-drilled; files: desk/running.py, tests/unit/test_running.py;
      after: money-kill, paper-drill, paper-running}
- [x] Conformance trades, on paper, one London and one US line, each in its market's hours:
      a market buy at the open; the resting stop placed, triggered, and cancelled on a sale;
      a partial fill if the paper broker gives one; a rejection. Each real result recorded
      beside the pretend broker's, and the pretend broker fixed where they differ.
      (Waits for 2026-11-16: the trial trades need London and US markets open, and weekend markets are shut.)
      Done: Monday 16 Nov's London and US files compared; ids, the stop step, the gate's refusal, the broker's reasons and the soak command landed (#433, #452, #488, #512, #565, #572, #610, #686). The stop step is judged on fills and holdings (#779). Remains: a part fill is unseen (the paper broker gave none at 1, 16 or 18 shares); the next live US run to confirm 6 of 6
      {id: paper-conformance; files: *; after: paper-gateway, paper-check, paper-stops,
      paper-drill; waits: 2026-11-16}
- [x] The desk's own process supervised: one supervisor, health judged from outside by dated
      receipts, surviving a reboot, a dropped network and a broker disconnect; a ledger of
      operator actions proving seven days without one, bar the ruled Gateway re-login (OPS-01, OPS-02, OPS-04, OPS-10, NS-01)
      Done: the step is the first registered job (#490), `tell` sends what health finds (#499), the hours and the 03:00 window (#1631, #1639). Nothing remains in code (#2550); the real seven days run on the PC. Windows starting it is its own box below (his, coordinator 54)
      {id: paper-supervised; files: desk/supervisor.py, tests/unit/test_supervisor.py; check: tests/unit/test_supervisor.py::test_seven_days_without_an_operator_action_are_counted_from_the_ledger}
- [x] The kill drill: a test in test_supervisor.py kills the supervisor's real step child mid-run and sees it restarted with a dated receipt (G3 split, runner ops 123); never the live desk in market hours (#1993: the real `supervise` loop, the step's child killed from outside, receipts dated 08:00 and 08:05)
      {id: paper-supervised-drill; files: desk/supervisor.py, tests/unit/test_supervisor.py; after: paper-running}
- [ ] Windows starts the supervisor and `tell` at boot: a new Windows task on his PC (his yes in chat, Sun 22 Nov 09:5x: "Yes, add it")
      Done: `python -m desk.supervisor install ROOT` makes both schtasks, each starting in the code folder (#2102, #2110). Remains: he runs it once from an administrator console on his PC (tasks run as that user, so KESTREL2_DATA and Telegram settings are seen)
      (plan steward, 27 Nov: his yes is recorded, after-first-light.md line 487, Sun 22 Nov 09:5x, "Yes, add it"; no question waits. The wait stays for his hand, not his answer: `schtasks /SC ONSTART` runs only from a console he opens as administrator (desk/supervisor.py:31), and no session may elevate or enter his password, hard line: credentials)
      (coordinator 320, 28 Nov: the supervisor is the desk's one scheduler, DECISIONS 28 Nov 'one owner of the desk's schedule'; once this box ticks, the runner's `daily.py` JOBS stand-in is retired, never before)
      {id: paper-supervisor-windows; files: desk/supervisor.py, tests/unit/test_supervisor.py; waits: operator; check: tests/unit/test_supervisor.py::test_the_install_receipt_proves_both_tasks_started_at_boot}
- [x] The running process always on main's latest code, and a money-path change reaching
      it only at a safe point, never mid-send (OPS-05, OPS-16) (#752: the supervisor pulls main fast-forward only between runs with every job's lock held; a failed pull is a receipt and the old code runs on; remains: Windows starting the supervisor)
      {id: paper-on-main; files: desk/supervisor.py, tests/unit/test_supervisor.py}
- [x] The messages: a start-of-day card by 05:40; an end-of-day summary with the profit,
      the streak and the verdict; a line on every change of state and "the desk is not
      trading" by 09:30 UK; urgency levels without storms; one messenger with a delivery
      record, the merge line and the runner's alerts behind the same door (MSG-02, MSG-03,
      MSG-04, MSG-09, MSG-11)
      Remains: hourly P&L (#471, #492), the kill and halt line (#502) and the email fallback (#484, wired into the step in #1309; the runner must hand SMTP_*, a preflight line is owed) landed; desk/messenger.py is at its 400-line limit and desk/ has 92 of 10,500 lines left, so the new messages are a fold inside the desk/ ceiling: shrink or merge messenger code first, as split-desk-keeper did, never a ceiling raise (coordinator 54, 22 Nov: re-carded so it is not blocked; a raise would be his). The daily messages end the last-day lines with the verdict and streak (#1636, MSG-03); the 05:40 start-of-day card (#1864; only the card moved, notes and reminders stay at his 08:00) and the 09:30 "not trading" line (#1852 wired `messenger.idle` into `running._say`; #1880 proves it through the step) landed; the pre-flight line now names the email door (#1925; unset email is READY, phone alone works; the runner must still hand SMTP_*, runner ops) (the streak shows as N of 10, #1665; the streak-above-0 test landed, #1675; messenger.py shrunk to 395 lines, #1698). The evening message now names each lost stop (#805); messenger split to 349 lines (#782)
      (runner ops 112, 23 Nov: claim adds desk/command.py for the SMTP preflight line, the one item left; the 2026-11-24 wait was that missing file, so it is lifted)
      {id: paper-cards; files: desk/running.py, tests/unit/test_running*.py, tests/unit/test_command.py, desk/messenger.py, desk/messenger_parts.py, manifest.toml,
      tests/unit/test_messenger.py, tests/unit/test_messenger_parts.py, desk/command.py; after: paper-messages, paper-running}
- [x] FIRST-LIGHT counted by the desk itself: ten consecutive clean days, and a day that
      sent nothing cannot be green (NS-10) (#511: `desk/streak.py`; remains: showing the streak in the day's message and the pre-flight line)
      {id: paper-first-light; files: desk/streak.py, tests/unit/test_streak.py,
      manifest.toml; after: paper-running}
- [x] An independent watcher of the supervisor, which is restarted weekly (OPS-03)
      {id: paper-watcher; files: desk/watcher.py, tests/unit/test_watcher.py; check: tests/unit/test_watcher.py::test_the_watcher_raises_when_the_supervisor_receipt_is_stale}
- [x] The desk supervisor proved in SimCity: a SimCity week run under the supervisor on the pretend broker and
      clock, its step killed mid-run, is restarted with a dated receipt and the week ends with no operator action
      counted; no Windows task, no gateway, nothing of his (builders lead, 27 Nov: PAPER had no box buildable and
      provable through SimCity without the operator). The claim is the test alone: the supervisor's module is held by two
      open boxes, PAPER's two slots; if SimCity needs a door for it, that door is a MONEY box first and this one waits on it
      {id: paper-supervisor-simcity; files: tests/unit/test_supervisor_simcity.py; check: tests/unit/test_supervisor_simcity.py::test_a_simcity_week_under_the_supervisor_restarts_a_killed_step_without_the_operator}
- [x] Backups: the fill ledger and the day records copied twice, one copy off the PC, and a
      restore drilled every quarter (DQ-05, DQ-09) (#515: `desk/records_kept.py`; remains: the runner calling it nightly, runner-side work, coordinator 54, 22 Nov: not his)
      {id: paper-backups; files: desk/backup.py, tests/unit/test_backup.py, manifest.toml}
- [ ] The day's extras: missed winners, blocked signals, and the running cost set against
      net profit each week (MSG-13, NS-14) (coordinator 54, 22 Nov: it comes after paper-cards and edits the same messenger file; not his)
      Remains: blocked signals and weekly cost beside net profit landed (#1940); missed winners wait on a record of signals not taken (R-PAPER-41, MONEY's `desk/day*.py`: runner ops 122, 23 Nov,
      after two PAPER sessions stopped at their claim)
      {id: paper-extras; files: desk/messenger.py, tests/unit/test_messenger.py; waits: R-PAPER-41; check: tests/unit/test_messenger.py::test_the_week_names_its_missed_winners}

- [x] **ONE DOOR FOR PRICES, the command's pound** (his 22 Nov ~10:00, "paramount": every price is read from market_history.db or market_live.db alone): `command_parts.rates` asks `keeper.pound`, never
      `rates.csv` first nor IBKR or the archive directly (desk/command_parts.py:36-64); conformance never falls back
      to `archive.fetch` (conformance_parts.py:70); wire: running and the command; gate: a test with the broker and
      archive stubbed to fail, the rate still read from the database (#1674; remains: `desk/command.py` still passes `broker=` to `rates` as an ignored parameter and its preflight text says "kept before"; a later card removes both and `pound.log`)
      {id: paper-door-pound; files: desk/command_parts.py, desk/conformance_parts.py, tests/unit/test_command*.py, tests/unit/test_conformance*.py}
- [x] The desk step's time beside the fill wait (#1868) (split from money-round-cap by runner ops 106, 23 Nov: the lane wall bars
      MONEY from desk/paper.py): `STEP_SECONDS, STEP_MARGIN = 900, 60` in desk/paper.py beside `FILL_SECONDS`, the one home
      money-round-cap then reads; gate: a test that (STEP_SECONDS - STEP_MARGIN) // FILL_SECONDS is 7
      {id: paper-step-time; files: desk/paper.py, tests/unit/test_paper*.py}
- [x] Running fixtures carry a traded volume (split from money-small by runner ops 108, 23 Nov: the lane wall bars
      MONEY from these tests): the fixtures of tests/unit/test_running.py and tests/unit/test_running_tell.py give
      each line a volume of 10**7 shares a day, so the 1% liquidity cap money-small feeds from the trading day
      never shrinks their orders; no behaviour changes today; gate: both files green on main with the volume set (#1896)
      {id: paper-small-volume; files: tests/unit/test_running.py, tests/unit/test_running_tell.py}
- [x] The step's two ledger reads hand the book what it needs to halt on a gapped stop (for money-time-gaps, its
      28 Nov ending: the book's collect takes the lines, the settings and a tell, and halts buying on a stop sold past
      the gap loss, but the step's ledger update and the recovery after a restart still pass none): each records the
      day's rates first and passes them, so a gapped stop halts buying whichever caller finds it. Edits only
      {id: paper-collect-callers; files: desk/running.py, desk/running_parts.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_the_steps_ledger_and_recovery_hand_collect_the_lines_settings_and_tell}
- [x] The step's fixtures carry a real move (for money-small, its 28 Nov ending: a thin-trade flag in the day's buy
      flags every fixture buy, since their flat bars give no expected gain, and the step's tests then count one note
      too many): the fixtures of the step's tests give each line bars with a move and a volume, so a buy's expected
      gain clears twice its cost and no fixture buy is flagged; no behaviour changes today
      {id: paper-running-move; files: tests/unit/test_running.py, tests/unit/test_running_tell.py; check: tests/unit/test_running.py::test_the_fixtures_buys_clear_twice_their_round_trip_cost}
- [x] One order cap per desk step, PAPER's half (card paper-step-one-cap, R-RUNNER-576; coordinator 333, Sat 28 Nov,
      before Mon 30 Nov 08:00, pattern 24): the step makes one round list and hands it to every round it runs, the
      day's, the again and the intraday, so a step where London's day round and an intraday round both fall sends
      at most paper.MAX_ORDERS market orders and carries the rest. Money path: A6 blind review.
      Gate, written first: such a step, the pretend broker never filling, asks the broker at most MAX_ORDERS times.
      #2556 closed on its blind review's BLOCK (29 Nov): re-issued after money-again-carried, its test not stubbing _round; landed #2563, blind review APPROVE; found, not fixed: rounds._round writes the again note even when handed a full list (R-PAPER-46 to MONEY)
      {id: paper-step-one-cap; files: desk/running.py, tests/unit/test_running_cap.py; after: money-again-carried; check: tests/unit/test_running_cap.py::test_a_step_with_a_day_and_an_intraday_round_sends_at_most_the_cap}
- [x] The paper door keeps the desk's stop and the zoo's stop on one ticker apart (coordinator 284, 28 Nov;
      MONEY's 01:58 ending on zoo-own-side: 'desk/paper.py (per-side stops)'): read, set, move and cancel a
      resting stop by ticker and side, as methods beside today's, so the Broker interface and its one contract
      stay green until money-side-stops adds them there. Gate: a gateway tape with two stops on one ticker, the
      zoo's cancelled, the desk's still resting. Edits only, no new desk/ file
      {id: paper-side-stops; files: desk/paper.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_two_stops_on_one_ticker_rest_apart_by_side}
- [x] The paper account moves and cancels one side's stop alone (coordinator 358, 29 Nov; for zoo-own-side,
      whose run ended BLOCKED three times on the paper side lacking set, move and cancel of
      stops by side; `placing.Paper.restop` keys a stop by ticker alone): the paper door reads a side's stops (`paper.stops_of`, #2476), but the paper account
      behind the send path moves and cancels a line's stop by ticker alone. Moving or cancelling the zoo's stop
      reads and touches the zoo's alone, the desk's resting as it was, and the desk's the same way round, never
      unprotected meanwhile (R-RUNNER-437, his 22 Nov zoo ruling, paper only). Gate: a gateway tape with two
      stops on one ticker, the zoo's moved then cancelled, the desk's untouched. Edits only, no new desk/ file
      Done in #2606. Found, not fixed: `place`/`parts.due` size the desk's stop for all shares held; zoo client id is desk+1 (R-PAPER-47 names it once in paper.py).
      {id: paper-side-moves; files: desk/placing.py, tests/unit/test_placing_restop.py; check: tests/unit/test_placing_restop.py::test_the_zoos_stop_moves_and_cancels_and_the_desks_rests}
- [x] A zoo buy's stop rests on the zoo's own side, and both brokers list both sides' stops (coordinator 403,
      29 Nov; #2713's blind BLOCK on 4fbc82d9, reproduced with the fixtures of the restop tests): the paper
      account rests a zoo buy's stop through the desk's own client, never under the zoo's (paper.ZOO_CLIENT), so
      moving the zoo's stop by side finds none and stops the day's step (pattern 20); and the paper account's
      stops list only the desk's own side while the pretend broker lists both, so a gate reading them disagrees
      between the two. A zoo buy's stop rests under the zoo's client; the paper account's stops list each side's
      stops as the pretend broker does. Paper only; edits only, no new desk/ file. Money path: A6 blind review.
      Gate, written first: a zoo buy placed on the paper account's fixtures, its stop then moved on the zoo's side,
      the desk's stop untouched, and the stops listed on both sides.
      Remains (#2724 landed the listing of both sides): a zoo buy's stop under the zoo's client, with fills, report,
      cancel, clearance, sale and _putback reading both sides (the readers are box paper-zoo-readers, first; the book's per-side counts are MONEY's, zoo-own-side)
      Split (coordinator 475, 1 Dec; the runner's 20:28 news: four sessions since 29 Nov each found the readers
      must move before the writer): the readers are box paper-zoo-readers; this box moves the stop after them
      Narrowed (coordinator 645, 5 Dec; set aside 3 Dec 17:56 on "the shared-line gate, the stop's size and migrating
      existing zoo stops need more than these files and a 10-minute card"): this box is ONLY a NEW zoo buy's stop resting
      and moved on the zoo's side (the carried lane/paper-1203-171219-s1 holds most of it). Out of this box, never in
      its claim: the shared-line gate, the stop's size, and re-homing zoo stops already resting; a run that meets one
      names it under PAPER's "found, not fixed" in STATUS and finishes the rest
      Remains (#3365, 5 Dec): the zoo's order and stop go under the zoo's client and the kill switch cancels both sides; open: blind review finding 1, a line both desk and zoo hold (R-PAPER-54)
      Claim widened (coordinator 718, 5 Dec 15:4x): its 14:09 run ended BLOCKED on desk/running_parts.py, outside its claim (pattern 21).
      {id: paper-zoo-stop-rests; after: paper-zoo-readers, paper-door-free; files: desk/placing.py, desk/paper.py, desk/running_parts.py, tests/unit/test_placing_restop.py, tests/unit/test_paper.py; check: tests/unit/test_placing_restop.py::test_a_zoo_buys_stop_rests_on_the_zoos_side_and_is_moved_there}
- [x] The paper account's readers take the zoo's client as the desk's own (coordinator 475, 1 Dec; readers
      first, for paper-zoo-stop-rests and paper-conformance-beside-zoo): `reports` (fills, orders, stops) and
      `clearance` (the day's check, the desk's resting stops told from anyone else's) read an order, fill or stop
      under the zoo's client (`paper.ZOO_CLIENT`) as the desk's own, on the zoo's side, never as another desk's;
      nothing yet rests a stop there, so no live behaviour changes. Paper only; edits only, no new desk/ file.
      Money path: A6 blind review. Gate, written first: a fixture account with a zoo fill and a zoo stop under
      the zoo's client reads both as the desk's own, the day's check clean Remains (#2831): per-side attribution waits on MONEY; `book.reconcile` still reads separate stops.
      {id: paper-zoo-readers; files: desk/reports.py, desk/clearance.py, tests/unit/test_reports.py, tests/unit/test_clearance.py; check: tests/unit/test_reports.py::test_a_fill_and_a_stop_under_the_zoos_client_are_the_desks_own}
- [x] A step's second order never finds its client id still taken (coordinator 477, 1 Dec; his 21:4x "Ensure
      uk and us conformance trades are fully functional"): at 20:57:26 the zoo's NVDA sale was sent and filled,
      and one second later its SPCX sale was refused at connect, IBKR 326 'client id already in use', which
      turned the kill switch on and stops all trading until he releases it (pattern 20). Each conversation
      dials a new link under the same client id, and the next can start before the gateway has freed the id
      from the last. A conversation ends only when the gateway has closed its side, or a step's orders on one
      side share one conversation; never a retry or a sleep. A 326 at connect stays a refusal that names it.
      Paper only; edits only, no new desk/ file. Money path: A6 blind review. Gate, written first: a fake
      gateway that frees an id only after it closes its side, two conversations back to back under one id,
      the second started and answered
      {id: paper-door-free; files: desk/paper.py, tests/unit/test_paper.py, tests/unit/test_gateway.py; check: tests/unit/test_paper.py::test_a_conversation_back_to_back_under_one_client_id_is_answered}
- [x] FIRST-LIGHT: the rehearsal ends inside its time and leaves nothing working (coordinator 298, 28 Nov; tag: coordinator 300, Monday's rehearsal reads NO-GO until it lands): Saturday's zoo-on
      rehearsal sent 28 one-share orders, each given the fill wait (120 s) on a shut market, and the runner ended
      it at 3600 s at Friday's 09:40 bar, before its own cancel ran: a buy and its stop were left resting at the
      paper broker (failure pattern 24). On a shut market no order can fill, so the rehearsal's account waits a few
      seconds, the wait given to the account the rehearsal builds (one send path, one home for each wait); a
      rehearsal whose next order would pass its time stops, cancels its own and names the stop. Rejected: a longer
      job timeout; skipping the send. Gate: a test, written first, where a planted rehearsal of 28 orders ends
      inside its limit with no order of its own working. Measured Sat 28 Nov 13:45 after #2469 (the 5 s wait):
      a whole Friday is 313 orders at about 10 s each, plus three 30 s gateway dial timeouts, so the 3300 s ran
      out at Friday's 17:50 bar, NO-GO, nothing left working; the planted rehearsal holds a Friday's 313 orders (#2469, #2489: shut-market wait 3 s, seen red at 5 s and green at 3 s; remains: the per-order cost is estimated, the next real rehearsal's tape confirms it and that the broker cancels a short-lived buy cleanly)
      {id: paper-rehearsal-wait; files: desk/command.py, desk/placing.py, tests/unit/test_command.py, tests/unit/test_placing.py; check: tests/unit/test_command.py::test_a_rehearsal_of_many_orders_ends_inside_its_time_with_none_working}
- [x] Conformance sees its own shares: on 30 Nov 08:35 (and Fri 27 Nov 13:54) conformance-london refused to
      begin, 'SMGB: the broker holds 0, the desk's book 33', while a whole read of the paper account at 08:49
      (client 229, read-only, kestrel2_data/conformance/o417-account-read-20261130.txt) shows the broker holds
      33 SMGB, conformance's own buy of 25 Nov (20261124-conf3lse1013-SMGB). Suspect, unproven: the desk's
      share set apart (tape.share, Door.apart) names SMGB, so conformance's own door cannot see its own
      holding. Also: its stop (20261124-conf3lse1013-SMGB-stop, broker id 728327723) rested on Sat 28 Nov and
      is gone at 08:49 with no fill (SMGB never below 55.48): find what cancelled it. Reproduce first (A2),
      a test plants a line in both shares; conformance either reads its own holding or names the overlap
      in plain words; no special case for SMGB (R-RUNNER-569)
      {id: paper-conformance-own-share; files: desk/conformance.py, desk/conformance_tape.py, desk/conformance_parts.py, tests/unit/test_conformance*.py; check: tests/unit/test_conformance.py::test_a_holding_of_the_runs_own_is_read_as_its_own_and_one_both_hold_is_named}
- [x] Conformance never leaves its own shares without a stop (PAPER-s1's finding in #2760, 30 Nov): `settle`
      (R-RUNNER-569) cancels every resting order of its own client before a run, its protective stop included,
      while the shares it guards stay held: 33 SMGB, conformance's own buy of 25 Nov, have stood at the paper broker
      with no stop since the 30 Nov 08:35 run, and the leftover still bars every run. Reproduce first (A2): a test
      plants a held line with its resting stop; after settle the line is either still stopped or sold, never
      held bare, and a run is not barred by a holding its own settle could have closed. The options (keep the
      stop while shares are held, or settle sells its leftover) and the reason in DECISIONS; no special case for SMGB
      {id: paper-conformance-stop-kept; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_settle.py, docs/DECISIONS.md; after: paper-conformance-own-share; check: tests/unit/test_conformance_settle.py::test_settle_never_leaves_its_own_held_line_without_a_stop}
- [x] Conformance's settling sale is never barred by the check it must come before (coordinator 461, his 06:1x
      Tue 1 Dec "conformance trades looping across uk and us" and 07:0x "Why wait?"): today's 08:35 London run ended
      NOT BEGUN: settle tried to sell conformance's own 33 SMGB, and the sale was refused "the paper account has not
      been checked today" (clearance.require on conformance's own record: settle runs before the run's check); the
      check then named the same 33 SMGB without a stop, so the account is never quiet and no run can begin
      (pattern 20). paper-conformance-stop-kept's test planted a check already made that day. Reproduce first (A2):
      a test plants conformance's own held line with no check made today; settle then sells it (or names one real
      refusal), and the run's check after it finds the account quiet. One order of check and settle, decided in
      DECISIONS with the options; no special case for SMGB; the desk's own gate is never loosened for desk orders.
      Re-carded by coordinator 463 with desk/clearance.py (#2771 found the fix there: option (c), DECISIONS 1 Dec)
      The clearance half is #2773 (the check counts conformance's own unstopped held line as settling); what
      remains is the run's check before settle, then settle, then check: tests/unit/test_conformance.py's one-check
      count moves with it, so it is claimed (the 09:25 run ended BLOCKED on it)
      {id: paper-settle-before-check; files: desk/clearance.py, tests/unit/test_clearance.py, tests/unit/test_conformance.py, desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_settle.py, docs/DECISIONS.md; check: tests/unit/test_conformance_settle.py::test_settle_sells_its_own_leftover_on_a_day_not_yet_checked}
      MET (#2773, #2775, coordinator 465): London's 10:07 Tue 1 Dec run sold 33 of 33 SMGB, then checked clean and ran 6 of 6
- [ ] Conformance always has a line to trade beside the zoo (coordinator 473, his standing order "conformance
      trades looping across uk and us", 1 Dec): US conformance ran 6 of 6 every 15 minutes until 19:27 Tue 1 Dec,
      then the zoo bought AAPL at 19:41 and held all seven US plain lines, and the 19:42 and 19:57 runs failed
      'the broker lists no plain line of the market for the run to trade': `_plain` drops every line the desk
      holds, so the run can never begin while the zoo holds them all, and London meets the same as the zoo grows
      (pattern 20). Reproduce first (A2): a test plants a market whose every plain line the desk holds; the run
      still trades a line and leaves the desk's holding of it unmoved (`_moved`), or names one real refusal.
      Preferred: trade beside the desk's holding on its own side (#2760), still never on a contract with a working
      order; if that cannot keep the desk's shares and stops untouched, say why in DECISIONS and end BLOCKED
      naming the other route (a line the zoo never takes, carded to its owner). No hand list of lines, no special
      case for a symbol; A6 blind review (the paper broker's path). Re-scoped (coordinator 475, 1 Dec 21:3x) to
      route (c) of #2789's DECISIONS entry, its blind review having rejected (a) built in conformance.py alone:
      `reports.ours` and `tape.share` take the desk's share of a held line as shares, never the whole symbol, and
      zoo stops (client 224) are seen; the test drives the real `placing.Paper` and `clearance.differences` on a
      held line, so it fails on the pretend broker's fake door
      Re-carded (coordinator 535, 4 Dec): route (b) cannot serve US. The master's zoo (`intraday.zoo_lines`) takes
      every traded line but IB1T, SPY and QQQ, and SPY and QQQ are not retail, so once the zoo holds its seven US
      lines conformance has none; giving one up breaks his rulings (every US security; 29 Nov every London line).
      R-PAPER-51 closed: met in form by `intraday.zoo_lines`. So route (c), with `desk/placing.py` claimed (K1):
      `Paper._before` (caller `Paper.place`, this file) lets the desk's sale go while a conformance stop rests on
      the same contract under its own client, cancelling only its own side's stop; `on` (callers `desk/conformance.py`
      and this file) reads one side's shares and stops, so a desk or zoo stop is sized from its own side, never the
      whole account. Acceptance is #2912's four review findings, each a test: a failed run on a held line never
      bars a later run; a desk or zoo stop firing mid-run leaves the run's shares read right; the run's stop never
      blocks the desk's sale; a desk or zoo stop is sized from its side (5, not 23). Remains (#3052, route (c) by stops BLOCKED
      again, f16c023a; code reverted): the run's shares from its own fills, collected before every read; claim also
      MONEY's book, restop and day modules, and desk/conformance_parts.py. Re-carded (coordinator 644, 5 Dec 03:4x, on K1 03:30 and test_an_open_box_names_only_files_its_lane_may_change): book.py, restop.py and day.py are MONEY's, so the per-side share counts in MONEY's book ride MONEY's open box zoo-own-side and this box waits on it; it claims desk/conformance_parts.py, its own. A6 blind review (money path)
      Claim lent (coordinator 718, 5 Dec 15:5x): desk/placing.py goes to T0 paper-pending-cancel-waits (PAPER has 2 slots); it returns here when that box ticks (runner ops 728: `after:` it; placing.py is in 3 open PAPER boxes of 2 slots until then, so K1 names it). Returned (runner ops 745, 6 Dec 05:4x): paper-pending-cancel-waits ticked (#3405).
      Part landed (#3501, 7 Dec 20:31): the account read beside the zoo (`paper.SIDE`, clients 222 and 224, one home):
      US conformance at 20:42 BEGAN, no longer refused 'not quiet' on the zoo's VHYG and MSTR stops (soak.csv); it then
      stopped on a gateway read timeout ('read waited 30 s', as desk-day 18:30 and the US keeper, O347). Remains: #2912's
      four findings above, unchanged (coordinator 803).
      Claim lent (coordinator 827, 8 Dec 09:2x): desk/conformance_parts.py goes to paper-conformance-unpriced (PAPER has 2 slots;
      this box waits on zoo-own-side anyway); it returns here when that box ticks (`after:` it).
      (coordinator cards, Wed 9 Dec 06:5x, O405/O406): three blind reviews blocked it on one root: the run's shares were the account less the desk's and the zoo's,
      so a neighbour's buy mid-run moved them. paper-conformance-own-fills makes the run's shares its own fills first; this
      box then trades beside the zoo on that. A desk or zoo stop still sized wrong while the run holds an unstopped share is
      MONEY's: say it under found, not fixed, with its test, never edit desk/book.py or desk/restop.py.
      {id: paper-conformance-beside-zoo; after: paper-conformance-own-fills, zoo-own-side, paper-pending-cancel-waits, paper-conformance-unpriced; files: desk/placing.py, desk/conformance.py, desk/conformance_tape.py, desk/reports.py, desk/clearance.py, tests/unit/test_conformance.py, tests/unit/test_conformance_settle.py, tests/unit/test_reports.py, tests/unit/test_placing.py, tests/unit/test_clearance.py, docs/DECISIONS.md; check: tests/unit/test_conformance.py::test_a_run_trades_beside_a_desk_that_holds_every_plain_line}
- [x] **One line's account difference never stops the desk** (coordinator 783, Mon 7 Dec 07:15 preflight NOT READY; pattern
      20, third time: 24 Nov VHYG, 4 Dec 12:31 IDTL, 7 Dec VHYG). `desk/running.py`'s day check refuses EVERY order when
      the paper account differs from the desk's book on one line ("so no order goes"). After the desk's own put-right, a
      line the check still names is refused alone, named once with the check's words; every other line's round goes.
      Never a symbol special case; the check's per-line findings typed, not text. Opus blind review (money path).
      Built by chat 505's order (his Mon 7 Dec 07:3x "Fix at root now ... I approve"; the token governor allowed no PAPER session). Claim widened to desk/command.py (the preflight, where 07:15 failed), desk/placing.py (the one door that asks `clearance.require`, now with the order's line) and tests/unit/test_command.py, test_placing.py: the preflight and the order door refused every line too. The desk's own waiting order (a market buy of 1, PreSubmitted) is consistent when its resting stop is sized for it (VHYG: stop 25, book 24), named nowhere; a still-named line is parked alone by `clearance.line_of`; only an order not the desk's own (`account_wide`) stops all.
      {id: paper-one-line-account; files: desk/running.py, desk/clearance.py, desk/command.py, desk/placing.py, tests/unit/test_running.py, tests/unit/test_clearance.py, tests/unit/test_command.py, docs/PLAN.md; check: tests/unit/test_running.py::test_a_line_the_check_names_is_refused_alone_and_every_other_line_trades}
- [x] Conformance never draws a line its own buy would be refused on (coordinator 501, Thu 3 Dec): 10 of 20
      conformance-london runs today FAILED 'the emergency rule: IB1T trades at 4.0324, at or under the stop of
      4.109940': `plan` sizes the buy's stop from the session-before close while IB1T trades 12% under it, so the
      desk's gate rightly refuses and the round names a fault that is the market, never the broker (pattern 20).
      Reproduce first (A2): a test plants a line whose live price is under the stop sized from its last close; the
      plan draws another line, or with none left names one plain refusal; never a second sizing path, never a
      symbol named. Same root in US (coordinator 503, 15:25 Thu 3 Dec): MSTR's stop sized at 75.573 from an 83.97
      close while MSTR traded 71.85, so the 1-share buy filled and its stop sold at once (71.79); the account read
      0 -> 0 and conformance's kill switch went on (Unprotected): every conformance run stops until this lands
      {id: paper-conformance-stale-stop; files: desk/conformance_parts.py, tests/unit/test_conformance_soak.py; check: tests/unit/test_conformance_soak.py::test_a_line_trading_under_its_sized_stop_is_never_drawn}
- [x] Conformance never draws a line with no price of today (coordinator 504, Thu 3 Dec): at 15:24 the store held
      no MSTR bar of today (the keeper's 15:00 US round kept 0 of 9 lines), so `plan` had no live price and sized
      the stop at 75.573 from the 83.97 close; the 1-share buy filled at 71.85, its stop sold at once (71.79), the
      place failed Unprotected and conformance's kill switch went on (trades-us-20261203-1524.csv). A line whose
      price today is unknown cannot be shown to trade over its stop. Reproduce first (A2): a test plants a line
      with no bar of today; the plan draws another line, or with none left names one plain refusal, by the same
      path as a line under its stop (#2865); the fixtures of test_conformance*.py that plan a run are given a
      price of today, never loosened (SimCity's are money-simcity-price-of-today's)
      {id: paper-conformance-no-price; after: paper-conformance-stale-stop, money-simcity-price-of-today; files: desk/conformance_parts.py, tests/unit/test_conformance.py, tests/unit/test_conformance_soak.py, tests/unit/test_conformance_store.py; check: tests/unit/test_conformance.py::test_a_line_with_no_price_of_today_is_never_drawn}
- [x] Conformance always progresses: one line's fault never stops every run (his Thu 3 Dec: "you must goal and
      loop on conformance trades across uk and us until we have a consistent run of green trades with no issues ...
      how can we mechanically ensure conformance trades always progress and proceed"). At 15:25 Thu 3 Dec MSTR's
      1-share buy filled and its stop sold at once; the broker's account read 0 -> 0, the send path called it
      Unprotected and, with no one to tell, pulled conformance's kill switch (book._disagreed, money-unprotected-line-found), though the record's
      last step found the account as found: every UK and US run since is NOT BEGUN (pattern 20). A line-level fault
      ends THAT run as a named FAULT in the broker's words and the next run draws again; the switch is pulled only
      when the line may not be as found (book not the broker's on it, or held without its stop; an order the broker
      may hold, pattern 23). The goal as a number: each market's count of clean runs in a row, read from the soak
      ledger by one function, said in the hourly Telegram with the last fault; a market with no run begun for two
      rounds while its venue is open and the Gateway up is said as a FAULT line, never silence. Tests first: a
      planted Unprotected on a line found protected leaves the switch off and the next run sends; a planted
      possibly-held order still pulls it; the streak counts and resets on a fault. No retry, no ticker named
      {id: paper-conformance-progress; after: money-unprotected-line-found; files: desk/conformance.py, desk/conformance_tape.py, desk/command.py, docs/FAILURE_PATTERNS.md, tests/unit/test_command.py, tests/unit/test_conformance_progress.py; check: tests/unit/test_conformance_progress.py::test_a_line_found_protected_after_unprotected_leaves_the_switch_off_and_the_next_run_sends}
- [x] The hourly Day figure is the day record's own (O209, pattern 8): Tue 1 Dec the 20:03 Telegram said -27.65 while
      the day's record said -328.07. `pnl` reads the day's profit after costs from the one function that writes the
      record, never a sum of its own. Built (#2916): pnl.report takes the record's profit; remains: drop `pnl._gain` when desk/simcity_incidents.py moves, one function in day.publish (needs desk/day.py)
      {id: paper-pnl-one-figure; files: desk/pnl.py, tests/unit/test_pnl.py; check: tests/unit/test_pnl.py::test_the_hourly_day_figure_is_the_day_records_own}
- [x] The 05:40 card says when the day is checked, never "NOT ready" before its check (his Telegram Thu 3 Dec 05:40:
      'NOT ready: the desk would send NO order today ... not checked today', while the check runs at its wake and
      London traded at 09:04). Before the morning check the card says the check's time; after it, its verdict. Built (#2893); remains: a Ready card after a clean check is not sent
      {id: paper-morning-card-honest; files: desk/messenger.py, tests/unit/test_messenger.py; check: tests/unit/test_messenger.py::test_the_morning_message_says_whether_anything_stops_the_desk_today}
- [x] The rehearsal's NO-GO names what failed (card nogo-line-names-cause, R-RUNNER-442): a rehearsal whose first
      or last account read stalls still ends REHEARSAL NO-GO, never a bare TimeoutError: the line names that read
      ('the account read before the run stalled: <message>', or after it) and the step tally ('199 of 199 steps
      passed'); a failed step is told by its first fault's message, not its class alone. The account left as
      found stays unproven, so it stays NO-GO. The tally counts only the steps that ran: a rehearsal stopped early
      at step 10 of 199 reads '9 of 199 steps passed, 190 not run', never '198 of 199' (O105/O109, coordinator 318,
      28 Nov: #2496 landed with its blind review BLOCKED on this, so the box stays open; #2496 built the stalled-read line and the 'N of M' tally, but the check named below does not exist yet. done: #2512 the early-stopped count, #2568 its test)
      {id: nogo-line-names-cause; files: desk/command.py, tests/unit/test_command*.py; check: tests/unit/test_command.py::test_an_early_stopped_rehearsal_counts_only_the_steps_it_ran}
- [x] **The paper desk trades his pot's size: 234,000 pounds** (O233 (1) / O237 (3), his ruling 4 Dec 11:5x: "set the
      paper capital to the money you actually plan to trade", "i have £234,000 in my pot right now"; carded by
      coordinator 553, drafted by 547 and never landed): the desk's one capital, desk/command.py CAPITAL, is 10,000
      pounds, so every size, limit and A-GATE figure is judged on a pot 23 times smaller than his. CAPITAL becomes
      234,000; every limit is already a share of it (orders.Settings), so nothing else moves. Paper only: live capital
      stays his hard line. Gate, written first: CAPITAL is the ruling's 234,000 and the day-loss limit the gate reads is
      4% of it, 9,360 pounds
      After (coordinator 560, O245): on CAPITAL 234,000 sixteen tests in nine files fail and all pass on 10,000 (run 4 Dec
      14:4x: the conformance run sizes 425 shares where it pinned 18; eight lab tests priced or pinned on the old pot), so
      those tests are made to hold at any capital first, in their own lanes' boxes; this box then flips the one number
      Measured (coordinator 605, 4 Dec 23:5x, CAPITAL planted at 234,000 on main 95c992f3, whole unit suite): one test fails,
      tests/unit/test_conformance_action.py's stop fill pinned at 18 (425 at 234,000); this box makes it hold at either pot
      (its counts from the capital it is given, as #3157 did, intent kept), then flips the one number (the 23:13 run stopped there)
      Done (#3229): CAPITAL is 234,000; the conformance-action test sizes the stop fill from the capital. Any other lane's test still pinned to 10,000 is red on GitHub and is that lane's box.
      {id: paper-capital-234k; files: desk/command.py, tests/unit/test_command.py, tests/unit/test_conformance_action.py; after: paper-conformance-reference, rungs-capital-any; check: tests/unit/test_command.py::test_the_paper_capital_is_his_pot_of_234000}
- [x] **The pre-flight names all its items** (O227 (b), coordinator 543, 4 Dec; Phase 3's "one pre-flight each
      trading morning"): the morning's line names phone, email, Gateway, kill switch, account, prices, pound and
      halts, but not the whole check green on main, one SimCity world lived, the rungs' known-answer cases, a
      canary bar across two sources, or the lines' checksums. Each is named in the line by its result, or "not
      built" when it is not; an unbuilt item never turns the line NOT READY (one item never stops the desk,
      pattern 20), a built one that fails does. Merged in (coordinator 553, PAPER's two desk/command.py slots, G30):
      O231 (4), the line said READY on 30 Nov-4 Dec with the deep run and the quality record red; a red last deep or
      quality record names itself and turns the line NO-GO, a missing one is named "not run". Gate, written first: a
      morning line missing any of the five names is refused by the test, and a planted red deep record turns a green
      morning NO-GO. Owed by the jobs: the deep run and quality jobs must write `desk/deep.record` and `desk/quality.record`
      (a RED line when red); until then the line says "not run" (#3162; R-PAPER-52, R-PAPER-53)
      {id: paper-preflight-names-all; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_names_the_check_a_world_the_rungs_the_canary_and_the_checksums}
- [x] **Conformance's tests name only lines that stay** (DATA's request 66 of 22 Nov in STATUS, #1634; coordinator 551):
      tests/unit/test_conformance.py takes SPY from LINES (its refusal step, its listings); SPY and QQQ leave LINES for
      lines.REFERENCE, so the tests read a refused line from REFERENCE or use a line that stays. Gate, written first: the
      conformance tests pass with SPY and QQQ absent from LINES. Merged in (coordinator 560, O245; test_conformance.py is
      in PAPER's two slots already, G30): its share counts follow the desk's own sizing, never pinned on the 10,000 pot
      (at 234,000 its run buys 425 where it pins 18), so the file passes at both capitals; paper-capital-234k waits on it
      Step 1 done (#3157: SPY from lines.REFERENCE, counts from a fifth of CAPITAL, passes at 10,000 and 234,000). Done (#3191): the named check
      plants SPY and QQQ out of LINES and the conformance steps read them from lines.REFERENCE
      Claim widened (coordinator 586, 4 Dec 20:4x): the 20:06 run wrote the check and saw it fail for the real reason, desk/conformance_parts.py:204/216 and desk/conformance.py:294 read SPY from LINES (StopIteration); those reads move to lines.REFERENCE
      {id: paper-conformance-reference; files: tests/unit/test_conformance.py, desk/conformance_parts.py, desk/conformance.py; check: tests/unit/test_conformance.py::test_conformance_holds_with_spy_and_qqq_out_of_lines}

- [x] **The hourly P&L's tests follow the desk's cost rates** (coordinator 647, 5 Dec 04:0x; one home per number, A4): #3263's measured 0.11% spread and slippage turned five tests in tests/unit/test_pnl.py red, each pinning a figure worked out at 0.05%. Gate, written first: each expected figure is worked out from the desk's own rates (imported from the orders' parts module, never copied) and passes at today's and at doubled rates; no figure loosened
      {id: paper-pnl-follows-rates; files: tests/unit/test_pnl.py; check: tests/unit/test_pnl.py::test_the_hourly_figures_hold_at_doubled_cost_rates}

- [ ] **Conformance meets the IDTL morning live** (O250 (A), his Fri 4 Dec 15:4x): beside the existing runs, one paper run
      buys a zoo line with its stop resting on the desk's side, then restops it, at the real broker; the step's sides must
      agree (#557). Gate, written first: the run's plan holds a zoo buy under a desk-side stop and its restop
      {id: paper-conformance-other-side; files: desk/conformance_parts.py, tests/unit/test_conformance_action.py; after: money-one-line-fault; check: tests/unit/test_conformance_action.py::test_a_run_buys_a_zoo_line_under_a_desk_side_stop_and_restops_it}

- [x] **A conformance run with no line priced today does nothing and says so** (O380, pattern 20; coordinator
      827): at 08:42 and 08:57 Tue 8 Dec conformance-london raised 'SGLN: the store holds no price of today' and
      the runner sent DESK DOWN twice, because IBKR refused the keeper's London five-minute rounds (its farm, O347,
      outside the desk) so no London line had a price of today, and `plan` raises the first refusal when every
      line is left out. A data outage is said once by data-hover; conformance cannot size without today's price,
      so the run's right answer is 'nothing done: no line has a price of today' (as 'London is shut' is), with
      no order sent and the lines named. A line missing only its bar of the session before is still a fault, as
      today. Gate, written first: every plain line lacks today's five-minute bars; the run sends nothing,
      returns True and names each line; one line priced still trades. No catch-all; a typed refusal
      {id: paper-conformance-unpriced; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_store.py; check: tests/unit/test_conformance_store.py::test_a_run_with_no_line_priced_today_does_nothing_and_names_each_line}
- [x] **A part fill at the broker is the same step at the pretend** (pattern 15, coordinator 829 Tue 8 Dec): London's 10:15
      run on IDTL bought 1,292 of 20,004 shares before the desk withdrew the rest at 120 s; the pretend filled all 20,004,
      so 'a buy of the desk's size, a part fill if given' and 'the account left as found' read THE TWO SIDES DID
      DIFFERENT THINGS, though the real account was put back clean (conf9 sold 1,292, held none). The pretend is given
      the real side's fill of that buy, as it is given the real stop's price, and fills that many (13:16 the same on a
      stop: IB1T's sold 50 of 12,828 in 30 s, the pretend all). Gate, written first:
      a planted real part fill (a buy's and a stop's) and its withdrawn rest make both sides name the same shares at each step
      {id: paper-conformance-part-fill; after: paper-conformance-unpriced; files: desk/conformance_parts.py, tests/unit/test_conformance.py, desk/conformance.py; check: tests/unit/test_conformance.py::test_a_part_fill_at_the_broker_is_the_same_step_at_the_pretend}

- [x] **Each order's first fill moment read back from the kept times** (Q2 costs from real fills; 804):
      `order_times` writes `order_times.csv` but nothing reads it, so slippage cannot price a fill at its own
      moment (money-slippage-at-the-fill needs it). A reader gives order id to first fill UTC; a row with no
      fill is absent, never a default. Gate, written first
      {id: paper-fill-moments; files: desk/order_times.py, tests/unit/test_order_times.py; check: tests/unit/test_order_times.py::test_each_orders_first_fill_moment_is_read_back_from_the_kept_times}
- [x] **A NO-GO pre-flight halts buying for the day, and the next READY one lifts it** (Phase 3 pre-flight,
      OPS-04; 804): today `command.preflight` returns False and halts nothing. A NO-GO calls
      `halt.call(..., by="pre-flight", his=False)`; a later READY pre-flight lifts only its own halt. Gate, written first
      {id: paper-preflight-no-go-halts; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_no_go_preflight_halts_buying_and_the_next_ready_one_lifts_its_halt}
- [x] **The pre-flight proves his phone by a delivered message** (Phase 3 pre-flight, OPS-04; 804): today 'his
      phone' only checks that a key is set. One named message through `messenger.send`, read back from the
      delivery record; no record is NO-GO by name. Gate, written first
      {id: paper-preflight-delivered; files: desk/command.py, tests/unit/test_command.py; after: paper-preflight-no-go-halts; check: tests/unit/test_command.py::test_the_preflight_proves_his_phone_by_a_delivered_message}
- [x] **A line that differs names each side's shares beside the broker's** (Phase 5 side-by-side candidates;
      804): `clearance.differences` reads a holding gap as 'broker 33; desk 30, zoo 3, inc 0', so a gap is laid
      at one book's door. Gate, written first
      {id: paper-gap-by-side; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_a_holding_gap_names_each_sides_shares_beside_the_brokers}

- [x] The pre-flight lifts its own NO-GO halt once that halt's cause is gone, even while another probe is NOT READY (O365,
      Fable audit 8 Dec, pattern 20): desk/command.py:246-253 returns early on any wrong probe before the lift loop at
      :251, so yesterday's NO-GO (deep.record RED, since cleared) still holds every buy on every line while today's paper-
      account probe alone is NOT READY. Root: the lift reads `red` alone: no red job record and his phone heard lift the
      pre-flight's halt, whatever a NOT READY probe says.
      {id: paper-preflight-halt-lifts; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_preflight_whose_no_go_cause_is_gone_lifts_its_halt_though_another_probe_is_not_ready}
- [x] Go flat sells every held line it can, and a line it cannot sell is named, never ending the sales of the rest
      (pattern 20, one line never stops the desk; card factory 8 Dec): desk/goflat.py:98 catches only Stopped and Refused,
      but book.send raises placing.Unprotected for one line's disagreement (book.py:308-310), and goflat.py:91
      `lines[symbol]` raises KeyError for a held line no longer in TRADED; either ends the step with the other lines
      unsold. Root: each line's sale is its own turn; an Unprotected or an unknown held symbol becomes that line's words
      in `said`, and the loop goes on.
      {id: paper-goflat-one-line; files: desk/goflat.py, tests/unit/test_goflat.py; check: tests/unit/test_goflat.py::test_go_flat_sells_every_other_line_when_one_line_cannot_be_sold}
- [x] A rehearsal is refused while New York's after-hours can still fill an order past midnight UTC (R-RUNNER-415, the
      MSTR after-hours fill): desk/trading_hours.py:25 asks only `now.date()`'s sessions, so `trading(2026-12-08 00:30Z)`
      gives [] while 23:30Z the night before gives ['New York']. Root: `trading` asks the one calendar's sessions from the
      day before now through today.
      {id: paper-trading-hours-midnight; files: desk/trading_hours.py, tests/unit/test_trading_hours.py; check: tests/unit/test_trading_hours.py::test_an_order_could_fill_in_new_yorks_after_hours_past_midnight_utc}
- [x] The gateway's UK clock is the calendar's, changing at 01:00 UTC on the clocks' two Sundays (canon B3, one calendar
      source, pattern 8): desk/gateway.py:95-103 keeps its own copy of the UK clock, changing it by the whole UTC date;
      2027-03-28 00:30Z gives 01:30 BST where venues.uk_time gives 00:30 GMT, and 2026-10-25 is wrong the other way;
      messenger and running time his messages by it. Root: `_uk` reads venues.uk_time and its private `_sunday` import
      goes.
      {id: paper-gateway-one-uk-clock; files: desk/gateway.py, tests/unit/test_gateway.py; check: tests/unit/test_gateway.py::test_the_gateways_uk_clock_changes_at_one_in_the_morning_utc_as_the_calendars}
- [x] An SMTP_PORT that is not a number is refused when the email door is made, so the pre-flight's email probe never says
      ready for a door that cannot send (canon A2, validate once at the boundary): desk/messenger_parts.py:55 parses
      `int(port)` only at the first send, a ValueError rather than Undelivered, while command.py:144's probe calls
      `smtp(env)` and passes. Root: `smtp` parses the port once, on entry, naming SMTP_PORT.
      {id: paper-smtp-port-on-entry; files: desk/messenger_parts.py, tests/unit/test_messenger_parts.py; check: tests/unit/test_messenger_parts.py::test_a_port_that_is_no_number_is_refused_when_the_door_is_made}

- [ ] A step whose crash-watch messages his phone did not take still runs its rounds, then fails loudly naming each
      message not taken, so a down phone door is told, never silent and never a held round (R-PAPER-26, PAPER's half of
      money-watch-phone-down): desk/running.py:258-271 takes `watch.look`'s answer; once `Look.unsent` exists it must
      raise `Undelivered` naming them after the rounds. Root: `running.step` raises the look's `unsent` after its rounds,
      the one place a step ends.
      {id: paper-running-tells-unsent; files: desk/running.py, tests/unit/test_running.py; after: money-watch-phone-down; check: tests/unit/test_running.py::test_a_step_runs_its_rounds_then_names_each_message_his_phone_did_not_take}

- [ ] His hourly message's day figure has one home, the records basis, with no second sum beside it (pattern 8):
      pnl.py:123-124 `held, gain = _gain(...)` then `day = pennies(gain if own is None else own)`; `told` always passes
      `own` (`_records_basis`, :183), so `_gain`'s sum serves only tests that call `report` without it, and the two can
      disagree. Root: `_gain` returns what is held only, `report` takes the day figure from its caller, and the tests pass
      a records-basis figure.
      (coordinator cards, Wed 9 Dec 06:5x, O405/O406): its 16:10 run found one caller outside PAPER, `simcity_incidents._bases`, calling `pnl.report` with no day
      figure; money-incident-day-figure hands it one first, then `own` becomes required here and `_gain`'s second sum goes.
      {id: paper-pnl-one-day-figure; after: money-incident-day-figure; files: desk/pnl.py, tests/unit/test_pnl.py; check: tests/unit/test_pnl.py::test_the_hourly_day_figure_is_the_records_basis_alone_with_no_second_sum}
- [x] The records backup and its quarterly restore drill copy the morning lists of blockers beside the csv records, so a
      restore never loses what the day's verdict reads (`halt.stopped`, `halt.morning`; DQ-05, DQ-09): records_kept.py:33
      copies `source.glob("*.csv")` only, and the desk folder's `blocked` lists are never copied. Root: `_copy` also
      copies the `blocked` folder, each file hashed into SHA256SUMS, and `verify` checks them like any other.
      {id: paper-backup-blocked-lists; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_the_backup_copies_the_mornings_lists_of_blockers_beside_the_csv_records}
- [ ] **The paper account's check counts a short line** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; money-short-buyback's blind review, 8 Dec 23:3x):
      `clearance` counts long holdings only, so a line the book and the account both hold short (MSTR -1) reads as a
      difference and refuses every order on it, the buy-back that would flatten it included. Shares compare signed, both
      sides. Gate, written first: a line short one share in both the book and the account is no difference, and one short
      in the book alone still is. Model: opus (paper path).
      {id: paper-clearance-short-line; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_a_line_short_in_both_the_book_and_the_account_is_no_difference}
- [ ] **A buy that leaves a line flat rests no stop** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; money-short-buyback's blind review): `placing` sends every
      buy with its stop, so a buy-back from -1 to 0 rests a stop on no shares, which a later price could fire as a fresh
      short sale. A buy whose fill leaves the account holding none of the line goes alone, and `settle` leaves no stop on
      it. Gate, written first: a one-share buy of a line held at -1 sends no stop and leaves the line under none. Model: opus.
      {id: paper-buyback-no-stop; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_buy_that_leaves_a_line_flat_rests_no_stop}
- [ ] **The gateway's 1101 and 1102 are link news** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-MONEY-75, pattern 23): `paper.LINK` is {1100, 2110, 2157},
      so 1101 (connection restored, data lost) and 1102 (restored, data kept) reach `book._place`'s catch-all and pull the
      kill switch on a blip the desk can ride. Both join LINK, read as link news with their own words. Gate, written first:
      a 1101 and a 1102 mid-send are link news, never a kill. Model: sonnet.
      {id: paper-link-codes-1101; files: desk/paper.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_the_gateways_1101_and_1102_are_link_news_never_a_kill}
- [ ] **A conformance run's shares are its own fills** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; the root of paper-conformance-beside-zoo's three blocked
      reviews): the run reads its shares of a line as the account less the desk's and the zoo's, so a neighbour's buy or
      sale mid-run moves them, and a share it left behind bars every later run. It reads them from its own fills on its
      tape (`conformance_tape`), never from the account's remainder. Gate, written first: a zoo buy of the same line
      mid-run leaves the run's own shares, and the stop it sizes, unchanged. Model: opus (paper path).
      {id: paper-conformance-own-fills; files: desk/conformance.py, desk/conformance_tape.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_zoo_buy_mid_run_never_moves_the_runs_own_shares}

## Phase 4 — the ladder

Runs now as two lanes, GRID and RUNGS, by his ruling of 13 November. `lab/` may use numpy
and nothing else beyond the standard library and `desk/`. Its ceiling rises from 1,500 to
7,000 lines (`BUDGET.json`, his ruling) when he merges the pull request that carries it.

### The grid lane's book

- [x] **The ladder hashes its code once per change, never once per run** (O352 (3), his 7 Dec 19:3x "I need the tests
      to take seconds"; replaces rungs-ladder-tests-short, coordinator 803 21:2x): its RUNGS session measured (21:06, no
      PR) that shorter planted lines save 12% and break pinned answers, while every `ladder.run` re-reads and re-hashes the
      141 files `cell.code_version` reaches, and re-parses their imports (no graph handed), at 1.6 to 2 s a run: one test of
      about 12 runs took 258 s. `code_version` keeps each file's digest by its size and modified time, read again only
      when either moves, so an unchanged tree is checked in milliseconds and an edited file is still caught (the ladder's
      own guard on it is unchanged). Gate, written first: a second code_version of an unchanged tree reads no file's
      bytes, and one edited file changes the version. Then the 20 slowest unit tests are measured again. Model: opus.
      {id: grid-code-version-once; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_the_code_version_reads_an_unchanged_file_once}
- [x] **The chain's test goes through the real published door** (R-RUNGS-47, STATUS Requests to GRID, open since 27 Nov;
      card factory, Tue 8 Dec): `test_a_set_chains_into_its_variants_through_the_tapes` still swaps `published.proven`
      for a stand-in that proves a variant by its base rule, which the real door has done itself since #2302; a stand-in
      for a door that works hides the day it stops working (canon A3: fakes only at adapter boundaries). The stand-in
      goes and the test runs through the real door under the name below; nothing else changes. If the real door refuses
      a chain variant, that is the finding: end `Waits:` naming the request to RUNGS, never a new stand-in. Test only,
      no line of the lab. Gate: the renamed test passes with no `setattr` on `published`.
      {id: grid-chain-real-door; files: tests/unit/test_lab_chain.py; check: tests/unit/test_lab_chain.py::test_a_set_chains_into_its_variants_through_the_real_published_door}
- [ ] **The ladder's cell feeds a ratio row its ratio bars** (O296 row 31, after rungs-ratio-declared): `lab/cell.py`
      runs every rule on the line's own prices. A row declared on ratio bars decides on them (the line over its named
      index, or `lab.spec.ratio_bars` from the breadth counts) and trades at the line's own prices; the cell's key
      carries the input's data version. After EPON's run ends (a lab/cell.py change re-keys every cell); then the two
      rows only are judged again. Gate, written first: one share's bars against two different index lines give two
      different trade lists for Mansfield's row, and Zweig's row trades from the breadth counts, never the share's price
      {id: grid-ratio-rows; files: lab/cell.py, tests/unit/test_lab_cell.py; after: rungs-ratio-declared, rungs-epon-first; check: tests/unit/test_lab_cell.py::test_a_ratio_row_decides_on_its_ratio_and_trades_the_line}
- [x] **The transfer rung judges behind a rule's reproductions** (EPON gate, coordinator 586, 4 Dec 20:4x; R-RUNGS-62):
      `lab/transfer.py` asks `rung.judge` without the rule's reproductions (line 134), so a reproduced rule never passes
      the transfer rung; stress, regime and Monte Carlo already pass them (#3147, #3168). Gate, written first: a reproduced
      rule's transfer verdict is judged behind its reproductions, made once from the ladder's door
      {id: grid-transfer-reproductions; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_reproduced_rule_is_judged_behind_its_reproductions_on_transfer}

**Lane objective:** auto-tune, so a pass can never take the PC down; then the cell's key, the
first pass and the rest. (A cell names its line and venue, R-DATA-1: done in #73.) Order:
grid-tune and grid-key side by side; then grid-pass, grid-week, grid-declared, grid-weekend.

- [x] The unit of work, keyed by code and data version (`lab/cell.py`)
- [x] A batch service that survives a bad cell and a restart (`lab/batch.py`)
- [x] Results kept, keyed by code and data version; only what changed is re-run (`lab/batch.py`)
- [x] The fast grid engine, its parity with the desk's engine proven on the golden data
      (`lab/grid.py`: the same position after every bar, or a refusal, never a guess)
- [x] The unit of work on the grid, the desk's engine deciding what the grid refuses
- [x] A cell names its ticker's venue: a `Line` of the research list, its bars read from
      its venue's folder (R-DATA-1). Remains: a cell can still be made from a symbol alone,
      only for the rungs lane's files (R-GRID-2) {id: grid-venue; files: lab/cell.py, lab/batch.py,
      tests/unit/test_lab_cell.py, tests/unit/test_lab_batch.py}
- [x] Auto-tune, so a pass can never take the PC down: a hard memory ceiling held by
      Windows itself (a Job Object on the workers, about 60% of the 64 GB); workers sized
      to free cores, two of the eight threads left free while markets are open (UK 08:00 to
      21:00 on trading days) and one overnight and at weekends; batches sized from measured
      memory per cell, bars read per ticker, never the whole universe; backing off under
      about 25% free memory or above about 85% CPU and stepping back up with room; peak
      memory and CPU logged for each pass. Proven: a deliberately memory-hungry cell is
      killed by the ceiling, the PC stays responsive and the batch carries on
      {id: grid-tune; files: lab/tune.py, tests/unit/test_lab_tune.py, manifest.toml}
- [x] The cell's key carries the cost model's version and the rung's code, so a change to
      either re-runs what it touches (BT-04). Remains: nothing stamps a verdict with the new key yet (R-GRID-3) {id: grid-key; files: lab/cell.py,
      tests/unit/test_lab_cell.py; after: grid-venue}
- [x] The grid's first pass over the research universe: every strategy at every setting on
      every ticker, each cell kept by code and data version. Remains: a command the runner can start, a lock, a journal per worker (grid-week) {id: grid-pass; files:
      lab/sweep.py, lab/batch.py, lab/tune.py, tests/unit/test_lab_sweep.py,
      tests/unit/test_lab_batch.py, tests/unit/test_lab_tune.py, manifest.toml; after:
      grid-venue, grid-tune, grid-key}
- [ ] Runs seven days without stopping. Remains: the week's clone runs pre-#1210 code against the new-format store (2,810 cells fail each hour since 21 Nov 03:21 UTC: #1370, and stale `.faults` notes swept as phantom tickers, filter restored in #1612 and again in #2021 after #2007 dropped it), so the seven days restart unbroken once runner ops restart the job's clone on current main; seven days must pass after that, so no code change in the lane's claim can tick it before 6 Dec; then read `sweep.unbroken` and tick if 7 days. A pass that raises is now logged and the week carries on (#1562); each pass line names its commonest failure causes (`why`, #1563; the log line carries them, #1748); the 2,810 failures were one cause, `ValueError: Invalid isoformat string: ''` from the clone's pre-#1210 code reading the new-format store (current main reads the same cell clean, 29 Nov); the week's log shows no pass between 15 Nov 11:22 and 21 Nov 00:21 UTC and none after 21 Nov 22:25 (log and err files empty, so the 15 Nov stop's trigger is unproven and the job needs restarting from current main); old failed journals under kept/ heal when a pass reruns them (#2007) (card factory, Tue 8 Dec: claim cut to the sweep and its test, pattern 21. No code is left, only the seven days and the read of `sweep.unbroken`; its six files held the batch and the auto-tune behind a week.)
      {id: grid-week; files: lab/sweep.py, tests/unit/test_lab_sweep.py; waits: 2026-12-14; check: tests/unit/test_lab_sweep.py::test_unbroken_reads_seven_days_from_the_weeks_journal}
- [x] **The pass runs his 22 held lines, each cell a trial first** (O157, O158 b; card factory, Tue 8 Dec; pattern 3):
      grid-his-22 is ticked on `rulebook.held_cells` (his 22 lines by every daily rule, 616 cells), but nothing calls
      it: no pass has run one of those cells, so every line he holds still goes unjudged by the grid. The pass in
      `lab/sweep.py` takes those cells beside its declared ones, through the same batch and the same journals, each
      cell's name entered in the trial register before any runs (B6); one path, no second pass and no new command. After
      rungs-lab-room: the lab has 15 lines of room until it lands. Title it `feat`. Gate, written first: a pass over a
      planted store runs a held line's cell by a daily rule it does not declare, and its trial is in the register before
      the cell's journal line.
      {id: grid-held-pass; files: lab/sweep.py, tests/unit/test_lab_sweep.py; after: rungs-lab-room; check: tests/unit/test_lab_sweep.py::test_a_pass_runs_each_held_line_by_every_daily_rule_entered_as_a_trial_first}
- [x] The week's clone runs current main's code, not pre-#1210: a pass runs the code at its own home
      (`lab/sweep.py`, `Path(__file__).parents[1]`), so the week's clone kept pre-#1210 code and failed 2,810 cells
      an hour; a pass whose home is behind main's code is refused by name, never run (builders lead, 27 Nov)
      {id: grid-week-clone; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_the_week_clone_runs_mains_code}
- [x] Each strategy judged on its own declared universe; the everything-on-everything grid
      kept as a transfer study, never a verdict; sweeps on the declared universe (LAD-01,
      LAD-13) {id: grid-declared; files: lab/sweep.py, tests/unit/test_lab_sweep.py}
- [x] A full sweep within a weekend, its time measured (LAD-10). Remains: nothing; a cold transfer study took 17 min, the declared pass about 8 min, against 48 h {id: grid-weekend; files: *}

- [x] THE STORE'S CSV HALF UNUSED BY THE GRID (done #2007): the `.faults` filter in `lab/sweep.py` deleted; the batch
      and sweep tests set their prices through the history database, never `store.prepare` or `store.read`;
      gate: none of the three files names them
      (split from data-door-writer by runner ops 112; moved from DATA's book to GRID's by runner ops 122, 23 Nov:
      manifest.toml gives these files to the grid lane; #1969's one commit is the start, its tests green, refused only
      for its lane. The Monte Carlo module is the rungs lane's: `sweep.held` keeps its folder argument here)
      {id: grid-door-writer; files: lab/sweep.py, lab/transfer.py, tests/unit/test_lab_sweep.py,
      tests/unit/test_lab_batch.py, tests/unit/test_lab_transfer.py}
- [x] **ONE DOOR FOR PRICES, the transfer study's pound** (his 22 Nov ~10:00, "paramount": every price is read from market_history.db or market_live.db alone): `lab/transfer.py:170` passes
      `history_bars.pounds(home)` to `ladder.rates`, never the archive; wire: the grid-transfer job; gate: its test
      with the archive stubbed to fail
      Remains: nothing (#1683: `lab/transfer.py` takes the pound from `history_bars.pounds`) {id: grid-door-pound; files: lab/transfer.py, tests/unit/test_lab_transfer*.py; after: rungs-door-pound}

**TRAWL (his backtest ask, 29 Nov 18:3x; the map is `kestrel2_notes/backtest-gap-map.md`):** an always-on
search over every rule of the spec book, at his ranges, on every line and all eight timeframes. Its
winners are plateau centres, never peaks, and go into the ladder. Every setting it tries is a trial the
luck rung counts (canon B6). None of these boxes is handed out before Thursday's reset.

- [x] TRAWL, a cell names its timeframe (#2961; remains: reading intraday bars through `history_bars.reader` into `run` belongs to grid-trawl-pass): `Cell` carries its span, read through the one door, and its key
      differs per span, so a 1h result is never mistaken for a daily one (LAD-13, BT-04). Gate: two cells
      that differ only in span have two keys, and each reads its own span's bars
      {id: grid-trawl-cell-span; files: lab/cell.py, tests/unit/test_lab_cell.py; after: rungs-trawl-bars-span; waits: 2026-12-03; check: tests/unit/test_lab_cell.py::test_a_cells_key_names_its_span}
- [x] TRAWL, presets (#2921): `lab/presets.py` gives a row's settings for quick, standard, thorough and exhaustive,
      ported as an idea from the predecessor's PRESET_RANGE_TARGETS (6, 10 and 20 values per dimension,
      spread evenly and seeded, both ends always in; exhaustive gives every value), with his stop overlays
      (none, fixed, support trail, ATR ratchet) crossed in. A pass's budget is 100,000 settings, and one
      over budget is refused by name, never cut silently (LAD-13). Gate: standard gives 10 values per
      dimension, the same ones twice, ends included
      {id: grid-trawl-presets; files: lab/presets.py, tests/unit/test_lab_presets.py; after: rungs-trawl-range-form; waits: 2026-12-03; check: tests/unit/test_lab_presets.py::test_a_preset_spreads_its_values_evenly_ends_included}
- [x] TRAWL, combinations (#2946): `presets.combos` makes INDICATOR_COMBO's sets of 3 to 5 filters from the spec
      book's filter blocks, seeded, under the same 100,000 budget, each set a trial (LAD-13). Gate: the
      combos are distinct, 3 to 5 long, and never more than the budget
      {id: grid-trawl-combos; files: lab/presets.py, tests/unit/test_lab_presets.py; after: grid-trawl-presets, rungs-trawl-combo-spec; waits: 2026-12-03; check: tests/unit/test_lab_presets.py::test_combos_are_three_to_five_filters_under_the_budget}
- [x] TRAWL, the pass: `python -m lab.trawl <preset>` runs every row of the spec book at its preset's (#2981; remains: stop overlays have no run of their own, non-daily spans wait on the cell reading Timed bars)
      settings, on its declared lines and on every line the store holds, at every span the row may trade.
      It goes through the fast engine under the auto-tune, a cell to a worker, each kept by code and data
      version so only what changed is re-run. Every setting is entered with `trials.enter` BEFORE the run
      (LAD-12, BT-08, BT-04). Gate: a two-row, two-line fixture pass enters every setting as a trial before
      the first cell runs
      {id: grid-trawl-pass; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-cell-span, grid-trawl-presets, rungs-trawl-parity-sample; waits: 2026-12-03; check: tests/unit/test_lab_trawl.py::test_a_pass_enters_every_setting_as_a_trial_before_it_runs}
- [x] TRAWL, progress and ETA: (#3001; remains: runner ops restart the grid week job, outside the claim) each pass logs cells done, cells per second, and the hours left for each
      preset at that rate. This is the measured number A4 needs before any GPU card: a GPU path is carded
      only if exhaustive needs more than a weekend on the CPU (LAD-10). Gate: a fixture pass
      reports its rate and an ETA that shrinks as cells finish
      {id: grid-trawl-eta; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-pass; waits: 2026-12-03; check: tests/unit/test_lab_trawl.py::test_a_pass_reports_cells_per_second_and_its_eta}
- [x] TRAWL, the board, ticker by ticker: (#2994; remains: callers feeding a pass's journals into surfaces, folds and the engine re-run) `lab/trawl_board.py` reads a pass's cells. Each is judged after
      costs, in-sample and out-of-sample side by side, on its worst fold (read from `lab.folds`), with a deflated
      Sharpe from its family's trial count. A winner is the plateau's centre (read from `lab.plateau`), never a lone
      peak. A daily Sharpe over 2 is flagged red and is never a winner. A winner is re-run on the desk's
      engine and must match. The board writes `trawl-winners.json` for the ladder (BT-10, LAD-04, LAD-08,
      BT-08, B2). Gate: a planted lone peak is refused, its plateau's centre wins
      {id: grid-trawl-board; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py; after: grid-trawl-pass; waits: 2026-12-03; check: tests/unit/test_lab_trawl_board.py::test_a_lone_peak_is_never_a_winner_and_the_plateau_centre_is}
- [x] TRAWL, the board, generic: (#3013; remains: a caller must pass a walk, the engine re-run on the pooled surface and the whole family count) one setting per rule and span judged on all its lines pooled, one Sharpe
      for the rule over its universe (LAD-03), beside the ticker-specific winners, each kind labelled
      (STR-20). Gate: a setting that wins on one line only is ticker-specific, never generic
      {id: grid-trawl-generic; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py; after: grid-trawl-board; waits: 2026-12-03; check: tests/unit/test_lab_trawl_board.py::test_a_setting_winning_on_one_line_is_never_generic}
- [x] TRAWL, auto-tune to 95%: the workers' memory ceiling is 95% of the PC's memory, and every core works at
      below-normal priority, so the desk's rounds keep the processor. Load shrinks the workers, never stops
      them (his 29 Nov ruling "do not stop progression"; his ask "capped at 95%"). Gate: the ceiling reads
      95% and a fully busy PC still runs one worker
      {id: grid-trawl-tune95; files: lab/tune.py, tests/unit/test_lab_tune.py; waits: 2026-12-03; check: tests/unit/test_lab_tune.py::test_the_ceiling_is_95_percent_and_load_never_stops_the_pass}
- [x] His 22 held lines on the grid (O157, O158 b): the grid's specs take each of his 22 held lines by every daily
      rule with its sweeps, each entered in the trial register first (B6), so no line he holds goes unjudged
      {id: grid-his-22; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_declared_cells_include_each_held_line_by_each_daily_rule}

- [x] **The rule files are read once per process** (R-RUNGS-64, EPON's pre-flight; card factory 804): `rulebook.eponymous`
      globs `desk/eponymous_*.py` on every `rule()` call, about 650,000 globs and 110 s of EPON's pre-flight. Kept by
      folder, as `_SPEC_BOOKS` keeps the spec book. Gate, written first: a thousand `rule(name)` calls on a planted
      folder glob it once; a second folder is read on its own
      {id: grid-rulebook-once; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_thousand_rule_lookups_glob_the_eponymous_folder_once}
- [x] **The transfer study names its day, code and run** (Phase 5 candidates, canon B5; 804): `transfer.report`
      writes no date or run id, so a stale study is told again as today's. It adds `made`, `code`
      (`cell.code_version`) and `run`, as `hand_choice.write` does, the clock handed in by `main`. Gate, written first
      {id: grid-transfer-dated; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_the_study_names_its_day_code_and_run_so_a_stale_one_is_seen}
- [x] **A finished trawl pass reads back as each row's surface on each line** (Phase 6 more strategies, LAD-04; 804):
      `trawl_board.surfaces(kept, plan)` gives `{setting: Verdict}` per row and line from a pass's journals, a failed
      cell named. Gate, written first: a planted pass
      {id: grid-trawl-surfaces; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py; check: tests/unit/test_lab_trawl_board.py::test_a_finished_pass_reads_back_as_each_rows_surface_on_each_line}
- [x] **The trawl pass writes the board the ladder reads** (Phase 6 more strategies; 804): set TRAWL reads
      `trawl-winners.json` but nothing in lab/ calls `trawl_board.write`; `trawl.main` judges each surface
      (`trawl_board.judge`) and writes it. Gate, written first: a planted pass ends with the board in the data folder
      {id: grid-trawl-writes-board; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-surfaces; check: tests/unit/test_lab_trawl.py::test_a_finished_pass_writes_the_board_the_ladder_reads}

- [x] The chain turns every line of EPON's table into variants, not just the desk's 22, so one research line never stops
      EPON's whole chain (EPON, R-RUNGS-55, pattern 20; card factory 8 Dec): lab/chain.py:48 and :113 look lines up only
      in `desk.lines.LINES` (22) and :59, :125 index `lines[symbol, venue]`, while set EPON judges `history_bars.lines`
      from `universe.UNIVERSE` (3,541); the first research line raises KeyError and `main` says "EPON: not chained". Root:
      `cells` and `report` find each cell's line through the master the set judged from; a line in neither is that row's
      named `unjudged`, never a KeyError.
      {id: grid-chain-research-lines; files: lab/chain.py, tests/unit/test_lab_chain.py; check: tests/unit/test_lab_chain.py::test_a_line_outside_the_desks_own_lines_is_chained_never_stops_the_set}
- [x] A catalogue rule asked for twice is the same class, made once per text of the book, so each cell's `rulebook.rule`
      stops building about 23 new classes (speed-up, R-RUNGS-64): lab/rulebook.py:103 calls `_made(s)` (:90) for every
      catalogue-only row on every `rules()` call and `rule()` (:106) calls `rules()`; `rule('connors_double_7') is
      rule('connors_double_7')` is False, 1,000 calls 0.46 s, called per cell from cell.py:278, :290 and
      tape.py:58. Root: the made classes are kept in `_SPEC_BOOKS` beside the parsed specs under the same file and
      sha256 key.
      {id: grid-rulebook-one-class; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_catalogue_rule_asked_twice_is_one_class_read_once}
- [x] The trawl's board reads each line's journal once for all its rows, not once per row (speed-up, pattern 26):
      lab/trawl.py:222-261 says "a line's rows together: its bars read once" yet `judged` calls `trawl_board.surfaces` per
      row, each reading and parsing the line's whole journal (lab/trawl_board.py:105, batch.py:97-104), about 37 times
      a line. Root: `board` reads a line's journal rows once and lays every row's surface from them; a fault in one row
      stays that row's FAULT.
      {id: grid-board-journal-once; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py; check: tests/unit/test_lab_trawl.py::test_the_board_reads_each_lines_journal_once_whatever_its_rows}
- [ ] A transfer score that could not be judged keeps its reason in words in the study, never a bare NONE (pattern 10):
      lab/transfer.py:138-143 returns None both for a batch `Failed` (its `error` thrown away) and for any `ladder.FAILED`
      exception, so `_row` (:91-99) writes `answer None, refusal None` and `counts` (:153) shows only "NONE n". Root:
      `Score` returns a verdict or the reason in words, and `_row` writes it as the row's `refusal`, as for REFUSED.
      {id: grid-transfer-says-why; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_score_that_could_not_be_judged_keeps_its_reason_in_words}
- [x] The pass sizes its spare threads by the desk's one UK clock, not its own sum for summer time (canon B3, pattern 8):
      lab/tune.py:84-96 (`_last_sunday`, `spare`) works out BST by hand beside venues.py:265-275 `uk_time`, the one
      home. Root: `spare` reads `venues.uk_time(now)` and `_last_sunday` goes.
      {id: grid-tune-one-uk-clock; files: lab/tune.py, tests/unit/test_lab_tune.py; check: tests/unit/test_lab_tune.py::test_the_threads_left_free_read_the_desks_one_uk_clock}

- [x] The batch's resume holds only records the loaded code can reuse (speed-up and memory; STATUS GRID found, not fixed,
      results grow ~9 MB a day, R-GRID-1): `cell.key` stamps every key with `cell.LOADED`, so a record under other code
      never matches, yet `_resume` (batch.py:104-110) builds a dated record for every record ever written: the held
      journals hold 731,927 lines under 90 code versions for 154,565 cells (1.4 GB), all parsed by every ticker's run.
      Root: `_resume` builds a record only for rows whose code is `cell.LOADED`, still keeping each cell's last line; the
      journal itself is untouched (the sweep counts its lines).
      {id: grid-resume-loaded-only; files: lab/batch.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_the_resume_holds_only_records_the_loaded_code_can_reuse}
- [ ] **A same-day holding is one trade a day in the cell** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-RUNGS-72, for holding-same-day): `cell._trades`
      sends only `Holding.OVERNIGHT` to `_nights`, so a rule flat at every close but not overnight is priced as one long
      trade across days. Every holding but `Holding.NEXT_OPEN` goes to `_nights`: one trade for each day the rule wants in.
      Gate, written first: a same-day rule wanting in three days in a row is three trades, never one. Model: sonnet.
      {id: grid-same-day-nights; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_a_same_day_rule_in_three_days_running_is_three_trades}
- [ ] **One daily door to the rule book** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-RUNGS-71, for rungs-trawl-rows-vwap-session): each daily job (the
      grid's week, the trawl, the variants set, `held_cells`) picks the book's daily rows its own way, so a session-VWAP
      row could reach a daily job. One function in `lab/rulebook.py` hands every daily job the rows whose rule declares a
      daily bar, and each job reads through it. Gate, written first: a row declaring 5-minute bars never reaches a daily
      job through the door. Model: sonnet.
      {id: grid-one-daily-door; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_five_minute_row_never_reaches_a_daily_job}
- [ ] **A cell's key takes in the rates it was priced with** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-RUNGS-25, R-RUNGS-4, R-GRID-3; canon B5): `cell.Key`
      holds the cell, the code and the bars, never the pound rates, so a mended rate table reuses kept verdicts priced at
      the old rates. The key holds a hash of the rates the cell read. Gate, written first: two runs of one cell under
      different rate tables have different keys, and under the same table the same. Model: sonnet.
      {id: grid-key-holds-rates; after: grid-same-day-nights; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_a_cells_key_changes_with_the_rates_it_was_priced_with}
- [ ] **The sweep forgets the store's old faults file** (coordinator cards, Wed 9 Dec 07:xx, O406; DATA's request 61, canon A4 no dead code):
      `sweep.held` skips `.faults` stems the store no longer writes, and its test plants `ZZZ.faults.csv`. Both go.
      Gate, written first: every bars file in the folder is a held line. Model: haiku.
      {id: grid-sweep-no-faults-file; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_every_bars_file_in_the_folder_is_a_held_line}

### The rungs lane's book

- [x] **An EPON cell's memory grows with one line, never with its variants** (O360, coordinator 819 Tue 8 Dec 05:1x;
      rank 1; pattern 26): at 04:29 one EPON ladder worker (pid 31764 under job 46452) held 16.9 GB, the PC fell to
      4% free, lanes starved, and the desk's 08:00 open was at risk; it fell to 8.0 GB by itself (a peak, not a leak).
      Find, from the worker's cell and the code, what builds the frame (A2), then stream it. Never a memory cap. If the
      frame is built outside these files, end `Waits:` naming the file, never widen the claim (pattern 21). Model:
      opus. Gate, written first: a planted cell of a long line with many variants peaks under a named ceiling that
      does not rise with the variant count (tracemalloc, no wall clock)
      (coordinator 821, Tue 8 Dec 06:2x: #3647 wrote the old gate, green, and found the frame outside the claim: `lab/folds.py` `pool` builds `marked` for EVERY line of the rule at once, a Decimal per day each (clenow_momentum 1,079 lines, connors_rsi2 1,921: about 13 million day entries). Re-claimed there. Stream it: fold year by year, one line's marks at a time (or a running sum per year), the verdict unchanged. Gate, written first: a planted rule of many long lines pools under a named ceiling that does not rise with the line count (tracemalloc, no wall clock), and its Pooled equals the current one on the same fixture. Model: opus.)
      {id: rungs-epon-cell-memory; files: lab/folds.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_rules_pool_peaks_the_same_whatever_its_line_count}
- [x] **The lab makes room: the two modules no verdict reads go** (card factory, Tue 8 Dec; rank 1, EPON; canon A1.3,
      A4): the lab stands at 19,985 lines of its 20,000 ceiling, so Faber's figure (#3574, 55 lines, EPON's last piece)
      and the ratio rows (#3500, 41 lines) go red at the train, and every RUNGS box that adds a block is blocked before
      it starts. `lab/regime.py` (186 lines) has had no caller since #3458, and `lab/weather_intraday.py` (218 lines)
      says of itself that no layer feeds any verdict; no module of the desk or the lab imports either. Both go with
      their own test files and their two lines of the lane's manifest file (a lane removes its own module's line outside
      any claim, the lanes guard); the two lines of the weather's test that read `regime._named` go with them. Git is
      the archive. Nothing is rewritten and no number moves. Title it `refactor`. Gate, written first: every module of
      the lab whose name holds regime or weather is imported by another module of the lab; red today naming both.
      {id: rungs-lab-room; files: lab/regime.py, lab/weather_intraday.py, tests/unit/test_lab_regime.py, tests/unit/test_lab_weather_intraday.py, tests/unit/test_lab_weather.py; check: tests/unit/test_lab_weather.py::test_every_regime_and_weather_module_is_read_by_the_ladder}
- [x] **A declared soft rung's WEAK counts in the row's one answer** (card factory, Tue 8 Dec; the mechanism under
      rungs-regime-graded, closed unlanded twice, #3477 and #3563; its Fable blind review, read against main):
      `_declared` in `lab/ladder_parts.py` adds each declared rung AFTER the row's one answer is fixed, and takes
      `every` from `verdict.gates(added)`, which drops a graded rung's WEAK. So the scorecard (`SCORED`, MAX_WEAK,
      #3518) counts a regimes DOUBT or THIN only in a hand-built dict, never on a real row: hard gates PASS, market
      THIN, regime DOUBT, regimes DOUBT reads PASS and goes forward, though `verdict.answered` over the same rungs says
      FAIL (three WEAK). Fix where the answer is produced: `_declared` re-reads the row's answer through
      `verdict.answered` with the declared rungs present, and `every` comes from that answer; no second rule. A golden
      row that moves names its reason in the pull request for the lane's DECISIONS; if one moves, end `Waits:` naming
      the golden test's file, never widen the claim. Model: opus; Fable blind review. Gate, written first: a row driven
      through `verdict.judge` then `_declared` with three WEAK marks, the third a declared rung's, does not go forward,
      and with two it does.
      {id: rungs-declared-one-answer; files: lab/ladder_parts.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_ladder_parts.py::test_a_declared_soft_rungs_weak_counts_in_the_rows_one_answer}
- [x] **The A-GATE's target is compared exactly** (STATUS Found, not fixed, 5 Dec, #3246's review; card factory, Tue 8
      Dec): `measure` in `lab/feasibility.py` divides the summed pounds a day by CAPITAL into a 28-digit percent and
      then compares it with TARGET, itself a division, so a sum exactly at the hundred pounds a day can read short by
      the last digit ("0.0427% a day, 0.0427% asked"). Compare the pounds with the pounds (the sum against POUNDS_A_DAY,
      both on the desk's one CAPITAL), and divide only for the figure shown; no tolerance, no rounding before the
      comparison. Net lines nought or fewer. Gate, written first: records summing to exactly the target are not short,
      and one penny under is, at a capital whose division does not end.
      {id: rungs-agate-exact; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; check: tests/unit/test_lab_feasibility.py::test_a_sum_exactly_at_the_target_is_never_short_by_a_last_digit}
- [x] **Clenow's rising score is worked out in a constant time a bar** (T0, coordinator 725 Sat 5 Dec 18:4x, from
      rungs-variants-per-row's BLOCKED run, #3382; pattern 26 twin): `lab/blocks_parts.LogSlope.score` sums sxx, sxy and
      syy over its whole window in exact decimals on every bar, and three catalogue rows try 135 to 165 settings each,
      so the engine parity test ran 55 to 84 s on GitHub and its 80 s bound reddens PRs that never touched it. The
      score holds the desk's rolling score (money-clenow-rolling-score; re-carded by coordinator 729: a lab-only running
      sum cannot match the desk's digits, run c7d76c66), so a bar costs the same whatever n is and every score is the
      desk's own number (B2: the parity test unchanged, no bound
      looser, A3). Model: sonnet. Gate, written first: a long window's scores over a thousand fixture bars equal the
      desk's to the digit, and adding a bar does no work that grows with n (a counted-operations test, no wall clock)
      {id: rungs-score-quick; files: lab/blocks_parts.py, tests/unit/test_lab_blocks.py; after: money-clenow-rolling-score; check: tests/unit/test_lab_blocks.py::test_a_rising_score_bar_costs_the_same_whatever_its_window}
- [x] **The engine parity test is held row by row** (T0, chat 505 Sat 5 Dec 16:3x; pattern 26 twin, the job that
      grows with its input): `test_every_variant_matches_the_desk_engine_before_it_is_judged` holds every catalogue
      row's variants in ONE test under a fixed 80 s, and the catalogue grew about 7 rows in 24 h (#3261, #3272, #3351,
      #3356, #3364), so it ran 80.1, 81.2 and 83.5 s on #3358, #3359 and #3377 (34-70 s before) and reddens PRs that
      never touched it, #3377 (money-simcity-gap-stops, Monday) among them. The test is parametrized by catalogue row,
      each row's held variants under its own share of the 80 s (80 s over today's held rows: no bound looser, A3),
      every variant still held (coverage unchanged, B2), and a guard that the parametrized rows equal the catalogue's
      rows with ranges (zweig_breadth_thrust excepted, as today), so a new row is held the day it lands. Model: sonnet.
      Gate, written first: a planted catalogue row missing from the parametrized list fails, and the per-row bounds sum
      to at most 80 s (coordinator 739, 6 Dec 04:1x: no longer after rungs-score-quick: #3404 itself reds on this test at 91.9 s, so the order deadlocked; this box touches only the test file, O308)
      {id: rungs-variants-per-row; files: tests/unit/test_lab_variants.py; check: tests/unit/test_lab_variants.py::test_every_catalogue_row_with_ranges_is_held_by_its_own_case}
- [x] **HAND SIGNALS try EPON's survivors** (O298 T0, his Sat 5 Dec 13:0x via chat 505: trade Mon 08:00; B6): the
      weekly hand choice tries only the four hand rules, so on 4 Dec it chose a rule for two lines (VUAG, IITU) of 30.
      `lab/hand_choice.py` takes as candidates the four hand rules AND every rule EPON's verdict rows send forward
      (`feasibility.passed_rules`, one home), each counted a trial on each line it is tried on (`luck.correct`), so a
      survivor is chosen only by its in-sample walk and judged on folds it never saw; the hand signals say a chosen
      survivor's events as they say the four. Machinery, unjudged: not advice; it trades nothing. With no verdict rows
      the candidates are the four, as today. Gate, written first: a fixture verdict row that goes forward makes its
      rule a candidate on every line, the trial count rises by one, and a line where it wins in-sample names it
      {id: rungs-hand-epon; files: lab/hand_choice.py, tests/unit/test_lab_hand_choice.py, lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_choice.py::test_an_epon_survivor_is_a_candidate_and_counted_a_trial}
- [x] **A rule row says which bars it reads** (O296 row 31, chat 505 Sat 5 Dec 12:5x; pattern 14 twin: a rule's name
      and its input disagree): Mansfield's relative strength (stock over index) and Zweig's breadth thrust (advances
      over advances plus declines) are written for ratio bars, but nothing in a row says so, so the ladder's cell
      runs them on the line's own prices and `lab.spec.ratio_bars` has no caller: their EPON verdicts are void. A
      row declares the bars it decides on (the line's own; its ratio to a named index line; the market's breadth),
      parsed by `Spec.parse`, which refuses a row reading ratio bars with no index named; the two rows declare theirs.
      Gate, written first: the two rows parse with their declared input, every other row reads its own prices, and a
      ratio row naming no index is refused
      {id: rungs-ratio-declared; files: lab/spec.py, tests/unit/test_lab_spec.py, lab/catalogue.toml; check: tests/unit/test_lab_spec.py::test_a_row_declares_the_bars_it_decides_on}
- [x] **The stop study reads the desk's one ATR** (coordinator 605, 4 Dec 23:4x; one home per number, A4, pattern 8):
      lab/stop_rules.py keeps its own `atr`, a second home for the desk's ATR once money-atr-home lands in the desk's orders.
      The study calls `orders.atr` (it imports desk.orders already) and its own copy goes; its verdicts unchanged.
      Its one caller, lab/hand_signals.py (stop_rules.atr, lines 199 and 210), moves with it (O261 (3); run 01:44 BLOCKED on it).
      Gate, written first: the study has no `atr` of its own and its ATR on planted bars equals the desk's
      {id: rungs-stop-rules-desk-atr; files: lab/stop_rules.py, tests/unit/test_lab_stop_rules.py, lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: money-atr-home; check: tests/unit/test_lab_stop_rules.py::test_the_stop_study_reads_the_desks_one_atr}
- [x] **The rung tests' costs follow the desk's rates** (EPON gate, coordinator 586, 4 Dec 20:4x; one home per number, A4):
      four tests in `tests/unit/test_lab_rung.py` pin cost totals worked out at 0.05% spread and slippage, so
      money-cost-not-below-measured's measured 0.11% turns them red. Gate, written first: each expected cost is worked
      out from the desk's own rates (imported from the orders' parts module, never copied), passing at today's and at doubled rates; no figure loosened
      {id: rungs-rung-costs-from-rates; files: tests/unit/test_lab_rung.py; check: tests/unit/test_lab_rung.py::test_a_rungs_costs_follow_the_desks_rates_when_they_change}
- [x] **The known-answer paid edge holds at any cost rates** (EPON gate, coordinator 682, 5 Dec 06:5x; split from
      rungs-tests-follow-rates after three runs, the last BLOCKED under A8: widening the one-bar gain to clear twice the
      dearer costs pushed the paid edge's yearly Sharpe over the flag of 2, 2.09 to 2.62 on all four lines). The paid
      edge trades every bar, so each trade pays a whole round trip for one bar's gain; a held trade over several bars pays
      one round trip for several bars' gain, so its cost ratio grows with the hold while its Sharpe, set by gain over
      noise, does not. Gate, written first: the paid edge and the cost-churner, judged by the real ladder at today's and
      at doubled rates (read from the orders' parts module, never copied), keep their known answers, the paid edge over
      twice its costs with a yearly Sharpe under 2; the churner's answer checked as refused, not by figures printed at
      today's rates; the noise kit follows the same design; no figure loosened, the reason in DECISIONS
      {id: rungs-paid-edge-any-cost; files: tests/unit/test_lab_rung_known_answer.py, tests/unit/test_lab_rung_known_answer_noise.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung_known_answer.py::test_the_known_answers_hold_at_doubled_cost_rates}
- [x] **Every other lab test's figures follow the desk's cost rates** (EPON gate, coordinator 647, 5 Dec 04:0x; one home per number, A4; root of money-cost-not-below-measured's third claim widening; the known answers split out to rungs-paid-edge-any-cost by coordinator 682): #3263 raised spread and slippage to the measured 0.11% and tests in six RUNGS files went red, each pinning a figure worked out at 0.05% (the ladder's planted edge, the market's borderline pair, golden answers, stress pounds, holding and spec figures). Gate, written first: each planted edge and expected figure is worked out from the desk's own rates (imported from the orders' parts module, never copied) and passes at today's and at doubled rates; the golden answers re-pinned at the new rates with their reason in DECISIONS (desk approves, his 22 Nov); no figure loosened, no edge widened beyond what the rates require
      {id: rungs-tests-follow-rates; files: tests/unit/test_lab_holding.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_spec.py, tests/unit/test_lab_market.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_stress.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_the_planted_edges_hold_at_doubled_cost_rates}

**Lane objective:** in-sample and out-of-sample folds: a strategy's history cut into folds,
each judged after costs, the two shown side by side, and the verdict given on the worst
fold; every fold is a trial the luck rung counts (canon B6, AG-01).

- [x] **ONE DOOR FOR PRICES, the ladder's pound** (his 22 Nov ~10:00, "paramount": every price is read from market_history.db or market_live.db alone): `ladder.rates` loses its `archive.fetch` default and the
      `ladder/pound.jsonl` table (`rung.kept_closes`), so every caller passes `history_bars.pounds`; montecarlo's
      pound and bars come from the database; wire: the ladder sets and montecarlo; gate: `ladder.rates()` with no
      source fails loudly
      {id: rungs-door-pound; files: lab/ladder.py, lab/rung.py, lab/montecarlo.py, tests/unit/test_lab_ladder*.py, tests/unit/test_lab_rung*.py, tests/unit/test_lab_montecarlo*.py}
- [x] The first rung proven: it catches a planted edge and rejects a planted non-edge, after
      the broker's costs and the desk's own stop (`lab/rung.py`)
- [x] Luck correction counting every trial: a verdict's chance multiplied by the number of
      trials it was picked from, one combined 5% test across the set, the count kept on
      every corrected verdict (`lab/luck.py`)
- [x] In-sample and out-of-sample folds, side by side after costs, the worst fold reported
      and judged on
      {id: rungs-folds; files: lab/folds.py, tests/unit/test_lab_folds.py, manifest.toml}
- [x] The count kept from batch to batch: one register of every trial ever tried on a
      question, a dropped candidate included, so no later batch can start the count again
      {id: rungs-trials; files: lab/trials.py, tests/unit/test_lab_trials.py, manifest.toml}
- [x] The luck test fixed before any result: a deflated Sharpe with bands of 0.90 and 0.50,
      one combined 5% test across the set, a daily Sharpe above 2 flagged, and one verdict
      rule over the named rungs (LAD-03, LAD-08, LAD-09)
      {id: rungs-deflated; files: lab/deflated.py, tests/unit/test_lab_deflated.py, manifest.toml}
- [x] Plateaus over peaks: the centre of a plateau promoted, never a lone peak. Remains: nothing
      calls it; the rules carry no settings yet
      {id: rungs-plateau; files: lab/plateau.py, tests/unit/test_lab_plateau.py, manifest.toml}
- [x] Periods and regimes: replays across periods and regimes; a strategy never failed for
      working in only one; out-of-regime trades tagged on paper (LAD-05, REG-03, STR-20).
      Remains: the weather (REG-01) and handing home regimes to the desk (before paper). Built: `weather.edges` per fold (#866) and `weather.against_trend` (#875), wired into no verdict; `weather.contest` and `weather.write` (#907: calm/shallow/broad layers, worst fold beside trend's, 3 trials, an unscorable layer "cannot score") are built; remains (R-RUNNER-205): run the contest as a plain-code job on the real store, run volatility, drawdown and breadth through them on the real store with trial count and worst fold, wire the winners into the regime rung, then macro series from the data-collector
      {id: rungs-regimes; files: lab/regime.py, tests/unit/test_lab_regime.py, manifest.toml; after: rungs-folds}
- [x] Failing fairly: too few effective trades is "not enough evidence", never a fail; a
      check that the code is the published rule; no trades at all is a fault in the test
      (LAD-06, STR-12). Remains: plateau and regime rungs read only pass or not
      {id: rungs-fair; files: *; after: rungs-folds, rungs-trials, rungs-deflated, rungs-plateau, rungs-regimes}
- [x] Its costs whole: spread, slippage and the sale's own fees, from the desk's one cost
      model; and a rate of exchange for each day. Remains: real daily rates (R-RUNGS-3)
- [x] The edge judged against the market risk it took (its beta, or a leverage-matched
      benchmark), and the book's concentration measured as its number of independent bets,
      with the A-GATE profit split by correlated cluster (BIC-01, BIC-02). Built: BIC-01,
      `lab/market.py` (#131); BIC-02, `lab/bets.py` (#136). Remains: wiring (the caller with
      the book's pounds and profit; the market rung named among those the verdict rule reads;
      real daily rates R-RUNGS-3; the operator's ruling on concentration in the A-GATE)
      {id: rungs-beta; files: lab/beta.py, tests/unit/test_lab_beta.py, manifest.toml}
- [x] Connors' Double 7's as a catalogue row (R-RUNGS-10; re-carded from MONEY's money-connors7 by coordinator 541,
      4 Dec: a row, never a desk file, as R-RUNGS-51 retires the desk twins and desk/ is at its file cap). The book's
      rule, long only: buy at the close that is the lowest close of the last 7 days while the close is over its
      200-day average; sell at the close that is the highest close of the last 7. Two blocks, closes only (the range
      blocks read highs and lows): an entry "close_lowest_of" {n} and an exit "close_highest_of" {n}, each with its
      fast-engine twin in FIRES; the row's filter is close_above_average {n = 200}, its ranges n in [5, 7, 10] (the
      secondary sources' 5 to 10), its cases and pin as every row's. lab/published_epon.py lists it (twenty-one rules)
      with its known answer: 100..299 then 290, 295, 300, 301 buys on 200 and sells on 202; and its TESTED line says
      no test searched yet (the book is not on hand). Commit 35158bb6 holds the worked rule and known answer to reuse.
      Gate, written first: the named check below, red on main (no such row).
      {id: rungs-double-7; files: lab/blocks.py, lab/blocks_parts.py, lab/fast_parts.py, lab/catalogue.toml, lab/published_epon.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_fast.py, tests/unit/test_lab_catalogue.py, tests/unit/test_lab_published_epon.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_published_epon.py::test_double_sevens_row_buys_a_seven_day_closing_low_and_sells_a_seven_day_high}
- [x] **A trade clears cash, not nothing** (R-MONEY-65; chat 501, his 14:0x): the third rung asks a rule's mean gain
      after costs to clear nothing (lab/rung_ci.py), so a rule that earns less than the bills earn for its days held
      passes. Built and proven in the third rung (`rung_ci.bills`, `cleared`, #3200); remains: the ladder hands it the bills line and judges rung 3 with `cleared` (R-RUNGS-67, needs R-RUNGS-68, DATA)
      Gate, written first: a rule whose trades each earn less than the bills rate (DATA's US bills line from 1901, read only)
      over their days held is never PASS
      {id: rungs-cash-hurdle; files: lab/rung_ci.py, tests/unit/test_lab_rung_ci.py; after: rungs-reproduce; check: tests/unit/test_lab_rung_ci.py::test_a_trade_must_clear_the_bills_rate_for_its_days_held}
- [x] **The ladder judges on total return** (chat 501, his 14:0x): `desk.bars.total_return` (data-dividends) is read by
      no lab module, so verdicts and the market beside them are price-only. Gate, written first: the lab's daily reader
      serves a line's total-return bars, a dividend day's close carrying the payout
      {id: rungs-total-return; files: lab/history_bars.py, tests/unit/test_lab_history_bars.py; check: tests/unit/test_lab_history_bars.py::test_the_daily_reader_serves_total_return_bars}
- [x] Reproduces a published strategy's own published result. Built: `lab/reproduce.py`
      (#120). Built: the first rung waits for a figure on file (#139); the Double 7's
      figure written down (#141); dry run on real SPY 2011-19 ran all five rules (#143).
      A replication may stand in for an author's figure, labelled second hand; best free figures
      written down, none on file (#169, #186). BLOCKED (do not hand out): waits on SPY and
      sessions from 1993 (R-RUNGS-5, 9), the Double 7's rule (R-RUNGS-10), RSI-2 buying under 10
      (R-RUNGS-14), the index from 1983 (R-RUNGS-13), all five still open (#195). Remains also: `folds`/`regime`/`stress` passing reproductions on
      O240 (coordinator 555, 4 Dec): the 12:42 session ended BLOCKED on tests/unit/test_lab_ladder_epon.py (it fails once
      the figure is on file), now claimed; Double 7 on SPY 1993-2007 made 140 trades vs the book's 153 with every return
      figure inside its margin: RUNGS decides by rule in DECISIONS (with its Check:) whether that reproduces, never by
      loosening a margin
      Claim widened (coordinator 571, 4 Dec): the 15:07 run ended BLOCKED on lab/ladder_parts.py, lab/stress.py and
      lab/regime.py, the folds/regime/stress remainder above; all three claimed with their tests (EPON gate, O255)
      Double 7's figure on file and reproduced on the real store (153 trades of 153, #3116) once its average is warmed by the index; the ladder warms it and stress (#3186), regime and Monte Carlo pass reproductions (#3147, #3168); a basket's stress rung judges behind them too (R-RUNGS-63, #3211); still open: `lab/transfer.py` (GRID, R-RUNGS-65)
      Claim widened again (coordinator 586, 4 Dec 20:4x): the 18:39 run named lab/transfer.py:134 as the last judge asked without the reproductions (montecarlo done, #3168); GRID owns it: grid-transfer-reproductions, this box after it
      Claim widened (coordinator 580, 4 Dec): the 18:2x and 19:0x runs both ended BLOCKED on lab/verdict.py, where the
      reproduce hard gate lives (`verdict.HARD_FAILS`); no open box claims it (540 of 800 lines); claimed with its test
      {id: rungs-reproduce; files: lab/reproduce.py, lab/rung.py, lab/ladder_parts.py, lab/stress.py, lab/regime.py, lab/verdict.py,
      tests/unit/test_lab_verdict.py, tests/unit/test_lab_reproduce.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_ladder_epon.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_regime.py;
      after: rungs-double-7, grid-transfer-reproductions; check: tests/unit/test_lab_reproduce.py::test_every_published_rule_reproduces_its_authors_figure}
- [x] Stress scenarios: the 2020 crash, flash crashes, a leveraged product's gap (2008 lies
      before the history) (TST-06). Built: `lab/stress.py` (#140). Remains: nothing calls it;
      judged by the loss limit when MONEY sets it (R-RUNGS-11); first run on real bars
      {id: rungs-stress; files: lab/stress.py, tests/unit/test_lab_stress.py, manifest.toml}
- [x] **The eleven rungs made trustworthy before any verdict counts**, the old desk's
      biggest failure (its rung audit of 20 October is the quarry): sample size by effective
      trades; costs charged; a confidence interval; excess over the benchmark after the
      market risk taken, judged by its size and not merely measured; at least two regime
      windows; benchmark-relative excess judged by a confidence interval, not a sign; the
      deflated Sharpe with the number of trials and their spread taken from one clustered
      set; combinatorial purged cross-validation (or the probability of overfitting across
      the whole roster); a placebo on blocks of days; walk-forward folds; a block bootstrap
      that duplicates no other rung. Each rung proven alone: a planted edge passes it,
      five hundred cells of pure noise pass it at about its stated rate and no more, a power
      curve at three effect sizes, a broken copy of the rung caught, and each defect the old
      audit found kept as a case that must fail (LAD-09, LAD-03, LAD-08). Built: all eleven
      modules, each proven alone (#343-#365, #412). Remains: the Sharpe a trade has one home (#746); the ladder judges by three of them
      (costs #438, ci #440, cpcv #445 declare a RUNG; "rungs built" counts 4 of 12 (the map names twelve, each row marked built or `no RUNG`, #1625); regimes #1165 now declares one too; rungs 7, 10, 11, 12 still undeclared or gate-less); wiring the rest, the clustered
      trials (#379 built) into the verdict, the gap-through loss (R-RUNNER-187 declined, #409). Also remains (R-RUNNER-191): market.fit, rung_dsr.chance vs deflated._deflated, rung_regimes/rung_bootstrap bands (rung_ci keeps its own, open at both ends, #815; rung_benchmark reads rung.mean_and_error, #827; one home for a mean and its interval, rung.interval, #838; rung_dsr's wrapper of the paper's formula gone, #848); Fold/Walked out of rung_folds.py (R-RUNNER-191 part b, blocked on R-RUNGS-29; part a, the golden ladder verdict test, #919); ease-switch-on done (R-RUNGS-30 #942; EASED = True, golden verdicts re-pinned, #993); the ladder pool yields memory (#1082); EASED tests pinned per test, registry strict again (#1124); the key carries the capital (#1201); rung 5 regimes declares its RUNG (#1165); `Candidate` refuses any unrun rung (#1256); the scorecard rule is named constants in lab/verdict.py, not yet wired into judge() (#1411); the results file is compacted by `Kept.compact()` in `door` (#1420); rung 4's judge `banded` lives in lab/market.py, lab/rung_beta.py is an empty docstring awaiting deletion by the coordinator, the map counts rungs built at 5 (#1425). Built since: a cell's key carries its own rule's code, so an edit re-judges only that rule (#912); the retail rung stands in a basket row behind EASED (#927, map row 12; remains: `ladder_sets.baskets()` passing `against=` to `basket.row`, R-RUNGS-30)
      {id: rungs-trustworthy; files: *; after: rungs-beta}
- [ ] **LADDER READY, the cards (his ruling, 15 November: "done properly and to elite desk
      specifications", then the ladder runs 24x7).** Ranked; each card one test and one change:
  - [x] L1 TAPE-CACHE: a rule on a line simulated once into a kept tape (trades, daily
        returns), keyed by the rule, the engine, the bars and the rates; each rung's result
        keyed by the tape and that rung's own code. Changing a rung re-simulates nothing.
        Built: one tape per (rule, line) cut by date (#337, #378), compressed (#555), rates priced after it (#398)
        {id: rungs-tape-cache; files: lab/tape.py, tests/unit/test_lab_tape.py}
  - [x] L2 THE RUNG MAP: each of the eleven rungs above named to its module and test, built
        or not, in `lab/ladder_map.py` (from `lab/ladder.py`'s docstring, R-RUNNER-571); the later cards follow it
        {id: rungs-rung-map; files: lab/ladder.py, tests/unit/test_lab_ladder_map.py; after: rungs-tape-cache}
  - [x] L3-L13 ONE CARD PER RUNG, built or proven to one standard, one module each so they
        run in parallel: a planted edge passes; five hundred noise cells pass at about the
        stated rate; a power curve at three effect sizes; a broken copy caught; each defect
        of the old desk's rung audit kept as a case that must fail
        Decision e: no dead rungs; dsr merges into deflated, placebo into shuffle, bootstrap into ci, sample into rung
        1's trade minimum, benchmark into market; wire: each on verdict.judge's path; gate: a ladder test fails when
        any lab/rung_*.py is off that path (rungs_built equals the map)
        Gate done (#1676): the registry test pins the rung modules off the path, now seven after empty rung_beta.py was folded away (#1740) (benchmark, bootstrap, dsr, placebo, retail, sample, stops); it may only fall. Step 2 (#1901): the stop-rule study renamed `lab/stop_rules.py`, off-path five; step 3 (#1934): benchmark merged into market (`rung_benchmark.py` deleted), off-path now four (dsr, placebo, retail, sample).
        Step 4 (#1961): the unwired placebo rung deleted (shuffle is the one home of the timing question), off-path three (dsr, retail, sample); #1974: the rung map in lab/ladder.py names the files each remaining merge needs. Remains: dsr merged into deflated (lab/deflated.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_trials_clustered.py, claimed by runner ops 127, 23 Nov: K1 refused the box 07:33-08:05 for naming them unclaimed); then sample into rung 1 and retail into the basket or the verdict, runner ops widening this claim to each target as the one before lands; then pin 'waiting is empty'. Step 1 built (#1844): rung_bootstrap folded into rung_ci (off-path modules 7 to 6, FOLDED pin until it is wired); next: dsr (into deflated), sample (into rung 1), retail, each needing its target in the claim; merges need R-RUNGS-29; then pin 'waiting is empty' and take `rung_ci.bootstrap(` off FOLDED once wired. Registry test reads the real rungs from `rung.found()` (#1768)
        Step 5 (#2010): rung_dsr merged into deflated (its refusal now in `deflated.best_by_luck`), off-path two (retail, sample). Remains: sample into rung 1 (claim lab/rung.py, tests/unit/test_lab_calibration.py), retail into the basket (lab/basket.py, tests/unit/test_lab_basket.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py), then pin 'waiting is empty' and wire rung_ci.bootstrap; runner ops widen the claim (R-RUNGS-41, #2020).
        Ruled by the desk (23 Nov, his 22 Nov 'nothing parks on him but hard lines'; DECISIONS): the claim widens to the next merge's target, sample into rung 1 (lab/rung.py, tests/unit/test_lab_calibration.py); retail's targets follow when it lands
        Steps 6-7 (#2140, #2151): rung_sample merged into rung 1 (`rung.noise_band`, its proofs in test_lab_calibration.py), rung_retail folded into lab/basket.py; off-path modules none, pinned empty. #2161, #2173 (R-RUNNER-503): the block bootstrap is on `Rung.judge`'s path (`rung_ci._drawn`; a bootstrap FAIL on an interval PASS is DOUBT). #2183: the registry gate reads waiting is empty on both sides (OFF_PATH empty, the map names nothing unwired; the vacuous FOLDED pin deleted). Remains: none.
        {id: rungs-each-rung; files: lab/ladder.py, tests/unit/test_lab_ladder.py, lab/rung_*.py, tests/unit/test_lab_rung_*.py, lab/stop_rules.py, tests/unit/test_lab_stop_rules.py, lab/deflated.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_trials_clustered.py, lab/rung.py, tests/unit/test_lab_calibration.py, lab/basket.py, tests/unit/test_lab_basket.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py, lab/ladder_parts.py, tests/unit/test_lab_ladder_parts*.py, lab/calibration.py; after: rungs-rung-map; check: tests/unit/test_lab_rung_registry.py::test_every_rung_module_is_on_the_ladders_path_and_the_map_names_none_unwired}
  - [x] L14 one clustered set of trials for the deflated Sharpe, its spread measured
        {id: rungs-clustered-trials; files: lab/trials.py, lab/rung_dsr.py, tests/unit/test_lab_trials_clustered.py; after: rungs-rung-map}
  - [x] L15 the blind review of the whole ladder (R-RUNNER-40), every blocking finding fixed
        {id: rungs-blind-review; files: lab/ladder*.py, tests/unit/test_lab_ladder*.py; after: rungs-each-rung, rungs-clustered-trials}
  - [x] L15b the known-answer kit: a planted edge goes forward and planted noise is refused, through the
        whole ladder on fixture data; its check is that the kit passes on main, which lifts the ladder's hold.
        Done (27 Nov, Builder R2): the planted edge is a crowd (`Crowd`, in while the day's volume is crowded), the only edge its rule hears, on deep lines, over 17 years; it goes forward on all four lines, every rung run and passed; the same crowds on lines that do not move with them FAIL at the first rung. The breakout's rise stays heard, not forward (DECISIONS 27 Nov). The hold itself is the coordinator's (E21)
        {id: rungs-known-answer-kit; files: tests/unit/test_lab_known_answer.py, tests/unit/test_lab_ladder_known_answer.py, tests/unit/test_lab_rung.py; waits: 2026-11-27; check: tests/unit/test_lab_ladder_known_answer.py::test_a_planted_edge_reads_pass_through_the_whole_ladder}
  - [x] L16 the gate: the runner runs the catalogue 24x7, each change re-running only its
        own specs, each set's table published with "rungs built: n of 12"
        Done (#2257, #2189, #2312, #2428): a stale or missing market under a basket FAULTs the retail rung with its gap named and the table is still published. job-ladder.hold released (runner ops 292, 28 Nov; R-RUNGS-52 met). O95: a gap refusal exits `ladder_sets.WAITS` (3); the runner's halves (the greenkeeper's fill kicks the ladder, exit 3 is a wait not a miss, the ticked RUNGS checks in item 10's gate) are queued with the B builder (O89)
        {id: rungs-gate; files: lab/ladder_sets.py, lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py, lab/basket.py; check: tests/unit/test_lab_ladder_pool.py::test_a_stale_market_publishes_a_named_gap_never_a_crash}
  - [x] L17 A PASS CAN EXIST: `verdict.UNRUN` names plateau on every cell and `goes()` needs no rung unrun, so
        no cell could ever go forward (blind review 22 Nov 09:2x). Plateau judged on each rule's B5 variants
        (the centre of a plateau, canon B6), so a cell with a real edge can pass; a planted edge goes forward
        A rule with no settings is declared NOT APPLICABLE for plateau, reviewed, never UNRUN by default (decision a);
        wire: verdict.judge on every cell; gate: a planted edge goes forward and a no-settings rule is not blocked
        Step 1 landed (#1660): plateau.Surface and plateau.judged, verdict.judge(surface=); no surface stays UNRUN. Built: `plateau.Fixed` (#1702) and `plateau.of(rule, book, firsts)` builds a cell's Surface or FIXED (#1742).
        Wired (26 Nov, seat 215's order; DECISIONS): verdict.judge builds the plateau itself when handed none (`plateau.at`), a variant held to its row's publication; plateau is never UNRUN. Done: with reproduce judged on determinism the kit's paid edge went forward on every line of a million shares a day (blind review 27 Nov), until rung 15 held it a bar late (#2414; a one-share line is held by liquidity too), the churner NOT APPLICABLE for plateau (`test_the_paid_edge_goes_forward_on_every_line_and_no_settings_block_it`). Follow-up: drop judge's dead `surface` once lab/ladder.py is free
        {id: rungs-plateau-wired; files: lab/plateau.py, lab/verdict.py, lab/ladder.py, lab/ladder_sets.py, tests/unit/test_lab_plateau.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_epon.py; after: rungs-faults-not-answers}
  - [x] L18 TRIALS COUNTED HONESTLY: `trials.family` counts every line ever entered and never shrinks (3,435 per
        rule against ~1,017 judged), luck then needs t>=4.6 and no line reaches it (highest 4.36). The family is
        the set's own lines, clustered (L14) and passed into `deflated.read`; a known-answer case pins both bars
        Step 1 landed (#1714): the luck rung is report-only (`deflated.OWN`), the deflated Sharpe the gate; `verdict.every` no longer counts the luck rung (#1792); step 2 (#1771): `trials.daily` and `deflated.judge_lines` judge a rule on its own clustered lines, known answer pinned. Done (#1924, step 4): every ladder cell is judged among its own rule's lines (`verdict.Pool.among`); `trials.family`, `judge`'s `family` and `_charged` are deleted; a basket is charged one look per basket in the set; lines on different windows are aligned on the span of all windows.
        One correction, not two (decision b): the deflated Sharpe on clustered effective trials is the gate, the
        Bonferroni luck rung is report-only, and a rule is also judged on its pooled basket of lines;
        wire: verdict.judge and the set runner; gate: a known-answer case pins the effective trial count and both bars
        Step 3 built (#1845): `verdict.Pool.among(cell)` judges a rule's lines once as one clustered set and `verdict.judge(..., among=)` takes it for the luck and deflated rungs. Done (#1924): wired through `ladder._one` and the pool.
        {id: rungs-trials-live; files: lab/verdict.py, tests/unit/test_lab_verdict.py, lab/trials.py, lab/deflated.py, tests/unit/test_lab_trials.py, tests/unit/test_lab_deflated.py, lab/ladder.py, lab/ladder_sets.py, lab/ladder_pool.py, lab/basket.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_sets.py, tests/unit/test_lab_ladder_pool.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_variants.py; after: rungs-clustered-trials}
  - [x] THE POUND'S MISSING DAY A NAMED GAP: a fold whose pound-per-dollar rate is missing reads it from the stored
        DEXUSUK series (data-pound-history); a planted missing day is a named gap in the cell's reason, never FAULT
        (split from data-pound-history by runner ops 111, 23 Nov: the ladder is RUNGS's file)
        Built (#1951, #1966): `ladder.run` names a missing pound day in the cell's reason (kept under a key carrying the rates, so judged again once the day is filled), never FAULT; the read of a DEXUSUK-filled day is pinned in test_lab_history_bars. Remains: `lab/ladder_sets.py` line 275, `_pooled.go` to call `ladder.preflight(todo, make(), pounds)` with a test of a planted missing pound day. Files widened to lab/ladder_sets.py and tests/unit/test_lab_ladder_sets*.py (runner ops, 23 Nov), so the wait is gone.
        Done (#1992): the pooled set runs `ladder.preflight` too, so a missing pound day is that cell's named gap, never a refusal of the set.
        {id: rungs-pound-gap; files: lab/ladder.py, tests/unit/test_lab_ladder.py, lab/history_bars.py, tests/unit/test_lab_history_bars*.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py; after: data-pound-history}
  - [x] L19 ONE VERDICT RULE: the eased scorecard (`verdict.scorecard`, MAX_WEAK) is built but never called, so one
        WEAK kills a cell; it is wired as the one answer or deleted, and regime's 30 trades in each half is
        proven fair by a power case (a t=3 edge over 60 trades)
        Hard gates pre-registered before a run (costs, deflated Sharpe, out-of-sample folds, shuffle) must PASS; regime,
        market and stress are scored with MAX_WEAK; "lowest of NAMED" is deleted (decision c); wire: verdict.judge;
        gate: one WEAK soft rung no longer kills a cell, one failed hard gate always does
        Built (#1803): `verdict.judge` answers by one rule (`one_answer`): hard gates must PASS, soft rungs through the scorecard (MAX_WEAK 2), a soft FAULT gives FAULT; the weather regime rung grades three bands. Step 2 built (#1869): the shuffle waits on the hard gates and yearly only, and an early stop answers by the one rule; lowest-of-NAMED is gone from lab/verdict.py. Done (#1942): `promotion.Candidate` reads `verdict.one_answer` (and the line's `every`); `ladder_parts` judges `every` through `verdict.gates`, leaving a GRADED rung's WEAK out; `deflated.rule` deleted. Minor, not fixed: on a stress stop `_stopped` gives FAIL where `one_answer` would give FAULT or STOP; a malformed rung entry raises IndexError (fails closed).
        (widened by runner ops 114, 23 Nov: its Remains name deflated.rule's users, promotion and ladder_parts, all RUNGS files; K1 refused it 03:32)
        {id: rungs-scorecard; files: lab/verdict.py, lab/rung_regimes.py, lab/deflated.py, lab/promotion.py, lab/ladder_parts.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_rung_regimes.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_promotion.py}
  - [x] L20 FAULTS ARE NOT ANSWERS: 6,788 lines read FAULT at market (SPY has no bar on a day, e.g. 2022-09-28) and
        ~5,300 at folds (no pounds-per-USD rate): each rung reads its missing day from the one store's calendar and
        the rate table, and a fault count over 1% of a set stops its table being published
        Faults are fixed at entry, never in a rung (decision d, the data cards and one door for prices); wire: the
        set runner's pre-flight; gate: a set whose inputs have gaps refuses to start.
        Step 1 built (#1680): `market.gaps`, `folds.gaps`. Step 2 built (#1706, #1786): `ladder.run` runs `folds.preflight` before anything is written and its door refuses (NOT PUBLISHED) over 1% FAULT cells (`folds.published(faults, cells)`). Left at the time: the pooled runner `ladder_pool.run` skips the pre-flight (add `folds.preflight(ladder.inputs(todo, make_bars()), pounds)` before `ladder.begun`; claim widens to the pool module and its test), `ladder_sets.epon` writes its table before the fault count (the sets module), then rerun EPON; the gaps themselves are DATA's; claim widened to them (runner ops 92, 22 Nov)
        Step 3 built (#1865): the pooled runner behind EPON, LEV and `first` runs the same pre-flight and refuses a set with input gaps; tables end `## NOT PUBLISHED` over 1% FAULT. Left at the time: DATA mends 77,870 input gaps (R-RUNGS-40), then rerun EPON and tick. Its check is written (O95 I1): the fixture's EPON publishes, and the set's door publishes 1 FAULT in 100 cells and withholds 2 (driven red by a planted `<`).
        (hub-split, 28 Nov, O79: the pre-flight moved to its own module, `ladder_preflight`, so the claim names it in place of the cell engine)
        (FILE SPLIT, 29 Nov, O79: no code is left, only DATA's mend and the rerun, so the box waits on R-RUNGS-40 and claims its check's file alone; its eleven files held the sets and pool modules against rungs-grid-chain, 7 claim waits 08:30-11:15)
        (coordinator 539, Fri 4 Dec 09:4x: R-RUNGS-40 MET, EPON's pre-flight passes on the real store, 0 unnamed gaps, 137 lines left out named. No code is left: this box ticks on the runner's EPON rerun under 1% FAULT; job-ladder.hold lifts on rungs-reproduce, his 3 and 4 Dec rulings: EPON after the boxes that judge it)
        (coordinator 557: its check passing on main is right, not a fault: no code is left and it is never handed out; it ticks
        on EPON's real run under 1% FAULT)
        (coordinator, Wed 9 Dec 07:xx: ticked: no code is left and its check passes; EPON's real run under 1% FAULT is the ladder job's, now behind rungs-epon-memory and rungs-group-fault-keeps-keys, under RUNGS's found, not fixed.)
      {id: rungs-faults-not-answers; files: tests/unit/test_lab_ladder_sets.py; after: rungs-rung-map, rungs-window-too-young; check: tests/unit/test_lab_ladder_sets.py::test_epon_publishes_with_under_one_percent_faults}
  - [x] L20b A NAMED HOLE IS NOT A GAP TO WAIT FOR (card rungs-named-holes, R-RUNNER-575; coordinator 333, Sat 28 Nov;
        pattern 20): the ladder halts on 19,093 pre-flight gaps while the greenkeeper names 22,252 holes no source
        holds, so no fill will ever open the set. Decided first in the RUNGS part of docs/DECISIONS.md (options and
        reason, from the north star and his 28 Nov 'the greenkeeper process needs to backfill them all'): how the
        pre-flight treats a named hole, with one home for the named mark; then a planted named hole no longer refuses
        the set and a planted unnamed hole still does. Then R-RUNNER-498: rerun EPON, tick under 1% FAULT
        Built #2551. Remains: R-RUNNER-498 (the runner reruns EPON on the real store; rungs-faults-not-answers ticks there if FAULT is under 1%); set `first` and `ladder.run` still refuse any hole (lab/ladder.py is outside the claim)
        {id: rungs-named-holes; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py, lab/ladder_preflight.py, lab/market.py, lab/folds.py, tests/unit/test_lab_market.py, tests/unit/test_lab_folds.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder_sets.py::test_a_named_hole_never_refuses_the_set_and_an_unnamed_one_does}
- [ ] **STRATEGIES AS DATA (his goal: 1,000+ strategies over 1,000+ tickers):**
  - [x] B1 building blocks written once, each known-answer tested: indicators, entries,
        exits, stops, filters (regime filters among them), sizing. Built: every block has its
        known answer (#396). Built: the sizing block `VolatilitySize(n)`, by the desk's own `desk.risk.volatility` (#1637), now on the one `Block` interface (#1711). Ruled by the desk (23 Nov, his 22 Nov 'nothing parks on him but hard lines'; DECISIONS): the claim widens to the spec that reads the kinds (lab/spec.py) and the manifest. Registered (#2097): a SIZE kind, `SIZES` beside `BLOCKS` (`volatility_size`), a spec row may name `size`, `SpecRule.shares(risk)`. Remains: the simulator acting on a spec's size (outside this claim). Was: sizing blocks, once the volatility-sizing research settles their form
        (coordinator 54, 22 Nov: a research wait, not his: the volatility-sizing contest table is written, R-RUNNER-205, #1481; the session reads it to settle the sizing blocks' form)
        {id: rungs-blocks; files: lab/block_base.py, lab/blocks.py, lab/spec.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_spec.py, manifest.toml}
  - [x] B2 a typed Spec, validated on entry: an unknown block or a bad setting is refused
        Remains (R-MONEY-45, #809, #823, #1382): 21 of 21 rules are rows (mansfield_rs_momentum #873, zweig breadth_thrust #1382, both run on ratio bars the caller builds); Zweig's ratio bars are built from `lab.universe.breadth` by `lab.spec.ratio_bars` (R-RUNNER-557)
      {id: rungs-spec; files: lab/spec.py, tests/unit/test_lab_spec.py}
  - [x] B3 the catalogue, one TOML row per strategy with its source and known-answer case;
        a guard: unique names, known blocks only, a source and a case on every row.
        Built: `lab/catalogue.toml` 24 rows, `Spec.parse` refuses any without (#1078, verified)
  - [x] B4 the nineteen eponymous rules as rows, identical trades on the fixture proven.
        Built: all 21 rows trade as their Python twins (#873, #1382, #1430, #1464); Zweig on breadth bars (#2425).
        Deleting the Python files is R-RUNNER-127, a builder's: the files are MONEY's and the zoo, the ladder,
        promotion and the rulebook read them (coordinator 281, `docs/DECISIONS.md`)
        Remains (#2345, #2383, #2425): all 21 rows are pinned by a fixture-trades fingerprint and parity holds; MONEY deletes the 19 `desk/eponymous_*.py` twins (R-RUNGS-51), then `_twin` goes from the test and the box ticks.
        {id: rungs-rows-as-rules; files: lab/catalogue.toml, tests/unit/test_lab_catalogue*.py; after: rungs-spec; check: tests/unit/test_lab_catalogue.py::test_zweig_breadth_thrust_row_trades_as_its_python_twin}
  - [x] B5 variants generated from a row's setting ranges, every one counted as a trial. Built: `lab/variants.py` (#364) makes every combination and counts trials; one home after #1307/#1315; a repeated value in a range is refused (#1321). Rows with ranges: Donchian 3x4 (#1459), RSI-2 3x3 (#1469), Williams %R 3x3 (#1473), Keltner 3x3 (#1489), Connors three-day 3x3 (#1496), Connors %b 3x3x3 (#1503; first row ranging two settings in one place), Turtle Soup 3x3 (#1521), Jegadeesh 3x3 (#1529), Zanger (#1527), Bollinger squeeze 3x3 (#1538), Kell 3x3 (#1543), Donchian fade 3x3 (#1546), Minervini 3x3 (#1551), Clenow 3x3 (#1564), Weinstein ago 3x1 (#1570), Mansfield 3x3 (#1578), Faber and dual momentum 3x3 each (#1587, joined key `entry+exit` in #1574), Zweig's hold 115/230/345 (#1595), Darvas's box sessions 2/3/4 (#1604), DeMark's setup length 7/9/11 (#1615); a row's name may not carry `[` (#1591); set VAR enters all 84 variants as trials before any run (#1535); a rule's variants count in its trials family (#1507), validated on entry by `Spec.parse`; a test holds each to the plateau's rules with the published setting at the centre. `lab/variants.py` reads `lab.spec` alone (#1620), so R-RUNGS-33 is unblocked for GRID. Remains: judging the variants through the grid chain (GC; needs R-RUNGS-33, `lab/rulebook.rule` resolving a variant's name; settle one trial name per judged variant); entering the new rows' variants in the register from a caller; every row with a setting is ranged (Weinstein's shared 150-day lookback is deliberately not ranged); every variant is held to the desk engine on every golden series in 20 s (#2524), the desk's Keltner tie-rounding pinned as a set that may only shrink (walk 5 bars 85-87, walk 9 bar 374, walk 36 bars 860, 1094); Zweig's apart; the Clenow bar-830 disagreement no longer reproduces. Remains: judging the variants through the grid chain (R-RUNGS-33, one trial name per judged variant) and entering the new rows' variants in the register from a caller; the desk's Keltner rounding fix in lab/blocks.py (empties KELTNER_TIES and DESK_ROUNDS); test_lab_fast's first-series variant loop now overlaps and could go
        {id: rungs-b5; files: lab/spec.py, lab/variants.py, lab/catalogue.toml, tests/unit/test_lab_variants.py; check: tests/unit/test_lab_variants.py::test_every_variant_matches_the_desk_engine_before_it_is_judged}
  - [x] B6 the old desk's families listed and entered as sets of rows marked QUARRY, their
        cases derived by hand, never from the old desk's numbers
        Built #2557, #2576: 175 entries listed by family; two QUARRY rows (bll_range_break, bll_moving_average), kept out of EPON. Remains: a ladder set QUARRY judging them (lab/ladder_sets.py); more rows as lab/blocks.py gains blocks
        {id: rungs-quarry-rows; files: lab/catalogue.toml, tests/unit/test_lab_catalogue*.py, lab/ladder_epon.py, tests/unit/test_lab_ladder_epon*.py; check: tests/unit/test_lab_catalogue.py::test_quarry_rows_carry_hand_derived_cases}
  - [x] P1 a fast engine for rows, vectorised in `lab/`, matching the desk's engine on the
        golden fixture (canon B2) or removed; indicators computed once per ticker and shared
        {id: rungs-fast-engine; files: lab/fast.py, tests/unit/test_lab_fast.py; after: rungs-blocks; check: tests/unit/test_lab_fast.py::test_the_fast_engine_matches_the_desk_on_the_golden_fixture}
  - [x] GC the grid chained onto each set: rows swept over their ranges and the research
        universe, through the same tapes and rungs, the plateau's centre reported (canon B6)
        (waits on R-RUNGS-50: its session said so in #2636. GRID built the chain, #2617; the real ladder still refuses its variant names until a row's ranges have one home. Runner ops proposes re-pointing this box's check and files to the chain's own test and module, #2652; judging the variants on the real store waits on the EPON rerun, R-RUNGS-40)
        (wait MET, coordinator Wed 9 Dec 01:xx: #2718 answered R-RUNGS-54, "same as R-RUNGS-50": one home for a row's
        ranges, `rulebook.ranges`, which `lab/chain.py` sweeps and `rulebook.rule` resolves, so
        'donchian_channel_breakout[entry.n=13,exit.n=13]' is a rule on main (`test_the_book_resolves_every_variant_the_chain_names`);
        R-RUNGS-40 met 4 Dec and EPON landed (#3888). Both requests ticked in STATUS; the box is offered as it stands)
        {id: rungs-grid-chain; files: lab/ladder_set_epon.py, lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_set_sweeps_its_rows_ranges_and_reports_the_plateau_centre}
- [x] Each indicator known-answer tested against a published reference series (STR-14).
      Built: moving average, Bollinger deviation, Wilder smoothing (#145); true range, RSI gains
      and losses, channel (#154): five tables, 250 printed numbers; the tables now in lab/published_tables.py and the RSI held to cs-rsi.xls's 19 printed rows (#1640). Built: the band line held to StockCharts' printed Lower Band, 23 rows (#1707); every table also run while a rule is holding (#1749). Retired (coordinator 100, 22 Nov 23:0x): Supertrend's carried band and a fresh-low table, for which no free printed worked example was found; no paid data before profit (his 22 Nov), not a hard line. Supertrend stays held to its reference script's carried bands (lab/published.py, supertrend_10_3)
      {id: rungs-indicators; files: lab/published.py, lab/published_tables.py, manifest.toml,
      tests/unit/test_lab_published*.py}
- [ ] Before paper: a kill condition declared for each strategy; promotion only after at
      least thirty effective paper trades, net positive (STR-17, LAD-11). Built:
      `lab/promotion.py` (#127); its gate opens for every eponymous rule, Faber held until reproduced (#1876), and a candidate needs the set's full trial count (#1895). Remains: the desk reads it (R-RUNGS-7, MONEY's, open); each candidate's
      kill numbers need a ladder-passed candidate (#413)
      (waits on R-RUNGS-7: its session said so in #1604)
      {id: rungs-promotion; files: lab/promotion.py, tests/unit/test_lab_promotion.py;
      after: rungs-killed-file, money-rounds-read-killed; check: tests/unit/test_lab_promotion.py::test_a_candidate_declares_its_kill_numbers}
- [x] **The kill fall's ceiling is his AG-05, 15% of the paper capital** (coordinator 549, Fri 4 Dec; O233, his ruling
      'at most 15% below the high'): lab/promotion.py's `DEEPEST` (1,500 pounds, the old AG-05 on 10,000) becomes the desk's AG-05
      fraction (money-drawdown-stop's one home in desk/) times `desk.command.CAPITAL`, both read, never a second number, so a strategy's kill
      fall may sit anywhere up to the desk-wide stop and follows the capital when PAPER's paper-capital box lands.
      Gate, written first: a kill fall of 15% of CAPITAL is accepted and one pound more is refused, naming the ceiling.
      {id: rungs-kill-fall-ag05; files: lab/promotion.py, tests/unit/test_lab_promotion.py; after: money-drawdown-stop; check: tests/unit/test_lab_promotion.py::test_no_candidate_without_the_ladders_pass_and_a_kill_condition_that_can_bite}
- [x] At least three ladder-passed strategies and a feasibility number before A-GATE paper
      (NS-04). Built: `lab/feasibility.py` (#415); ticking needs three real rules through the ladder (#416),
      which comes from rungs-eponymous (coordinator 54, 22 Nov: its wait was a placeholder; 'after: rungs-eponymous' holds it)
      {id: rungs-feasibility; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; after: rungs-trustworthy, rungs-eponymous, rungs-agate-exact; check: tests/unit/test_lab_feasibility.py::test_three_ladder_passed_rules_give_a_feasibility_number}
- [x] **The A-GATE judged in percent** (O237 (4), his ruling O233 Fri 4 Dec 11:5x, "measure each strategy by its
      percentage return"): lab/feasibility.py's TARGET (£100 a day) becomes the A-GATE's percent a day, 100 over
      `desk.command.CAPITAL` (read, never a second number: 0.0427% a day on £234,000), and each rule's record states its
      net return as a percent of the capital it used, so a rule's figure follows the capital. Gate, written first: a rule
      earning 0.05% a day on CAPITAL is feasible alone at the count, 0.04% is short by its percent, named
      {id: rungs-agate-percent; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; after: paper-capital-234k; check: tests/unit/test_lab_feasibility.py::test_the_agate_is_judged_in_percent_of_the_capital}
- [x] Every rung's verdict on the fixture pinned (O95 I6, pattern 14's debt, B5): the cells' golden pins every
      cell-row rung; the basket's (rung 12) is pinned beside it (#2642)
      {id: rungs-golden-basket; files: tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung_golden.py::test_the_basket_answer_on_the_fixture_book_is_pinned}
- [x] The plateau rung's variants are no trial, as a fold is none (O95 I8, B6: the rung picks nothing, the cell's
      setting is its author's; DECISIONS 29 Nov), and the rung is driven with no surface handed in: a plateau PASSes,
      a lone peak FAILs (#2653)
      {id: rungs-plateau-trials; files: lab/plateau.py, tests/unit/test_lab_plateau.py, docs/DECISIONS.md; check: tests/unit/test_lab_plateau.py::test_the_plateau_rung_picks_nothing_so_its_variants_cost_no_trial_and_a_lone_peak_fails}
- [x] Promotion never excuses a missing author's figure for an old row (O95 I9): `verdict.NO_FIGURE` in `unrun`
      holds a rule back from paper as it does a new row
      {id: rungs-promotion-figure; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_an_old_row_without_its_authors_figure_is_never_promoted}
- [x] One pool start method on every machine (O95 I11): GitHub's workers start as the PC's, never inheriting what
      the parent set
      {id: rungs-pool-start; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_the_pool_starts_its_workers_one_way_on_every_machine}
- [x] A line missing from the history database is a named fault in the Monte Carlo rung, never a stop of the
      ladder (O95 I14), and `montecarlo.priced` has its own door test
      {id: rungs-montecarlo-missing; files: lab/montecarlo.py, tests/unit/test_lab_montecarlo.py; check: tests/unit/test_lab_montecarlo.py::test_a_line_missing_from_history_is_a_named_fault_never_a_stop}
- [x] **The Monte Carlo job finishes a pass** (coordinator 674, Sat 5 Dec 06:2x; failure pattern 11, its fourth live
      fault): `lab/montecarlo.py` has never ended a pass (0 ok in jobs.jsonl): each run writes results for about two
      hours and dies with a bare MemoryError (5 Dec 02:58 and 06:00; 21-22 Nov six times), so the grid has no
      robustness numbers. Measure first on the real store (peak memory every 1,000 jobs, what holds it: `jobs`
      parses every held grid row's trades into one dict before the first resample, against each pass's reads), then
      fix the holder at its source: one pass holds a bounded set of jobs, never every cell at once. A failure names
      the job it stopped on. Gate, written first: a pass over a planted grid of many held journals keeps its peak
      memory (tracemalloc) flat as the journals double
      {id: rungs-montecarlo-flat; files: lab/montecarlo.py, tests/unit/test_lab_montecarlo.py; check: tests/unit/test_lab_montecarlo.py::test_a_pass_holds_memory_flat_as_the_grid_doubles}
- [x] A ladder cell's key names the numpy its bootstrap rung draws with, and keeps its trials, as
      the luck rung corrects for them (O95 I10, B6; DECISIONS 29 Nov: a grown register judges again)
      {id: rungs-cell-key; files: lab/ladder.py, tests/unit/test_lab_ladder.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_a_cells_key_names_the_numpy_version_and_keeps_its_trials}
- [x] A market short of its window refuses the set: the pre-flight counts a market's holes from the cell's
      start, not from the market's own first bar (EPON canary premortem, 29 Nov: ISF begins 2009-01-02,
      253 of EPON's 346 London lines are older, 29 of 1,040 sampled cells FAULT at market). Built #2741 (a guard behind rungs-market-start)
      (waits: operator. The churn guard (tests/guards/test_churn.py) refuses a third fix to lab/market.py until docs/FAILURE_PATTERNS.md names it, and only a session the operator or coordinator starts may write that line; #2741 is built and waits only on it.)
      {id: rungs-market-preflight; waits: operator; files: lab/market.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_market_that_begins_after_its_window_is_short_by_its_missing_sessions}
- [x] A ladder cell starts no earlier than its market's first bar, as it starts no earlier than its own
      (`ladder_parts._resolve`): no day is judged without its market (DECISIONS 29 Nov, options and reason).
      ISF's own history to its listing, 28 Apr 2000, is DATA's (IBKR first); until it is held the
      London cells start at ISF's first held bar
      {id: rungs-market-start; files: lab/ladder_parts.py, tests/unit/test_lab_ladder.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_a_line_older_than_its_market_is_judged_from_the_markets_first_bar}
- [x] A trade still open at the window's end is priced at the window's last close with its full exit
      costs (commission, fees, spread, slippage, conversion) as if sold that day, and the cell names how
      many of its trades were marked open (his words, Sun 29 Nov 17:5x, "Yes, agreed"; option (c) of the
      premortem's cause B: 25 of 1,040 sampled cells FAULT on 0 judged trades, raschke_swing 12 of 60).
      Golden numbers re-pinned in the same change, the reason in DECISIONS (B5); L20's 1% untouched
      {id: rungs-open-marked; files: lab/rung.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_market.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_rung_known_answer_noise.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung.py::test_a_trade_open_at_the_windows_end_is_priced_at_the_last_close_with_its_exit_costs}
- [x] A cell that starts on its market's first bar is judged against the market from its second day, the
      first with a market close before it: never a FAULT for the market's missing day before (the canary's
      run, 30 Nov 12:59: 'ISF has no bar on 2012-09-26' on 7 rules; the cell's start is rungs-market-start's)
      {id: rungs-market-first-day; files: lab/market.py, tests/unit/test_lab_market.py; check: tests/unit/test_lab_market.py::test_a_cell_starting_on_its_markets_first_bar_is_judged_from_its_second_day}
- [x] The canary on its committed fixture: a set of every EPON rule on a fixture of lines with a market
      that begins late and a rule that never sells faults under 1% of its cells and publishes (the
      premortem's 5.2% made mechanical; the 60-line rerun on the real store read under 1% beside it).
      LAD-09 stands (no trade at all is a FAULT, pinned in four tests): the fixture's lines move enough
      that every EPON rule trades in every fold, and the test fits the fast check (first draft: 168 s)
      {id: rungs-canary-faults; files: tests/unit/test_lab_ladder_sets.py, check.py, tests/unit/test_check.py; after: rungs-market-preflight, rungs-market-start, rungs-open-marked, rungs-market-first-day; check: tests/unit/test_lab_ladder_sets.py::test_a_canary_set_on_its_fixture_faults_under_one_percent_and_publishes}
- [x] Easing 1 as registered (O193; his 16 Nov 19:20 yes; DECISIONS R-RUNNER-225): a cell's luck correction
      counts every variant its rule's family ever ran, abandoned sets included, from one family register, and its
      verdict prints that count. Today the family is the set's own lines of one rule (option (c), which DECISIONS
      rejected). Root fix in the register, never a threshold; golden re-pinned with the reason (B5)
      (#2832 built `trials.family` and `deflated.judge_family`; golden unchanged; verdict wiring owed, see DECISIONS 3 Dec)
      {id: rungs-family-register; files: lab/trials.py, lab/deflated.py, lab/verdict.py, lab/ladder_parts.py, lab/ladder_pool.py, lab/ladder_table.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_ladder*.py, docs/DECISIONS.md; waits: 2026-12-03; check: tests/unit/test_lab_deflated.py::test_a_cells_luck_counts_every_variant_its_family_ever_ran_abandoned_sets_included}
- [x] Easing 2 as registered (O193; DECISIONS R-RUNNER-225 "the pooled basket is what is judged"): the basket row
      decides promotion, with its retail rung (easing 4); a line alone promotes nothing. Today the basket is
      published but cells decide (lab/basket.py UNRUN). Golden re-pinned with the reason (B5)
      {id: rungs-basket-judged; files: lab/basket.py, lab/promotion.py, lab/verdict.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_promotion.py, tests/unit/test_lab_verdict.py, docs/DECISIONS.md; after: rungs-family-register; waits: 2026-12-03; check: tests/unit/test_lab_promotion.py::test_the_pooled_basket_is_what_is_judged_and_a_line_alone_promotes_nothing}
- [x] Easing 3's ladder side (O193): an INCUBATE row is promoted only on its live paper record and his yes;
      promotion reads INCUBATE today nowhere
      {id: rungs-incubation-promoted; files: lab/promotion.py, tests/unit/test_lab_promotion.py; after: rungs-basket-judged; waits: 2026-12-03; check: tests/unit/test_lab_promotion.py::test_an_incubate_row_is_promoted_only_on_its_paper_record_and_his_yes}
- [x] Easing 6 as registered (O193): the scorecard hard-fails only on a negative after-cost mean, a failed
      reproduction or stress over 20%; the other rungs graded and reported. Today deflated, folds and shuffle are
      hard gates and any scored FAIL fails the cell (PLAN L19 'decision c', never entered in DECISIONS as a counted
      trial). The code meets the registration, or the narrowing is entered in DECISIONS as a counted trial with
      its reason; either way one written rule, pinned
      {id: rungs-scorecard-registered; files: lab/verdict.py, lab/promotion.py, lab/basket.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_promotion.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder*.py, docs/DECISIONS.md; after: rungs-basket-judged; waits: 2026-12-03; check: tests/unit/test_lab_verdict.py::test_the_scorecard_hard_fails_only_as_registered}
- [x] Every gap in EPON's inputs answered by its kind before Thursday's run (O196, 405 after the token-free
      rehearsal, 30 Nov 19:04-19:09 on main 31d63f31, NOT EVIDENCE): the set refused at its pre-flight, '16784 gaps
      in the set's inputs ... first AMCR has no bar on 2019-06-07, a session of US', so the real run would too.
      A2 first: sample the gaps by kind (before a line's listing, a symbol change such as AMCR/Bemis in June 2019,
      a venue holiday the calendar lacks, a true broker hole) with counts, written in DECISIONS with the options;
      then each kind answered by one rule at its one home (a cell starts no earlier than its line's first held
      bar, as `ladder_parts._resolve` rules; a true hole stays the one writer's to fill, never judged around).
      Done when the rehearsal's inputs pass the pre-flight or each gap left is a true hole named by line
      Met by #2778 (95c9edb9, blind review APPROVE): the pre-flight passes on the store, 41,200 cells; 137 lines
      whose holes no source holds are left out and named (AMCR's two pre-listing days among them)
      {id: rungs-epon-gaps; files: lab/ladder_preflight.py, lab/market.py, tests/unit/test_lab_folds.py, docs/DECISIONS.md; check: tests/unit/test_lab_folds.py::test_each_kind_of_gap_in_a_sets_inputs_is_answered_by_its_rule}
- [x] **EPON reads the lines it was judged ready on, never the grid's** (coordinator 708, Sat 5 Dec 10:1x; chat 504's
      O291, by rule: rungs-epon-first says "before any grid exploration", data-full-universe says "once the grid's
      first pass works"). SET EPON reads every line the research store holds (`lab/ladder_set_epon.py`), so #3158's
      1,481 RUSSELL lines (for the grid) entered EPON overnight: its pre-flight on e04a7741 refuses 42,855 unnamed
      holes on 109 of them (kestrel2_data/epon-preflight-20261205-0945.txt), where it passed on 4 Dec (#2778).
      EPON's lines are the held lines less `universe.RUSSELL`, one named home; no hole is judged around (the
      greenkeeper still fills the RUSSELL lines for the grid, O290). Lands before the gate closes: a lab/ landing
      ends a running set. Gate, written first: a planted store holding a RUSSELL-only line yields no EPON cell for it
      Met by #3339: `ladder_set_epon.GRID` (= `universe.RUSSELL`) is left out of `store`'s held lines, so EPON, its
      pre-flight and every set reading `store` see the lists EPON was judged ready on; grid-trawl-pass lifts it
      {id: rungs-epon-lines; files: lab/ladder_set_epon.py, tests/unit/test_lab_ladder_epon.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder_epon.py::test_a_line_only_the_russell_list_holds_is_never_an_epon_cell}
- [x] **The eponymous strategies through the ladder first**, before any grid exploration:
      the twenty-one published rules the old desk listed, ported one at a time as rules under
      the one template, each with its author's source, instrument, period and published
      figure written down, so that reproduction can run (the old desk's never did, for want
      of the figures); each reproduced on its author's own market first, and only then judged
      on ours. The bar for twenty-one trials is high and most are expected to fail: that is
      the information (BT-15, STR-14). Step 1 built (#1721): each rule's published test written down in `published_epon.TESTED` (only Faber has an author's own test); Step 2 built (#1804, #1829): Faber's printed figures word for word (compounded 10.18%, drawdown 42.24%, ~70% invested), and `lab/reproduce.py` takes an eponymous rule and measures CAGR, drawdown, time invested (R-RUNGS-37). Remains (O398, 8 Dec; his 17:0x 'If epon needs data then fetch it. I want rungs working perfectly to allow epon to run faithfully'): Faber STAYS EPON's known answer. On Shiller's monthly AVERAGES his rule gives 11.40% and 47.40% against his 10.18% and 42.24%, because he judged each month's last close, so his figure goes on file (rungs-faber-figure) on the month-end line (data-sp500-month-end, Welch-Goyal's free monthly table, fetched by chat 507), tolerances fixed before the run (CAGR within 0.5 points, drawdown 3, invested 5). Connors' double 7 on SPY 1993-2007, already in `reproduce.FIGURES` and within the book on all four numbers, is a second known answer beside it, never a replacement
      (chat 507 8 Dec 18:0x, decided on his 'you are the expert': Connors' Double 7 on SPY, on file and reproduced on all four numbers, is EPON's verified known answer now; Faber met 2 of 3 on free data, its card waits for paid data after profit)
      {id: rungs-epon-first; files: lab/reproduce.py, tests/unit/test_lab_reproduce.py, lab/ladder_table.py, lab/published_epon.py, tests/unit/test_lab_published_epon.py; after: rungs-epon-lines, rungs-golden-basket, rungs-plateau-trials, rungs-promotion-figure, rungs-cell-key, rungs-pool-start, rungs-montecarlo-missing, rungs-market-preflight, rungs-market-start, rungs-open-marked, rungs-canary-faults, rungs-family-register, rungs-basket-judged, rungs-incubation-promoted, rungs-scorecard-registered, money-costs-calibrated, money-incubation-wired, rungs-trawl-bars-span, stooq-into-desk, rungs-epon-gaps, rungs-reproduce, rungs-copied-bodies, rungs-double-7, rungs-family-own-trials, paper-capital-234k, money-atr-stop-risk-size, money-drawdown-stop, money-cost-not-below-measured, data-inverse-lines, data-stamp-duty, money-stop-ratchet, money-take-profit-thirds, money-fees-tiered, rungs-cash-hurdle, rungs-total-return, rungs-faber-cash; check: tests/unit/test_lab_reproduce.py::test_the_epon_table_publishes_only_behind_connors_double_7_reproduced_on_spy}
- [x] The ladder's eponymous test accepts spec-only catalogue rows (R-MONEY-77, #2368; for money-epon-room, which
      deletes seven eponymous Python files once this lands): `both == python` must hold with spec-only rows, so the
      test compares set(both) - set(python) with the catalogue rows of deleted rules; the EPON rule list and its rows
      are unchanged (hub-split, 28 Nov, O79: R-MONEY-77 had no RUNGS box, so money-epon-room could not start). Done (#2514): the test pins the Python rules first, the extra rules as exactly the spec-only rows, and equal rows apart from the trial count
      {id: rungs-epon-spec-only; files: tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_the_set_from_the_specs_matches_the_python_rules_beside_rows_whose_file_is_gone}
- [x] A published eponymous row served by a spec alone (#2798) counts as having its rule (coordinator 475, 1 Dec, for
      money-epon-room; #2710 blocked on it): `tests/unit/test_lab_published_wiring.py:13` reads `rulebook.eponymous()`,
      so when MONEY deletes the seven Python twins their published rows read 'in no desk/eponymous_*.py' though
      `rulebook.specs()` serves them. Test first: a planted spec-only row passes, a row with neither file nor spec
      still fails, naming it
      {id: rungs-published-specs; files: tests/unit/test_lab_published_wiring.py; check: tests/unit/test_lab_published_wiring.py::test_a_published_row_served_by_a_spec_alone_has_its_rule_and_one_with_neither_is_named}
- [x] **Published figures without buying books** (his ruling, 14 November): where an
      author's own table is not to be had free, the best published replication found on the
      internet stands in, labelled secondary, with its source, date, rules and period
      written down; where sources disagree, the range is written down and reproduction must
      land inside it. RSI-2 goes first this way; variants of each rule are tested later on
      the ladder, never chosen by eye (BT-15)
      {id: rungs-secondary-figures; files: lab/published_epon.py, tests/unit/test_lab_published_epon.py}
- [x] **The ladder in sets, each published as it finishes:** set 1, the eponymous strategies;
      set 2, the grid's transfer study over the research universe; then sets of variants
      around any plateau found, each family named before it runs. After each set, one
      Telegram summary and a results file: every strategy, every rung's verdict with its
      reason, the trial count it was judged against, and what goes forward (LAD-09, LAD-03)
      Done (O95, 28 Nov): R-RUNGS-34 met on main (`rulebook.rule` resolves `row[settings]`, #1700; `lab/transfer.py` passes `history_bars.pounds`, #1683); set 2 told (#2358), set VAR named before any run (#1535); the check drives a set to its table, cells and one summary told once (driven red by a summary told twice). Variant sets around a plateau run when one is found (GC, rungs-grid-chain). A set refused for input gaps exits `ladder_sets.WAITS` (3), never a traceback
      {id: rungs-sets; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py; check: tests/unit/test_lab_ladder_sets.py::test_each_finished_set_writes_its_results_file_and_summary}
- [x] **Graduation to paper:** a strategy passes all eleven rungs and the luck test at the
      set's full trial count (and its reproduction, if published); it is named in this plan,
      with its kill condition, before its first paper day; it then trades paper side by side
      with up to nine others under the A-GATE terms. Nothing reaches real money without his
      signature (STR-17, LAD-11, MIG-07)
      Ruled by the desk (23 Nov, his 22 Nov 'nothing parks on him but hard lines'; DECISIONS): held by its after: links only; paper is the desk's; real money stays his alone (a hard line)
      Held again 23 Nov (#2141, second hand-out; R-RUNGS-42): 0 PASS in 804,450 EPON lines; its after: link rungs-trustworthy is open
      (waits on R-RUNGS-40: graduation needs a ladder-passed strategy; 0 PASS in the last EPON run, and EPON cannot rerun while its pre-flight finds 26,268 bar holes on 347 lines (R-RUNGS-40, DATA's, open); its 2026-11-29 date wait was a placeholder; it frees rungs-named-holes and rungs-quarry-rows, which carry no after: link)
      {id: rungs-eponymous; files: *; after: rungs-faults-not-answers; check: tests/unit/test_lab_promotion.py::test_a_graduate_is_named_in_the_plan_with_its_kill_condition}
- [x] His paramount case: long and inverse leveraged-ETP trend strategies through the ladder
      (STR-18). Built: set LEV, six trend rules on the leveraged lines (#423). Left at the time: inverse
      leveraged lines, once a Line may state an inverse fund (R-RUNGS-21, R-RUNGS-22); a real run of LEV
      (hub-split, 28 Nov, O79/O77 A5's split (4): '*' named as the set's own code and tests; the Line's inverse field is DATA's, the wait R-RUNGS-21)
      (coordinator 801, 7 Dec: R-RUNGS-21 is met, a line states an inverse fund, #3090, its box ticked; the wait is lifted. Phase 5's first item.)
      (coordinator, Wed 9 Dec 07:xx: ticked: #3498 landed its check (set LEV holds the inverse leveraged lines); a real run of LEV is the ladder job's, under RUNGS's found, not fixed.)
      {id: rungs-leveraged; files: lab/ladder_set_lev.py, tests/unit/test_lab_ladder_sets*.py; after: rungs-trustworthy; check: tests/unit/test_lab_ladder_sets.py::test_set_lev_holds_inverse_leveraged_lines}
- [x] The ladder prices an overnight holding (card holding-overnight, R-RUNNER-374; his 'Yes, card it' Thu 19 Nov
      ~22:0x, SETs GAP 1-9; held until the pre-registered EPON re-run has finished, since it changes lab/rung.py):
      one holding model, no second engine: a spec field holding ('next_open' the default, 'overnight') read by
      lab/spec.py; 'overnight' buys at close[t] and sells at open[t+1] (Friday to Monday one trade), costs whole
      by orders.charges, no stop while the market is shut. Gate, written first, in the contract test: hand-worked
      Thursday and Friday entries; a gap through a stop's level sold at the open; future-blind at close[t] (the card also named GRID's cell module: a part that needs it is a GRID box this one waits for). Built (#2513): `lab/spec.py` reads a row's `holding` (`next_open` default, `overnight`), `lab/rung.judge` takes it from the rule's own spec row. Later rungs reading the holding: STATUS, Found not fixed.
      {id: holding-overnight; files: lab/rung.py, lab/spec.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_spec*.py; check: tests/unit/test_lab_rung.py::test_an_overnight_holding_buys_at_the_close_and_sells_at_the_next_open}
- [x] Row 101's overnight baseline through the ladder (card holding-overnight-row101, R-RUNNER-375, part 2 of 3):
      [overnight_baseline] in lab/catalogue.toml (row 101 of set-catalogue.md, source named), buy every close and
      sell the next open, an always-true entry block in lab/blocks.py and its firing in lab/fast.py only if none
      exists (step 1 built, #2523: `every_close` and its firing; the row itself waits on GRID's cell change, R-RUNGS-53; #2725 put an `after_one_night` exit on main, 72541836, which nothing uses: the row sells it by its `overnight` holding, so this box deletes it from both files, answering R-RUNNER-600); its verdict shows in-sample and out-of-sample side by side, as the control
      {id: holding-overnight-row101; after: holding-overnight; waits: R-RUNGS-53; files: lab/catalogue.toml, lab/blocks.py, lab/fast.py, tests/unit/test_lab_catalogue*.py, tests/unit/test_lab_fast*.py; check: tests/unit/test_lab_catalogue.py::test_the_overnight_baseline_buys_every_close_and_holds_one_night}
- [ ] The ladder prices a same-day holding (card holding-same-day, R-RUNNER-376, part 3 of 3): 'same_day' in the
      same holding model: decided before the open on data up to close[t-1], bought at open[t], sold at close[t],
      costs whole, daily bars only. Gate, written first: hand-worked prices; future-blind (the day-t decision
      identical without bars from t on) (chat 507, 8 Dec: its afters dropped: row 101 shares no file with it, and a new
      holding value leaves every row that names none, EPON's among them, unmoved)
      WAITS ON GRID (coordinator, Wed 9 Dec 01:xx; its run RUNGS-20261208T152357 ended BLOCKED on `lab/cell.py`, GRID's):
      the pricing is built on lane/rungs-1208-152350-s7 (429a7e5f, hand-worked prices, seen red first), but its blind
      review refused it: `lab/cell.py` `_trades` pairs a same-day rule's turns as one long trade, so five days wanted
      in a row would be priced as one, silently. R-RUNGS-72 asks GRID for the cell's half, named so it needs no new
      holding first: every holding but next-open is one trade per day the rule wants in. When it is ticked, this box
      starts from that branch, merged with main
      {id: holding-same-day; after: grid-same-day-nights; files: lab/rung.py, lab/spec.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_spec*.py; check: tests/unit/test_lab_rung.py::test_a_same_day_holding_buys_at_the_open_and_sells_at_the_close}
- [ ] His own tickers, overnight against same-day (his 'Yes, card it' Sun 29 Nov 12:3x, O158): set GAP on his
      22 lines (3LGO IBIT VUAG IITU 5QQQ AI3 3SMH SOX4 SPCX MUSK NVDA 3NVD MU 2MU AMD 3AMD VHYG ICDU IUSU ICSU
      IESU PLTR, each the store holds), row 101's overnight baseline and the same-day holding judged on each, after
      costs, in-sample and out-of-sample side by side, by weekday and by ADX regime, its trial count kept. Research
      only: a stop never guards the night's gap; leveraged lines decay. A pre-run read of the store (29 Nov) found
      overnight losing after costs on 3LGO and 5QQQ and a thin edge on NVDA, MU and AMD; unjudged, never evidence
      {id: rungs-his-gap-set; files: lab/ladder_set_gap.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py; after: holding-same-day; check: tests/unit/test_lab_ladder_sets.py::test_set_gap_judges_overnight_and_same_day_on_his_lines}
- [ ] **TRAWL, the rungs lane's part** (his backtest ask, 29 Nov 18:3x; map `kestrel2_notes/backtest-gap-map.md`).
      His missing indicators and rules come into the spec book, each block known-answer tested (STR-14) and
      fired by the fast engine, matched to the desk's engine (B2). Every row is a trial family. None is
      handed out before Thursday's reset.
  - [x] TRAWL, bars of any span through the one door: `history_bars.reader(span)` serves 5m to 1wk bars of a
        line, each span's own window as the store holds it (daily for years, 1h about 729 days, 5m to 30m
        about 60 days), point in time, an unheld span refused by name (B3, LAD-13). Gate: a fixture line's
        1h and 1wk bars read back as written, and a span the store lacks is named
        {id: rungs-trawl-bars-span; files: lab/history_bars.py, tests/unit/test_lab_history_bars.py; after: data-trawl-2h; waits: 2026-12-03; check: tests/unit/test_lab_history_bars.py::test_a_reader_serves_each_span_and_names_one_it_lacks}
  - [x] TRAWL, ranges written from-to-step: a row's range may be `{ from = 5, to = 201, step = 1 }`, expanded once
        on entry, with an order rule (fast < slow) a row may declare. A bad step or an empty range is refused by
        `Spec.parse` (LAD-13). Gate: EMA_CROSS's 5-201 with fast < slow gives 19,306 pairs
        {id: rungs-trawl-range-form; files: lab/spec.py, lab/variants.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_variants.py; waits: 2026-12-03; check: tests/unit/test_lab_variants.py::test_a_from_to_step_range_with_an_order_rule_expands_once}
  - [x] TRAWL, parity for big rows: a row whose variants pass 1,000 is held to the desk's engine on every golden
        series at its range's corners, its published setting and every setting its quick preset gives, in the
        20 s the test has. Rows on main keep every variant held (B2). Gate: a planted row of 20,000 variants is
        held on its corners and quick sample, and a planted corner mismatch fails
        {id: rungs-trawl-parity-sample; files: tests/unit/test_lab_variants.py; after: rungs-trawl-range-form; waits: 2026-12-03; check: tests/unit/test_lab_variants.py::test_a_big_row_is_held_on_its_corners_and_quick_sample}
  - [x] TRAWL, EMA blocks: `ema_cross_over`, `ema_cross_under`, `ema_stack` (a > b > c) and `close_off_ema` (the
        close's distance from its EMA, in per cent), in `lab/block_trend.py`, fired in `lab/fast_trend.py`; the family's own tables are
        spread into `BLOCKS` and `FIRES` once, here, so later trend blocks touch only the family's files.
        Gate: each block's known answer on a hand-derived series, and fast and slow agree on the golden data
        {id: rungs-trawl-block-ema; files: lab/block_trend.py, lab/fast_trend.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_trend.py; waits: 2026-12-03; check: tests/unit/test_lab_block_trend.py::test_ema_cross_and_stack_known_answers}
  - [x] TRAWL, MACD and ADX: `macd_over_zero` and `macd_under_zero` (Appel), and the `adx_over` filter (Wilder 1978),
        held to a published worked table where a free one exists (StockCharts' ChartSchool), else a hand-derived
        case recorded. Gate: both blocks' known answers
        {id: rungs-trawl-block-macd; files: lab/block_trend.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py; after: rungs-trawl-block-ema; waits: 2026-12-03; check: tests/unit/test_lab_block_trend.py::test_macd_and_adx_known_answers}
  - [x] TRAWL, SuperTrend as a block: `supertrend_up` and `supertrend_down` on the bands `lab.published`'s reference
        script already holds, so SUPER_TREND ranges in the spec book. Gate: the block matches the desk's
        `supertrend_10_3` decisions on the golden data
        {id: rungs-trawl-block-supertrend; files: lab/block_trend.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py; after: rungs-trawl-block-macd; waits: 2026-12-03; check: tests/unit/test_lab_block_trend.py::test_the_supertrend_block_matches_the_desk_rule}
  - [x] TRAWL, CCI and Z-score: `cci_over` and `cci_under` (Lambert), and `zscore_under` and `zscore_over` (the close against
        its n-bar mean, in standard deviations), in `lab/block_oscillators.py`, fired in
        `lab/fast_oscillators.py`, the family's tables spread into `BLOCKS` and `FIRES` once, here. Gate: known answers
        {id: rungs-trawl-block-cci-z; files: lab/block_oscillators.py, lab/fast_oscillators.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_oscillators.py; waits: 2026-12-03; check: tests/unit/test_lab_block_oscillators.py::test_cci_and_zscore_known_answers}
  - [x] TRAWL, Stoch RSI, MFI and RSI over: `stoch_rsi_under` and `stoch_rsi_over` (Chande and Kroll), `mfi_under` and
        `mfi_over` (Quong and Soudack; uses volume), and `rsi_over` beside `rsi_under`. Gate: known answers
        (built #2927: `rsi_over`, `stoch_rsi_under`, `stoch_rsi_over` in both engines; #2977: `mfi_under` and `mfi_over` in both, the volumed table spread beside VOLUMED)
        {id: rungs-trawl-block-stoch-mfi; files: lab/block_oscillators.py, lab/fast_oscillators.py, lab/fast.py, tests/unit/test_lab_block_oscillators.py; after: rungs-trawl-block-cci-z; waits: 2026-12-03; check: tests/unit/test_lab_block_oscillators.py::test_stoch_rsi_mfi_and_rsi_over_known_answers}
  - [x] TRAWL, VWAP and anchored VWAP: `under_vwap` (session) and `under_avwap` anchored to the session, the week, or
        the last swing high or low (lookback n). The earnings anchor is not built: no free source of earnings
        dates (paid data after profit). Gate: known answers, and an anchor never reads a bar after its own
        {id: rungs-trawl-block-vwap; files: lab/block_vwap.py, lab/fast_vwap.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_vwap.py; waits: 2026-12-03; check: tests/unit/test_lab_block_vwap.py::test_vwap_and_avwap_anchor_known_answers}
  - [x] TRAWL, his three stops as blocks: `fixed_stop` (pct, his 3%), `support_trail` (n-bar low less pct, his 5 and
        0.5%) and `atr_ratchet` (ATR n, k times, stepping up by step times ATR, his 14, 2 and 1), walked with
        the position as the trailing stop is. Gate: each stop's exit bar on a hand-derived series
        (built and passing, #2906, but not in BLOCKS: tests/unit/test_lab_fast.py pins the fast block list. Remains: a card claiming lab/blocks.py, lab/fast.py and tests/unit/test_lab_fast.py spreads `WALKED_STOPS` into BLOCKS, floors `step` and `k` above 0)
        {id: rungs-trawl-block-stops; files: lab/block_stops.py, lab/fast_parts.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_stops.py, tests/unit/test_lab_fast.py; waits: 2026-12-03; check: tests/unit/test_lab_block_stops.py::test_each_of_his_three_stops_exits_on_its_known_bar}
  - [x] TRAWL, an exact, quick RSI (R-RUNGS-66): `_Rsi` in `lab/block_oscillators.py` exact (Decimal under the lab's
        arithmetic, or bounded fractions), held to its known answers, and `lab/fast_oscillators.py` calling an exact tie
        at whole prices (`jumpy 10`'s 7-bar RSI is exactly 50), so an RSI row's variants fit the variants test's time.
        Gate: the RSI hits its known answers and ties exactly (coordinator 628: R-RUNGS-66 had no box, so READY could not hand it)
        {id: rungs-rsi-exact; files: lab/block_oscillators.py, lab/fast_oscillators.py, tests/unit/test_lab_block_oscillators.py; waits: 2026-12-03; check: tests/unit/test_lab_block_oscillators.py::test_the_rsi_is_exact_at_its_known_answers_and_ties}
  - [x] TRAWL, the desk engine quicker per bar (#3272's request, coordinator 657): `SpecRule.step` in `lab/spec.py`
        builds a dict each bar (35% of the variants test) and the exact `_Rsi.add` in `lab/block_oscillators.py` grows a
        digit a bar (37%), so RSI_MOMENTUM_EMA's 405 variants cannot fit the variants test's 80 s. Same answers, exactly:
        no golden, known-answer or parity test edited, the RSI kept exact (bounded fractions or a rounding the known
        answers pin). Gate: stepping a bar rebuilds no per-bar state and the RSI's numbers stay bounded in size, counted,
        never timed (a wall clock is load-sensitive); then rungs-trawl-rows-trend adds its sixth row
        (coordinator 686, Sat 5 Dec 07:1x: #3288 met the old check, the engine's half; the RSI's bounded numbers, exact or loud in every decision, Stoch RSI's equal window included, are now the check)
        {id: rungs-desk-step-quick; files: lab/spec.py, lab/block_oscillators.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_the_rsi_stays_bounded_in_size_and_sure_of_every_decision}
  - [x] TRAWL, an RSI row's entry and exit share one RSI (coordinator 704, Sat 5 Dec 08:5x: rungs-trawl-rows-trend's
        run 07:48-08:12, after #3315 landed, built RSI_MOMENTUM_EMA and its six-row check passing, but the variants
        test took 111 s of its 80 on the PC, most of it in the RSI, computed twice per setting, once to buy and once to
        sell; its branch lane/rungs-1205-074848-s2 holds the row). Same answers exactly: no golden, known-answer or
        parity test edited, no range of his cut to fit a clock. Gate: a rule whose entry and exit read the same RSI
        length on one line computes that RSI once per bar, counted, never timed
        {id: rungs-rsi-shared; files: lab/spec.py, lab/block_oscillators.py, lab/block_trend.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_block_trend.py; after: rungs-desk-step-quick; check: tests/unit/test_lab_spec.py::test_an_rsi_rules_entry_and_exit_compute_one_rsi_per_bar}
  - [x] TRAWL, his trend rows (EMA_CROSS landed, #2992; TRIPLE_EMA_STACK and PRICE_VS_EMA_VS_TIME landed with their two blocks, #3188; RSI_TREND_50 landed, #3261, and EMA_PULLBACK_RECLAIM, #3272 at step 40, 135 trials, published 165/45: five of six trade their cases, `test_his_trend_rows_trade_their_cases`; RSI_MOMENTUM_EMA landed, #3351, at 135 trials with its RSI length fixed at Wilder's 14 (Remains: range it 7 to 21 once one RSI variant costs the variants test less, `_Rsi.add`), and `test_his_six_trend_rows_trade_their_cases` over all six; the other five waited on blocks: a stack-broken exit, a close-reclaims-EMA entry, an RSI at-or-under filter, RSI-cross entry and exit, a close-under-EMA stop, a single-EMA filter; proposed card rungs-trawl-block-trend2): EMA_CROSS, TRIPLE_EMA_STACK, EMA_PULLBACK_RECLAIM, RSI_TREND_50, RSI_MOMENTUM_EMA and
        PRICE_VS_EMA_VS_TIME, at his ranges in from-to-step form, source "the operator's backtest spec, 29 Nov",
        each with a hand-derived case. Gate: the six rows parse and trade their cases
        (coordinator 580, 4 Dec: set aside after 2 endings BLOCKED on lab/fast_trend.py; it is RUNGS', 114 lines, no open box
        claims it, its test is test_lab_block_trend.py, already claimed: claimed)
        (coordinator 643, 5 Dec: its check passed over the three landed rows, so the runner called it met and never handed it (02:37); the check is now the six-row test)
        (coordinator 704, 5 Dec: set aside BLOCKED on lab/block_oscillators.py, the variants test 111 s of 80 with the sixth row; now after rungs-rsi-shared)
        {id: rungs-trawl-rows-trend; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/block_trend.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py; after: rungs-trawl-block-stoch-mfi, rungs-trawl-parity-sample, rungs-rsi-exact, rungs-desk-step-quick, rungs-rsi-shared; check: tests/unit/test_lab_catalogue.py::test_his_six_trend_rows_trade_their_cases}
  - [x] TRAWL, his breakout rows at his ranges: DONCHIAN_BREAKOUT (n_hi 10-80, n_lo 8-80, an EMA filter),
        KELTNER_BREAKOUT, BB_SQUEEZE_BREAKOUT and SUPER_TREND, beside the published rows, never replacing them.
        Gate: the four rows parse and trade their cases
        (#3356: DONCHIAN_BREAKOUT and BB_SQUEEZE_BREAKOUT landed, the latter at k 2 only. Remains: SUPER_TREND needs `lab/fast_trend.py`'s `_supertrend` sure of its bands at 14/2.5 on the golden 'jumpy' series; KELTNER_BREAKOUT needs a block in `lab/block_bands.py` with its fast twin; BB_SQUEEZE_BREAKOUT's k needs a `k` on `close_over_band_after_squeeze`)
        (coordinator 801, 7 Dec: the old check passed on the two landed rows, so the runner called it met at 19:02; the check now asks all four)
        Claim widened (coordinator 807, 7 Dec 22:1x): its 21:50 run ended BLOCKED on lab/block_trend.py, lab/blocks.py and
        lab/fast_bands.py (Keltner joins the named indicators and their fast twins; the squeeze's band width lives in blocks
        and fast_bands); its session asked for exactly these (pattern 21).
        {id: rungs-trawl-rows-breakout; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/block_bands.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py, lab/block_trend.py, lab/blocks.py, lab/fast_bands.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_variants.py; after: rungs-trawl-block-supertrend, rungs-trawl-rows-trend; check: tests/unit/test_lab_catalogue.py::test_his_four_breakout_rows_trade_their_cases}
  - [x] His CCI-over buy and close-back-over-the-EMA sell, in half per cent steps (coordinator 821, Tue 8 Dec 06:4x;
        RUNGS-20261208T050729 ended BLOCKED on these files): #3639 landed MACD_ZERO_CROSS and CCI_MEAN_REVERT, but
        CCI_TREND needs a CCI-over-its-level BUY (the block holds it as a sell only) and EMA_DISTANCE_REVERT needs a SELL
        when the close is back over its moving average, with the distance setting taking his 0.5% and 1.5% (it takes whole
        per cents now). The blocks only; the rows stay rungs-trawl-rows-macd-cci's. Model: sonnet. Gate, written first:
        a planted line crosses its CCI level up and buys; a close back over its EMA sells; a 0.5% distance is accepted
        {id: rungs-cci-over-ema-back; files: lab/block_oscillators.py, lab/block_trend.py, tests/unit/test_lab_block_oscillators.py, tests/unit/test_lab_block_trend.py, lab/fast_trend.py, lab/fast_oscillators.py; check: tests/unit/test_lab_block_trend.py::test_a_close_back_over_its_ema_sells_at_a_half_per_cent_distance}
  - [x] TRAWL, his MACD, CCI and distance rows: MACD_ZERO_CROSS, CCI_TREND, CCI_MEAN_REVERT and EMA_DISTANCE_REVERT.
        Gate: the four rows parse and trade their cases
        {id: rungs-trawl-rows-macd-cci; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; after: rungs-trawl-rows-breakout, rungs-cci-over-ema-back; check: tests/unit/test_lab_catalogue.py::test_his_macd_and_cci_rows_trade_their_cases}
  - [x] TRAWL, his mean-revert rows: RSI_MEAN_REVERT, RSI_RANGE_GRID, BBANDS_MEAN_REVERT, Z_SCORE_MEAN_REVERT,
        STOCH_RSI_MEAN_REVERT, WILLIAMS_R_MEAN_REVERT and MFI_MEAN_REVERT. Gate: the seven rows parse and trade
        their cases
        {id: rungs-trawl-rows-revert; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; after: rungs-trawl-rows-macd-cci; check: tests/unit/test_lab_catalogue.py::test_his_mean_revert_rows_trade_their_cases}
  - [x] TRAWL, his anchored VWAP rows on daily bars: AVWAP_MEAN_REVERT anchored to the week and to the last swing high
        and low, with a sell when the close is back at or over the VWAP and his distance 0.2% to 2% (tried at 0.2%, 1%
        and 2%). Gate: the rows parse and trade their cases.
        RE-CUT (coordinator, Wed 9 Dec 01:xx; two endings, the last RUNGS-20261208T154049 BLOCKED on `lab/rulebook.py`,
        GRID's): the session-anchored rows are intraday only, and every daily job reads the book's rows through the
        rulebook, so they moved to the box below, which waits on GRID; these daily rows fit this box's files alone
        {id: rungs-trawl-rows-vwap; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/spec.py, tests/unit/test_lab_spec.py, lab/block_vwap.py, lab/fast_vwap.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_variants.py; after: rungs-trawl-block-vwap, rungs-trawl-rows-revert; check: tests/unit/test_lab_catalogue.py::test_his_vwap_rows_trade_their_cases}
  - [ ] TRAWL, his session VWAP rows, intraday only: VWAP_MEAN_REVERT and AVWAP_MEAN_REVERT anchored to the session.
        A row names its span, its rule declares that bar (`SpecRule.declared`), and a daily span is refused, so the
        rulebook's one daily door (R-RUNGS-71) never hands it to a daily job. Gate: the rows trade their intraday cases
        and a daily span is refused
        {id: rungs-trawl-rows-vwap-session; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/spec.py, tests/unit/test_lab_spec.py; after: rungs-trawl-rows-vwap, grid-one-daily-door; check: tests/unit/test_lab_catalogue.py::test_his_session_vwap_rows_trade_intraday_and_a_daily_span_is_refused}
  - [x] TRAWL, a spec of 3 to 5 filters: a row may name `filters = [...]`, all of which must hold, so INDICATOR_COMBO
        is a row like any other. A single `filter` reads as before. Gate: a three-filter row buys only when all three hold
        {id: rungs-trawl-combo-spec; files: lab/spec.py, tests/unit/test_lab_spec.py; after: rungs-trawl-range-form; waits: 2026-12-03; check: tests/unit/test_lab_spec.py::test_a_row_of_three_filters_buys_only_when_all_hold}
  - [x] TRAWL, MTF_BUYSELL_COMBO: a 1h row may filter on the daily EMA (9, 21 or 50) of the last daily bar closed
        before the hour, never the day's own. Its 42 combinations are daily buy against 1h sell (EMA21, EMA50,
        RSI14) (B3). Gate: a future-blind test, the hour's decision the same with and without that day's close
        (#2957 built `over_daily_ema`, the filter and its future-blind gate, in both engines. Remains: the MTF_BUYSELL_COMBO row (rows with
        `filter = "over_daily_ema"`, n in [9, 21, 50], against 1h `close_under_ema` n in [21, 50] and `rsi_over` n 14); a card claiming
        lab/catalogue.toml and tests/unit/test_lab_catalogue.py, after rungs-trawl-bars-span; his 42 does not divide into 3 x 3, take the RSI sell levels from the ranges sheet)
        {id: rungs-trawl-mtf; files: lab/block_daily.py, lab/blocks.py, lab/fast.py, lab/catalogue.toml, tests/unit/test_lab_block_daily.py; after: rungs-trawl-bars-span, rungs-trawl-block-ema; waits: 2026-12-03; check: tests/unit/test_lab_block_daily.py::test_an_hour_never_reads_its_own_days_close}
  - [x] TRAWL into the ladder: a ladder set TRAWL reads `trawl-winners.json`. Each winner goes through every rung with
        its trial count carried from the trawl, so its luck bar is the trawl's, never one (B6, LAD-12). Gate: a
        fixture winner enters the set with its family's full trial count
        {id: rungs-trawl-ladder-set; files: lab/ladder_set_trawl.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_set_trawl.py; after: grid-trawl-board; waits: 2026-12-03; check: tests/unit/test_lab_ladder_set_trawl.py::test_a_trawl_winner_enters_the_ladder_with_its_trial_count}
- [x] **HAND SIGNALS, the levels** (his Thu 3 Dec: "manual buy/sell/tp1/tp2/tp3 telegram signals"; Phase 6's
      first box; B6): `lab/hand_signals.py`, pure, READ-ONLY (it imports no broker, order, book or placing module).
      For each line of `universe.WATCHLIST` and each of his three trend rules (supertrend_10_3, breakout_20_10,
      trend_50_200: `strategy.decide` on its daily bars; no rule is picked as "best" until one passes the ladder),
      the events of the NEWEST bar only: BUY (entry = that close; stop = entry less 2 x `stop_rules.atr`, R = entry
      less stop; TP1, TP2, TP3 = entry plus 1R, 2R, 3R), then while the rule still holds, TP1/TP2/TP3 or STOP when a
      bar's high or low first reaches it (his 3 Dec: the stop then trails as a chandelier, highest high since entry
      less 3 x ATR(22), never down; built 3 Dec, `stop_rules.atr` given its window), and SELL when the rule exits. Each event is named `hand <line> <rule>
      <entry day> <event>`, so `messenger.send`'s record tells it once (one per line, rule and bar), and its words
      name the rule, timeframe, entry, stop and TPs and end "machinery, unjudged: not advice". Gate, written first:
      a fixture line's BUY bar gives its levels to the penny, a later bar over TP2 gives TP1 and TP2 once, and no
      event of an older bar is said
      {id: rungs-hand-levels; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py, lab/stop_rules.py, manifest/rungs.toml; check: tests/unit/test_lab_hand_signals.py::test_a_buy_names_its_stop_and_three_targets_by_its_atr}
- [x] **HAND SIGNALS, the door**: `python -m lab.hand_signals <records> <data home>` reads each WATCHLIST line's
      daily bars from market_history.db through `bars.daily` (`history_bars.database`) and sends each event through
      `messenger.send` with `messenger.telegram` (no change to desk/messenger.py, at its cap); a line the database
      lacks is named in one line of its words, never stops the rest (pattern 20); its words say lines read, events
      sent, lines missing. Runner ops (outside this repository): a `daily.py` job `hand-signals`, WEEKDAYS every
      3600 s 08:00-22:00 with the session environment's Telegram keys; the record makes the hourly reruns silent.
      Gate: a fixture database of two lines, one lacking, sends the one line's events once over two runs
      {id: rungs-hand-door; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-levels; check: tests/unit/test_lab_hand_signals.py::test_two_runs_send_each_event_once_and_name_a_missing_line}
- [x] **HAND SIGNALS, one rule a line, measured** (his 3 Dec ask: "we need a strategy for each ticker ... i need
      this for all the tickers"; B2, B4, B6; not a ladder promotion, it trades nothing): `lab/hand_choice.py`
      judges each hand rule on each WATCHLIST line through the ladder's own cell, first rung and folds (the desk's
      costs, `folds.judge`), walking forward: at each fold the rule best IN-SAMPLE is chosen and judged on the fold
      it never saw. A line's rule is the newest fold's choice; its words carry the out-of-sample mean gain after
      costs, trades, the worst fold, and the rules tried with the luck rung's corrected chance (`luck.correct`). A
      line whose choices lose out of sample after costs gets NO rule ("no rule earns its costs on <line>").
      `python -m lab.hand_choice <data home> <out>` writes it whole, once a week, with its code version, each
      line's data version and a run id. Gate, written first: of two fixture lines, one names the rule that won
      in-sample with its out-of-sample figure, the other no rule; and the choice made at T is the same with and
      without bars after T
      {id: rungs-hand-choice; files: lab/hand_choice.py, tests/unit/test_lab_hand_choice.py; after: rungs-hand-door; check: tests/unit/test_lab_hand_choice.py::test_a_line_takes_its_in_sample_winner_and_a_losing_line_takes_none}
- [x] **HAND SIGNALS, said by the chosen rule only**: `lab/hand_signals.py` reads the choice file, so each line's
      events come only from its chosen rule, naming it and its out-of-sample figure, still ending "machinery,
      unjudged: not advice"; a line with no rule says no BUY. Gate: a fixture choice of one rule silences the others
      {id: rungs-hand-choice-door; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-choice, rungs-hand-door; check: tests/unit/test_lab_hand_signals.py::test_a_line_is_told_only_its_chosen_rules_events}
- [x] **HAND SIGNALS, the hour**: the same rules and levels on each WATCHLIST line's 1h bars, as the trawl reads
      spans, so a day like 3ANT's +43% is seen inside the day; the words say "1h". Gate: an hour's BUY uses only
      bars closed by that hour (B3, future-blind)
      {id: rungs-hand-hour; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-door, rungs-trawl-bars-span; check: tests/unit/test_lab_hand_signals.py::test_an_hours_signal_never_reads_a_later_bar}
- [x] **HAND SIGNALS, the 9/21 cross** (his 3 Dec ask: "add the 9/21 EMA cross as a fourth rule"): the hand
      signals say the desk's 9/21 exponential cross (`ema_9_21`, declared in the desk's strategy list beside his three,
      its source already named in the zoo's list, which has traded it one share as a MACHINERY TEST since 21 Nov)
      as a fourth rule: BUY on the close where the 9-day average first closes over the 21-day, SELL where it closes
      under, closed bars only, with the same stop and targets. Gate, written first: a fixture line whose 9-day
      average crosses its 21-day on a known bar gives BUY on that bar's close and none a bar earlier
      {id: rungs-hand-ema; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-door; check: tests/unit/test_lab_hand_signals.py::test_the_9_21_cross_buys_on_the_close_it_crosses_and_not_before}
- [x] **HAND SIGNALS, said short** (his Fri 4 Dec 09:0x, O222: the hand-signal Telegram "needs to be compact and less
      wordy"; he read 'bought' as an order placed). Each event is at most three short lines, e.g.
      "🟡 VUAG buy signal £110.60 (Thu 16:00 1h bar)" / "stop £109.89 · targets 111.31 / 112.02 / 112.74" /
      "rule breakout 20/10 · NOT proven (luck 0.48) · paper test, don't trade". The word 'bought' never appears; the
      bar's day and time, so its age, always does; the walk and fold detail stays in the record, not the phone
      message. Read-only as before (it places nothing). Gate, written first: the named check, failing on a fourth
      line, on 'bought', and on a message with no bar moment
      {id: rungs-hand-short; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_signal_says_itself_in_three_short_lines_with_its_bar_moment}
- [x] **HAND SIGNALS, one message a round, one line a ticker** (O239, his Fri 4 Dec 13:2x "option c." and "remove the
      3x"; supersedes rungs-hand-short's three-line form): each round sends ONE message, first line "🧪 Signals HH:MM"
      (🧪 = not proven, a paper test), then one line per ticker, exactly "<ACTION> <TICKER> <price>", e.g. "BUY  3LGO £69.42",
      "SELL 3AMD £1.73", "TP1  IUSU £8.54": no stop, no targets, no rule name, no 'zoo', no bar date, no leverage mark. A ticker
      fired by several rules appears once; SELL wins over BUY. Read-only as before. Gate, written first: a round with three
      rules firing on one ticker and a buy and a sell on another sends one message, one line each, matching the pattern,
      with no 'stop', 'targets', 'zoo', 'bar' or 'Nx' token
      {id: rungs-hand-one-message; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_round_sends_one_message_one_line_per_ticker_sell_winning}
- [x] Four copied bodies in the rungs lane merged into one each (coordinator 523, 4 Dec; runner health BREACH; A1.3):
      lab/block_box.py's _raise_stop and _forming imported from the money lane's breakout module (kept there by
      money-copied-bodies); lab/hand_choice.py's two equal mean; lab/intraday.py's _register (= lab/scalping.py's);
      lab/promotion.py's rule and strategy. Behaviour unchanged, the contract tests already covering it. Gate, written first: a
      test that no two of these modules share one function body (the ratchet then holds the lower count)
      {id: rungs-copied-bodies; files: lab/block_box.py, lab/hand_choice.py, lab/intraday.py, lab/scalping.py, lab/promotion.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_hand_choice.py, tests/unit/test_lab_intraday.py, tests/unit/test_lab_scalping.py, tests/unit/test_lab_promotion.py; after: money-copied-bodies; check: tests/unit/test_lab_blocks.py::test_no_two_rungs_functions_share_one_body}
- [x] **The zoo's rules tell him their signals by hand** (O232 (b), his 4 Dec 11:4x, "i need the list of zoo strategies to
      provide me with buy/sell signals that i can use manually"): each zoo rule's buy or sell on a WATCHLIST line is told in
      the one-line form (O239), labelled not proven, also on a line with no chosen rule (21 of 23 at 10:03 had none). Read-only:
      it places nothing. Gate, written first: a planted zoo buy on a watched line with no chosen rule reaches the message
      {id: rungs-zoo-hand-signals; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-one-message; check: tests/unit/test_lab_hand_signals.py::test_a_zoo_buy_on_a_watched_line_with_no_chosen_rule_reaches_the_message}
- [x] **The ladder's tests hold at his pot of 234,000 as at 10,000** (O245, coordinator 560, 4 Dec; for paper-capital-234k,
      his 11:5x ruling): with the desk's one CAPITAL at 234,000 eight lab test files fail and all pass at 10,000: a fixture
      that prices a share 999x to exceed 'the room of 2000 pounds' (a fifth of the old pot) fits a fifth of 234,000; the
      golden, known-answer, liquidity, basket, spec and verdict tests size on the pot. Each fixture derives its figure from
      the capital it is given, so it still tests what it tested (a dear share stays dearer than a fifth: intent kept, never
      loosened); a golden figure pins its own capital, or is re-pinned with its reason in DECISIONS (B5). Gate, written
      first: the eight files pass with CAPITAL planted at 234,000, and a share dearer than a fifth of it is refused
      {id: rungs-capital-any; files: tests/unit/test_lab_ladder.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_spec.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_rung_known_answer.py, tests/unit/test_lab_rung_known_answer_noise.py, tests/unit/test_lab_rung_liquidity.py, tests/unit/test_lab_verdict.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_a_share_dearer_than_a_fifth_of_his_pot_is_refused_by_the_desks_sizing}
- [ ] **The ladder's tests hold with SPY and QQQ out of LINES** (DATA's request 64 of 22 Nov in STATUS, #1634;
      coordinator 551): test_lab_ladder.py counts and picks from LINES (its PUBLISHED x LINES count, its named lines), as
      do the known-answer and EPON ladder tests; SPY and QQQ leave LINES for lines.REFERENCE, so each reads them from
      REFERENCE and counts only traded lines. Gate, written first: the ladder tests pass with SPY and QQQ absent from LINES
      Claim widened (coordinator 718, 5 Dec 15:4x): its 14:17 run ended BLOCKED on lab/ladder_parts.py, outside its claim (pattern 21).
      Cut (coordinator 803, 7 Dec 21:5x; GOAL BROKEN 20:31 'a lesson repeats: RUNGS 19:57 names pattern 12'): its runs
      ended BLOCKED twice, each on a file outside its claim (lab/ladder_parts.py 5 Dec, then lab/reproduce.py, lab/ladder.py,
      lab/ladder_table.py, lab/ladder_set_epon.py, lab/power.py at 19:57). The mechanism (pattern 8): one fact, 'the line
      a symbol names', is looked up in `LINES` in seven lab files (`next(... for ... in LINES if ...symbol == ...)`), so
      each leaves with SPY. One home first, then its callers in pairs, then this box's own check. lab/ladder.py:205 is the
      hub's own copy: an operator seat moves it (no lane names the hub). desk/simcity_incidents.py's copies are MONEY's,
      for data-isa-twins. Model: opus.
  - [x] One home for the line a symbol names: `market.line_for(symbol)` reads `LINES`, then `lines.REFERENCE`, and refuses
      a symbol in neither, naming it.
      {id: rungs-line-for; files: lab/market.py, tests/unit/test_lab_market.py; check: tests/unit/test_lab_market.py::test_a_symbol_out_of_lines_is_found_among_the_reference_lines}
  - [x] The pre-flight and the cell's parts find their market and proxy through `market.line_for`.
      Its two BLOCKED endings asked FAILURE_PATTERNS to name lab/ladder_preflight.py for the churn guard; #3659 did
      (coordinator 831, 8 Dec), so it is offered again as it stands.
      {id: rungs-line-for-parts; after: rungs-line-for; files: lab/ladder_parts.py, lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py; check: tests/unit/test_lab_ladder_preflight.py::test_the_preflight_finds_a_market_held_only_among_the_reference_lines}
  - [x] EPON's set and the table find their market through `market.line_for`.
      {id: rungs-line-for-sets; after: rungs-line-for; files: lab/ladder_table.py, lab/ladder_set_epon.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_epon_and_its_table_find_a_market_held_only_among_the_reference_lines}
  - [x] The power study and the reproductions find SPY through `market.line_for`.
      {id: rungs-line-for-studies; after: rungs-line-for; files: lab/power.py, lab/reproduce.py, tests/unit/test_lab_reproduce.py, lab/market.py, lab/rung.py; check: tests/unit/test_lab_reproduce.py::test_the_reproduction_finds_spy_held_only_among_the_reference_lines}
  - [ ] The ladder's own tests hold with SPY and QQQ out of LINES (this box's gate, written first).
      FREED (coordinator, Wed 9 Dec 01:xx; six endings, the last RUNGS-20261209T001054 BLOCKED on the EPON test file):
      the code is done on its kept branch lane/rungs-1209-001040-s1 (`lab/ladder.py`'s market read through
      `market.line_for`, inside the lane's wall since O403 R2, and this gate, seen red first; blind review APPROVE on the
      diff). Its three ships were refused by one test alone, the real-desk EPON run
      (`test_every_eponymous_file_of_the_real_desk_gives_a_rule_a_cell_and_a_first_rung_answer`): 211 and 228 s on the
      loaded PC against BUDGET's 200 s ceiling, 75 s on GitHub (main run 48199261791), 86 s alone. Its file is this
      box's, so this box cuts it, as the ceiling says ('cut it, never raise it'): the test asks each rule for a cell and
      a first-rung answer, so judge it on less (a shorter planted span, say), every assertion kept, until it runs in
      at most half its 86 s alone. Then commit the kept branch with the cut and ship; nothing else changes.
      {id: rungs-reference-lines; after: rungs-line-for-parts, rungs-line-for-sets, rungs-line-for-studies; files: tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_known_answer.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder.py::test_the_ladder_tests_hold_with_spy_and_qqq_out_of_lines}
- [x] **A pre-registered family is charged only its own trials** (O231 (2), coordinator 545, 4 Dec; canon B6): a family
      of at most ten rules registered before any run is corrected for luck by its own trial count, never the whole
      register's. Gate, written first: a family of six beside a register of 400 is charged six
      {id: rungs-family-own-trials; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_preregistered_family_counts_only_its_own_trials}

- [x] **EPON runs in two hours, not five** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): "do this as a top priority. can the ladder test run in parallel at all?". The pool already runs workers in parallel
      (cores less two, fewer when free memory is short), so the 03:05-07:59 run of 4 Dec was bound elsewhere. Measure
      first from that run (cells, seconds a cell, workers used, memory, the 1.2 GB EPON.jsonl re-read whole, pattern
      26), then fix the largest cause at its source: a run reads its earlier verdicts once, by key, never the whole
      file; a cell whose key is unchanged is never run again. Lands only when no EPON run is going. Gate: a planted
      verdict file is read once by key, and an unchanged cell is not re-run
      (coordinator 668, Sat 5 Dec 05:4x: `after: rungs-epon-first` dropped. EPON waits on MONEY's chain, so no EPON run is going (job-ladder.hold) and the speed-up lands before the run it speeds, never after it; measured from the 4 Dec 03:05-07:59 run. RUNGS had 0 READY of 7, every other box behind a real after)
      {id: rungs-epon-two-hours; files: lab/ladder_pool.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_run_reads_its_verdicts_once_by_key_and_skips_unchanged_cells}
- [x] **EPON's pre-flight answers in seconds** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): "rehearse it every time a card is done ... make the rehearsal checks take seconds". One call says whether the EPON
      set would start on main now (the gate's open boxes, every input line held over its window, no hole, the pool
      importable), naming each refusal, without running a cell; the runner calls it at each landing. Gate: a planted
      gap and a planted open box are each named, and no cell runs
      Built (#3152); ticked by coordinator 580: its check passes on main 19:2x; the runner's call at each landing is runner-epon-watch
      {id: rungs-epon-preflight-seconds; files: lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py; check: tests/unit/test_lab_ladder_preflight.py::test_the_epon_preflight_names_each_refusal_without_running_a_cell}
- [x] **A ladder run says how many cells it plans, so the phone can say how far EPON is** (coordinator 727, O307):
      at its start a ladder run writes its planned cell count beside its results (one line: run id, sha, cells
      planned), so the runner's watch reads cells written against cells planned and an ETA, never a guess. Waits for
      the running EPON to end (a lab/ landing does not end it, but no change to the run it is judging). Model: sonnet.
      {id: rungs-epon-planned-cells; files: lab/ladder_set_epon.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_a_ladder_run_writes_its_planned_cells_at_its_start}

**The rung audit** (his Sat 5 Dec 21:5x via chat 506: "investigate why epon returned no winners. check if the rungs are faulty ... if not then fix"; a bold line, never a heading: a lane's book ends at its next `##`, so a `####` here hid these 12 boxes from the runner and test_lanes, O314 735).
Each box below is one defect a blind Opus audit found, with its evidence in the audit reports (side-session-notes of
chat 506, `audit-*.md`). Each builder writes the named test first and sees it fail, then fixes at the source; an Opus
blind review for each (A6.6, the ladder). The first two come first: EPON wrote 33,703 one-line rows and no basket
row, and his ruling (R-RUNNER-225 easing 2) says the pooled basket is what is judged.
- [x] **A rule's basket is judged as soon as its lines are, not only when the whole set ends** (O314 headline):
      `ladder_table.publish` judges baskets only once every cell of the set is kept, so EPON, ended by hand after
      20 of ~30 rules, judged no basket at all and its "0 PASS" counts lines, which decide nothing. A cut-short run
      still writes the basket row of each rule whose lines are all judged. Model: sonnet.
      {id: rungs-basket-each-rule; files: lab/ladder_table.py, tests/unit/test_lab_basket.py; check: tests/unit/test_lab_basket.py::test_a_rule_whose_lines_are_all_judged_gets_its_basket_row_though_the_set_is_cut_short}
- [x] **The basket is handed the rungs its pooled trades can answer** (O215, O314): a basket row carries
      `basket.NONE_HANDED`, every rung but the first, the deflated bar and the retail grade unrun, so the unit his
      ruling judges skips folds, market, stress, costs and the rest. Hand it each rung that reads pooled trades.
      Model: sonnet.
      {id: rungs-basket-handed; files: lab/basket.py, lab/ladder_table.py, tests/unit/test_lab_basket.py; after: rungs-basket-each-rule; check: tests/unit/test_lab_basket.py::test_a_basket_is_handed_every_rung_its_pooled_trades_can_answer}
- [x] **A rule's family counts its looks, not its folds or its windows twice** (O314; B6 "the trials it was
      picked from"): the family register counts old "fold n of 2" entries (about 2,130 a rule) though a fold is
      no trial (his 15 Nov), counts a line asked under two windows as two looks, and an unreachable fallback can
      charge the whole register labelled as the family; `among` is required. Model: sonnet.
      {id: rungs-family-true-looks; files: lab/trials.py, lab/verdict.py, tests/unit/test_lab_trials.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_trials.py::test_a_fold_is_never_a_trial_of_its_rules_family}
- [x] **The market rung reads the window its pre-flight checked, and doubts before it fails** (O314): the
      pre-flight checks the market to the market's own last bar, the rung reads to the line's last bar, so a market
      one session short passes the pre-flight and every cell FAULTs (734 SPY rows of 13 Nov); and a result near
      nothing is FAIL with no DOUBT band, against `rung.band` (5,380 rows). Model: sonnet.
      Widened by coordinator 753 (Sun 6 Dec 10:2x): its 10:01 run ended BLOCKED, the window check is shared with
      the hand-choice tool (two of its tests) and the DOUBT band reddens one ladder test; both now claimed.
      {id: rungs-market-one-window; files: lab/market.py, lab/ladder_preflight.py, tests/unit/test_lab_market.py, tests/unit/test_lab_ladder_preflight.py, lab/hand_choice.py, tests/unit/test_lab_hand_choice.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_market.py::test_a_market_one_session_short_is_refused_by_the_preflight_never_faulted_in_the_cell}
- [x] **One line's missing input faults that line, never the rule's folds** (O314, pattern 20): one missing pound
      rate (2007-04-19) faulted 4,945 cells of six rules. Landed #3431; its year-end clause split to the box below
      by coordinator 756 (Sun 6 Dec 12:2x). Model: sonnet.
      {id: rungs-folds-own-line; files: lab/folds.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_one_lines_missing_rate_faults_that_line_never_the_rules_folds}
- [x] **A trade held over New Year is never sold on paper at 31 December** (O314; the remains of #3431): a trade
      open on 1 January is sold on paper at 31 December with sale costs, so a long-held rule pays a round trip a
      year it never made; the docstring's bar is not the code's. Each line is judged once over its whole window, its
      daily marks split by calendar year, the sale's costs on its real day (#3431's option (c)). Not in EPON's
      hold: the error only over-charges costs, so it can never pass a false edge (coordinator 756). Model: sonnet.
      {id: rungs-folds-year-end; files: lab/folds.py, tests/unit/test_lab_folds.py, tests/unit/test_lab_folds_pooled.py, tests/unit/test_lab_rung_golden.py; after: rungs-basket-handed, rungs-market-one-window; check: tests/unit/test_lab_folds_pooled.py::test_a_trade_held_over_new_year_pays_its_sale_costs_once}
- [ ] **The stress rung can fail a trade** (O314): a line's whole position is a fifth of capital, the size of the
      limit, so no single gap can breach it, the gap loss is the same 2-3% whatever the line's leverage (a 3x line
      312, VUSA 318), and a line with every episode untested passes on the gap alone (629 rows). Model: sonnet.
      REST (#3419 landed the THIN half; coordinator 797, 7 Dec): the limit's denominator, capital / holdings in `lab/stress.py`
      `judge`, so a line's gap past its own share can fail; the golden stress row moves, its plain-English reason in DECISIONS (B5).
      Built as #3533 (coordinator 8 Dec: `lab/stress.py` named in pattern 14, so the churn guard passes): it merges main and
      takes its own option (b), the desk's decision by his 'the capital it is given': a night's loss counts only below the
      trade's cost, never open profit given back, so the ladder's planted-edge test (O326) stays INCUBATE, unchanged.
      {id: rungs-stress-bites; files: lab/stress.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; after: rungs-regime-graded; check: tests/unit/test_lab_stress.py::test_the_gap_limit_is_capital_over_holdings_so_a_gap_past_a_lines_share_fails}
- [x] **A shuffle never run is not a FAIL** (O314): a trial under two trades reads share 1 and is labelled FAIL,
      and the cell takes its lowest hard answer, so 3,182 THIN cells became FAIL; a THIN trial is graded at all; the
      'not run' branch is dead while EASED. Model: sonnet.
      {id: rungs-shuffle-thin; files: lab/shuffle.py, lab/verdict.py, tests/unit/test_lab_shuffle.py; after: rungs-family-true-looks, rungs-basket-handed, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_shuffle.py::test_a_trial_under_two_trades_is_thin_never_a_shuffled_fail}
- [x] **The costs rung answers by its own multiple, and the CI rung says what it skipped** (O314): costs copies the
      first rung's FAIL while its text says the edge holds to 2x or more (5,362 rows); under 600 days CI skips the
      block redraw and its PASS does not say so. Model: haiku.
      {id: rungs-costs-own-answer; files: lab/rung_costs.py, lab/rung_ci.py, tests/unit/test_lab_rung_costs.py, tests/unit/test_lab_rung_ci.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_rung_costs.py::test_costs_answers_by_its_own_multiple_never_the_first_rungs}
- [x] **CPCV claims only what it measures, and purges per split** (O314): no choice is made among trials, so its
      "probability of overfitting" is blind to selection (52% of noise cells picked as first-rung passes pass it);
      luck and deflated already correct for selection (B6), so name it stretch consistency, one claim fewer, and purge
      a trade only where its split cuts it (7.8% of trades thrown away today). Model: sonnet.
      REST (#3428 landed the purge per split; coordinator 797, 7 Dec): name the figure stretch consistency and drop the
      'probability of overfitting' claim (`Crossed.overfit`, the reason's words, the golden cpcv reasons; the manifest line waits for its hub).
      (card factory, Tue 8 Dec: its `after:` on the stress box only ordered two edits of the golden file, and held a
      renaming behind a box the churn guard stops; the claim on the golden file orders them, so the link is gone.)
      {id: rungs-cpcv-honest; files: lab/rung_cpcv.py, tests/unit/test_lab_rung_cpcv.py, tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung_cpcv.py::test_cpcv_names_stretch_consistency_never_a_probability_of_overfitting}
- [x] **One regime rung, graded, and one regime is enough for a long-only rule** (O314): `rung_regimes` uses the raw
      window answer, not `graded` (a true t=3 edge over 60 trades fails 192 of 300 runs); the `regime` rung asks up
      and down both to pass, but breakout rules make no down-day trades (5,446 rows), against `lab/regime.py`'s own
      rule, which has no caller; its printed text contradicts its label (754 rows). One home (A1). Model: sonnet.
      {id: rungs-regime-one; files: lab/rung_regimes.py, lab/regime.py, lab/verdict.py, tests/unit/test_lab_rung_regimes.py, tests/unit/test_lab_regime.py; after: rungs-shuffle-thin, rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_rung_regimes.py::test_a_long_only_breakout_with_no_down_day_trades_is_judged_on_its_up_days}
- [x] **The windows rung graded, never failed on a raw answer** (O314; rest of rungs-regime-one, #3458): `_cut_at`
      and `Regimes.answer` in `lab/rung_regimes.py` read the two halves' raw answers, so a true t=3 edge over 60 trades
      fails 192 of 300 runs; read them through `graded` (FAIL only at -2 standard errors). The golden noise row's
      "regimes" becomes DOUBT ("first window DOUBT, second DOUBT"); its plain-English reason in DECISIONS (B5).
      (The unused regime module's deletion needs the manifest hub: not this box.) Model: sonnet; Opus blind review.
      WIDENED (coordinator 801, 7 Dec; #3477's blind review): graded alone loosens the gate, since `lab/verdict.py` keeps
      the regimes rung in `GRADED` but not in `SCORED`, so a regimes DOUBT counts nowhere and a rule that lost 1.9 errors
      in one window goes forward. The regimes DOUBT is counted on the scorecard (`SCORED`, MAX_WEAK) like the weather
      rung, a test driving a one-window edge through `gates` in `tests/unit/test_lab_verdict.py`; #3477's branch is the start.
      RE-CUT (card factory, Tue 8 Dec; closed unlanded twice, #3477, #3563): its mechanism is rungs-declared-one-answer's,
      a real row never counting a declared rung's WEAK; this box goes after it, and #3563's branch then lands as it is.
      FREED (coordinator, Wed 9 Dec 01:xx; its four endings, the last RUNGS-20261209T005318 BLOCKED on this file): #3563
      went red on the churn guard alone (`lab/rung_regimes.py` fixed a third time in ten changes: #2278, #3458, this);
      the ops PR "free the RUNGS lane after EPON" names the file in pattern 14 with its mechanism, so the guard passes.
      Start from #3563's branch (lane/rungs-1207-223236-s7), merge main, title it `fix`; nothing else changes.
      {id: rungs-regime-graded; files: lab/rung_regimes.py, tests/unit/test_lab_rung_regimes.py, tests/unit/test_lab_rung_golden.py, lab/verdict.py, tests/unit/test_lab_verdict.py, docs/DECISIONS.md; after: rungs-regime-one, rungs-declared-one-answer; check: tests/unit/test_lab_rung_regimes.py::test_a_true_edge_whose_halves_are_each_short_of_two_errors_is_doubt_never_fail}
- [x] **A plateau whose own setting is THIN answers THIN, never FAIL** (O314, LAD-06; 4,475 rows). Model: haiku.
      {id: rungs-plateau-thin-own; files: lab/plateau.py, tests/unit/test_lab_plateau.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_plateau.py::test_a_plateau_whose_own_setting_is_thin_answers_thin_never_fail}
- [x] **Fit and late count a trade still held as the first rung does** (O314; his 29 Nov MARKED OPEN): fit drops a
      held trade's days (a clone reads 0.98, not 1.00); late drops a marked-open trade a bar late, so its two sides
      judge different trades (49 vs 48). Model: haiku.
      {id: rungs-fit-late-held; files: lab/rung_fit.py, lab/rung_late.py, tests/unit/test_lab_rung_fit.py, tests/unit/test_lab_rung_late.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_rung_fit.py::test_a_clone_whose_last_trade_is_still_held_moves_1_00_with_it}
- [x] **A planted true edge passes the whole ladder and noise does not** (O326, his Sun 6 Dec 10:3x: 'how will
      you know the updated rungs logic is good?'): EPON's audit found a true edge could not pass, and no test proves
      the repaired ladder passes one (the canary counts FAULTs only). A synthetic set, one rule with a real planted
      edge on many lines (pooled basket above the bar) and one pure-noise rule, run through the ladder as EPON runs
      it: the edge reaches INCUBATE or PASS, the noise stays FAIL. Tokens on it rank with the gating five (his 10:5x).
      Model: opus, blind review. Held behind the gating boxes so it judges the repaired ladder.
      {id: rungs-planted-edge; files: tests/unit/test_lab_ladder_sets.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_ladder_sets.py::test_a_planted_edge_passes_the_whole_ladder_and_noise_does_not}
- [x] **The ladder's power curve: a known-answer test on real prices, retail-sized** (his Sun 6 Dec 17:5x via chat 506, O335:
      "inject an edge into real prices at several strengths and read the pass rate off ... i am one small retail trader ...
      make sure the tests reflect this and are not too strict ... do it right, with tests ... telegram me when done"). A ladder
      set `power` (lab/power.py, one module, registered in the lane's manifest as every new module is) judges CONTROLS through the whole ladder as EPON
      runs it, at basket level, on real bars from the research store, long-only, one fixed size at the desk's paper pot,
      Interactive Brokers' fixed pricing on, daily bars, at least 40 lines over at least 15 years. The controls: (a) an INJECTED
      EDGE, a test instrument that sees tomorrow's return and trades on a noisy copy of it, its strength CALIBRATED (not
      nominal) so the pooled basket's realised after-cost annual Sharpe reads 0.5, 0.8, 1.2 and 1.8, the realised figure printed
      beside the target; (b) DELAYED copies of the 1.2 edge (signal lagged 1, 5, 20 days: the pass rate must fall as the lag
      grows); (c) NOISE: the same rule on each line's returns shuffled within the year (vol kept, edge gone); (d) the published
      reproductions already held (Faber on the S&P total-return line, Clenow), reported, never gating. Each control is run on
      20 seeds (noise on 100). The output is one record file, `kestrel2_data/ladder/POWER.jsonl`: per control and strength, the
      share of seeds reaching INCUBATE or PASS and the FIRST rung that stopped the rest, and a closing `SET` line so the
      ladder's own messenger Telegrams him when it ends (`ladder_sets.told`). RETAIL BARS, PRE-REGISTERED in DECISIONS before
      the first run (chat 506, under his "I trust your recommendations"): Sharpe 1.2 passes at least 80% of seeds, 0.8 at least
      50%, 0.5 reported with no bar (a retail history cannot see it: said in the table), noise at most 5%. A bar that fails
      names its rung and becomes a RUNGS box for that rung, fixed at its SOURCE for the defect it names and test first: never a
      threshold tuned to hit the table (canon A2, B6: the noise bar is what stops a loosened rung), and a daily Sharpe over 2
      stays a red flag. PREMORTEM (each a test or a refusal): (1) the instrument must not leak: it lives in lab/power.py,
      is named a control, no desk/ module imports it (manifest wall), and a test shows the engine's future-blind guard still
      refuses a real strategy that reads tomorrow; (2) nominal strength is not trusted: calibrate by bisection on the same bars
      with the rungs off, the realised figure within 10% of the target or the control is refused; (3) a control run on a
      reduced fixture tells nothing about real data: the unit test uses a committed small fixture, the real run is the
      set's OUTPUT, read as evidence; (4) the lab is at 19,115 of 20,000 lines: net at most +450, so FIRST delete the lab code
      a grep proves has no caller (name it in the PR) and say the count; (5) the run takes memory: it starts only after EPON
      ends (O332 chain), never beside it. Model: opus, blind review (A6.6, the ladder).
      {id: rungs-power-curve; files: lab/power.py, lab/ladder_sets.py, tests/unit/test_lab_power.py, docs/DECISIONS.md; after: rungs-planted-edge; check: tests/unit/test_lab_power.py::test_a_sharpe_one_edge_passes_four_in_five_and_noise_one_in_twenty}
- [x] **A market hole the greenkeeper named leaves out its cells, never the whole set** (O314, pattern 20):
      #3434's blind review (found, not fixed, 4): `ladder_preflight.holed` reads only the line's own holes, so a
      named hole in the market line (SPY for a US rule) still refuses the whole EPON set; the cells whose window
      the market hole cuts are left out, each named, and the rest judged; an unnamed hole still refuses. Carded by
      coordinator 758 (Sun 6 Dec 13:3x, swarm rule: RUNGS idle, files free after #3434). Model: sonnet.
      {id: rungs-market-hole-named; files: lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py; check: tests/unit/test_lab_ladder_preflight.py::test_a_named_hole_in_the_market_leaves_out_its_cells_never_the_set}
- [x] **An idle or overrun ladder worker is a named fault that frees its memory, never a stall** (O342, his Mon 7
      Dec 08:0x 'Yes. Fix epon'): EPON stalled from 23:52 Sun with one idle 4.3 GB worker while memory read 95%,
      and on 5 Dec from 12:51 with the tree at 0 CPU (#3380: `Yielding._end` runs as a future callback, so what it
      raises is swallowed and its slot never frees). A worker idle or past its budget is ended, its group named in
      the set's table as a fault, its memory freed, and the set goes on (pattern 20); never a longer timeout. A
      planted hung worker and a planted raising end each give the set's end with the group named. A pass the runner
      suspended to yield memory to a trading job (runner 4d23ea1, O342 (3): at most one desk-day or conformance
      run) is paused, never idle: its clock stops while suspended. Model: sonnet, Opus blind review.
      #3479 (00190e91) landed half of it past a BLOCK (Opus, 10:21 7 Dec); its three blocking findings are this
      box's rest: (1) `Faulted` escapes `run()`, so the set stops and the same group faults every pass: a fresh
      pool after the kill, the set goes on, the faulted rows stamped with the fault's time; (2) 'idle' is any pool
      task ending, so a lone healthy group past 30 min is killed: a heartbeat from inside the worker, per cell;
      (3) the hung-worker test rests on timing (patience=20): a fixed clock. Each fails first, then passes.
      Done in #3491 (298813ca, 7 Dec 19:59); its check passes on main a4578e63 (GitHub run 47907852521, and the
      file's tests on the PC, 20:2x). Its review's two non-blocking points (one cell over 30 min reads idle; a fault
      row over an earlier good verdict) are carded only if they block EPON (coordinator 803).
      {id: rungs-pool-idle-worker; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_planted_hung_worker_ends_the_set_naming_its_group}

- [x] **EPON never judges a ratio-bar rule on share prices** (FAILURE_PATTERNS 14's 5 Dec twin, B3: a rule sees only the
      bars it declares; card factory 804): `ladder_epon.eponymous` drops only rules needing an argument and QUARRY rows,
      so Mansfield (no Python twin, built by `rulebook._made(spec)`) is fed the line's own prices; `spec.ratio_bars` has
      no caller. It leaves out every catalogue spec whose `reads` is not `Reads.OWN`, as `hand_choice` already refuses
      one. Gate, written first: a book with an own-bars row and a `reads = "ratio"` row lists only the first
      {id: rungs-epon-own-bars-only; files: lab/ladder_epon.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_a_row_that_reads_ratio_or_breadth_bars_is_left_out_of_epon_never_fed_share_prices}
- [x] **One home for a block's days range** (STATUS RUNGS found-not-fixed, Blocks 3 Dec; A4 one home per number; 804):
      `Param(int, 2, 400)` is written at block_stops.py, block_oscillators.py and blocks.py. `DAYS` moves into
      `lab/block_base.py`, the stops and oscillators import it (blocks.py's copy follows once holding-overnight-row101
      frees it). Gate, written first: every `"n"` param of `WALKED_STOPS` and `OSCILLATOR_BLOCKS` is `block_base.DAYS`
      {id: rungs-days-one-home; files: lab/block_base.py, lab/block_stops.py, lab/block_oscillators.py, tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_every_block_s_days_range_is_the_one_in_the_block_base}
- [x] **Two hours that finish before one round are both told** (STATUS 'Hand hours (#2960)', Phase 6 hand signals;
      804): `hand_signals.newest` keeps only the newest hour's events (`s.day == last`), so an earlier finished hour's
      BUY or STOP is lost; it keeps each finished hour's since the last round (`tell` already drops one told before).
      Gate, written first: two finished 1h bars, a BUY on the earlier, a round after the later: the message carries it
      {id: rungs-hand-two-hours; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_two_hours_finished_before_one_round_both_reach_the_message}
- [x] **The ladder's reader refuses spans under five minutes** (STATUS Blocks: `history_bars` admits 1m and 2m against its
      own '5m to 1wk', B3, LAD-13; 804): `reader` refuses a span shorter than `FIVE`, naming the spans it reads, at the
      door rather than as a cell fault later. Gate, written first: `reader(home, "1m")` raises naming 1m
      (card factory, Tue 8 Dec: never built. Its two endings, 02:09 and 03:38, were other boxes' work riding its
      slot, the trawl's rows, O363; the set-aside was not this card's. The work and the gate are unchanged.)
      {id: rungs-history-five-up; files: lab/history_bars.py, tests/unit/test_lab_history_bars.py; check: tests/unit/test_lab_history_bars.py::test_a_span_under_five_minutes_is_refused_by_the_ladders_reader}
- [x] **A folded window hands out no trials** (STATUS Variants: Folds (#2670) asks to delete `Folded.trials`; his ruling, a
      fold is never a trial, pattern 14; 804): `Folded.trials` has no caller but its own test, whose comment still calls
      each fold a trial. Both deleted (about -8 lines of lab/). Gate, written first: a `Folded` offers the luck rung no trials
      {id: rungs-folded-no-trials; files: lab/folds.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_folded_window_hands_the_luck_rung_no_trials}
- [x] **One rule is charged to one family only** (STATUS 'Families (#3081)', B6 every winner corrected for its own trials;
      804): `trials.ask` discards the register's families (`entered, _, text = _read(register)`), so two families opened
      before any trial may share a rule. It refuses a family rule another registered family holds, in the same lines
      (lab/trials.py is 405: net zero). Gate, written first: question A with [x, y], then B with [y, z]: B refused naming y
      {id: rungs-family-once; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_rule_in_one_family_is_refused_a_second_family}
- [x] **A cell whose window is too short to trade is too young, never a FAULT** (EPON publication, L20; card factory
      804): `verdict.ready` counts the line's whole history (`len(own) < MIN_BARS`), so a cell survivorship starts
      late (BE from 2026-09-21 while the store holds BE from 2018) reaches the first rung with no trade and FAULTs:
      225 of 29,698 judged EPON cells, most of the 1% a publishable table allows. It counts the bars inside
      [start, end] against MIN_BARS' year; the warm-up may come from before the window. Gate, written first: a
      planted 8-week window on a 2,000-bar line raises TooYoung, a full window is judged as before
      {id: rungs-window-too-young; files: lab/verdict.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_a_cell_whose_window_holds_too_few_bars_is_too_young_however_long_its_line}
- [x] **Faber's reproduction earns bills on cash** (rungs-epon-first's rest, R-RUNGS-57; 804): `reproduce._pound`
      holds cash at nothing (its docstring says so), but Faber's 42.24% drawdown is met with cash earning bills
      (47.53% at nothing). `Figure` gains `cash: Line | None` beside `warm`, read through the one door
      (`bills.RATE_LINE`). Gate, written first: a planted monthly rate line grows a pound out of the market by each
      month's rate
      {id: rungs-faber-cash; files: lab/reproduce.py, tests/unit/test_lab_reproduce.py; check: tests/unit/test_lab_reproduce.py::test_a_pound_out_of_the_market_earns_the_bills_rate_month_by_month}

- [x] **Faber's figure on file, on his own market** (rungs-epon-first's last piece, BT-15, R-RUNGS-37/38/56/57; card
      factory 804): `reproduce.FIGURES` holds Connors' double 7 only. Faber's `Figure` joins it word for word from
      `published_epon` ('faber_tactical': compounded 10.18%, drawdown 42.24%, about 70% invested, 1901 to 2012,
      the month's last close): the month-end line (data-sp500-month-end; Shiller's averages miss him, O398), cash earning `bills.RATE_LINE` (rungs-faber-cash), the
      tolerances fixed before any run (CAGR within 0.5 points, drawdown 3, invested 5), `Hand.AUTHOR`. Gate,
      written first: the figure is on file with those words and tolerances, and a planted monthly line meeting
      them reproduces it, one a hair outside misses
      (chat 507 8 Dec 18:0x: on the free month-end line Faber meets return 10.46 and fall 44.33 but time invested 62.7-64.5 against 70 +-5: his data was Global Financial Data, paid; paid data waits for profit, his ruling, so this box waits on him)
      {id: rungs-faber-figure; files: lab/reproduce.py, tests/unit/test_lab_reproduce.py; after: rungs-faber-cash, data-sp500-month-end; waits: operator; check: tests/unit/test_lab_reproduce.py::test_fabers_figure_is_on_file_word_for_word_and_a_planted_month_line_meets_it}

- [x] **Faber's figure handed its bills through the ladder's door** (rungs-epon-first, R-RUNGS-57; the blind
      review of #3574, finding 2): `ladder_parts._made` hands `reproduce` the market's and warm line's bars but
      none of the figure's `cash` line, so with Faber's figure on file every Faber cell's reproduction reads
      "cash line USBILL, and 0 cash bars handed". It hands `bars(f.cash)` through the same door as the market
      and the warm line. Gate, written first: a figure naming the bills line, run through `_made` with a
      planted door, is handed that line's bars and earns their rate out of the market
      Parallel (coordinator 827, 8 Dec 09:5x, chat 507's 'pieces in parallel'): its test plants its own figure naming
      the bills line, so it needs nothing of rungs-faber-figure's code and shares no file with it: no `after:`
      {id: rungs-faber-bills-door; files: lab/ladder_parts.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_ladder_parts.py::test_a_figure_naming_cash_is_handed_its_bills_bars_through_the_ladders_door}

- [x] A rule made from a catalogue row is keyed by the code that runs it, `spec.py`'s `SpecRule` class included, so an
      edit to how a row runs never serves an EPON tape made by the old code (T1, #912, #1479; card factory 8 Dec):
      lab/tape.py:58-60 builds `others` from every class in `lab.spec` that `is not mine`; every row's class is named
      `SpecRule`, so `_own_text` (tape.py:36) cuts `class SpecRule` out of spec.py's text (for `connors_double_7` the
      hashed text holds no `class SpecRule`). Root: `code_of_rule` cuts only classes named differently from its own rule's
      class. Catalogue cells are judged again once, by their key.
      {id: rungs-spec-rule-keyed; files: lab/tape.py, tests/unit/test_lab_tape.py; check: tests/unit/test_lab_tape.py::test_a_catalogue_rule_is_keyed_by_the_spec_rule_class_that_runs_it}
- [x] The ladder's results file is opened once to compact it or to read every row, not once per cell, so EPON's
      41,200-cell file compacts and tables in one pass (pattern 26, #1373, #1420; card factory 8 Dec):
      lab/ladder_kept.py:46 opens `self.path` inside the loop over every live cell in `compact`; `get` (:59) opens it on
      every call and `rows` (:63) calls `get` per cell. Root: `compact` and `rows` hold one open handle and seek it per
      offset; `get` keeps its single read.
      {id: rungs-kept-one-open; files: lab/ladder_kept.py, tests/unit/test_lab_ladder_kept.py; check: tests/unit/test_lab_ladder_kept.py::test_compacting_the_results_file_opens_it_once_whatever_the_cells}
- [x] Set 2's line names the day, code and run of the transfer study it tells, and refuses a study with no stamp, so a
      stale study is never told again as today's (STATUS RUNGS found, not fixed, Transfer #2358):
      lab/ladder_set_transfer.py:16-33 reads `rows`, `label`, `fits`, `bare` and `lines`, never `made` or `run`, though
      `transfer.dated` (transfer.py:183-189) writes them. Root: `transferred` reads the study's `made` and `run`, puts
      them in its `set TRANSFER` line, and refuses by name a file with none.
      {id: rungs-transfer-told-dated; files: lab/ladder_set_transfer.py, tests/unit/test_lab_ladder_set_transfer.py; check: tests/unit/test_lab_ladder_set_transfer.py::test_set_two_names_the_day_and_run_of_the_study_it_tells}
- [x] Set INTRADAY never starts its register of trials again while a table from an earlier run stands, so its luck count
      is never quietly reset (canon B6; trials.py:21; STATUS found, not fixed): lab/intraday.py:175-182 calls
      `trials.start` whenever `INTRADAY.trials.jsonl` is missing, even beside an earlier `ladder/sets/INTRADAY.md`. Root:
      `register` refuses by name a missing register beside an earlier table, as trawl.py:300-306 does, and starts one
      only on a true first run.
      {id: rungs-intraday-register-once; files: lab/intraday.py, tests/unit/test_lab_intraday.py; check: tests/unit/test_lab_intraday.py::test_a_missing_register_beside_an_earlier_table_is_refused_never_begun_again}

- [x] The Calibration line measures every declared rung on noise, never on a flat fixture (R-MONEY-43; pattern 10, a check
      that cannot fail): every world is priced on one fixed set of bars whose every price is 1000 and volume 1
      (calibration.py:24-26), so fit answers THIN, late, liquidity and regimes FAIL on worlds the first rung passes, and
      `python -m lab.calibration 60` prints them at 0.0%: the 10%-or-under test cannot fail on them. Root: each world's
      bars are made with the world, a seeded driftless walk with volume far above any leg, its trades and key from those
      bars.
      {id: rungs-calibration-moving-bars; files: lab/calibration.py, tests/unit/test_lab_calibration.py; check: tests/unit/test_lab_calibration.py::test_every_rung_reading_the_bars_judges_noise_worlds_on_bars_that_move}
- [x] A pre-registered family names its rules as single words, so a rule already tried can never open a new family (canon
      B6; STATUS RUNGS found, not fixed, #3081): `trials.ask(r, "q3", ["turtle_soup extra"])` is admitted where
      `["turtle_soup"]` is refused as tried before, the trailing word escaping the match against `turtle_soup <hash> on
      ...`, so the rule's luck count starts again at nothing. Root: the family check in `ask` (trials.py:160-166) refuses
      any family rule holding whitespace.
      {id: rungs-family-one-word; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_family_rule_is_one_word_or_refused}
- [x] The EPON table's survivorship line counts a line it left out as left out only, never also as not corrected
      (R-RUNNER-575; STATUS RUNGS found, not fixed): with AEP (NYSE) and VOD (LSE) uncorrected and AEP left out for a
      hole, `survivorship_said` gives "2 of 2 lines not corrected, none guessed; 1 left out", AEP counted twice. Root:
      `survivorship_said` (ladder_survivors.py:88-94) counts not corrected only for lines with no left-out note, over the
      lines judged.
      {id: rungs-survivors-left-out-once; files: lab/ladder_survivors.py, tests/unit/test_lab_ladder_survivors.py; check: tests/unit/test_lab_ladder_survivors.py::test_a_left_out_line_is_counted_left_out_never_also_not_corrected}
- [x] The set table's "rungs built: n of m" counts both sides in rows of the rung map (printed at the head of every set
      table by verdict_parts.py:92): `ladder_map.rungs_built()` gives (7, 15) because its top is a set of distinct
      modules, so rows 3 and 11, both rung_ci.py, count once. Root: `rungs_built` (ladder_map.py:48-51) counts each row
      whose module declares a RUNG, 8 of 15; the pin of (7, 15) in its test moves with its reason said.
      {id: rungs-built-counts-rows; files: lab/ladder_map.py, tests/unit/test_lab_ladder_map.py; check: tests/unit/test_lab_ladder_map.py::test_rungs_built_counts_each_row_whose_module_declares_a_rung}
- [ ] **EPON's workers stay inside their memory** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; pattern 26): the 8 Dec 23:09 EPON run wrote 47 MemoryError rows
      (connors_rsi2 ISF LSE, clenow_momentum), a worker at 19 GB, 659 of 39,300 cells in seven hours. The mechanism: pool
      workers live the whole pass (`ladder_pool._pool` builds its executor with no `max_tasks_per_child`) while
      `cell._HASHED` (GRID's, never evicted) keeps every line's bars each worker has seen, about seven lists for each of
      about 1,965 lines. Each worker's life is bounded to its group (`max_tasks_per_child`, or the memos emptied when
      `_group` ends), in the pool, never a bigger PEAK. Gate, written first: after N and after 10N lines' groups a
      worker holds the same bounded count of lines' bars. Model: opus.
      {id: rungs-epon-memory; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_worker_holds_no_lines_bars_after_its_group_ends}
- [ ] **A group that dies is a fault row on every cell it held** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; the EPON MemoryError rows): `_group`'s catch
      writes `{"error": "MemoryError: ", "tried": ...}` with no key, so the cells it held are neither answered nor counted
      as faults, and the set's 1% fault count (L20) never sees them. A group that raises writes one FAULT row for each of
      its cells, its key and the error's words, and the pass goes on. Gate, written first: a planted MemoryError in a
      group of three cells gives three FAULT rows with their keys. Model: opus.
      {id: rungs-group-fault-keeps-keys; after: rungs-epon-memory; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_group_that_raises_writes_a_fault_row_for_each_of_its_cells}
- [ ] **The fit rung's memo is bounded** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; pattern 26, beside rungs-epon-memory): `rung_fit._HELD` keeps every
      running rule's days by name and bars for the life of a worker and never evicts. It keeps at most the lines of the
      rule in hand. Gate, written first: after fitting 10 lines and after 100, `_HELD` holds no more than its bound.
      Model: sonnet.
      {id: rungs-fit-memo-bounded; files: lab/rung_fit.py, tests/unit/test_lab_rung_fit.py; check: tests/unit/test_lab_rung_fit.py::test_the_fit_memo_holds_no_more_than_its_bound_however_many_lines}
- [ ] **The ladder's kill verdicts kept for the desk** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-RUNGS-7's lab half, STR-17): `promotion.killed(candidates,
      fills, trips)` judges which promoted strategies broke their kill numbers, but nothing keeps the answer where the
      desk, which may not import lab/, can read it. `python -m lab.promotion killed <root>` writes `KILLED` beside
      `INCUBATE`, one strategy name a line, whole or not at all; money-rounds-read-killed reads it. Running it each round
      is runner ops'. Gate, written first: a candidate past its fall is the one name the file holds. Model: opus.
      {id: rungs-killed-file; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_killed_candidate_is_the_one_name_the_killed_file_holds}
- [ ] **Rung 3 clears only a rule that beats the bills** (coordinator cards, Wed 9 Dec 06:5x, O405/O406; R-RUNGS-67, R-MONEY-65, BIC-03; a relaxed-logic item):
      `rung_ci.cleared` reads the interval on what each trade made beyond the bills over its days held, but no verdict
      calls it, so a rule earning less than cash can PASS rung 3. The verdict reads rung 3 through `cleared` with the
      bills months (the USBILL line, R-RUNGS-68); a cell with no bills month is a named gap, never a pass. Gate, written
      first: a rule whose trades each gain less than the bills over their days is never PASS at rung 3. Model: opus.
      {id: rungs-cash-hurdle-wired; files: lab/verdict.py, lab/verdict_parts.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_a_rule_earning_under_the_bills_is_never_a_pass_at_rung_three}
- [ ] **Stoch RSI quick on his rows' path** (coordinator cards, Wed 9 Dec 07:xx, O406; a speed-up from RUNGS's found, not fixed, #3242): `StochRsi`
      builds a Fraction per bar through `RsiReader.bounds` (0.94 s over 1,200 bars), so every Stoch RSI row of the trawl
      pays it per variant. Its bounds are read in exact integers or Decimals once a window, as `_Rsi` was made exact and
      quick (R-RUNGS-66), every known answer kept. Gate, written first: the Stoch RSI's known answers hold and 1,200 bars
      build no Fraction per bar (counted). Model: sonnet.
      {id: rungs-stoch-rsi-quick; files: lab/block_oscillators.py, tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_stoch_rsi_keeps_its_known_answers_with_no_fraction_per_bar}
- [ ] **The plateau is asked only of a cell that passes every other rung** (coordinator cards, Wed 9 Dec 07:xx, O406; a speed-up from #2226's blind
      review, RUNGS's found, not fixed): `verdict` builds a plateau surface for every cell whose first rung passed
      (about 0.4 s a variant), though a cell failing a later rung is FAIL whatever its plateau says. The plateau is built
      last, only for a cell no other rung has failed; every verdict's answer is unchanged (the golden run holds). Gate,
      written first: a cell failing the stress rung asks no plateau and keeps its FAIL. Model: opus (the ladder).
      {id: rungs-plateau-only-passers; after: rungs-cash-hurdle-wired; files: lab/verdict.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_a_cell_failing_a_later_rung_asks_no_plateau}

## Phase 5 — the edge

- [ ] Candidates through the ladder, leveraged index lines included (boxes rungs-epon-first, rungs-eponymous,
      rungs-leveraged, rungs-window-too-young, rungs-faber-cash, grid-transfer-dated)
- [ ] The operator's hand tickers judged honestly, with their own rules
- [ ] Small-size paper trading as out-of-sample proof
- [ ] The stops deferred from the scenes: ratcheting stops, and one protective sell across
      every position in a crash, the 3LGO lesson (STP-03, STP-07)
- [ ] **A-GATE** (AG-01 to AG-06, his ruling of 13 November, `docs/DECISIONS.md`):
      luck-corrected on years of history through the ladder; then sixty consecutive
      paper days averaging at least £100 a day net of every cost, inside the range the
      history predicted, ahead of simply holding the market, never more than £1,500
      below the highest point, every day reconciled. Thirty days suffice only on the
      "excellent" terms fixed in advance there: £150 a day, a fall under £750, twenty
      trades, the best three days under a third of the profit. By his ruling of 13
      November evening, a candidate's paper days count from the first clean FIRST-LIGHT
      day, or from the day it passed the ladder if that is later; and up to ten candidates
      run side by side, each named here before its first paper day, the luck test counting
      every one of them as a trial, a candidate dropped still counted.
- [ ] Side-by-side candidates on one paper account: each with its own capital number and
      its own book in the ledger, the gate applied per candidate, and the broker's account
      reconciled against the sum of their books every day

## Phase 6 — the operator's own account, and widening

- [ ] Read-only signals for the tickers he trades by hand (boxes rungs-hand-levels, rungs-hand-door,
      rungs-hand-hour; 3ANT in data-ibkr-capacity; never an order, machinery until a rule passes the ladder)
- [ ] Market weather; more lines; more strategies, a few at a time through the ladder
- [ ] His Trading 212 account read every fifteen minutes, his held names tracked, and his
      stops, take-profits and sell alerts messaged for held names only; buy signals for his
      hand tickers on their own rule and hourly bars; help cutting green-to-red falls; the
      desk's best signals sent to him (LIV-01, LIV-02, LIV-03, LIV-04, LIV-07, LIV-05,
      LIV-09, DAT-11)
- [ ] Market weather: a daily regime label on every verdict and trade; layers added only
      once each proves it predicts, is scored against what followed and confirmed against
      whipsaw; when the weather turns, stops tighten, leverage pauses, cash rises (REG-01,
      REG-02, REG-07, REG-08, REG-09, REG-04, STP-05, EMG-03)
- [ ] More strategies: several winners for every regime, about five a regime then hundreds;
      swing and momentum at more than one holding time; a shadow book for each strategy;
      trading compared with its ladder result every month (REG-05, STR-07, TRD-05, STR-05,
      STR-13)
- [ ] Signals graded, the best grade proven to win more; sizing by bounded multipliers and
      fractional Kelly under a hard cap (FIL-01, FIL-07, SIZ-02, SIZ-03)
- [ ] The universe: a weekly refresh resolved by the broker, six thousand names refreshed in
      five minutes; an earnings and events calendar, point-in-time, for rules and stops; a
      full research simulation with synthetic markets and calibrated fills (UNI-01, DAT-05,
      BIC-06, TST-23)

## Phase 7 — going live

- [ ] The go-live requirements, and his one signature. Going live is his hard line: no lane
      builds any of it and nothing here is carded (O387, coordinator 834, 8 Dec: the eight
      boxes folded into this one). What it covers, in his words when he rules: before any
      real money, hard limits and daily and weekly loss breakers that act; caps by name,
      sector, correlated group and total leverage; only strategies through every rung; a
      fall from the high point stops new entries; no open serious fault (MIG-06, EMG-04,
      SIZ-08, MIG-07, BIC-05, MIG-01). The ISA made real: its rules, the currency, the
      Trading 212 transfer, the yearly subscription limit, and paper re-scored at the size
      real money can reach (MIG-05, BIC-07). A ramp, not a switch: live compared with paper
      every day, a gap pausing the ramp (MIG-03, MIG-04). Off the single PC: the desk
      packaged and moved to a cloud server with a cloud database; the runner's Windows-only
      parts behind one door; IB Gateway and the secrets on the server; the move drilled
      before any real money; the desk rebuilt on a clean PC within two hours, its stops
      resting at the broker meanwhile (OPS-15). Records kept for their statutory years and
      reconciled each year to the broker's statements; if he does not acknowledge for a set
      number of days, no new positions, and a named second person can sell everything
      (BIC-08, BIC-09). Beyond: a thousand pounds a day net, money in any weather with cash
      a valid position, and the size at which each strategy's costs erase its edge (NS-03,
      NS-07, BIC-10)

---

## The machine, then the desk — his mandate of 15 November

"Do not make the same mistakes as the previous kestrel repo and mark_the_trend repo."
Reviews of both found the same mechanisms: tools outgrowing the product, activity counted
as progress, status committed as history, suppressions in bulk, documents breeding. From
Tuesday 17 November, STOP THE LINE: no feature card starts until the first block below is
green on main. Designs, pre-mortems and planted breaks: the runner's notes,
`tuesday-designs.md`. Each box is done only when its planted break is seen failing on main.

**Stop the line (first, in this order)**
- [ ] R2 outcome contract: a night job's real result, never its exit code; DONE only when proven
- [ ] R3 the night jobs in the check, on committed real-shaped fixtures, under 60 s together
- [ ] R5 the READY gate on dependencies: a card starts only when what it needs is on main
- [ ] R7 a Stop hook with nested goals, one lane first, then every lane and every card
- [ ] G1 health rules blocking: duplicate bodies, a number with two homes, lines per box
- [x] G2 suppressions: never rising (168 in desk/ and lab/ on 7 Dec, not 80), the reasonless only falling; no skip or xfail (chat 507)
      check: tests/guards/test_ratchets.py::test_suppressions_never_rise_and_never_without_a_reason; tests/guards/test_guards.py::test_no_test_is_skipped_or_expected_to_fail
- [ ] G3 the repository root holds only its fixed set
- [ ] G4 no status-only commits; state lives outside git
- [ ] G5 the runner into this repository as `ops/`, under its own ceiling (7,668, only down)
- [ ] G6 strategy scope: the desk trades its five; research rules in one rule book, capped
- [ ] F4 every pull request title carries its type, so the fix share is honest
- [ ] F6 a session runs its claim's tests and the fast check; the merge train runs all
- [ ] F7 a lane writes its own section and one scoreboard line; the shared head generated
- [ ] F8 a new module names its own concept, never an owner's name plus a suffix
- [ ] F9 every runner request names the box or scene it serves, or it is not READY
- [ ] Option C: phases 2 and 3 open, their needs offered, three sessions a lane, no auto-open
- [ ] CONSOLIDATE: the eponymous files into one template under `lab/`, duplicates and
  two-homed numbers removed, desk under 8,500 lines, results identical before and after

**Design gates (inside the one check, every change)**
- [ ] D1 DRY: unique function bodies; numbers in named constants (ratchet)
- [ ] D2 one contract test per Protocol, run against every implementation
- [ ] D3 the desk holds only what trades; each module owns one thing, said without "and"
- [ ] D4 docstrings by convention, ratcheted to none missing
- [ ] D5 dead code and test-only modules never rise
- [ ] D7 churn by the same lines changed again, not by titles
- [ ] D8 nightly deep tier: mutation tests on the money path, long property runs, SimCity

**Keeping it honest, every week**
- [ ] Every Sunday the runner opens a card to review every document in the fixed set
  against main (stale facts, lengths, rules with no check); a missed week is a fault
- [ ] Card time: median under 10 minutes and the slowest tenth under 25, measured in the
  hourly report; a week above it is a fault with its causes named
- [x] **A lane's inner loop takes seconds** (O352, his Mon 7 Dec 19:3x 'I need the tests to take seconds'):
  `python check.py --changed` runs the fast check, then only the unit tests of the modules changed against
  origin/main (`tests/unit/test_<stem>*.py`, `test_lab_<stem>*.py`), across all cores; the unit step names its
  slowest 20 tests with their seconds, and a `BUDGET.json` ceiling on the slowest one (100 s on 7 Dec: GitHub
  run 47907852521 read 91.6 s, `test_lab_ladder.py::test_a_run_skips_what_is_kept...`; then 74.3 s EPON files,
  74.0 s known answers) fails the step above it, only lowered. Then RUNGS cards cut each test over 20 s, each
  lowering the ceiling. Owner: an operator seat (check.py and BUDGET.json are guards: tightening only).
  check: tests/guards/test_workflow.py::test_changed_runs_only_the_tests_of_the_changed_modules
  Done (chat 507): #3528 --changed (two modules' tests in 5 s), #3532 the ceiling (its first figure set above
  GitHub's measured swing of one test, 83.7 s to 128.8 s), in the lane brief by runner ops 808 (1882050).
- [ ] **Every O231 build-speed item is acted on** (O232 (a), his 4 Dec 11:4x, "how can we make sure we act on all? can we
  add them into code? a gate?"; tightening): a register lists items (a) to (i) of O231, each beside the PLAN box id
  or agreements G-row that carries it; the guard fails while an item has neither, or names an id not in PLAN. Re-cut
  (coordinator, 9 Dec 06:5x, O406): one item is left here, (e) the byte caps: docs/PLAN.md, docs/STATUS.md and
  docs/DECISIONS.md each under a byte ceiling in BUDGET.json that only falls, ticked boxes leaving PLAN; (a), (c), (f)
  and (h) are the runner's, routed to runner ops. Gate, written first:
  a register row with no id is refused
  Not a lane card (coordinator 803, 7 Dec 21:2x): its files are guards, which no lane may change; DATA ended BLOCKED on
  tests/guards/test_o231_register.py twice. An operator seat builds it (O353), check:
  tests/guards/test_o231_register.py::test_every_o231_item_names_its_box_or_g_row
- [ ] **A lane ships in one command** (O352, his 'I need commits to be easy'): `python check.py --ship "<title>"`
  runs `--changed`, refuses red, commits only the paths changed against origin/main, refuses any path outside
  the session's Claim, pushes with its errors shown, and opens the PR with its Claim line and the `train`
  label; the runner's lane brief names it as the one way to ship. Owner: an operator seat, then runner ops
  for the brief. Built in #3530 (458b7408). Rest (runner ops 808, 7 Dec 22:5x, held from the brief): its PR body is the
  Claim line and title alone, and a lane PR without its `Ticks:` line never lands; and it adds the `train` label
  itself, where a lane opens its PR and the runner arms it (CLAUDE.md, a lane session's step 3). So `--ship` takes
  `--body <file>`, the session's own Ticks, Status, Scoreboard and Decisions, puts the Claim line from `--claim` first,
  refuses a body with no `Ticks:` line, and adds no label. Then runner ops names it in the lane brief (O352 (4)).
  check: tests/guards/test_workflow.py::test_ship_opens_its_pr_with_the_sessions_body_and_no_label

**The best small desk (after FIRST-LIGHT, each traced to a scene)**
- [ ] Q1 each paper day's expected result against the real one, the gap tracked (boxes money-expected-day, money-expected-gap)
- [ ] Q2 trading costs measured from real paper fills against the model (boxes money-slippage-at-the-fill, paper-fill-moments)
- [ ] Q3 survivorship: each list as it stood on each past date
- [ ] Q4 desk-wide risk: a drawdown limit, correlation between lines, sizing by volatility (drawdown, correlation
  and volatility sizing on main; rests money-heat-cap, money-intraday-caps)
- [x] Q6 each strategy beside simply holding its market (on main: every cell carries `holding`, `verdict._held`
  -> `holding.beside`, 34,044 EPON rows, e.g. '-4.63% strategy, +139.34% holding SPY'; each basket's retail rung
  `basket.judge`; the paper-days half is the A-GATE's)
- [ ] Q7 a one-page runbook: if this happens, do that
- [ ] Q8 market events in the calendar: no new entry into a known event (boxes data-events-2027,
  data-earnings-as-known, data-events-calendar, money-event-limit, money-no-entry-into-event)

### The runner lane's book — the runner hands out its own work (design item 8, O113)

The runner's own changes are boxes here, handed out by its RUNNER slot (one session at a
time, in its own worktree of the runner's repository, never this one), so the build needs no
seat to start a builder. A box names only `runner:<path>` (the runner's repository) and
`drives:<path>` (its drives) files, and its check is the drive that proves it: the runner
runs it on master before a hand-out (green is a tick), and a box reaches master only green,
then goes live through the go-live gate. The runner's ratchet holds it under its ceiling, so a box subtracts before it adds.

- [x] The runner hands out RUNNER boxes and lands what they build: `RUNNER` joins its
      lanes (its one slot is `BUDGET.json`'s), with its model, effort and reviewer; its
      session starts on a branch of its own worktree of the runner's repository, briefed
      with the box. The runner's repository has no remote, so the branch is never pushed
      nor deleted unlanded: at a BUILT ending it is rebased onto master, the drives covering
      its files run, and only green fast-forwards master; red keeps the branch and holds the
      box on its ending. Until this lands no RUNNER box is handed out (design item 8 (b), (e))
      {id: runner-lane; files: runner:runner.py, runner:hooks/covering.py, drives:drive_runnerlane.py; check: drives:drive_runnerlane.py}
- [x] Pre-flight for a RUNNER box runs its `drives:` check on an export of master, never
      pytest: green is a tick, never a hand-out
      {id: runner-preflight; files: runner:preflight.py, drives:drive_runnerpreflight.py; check: drives:drive_runnerpreflight.py}
- [x] A runner commit may name a RUNNER box id of main's plan beside an O, G or item id
      (design item 8 (d))
      {id: runner-boxid; files: runner:hooks/boxid.py, drives:drive_boxid.py; check: drives:drive_boxid.py}
- [x] The greenkeeper never re-asks what it landed (O205, coordinator 497 Thu 3 Dec 12:3x): every run on 3 Dec asked 7
      pages, landed the same 410 bars and filled 0 of 12 red cells, hourly. A cell whose pages are all answered and
      still red is named in greenkeeper-holes.json and not asked again until a new bar is due. Its drive fails first on
      a planted run that lands bars for a cell that stays red and asks again
      {id: runner-greenkeeper-no-reask; files: runner:greenkeeper.py, drives:drive_greenreask.py; check: drives:drive_greenreask.py}
- [x] The jobs log is never torn, and never read whole (O203): two jobs ending together append to logs/jobs.jsonl
      unlocked and tore row 6239 (1 Dec 08:58); `health.keeper_rounds` parses every row before its 24 h filter, so
      `runner.py health` and the morning measure fail every day. One locked append (pattern 19), and health reads only
      its own day from the end (pattern 26); the torn row stays (deleting data is his). Its drive fails first on two
      planted simultaneous appends, and on a planted torn row older than a day
      {id: runner-jobs-log-whole; files: runner:jobrun.py, runner:health.py, drives:drive_jobslog.py; check: drives:drive_jobslog.py}
- [x] A batch never stalls on an approval its members still hold (chat 498, Thu 3 Dec 16:37): BATCH #2845 (#2832 #2830
      #2839 #2841 #2816 #2837) was passed over 'its blind APPROVE ... is of an older head', though every member's
      APPROVE named its own head: `train._covers` walks the batch's first-parent line, where main's newer commits sit
      when a member is behind, so any batch with a behind member stalls (pattern 20). Each member is judged at its own
      head; its drive fails first on a planted batch of two approved members, one behind main
      {id: runner-batch-behind; files: runner:train.py, drives:drive_batchbehind.py; check: drives:drive_batchbehind.py}
- [ ] One writer per path from the boxes: at hand-out the runner writes the session's
      `state/writers.json` row from its box's runner: files and drops it at the run's end; a
      second box naming a held file waits (design item 8 (c))
      {id: runner-writers; files: runner:claimfile.py, drives:drive_boxwriters.py; after: runner-lane; check: drives:drive_boxwriters.py}
- [x] The tick: the runner opens the PLAN tick pull request for a RUNNER box only when the
      go-live record of a head holding its commit is green (design item 8 (f))
      {id: runner-tick; files: runner:rounds.py, drives:drive_runnertick.py; after: runner-lane; check: drives:drive_runnertick.py}
- [ ] TRAWL 24x7 (his ask, 29 Nov 18:3x): a `trawl` job in `daily.py` runs `python -m lab.trawl standard`. When a pass
      ends the next begins, beside the ladder and never under its lock, at below-normal priority, its rate and ETA
      in the hourly report. Its drive fails first on a planted finished pass with no successor started
      {id: runner-trawl-job; files: runner:daily.py, drives:drive_trawljob.py; after: grid-trawl-pass; check: drives:drive_trawljob.py}
- [x] More alarms (his Sun 29 Nov 19:0x "add multiple alarms"): a job's `missed` news reaches his Telegram through
      the one door, once per job per hour, and the hourly report names every job late over 60 minutes; no new loop
      or seat. Its drive fails first on a planted job 61 minutes late that the report does not name
      {id: runner-missed-alarm; files: runner:hourly.py, drives:drive_missedalarm.py; check: drives:drive_missedalarm.py}
- [x] Pre-flight prices a head once: a box whose check names a test not collected at that head is red without a
      pytest of its own, and the checks that exist run in one pytest. Sun 29 Nov the card stock took 30 minutes a
      pass (18:56 to 19:25) pricing 76 checks one pytest each, 4 of them written, while main moved; its drive fails
      first on 20 planted unwritten checks that start 20 pytests
      {id: runner-preflight-once; files: runner:preflight.py, drives:drive_preflightonce.py; check: drives:drive_preflightonce.py}
- [x] A restart keeps a RUNNER run's work as a RUNNER run's (runner ops 404, 29 Nov): runner-preflight-once's run
      built its commit (sweep 272/272) and the 20:03 restart cut it before landing; each start since took its folder
      for a kestrel2 lane's, named its branch lane/<folder>, pushed to a remote the runner's repository lacks ('origin'
      does not appear) and could not tidy it, so the work sat stranded until runner ops landed it by hand. A RUNNER
      run's leftover is told by its own repository: its branch kept (its work's only copy), its folders tidied from
      the runner's and the drives' repositories, the box offered again with that branch named; its drive fails first
      on a planted leftover RUNNER folder with a commit, which a start must neither push nor lose
      {id: runner-leftover-kept; files: runner:procs.py, runner:runnerlane.py, drives:drive_runnerleftover.py; check: drives:drive_runnerleftover.py}
- [x] A start tidies only the folders the runner made (O213, chat 498 16:4x Thu 3 Dec): `procs.leftovers` takes every
      `kestrel2_lanes/*-*` folder no adopted session holds, so the 16:25 restart removed two of chat 498's builders'
      worktrees mid-run (fix-2819 'Permission denied', fix-2836b 'Directory not empty': their work cut). A folder is
      the runner's when its own making says so (`fresh_worktree`, `runnerlane.cycle`), never by a name pattern
      (pattern 18); any other folder is named once and left. Its drive fails first on a planted worktree made beside
      the runner with a commit and a dirty file, which a start must neither remove nor push
      {id: runner-own-folders; files: runner:procs.py, runner:runner.py, drives:drive_ownfolders.py; check: drives:drive_ownfolders.py}
- [x] A go-live sweep is never starved (coordinator 505, Thu 3 Dec): the fix for the dead hourly Telegram (runner
      6a395d1, no hourly report since 13:01) failed its go-live sweep twice on load alone, 276/278 at 16:32 (drivegate's
      60 s) and 274/278 at 17:07 (knownanswer, livecheckout, ratchet each TIMED OUT at 900 s; each green alone), with
      the PC's memory at 95-98%: the trawl's workers fill memory to 95% by design (#2814) beside eight lanes, so a
      runner fix cannot go live while the fleet is busy. The go-live sweep runs with the room its drives' budgets
      assume (the trawl's ceiling and new lane starts give way while it runs), never by longer timeouts; its drive
      fails first on a planted sweep beside a planted full-memory trawl
      {id: runner-sweep-room; files: runner:vigil.py, runner:governor.py, drives:drive_sweeproom.py; check: drives:drive_sweeproom.py}
- [x] One session takes its box to landed (his 4 Dec 10:1x, "yes...do this now"; CANON Part C): a lane session waits for
      GitHub's check on its own PR, fixes its own red and ticks its own box in that PR; no carry or scribe session is
      started for a box. Its drive fails first on a planted box whose session ends at an open PR and a carry is started
      built by runner ops (runner faa50a9: the lane prompt waits for GitHub's check and fixes its own red, drive_fastcheck
      red 8/9 then green 9/9; 9a0cdfd: the lane stop hook refuses an end while its own PR is red or checking unless it
      names its block, kestrel2_notes/hooks/drive_hooks.py red 28/29 then green 29/29; O235 (1), coordinator 551)
      {id: runner-one-session-landed; files: runner:runner.py, runner:slots.py, runner:runnerlane.py, drives:drive_fastcheck.py; check: drives:drive_fastcheck.py}
- [x] READY comes from the plan (his 4 Dec): an open box naming its files and check, its waits met and its files free of
      every open box's claim, is READY with no card written; a slot idle while such a box exists is recorded as a
      fault (runner-card-hourly shows it); a box whose change has a caller outside its files (main's import
      graph, in code, in seconds, no model; data-stamp-duty met 65 callers only after its run; his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks") is
      not READY, naming each. Its drive fails first on a planted lane with a startable box and 0 READY, and on a
      planted box with two callers outside its files
      {id: runner-ready-from-plan; files: runner:ready.py, drives:drive_readyplan.py, drives:drive_readycallers.py; after: runner-one-session-landed; check: drives:drive_readyplan.py}
- [x] A box handed twice with no new green test is set aside (CANON Part C): recorded as set aside (runner-card-hourly shows
      it), never offered again until its text or claim changes. Its drive fails first on a planted box with two handed endings offered a third time
      Offered again (coordinator 716, Sat 5 Dec 14:3x): set aside since 4 Dec 23:2x for drives red on runner master then (drive_goals, drive_hourly, drive_zerotake), not for this box; those drives are green on runner ea616f5 (chat 505, 311/311, 14:16). Its root comes first: a box set aside for 'red: <drives>' is offered again on the first pass where those drives are green on runner master, and a 'no BUILT ending' set-aside gives the hourly one line naming the box and its run's last line; the drive plants a box set aside for a red drive, turns the drive green and sees the box READY next pass.
      {id: runner-set-aside; files: runner:outcome.py, drives:drive_setaside.py; check: drives:drive_setaside.py}
- [x] The hourly shows each card (his 4 Dec 10:2x, "how can we monitor this card by card?"): every open or landed-today box
      with its sessions, hours since first start, cost and ending, red past 3 sessions or 2 hours; an idle slot beside a READY box and a set-aside box shown; conformance shows the
      switch's current state and streak, never an old fault's text as if current. Its drive fails first on a planted
      card of four sessions shown green, and a planted old fault shown as the switch
      {id: runner-card-hourly; files: runner:hourly.py, drives:drive_cardhourly.py; check: drives:drive_cardhourly.py}
- [x] No stale worktree is left: a session's %TEMP% worktree is removed at its end and what is left is counted for
      runner-card-hourly (153 on 4 Dec). Its drive fails first on a planted ended session whose worktree remains
      {id: runner-worktree-clean; files: runner:procs.py, drives:drive_worktreeclean.py; after: runner-own-folders; check: drives:drive_worktreeclean.py}

- [x] **The train merges back to back, never a cool-down** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): "chain them all ... not waiting from now on". Every green, reviewed PR merges the moment the car before it lands, no
      clock; a named PR (the coordinator's line in one state file) goes next; a blind APPROVE survives a merge of main
      and a commit touching only docs/PLAN.md (the patch-id of desk/ and lab/ paths alone; a planted .py change after
      the APPROVE still refuses), and a box PR with no Ticks: line is refused (runner-approve-carried, merged here).
      Drive: three green PRs land in consecutive passes, none waits on a clock
      {id: runner-train-no-wait; files: runner:train.py, drives:drive_approvecarried.py, drives:drive_trainnowait.py; check: drives:drive_trainnowait.py}
- [x] **A chained box starts on its predecessor's green branch** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): a box whose after: names a box with a green handed PR starts at once on that PR's branch and rebases when it lands.
      runner-one-session-landed is ticked, yet on 4 Dec 155 runs ended handed, 3 landed, and carries still start
      (MONEY-s1 carry money-zoo-stops 16:18): the session that opened a PR stays to landed; slots.take never starts a
      carry. Drive: a planted chain of two has its second session within one pass of the first PR going green; a
      handed PR gets no carry
      Offered again (coordinator 716, Sat 5 Dec 14:3x): set aside since 4 Dec 23:2x for drives red on runner master then (drive_goals, drive_hourly, drive_zerotake), not for this box; those drives are green on runner ea616f5 (chat 505, 311/311, 14:16).
      Re-worded by coordinator 749 (Sun 6 Dec 09:0x, O322, his 08:5x 'focus on ... the speed-up cards'): set aside after
      three runs ended BLOCKED (run 5 Dec 14:52: the after: test lives in governor.box_why, unclaimed; nothing stopped the
      train landing a stacked PR before its predecessor). The 'no carry' half is dropped: G46 (coordinator 739, 6 Dec
      04:1x) rules that a PR back red from the train IS its lane's carry, live since O316/O318. What is left: governor
      counts a box whose after: names a box with a green handed PR as startable, slots records that PR's branch and the
      session's worktree starts from it, the train never takes a stacked PR before its predecessor merges, and on that
      merge the stacked PR is brought up to date with main. runner.py and slots.py are over the 400-line cap: each line
      added is paid for in the same file. Drive: a planted chain of two has its second session within one pass of the
      first PR going green, and the train refuses the second while the first is open
      Check re-pointed by coordinator 758 (Sun 6 Dec 13:2x): drive_stacked.py proves only the dropped no-carry half and
      already passes, so the runner called this box met and never handed it; drive_stackchain.py plants the chain of two.
      Ticked by runner ops 804 (Mon 7 Dec 20:5x, O350 (3)): drive_stackchain 7/7 on runner master (df0aac5); live:
      'stacked on #3443' 6 Dec 15:51, '#3400' 19:36, '#3490' 7 Dec 19:15; the train's 'after unmet' refusal 6 Dec 12:39
      {id: runner-stacked-no-carry; files: runner:slots.py, runner:governor.py, runner:runner.py, runner:train.py, drives:drive_stackchain.py; after: runner-review-seconds; check: drives:drive_stackchain.py}
- [x] **His phone hears EPON's gate, any stall and every rehearsal each 30 minutes, in code** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): "Progress check every 30minutes ... check nothing has stalled ... without token use" (O256); "rehearse it every
      time a card is done ... take seconds". No model: bands.epon_gate, each open box's state and slip, a box unchanged
      30 min paged STALL; each pass after a landing calls rungs-epon-preflight-seconds once it lands and pages a
      refusal by name; once EPON runs, cells written and its ETA, and a started EPON run finishes on the commit it
      started on, never ended by a later landing (jobrun "its code behind main"; B5). Drive: one idle box gives
      exactly one STALL line, a moving box none, a landing mid-run leaves the run going
      Re-scoped by coordinator 727 (Sat 5 Dec 19:2x, O307): EPON's gate closed 12:11, so the per-box 30-min STALL and
      the pass after each landing served a gate that is gone; built and live 18:49 (runner 060e45d): STALL per batch
      (17bccde, drive_eponwatch 7/7), a landing mid-run leaves EPON going (jobrun.behind exempts the ladder; its
      worktree pinned at its start sha). Cells written and the ETA move to rungs-epon-planned-cells (the runner reads it once that lands).
      Offered again (coordinator 716, Sat 5 Dec 14:3x): set aside since 4 Dec 23:2x for drives red on runner master then (drive_goals, drive_hourly, drive_zerotake), not for this box; those drives are green on runner ea616f5 (chat 505, 311/311, 14:16).
      {id: runner-epon-watch; files: runner:hourly.py, runner:bands.py, runner:jobrun.py, drives:drive_eponwatch.py; check: drives:drive_eponwatch.py}
- [x] **The review is mechanical first; a model reads only money and rungs diffs** (his Fri 4 Dec 17:0x via chat 504, "do all 10 now ... ensure all of the above ends up in cards/gates/hooks"): "set up reviews to take seconds? mechanical tests?". A PR touching no desk/ or lab/ .py merges on the check alone;
      for code the mechanical review runs in seconds (the check's invariants, golden, guards and types, plus the diff
      naming only claimed files); a model review runs only for a money-path or ladder diff (canon A6.6), started when
      the PR opens, beside the check, never after it. Drive: a planted desk/ PR has its review started within one pass
      of opening, a planted docs PR none
      Offered again (coordinator 716, Sat 5 Dec 14:3x): set aside since 4 Dec 23:2x for drives red on runner master then (drive_goals, drive_hourly, drive_zerotake), not for this box; those drives are green on runner ea616f5 (chat 505, 311/311, 14:16).
      Re-worded by coordinator 749 (Sun 6 Dec 09:0x, O322): set aside after two runs ended BLOCKED (run 5 Dec 17:17: a
      review starts only in runner.landings() once the check is green, runner.py unclaimed, and drive_reviewnow expects a
      Sonnet review on a grid module). Now claimed: runner.landings() starts the review while the check is pending and
      prices the Ticks check only once it is green; reviewer.review() posts a mechanical 'Blind review: APPROVE <head>'
      for desk/ or lab/ code that is neither money path nor ladder; drive_reviewnow's grid-module case follows that rule
      {id: runner-review-seconds; files: runner:reviewer.py, runner:runner.py, drives:drive_reviewseconds.py, drives:drive_reviewnow.py; after: runner-train-no-wait; check: drives:drive_reviewseconds.py}

- [x] **Every card's steps timed, the slowest named each hour, in code** (his Fri 4 Dec 17:2x via chat 504, "list out all the steps for a typical card and see how long each step takes ... make every step chained and each test take seconds ... review iteratively again and again"). 4 Dec, 72 boxes: READY to
      landed 3.5 h of which the model worked 25 min over 3 sessions; waits fill the rest. One function in the one outcome
      (goals.py) times each landed box's steps from the runner's own logs: READY -> first session, each session's minutes,
      gaps between sessions, PR open -> check done, -> blind APPROVE, -> picked, -> merged, -> ticked; median and p90 per
      step over 24 h, each against its target (a wait under one pass, a check under 3 min, a mechanical review in seconds),
      the slowest step over target named first; the hourly and each coordinator hand-over read it, no model. Drive: three
      planted boxes with known step times give the hand-computed medians and name the planted slowest step
      Offered again (coordinator 716, Sat 5 Dec 14:3x): set aside since 4 Dec 23:2x for drives red on runner master then (drive_goals, drive_hourly, drive_zerotake), not for this box; those drives are green on runner ea616f5 (chat 505, 311/311, 14:16).
      {id: runner-card-steps; files: runner:goals.py, drives:drive_cardsteps.py; check: drives:drive_cardsteps.py}

## The requirements

Every requirement of his spec (`DESK_REQUIREMENTS_V2`, 226 rows, ratified 31 October 2026)
and the eleven best-in-class additions he took on 13 November (BIC-01 to BIC-11,
`docs/DECISIONS.md`) has one home: a step in a lane's book or a phase above, the standing
practice listed here, or a decision in `docs/DECISIONS.md` that dropped or replaced it. A
guard (`tests/guards/test_requirements.py`) fails the check when any of the 237 has none.

**Standing, delivered by the canon, the guards, the scenes or code already built:** BT-08
BT-10 BT-15 CODE-01 CODE-02 CODE-03 CODE-05 CODE-06 CODE-07 CODE-08 CODE-09 DQ-02 DQ-06
DQ-07 EMG-06 FIL-03 FIL-06 GOV-01 GOV-02 GOV-04 GOV-05 GOV-06 GOV-10 GOV-14 LAD-02 LAD-04
LAD-07 LAD-12 LIV-06 MIG-02 MSG-08 NS-08 NS-11 NS-12 OPS-08 OPS-09 OPS-12 OPS-14 SIZ-01
SIZ-06 SIZ-11 STP-02 STP-06 STP-08 STP-09 STR-01 STR-02 STR-04 STR-08 STR-16 TRD-02 TRD-04
TRD-07 TRD-08 TRD-13 TRD-15 TST-01 TST-10 TST-12 TST-13 TST-17 TST-19 UNI-02 UNI-04 UNI-06

---

## Rules of the plan

A batch is one session, one lane, one objective, one merge. A batch that adds net lines must name
the scene it advances. No new capability until every scene passes.

Estimates are from size, not measurement, and are re-made after phase 0 and after the
first three sessions of phase 2. Actual against estimate is reported every week.
Checked 20 Nov (MONEY, s4): R-PAPER-35's remainder is still PAPER's files (`desk/goflat.py`, `desk/conformance_parts.py`, `desk/placing.py:248`); R-RUNNER-401 has no R-RUNNER-397 "park one line" file on main to reuse and `desk/book.py` (382 of 400 lines) has no room, so it needs a design card; nothing built.
Checked 21 Nov (MONEY, scribe): R-RUNNER-407 part is on main (#1255, the gate refuses a buy at or under its stop); remains the live price into Order.market and the first stop from the fill (PAPER, R-MONEY-60), then the SimCity scene 'a gap down past the stop'. R-RUNNER-317, 319, 409 built (#1022, #1245, #1279); R-RUNNER-414 book side built (#1272), the prefix at order-id creation and the MSTR rows 6-7 remain.
