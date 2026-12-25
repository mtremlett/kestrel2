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
- [x] The documents: this one, the canon, the scenes, the architecture (met: all on main, the set pinned by
- [x] The scenes approved by the operator
- [x] The scenes written as failing tests
- [x] An independent reviewer that never sees the reasoning (met: the runner's blind review, O244, on every
- [x] One Telegram line to the operator for each change that lands on main (his request,

## Phase 1 — data

One store, one writer, cleaned on entry.

- [x] The twenty lines chosen and in the instrument master (his ruling, 13 November)
- [x] Daily bars for the twenty lines, from a free archive, re-fetched and re-checked:
- [x] Cleaning on entry: units, duplicates, gaps, impossible prices; a split the archive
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
Checked again 15 Nov late: still 6 rows of 19 files, so R-RUNNER-127 stays held (it needs spec-epon first).
Checked 16 Nov: 6 catalogue rows of 21 eponymous rules (15 unexpressed: bollinger_squeeze, connors_*, dan_zanger_breakout, darvas_box, demark_sequential, dual_momentum, faber_tactical, kell_breakout, keltner_channel_trend, mansfield_rs_momentum, minervini_breakout, raschke_swing, weinstein_stage, zweig_breadth_thrust); lab/ladder, rulebook, published, blocks and 8 tests still import the files. Waits: spec-epon.
Checked again 16 Nov (MONEY session): still 15 unexpressed; R-RUNGS-6 and R-RUNGS-12 re-verified done on main (`tests/unit/test_strategy.py` green).


Checked 16 Nov (MONEY, later session): R-RUNNER-127 still held (15 rules unexpressed, 19 files); R-RUNGS-6 and R-RUNGS-12 ticked (public `strategy.rsi`, `strategy.lower_band`, `tests/unit/test_strategy.py` green).
Checked 16 Nov (MONEY, third session): unchanged; the scribe has not yet folded the ticks for R-RUNGS-6 and R-RUNGS-12 (done in #185); R-RUNNER-127 waits on spec-epon.

Checked 16 Nov (MONEY, fourth session): R-RUNGS-6 and R-RUNGS-12 re-verified on main (`tests/unit/test_strategy.py` green); R-RUNNER-127 is the coordinator's own branch now (ops note 19:3x), declined here.


Fold request (DATA, 22 Nov, Coordinator 33's ruling: a lane may not delete its own module or manifest line; runner ops folds on a non-lane branch, test first): `desk/store_scope.py` (41 lines) folds into `desk/coverage.py`: `window_start` and `judge` move over, `keeper.py` imports `coverage.judge`, `tests/unit/test_store_scope.py` moves into `tests/unit/test_coverage.py`, and the `desk/store_scope.py` manifest line goes. Its behaviour is already pinned by that test.
Checked 17 Nov (MONEY, s6): R-DATA-53 is on main (`desk/command.py:387` passes `home=root.parent`, #798) and R-PAPER-29 is on main (`book.conformance_cost`, #763); no blocking request is open; nothing built.
Checked 20 Nov (MONEY, s2): R-PAPER-35's field is on main (#1102) and set in day, kill, simcity, orders; what is left is PAPER's files (`desk/goflat.py`, `desk/conformance_parts.py`, `desk/placing.py` `_cleared`), outside MONEY's claim; nothing built.
Checked 20 Nov (MONEY, s7): no blocking request is open; R-PAPER-30 (size the 0.05% half-spread, `orders_parts.HALF_SPREAD`/`SLIPPAGE` from one real VUAG buy 0.09 and sale 0.14 below the pretend close) needs a day of fills and moves golden numbers (B5), so it waits for more conformance tapes; nothing built.
Checked 20 Nov (MONEY, s8): no blocking request is open. R-RUNGS-7's desk half is on main (`day.run(killed=...)` refuses a killed strategy's buys); what is left is reading `promotion.standing` into that set, which `desk/` may not import (lab wall) and whose caller `desk/running.py` is PAPER's; nothing built.

- [x] **A greenkeeper pass that finds the broker's gateway refusing connections ends at the first refusal and says so, instead of spending a couple of hundred asks on it**
      {id: data-greenkeeper-gateway-down-ends-pass; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_pass_whose_gateway_refuses_the_first_ask_makes_no_other_and_names_the_gateway_down}

- [x] **A cell of the live store that no source can give a bar for stops being asked again every pass, so the greenkeeper job stops reading red over cells nobody holds**
      {id: data-cell-no-source-holds-rests; files: desk/quality.py, desk/backfill.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_an_intraday_cell_no_source_holds_rests_until_a_new_bar_is_due_while_a_link_fault_is_asked_again}


- [x] **The tickers the operator named on 14 December are on the desk's list, priced on every span**
      {id: data-operator-tickers-14-dec; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_each_ticker_named_on_14_december_is_a_line_with_its_facts_or_is_named_with_why_not}


- [x] **The data hover says UNKNOWN when the broker cannot be reached**
      {id: data-hover-unknown; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_an_unreachable_broker_makes_the_hover_unknown_never_fresh}

- [x] The rehearsal data in a file of its own (`tests/scenes/rehearsal.py`)
- [x] The rehearsal data lengthened to about fourteen months, the five rules buying and
- [x] The scenes moved onto the whole fourteen months, each line on its own venue's
      calendar; the six-week window is gone (R-MONEY-2)
- [x] One line the archive refuses is parked, not the whole fetch stopped (`archive.gather`, `store.Refused`)
- [x] The research list: 1,065 tickers with their venue and currency (the four lists
- [x] The research list's daily bars since 2010, fetched and kept through the one store's
- [x] **Hot every five minutes, paramount (his ruling, 13 November evening):**
      {id: data-keeper; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py, manifest.toml; after: data-five-minute, data-hours}
- [x] The research list's parked fifth: 201 tickers' large one-day moves confirmed, or a
      2.5 times re-measured on the full universe; WWH, SHC and three windfalls settled by a
      {id: data-parked-fifth; files: lab/universe.py, tests/unit/test_lab_universe_parked.py}
- [x] **ONE DOOR FOR PRICES, bars**
      {id: data-door-bars; files: lab/universe_parts.py, tests/unit/test_lab_universe*.py}
- [x] One door, one writer: `universe.nightly` and the Stooq files write into the history database through
      {id: data-door-writer; files: lab/universe.py, lab/universe_parts.py, lab/universe_history.py, lab/headstart.py, lab/headstart_days.py, desk/store.py, desk/store_scope.py,
      tests/unit/test_lab_universe*.py, tests/unit/test_store*.py, tests/unit/test_lab_headstart*.py, tests/unit/test_keeper.py; after: data-door-bars, money-door-slippage, money-door-writer, grid-door-writer}
- [x] THE NIGHT REFRESH WRITES THE DATABASE IT NAMES: `universe.nightly`'s docstring says the history
      {id: data-nightly-target; files: lab/universe.py, tests/unit/test_lab_universe*.py}
- [x] **The old desk's stores as a head start, now**
      {id: data-headstart; files: lab/headstart.py, tests/unit/test_lab_headstart.py, desk/bars.py, tests/unit/test_bars*.py, manifest.toml}
- [x] The archive spared: fetching slow and resumable, with backoff, each raw answer cached
      {id: data-archive-spared; files: desk/archive.py, tests/unit/test_archive*.py}
- [x] One fast store for hot and deep data, standard library only: SQLite in WAL mode with
      history read in under 200 ms (DAT-04)
      {id: data-fast-store; files: desk/bars.py, tests/unit/test_bars*.py, manifest.toml}
- [x] Half-days and auction times in the calendars (DQ-11)
      {id: data-hours; files: desk/venues.py, tests/unit/test_venues*.py}
- [x] A five-minute store, started now because the free archive keeps only about sixty days
      thrown away (DAT-11)
      {id: data-five-minute; files: desk/archive.py, tests/unit/test_archive*.py, desk/bars.py, tests/unit/test_bars*.py; after: data-fast-store}
- [x] The lists' members year by year, so a study of the past is not the survivors' alone
      {id: data-members; files: lab/members.py, lab/members_feed.py, lab/universe.py, tests/unit/test_lab_members*.py, tests/unit/test_lab_universe*.py, manifest.toml}
- [x] Kept hot, always: the runner runs the store's keeper after the US close and before the
      session raises an alert, and a keeper that misses its slot raises one too (DQ-12,
      DAT-07)
      {id: data-kept-hot; files: desk/keeper.py, tests/unit/test_keeper*.py; after: data-keeper}
- [x] Polite fetching: the archive's limits measured, slow and resumable requests, backing
      off on refusals, raw responses cached, an alert after six hours refused (DAT-08)
      {id: data-polite; files: desk/archive.py, tests/unit/test_archive*.py; after: data-archive-spared}
- [x] The store's keeper: its cadence, a dated receipt for each run, a restart drill; each
      bar's source and arrival time kept (DQ-12, DQ-10)
      {id: data-keeper-receipts; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py, desk/keeper_receipt.py; after: data-kept-hot}
- [x] The keeper never fails beside the greenkeeper (O205; coordinator 497, Thu 3 Dec 12:3x; his Telegram 2 and 3 Dec):
      {id: data-keeper-beside-greenkeeper; files: desk/history_write.py, desk/bars.py, desk/keeper_live.py, tests/unit/test_history_write.py, tests/unit/test_bars*.py, tests/unit/test_keeper*.py; check: tests/unit/test_history_write.py::test_a_keeper_round_lands_while_a_greenkeeper_write_is_in_flight}
- [x] The keeper's roll never hangs on the hot database (O250 (a), O254 (i); coordinator 571, Fri 4 Dec): 17 keeper
      {id: data-keeper-roll-hang; files: desk/keeper_live.py, tests/unit/test_keeper*.py; check: tests/unit/test_keeper_live.py::test_a_roll_beside_a_second_writer_ends_inside_its_budget_or_names_the_holder}
- [x] **The keeper's five-minute round never touches the long database**
      {id: data-roll-from-lacking; files: desk/keeper_live.py, desk/bars.py, desk/bars_schema.py, tests/unit/test_keeper_live.py, tests/unit/test_bars.py; check: tests/unit/test_keeper_live.py::test_the_roll_copies_from_the_oldest_day_the_long_database_lacks}
      {id: data-round-no-roll; after: data-roll-from-lacking; files: desk/keeper.py, tests/unit/test_keeper_round_lock.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_keeper_round_lock.py::test_a_held_lock_on_the_long_database_never_stops_a_keeper_round}
- [x] A bar rolled up that differs from the bar held for its moment is a finding said once, never a
      general rule pinned by a fixture row, never tuned on the live line) (DQ-12)
      {id: data-clash-said-once; files: desk/history_write.py, desk/keeper.py, tests/unit/test_history_write.py, tests/unit/test_keeper*.py; check: tests/unit/test_keeper_roll.py::test_a_round_writes_the_hour_the_five_minute_bars_complete_and_no_partial_span}
- [x] **First, by his ruling of 13 November (UNI-09):**
      {id: data-isa-twins; files: desk/lines.py, tests/unit/test_lines.py, tests/unit/test_lab_universe.py; after: rungs-epon-first, data-stamp-duty; check: tests/unit/test_lines.py::test_spy_and_qqq_are_price_references_never_traded_lines}
- [x] A home for the research store on his PC, refreshed nightly, a ticker that left a list
      {id: data-research-home; files: lab/universe.py, tests/unit/test_lab_universe*.py; after: data-parked-fifth}
- [x] The hot bars' first source is the broker: he already pays for IBKR's market data, so
      not, say which setting he must turn on (DAT-02, DAT-07)
      {id: data-broker-bars; files: desk/keeper.py, tests/unit/test_keeper*.py; after: data-keeper-receipts; waits: R-DATA-9}
- [x] **An ingest that cannot pile up, by construction:**
      {id: data-ingest; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py; after: data-keeper-receipts}
- [x] **Two databases, both owned by the one store**
      {id: data-two-stores; files: desk/coverage.py, desk/history_write.py, desk/quality.py, tests/unit/test_coverage.py, tests/unit/test_history_write.py, tests/unit/test_quality.py, desk/bars.py, tests/unit/test_bars*.py, desk/keeper.py, tests/unit/test_keeper*.py, desk/bars_schema.py, lab/headstart.py, tests/unit/test_lab_headstart.py; after: data-ingest}
- [x] **THE DATA MONITOR, FIRST (his priority, 22 Nov: "data quality needs to be top priority"; "the data monitor
      {id: data-monitor; files: desk/quality.py, tests/unit/test_quality.py, desk/archive.py, tests/unit/test_archive.py, desk/history.py, tests/unit/test_history.py, desk/bars.py, desk/spans.py, tests/unit/test_bars*.py, tests/unit/test_spans.py, docs/DECISIONS.md; check: tests/unit/test_quality.py::test_a_us_hour_cell_is_rolled_from_its_five_minute_bars_never_asked_of_the_archive}
- [x] Derived spans rolled, never fetched: 15m, 30m, 1h and 4h rolled from five-minute bars and 1wk from daily,
      {id: data-rollup-hot; files: desk/rollup.py, desk/keeper.py, desk/history_write.py, tests/unit/test_rollup.py, tests/unit/test_keeper*.py, tests/unit/test_history_write.py}
- [x] Every line's newest daily bar comes from IBKR when the broker answered that day (his 'IBKR always primary';
      {id: data-ibkr-daily-newest; files: desk/keeper.py, desk/bars.py, tests/unit/test_keeper*.py, tests/unit/test_bars*.py; after: data-rollup-hot}
- [x] The history database keeps the live day's five-minute and one-minute bars from every keeper round, not once at
      {id: data-history-fine; files: desk/keeper.py, desk/keeper_live.py, tests/unit/test_keeper*.py; after: data-ibkr-daily-newest}
- [x] No missing trading day: a line's gap on a day its venue traded (SPY 2022-09-28, ISF 2012-05-28 among
      {id: data-no-missing-day; files: desk/backfill.py, desk/venues.py, tests/unit/test_backfill.py, tests/unit/test_venues*.py; after: data-monitor; check: tests/unit/test_backfill.py::test_a_planted_missing_traded_day_is_filled_and_a_named_holiday_stays_empty}
- [x] One silent broker step never stops the quality job (coordinator 523, 4 Dec; failure pattern 20): on 3 Dec
      {id: data-quality-broker-silence; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it}
- [x] One pounds-per-dollar history back to the earliest bar held, so no fold reads FAULT for a missing rate
      {id: data-pound-history; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/bars.py, tests/unit/test_bars*.py, lab/universe.py, tests/unit/test_lab_universe*.py, desk/backfill.py, tests/unit/test_backfill.py}
- [x] A missing daily bar comes from the broker first, the archive filling only what it refuses (DAT-01 DAT-05)
      {id: data-tiers; files: desk/backfill.py, tests/unit/test_backfill.py; after: data-two-stores, money-epon-room; check: tests/unit/test_backfill.py::test_the_broker_first_the_archive_for_the_rest_a_second_run_nothing}
- [x] The calendars carried past 2027, before 2027 ends
      {id: data-calendar-years; files: desk/venues.py, tests/unit/test_venues*.py}
- [x] Deep history: daily bars back to 2000 wherever the archive has them, the calendars
      re-checked on entry (DAT-03, BT-09)
      {id: data-deep-history; files: desk/bars_parts.py, desk/store.py, tests/unit/test_bars*.py, tests/unit/test_store*.py, desk/venues.py, tests/unit/test_venues*.py, lab/headstart.py, tests/unit/test_lab_headstart.py, desk/archive.py, tests/unit/test_archive*.py; after: data-calendar-years, data-polite}
- [x] A frozen feed: a week of one bar repeated is dropped and parks a recent line
- [x] A suspension recorded on its line is no gap
- [x] A one-day crash is kept and parks until recorded; only a hundredfold bar is a wrong unit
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
      {id: data-written-together; files: desk/store.py, tests/unit/test_store.py; after: data-stretched}
- [x] A pence history the archive calls pounds caught
      {id: data-pence; files: desk/store.py, tests/unit/test_store.py; after: data-written-together}
- [x] The full research universe, 5,000 and more, once the grid's first pass works
      {id: data-full-universe; files: lab/universe.py, tests/unit/test_lab_universe*.py; after: data-research-home; check: tests/unit/test_lab_universe.py::test_the_universe_holds_the_russell_1000_and_2000_from_a_published_list}
- [x] Every research line is one the broker can name
      {id: data-unlisted-lines; files: lab/universe.py, tests/unit/test_lab_universe*.py; check: tests/unit/test_lab_universe.py::test_a_line_the_broker_cannot_name_is_corrected_or_retired_with_its_reason}
- [x] Each line's UK tax a fact on the line, from one table of two rates: nil for a fund or
      an exchange-traded product, stamp duty for a UK share; the twenty lines each state nil,
- [x] The window before mid-April 2010 prepared (#1883: SESSION_YEARS 1993-2029 pinned; a five-minute bar before 2010 is refused by name, hours stay 2010-2029)
      {id: data-pre-2010; files: lab/headstart.py, tests/unit/test_lab_headstart.py; after: data-deep-history}
- [x] Coverage and quality measured: history at least twice the longest lookback for every
      the share of lines parked (DAT-03, DQ-01)
      {id: data-coverage-second; files: desk/coverage.py, tests/unit/test_coverage*.py; after: data-second-source; check: tests/unit/test_coverage.py::test_a_line_short_in_the_store_is_covered_from_the_second_source}
- [x] A second source: a gap filled and a failing feed replaced from a ranked second
      checked against the broker's price of record each day once PAPER connects (DQ-03,
      DAT-07, DAT-01, DAT-02)
      {id: data-second-source; files: desk/archive.py, tests/unit/test_archive*.py, desk/quality.py, tests/unit/test_quality*.py; after: data-polite; check: tests/unit/test_quality.py::test_a_failing_feed_is_replaced_from_the_ranked_second_source}
- [x] Dividends and corporate actions: total-return history for the ladder, the paper
      profit and the hold-the-market yardstick (UNI-07)
      {id: data-dividends; files: desk/bars.py, tests/unit/test_bars*.py; check: tests/unit/test_bars.py::test_total_return_holds_dividend_events_and_splits}
- [x] A bar the broker sent and the same bar built from its minutes, split only by the session's closing price, is
      {id: data-close-split; files: desk/history_write.py, tests/unit/test_history_write.py; waits: 2026-12-03; check: tests/unit/test_history_write.py::test_a_split_in_the_sessions_closing_price_is_one_finding_and_the_brokers_bar_stands}
- [x] Survivorship: the research list taken as it stood on each past date, with the names
      that left it, or the bias measured and stated on every verdict (BT-09)
      {id: data-survivorship; files: lab/members.py, tests/unit/test_lab_members*.py; check: tests/unit/test_lab_members.py::test_ftse350_past_members_are_recorded_and_the_bias_measured}
- [x] UK stamp duty and taxes confirmed line by line, in one table by instrument type
      (NS-05): the table is built, the five London funds confirmed, and every London line named a fund (exempt by
      {id: data-stamp-duty; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_every_london_line_has_its_confirmed_stamp_duty}
- [x] **Stamp duty seen on a contract note, shares by name, Ireland's 1%**
      {id: data-stamp-duty-named; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_every_london_share_and_irish_line_has_its_duty_by_name}
- [x] Leveraged-product lifecycle watched: an issuer's closure, a compulsory redemption or
      an ISA eligibility change on any line held or researched raises an alert (BIC-11)
      {id: data-lifecycle; files: desk/lifecycle.py, tests/unit/test_lifecycle.py; after: data-isa-twins; check: tests/unit/test_lifecycle.py::test_an_issuer_closure_on_a_held_line_raises_an_alert}
- [x] Disk watched; old research files roll off by rule (OPS-07)
      {id: data-disk-rolloff; files: desk/quality.py, tests/unit/test_quality*.py}
- [x] Old research files with no byte twin in the store are checked row by row against market.db before any roll-off
      {id: data-rolloff-rows; files: desk/quality.py, tests/unit/test_quality*.py; after: data-disk-rolloff; check: tests/unit/test_quality.py::test_rolloff_rows_writes_its_list_where_the_runner_job_reads_it}
- [x] **IBKR's capacity, no new spend, 10% kept spare** (DAT-01 DAT-05)
      {id: data-ibkr-capacity; files: desk/keeper.py, tests/unit/test_keeper*.py, desk/keeper_live.py; after: data-broker-bars; check: tests/unit/test_keeper_pace.py::test_a_polled_round_at_its_floor_asks_every_polled_line_his_ten_too}
- [x] **IBKR's 90 live streams and the measured ramp**
      {id: data-ibkr-streams; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_ninety_streamed_lines_build_minute_bars_and_a_pacing_refusal_halves_the_ramp}
- [x] **A free collector, started now, before anything uses it:** (BIC-06 DAT-01)
      {id: data-collector; files: desk/collector.py, tests/unit/test_collector.py; after: data-polite; check: tests/unit/test_collector.py::test_earnings_dates_that_disagree_between_finnhub_and_alpha_vantage_are_flagged}
- [x] **Every hole in the research store's daily history listed by one rule**
      {id: data-history-holes; files: desk/lines.py, desk/quality.py, lab/market.py, lab/history_bars.py, tests/unit/test_quality.py, tests/unit/test_lab_history_bars.py; check: tests/unit/test_lab_history_bars.py::test_every_research_lines_old_holes_are_listed_by_the_preflights_own_rule}
- [x] **Market weather recorded before it acts:** (REG-01 REG-07 STR-20)
      {id: data-weather; files: desk/weather.py, tests/unit/test_weather.py; after: data-tiers; check: tests/unit/test_weather.py::test_index_trend_and_breadth_are_recorded_each_day_from_the_desks_bars}
- [x] Daily Stooq reader into desk (card stooq-into-desk, R-RUNNER-419; design re-cut 3 Dec, docs/DECISIONS.md):
      {id: stooq-into-desk; after: money-epon-room; files: desk/daily_local.py, lab/headstart_days.py, tests/unit/test_daily_local*.py, tests/fixtures/stooq/*, desk/quality.py, tests/unit/test_quality*.py, tests/unit/test_lab_headstart*.py; check: tests/unit/test_lab_headstart_days.py::test_the_nightly_gaps_entry_fills_a_broker_missing_london_day_from_local_stooq_in_pounds}
- [x] **The S&P 500 total-return line from 1901 held for research** (BT-15)
      {id: data-shiller-line; files: lab/shiller.py, tests/unit/test_lab_shiller.py, lab/universe_history.py, tests/unit/test_lab_universe_history.py; check: tests/unit/test_lab_universe_history.py::test_the_command_puts_the_line_from_january_1901_in_the_store}
- [x] **The S&P 500 total-return line on month-end closes from 1901** (BT-15)
      {id: data-sp500-month-end; files: lab/shiller.py, tests/unit/test_lab_shiller.py, lab/universe_history.py, tests/unit/test_lab_universe_history.py; check: tests/unit/test_lab_shiller.py::test_a_month_end_bar_is_the_months_last_close_never_its_average}
- [x] Cash that earns, from 1901 (R-RUNGS-57, coordinator 527, 4 Dec; EPON's last gate with R-RUNGS-56): a
      {id: data-bills-1901; files: lab/bills.py, tests/unit/test_lab_bills.py, lab/universe_history.py, tests/unit/test_lab_universe_history.py, desk/bars_schema.py; check: tests/unit/test_lab_universe_history.py::test_the_bills_command_puts_the_rate_line_from_january_1901_in_the_store}
- [x] **The S&P 500 index's daily closes from 1983 held for research**
      {id: data-index-1983; files: lab/universe_history.py, tests/unit/test_lab_universe_history.py; after: data-bills-1901; check: tests/unit/test_lab_universe_history.py::test_the_index_command_puts_the_sp500_from_1983_in_the_store}
- [x] **A line states an inverse fund, its factor from the broker's record**
      {id: data-inverse-lines; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_an_inverse_line_states_its_factor_and_is_sized_by_its_magnitude}
- [x] **TRAWL, the 2h bar** (LAD-13 STR-03)
      {id: data-trawl-2h; files: desk/spans.py, desk/rollup.py, tests/unit/test_spans.py, tests/unit/test_rollup.py; waits: 2026-12-03; check: tests/unit/test_rollup.py::test_two_hour_bars_roll_from_the_hour_inside_the_session}




- [x] A history ask that hears no bars within its own wait is that line's named fault, and the round keeps the lines
      {id: data-history-ask-deadline; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_a_history_ask_that_hears_no_answer_in_its_wait_is_that_lines_named_fault}
- [x] Backfill's broker ask refuses that line and day, and the next source fills it, whenever the broker cannot be asked,
      {id: data-backfill-broker-refusal; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_a_closed_gateway_or_a_desk_round_refuses_the_broker_and_the_next_source_fills_it}
- [x] The nightly snapshot copies every record the desk keeps in its folder (records, stops, switch, halts, checks, order
      times) beside the ledger, so a lost disk loses no day's record (DAT-11): desk/snapshot.py:21 and :51-52 copy
      {id: data-snapshot-desk-records; files: desk/snapshot.py, tests/unit/test_snapshot.py; check: tests/unit/test_snapshot.py::test_snapshot_copies_every_record_of_the_desk_beside_the_ledger}
- [x] The collector's lock wait on the history store is named (StoreWait: the waiter, the database, the seconds) and the
      {id: data-collector-lock-named; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_a_locked_history_store_is_named_with_its_wait_and_the_other_vendors_still_land}
- [x] Bars from an old store half or more of which differ from those held are not kept, as compare's own rule says (canon
      {id: data-compare-half-differ; files: desk/compare.py, tests/unit/test_compare.py; check: tests/unit/test_compare.py::test_bars_half_of_which_differ_from_those_held_are_not_kept}

- [x] A traded line the broker lists no unit for is named as a FAULT by the history command, never left unpulled without a
      {id: data-history-unlisted-named; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_line_the_broker_lists_no_unit_for_is_named_as_a_fault_never_left_out_silently}
- [x] Each day's market breadth row says how many of the lines given it was read on, so a day read on 1 of 20 lines is
      {id: data-breadth-read-count; files: desk/weather.py, tests/unit/test_weather.py; check: tests/unit/test_weather.py::test_each_days_breadth_names_how_many_of_the_lines_given_it_was_read_on}
- [x] Rollup refuses a base timeframe it does not know, never reading it as one-minute bars (canon A2): rollup.py:48
      {id: data-rollup-base-known; files: desk/rollup.py, tests/unit/test_rollup.py; check: tests/unit/test_rollup.py::test_a_base_timeframe_the_store_does_not_know_is_refused_never_read_as_one_minute_bars}
- [x] **The Fed's and the Bank of England's decision days from 2019**
      {id: data-decision-days-2019; files: desk/venues.py, tests/unit/test_venues.py; check: tests/unit/test_venues.py::test_the_fed_and_boe_decision_days_are_known_from_2019}
- [x] **The market weather is recorded each day** (REG-07)
      {id: data-weather-recorded-daily; files: desk/weather.py, tests/unit/test_weather.py; check: tests/unit/test_weather.py::test_the_weather_command_records_each_lines_day_once_however_often_run}
- [x] **The unit rule has one home**
      {id: data-unit-rule-one-home; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_the_backfill_keeps_no_second_name_for_the_unit_rule}
- [x] **The broker's history pull stops at a desk round**
      {id: data-history-stops-at-round; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_a_pull_that_reaches_a_desk_round_asks_no_more}
- [x] **The quality record keeps its line for the pre-flight**
      {id: data-quality-record-line; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_record_run_keeps_its_one_line_for_the_preflight}
- [x] **A reader of the store never takes its write lock**
      {id: data-reader-never-writes; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_reader_opening_a_store_a_writer_holds_reads_at_once_and_writes_nothing}
- [x] **The US calendar runs from 1983, one home for every US session**
      {id: data-us-calendar-from-1983; files: desk/venues.py, tests/unit/test_venues.py; check: tests/unit/test_venues.py::test_the_us_calendar_answers_from_1983_with_gloria_shut_and_london_still_refuses_before_1993}
- [x] **The index reads its sessions from the one calendar**
      {id: data-index-one-calendar; files: lab/universe_history.py, tests/unit/test_lab_universe_history.py; after: data-us-calendar-from-1983; check: tests/unit/test_lab_universe_history.py::test_the_index_reads_its_us_sessions_from_the_one_calendar}
- [x] **The collector's macro series are read back as known at a moment** (BIC-06 REG-07)
      {id: data-macro-known-at-moment; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_a_macro_series_is_read_as_the_collector_knew_it_at_a_moment}
- [x] **The weather records the yield curve, credit spread and VIX each day** (REG-07)
      {id: data-weather-macro; files: desk/weather.py, tests/unit/test_weather.py; after: data-macro-known-at-moment; check: tests/unit/test_weather.py::test_each_days_weather_records_the_yield_curve_credit_spread_and_vix_known_by_its_close}
- [x] **The monitor's broker asks stop when a desk round starts**
      {id: data-recent-stops-at-round; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_a_monitor_pass_that_reaches_a_desk_round_asks_the_broker_no_more}
- [x] **Two vendors' earnings dates are compared as known, not only within one run**
      {id: data-earnings-disagree-as-known; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_earnings_dates_told_on_different_days_by_two_vendors_are_compared_as_known}
- [x] **The old stores' import asks "already held?" and runs line by line through one door, not two copies**
      {id: data-headstart-one-door; files: lab/headstart_days.py, lab/headstart_hours.py, lab/headstart_matrix.py, tests/unit/test_lab_headstart_days.py, tests/unit/test_lab_headstart_hours.py; check: tests/unit/test_lab_headstart_days.py::test_the_head_starts_ask_held_and_go_line_by_line_through_one_door}
- [x] **The broker-history client keeps no unused archive question**
      {id: data-history-no-lacks; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_the_history_client_keeps_no_unused_lacks_question}
- [x] **Each day's advances and declines recorded beside its breadth**
      {id: data-weather-advances-declines; files: desk/weather.py, tests/unit/test_weather.py; check: tests/unit/test_weather.py::test_each_days_advances_and_declines_are_recorded_beside_its_breadth}
- [x] **The morning audit judges a studied or watched line by its own facts, never as a plain line**
      {id: data-audit-polled-facts; files: desk/audit.py, tests/unit/test_audit.py; check: tests/unit/test_audit.py::test_a_studied_leveraged_line_is_audited_on_its_own_facts_never_as_a_plain_one}
- [x] **The backfill command fills any line the keeper polls, and names a symbol it does not know**
      {id: data-backfill-polled-lines; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_the_command_fills_a_studied_lines_day_and_names_a_symbol_it_does_not_know}
- [x] **The monitor asks the broker first for every polled line's intraday gap**
      {id: data-recent-polled-units; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_the_monitors_broker_answers_a_studied_line_never_refusing_its_unit}
- [x] **The broker's history pull reaches every polled line, not only the traded twenty**
      {id: data-history-pull-polled; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_the_history_pull_asks_and_writes_every_polled_line_studied_too}
- [x] **The data monitor watches every polled line, the pre-flight's record still the traded lines**
      {id: data-quality-polled-lines; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_the_monitor_watches_every_polled_line_and_the_record_only_the_traded}
- [x] **The keeper's broker prices a studied line's daily bars, never refusing its unit**
      {id: data-daily-broker-polled-units; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_the_keepers_broker_prices_a_studied_lines_daily_bars_never_refusing_its_unit}
- [x] **Each venue's spoken name has one home, `desk/venues.py`**
      {id: data-venues-spoken-names; files: desk/venues.py, tests/unit/test_venues.py; check: tests/unit/test_venues.py::test_every_traded_venue_has_its_spoken_name}
- [x] **The keeper names a studied line whose daily bars are stale**
      {id: data-keeper-stale-polled; files: desk/keeper.py, tests/unit/test_keeper.py, tests/unit/test_keeper_ibkr_daily.py; check: tests/unit/test_keeper.py::test_the_keeper_names_a_studied_line_whose_daily_bars_are_stale}
- [x] **The register of sources names every polled line's newest daily bar**
      {id: data-register-polled-lines; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_the_register_command_names_a_studied_lines_archive_bar_as_replaced}
- [x] **The collector keeps the three-month VIX each day** (BIC-06 REG-07)
      {id: data-macro-vix-three-month; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_the_collector_keeps_the_three_month_vix_beside_the_one_month}
- [x] **The weather records the three-month VIX beside the one-month each day** (REG-07)
      {id: data-weather-vix-term; files: desk/weather.py, tests/unit/test_weather.py; check: tests/unit/test_weather.py::test_each_days_weather_records_the_three_month_vix_known_by_its_close}
- [x] **The lab makes room: the research history's month tables enter through its one command table, no wrapper each**
      {id: data-history-month-tables-one-door; files: lab/universe_history.py, tests/unit/test_lab_universe_history.py; check: tests/unit/test_lab_universe_history.py::test_the_month_tables_enter_through_the_one_command_table_with_no_wrapper_each}
- [x] **The lab makes room: the FTSE review-announcement reader, which nothing feeds, goes**
      {id: data-members-review-unread-go; files: lab/members_feed.py, lab/members.py, tests/unit/test_lab_members_feed.py, tests/unit/test_lab_members.py; check: tests/unit/test_lab_members_feed.py::test_no_review_announcement_reader_is_kept_while_no_feed_brings_one}

- [x] **The greenkeeper and the US stream never share a gateway client id**
      {id: data-green-client-own-id; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_the_greenkeepers_client_id_is_in_the_one_table_and_no_two_jobs_share_one}
- [x] **A studied line's stale daily bars are named in the keeper's line, never its failure**
      {id: data-keeper-studied-stale-named; files: desk/keeper.py, tests/unit/test_keeper.py, docs/DECISIONS.md; check: tests/unit/test_keeper.py::test_a_studied_lines_stale_daily_bars_are_named_and_never_fail_the_keeper}
- [x] **A polled round asks a shut venue's last minutes within the settle time**
      {id: data-polled-settle-after-close; files: desk/keeper_live.py, desk/keeper.py, tests/unit/test_keeper_live.py, tests/unit/test_keeper_pace.py; check: tests/unit/test_keeper_live.py::test_a_polled_round_after_a_close_asks_the_shut_venues_lines_within_the_settle_time}
- [x] **The hover's cells are one list, each span judged once**
      {id: data-hover-cells-judged-once; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_the_hovers_cells_are_one_list_each_span_judged_once}
- [x] **A US line whose newest bar finished ten minutes ago is never set aside as late**
      {id: data-park-reads-ended-bars; files: desk/keeper.py, tests/unit/test_keeper_park.py; check: tests/unit/test_keeper_park.py::test_a_line_whose_newest_bar_ended_ten_minutes_ago_is_never_parked_as_late}
- [x] **A slow history farm costs London's five-minute round one wait, never one wait per line**
      {id: data-london-round-side-by-side; after: paper-history-own-wait; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_round_whose_every_line_answers_slowly_ends_within_one_wait_and_keeps_every_line}
- [x] **A store read that cannot finish names itself and ends, never hanging its job until the runner kills it**
      {id: data-store-read-deadline; files: desk/bars.py, desk/bars_parts.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_store_read_past_its_deadline_raises_storewait_naming_the_line}
- [x] **A line the live round leaves silent is its IBKR history bar or a named gap, never a quiet substitute**
      {id: data-live-silent-line-named; after: data-london-round-side-by-side; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_silent_line_keeps_its_ibkr_history_bar_and_a_down_farm_is_a_named_gap}
- [x] **The hover reads RED while the gateway is down, never fresh and never only UNKNOWN**
      {id: data-hover-gateway-down-red; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_gateway_down_past_its_restart_reads_red_on_the_hover_naming_since_when}
- [x] **A daily line the broker never answered is asked again on every call until it answers, never left stale for the day**
      {id: data-unasked-daily-asked-again; files: desk/keeper_round.py, tests/unit/test_keeper_ibkr_daily.py; check: tests/unit/test_keeper_ibkr_daily.py::test_a_line_the_broker_never_answered_is_asked_again_after_six_tries_and_a_set_aside_one_is_not}
- [x] **A slow history farm costs the one-minute round one wait, never one wait per line**
      {id: data-minute-round-side-by-side; files: desk/keeper_live.py, desk/live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_minute_round_whose_lines_answer_slowly_ends_within_one_wait_and_keeps_both}
- [x] **A minute the live store refuses is named and the resident stream goes on, its held trades kept for the next minute**
      {id: data-stream-locked-minute-named; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_minute_the_locked_store_refuses_is_named_and_the_stream_keeps_its_trades_for_the_next}
- [x] **A line the live round cannot get says it was IBKR's history question that went unanswered, and the gateway's words, never "no real-time data"**
      {id: data-live-refusal-names-history; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_line_the_history_farm_leaves_unanswered_is_named_a_history_wait_never_real_time_data}
- [x] **A daily line whose newest bar came from the archive says IBKR's own words for refusing it, never "IBKR not asked"**
      {id: data-daily-refusal-names-ibkr; files: desk/keeper_round.py, tests/unit/test_keeper_ibkr_daily.py; check: tests/unit/test_keeper_ibkr_daily.py::test_a_line_the_broker_refused_names_ibkrs_own_words_beside_its_archive_bar}
- [x] **A slow history farm costs a polled round one wait, never one wait per line**
      {id: data-polled-round-side-by-side; files: desk/live.py, desk/keeper.py, desk/keeper_live.py, tests/unit/test_keeper_live.py, tests/unit/test_keeper_pace.py; check: tests/unit/test_keeper_live.py::test_a_polled_round_whose_lines_answer_slowly_ends_within_one_wait_per_client_and_keeps_every_line}
- [x] **The one-minute round finishes within its minute, naming any line IBKR's history service hasn't answered, instead of being killed by the runner**
      {id: data-minute-round-own-deadline; files: desk/keeper_live.py, desk/live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_minute_round_whose_line_answers_past_its_deadline_ends_in_time_naming_it_and_keeps_the_other}
- [x] **The one-minute keeper's question to the gateway ends inside the job's 55 seconds, so a slow history answer is a named stale line, never the whole job killed with nothing kept**
      {id: data-minute-question-callers-limit; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_minute_question_ends_within_the_live_jobs_limit_never_the_doors_120_seconds}
- [x] **The five-minute round's question to the gateway ends inside the keeper job's 240 seconds, so a slow history answer is a named stale line, never the whole London or US round killed with nothing kept**
      {id: data-five-minute-question-callers-limit; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_five_minute_question_ends_within_the_keeper_jobs_limit_never_the_doors_120_seconds}
- [x] **The data-quality red line says which price source refused each hole it could not fill, and its words**
      {id: data-quality-red-names-refusals; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_hole_a_source_refused_is_named_with_that_sources_words_in_the_red_line}
- [x] **A daily or intraday history question waits long enough to hear IBKR's answer, and one late line never costs the lines after it**
      {id: data-history-answer-heard; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_an_answer_at_thirty_seconds_is_kept_and_a_silent_line_costs_no_other_line}
- [x] **A read of the store that stalls ends within its own limit and says what it waited on, so one stuck read never holds EPON, the greenkeeper and the quality job together**
      {id: data-stalled-read-ends-on-the-clock; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_read_blocked_before_its_first_step_ends_within_its_limit_and_names_its_line}
- [x] **A daily line that neither IBKR nor the free archive gave is named in the keeper's miss with both sources' own words, never only "refused by the archive"**
      {id: data-daily-miss-names-both-sources; files: desk/keeper.py, tests/unit/test_keeper_ibkr_daily.py; check: tests/unit/test_keeper_ibkr_daily.py::test_a_line_neither_ibkr_nor_the_archive_gave_names_both_sources_words_in_the_miss}
- [x] **When the live five-minute database is locked, a refused round always names the round holding it, never "holder unknown"**
      {id: data-holder-note-outlives-the-hold; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_rounds_holder_note_is_cleared_only_after_its_hold_is_released}
- [x] **The one-minute keeper's lookup of how the broker lists its lines ends inside the job's 55 seconds beside its bars question, so a slow lookup is a named refusal, never the whole job killed every minute**
      {id: data-minute-listing-callers-limit; after: paper-listing-callers-deadline, money-listing-stand-in-takes-the-limit; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_minute_rounds_listing_lookup_ends_within_the_live_jobs_limit_beside_its_bars_question}
- [x] **A London or US line whose five-minute question runs out its 45 seconds is named stale at once, never asked the same question a second time, so a slow history farm costs the round one wait per batch and the round ends inside the keeper's 240 seconds**
      {id: data-five-minute-timeout-asked-once; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_line_whose_five_minute_question_runs_out_its_time_is_named_at_once_never_asked_again}
- [x] **The resident US stream hears trades all session long, through quiet spells, never only the door's first 150 seconds**
      {id: data-stream-hears-through-quiet-spells; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; after: paper-quiet-wait-leaves-the-wire-readable; check: tests/unit/test_keeper_live.py::test_the_resident_stream_keeps_a_trade_that_comes_after_a_quiet_spell_and_the_doors_default_limit}
- [x] **A polled round whose lines answer slowly ends inside the runner's 30 minutes, naming each unanswered line, never the whole round killed with nothing said**
      {id: data-polled-round-own-deadline; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_polled_round_whose_line_answers_past_its_deadline_ends_in_time_naming_it_and_keeps_the_others}
- [x] **The keeper's five-minute round stops waiting after its own time limit, names each London or US line that did not answer, and keeps the rest, so one slow broker answer can no longer get the whole keeper job killed at 240 seconds**
      {id: data-five-minute-round-own-deadline; files: desk/keeper_live.py, desk/keeper.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_five_minute_round_whose_line_answers_past_its_deadline_ends_in_time_naming_it_and_keeps_the_others}
- [x] **Years of five-minute and one-minute prices for seven easily traded lines, free from IBKR, so a short-term rule can be judged on them at all**
      {id: data-deep-minute-bars; files: desk/lines.py, desk/history.py, desk/history_write.py, tests/unit/test_history_write.py, tests/unit/test_history.py; check: tests/unit/test_history_write.py::test_a_deep_pull_stopped_part_way_goes_on_where_it_stopped_and_asks_no_page_twice}
- [x] **A price job whose database read ran past its time limit ends as soon as its work is done, never kept alive until the stuck read finishes, so the one-minute keeper stops being killed at 55 seconds after reporting "0 stale"**
      {id: data-stuck-read-never-holds-the-exit; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_job_whose_store_read_ran_out_its_limit_ends_at_once_never_held_by_the_stuck_read}
- [x] **A line the free archive refuses is asked again only on the same capped calls as a parked line, then left until tomorrow, so the keeper stops asking the archive 32 times a day for 14 lines it keeps refusing**
      {id: data-archive-refusal-asked-capped; files: desk/keeper_round.py, tests/unit/test_keeper.py; check: tests/unit/test_keeper.py::test_a_line_the_archive_refused_on_every_call_is_asked_no_more_after_its_tries_that_date}
- [x] **A line the free archive refused on every call is asked no more that date after the same six calls a parked line gets, so the keeper stops asking the archive 32 times a day for 14 lines it keeps refusing (re-cuts the set-aside data-archive-refusal-asked-capped: the cap goes in `keeper.round`, never in `desk/keeper_round.py`)**
      {id: data-archive-refusal-capped-in-round; files: desk/keeper.py, tests/unit/test_keeper.py; check: tests/unit/test_keeper.py::test_a_line_the_archive_refused_on_every_call_is_asked_no_more_after_its_tries_that_date}
- [x] **The greenkeeper's pass over the lines ends inside one time limit and names the lines it did not reach, so a slow store never holds the job until the runner kills it at 3300 seconds with the rest of the pass unsaid**
      {id: data-greenkeeper-pass-own-deadline; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_greenkeeper_pass_past_its_limit_stops_and_names_the_lines_it_did_not_reach}
- [x] **A locked store names the file and the job that holds it, the roll too**
      {id: data-locked-store-names-holder; files: desk/bars.py, desk/keeper_live.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_keeper_roll.py::test_a_writer_refused_beside_a_roll_is_told_the_long_file_and_the_rolls_name}
- [x] **The roll holds the long database only while it writes, so headstart's round begins beside it**
      {id: data-roll-reads-before-its-lock; after: data-locked-store-names-holder; files: desk/keeper_live.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_keeper_roll.py::test_a_writer_on_the_long_database_begins_its_round_while_the_roll_still_reads}
- [x] **The three rounds' deadline tests run on a wait they are handed, never the wall clock**
      {id: data-round-deadline-on-a-handed-wait; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_rounds_deadline_is_the_wait_it_is_handed_never_the_wall}
- [x] **A polled round whose lines answer slowly is proved to ask them side by side by counting how many asks are in flight at once, never by the stopwatch, so the keeper's timing tests stay green on a loaded PC and the archive-cap card can ship (re-cuts the set-aside data-archive-refusal-capped-in-round: its ship was refused with four wall-clock tests in `test_keeper_live.py` red under load)**
      {id: data-keeper-live-timing-tests-count-not-clock; files: tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_polled_round_whose_lines_answer_slowly_asks_them_side_by_side_by_the_count_never_the_clock}
- [x] **A day's price in another unit is never let into the history, whichever door brings it**
      {id: data-judge-one-unit-at-the-writer; files: desk/bars.py, desk/history_write.py, tests/unit/test_bars.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_day_in_pence_among_pounds_never_lands_through_a_pull_and_is_named}
- [x] **The days already held in another unit are set aside, asked for again, and every line still broken is named**
      {id: data-judge-held-days-one-unit; after: data-judge-one-unit-at-the-writer; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_held_days_in_another_unit_are_set_aside_and_asked_again_and_a_long_run_is_named}
- [x] **The price store's reads and their time limit have a home of their own, apart from the one writer**
      {id: data-price-reads-own-home; after: data-judge-held-days-one-unit; files: desk/bars.py, desk/bars_read.py, manifest/data.toml, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_the_prices_reads_have_a_home_of_their_own_and_the_writer_only_writes}
- [x] **The ten funds the four strategies are scored on are kept with their dividends in, beside their prices as traded**
      {id: data-judge-funds-dividends-kept; after: data-judge-broad-funds-held; files: lab/universe.py, tests/unit/test_lab_universe.py; check: tests/unit/test_lab_universe.py::test_the_ten_scored_funds_are_kept_with_dividends_beside_their_prices_as_traded}
- [x] **A line's old rows with dividends taken out are replaced by the archive's as-traded ones, so one history has one kind of price**
      {id: data-old-rows-one-kind-of-price; after: data-judge-held-days-one-unit; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_old_rows_with_dividends_out_are_replaced_by_the_archives_as_traded_ones_and_kept_as_corrections}
- [x] **The research lines' old rows are brought to the as-traded price too, so many a run**
      {id: data-old-rows-research-list; after: data-old-rows-one-kind-of-price; files: lab/headstart_days.py, tests/unit/test_lab_headstart_days.py; check: tests/unit/test_lab_headstart_days.py::test_the_research_lists_old_rows_are_replaced_so_many_a_run_and_the_next_run_goes_on}
- [x] **A held price short of the last session fails a check** (LAD-01)
      {id: data-store-hot-check; files: lab/store_hot.py, manifest/data.toml, tests/unit/test_lab_store_hot.py; check: tests/unit/test_lab_store_hot.py::test_a_held_cell_short_of_the_last_ended_session_is_named_by_span_and_ends_one}
- [x] **A century of month-end US share returns and cash rates is held** (LAD-01)
      {id: data-month-end-long-history; files: lab/longrun.py, manifest/data.toml, tests/unit/test_lab_longrun.py; check: tests/unit/test_lab_longrun.py::test_month_end_history_is_kept_whole_and_a_missing_month_is_refused_by_name}
- [x] **A studied fund that no source prices any more is said once a day by name, and the data light is judged on the lines the desk trades or tests**
      {id: data-silent-studied-line-said-apart; files: desk/quality.py, desk/quality_kinds.py, tests/unit/test_quality_kinds.py; check: tests/unit/test_quality_kinds.py::test_a_studied_line_no_source_prices_is_named_apart_and_a_traded_one_still_turns_the_light_red}
- [x] **What the broker cannot give of a line's short bars is asked of Yahoo, so a research line's gap is filled from the free archive and marked as its own**
      {id: data-store-fill-asks-yahoo-next; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_span_the_broker_cannot_give_is_filled_from_the_archive_under_its_own_source_and_never_over_a_held_moment}
- [x] **A line the desk knows but holds no price of is counted and named beside the store's two figures, so neither can read green over it**
      {id: data-store-fill-names-never-held; after: data-store-fill-asks-yahoo-next; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_known_line_that_holds_no_bar_is_counted_and_named_beside_the_fresh_figure}
- [x] **The broad funds the eight strategies are judged on are held whole, each beside the London fund a UK account may buy**
      {id: data-judge-broad-funds-held; after: data-judge-one-unit-at-the-writer; files: lab/universe.py, tests/unit/test_lab_universe.py; check: tests/unit/test_lab_universe.py::test_each_broad_fund_names_its_london_twin_and_both_are_on_the_list_the_history_is_kept_for}
- [x] **Every job that writes the price store takes its lock, says who it is and lets go in one block of code, so a job told to wait always hears which store and whose, and a name tag never ends a price round**
      {id: data-one-store-hold; files: desk/bars.py, desk/bars_parts.py, desk/keeper_live.py, tests/unit/test_bars.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_bars.py::test_a_round_a_migration_and_a_roll_hold_the_store_one_way_and_a_tag_that_cannot_be_written_ends_none}
- [x] **The five-minute and the one-minute question to the broker are one question asked at two sizes, so a fix to one reaches the other and a line's failure is told in the same words in both rounds**
      {id: data-one-live-question; files: desk/live.py, tests/unit/test_live.py; check: tests/unit/test_live.py::test_a_line_the_broker_fails_is_told_alike_by_the_five_minute_and_the_one_minute_question}
- [x] **A store opened only to gain a table or a day mark leaves the same note a round leaves while it holds the write lock, so a keeper refused by it is told who held the store and never "holder unknown"**
      {id: data-opener-migration-names-itself-as-holder; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_store_an_opener_is_migrating_names_that_opener_as_its_holder_to_a_refused_round}
- [x] **Every way a time-limited read of the price store can end, and the note of who holds the store, is settled by one rule with one test each, so the keeper's jobs stop meeting them one fix at a time (re-cuts the set-aside g13-desk/bars.py-2026-12-12: no further per-ending fix, the test drives them all)**
      {id: data-bars-every-ending-of-a-read-once; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_every_ending_of_a_time_limited_store_read_reaches_its_caller_once_with_nothing_printed}
- [x] **One ask of the free archive ends inside one overall time limit, its back-off waits included, and names the line it gave up on, so a slow or trickling archive never holds the keeper's step until the runner kills it at 240 seconds with the rest of the round unsaid**
      {id: data-archive-ask-own-deadline; files: desk/archive.py, tests/unit/test_archive.py; check: tests/unit/test_archive.py::test_an_ask_whose_answer_trickles_or_whose_waits_run_long_ends_at_one_limit_naming_the_line}
- [x] **The greenkeeper's quality line ends with the run's own time, green or red, so a pass that died days ago never reads as today's green** (GOV-13 OPS-04)
      {id: data-quality-monitor-says-when; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_every_line_the_quality_monitor_prints_ends_with_the_runs_own_time_green_or_red}
- [x] **When the broker cannot be asked for every line at once, the lines the desk trades are asked before the watched and studied ones, so a short call never leaves a traded line's bars behind** (GOV-13)
      {id: data-traded-lines-asked-first; files: desk/keeper_rotate.py, tests/unit/test_keeper.py; check: tests/unit/test_keeper.py::test_a_short_call_asks_the_traded_lines_before_the_watched_and_studied_and_still_rotates_past_a_refused_line}
- [x] **A job that takes the long price database writes its holder note even while another job is reading or clearing the old note, so the headstart job never dies on a refused note file and goes unrun until main moves again (a Windows file held open, failure pattern 19: no retry, no sleep)**
      {id: data-holder-note-written-beside-a-reader; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_holder_note_is_left_while_a_reader_holds_the_old_one_open_and_the_next_holder_is_never_refused}
- [x] **The quality monitor's whole run, the greenkeeper's holes check before the fill and after it included, ends inside one time limit and names the step and the lines it did not reach, so a slow store never holds the job until the runner kills it with "its pass never ended" (re-cuts the set-aside fault-1873071746: the greenkeeper's FAULT came twice in 24 h in its step 'holes after'; `history_write.green` already stops at `PASS_SECONDS` and names the lines it left, `desk/quality.py` `monitor` has no limit on its audits)**
      {id: data-quality-monitor-own-deadline; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_monitor_past_its_limit_cuts_a_step_part_way_and_reads_red_naming_the_lines_left}
- [x] **A settled day whose bar every source either gave nothing for or offered and the store judged unfit is kept as answered and asked no more until its keep ends, so the gap-filler's first pass after midnight stops re-asking the same dead days of a few studied US shares and ends inside its limit (re-cuts the set-aside fault-3796370822: GREENKEEPER hung in its step 'judged' twice in 24 h; cause: `backfill._accepted` returns the store's fault words for an unfit bar, never `EMPTY`, so `fill` never keeps the day, while a broker busy or closed refusal still never counts)**
      {id: data-backfill-unfit-day-kept-answered; files: desk/backfill.py, tests/unit/test_backfill.py; check: tests/unit/test_backfill.py::test_a_settled_day_the_store_judged_unfit_for_every_source_is_kept_answered_and_not_asked_again}
- [x] **The Gateway's own nightly restart (02:55 to 03:15 UK) reads as UNKNOWN on the hover and ends the job clean, with no red job and no alarm; only a Gateway down outside that window reads RED**
      {id: data-hover-restart-window-quiet; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_the_gateways_own_restart_reads_unknown_and_ends_the_hover_clean_with_no_alarm}
- [x] **An old store's import into the five-minute database takes the write lock one line at a time, so a keeper round (one-minute, polled or streamed) begins between two lines of the headstart and is never refused for the whole import ("held by: job headstart", six keeper jobs on 11-12 Dec)**
      {id: data-headstart-lock-one-line-at-a-time; files: lab/headstart.py, tests/unit/test_lab_headstart.py; check: tests/unit/test_lab_headstart.py::test_a_keeper_round_begins_between_two_lines_of_an_old_stores_import}
- [x] **A cell of a line and span that every source answered empty today is not asked again until tomorrow, so the greenkeeper stops spending 446 asks a pass on 52 cells (LXP one-minute) that no source holds and landing none**
      {id: data-cell-answered-empty-not-asked-again; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_an_intraday_cell_every_pull_answered_empty_is_not_asked_again_that_day}
- [x] **Five-minute bars missing from a venue's last ended session are asked of the broker's history and written, so a feed outage on one afternoon (SPY, nine bars from 11 Dec) is filled and the data hover stops reading RED all night over bars a source holds**
      {id: data-hover-venue-outage-bars-pulled; after: data-cell-answered-empty-not-asked-again; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_five_minute_bars_missing_from_a_venues_last_session_are_pulled_from_the_broker_and_written}
- [x] **A finding of the quality monitor carries its kind beside its words, so what is asked, told or waited on is decided by the kind and never read out of the sentence**
      {id: data-finding-carries-its-kind; files: desk/quality.py, tests/unit/test_quality.py, tests/unit/test_quality_kinds.py; check: tests/unit/test_quality_kinds.py::test_every_kind_of_finding_says_by_its_kind_whether_it_is_asked_told_or_waited_on}
- [x] **The data quality job's exit, its record's exit and the alarm's text are decided by each finding's kind, never by reading its sentence, so a reworded message can no longer turn a red job green or change what the alarm says**
      {id: data-quality-cell-typed-kind; after: data-finding-carries-its-kind; files: desk/quality.py, desk/quality_kinds.py, tests/unit/test_quality_kinds.py; check: tests/unit/test_quality_kinds.py::test_every_kind_of_cell_the_hover_names_says_once_whether_it_is_pulled_and_whether_it_alarms}
- [x] **The greenkeeper's escalation can again ask the quality module for the kind of a red cell, so the job stops dying on a missing name (re-cuts the refused data-quality-kind-still-answers-the-job, which named a test file DATA may not change)**
      {id: data-quality-kind-answers-the-job; files: desk/quality.py, tests/unit/test_quality_kinds.py; check: tests/unit/test_quality_kinds.py::test_the_kind_of_a_finding_is_answered_to_the_job_that_asks_it_for_every_kind}
- [x] **The store accepts prices from Kenneth French's data library under that library's own name**
      {id: data-french-library-source; files: desk/bars_schema.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_month_from_the_french_library_is_written_and_read_back_under_its_own_source}
- [x] **A century of month-end US share returns and cash rates is held**
      {id: data-month-end-history-kept; after: data-french-library-source; files: lab/longrun.py, manifest/data.toml, tests/unit/test_lab_longrun.py; check: tests/unit/test_lab_longrun.py::test_month_end_history_is_kept_whole_and_a_missing_month_is_refused_by_name}
- [x] **The other broad kinds' month-end history card waits on the card that can now be built, not on the set-aside one (re-cuts data-month-end-broad-kinds, which waits on the set-aside data-month-end-long-history and so never runs)**
      {id: data-month-end-kinds-recut; after: data-month-end-history-kept; files: lab/longrun_kinds.py, manifest/data.toml, tests/unit/test_lab_longrun_kinds.py; check: tests/unit/test_lab_longrun_kinds.py::test_each_kind_is_held_from_a_named_free_source_or_listed_as_missing}
- [x] **A greenkeeper pass whose every red cell is already rested for the day asks nothing and reads as resting, never as a failed job**
      {id: data-greenkeeper-all-resting-ends-clean; after: data-cell-no-source-holds-rests; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_pass_whose_only_red_cells_all_rest_for_the_day_asks_nothing_and_ends_clean_naming_them}
- [x] **The day's live US minute stream goes on after the gateway says its contract-lookup farm broke and came back, never ends for the day**
      {id: data-stream-redials-after-farm-news; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_stream_the_gateway_tells_a_farm_broke_asks_again_and_keeps_the_trades_it_held}
- [x] **A thin London line that is quiet is told as quiet by the one-minute round, never as a missed bar (re-cuts the set-aside data-thin-line-quiet-never-missed)**
      {id: data-keeper-live-quiet-line-told-quiet; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; check: tests/unit/test_keeper_live.py::test_a_thin_line_with_a_clean_answer_older_than_two_minutes_is_quiet_while_a_busy_line_or_a_refused_one_is_missed}
- [x] **The store-hot check says for each short cell whether the fill asked for it since its session ended and what came back, so a red hot check names its cause**
      {id: data-hot-check-names-the-fills-last-ask; files: lab/store_hot.py, tests/unit/test_lab_store_hot.py; check: tests/unit/test_lab_store_hot.py::test_a_short_cell_is_named_with_the_fills_last_ask_of_it_or_that_none_was_made_and_the_check_still_fails}
- [x] **The greenkeeper walks every polled line's one-minute and five-minute history back as far as IBKR gives, a few pages a pass, so every ticker has years of minute bars for the intraday ladder, not seven US lines by hand**
      {id: data-greenkeeper-deep-minutes-every-line; files: desk/history_write.py, tests/unit/test_history_write.py; check: tests/unit/test_history_write.py::test_a_greenkeeper_pass_walks_each_polled_lines_minutes_back_from_its_oldest_bar_and_never_asks_a_page_twice}
- [x] **The old stores' days the history lacks for the desk's own lines are taken in, and a count says what each still holds that the history does not, so each can be deleted at zero**
      {id: data-old-stores-gaps-into-history; files: lab/headstart.py, tests/unit/test_lab_headstart.py; check: tests/unit/test_lab_headstart.py::test_the_old_stores_missing_days_of_a_desk_line_enter_the_history_and_the_count_of_what_they_lack_falls_to_the_refused}
- [x] **A line a gateway drop left unread is asked again at the keeper's next call, so the crash watch is never blind for more than one look after the gateway answers again**
      {id: data-refused-line-asked-next; files: desk/keeper.py, desk/keeper_rotate.py, desk/keeper_round.py, tests/unit/test_keeper_live.py, tests/unit/test_keeper.py; check: tests/unit/test_keeper_live.py::test_a_line_refused_at_a_reconnect_is_asked_first_on_the_next_call}
- [x] **The nightly backup keeps the two newest complete copies and no part-built one older than them**
      {id: data-backup-keeps-two; files: desk/snapshot.py, tests/unit/test_snapshot.py; check: tests/unit/test_snapshot.py::test_the_nightly_copy_leaves_the_two_newest_complete_copies_and_no_older_part_built_one}
- [x] **The newest backup is restored each night into a scratch folder and shown whole: its databases open and hold what the live ones held**
      {id: data-backup-restored-each-night; after: data-backup-keeps-two; files: desk/snapshot.py, tests/unit/test_snapshot.py; check: tests/unit/test_snapshot.py::test_the_newest_copy_is_restored_and_shown_whole_and_one_missing_a_bar_is_named}
- [x] **The store fill brings missing daily bars first**
      {id: data-store-fill-brings-the-daily-first; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_missing_daily_bar_is_brought_first_and_the_short_bars_land_in_the_same_pass}
- [x] **A lower-ranked price feed never takes the place of the broker's own bar, at any bar size (root-blocker row 253)**
      {id: data-feeds-ranked-broker-first; files: desk/bars.py, desk/bars_form.py, desk/bars_schema.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_lower_ranked_feed_never_takes_the_place_of_the_brokers_bar}
- [x] **A line records whether dividends are in**
      {id: data-adjusted-twin-is-recorded; files: desk/lines.py, desk/archive.py, lab/universe.py, tests/unit/test_archive.py; check: tests/unit/test_archive.py::test_whether_a_lines_prices_take_in_dividends_is_recorded_on_it_never_read_from_its_name}
- [x] **A drifted price store is refused**
      {id: data-drifted-store-refused; files: desk/bars.py, desk/bars_schema.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_store_whose_bar_table_has_drifted_is_refused_by_name_before_a_round_begins}
- [x] **One ticker on one market has one set of facts**
      {id: data-one-ticker-one-set-of-facts; files: desk/lines.py, lab/universe.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_one_ticker_listed_twice_with_different_facts_is_refused_by_name}
- [x] **The store fill asks for the finest spans the hot check counts**
      {id: data-fill-owes-every-span-the-hot-check-counts; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_line_short_on_its_finest_spans_is_owed_a_one_minute_and_a_five_minute_ask_and_its_two_and_ten_minute_spans_are_asked_or_rolled}
- [x] **The greenkeeper looks at every timeframe, 1-minute through weekly, for every line it holds**
      {id: data-greenkeeper-owes-every-short-span; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_line_with_stale_one_two_five_and_ten_minute_bars_is_owed_each_of_them}
- [x] **A data-quality fault parks only its own line, and the readers of the quality score are one closed list with no sizing, gate or halt among them** (DQ-07)
      {id: data-quality-score-readers-closed; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_only_the_named_per_line_readers_read_the_quality_score_and_no_sizing_gate_or_halt_does}
- [x] **Each short timeframe's history is owed back as far as its free source holds**
      {id: data-span-depth-owed-in-its-own-home; files: desk/store_depth.py, tests/unit/test_store_depth.py, manifest/data.toml; check: tests/unit/test_store_depth.py::test_short_spans_held_only_from_14_dec_are_owed_back_to_their_sources_furthest_day}
- [x] **Every line the desk's data modules judge comes from the instrument master, never built by hand** (UNI-02 UNI-06)
      {id: data-lines-built-only-by-the-master; files: desk/lines.py, desk/audit.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_no_data_module_of_the_desk_but_the_master_builds_a_line}
- [x] **The greenkeeper fills each timeframe back to the furthest day its free source holds, not only forward from the newest bar**
      {id: data-greenkeeper-fills-each-span-back-to-its-source-depth; files: desk/store_fill.py, desk/store_depth.py, tests/unit/test_store_fill.py, tests/unit/test_store_depth.py; check: tests/unit/test_store_fill.py::test_a_one_minute_span_fresh_at_its_end_but_held_only_from_its_last_day_is_asked_back_to_its_sources_furthest_day}
- [x] **The greenkeeper asks for each short timeframe back to the furthest day its source holds, not only its newest end**
      {id: data-greenkeeper-asks-each-span-to-its-depth; files: desk/store_fill.py, desk/store_depth.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_line_whose_current_one_minute_bars_start_short_of_their_sources_depth_is_asked_back_to_it}
- [x] **The research list and the desk's own list agree on every fact about a ticker they both hold** (TST-10)
      {id: data-research-list-agrees-with-the-master; files: lab/universe.py, tests/unit/test_lab_universe.py; check: tests/unit/test_lab_universe.py::test_a_ticker_held_by_the_research_list_and_the_master_with_other_facts_is_named_by_its_fact}
- [x] **No desk or research code works out a ticker's currency, venue, unit or leverage from its name** (UNI-06)
      {id: data-no-fact-read-from-a-tickers-name; after: data-lines-built-only-by-the-master; files: desk/lines.py, tests/unit/test_lines.py; check: tests/unit/test_lines.py::test_no_code_reads_a_tickers_facts_from_its_name_and_a_planted_reading_is_named}
- [x] **The research list takes each ticker's facts from the desk's master list, never its own typed copy**
      {id: data-research-facts-from-the-master; files: lab/universe.py, tests/unit/test_lab_universe.py; check: tests/unit/test_lab_universe.py::test_a_research_line_takes_the_masters_facts_and_its_venues_currency_never_its_own_typed_copy}
- [x] **Two- and ten-minute history is built back from the older one-minute bars the store already holds**
      {id: data-two-and-ten-minute-bars-built-back; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_two_and_ten_minute_bars_begun_late_are_built_from_the_older_one_minute_bars_held}
- [x] **The store's hot check says which short timeframes begin too late, not only which end too early**
      {id: data-hot-check-tells-each-spans-depth; files: lab/store_hot.py, tests/unit/test_lab_store_hot.py; check: tests/unit/test_lab_store_hot.py::test_a_span_fresh_at_its_end_but_begun_weeks_after_its_source_is_told_too_shallow}
- [x] **The greenkeeper asks for two-minute and ten-minute bars back to the furthest day their own source holds, not only as far as the one-minute bars reach**
      {id: data-two-and-ten-minute-bars-asked-to-their-own-depth; files: desk/store_fill.py, desk/store_depth.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_two_and_ten_minute_bars_held_only_as_deep_as_the_one_minute_are_asked_back_to_their_own_sources_depth}
- [x] **A nightly data check left red is checked again by the next pass, so one silent night at the broker does not cost a trading day**
      {id: data-red-quality-record-checked-again; files: desk/quality.py, tests/unit/test_quality_record.py; check: tests/unit/test_quality_record.py::test_a_record_left_red_by_a_silent_broker_is_checked_again_by_the_next_pass_and_a_wrong_close_stays_red}
- [x] **The night collector names itself on the price database while it writes, so a job it refuses is told who holds it**
      {id: data-collector-names-itself-holding-the-store; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_a_waiter_refused_while_the_collector_writes_the_history_store_is_told_the_collectors_pid_and_source}
- [x] **The store's hot check counts the short timeframes with sessions missing in their middle, and names the first missing day**
      {id: data-hot-check-tells-holes-mid-history; files: lab/store_hot.py, tests/unit/test_lab_store_hot.py; check: tests/unit/test_lab_store_hot.py::test_a_span_with_a_week_missing_in_its_middle_is_counted_and_named_by_its_first_missing_session}
- [x] **The free collector names itself on the price database while it writes, so a job kept waiting is told who held it**
      {id: data-collector-names-itself-on-the-store; files: desk/collector.py, tests/unit/test_collector.py; check: tests/unit/test_collector.py::test_the_collector_names_itself_on_the_price_store_while_it_writes_and_clears_its_name_after}
- [x] **A London price kept in the wrong unit is named by line and day in the research history check, for every London line the board judges**
      {id: data-research-check-names-wrong-unit-closes; files: lab/universe_history.py, lab/universe.py, tests/unit/test_lab_universe_history.py; check: tests/unit/test_lab_universe_history.py::test_a_london_research_lines_close_in_another_unit_is_named_by_line_and_day}
- [x] **The nightly data check reads both price databases, so a week missing in the middle of a line's older short bars reads red**
      {id: data-quality-reads-holes-in-both-databases; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_week_missing_mid_history_in_the_long_databases_one_minute_bars_reads_red_naming_its_first_session}
- [x] **Each London line whose price unit no kept broker listing gives is named by line, before it can turn the morning price check red**
      {id: data-london-lines-without-a-listing-named; files: desk/quality_listed.py, manifest/data.toml, tests/unit/test_quality_listed.py; check: tests/unit/test_quality_listed.py::test_a_london_line_with_no_kept_listing_is_named_and_one_kept_is_not}
- [x] **The store audit, refused by a price database another job is writing, names the job that holds it**
      {id: data-audit-names-the-store-holder; files: desk/audit.py, tests/unit/test_audit.py; check: tests/unit/test_audit.py::test_an_audit_refused_by_a_held_database_names_its_holder}
- [x] **A line whose first stored days are in dollars has those days named as the wrong unit, never the correct pound days after them**
      {id: data-first-days-in-dollars-named-not-the-rest; outcome: ag; goal: AG; files: desk/store_parts.py, desk/store.py, tests/unit/test_store_rules.py; evidence: his-2026-12-21; check: tests/unit/test_store_rules.py::test_a_lines_first_days_in_dollars_are_the_days_named_never_the_pound_days_after_them}
- [x] **A London line's price unit is known from the newest broker listing any job of the desk kept, the history job's too**
      {id: data-line-unit-read-from-every-kept-listing; outcome: fl; goal: FL; files: desk/quality_listed.py, manifest/data.toml, tests/unit/test_quality_listed.py; evidence: his-2026-12-21; check: tests/unit/test_quality_listed.py::test_a_london_line_whose_listing_only_the_history_job_kept_is_not_named_unlisted}
- [ ] **The collector turns a London vendor price by that one reader, so a line newly made tradable is not refused on its first morning** Root-blocker row 450. A vendor's price whose unit is not known is refused by name and turns the morning canary red, which halts all buying; a line moved to traded has no listing in the trading desk's folder until the desk first runs with it, though the history job has kept its listing for weeks.
  Must be true: the collector takes each line's price unit from the data lane's one reader of kept listings, so a London price is turned into pounds by a listing the history job kept when the trading desk kept none. A line with no listing kept anywhere is still refused by name, and a price a hundred times out is still red at the canary.
  Seen failing: 21 Dec 2026: the real-price replay found that any of the 18 watched London lines, once traded, would turn the canary red and halt all buying the next morning for want of a listing the data folder already holds.
  Done when: the test keeps a London line's listing only where the history job keeps it, hands the collector a vendor close of 5534 pence for it, and sees one price of 55.34 kept with nothing refused; today it is refused as a line whose unit is not known.
  {id: data-collector-unit-from-every-kept-listing; outcome: fl; goal: FL; after: data-collector-evening-red-when-no-line-priced; files: desk/collector.py, tests/unit/test_collector.py; evidence: his-2026-12-21; check: tests/unit/test_collector.py::test_a_london_price_is_turned_by_a_listing_the_history_job_kept_when_the_desk_kept_none}
- [x] **The evening collector asks its price sources for the session that has just closed, so the morning canary has its second opinion and a standing halt on buying can lift**
      {id: data-collector-asks-closed-session-recut; outcome: fl; goal: FL; files: desk/collector.py, tests/unit/test_collector.py; evidence: records-2026-12-22; check: tests/unit/test_collector.py::test_a_run_after_the_close_asks_its_price_sources_for_that_days_session_and_the_canarys_reader_finds_it}
- [x] **What the store fill has already asked a line for today is kept in one place of its own, told which kind of ask each finished request was, so the next kind of ask is added there and never as another mend to the store fill**
      {id: data-store-fill-turns-home-first; outcome: ag; goal: enabler; files: manifest/data.toml, desk/store_turns.py, desk/store_fill.py, tests/unit/test_store_fill.py; evidence: his-2026-12-20; check: tests/unit/test_store_fill.py::test_the_store_fill_keeps_no_turn_record_itself_and_tells_the_turns_home_which_kind_of_ask_it_finished}
- [x] **A line asked for its newest bars is still asked for its older ones, so its short history reaches as far back as its source holds**
      {id: data-older-bars-turn-in-the-turns-home; after: data-store-fill-turns-home-first; files: desk/store_turns.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_line_asked_for_its_newest_bars_by_a_small_batch_is_asked_back_to_its_sources_depth_by_the_next}
- [x] **A line's stale one-minute bars are asked for in the store fill's first round of each timeframe, never only after every coarser ask of every line**
      {id: data-fine-spans-turn-waits-on-nothing; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_stale_one_minute_span_is_owed_among_the_first_four_of_forty_one_asks_of_one_tier}
- [x] **The store audit keeps each line's judgement across an edit beside the bar rules, so a run cut short is finished by the next**
      {id: data-audit-kept-across-edits-beside-the-rules; files: desk/audit.py, tests/unit/test_audit.py; check: tests/unit/test_audit.py::test_an_edit_beside_the_bars_rules_keeps_every_lines_audit_and_a_lines_own_facts_judge_it_again}
- [x] **A line whose live bars come late is named "feed late" with its delay, never "no bar"**
      {id: data-keeper-names-a-late-feed; files: desk/keeper.py, tests/unit/test_keeper_park.py; check: tests/unit/test_keeper_park.py::test_a_line_whose_feed_runs_late_is_parked_as_feed_late_naming_its_delay_never_as_no_bar}
- [x] **The store fill's stop on a blind broker, already built, is shipped**
      {id: data-fill-blind-broker-ship; files: desk/store_fill.py, tests/unit/test_store_fill_blind.py; check: tests/unit/test_store_fill_blind.py::test_a_broker_that_answers_none_of_a_batchs_first_three_pages_is_said_blind_and_asked_no_more}
- [x] **A session missing in the middle of a line's short history is asked for from its first missing day**
      {id: data-fill-asks-for-a-mid-history-hole; files: desk/store_fill.py, desk/store_depth.py, tests/unit/test_store_holes.py; check: tests/unit/test_store_holes.py::test_a_session_missing_mid_history_is_asked_for_once_and_a_day_the_line_never_traded_is_not}
- [x] **Right after the New York close, the five-minute round builds a US line's last bars from the minutes the stream already holds, never asking the broker for them**
      {id: data-us-round-after-close-folds-held-minutes; outcome: fl; goal: FL; files: desk/keeper_live.py, tests/unit/test_keeper_live_rounds.py; evidence: job-keeper; check: tests/unit/test_keeper_live_rounds.py::test_a_us_line_settled_after_the_close_is_folded_from_its_streamed_minutes_never_asked}
- [x] **The evening collector job ends red when its price vendors priced no line of the session, and says so that evening**
      {id: data-collector-evening-red-when-no-line-priced; outcome: fl; goal: FL; files: desk/collector.py, tests/unit/test_collector.py; evidence: records-2026-12-22; check: tests/unit/test_collector.py::test_the_evening_collection_whose_price_vendors_priced_no_line_ends_red_saying_so}
- [x] **A stretch of a fund's daily prices spliced from two bases is read again from one source, every replaced row kept first** (root-blocker row 748) (root-blocker row 744)
      {id: data-repair-stretch-from-one-source; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py, manifest/data.toml; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_a_spliced_stretch_is_read_again_from_one_source_keeping_each_old_row}
- [x] **The store audit names each day a line's price falls or rises by over a quarter where the source of its prices changes** (root-blocker row 744)
      {id: data-audit-names-a-quarter-move-where-its-source-changes; outcome: ag; goal: AG; files: desk/audit.py, tests/unit/test_audit.py; evidence: his-2026-12-23; check: tests/unit/test_audit.py::test_a_daily_line_that_moves_over_a_quarter_on_the_day_its_price_source_changes_is_named_by_the_audit}
- [x] **The funds the ladder judges have their old-store rows replaced first, before the rest of the research list**
      {id: data-judged-funds-old-rows-replaced-first; outcome: ag; goal: AG; files: lab/headstart_days.py, tests/unit/test_lab_headstart_days.py; evidence: his-2026-12-23; check: tests/unit/test_lab_headstart_days.py::test_the_funds_the_ladder_judges_have_their_old_rows_replaced_before_the_rest_of_the_research_list}
- [x] **Each traded line's five-minute feed is named green, LATE or MISSING by the clock** (root-blocker row 614)
      {id: data-watch-names-late-by-the-clock; outcome: fl; goal: FL; files: desk/keeper.py, tests/unit/test_keeper_park.py; evidence: records-2026-12-22; check: tests/unit/test_keeper_park.py::test_a_traded_line_whose_five_minute_feed_runs_twelve_minutes_late_is_named_late_never_green}
- [ ] **Each old-store day the archive replaces is written down with its old and new close, so a repair says what it changed** Root-blocker row 748. The repair must report the old and new close of every day it changed. Today the replacement says only how many days each line had replaced. For EWU that would be about 5,000 days changed with nothing saying which, or by how much.
  Must be true: each day that the archive's bar replaces in place of an old-store row is added to one record kept beside the store, one row per day: line, venue, day, old close, old source, new close. A day the archive lacks, the broker's day and a day already from the archive add no row. A second run adds nothing. No price row is deleted, and the old row is still kept as a correction, as now.
  Seen failing: 24 Dec 2026: the repair of EWU and DBC asked for every changed day's old and new close, and the replacement keeps no such record. Measured on main: 0 rows written down for 2 planted replaced days at 618f27d7a.
  Done when: the test plants two old-store days at 64 and 65 and one archive day, the archive answers 100, 101 and 103, and the record holds exactly two rows, with their old closes, the old source and the new closes. A second run returns nothing and the record still holds two rows.
  {id: data-old-rows-replaced-told-day-by-day; outcome: ag; goal: AG; files: desk/backfill.py, tests/unit/test_backfill.py; evidence: his-2026-12-23; check: tests/unit/test_backfill.py::test_each_old_day_the_archive_replaces_is_kept_in_a_record_with_its_old_and_new_close_and_a_second_run_adds_none}
- [x] **A store pass after one that found the broker blind asks one page first, and its batch only if that is answered**
      {id: data-fill-probes-once-after-a-blind-pass; outcome: fl; goal: FL; files: desk/store_fill.py, tests/unit/test_store_fill_blind.py; evidence: records-2026-12-22, job-greenkeeper; check: tests/unit/test_store_fill_blind.py::test_the_pass_after_a_blind_one_asks_one_page_first_and_goes_on_only_if_it_is_answered}
- [x] **The greenkeeper's first question to the broker, each line's first day of prices, waits as long as the broker's history service takes to answer, so the nightly fill is no longer lost before it asks for anything**
      {id: data-first-bars-wait-for-the-history-farm; outcome: fl; goal: FL; files: desk/history.py, tests/unit/test_history.py; evidence: job-greenkeeper; check: tests/unit/test_history.py::test_the_first_bars_wait_for_the_history_farm_at_each_step_and_for_every_line}
- [ ] **A macro series the desk holds no history of is asked for its whole history once, then only for its newest figures, so the strategies that read it are judged on it** Must be true: the evening collector asks a macro series it holds no figure of for its whole published history in one request, and after that only for its newest figures as now, every figure kept with the moment it was fetched, so no test reads a figure before it was known. Seen failing: 22 Dec 2026: nine of the collector's macro series held only 6 to 32 figures each, because every request asks for the newest five, and 17 strategy cards waited for their history. Done when: the test hands the collector a series of 40 monthly figures, sees all 40 kept after the first run and asked for whole only that once, and sees the second run ask only for the newest. Measured on main: 5 of 40 figures kept after one run at 6516e9194.
  {id: data-collector-asks-each-macro-series-whole-once; outcome: ag; goal: AG; files: desk/collector.py, tests/unit/test_collector.py; evidence: his-2026-12-22; check: tests/unit/test_collector.py::test_a_macro_series_held_nowhere_is_asked_for_its_whole_history_once_then_only_its_newest}
- [x] **When every line of one market runs late, the keeper says so once for the market and names the market-data login as the first cause to check**
      {id: data-watch-names-a-whole-venue-late-and-its-login; outcome: fl; goal: FL; files: desk/keeper.py, tests/unit/test_keeper_park.py; evidence: records-2026-12-22; check: tests/unit/test_keeper_park.py::test_a_venue_whose_every_line_runs_late_is_named_once_with_the_market_data_login_first}
- [x] **Every minute of London's hours, the live keeper asks London lines for their one-minute bars, and never spends a minute's turn on a market that is shut**
      {id: data-live-rota-turns-among-open-lines; outcome: fl; goal: FL; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; evidence: records-2026-12-22; check: tests/unit/test_keeper_live.py::test_every_minute_of_london_hours_asks_london_lines_never_a_turn_on_a_shut_market}
- [x] **The broker's still-forming five-minute bar is never kept as ended** (root-blocker row 601)
      {id: data-broker-door-drops-its-forming-bar; outcome: fl; goal: FL; files: desk/live.py, tests/unit/test_live.py; evidence: records-2026-12-22; check: tests/unit/test_live.py::test_a_late_feeds_forming_bar_is_never_kept_as_ended_by_the_clock_alone}
- [x] **The funds the next strategy cards wait for are on the research list, so the store keeps their prices and the cards can be judged**
      {id: data-research-list-holds-the-funds-cards-wait-for; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: his-2026-12-22; check: tests/unit/test_lab_universe.py::test_the_funds_the_waiting_strategy_cards_trade_are_plain_us_research_lines}
- [ ] **Twelve more held funds are kept with their dividends added back, so the cards that read total return are judged on it** Root-blocker rows 640 and 517: only twelve funds carry a series with dividends, so the board refuses a card on any other; bills, high yield, inflation bonds, small caps, the Dow, property, corporate bonds, Japan, Europe, total bonds and emerging markets wait.
  Must be true: the evening's dividend fetch asks the archive for the dividend-added history of twelve more held US funds (bills, the two high-yield funds, inflation bonds, small caps, the Dow, property, corporate bonds, Japan, Europe, total bonds and emerging markets) beside the ten it asks now, each kept under its own twin name and never over the price as traded; one the archive refuses is named and the others are kept.
  Seen failing: 22 Dec 2026: the faithful cards' needs list found only twelve funds with a dividend series, and cards on bills and high yield refused for want of one.
  Done when: the test refuses every fetch and sees each of the twelve funds' dividend twins named as refused, proving each was asked; today none of them is asked.
  {id: data-dividend-twins-for-the-funds-cards-read; outcome: ag; goal: AG; after: data-research-list-holds-the-funds-cards-wait-for; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: his-2026-12-22; check: tests/unit/test_lab_universe.py::test_the_funds_cards_read_with_dividends_are_each_asked_for_their_dividend_twin}
- [ ] **When every London line's five-minute bars run late together, the keeper says the whole London feed is delayed and names its known cause first** Root-blocker rows 600 and 622: a late feed on every line at once is a delayed market-data feed, not a slow line, and its cure is the Gateway login that holds the price subscriptions. Measured on main: no London feed line written for two lines 12 minutes late at d343dd5ce.
  Must be true: when each London line in the watch reads late at the same reading, the keeper's watch adds one line for London saying its whole feed is delayed, naming first the measured cause of 22 Dec (the paper account's shared market data set to a login without the subscriptions, and the broker's different-address error 162); a London watch with any line on time adds no such line.
  Seen failing: 22 Dec 2026 from 08:43, every London line came 10 to 14 minutes late in every round; the keeper named each line late on its own and nothing named the feed or its cause, so the cause was found by hand at 12:53.
  Done when: the test plants two London lines whose newest bars ended 12 minutes ago and sees a London entry reading late that names the shared market data login and error 162, then makes one line timely and sees no London entry; today no London entry is written.
  {id: data-whole-london-feed-late-named-with-its-cause; outcome: fl; goal: FL; files: desk/keeper.py, tests/unit/test_keeper_park.py; evidence: records-2026-12-22; check: tests/unit/test_keeper_park.py::test_every_london_line_late_together_names_the_whole_feed_delayed_and_its_login_cause}
- [x] **The old-store import writes the live price store a short batch at a time, so a keeper round never waits out a whole line** (root-blocker row 540)
      {id: data-headstart-writes-in-short-batches; outcome: fl; goal: FL; files: lab/headstart.py, tests/unit/test_lab_headstart.py; evidence: records-2026-12-22; check: tests/unit/test_lab_headstart.py::test_an_old_stores_line_is_written_in_short_rounds_so_a_keeper_never_waits_out_its_import}
- [ ] **The nightly roll of the live prices also records that day's market weather, so the weather is kept every trading day and not only when someone runs it by hand** Root-blocker row 753: the weather command (each line's volatility, the market's trend and breadth, advances and declines, the yield curve, credit spread and the fear index) is finished and tested, and nothing runs it, so no weather has been recorded and the regime work has nothing to read.
  Must be true: each nightly roll of the live price store, after its roll, records the market weather of every day not yet recorded, through the weather command's own code, once a day however often it runs; a weather step that fails is told as a failure of the roll's run, never as done, and the roll's own copying is kept.
  Seen failing: 24 Dec 2026: the runner seat making room in the desk found the weather command called by nothing, so no weather row exists for any trading day.
  Done when: the test plants seventy weekdays of the American index fund in the live store and the macro figures the collector keeps, runs the nightly roll, and finds the market weather file holding one row for each day past the trend's fifty; today no weather file is written.
  {id: data-nightly-roll-records-the-weather; outcome: ag; goal: enabler; files: desk/keeper.py, tests/unit/test_keeper_roll.py; evidence: REG-07; check: tests/unit/test_keeper_roll.py::test_the_nightly_roll_records_the_days_market_weather}
- [ ] **A stretch repair can be tried first without writing, and a source that answers too few days withdraws nothing** Root-blocker row 763. The repair landed on 24 Dec but has no way to show what it would change before it changes it, and a feed that answers only a few days of a stretch today withdraws every held day it left out, so a silent broker could take years of a line's prices out of the judge's reach.
  Must be true: a trial repair returns every day it would change with its old and new close and every day it would withdraw, and leaves the store exactly as it was; a repair whose source leaves more than five held days of the stretch unanswered is refused by the line's name and changes nothing.
  Seen failing: 25 Dec 2026, SGLN still held 15 false moves of over 25 per cent in 2011, its repair on main unrun because the only way to run it writes at once and withdraws whatever the source leaves out.
  Done when: on ten planted old-store days answered for nine, the trial tells nine changes and one withdrawal and every close still reads as before; answered for two, the repair is refused naming the line and every close still reads as before.
  {id: data-repair-tries-first-and-refuses-a-silent-source; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_a_trial_repair_tells_each_change_and_writes_nothing_and_a_silent_source_withdraws_nothing}
- [ ] **Every stretch of a line's daily prices where the old store's adjusted rows sit among traded rows is found, so the repair already built can be run on each** Root-blocker rows 699 and 523. The repair that reads a spliced stretch again from one source is on main and called by nothing, because nothing says which stretches are spliced; the judge still reads them.
  Must be true: for any line, the store names each stretch, first day to last, in which rows from the old desk's stores lie among rows of another source, or end beside a traded row more than a quarter away in price. A line whose old rows join its traded rows with no gap in price, or a line held from one source alone, names none. Nothing is changed by asking.
  Seen failing: 23 and 25 Dec 2026: the history database holds the old store's dividend-adjusted rows interleaved with the archive's on QYLD (about 12 beside about 25, day after day) and beside the broker's on MSFT and JPM, the false jumps of late 1999 the measurement run found, and VLUE and QYLD were named as holding bad bars on 22 Dec; nothing on main finds these stretches.
  Done when: the test plants QYLD with old rows at 12 alternating with archive rows at 25, EWU with old rows at 20 followed by broker rows at 31, and VLUE with old rows at 30 followed by broker rows at 30.10, and the finder names QYLD's stretch from its first to its last old row, EWU's old rows as one stretch, and nothing for VLUE; today there is no finder.
  {id: data-spliced-stretches-found-for-the-repair; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_each_stretch_where_the_old_stores_rows_sit_among_traded_rows_is_found_and_a_clean_join_is_not}
- [ ] **One command repairs a named line's stretch from the broker's history, showing it first and writing only when told** Root-blocker row 763. No command calls the repair, so SGLN's nineteen archive rows in dollars among its pound rows in 2011 are still read by the judge as false jumps.
  Must be true: the command takes a line the desk polls, a first and a last day, asks the source for that stretch and prints each day it would change with its old and new close; it writes only when told to write; an unknown line is refused by name before anything is asked; an empty answer changes nothing.
  Seen failing: 25 Dec 2026 at 04:15, SGLN held its 15 false moves of over 25 per cent from April to October 2011 though the repair had been merged the day before.
  Done when: on a planted SGLN stretch with three closes in the wrong currency, the plain run prints those three days with both closes and leaves the store as it was; told to write, no day-to-day move over 25 per cent is read back; an unknown line and an empty answer each end with a failure and change nothing.
  {id: data-repair-command-for-a-named-stretch; outcome: ag; goal: AG; after: data-repair-tries-first-and-refuses-a-silent-source; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_the_repair_command_shows_a_stretch_first_and_writes_only_when_told}
- [ ] **The history job keeps each line's broker listing where the collector reads units, so a London line's pence close is kept in pounds and never refused** Replaces data-collector-unit-from-every-kept-listing. That box was set aside: it changed the collector's unit step, which the halting-check replay record (another lane's file) fingerprints, so it could never land. The collector's reader is left as it is; the history job, which already asks the broker for every polled line's listing each pass, keeps that listing in the desk's one listings folder instead of its own, so the reader finds it.
  Must be true: a London line's price unit learned by the history job is read by the collector's one reader, so a vendor's close told in pence is kept in pounds; a line with no listing kept anywhere is still refused by name, and a price a hundred times out is still red at the canary, for no step of the canary changes.
  Seen failing: 21 Dec 2026: the real-price replay found that any of the 18 watched London lines, once traded, would turn the canary red and halt all buying the next morning for want of a listing the data folder already held, kept by the history job in a folder the collector never reads; 25 Dec 2026: the box that would have mended it in the collector was set aside, blocked on the replay record.
  Done when: the test runs the history job with the broker listing a London line at one hundredth, hands the collector a vendor close of 5534 pence for it, and sees one price of 55.34 kept with nothing refused; today it is refused as a line whose unit is not known.
  {id: data-history-job-keeps-listings-where-the-collector-reads; outcome: fl; goal: FL; files: desk/history_write.py, tests/unit/test_history_write.py; evidence: his-2026-12-21; check: tests/unit/test_history_write.py::test_a_london_price_is_turned_by_the_listing_the_history_job_kept}
- [ ] **A share that leaves the research list keeps its prices and the day it left, so no study is judged on survivors only** Root-blocker row 570: a leaver not kept today is lost for good.
  Must be true: when the night runs on a list that no longer holds a share, its prices stay readable and the first night it was missing is written down once and kept.
  Seen failing: 22 Dec 2026: the data review found a dropped share leaves no mark; the night keeps only the list's size and fingerprint.
  Done when: the test runs the night with two shares, then one, then one again; the leaver still reads all its prices and keeps the second night's day.
  {id: data-research-leavers-kept-with-their-day; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: BT-09; check: tests/unit/test_lab_universe.py::test_a_share_left_out_of_the_research_list_still_reads_and_keeps_the_day_it_left}
- [ ] **A line's half spread is measured from bid and ask minutes at the open, the close and over the day, so the ladder's cost comes from a measure** Root-blocker row 649: the spread the ladder charges was never measured.
  Must be true: from a line's minute quotes the desk gives the median half spread and its worst tenth, as a per cent of the middle, for the first and last half hour and the whole session; a crossed quote is refused by line and minute.
  Seen failing: 22 Dec 2026: the true-costs review found no way to turn the broker's quotes into a spread.
  Done when: the test hands one planted London day and reads the three medians and worst tenths exactly, and a crossed quote refused by name.
  {id: data-half-spread-measured-from-quotes; outcome: ag; goal: AG; files: desk/spreads.py, manifest/data.toml, tests/unit/test_spreads.py; evidence: NS-05; check: tests/unit/test_spreads.py::test_a_lines_half_spread_is_measured_at_the_open_the_close_and_the_whole_day}

## Phase 2 — the money path, in simulation

- [x] One strategy template; the five frozen daily strategies (his choice: five textbook
- [x] Sizing from one capital number; stops set at entry; a leveraged line sized by what
- [x] **Scenes 2 to 7 pass in simulation**

### The money lane's book — scenes 4 to 7, in order


- [x] **A simulated day whose book is apart from the broker's is blamed on the fault that left it so, or the desk is mended**
      {id: money-simcity-book-apart-blamed-rightly; files: desk/simcity.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_a_day_left_apart_by_an_earlier_fault_is_named_with_it_and_a_drift_with_no_fault_is_red}

- [x] **An order may carry a limit price, and the pretend broker fills it, leaves it resting or cancels it**
      {id: money-limit-order; files: desk/orders.py, desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_limit_order_fills_at_its_price_rests_short_of_it_and_is_cancelled}
- [x] **SimCity plays a broker that falls silent around an order: before it is sent, after it is taken, after part of it fills**
      {id: money-simcity-silent-broker-orders; files: desk/simcity_faults.py, desk/simcity_world.py, desk/simcity_checks.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_broker_silent_around_an_order_leaves_no_share_bare_and_no_buy_twice}
- [x] **SimCity refuses the order that places a stop**
      {id: money-simcity-stop-refused; after: money-simcity-silent-while-stop-rests; files: desk/simcity_faults.py, desk/simcity_world.py, desk/simcity_checks.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_refused_stop_is_never_left_unsaid}
- [x] **SimCity loses the link just after an order and answers a cancel late**
      {id: money-simcity-link-and-late-cancel; files: desk/simcity_faults.py, desk/simcity_world.py, desk/simcity_checks.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_lost_link_and_a_late_cancel_never_buy_twice}
- [x] **Each night SimCity draws many more worlds on fresh seeds and keeps every one that fails**
      {id: money-simcity-more-worlds; files: desk/simcity.py, desk/simcitycmd.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_more_worlds_keep_each_failing_seed_and_never_touch_the_readiness_record}
- [x] **SimCity runs the conformance job's runs back to back against its pretend broker, a fault drawn into some, and after every run the account is quiet and the kill switch off or on with its cause named**
      {id: money-simcity-conformance-back-to-back; after: money-silent-place-read-back-recut; files: desk/simcity_night.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_conformance_runs_back_to_back_each_begin_on_a_quiet_account_and_a_left_order_breaks_the_promise}
- [x] **The pre-trade gate refuses an order whose price is far from its line's latest broker price**
      {id: money-gate-refuses-a-price-far-from-market; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_order_sized_on_a_price_far_from_its_lines_latest_is_refused_by_name_and_a_near_one_goes}
- [x] **A shadow run: the newest code decides each traded day again and every order it would have sent otherwise is named**
      {id: money-shadow-run-every-order; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_the_newest_code_decides_a_traded_day_again_and_each_order_it_would_send_otherwise_is_named}
- [x] **SimCity plays a line halted mid-day: its orders rest unfilled and nothing is counted as done**
      {id: money-simcity-halted-line; after: money-simcity-more-worlds; files: desk/simcity_world.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_line_halted_for_an_hour_gets_no_order_fill_or_stop_move_until_it_trades_again}
- [x] **SimCity plays a day twice as busy as the busiest the desk has had, and every round still ends in its time**
      {id: money-simcity-twice-the-busiest-day; after: money-simcity-halted-line; files: desk/simcity.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_day_twice_the_busiest_ends_every_round_in_its_time_and_drops_no_order}
- [x] **A held line that splits keeps its stop at the same place in the market**
      {id: money-split-moves-the-stop; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_held_line_that_splits_two_for_one_has_its_stop_halved_and_is_not_sold}
- [x] **The zoo stands down from the desk's paper account, its shares sold once through the gate**
      {id: money-zoo-stands-down; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_switched_off_sells_what_it_holds_once_through_the_gate_and_then_sends_nothing}
- [x] **A line the zoo's own ledger holds short is never sold again by the zoo's round, and is named once while every other line trades**
      {id: money-zoo-short-line-left-alone; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_line_its_ledger_holds_short_gets_no_zoo_order_and_is_named_once_while_the_rest_trade}
- [x] **The zoo's sale of its own share of a line the desk also holds leaves the desk's shares and the desk's stop as they were, and the book stays the broker's**
      {id: money-zoo-sale-beside-desk-clean; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_sale_of_its_share_beside_the_desks_leaves_the_desks_stop_on_its_own_shares_and_the_book_the_brokers}
- [x] **One line sold short never stops the desk**
      {id: money-short-line-fault; files: desk/book.py, tests/unit/test_book.py, desk/day.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_line_sold_beyond_its_buys_is_named_and_every_other_line_trades}
- [x] **A long-only line found short is bought back by the desk's own step, once**
      {id: money-short-buyback; after: money-short-line-fault, money-recover-per-side, paper-clearance-short-line, paper-buyback-no-stop, paper-clearance-signed-shares; files: desk/day.py, desk/book.py, desk/book_fills.py, desk/simcity_fills.py, desk/broker.py, desk/orders.py, docs/lanes/money.md, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_line_found_short_is_bought_back_once_through_the_risk_gate}
- [x] **SimCity's desk keeps a record for every session again**
      {id: money-deep-every-session; files: desk/simcity_checks.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_gap_night_drawn_on_a_holiday_of_its_stopped_lines_still_keeps_the_days_record}

- [x] **A line the desk and the zoo both hold, each under its own stop, reconciles**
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

- [x] **A five-minute zoo fill replays from its own bars**
      {id: money-replay-intraday-fills; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_an_intraday_zoo_fill_replays_from_its_own_five_minute_bars_before_its_moment}
- [x] **His trend rules in the zoo for Monday**
      {id: money-zoo-his-trend; files: desk/intraday.py, tests/unit/test_day_standing.py, tests/unit/test_intraday_zoo.py, desk/simcity*.py, tests/unit/test_simcity*.py; check: tests/unit/test_intraday_zoo.py::test_his_three_trend_rules_trade_in_the_zoo_on_daily_bars}
- [x] FIRST-LIGHT: the day's rate is kept once (coordinator 169, 22:1x; tag: the first governor slot, coordinator 173): desk-day FAILED 21:43 and 21:48 Mon 23 Nov,
      first (a running-level test; claim narrowed off test_book*.py, which MONEY-s3 holds, coordinator
      {id: money-rate-once; files: desk/book_parts.py, desk/running.py, tests/unit/test_running*.py, docs/lanes/money.md}
- [x] The zoo's costs and open trades stay on the zoo's side of the day's loss (coordinator 491, 2 Dec, O209; his 22 Nov
      {id: money-zoo-costs-apart; files: desk/book.py, desk/day.py, desk/day_parts.py, desk/day_money.py, tests/unit/test_day_standing.py, tests/unit/test_day.py, tests/unit/test_book.py; after: money-incubation-wired; check: tests/unit/test_day_standing.py::test_a_mixed_day_with_a_refused_zoo_close_never_lowers_the_desks_own_loss}
- [x] An emergency parks its own line (his Telegram Thu 3 Dec 10:02, IB1T 11.9% under its last close): the watch says
      emergency stays buyable until he edits parked.csv (EMG-01; pattern 20). The emergency's PARK response parks the
      {id: money-emergency-parks; files: desk/watch.py, desk/handpark.py, tests/unit/test_watch.py, tests/unit/test_emergency.py; check: tests/unit/test_watch.py::test_an_emergency_parks_its_line_with_no_hand}
- [x] One line's fault never stops the round (his Fri 4 Dec 15:2x, "this must never happen again ... fix at root once
      {id: money-one-line-fault; files: desk/rounds.py, desk/day.py, tests/unit/test_day.py, tests/unit/test_rounds.py,
      docs/DECISIONS.md; check: tests/unit/test_day.py::test_one_lines_fault_is_named_and_every_other_line_trades}
- [x] **One line never stops the desk, proven nightly: a fault in its prices**
      {id: money-incident-one-line-prices; files: desk/incidents/one_line_prices.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py, desk/day.py, desk/simcity.py, tests/unit/test_day.py, tests/unit/test_simcity.py; after: money-one-line-fault; check: tests/unit/test_simcity_incidents.py::test_one_lines_prices_three_nights_are_drawn_and_registered}
- [x] **A held line with no rate never stops the day**
      {id: money-no-rate-held; files: desk/risk.py, desk/day_money.py, desk/day_parts.py, desk/day.py, desk/day_zoo.py, desk/day_send.py, desk/orders.py, desk/orders_parts2.py, desk/book.py, tests/unit/test_day.py, tests/unit/test_bar_rounds.py, docs/PLAN.md, docs/STATUS.md, docs/lanes/money.md; check: tests/unit/test_day.py::test_a_held_line_with_no_rate_refuses_only_the_buys_its_market_cannot_count}
- [x] **A fill on a day with no rate never stops the book**
      {id: money-fill-no-rate; files: desk/day.py, desk/day_parts.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_day_with_a_fill_owed_its_rate_withholds_its_record_and_names_it}
- [x] **One line's prices night drawn on a London holiday is owed, never broken**
      {id: money-prices-shut-london; files: desk/incidents/one_line_prices.py, tests/unit/test_simcity_incidents.py, docs/PLAN.md, docs/STATUS.md; check: tests/unit/test_simcity_incidents.py::test_a_london_incident_drawn_on_a_day_london_keeps_shut_is_owed_and_the_day_lived}
- [x] **One line never stops the desk, proven nightly: a fault in its orders at the broker**
      {id: money-incident-one-line-orders; files: desk/incidents/one_line_orders.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py; after: money-incident-one-line-prices; check: tests/unit/test_simcity_incidents.py::test_a_fault_in_one_lines_orders_names_it_and_every_other_line_trades}
- [x] **A SimCity day costs the same however many days lie behind it, in the rules' replays too**
      {id: money-replay-copy-flat; files: desk/strategy.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_keeping_a_rule_for_tomorrow_costs_the_same_whatever_the_days_behind}
- [x] **Clenow's score is one rolling formula, held by the desk and the lab alike**
      {id: money-clenow-rolling-score; files: desk/eponymous_clenow_momentum.py, tests/unit/test_eponymous_clenow_momentum.py; check: tests/unit/test_eponymous_clenow_momentum.py::test_the_rolling_score_is_the_score_and_a_bar_costs_the_same_whatever_its_window}
- [x] **One line never stops the desk, proven nightly: a fault in its stops and fills**
      {id: money-incident-one-line-stops; files: desk/incidents/one_line_stops.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py; after: money-incident-one-line-orders; check: tests/unit/test_simcity_incidents.py::test_a_fault_in_one_lines_stops_names_it_and_every_other_line_trades}
- [x] **A held line missing from LINES is one named fault, and every other stop still moves**
      {id: money-restop-unlisted-line; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_held_line_missing_from_lines_is_named_and_every_other_stop_moves}
- [x] **One line never stops the desk, proven nightly: a fault in its reference and store**
      {id: money-incident-one-line-store; after: money-record-held-line-missing; files: desk/incidents/one_line_store.py, desk/incidents/__init__.py, tests/unit/test_simcity_incidents.py, tests/unit/test_simcity.py; after: money-incident-one-line-stops, money-restop-unlisted-line; check: tests/unit/test_simcity_incidents.py::test_a_fault_in_one_lines_store_names_it_and_every_other_line_trades}
- [x] The zoo's stops checked (his Thu 3 Dec: "check the zoo strategy stops logic, as we are losing a lot of paper
      Step 3 done (#3079 side-aware restop). Step 4 stopped under A8 (#3096) and twice more on the same wall (doctor: real loop, 18:57 4 Dec). Ruled (coordinator 579): `orders.stop_under(line, price)` stays as it is, the 10% floor every caller keeps; the zoo's rule level is a new function in desk/orders.py whose floor is stop_under, called only on the zoo's path, so the RUNGS stop study is never touched; SimCity's promises and the emergencies that pin a zoo buy's stop at 10% are claimed here. {id: money-zoo-stops; files: desk/day.py, desk/day_zoo.py, desk/intraday.py, desk/orders.py, desk/restop.py, desk/book.py, desk/book_parts2.py, desk/simcity_checks.py, desk/simcity_night.py, desk/simcity_fills.py, desk/emergency.py, tests/unit/test_simcity.py, tests/unit/test_simcity_fills.py, tests/unit/test_simcity_gaps.py, tests/unit/test_emergency.py, tests/unit/test_intraday_zoo.py, tests/unit/test_day.py, tests/unit/test_orders*.py, tests/unit/test_restop*.py, tests/unit/test_book*.py, docs/DECISIONS.md, desk/bar_rounds.py, tests/unit/test_bar_rounds.py; after: money-zoo-costs-apart, money-take-profit-thirds; check: tests/unit/test_bar_rounds.py::test_a_zoo_rules_five_minute_buy_rests_two_atrs_of_its_own_candles}
- [x] The fees questioned (his Thu 3 Dec: "question the fee/charges logic, as it seems to be very high"): the desk
      least 3 pounds, a US one at least 1 dollar), so a one-share zoo trade of IITU (34.66) pays 6 pounds a round trip,
      executions on the paper account and the commission report IBKR sends with each, read-only questions at 4002,
      are re-pinned with their reason in DECISIONS (B5)
      {id: money-fees-measured; files: desk/orders_parts.py, tests/unit/test_orders.py, docs/DECISIONS.md; check: tests/unit/test_orders.py::test_the_fee_schedule_is_the_plan_the_paper_account_charges}
- [x] FAULT, deep SimCity FAILED 02:15 Sat 28 Nov, 'stuck in the worlds, no end in 7200 s' (coordinator 284; the
      {id: money-deep-stack; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_stuck_phase_names_every_threads_whole_stack}
- [x] FAULT, deep SimCity RED 23:06 Mon 23 Nov (coordinator 173, item 4a): all 20 worlds stop on day 5,
      {id: money-simcity-withdrawn-day; waits: 2026-11-29; files: desk/simcity_incidents.py, desk/simcity_night.py, tests/unit/test_simcity_incidents.py; after: money-rate-once; check: tests/unit/test_simcity_incidents.py::test_a_world_lives_past_a_withdrawn_day_and_meets_its_later_scenarios}
- [x] FAULT, fills-replay FAILED 22:30 Mon 23 Nov (chat 174, verified by coordinator 173, item 5): StopIteration at
      {id: money-fills-replay-unknown-rule; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py}
- [x] Room in desk/ first (coordinator 165, 21:5x, his 21:3x "Keep cap, auto room-keeper"): the seven
      about 550 lines, so the 08:00 data fix and the zoo's own-side card fit under the 18,000 ceiling
      Re-carded (coordinator 475, 1 Dec): R-MONEY-82 met on main (test_lab_ladder_epon.py:163 floor 12); #2710's blocker, test_lab_published_wiring.py:13 reading `rulebook.eponymous()` where spec-only rows need `rulebook.specs()`, is RUNGS's box rungs-published-specs, which this box is after.
      {id: money-epon-room; after: rungs-epon-spec-only, rungs-published-specs; files: tests/unit/test_eponymous_connors.py, desk/eponymous_dan_zanger.py, desk/eponymous_demark_sequential.py, desk/eponymous_kell_breakout.py, desk/eponymous_mansfield_rs_momentum.py, desk/eponymous_minervini_breakout.py, desk/eponymous_swing.py, desk/eponymous_weinstein_stage.py, tests/unit/test_eponymous_dan_zanger.py, tests/unit/test_eponymous_demark_sequential.py, tests/unit/test_eponymous_kell_breakout.py, tests/unit/test_eponymous_mansfield_rs_momentum.py, tests/unit/test_eponymous_minervini_breakout.py, tests/unit/test_eponymous_swing.py, tests/unit/test_eponymous_weinstein_stage.py, docs/lanes/money.md; check: tests/unit/test_eponymous_connors.py::test_every_eponymous_module_declares_unique_runnable_rules}
- [x] The desk's stop and the zoo's stop on one ticker rest apart (coordinator 284, 28 Nov; for zoo-own-side):
      {id: money-side-stops; after: paper-side-stops; files: desk/broker.py, tests/unit/test_broker*.py; check: tests/unit/test_broker.py::test_the_zoos_stop_and_the_desks_stop_on_one_ticker_rest_apart}
- [x] The Broker interface names the side of a stop it moves or cancels (coordinator 358, 29 Nov; for
      zoo-own-side): the pretend broker (#2479) and the paper account (paper-side-moves) each move and cancel
      own buyer's side, with tests for a zoo-only line and a desk-plus-zoo line; the paper account is held
      {id: money-side-protocol; after: paper-zoo-stop-rests; files: desk/broker.py, desk/restop.py, desk/simcity_checks.py, tests/unit/test_broker*.py, tests/unit/test_restop*.py, tests/unit/test_rounds*.py, tests/unit/test_day*.py; check: tests/unit/test_broker.py::test_every_restopping_broker_moves_one_sides_stop_alone}
- [x] The zoo's one-share orders are judged on the zoo's own side (coordinator 163's ruling, 23 Nov 20:3x, his
  - [x] Per-side shares: `book.side` counts a line held by the desk and the zoo at once as each side's own shares
      {id: zoo-own-side-counts; files: desk/book.py, tests/unit/test_book_side.py; check: tests/unit/test_book_side.py::test_a_line_held_by_the_desk_and_the_zoo_counts_each_sides_own_shares}
  - [x] The zoo's sale sells the zoo's shares only: a zoo rule's or stop's sale of a line the desk also holds is sized
      {id: zoo-own-side-sale; after: zoo-own-side-counts; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_sale_of_a_line_the_desk_holds_sells_only_the_zoos_share}
  - [x] The zoo's buy is judged on the zoo's holding: 'held already' for a zoo buy reads the zoo's own shares, so the
      {id: zoo-own-side; after: zoo-own-side-sale; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_a_zoo_buy_of_a_line_the_desk_holds_is_judged_on_the_zoos_own_holding}
- [x] The pretend broker: fills at the day's prices, rejects, partial fills, disconnection,
- [x] The send path: every order through the one gate, sent once however often the desk
- [x] The book built from the broker: what is held and what is left, so the gate enforces
- [x] The day run: decisions dated that day only, a rule's position read from the book,
- [x] Reconciliation, before every order: the desk's book against the broker's positions
- [x] One rule for "is the book the broker's?", for the pretend broker and the paper account
- [x] Any broker behind the send path and the day run, not the pretend one by name, giving
- [x] **The kill switch, before the paper lane sends any order:** (EMG-02)
      {id: money-kill; files: desk/kill.py, desk/broker.py, desk/book.py, tests/unit/test_kill*.py, tests/unit/test_broker*.py, tests/unit/test_book*.py, tests/unit/test_day*.py, manifest.toml}
- [x] The costs whole: a sale's own cost, and spread and slippage on both legs, the stop's sale
      {id: money-costs; files: desk/orders.py, desk/book.py, tests/unit/test_orders*.py,
      tests/unit/test_book*.py, tests/scenes/test_scenes.py; after: money-kill}
- [x] The day's record (`day.run`): the day reconciled at its end, a mismatch named and its
      6 and 7 pass** {id: money-record; files: desk/day.py, desk/book.py, desk/orders.py,
      tests/unit/test_day*.py, tests/unit/test_book*.py, tests/unit/test_orders*.py,
      tests/scenes/test_scenes.py, docs/PLAN.md; after: money-costs}
- [x] SimCity, small: one command runs the whole desk's day over all fourteen months of
      {id: money-simcity; files: desk/simcity.py, tests/unit/test_simcity*.py,
      tests/scenes/test_scenes.py, manifest.toml; after: money-kill, money-record}
- [x] **First, from SimCity's red night:**
      {id: money-working; files: desk/book.py, desk/broker.py, desk/orders.py, desk/kill.py, desk/simcity.py, tests/unit/test_book*.py, tests/unit/test_broker*.py, tests/unit/test_orders*.py, tests/unit/test_kill*.py, tests/unit/test_simcity*.py; after: money-simcity}
- [x] A holding whose stop was cancelled by hand gets it back the same day, or he is told at
      put-back itself (a way to rest a stop at a level in `desk/broker.py`; `running.recover` on paper),
      the list reaching him (R-MONEY-18); the SimCity census is split (#590). The put-back on paper is on main (#657, running.recover) and the day's list names each bare line (#191); remains: nothing of MONEY's (the Pretend put-back door, `put_stop_back`, is on main; the list reaching him was re-homed to PAPER as R-RUNNER-291 and landed there, #805, the evening message naming each lost stop)
      {id: money-restop; files: desk/broker.py, tests/unit/test_broker.py; after: money-working; check: tests/unit/test_running.py::test_what_a_desk_that_died_part_way_left_at_the_broker_is_put_right}
- [x] A stop is moved only on its buy's own side: one line whose side rests no stop never stops
      {id: money-restop-own-side; files: desk/restop.py, desk/broker.py, desk/placing.py, tests/unit/test_restop.py, tests/unit/test_rounds_restop.py, tests/unit/test_day.py, tests/unit/test_day_standing.py; check: tests/unit/test_restop.py::test_a_buy_whose_side_rests_no_stop_is_left_and_every_other_line_still_moves}
- [x] Emergencies in numbers: an emergency, a crash and a black swan each defined by measured
      falls, each with its action (EMG-01) {id: money-emergencies; files: desk/emergency.py,
      tests/unit/test_emergency*.py, manifest.toml}
- [x] Halts: a halt is a typed record; while one is in force the desk buys nothing and says so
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
      book's holding (orders, day, broker) {id: money-declared; files: desk/strategy.py, tests/unit/test_strategy*.py}
- [x] The money invariants property-tested, seeded: positions equal the sum of fills, equity
      move only through valid states, sending is idempotent (TST-04, canon B4). Done in #132,
      {id: money-invariants; files: tests/unit/test_book*.py, tests/unit/test_orders*.py,
      tests/unit/test_broker*.py; after: money-record}
- [x] **The crash watch, on the five-minute data (done in #172, `desk/watch.py`; nothing calls it yet; remains: his word against the market, the sale of every position STP-07, parking one line, a halt cancelling working buys):** (EMG-01 EMG-03)
      {id: money-watch; files: desk/watch.py, desk/halt.py, tests/unit/test_watch*.py, tests/unit/test_halt*.py, manifest.toml; after: money-halts}
- [x] A position the desk did not make is named and then sold on paper (TRD-06); no signal
      is left half-processed at the day's end (TST-08). Done in #683; open: Pretend takes a stranger sale's shares off the line's stop (R-MONEY-50)
      {id: money-stranger; files: desk/day.py, desk/book.py, desk/orders.py,
      tests/unit/test_day*.py, tests/unit/test_book*.py, tests/unit/test_orders*.py,
      desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-halts, money-working}
- [x] SimCity widened: a hundred seeded worlds with faults and drills, not one rehearsal
      world (TST-05, TST-22). Done in #150; remains: a nightly run on his PC with its records, worlds
      {id: money-worlds; files: desk/simcity.py, tests/unit/test_simcity*.py; after: money-simcity}
- [x] Small and illiquid trades: a trade whose expected gain is under twice its round-trip
      (SIZ-10, TRD-10). On main: the 1% cap in `orders.size` (`orders.traded_value`, `LIQUIDITY`, #1690) and in `orders.gate`, which takes `traded` (#1796), fed by `day._buy` (#1918), its check in test_day.py (#2580); the expected-gain flag (TRD-10) is the box money-thin-gain (`orders.thin`, #1891)
      {id: money-small; waits: 2026-11-29; after: paper-running-move; files: desk/orders.py, desk/day.py, tests/unit/test_orders.py,
      tests/unit/test_day.py, tests/unit/test_restop.py; check: tests/unit/test_day.py::test_a_buy_is_cut_to_one_percent_of_the_lines_twenty_day_traded_value}
- [x] A trade whose expected gain is under twice its round-trip cost is flagged (TRD-10; split from money-small by
      {id: money-thin-gain; waits: 2026-11-29; after: money-small; files: desk/strategy.py, tests/unit/test_strategy.py, desk/orders.py,
      tests/unit/test_orders.py, desk/day.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_buy_whose_expected_gain_is_under_twice_its_round_trip_cost_is_flagged}
- [x] Each rule's hold limit from its own sell logic (STP-11, SIZ-09; split from money-time-gaps by hub-split, 28 Nov):
      {id: money-hold-limits; waits: 2026-11-29; after: money-epon-room; files: desk/strategy.py, tests/unit/test_strategy.py, tests/unit/test_strategy_hold.py,
      desk/eponymous_*.py, tests/unit/test_eponymous*.py, desk/grimes.py, desk/grimes_parts.py, tests/unit/test_grimes*.py,
      tests/scenes/test_scenes.py; check: tests/unit/test_strategy_hold.py::test_every_rule_declares_a_hold_limit_from_its_own_sell_logic}
      limits move what they need into desk/grimes_parts.py (manifest row claimed); desk/ room comes from money-epon-room, above it in this book)
- [x] A gap that jumps the stop is judged at `book.collect` by `orders.gapped` (STP-10; split from money-time-gaps by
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
      (TRD-11, TRD-12, DQ-08) On main: `book.story`/`attributed` (#1468); `book.told` trade stories with strategy, bar read and days held, run in SimCity (#1486); `book.chain` decision-time id chain in story.csv (#1509). Step 1 on main (#1716): chain kept before the send (`book.intend`), strangers chained. Step 2 on main (#1777): the sized shares as `Link.asked` beside `filled`. Step 3 on main (#1805): SimCity's trips scenario attributes profit by strategy, line, holding time and cost (`book.attributed`).
      {id: money-story; files: desk/story.py, desk/book.py, desk/day.py,
      tests/unit/test_story*.py, tests/unit/test_book*.py, tests/unit/test_day*.py,
      desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-fills, money-limits}
- [x] Money honestly counted: interest on idle cash, with the risk-free rate in every
      profit; a fall from the book's highest point alerted on paper (BIC-03, BIC-04, BIC-05). BIC-05 on main (#1516); BIC-04 on main for closed trades (#1542, #1569) and open holdings (#1596); BIC-03 interest told daily at `RISK_FREE` beside profit (#1560, #1584), its own column beside profit (#1861, #3488); `RISK_FREE` in every Sharpe is R-MONEY-65, ticked; the saved record is money-saved-fx. Ticked by chat 507, 8 Dec: its check passes on main
      {id: money-honest; waits: R-MONEY-65; files: desk/day_told.py, tests/unit/test_day.py,
      tests/scenes/test_scenes.py; check: tests/unit/test_day.py::test_interest_is_its_own_column_beside_profit_at_risk_free}
- [x] Currency and interest kept in the day's saved record, beside profit, so a later day
      money-honest by runner ops Sun 22 Nov 08:5x: that box's claim lacked these files and
      {id: money-saved-fx; files: desk/day.py, desk/day_parts.py, desk/day_money.py,
      tests/unit/test_day*.py, desk/simcity*.py, tests/unit/test_simcity*.py, manifest.toml; after: money-fills}

- [x] **ONE DOOR FOR PRICES, slippage**
      {id: money-door-slippage; files: lab/slippage.py, tests/unit/test_lab_slippage*.py}
- [x] **The day's money prices at the rate it is handed**
      {id: money-pound-day-money; files: desk/day_money.py, desk/day.py, desk/day_parts.py, desk/day_told.py, tests/unit/test_day_money.py; check: tests/unit/test_day_money.py::test_the_days_money_prices_at_the_rate_it_is_handed_never_the_rates_file}
- [x] **Fault, the deep run (A3: a red deep test is a fault):**
      {id: money-ledger-once; files: desk/book_parts2.py, desk/book.py, desk/day.py, desk/day_money.py, tests/unit/test_book*.py, tests/unit/test_day*.py, tests/unit/test_simcity*.py}

- [x] **Grimes's ten in the zoo (coordinator 103 G1 ruling, 22 Nov 23:5x; G27):**
      {id: money-grimes-zoo; files: desk/intraday.py, desk/grimes.py, desk/grimes_parts.py, manifest.toml, tests/unit/test_intraday*.py, tests/unit/test_grimes*.py}
- [x] **SimCity's gaps on lines before their first bar**
      {id: money-simcity-firstbar; files: desk/simcity*.py, tests/unit/test_simcity*.py}
- [x] **Shares under a broker stop, taken in and sold**
      {id: money-stranger-stopped; files: desk/book.py, desk/book_parts2.py, tests/unit/test_book*.py, desk/simcity*.py, tests/unit/test_simcity*.py}
- [x] **Scenarios for four book parts**
      {id: money-census-book; files: desk/simcity*.py, tests/unit/test_simcity*.py}
- [x] THE STORE'S CSV HALF UNUSED BY MONEY: `desk/halt.py` writes its file without `store._write`, and the
      {id: money-door-writer; files: desk/halt.py, tests/unit/test_halt*.py, tests/scenes/test_scenes.py}
- [x] **The loss limit says which session**
      {id: money-loss-words; files: desk/risk.py, desk/day_parts.py, tests/unit/test_risk.py, tests/unit/test_day_standing.py}
- [x] The zoo counts its own 20 lines (card money-zoo-cap-20, R-RUNNER-506; his 24 Nov 11:4x 'Yes zoo cap to 20'
      {id: money-zoo-cap-20; files: desk/orders.py, tests/unit/test_orders*.py, tests/unit/test_day_standing.py, docs/DECISIONS.md; check: tests/unit/test_orders.py::test_the_zoo_is_refused_at_its_21st_line_and_the_desk_at_its_6th}
- [x] One order cap per desk step, MONEY's half (card money-step-round, R-RUNNER-576; coordinator 333, Sat 28 Nov,
      {id: money-step-round; files: desk/rounds.py, desk/day.py, tests/unit/test_rounds_again.py; check: tests/unit/test_rounds_again.py::test_a_round_handed_a_full_step_list_sends_nothing_and_carries_its_orders}
- [x] A round the step's list carried is owed again (card money-again-carried, R-RUNNER-576; coordinator 339, Sun 29
      {id: money-again-carried; files: desk/rounds.py, tests/unit/test_rounds_again.py; after: money-step-round; check: tests/unit/test_rounds_again.py::test_an_again_round_the_step_list_carried_is_owed_next_step}
- [x] SimCity covers four data faults (card simcity-data-gaps, R-RUNNER-336; his Thu 19 Nov 13:00 ask 5): (1) a
      {id: simcity-data-gaps; files: desk/simcity.py, desk/simcity_incidents.py, tests/unit/test_simcity.py, tests/unit/test_simcity_incidents*.py; check: tests/unit/test_simcity.py::test_the_nights_events_live_the_four_data_faults}
- [x] SimCity's full run outlives its limit (card simcity-full-phase-limit, R-RUNNER-438; coordinator 225, 27 Nov
      {id: simcity-full-phase-limit; files: desk/simcitycmd.py, desk/simcity.py, desk/strategy_parts.py, tests/unit/test_simcity_cmd.py; check: tests/unit/test_simcity_cmd.py::test_the_full_run_ends_inside_its_time_and_the_limit_still_names_a_hang}

- [x] A round never sends more orders than its step's time allows (coordinator 93's 20:5x ruling, option 2;
      round owed again (R-RUNNER-473). Left at the time: an A6 blind review of the money path, then a zoo-on rehearsal that says
      (coordinator, Wed 9 Dec 07:xx: ticked: #3813 landed its check; its A6 blind review of the whole cap and a zoo-on rehearsal's GO are under MONEY's found, not fixed.)
      {id: money-round-cap; files: desk/rounds.py, tests/unit/test_rounds*.py; check: tests/unit/test_rounds_again.py::test_carried_orders_are_resent_once_at_the_next_step}
- [x] ONE INSTRUMENT MASTER FOR THE MONEY PATH (O217; the blind review of #2859, 3 Dec): the zoo may trade a line
      {id: money-instrument-master; files: desk/intraday.py, desk/day_parts.py, desk/rounds.py, desk/bar_rounds.py, tests/unit/test_day_standing.py, tests/unit/test_intraday_zoo.py; check: tests/unit/test_day_standing.py::test_a_fill_on_a_zoo_line_outside_the_desks_own_blinds_neither_the_gate_nor_go_flat} Met by #2876 (coordinator 541, 4 Dec: its check passes on main)
- [x] EVERY READER OF THE LINE LIST READS THE MASTER'S TRADED LINES (O217; the builder of money-instrument-master,
      {id: money-traded-readers; files: desk/day.py, desk/simcity_fills.py, desk/simcitycmd.py, tests/unit/test_day_standing.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_day_standing.py::test_a_line_the_master_trades_beyond_the_desks_gets_bars_a_listing_and_a_day} Met by #2884 (coordinator 541, 4 Dec: its check passes on main)
- [x] Easing 3's desk side (O193; his 16 Nov 19:20 yes, kestrel2_notes/archive/ladder-easing-16nov.md): a cell the
      {id: money-incubation-wired; files: desk/incubation.py, desk/day.py, tests/unit/test_incubation.py; waits: 2026-12-03; check: tests/unit/test_incubation.py::test_an_incubated_rules_fill_lands_on_its_own_book_line}
- [x] Incubation is a third side at the gate (blind review of #2843): the book knows two sides, so an `inc_` buy
      {id: money-incubation-side; files: desk/book.py, desk/day_parts.py, desk/day_send.py, desk/day_zoo.py, desk/incubation.py, tests/unit/test_book.py, tests/unit/test_day_standing.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_an_incubated_holding_stands_apart_from_the_desks_room_loss_and_profit}
- [x] Easing 8 (O193): the cost model checked against the paper ledger's real fills: `lab.slippage` run on the
      {id: money-costs-calibrated; files: lab/slippage.py, tests/unit/test_lab_slippage.py, docs/DECISIONS.md; waits: 2026-12-03; check: tests/unit/test_lab_slippage.py::test_the_ledgers_measured_slippage_is_set_beside_the_cost_model}
- [x] Each paper fill's slippage measured at its own moment (Easing 8's gap, +0.14% over the model on 3 Dec): set
      {id: money-slippage-at-the-fill; files: lab/slippage.py, tests/unit/test_lab_slippage.py, docs/DECISIONS.md; check: tests/unit/test_lab_slippage.py::test_each_fill_is_measured_at_its_own_moment}
- [x] The day's record leaves conformance's shares out (405/459, his 06:1x Tue 1 Dec "investigate and fix"):
      {id: money-day-beside; files: desk/book.py, desk/day.py, tests/unit/test_book.py, tests/unit/test_day.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_day.py::test_the_days_record_leaves_out_the_shares_conformances_own_book_holds}
- [x] SimCity's stops in gaps (O200, coordinator 469; deep run on ccc8ef39, 1 Dec 00:13, RED): "a gap down to the
      {id: money-simcity-gap-stops; files: desk/simcity_night.py, desk/simcity_checks.py, desk/orders.py, tests/unit/test_simcity_gaps.py, tests/unit/test_orders*.py, desk/simcity.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity_gaps.py::test_a_gap_through_a_stop_in_the_deep_markets_world_10_sells_at_the_open_below_it}
- [x] SimCity's cancelled order (O200, coordinator 469): "an order cancelled unfilled is named that day, and the
      {id: money-simcity-cancelled; files: desk/incidents/cancelled.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_an_order_cancelled_unfilled_is_named_and_the_book_stays_the_brokers}
- [x] SimCity's incidents that plan a conformance run hold a price of today (for paper-conformance-no-price, Thu
      {id: money-simcity-price-of-today; files: desk/simcity_incidents.py, desk/incidents/gateway_silent.py, desk/incidents/unbarred.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_every_incident_that_plans_a_conformance_run_holds_a_price_of_today} Met by #2881 (coordinator 541, 4 Dec: its check passes on main)
- [x] With no one to tell, a place that disagrees pulls the kill switch only when its line may not be as found (his
      {id: money-unprotected-line-found; files: desk/book.py, desk/incidents/unreachable.py, tests/unit/test_book_disagree.py, docs/DECISIONS.md; check: tests/unit/test_book_disagree.py::test_with_no_one_to_tell_a_line_found_under_its_stop_raises_and_the_switch_stays_off} Met by #2880 (coordinator 541, 4 Dec: its check passes on main)
- [x] Four copied bodies in the money lane merged into one each (coordinator 523, 4 Dec; runner health BREACH; A1.3):
      {id: money-copied-bodies; files: desk/eponymous_bands.py, desk/eponymous_breakouts.py, desk/strategy.py, desk/intraday.py, desk/incidents/locked.py, desk/incidents/unheld.py, tests/unit/test_eponymous_bands.py, tests/unit/test_eponymous_breakouts.py, tests/unit/test_strategy.py, tests/unit/test_intraday.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_strategy.py::test_no_two_strategy_modules_share_a_function_body}
      MET (#3042, coordinator 535): the gate reads strategy, bands, breakouts, intraday and incidents; green on main (3 of 4 copies merged; remains: the lab/block_box.py Darvas pair is RUNGS's, R-MONEY-88; the check's name is test_no_two_strategy_modules_share_a_function_body, runner ops to align; the gate's identity is path:name, same-named twins in one file slip by)
- [x] Faber's month-end on a monthly line (R-RUNGS-56, coordinator 527, 4 Dec; EPON's last gate with R-RUNGS-57):
      {id: money-faber-month-end; files: desk/eponymous_faber_tactical.py, tests/unit/test_eponymous_faber_tactical.py; check: tests/unit/test_eponymous_faber_tactical.py::test_a_monthly_line_buys_at_the_first_month_end_over_the_average}
- [x] **The deep run's locked-store promise holds in every world**
      {id: money-locked-world-13; files: desk/incidents/locked.py, desk/simcity_incidents.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_the_locked_store_promise_holds_in_world_13}
- [x] **The deep line names every part of the night's run**
      {id: money-deep-line-names-all; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_the_deep_line_names_stress_calibration_round_trip_and_breaks}
- [x] **A fall of 15% from the high refuses every new entry** (AG-05)
      {id: money-drawdown-stop; files: desk/day_told.py, desk/risk.py, desk/orders.py, desk/day_parts.py, desk/day.py, tests/unit/test_simcity.py, tests/unit/test_risk.py, tests/unit/test_day_standing.py, tests/scenes/test_scenes.py, docs/DECISIONS.md; check: tests/unit/test_risk.py::test_a_book_15_percent_below_its_high_has_reached_the_fall_limit_and_a_pound_less_has_not}
- [x] **The fall halt can be lifted, and the zoo is never held by it**
      {id: money-fall-release; files: desk/orders.py, desk/day_parts.py, tests/unit/test_day_standing.py; after: money-drawdown-stop; check: tests/unit/test_day_standing.py::test_the_zoos_standing_has_a_fall_of_zero_beside_a_desk_book_past_its_limit}
- [x] **Every desk-book stop ratchets up and never down**
      {id: money-stop-ratchet; files: desk/restop.py, tests/unit/test_restop.py; after: money-atr-home; check: tests/unit/test_restop.py::test_a_held_lines_stop_ratchets_up_to_the_chandelier_and_never_down}
- [x] **The desk's one ATR, read by every stop**
      {id: money-atr-home; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_the_desks_atr_is_the_mean_true_range_of_its_window}
- [x] **A desk stop is two ATRs under the entry and a buy risks half a percent of the capital**
      {id: money-atr-stop-risk-size; files: desk/orders.py, tests/unit/test_orders.py; after: money-drawdown-stop, paper-capital-234k, money-atr-home; check: tests/unit/test_orders.py::test_a_3lgo_buy_rests_two_atrs_under_and_risks_half_a_percent_of_capital}
- [x] **Each held line's pounds at risk are known from its kept stop**
      {id: money-heat-cap-at-risk; files: desk/book_parts2.py, desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_each_held_line_is_at_risk_its_shares_times_buy_less_kept_stop}
- [x] **Open risk across the desk's book stays within 3% of the capital**
      {id: money-heat-cap; files: desk/book.py, desk/orders.py, tests/unit/test_book.py, tests/unit/test_day.py, tests/unit/test_restop.py, tests/scenes/test_scenes.py, tests/unit/test_day_standing.py, tests/unit/test_simcity.py, tests/unit/test_simcity_incidents.py, docs/DECISIONS.md; after: money-heat-cap-at-risk; check: tests/unit/test_book.py::test_a_buy_past_three_percent_open_risk_never_reaches_the_broker}
- [x] **Every holding takes its profit in thirds at 1R and 2R**
      {id: money-take-profit-thirds; files: desk/restop.py, tests/unit/test_restop.py, desk/day.py, desk/rounds.py, desk/bar_rounds.py, tests/unit/test_day.py, tests/unit/test_rounds_restop.py, tests/unit/test_rounds_again.py, tests/unit/test_bar_rounds.py, tests/scenes/test_scenes.py, docs/DECISIONS.md, desk/simcity_fills.py, tests/unit/test_simcity_fills.py; after: money-atr-stop-risk-size, money-stop-ratchet, money-incident-one-line-prices; check: tests/unit/test_rounds_restop.py::test_a_round_sells_a_third_of_a_desk_holding_at_1r_and_tells_a_refused_one}
- [x] **The backtest's day sells the thirds as the rounds do**
      {id: money-thirds-backtest; files: desk/day.py, desk/simcity.py, desk/simcity_incidents.py, desk/simcity_checks.py, desk/restop.py, tests/unit/test_simcity.py, tests/unit/test_day.py, tests/unit/test_simcity_fills.py, tests/scenes/test_scenes.py, docs/DECISIONS.md; after: money-take-profit-thirds; check: tests/unit/test_day.py::test_a_backtest_day_sells_a_third_at_1r_as_the_round_does}
- [x] **The cost model is never below the measured paper cost**
      {id: money-cost-not-below-measured; files: desk/orders_parts.py, tests/unit/test_orders.py, tests/unit/test_lab_slippage.py, tests/scenes/test_scenes.py, docs/DECISIONS.md, tests/unit/test_book.py, tests/unit/test_day.py, tests/unit/test_book_conformance.py; after: rungs-rung-costs-from-rates, rungs-tests-follow-rates, rungs-paid-edge-any-cost, paper-pnl-follows-rates; check: tests/unit/test_orders.py::test_the_cost_model_is_never_below_the_measured_paper_cost}
- [x] **IBKR UK Tiered fees, the London minimum in pounds**
      {id: money-fees-tiered; files: desk/orders_parts.py, desk/orders.py, tests/unit/test_orders.py, docs/DECISIONS.md, tests/unit/test_book.py, tests/unit/test_book_conformance.py, tests/unit/test_day.py, tests/unit/test_pnl.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_holding.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_spec.py, tests/unit/test_lab_market.py, tests/unit/test_lab_rung_golden.py, tests/scenes/test_scenes.py, docs/PLAN.md; after: money-cost-not-below-measured; check: tests/unit/test_orders.py::test_the_fee_schedule_is_ibkr_uk_tiered_with_its_minimum_in_pounds}
- [x] **The Mansfield rule's US index is read from the references**
      {id: money-trend-reference; files: desk/trend.py, tests/unit/test_trend.py; check: tests/unit/test_trend.py::test_the_us_index_line_is_read_from_the_references}
- [x] **SimCity counts its unreconciled days against a limit**
      {id: money-simcity-unreconciled-limit; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_world_past_the_unreconciled_day_limit_is_red_by_name}
- [x] **desk/orders.py split by concept: sizing and stop levels first**
      {id: money-split-orders; files: desk/orders.py, desk/orders_size.py, desk/orders_stop.py, tests/unit/test_orders.py, manifest/money.toml; check: tests/unit/test_orders.py::test_sizing_and_stop_levels_each_live_in_their_own_module}
- [x] **desk/day.py and desk/book.py split before they queue the lane**
      {id: money-split-day-book; files: desk/day.py, desk/book.py, desk/book_parts2.py, desk/day_round.py, desk/book_fills.py, tests/unit/test_day.py, tests/unit/test_book.py, desk/simcity.py, tests/unit/test_simcity.py; check: tests/unit/test_book.py::test_the_books_fills_live_in_their_own_module}

- [x] **A day with a known market event is a limit named by its event**
      {id: money-event-limit; files: desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_a_day_with_a_known_event_is_a_limit_named_by_its_event}
- [x] **An intraday buy meets the exposure and correlation caps**
      {id: money-intraday-caps; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_correlated_past_the_cap_with_a_held_line_is_refused}
- [x] **A black swan read twice sells every position** (EMG-01 STP-07)
      {id: money-swan-goes-flat; files: desk/watch.py, tests/unit/test_watch.py; check: tests/unit/test_watch.py::test_a_black_swan_read_twice_calls_go_flat_and_says_the_sale_is_owed}
- [x] **The INCUBATE file names the rules incubation trades**
      {id: money-incubate-file; files: desk/incubation.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_the_incubate_file_hands_each_named_rule_and_refuses_an_unknown_one}
- [x] **A round hands the day its incubated rules**
      {id: money-incubate-handed; files: desk/rounds.py, tests/unit/test_rounds_incubated.py; after: money-incubate-file; check: tests/unit/test_rounds_incubated.py::test_a_round_hands_the_day_the_rules_the_incubate_file_names_and_none_without_it}
- [x] **The deep run writes its verdict on deep.record** (TST-22)
      {id: money-deep-record; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_red_full_night_writes_red_on_the_deep_record_and_a_green_one_its_words}
- [x] **A synthetic round trip of every order type through the pretend broker** (TST-20)
      {id: money-order-types-trip; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_every_order_type_makes_its_round_trip_through_the_pretend_broker}

- [x] A crash-watch look whose message his phone did not take still hands back what it read, so a phone door that is down
      record) and returns the look; PAPER's paper-running-tells-unsent raises it after the rounds.
      {id: money-watch-phone-down; files: desk/watch.py, tests/unit/test_watch.py; check: tests/unit/test_watch.py::test_a_message_his_phone_did_not_take_still_returns_the_look_so_the_rounds_go}
- [x] An intraday buy of a line whose currency has no rate in pounds today is refused by name and the venue's other lines
      {id: money-intraday-no-rate; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_on_a_line_with_no_rate_today_is_refused_by_name_and_the_others_trade}
- [x] One order answered twice in a round spends one slot of the round's 7-order cap, never two, so a desk buy is not
      {id: money-cap-counts-ids; files: desk/day_send.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_one_order_answered_twice_in_a_round_spends_one_slot_of_the_cap}
- [x] The incubation's day loss is the pounds its trips lost in the session before today, not on the last day a trip
      {id: money-incubation-day-loss; files: desk/incubation.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_a_trip_lost_two_sessions_ago_counts_in_the_week_never_the_day}
- [x] A blank line in his hand-kept parked.csv is no row, and a row not of three fields (symbol, who, why) is refused
      {id: money-parked-row-named; files: desk/handpark.py, tests/unit/test_handpark.py; check: tests/unit/test_handpark.py::test_a_blank_line_in_the_parked_file_is_no_row_and_a_short_row_is_named}

- [x] **A round made again keeps its market filter: the index line's bars are handed to it, and the index line itself is never
      traded by it** (first half of set-aside money-trend-index-absent; found live in `desk/rounds.py` by its run of 9 Dec 02:31): when
      `trend.refusal` passes every re-sent buy. Root: the round hands the filter its venue's index bars beside the lines it may
      {id: money-again-keeps-its-index; files: desk/rounds.py, tests/unit/test_rounds_index.py, tests/unit/test_rounds_again.py; check: tests/unit/test_rounds_index.py::test_a_round_made_again_still_refuses_a_buy_under_its_venues_index_and_never_trades_the_index}
- [x] **A round whose venue's index line has no fresh bars buys nothing, naming the index; its sells and stops go on**
      {id: money-trend-index-absent; after: money-again-keeps-its-index, paper-test-desk-holds-its-index; files: desk/rounds.py, desk/trend.py, desk/simcity_world.py, tests/unit/test_rounds_index.py, tests/unit/test_trend.py; check: tests/unit/test_rounds_index.py::test_a_round_with_its_index_line_parked_refuses_its_buys_naming_the_index_and_still_sells}
- [x] A line the book holds under supertrend whose served bars are too few for a band is held (its stop guards it) and
      {id: money-supertrend-held-no-band; files: desk/strategy.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_a_line_the_book_holds_under_supertrend_with_too_few_bars_for_a_band_is_held_and_every_other_line_decides}
- [x] Grimes's wide bar needs the 10 bars before it with some range among them; with fewer, or all ranges zero, it is no
      {id: money-grimes-wide-unread; files: desk/grimes.py, tests/unit/test_grimes.py; check: tests/unit/test_grimes.py::test_a_bar_with_fewer_than_ten_bars_before_it_or_none_with_a_range_is_never_read_as_wide}
- [x] The emergencies' ranking has one home, the crash watch's own (canon A1.3, pattern 8): `emergency.alarms`
      {id: money-alarms-one-home; files: desk/emergency.py, tests/unit/test_emergency.py; check: tests/unit/test_emergency.py::test_emergency_offers_only_what_the_crash_watch_reads}
- [x] **The desk reads the strategies the ladder killed** (LAD-11 STR-17)
      {id: money-rounds-read-killed; files: desk/rounds.py, tests/unit/test_rounds_killed.py; check: tests/unit/test_rounds_killed.py::test_a_round_hands_the_day_the_strategies_the_killed_file_names}
- [x] **A held line missing from LINES never stops the day's record**
      {id: money-record-held-line-missing; files: desk/day_money.py, desk/book_fills.py, tests/unit/test_day_money.py; check: tests/unit/test_day_money.py::test_a_held_line_missing_from_lines_is_named_and_the_days_record_kept}
- [x] **The desk can name a five-minute bar**
      {id: money-five-minute-bar; files: desk/strategy.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_a_rule_declaring_five_minute_bars_is_refused_by_the_daily_engine}
- [x] **The day's currency split never prices a held line at an older close** (BIC-04)
      {id: money-fx-split-owed; files: desk/day_money.py, tests/unit/test_day_money.py; check: tests/unit/test_day_money.py::test_the_currency_split_with_a_held_line_owed_its_close_is_withheld_never_priced_older}
- [x] **A round whose venue's index line is left out says its market filter read no index**
      {id: money-round-tells-index-out; files: desk/rounds.py, tests/unit/test_rounds_index.py; check: tests/unit/test_rounds_index.py::test_a_round_whose_index_line_is_left_out_says_its_market_filter_read_none}
- [x] **SimCity's hourly-message promise hands the report its own day figure**
      {id: money-bases-own-figure; files: desk/simcity_incidents.py, tests/unit/test_simcity_incidents_bases.py; check: tests/unit/test_simcity_incidents_bases.py::test_the_bases_promise_hands_the_hourly_report_its_own_day_figure}
- [x] **SimCity draws the one-line-orders night**
      {id: money-draw-one-line-orders; files: desk/incidents/__init__.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_the_nights_events_include_the_one_line_orders_incident}
- [x] **An intraday buy meets the trend and market filters, as a daily one does**
      {id: money-intraday-trend-filters; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_of_a_line_under_its_200_day_average_is_refused_saying_why}
- [x] **The zoo's pounds count its lines at the zoo's own buy price, never the desk's**
      {id: money-zoo-pounds-at-own-buy; files: desk/day_zoo.py, tests/unit/test_day_zoo.py; check: tests/unit/test_day_zoo.py::test_the_zoos_pounds_price_its_lines_at_its_own_buy_never_the_desks}
- [x] **A line parked by two hands stays parked until each has released it** (EMG-01)
      {id: money-park-per-parker; files: desk/handpark.py, tests/unit/test_handpark.py; check: tests/unit/test_handpark.py::test_a_line_parked_by_two_hands_stays_parked_until_each_releases_it}
- [x] **Two writers of the halt records never share one part file**
      {id: money-halt-part-per-writer; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_a_part_file_another_writer_left_is_never_taken_and_the_record_is_written_whole}
- [x] **The rounds test counts by the step's cap, whatever the cap**
      {id: money-bar-rounds-by-cap; files: tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_rounds_send_the_cap_each_round_until_all_twenty_are_sent_at_any_cap}
- [x] **The day-standing test's watch stub is a real `watch.Look`**
      {id: money-day-standing-real-look; files: tests/unit/test_day_standing.py; check: tests/unit/test_day_standing.py::test_the_watch_stub_is_a_real_look}
- [x] **A dropped link just before the order reaches the broker keeps every promise, for every link message**
      {id: money-faults-link-before-send; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_link_news_before_the_send_is_built_for_every_link_class_and_keeps_its_promises}
- [x] **A US market crash after London shuts halts buying** (EMG-01 EMG-03)
      {id: money-watch-us-after-london; files: desk/watch.py, tests/unit/test_watch.py; check: tests/unit/test_watch.py::test_a_us_crash_read_after_london_shuts_halts_buying}
- [x] **The cost measurement counts every line the desk may trade, never stopping on a zoo line**
      {id: money-slippage-traded-lines; files: lab/slippage.py, tests/unit/test_lab_slippage.py; check: tests/unit/test_lab_slippage.py::test_a_fill_of_a_line_the_zoo_alone_trades_is_measured_never_refused}
- [x] **The INCUBATE file refuses a symbol no traded line has, naming it**
      {id: money-incubate-symbols-named; files: desk/incubation.py, tests/unit/test_incubation.py; check: tests/unit/test_incubation.py::test_the_incubate_file_refuses_a_symbol_no_traded_line_has_naming_it}
- [x] **The day's record keeps the incubating rules' profit and worth apart, beside the desk's and the zoo's**
      {id: money-inc-part-kept; files: desk/day_parts.py, tests/unit/test_day_money.py, tests/unit/test_day_standing.py; check: tests/unit/test_day_money.py::test_the_days_record_keeps_the_incubating_rules_profit_and_worth_apart}
- [x] **The pretend broker keeps a line's stop on the shares it guards when shares beside it are sold**
      {id: money-stranger-sale-keeps-stop; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_sale_of_shares_beside_the_stop_leaves_the_stop_on_the_shares_it_guards}
- [x] **A link hung up before the order reaches the broker keeps every promise**
      {id: money-faults-hang-up-before-send; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_hang_up_before_the_send_is_built_and_keeps_its_promises}
- [x] **A crash halt New York called stays until New York ends a session clear** (EMG-01 EMG-03)
      {id: money-watch-us-lift; files: desk/watch.py, tests/unit/test_watch.py; check: tests/unit/test_watch.py::test_a_us_crash_halt_stays_until_new_york_ends_a_session_clear}
- [x] **His typed command calls and lifts a halt, in his words** (EMG-01)
      {id: money-halt-command; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_his_typed_command_lifts_every_halt_in_force_in_his_words}
- [x] **His typed command releases the kill switch, in his words** (EMG-02)
      {id: money-kill-release-command; files: desk/kill.py, tests/unit/test_kill.py; check: tests/unit/test_kill.py::test_his_typed_release_turns_the_switch_off_in_his_words_and_refuses_when_off}
- [x] **SimCity's stranger drill puts shares beside a line the desk holds**
      {id: money-stranger-beside-held; after: money-stranger-sale-keeps-stop; files: desk/simcity_night.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_the_stranger_drill_injects_beside_a_line_the_desk_holds}
- [x] **A zoo rule's five-minute buy of a line the desk holds is judged on the zoo's own shares**
      {id: money-zoo-intraday-own-side; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_a_zoo_rules_intraday_buy_of_a_line_the_desk_holds_is_never_refused_as_held_already}
- [x] **SimCity draws the one-line-stops night**
      {id: money-draw-one-line-stops; files: desk/incidents/__init__.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_the_nights_events_include_the_one_line_stops_incident}
- [x] **An order the broker rejects after accepting it keeps every promise**
      {id: money-faults-order-rejected; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_an_order_the_broker_rejects_after_accepting_it_is_built_and_keeps_its_promises}
- [x] **The signals the desk did not take, with what their lines did after** (MSG-13)
      {id: money-missed-signals; files: desk/missed.py, tests/unit/test_missed.py, manifest/money.toml; check: tests/unit/test_missed.py::test_a_refused_buy_is_named_with_its_lines_later_move_and_a_filled_one_never}
- [x] **A parked list saved by Excel or Notepad is read, never refused**
      {id: money-handpark-bom; files: desk/handpark.py, tests/unit/test_handpark.py; check: tests/unit/test_handpark.py::test_a_parked_file_saved_with_a_byte_order_mark_parks_its_symbol}
- [x] **A gateway blip while the desk asks the broker about an order ends that order's send, never the paper day**
      {id: money-report-blip-one-order; files: desk/book.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_a_link_lost_while_asking_an_orders_report_ends_that_send_and_the_next_order_goes}
- [x] **A gateway blip while the desk checks the account before an order ends that order alone, never the paper day**
      {id: money-account-blip-one-order; files: desk/book.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_a_link_lost_while_reading_the_account_before_the_place_ends_that_send_and_the_next_order_goes}
- [x] **A gateway blip while the desk moves one holding's stop names that line, and every other line's stop still moves**
      {id: money-restop-blip-one-line; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_link_lost_moving_one_lines_stop_names_that_line_and_every_other_stop_moves}
- [x] **A gateway blip while the desk reads an order's fills after it went ends that send alone, its filled shares counted, never the paper day**
      {id: money-collect-blip-one-order; files: desk/book.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_a_link_lost_reading_the_fills_after_the_place_ends_that_send_its_fill_counted_and_the_next_order_goes}
- [x] **A gateway blip while the round first reads the broker's fills sends nothing that round and names it, never ending the paper day**
      {id: money-round-start-blip-sends-none; files: desk/day.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_link_lost_reading_the_fills_at_the_rounds_start_sends_nothing_and_lists_each_signal_under_the_broker}
- [x] **A gateway blip while the desk looks for shares it did not buy ends that look alone, never the paper day**
      {id: money-strangers-blip-one-look; files: desk/day.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_link_lost_looking_for_shares_the_desk_did_not_buy_names_it_and_the_rounds_orders_go}
- [x] **A loss carries its date, so one day's loss can never refuse another day's buy**
      {id: money-loss-carries-its-date; files: desk/day_parts.py, tests/unit/test_day_standing.py; check: tests/unit/test_day_standing.py::test_a_loss_carries_its_date_so_fridays_never_refuses_mondays_buy}
- [x] **SimCity's gap promise reads the desk's halt by its type, never its words and a rebuilt order**
      {id: money-simcity-gap-reads-types; files: desk/simcity_checks.py, tests/unit/test_simcity_gaps.py; check: tests/unit/test_simcity_gaps.py::test_the_gap_promise_reads_the_halt_by_its_order_and_kind_never_its_words}
- [x] **A gap night SimCity drew but could not live is named on the world's census, never passed as owed**
      {id: money-gap-owed-named; files: desk/simcity_checks.py, desk/simcity_census.py, tests/unit/test_simcity_gaps.py; check: tests/unit/test_simcity_gaps.py::test_a_world_that_ends_with_its_gap_still_owed_names_it_and_fails}
- [x] **Every share the fills sold is closed by a round trip, in every SimCity world**
      {id: money-round-trips-close-every-sale; files: desk/book_fills.py, tests/unit/test_book_invariants.py; check: tests/unit/test_book_invariants.py::test_the_round_trips_close_every_share_the_fills_sold_in_simcity_world_six}
- [x] **SimCity plays a link break after a part fill, for every link message, and keeps its four promises**
      {id: money-faults-after-part-fill; files: desk/simcity_faults.py, desk/broker.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_link_news_after_a_part_fill_is_built_for_every_link_class_and_keeps_its_promises}
- [x] **A halt is never lost to a crash or to another job's read: the halt file is swapped in whole while one lock is held, and a held lock names its file**
      {id: money-halt-swap-under-lock; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_the_halt_file_is_swapped_in_whole_under_its_lock_and_a_held_lock_is_named}
- [x] **A real paper fill replays to the signal the desk recorded, or the replay names the bar that changed under it**
      {id: money-fills-replay-zoo-mu-holds; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; after: money-intraday-chain-kept; check: tests/unit/test_simcity_fills.py::test_a_zoo_fill_whose_bars_were_rewritten_after_it_replays_its_signal_or_names_the_bar}
- [x] **MONEY's stand-in for the broker's listing takes every argument the real one does, so DATA's one-minute limit can land**
      {id: money-listing-stand-in-takes-the-limit; files: tests/unit/test_day_standing.py; check: tests/unit/test_day_standing.py::test_the_stand_in_for_the_listing_takes_every_argument_the_real_one_does}
- [x] **SimCity's slow-step promise is judged at a moment no market is near, so the deep night is green on any day its world draws**
      {id: money-slow-step-quiet-moment; files: desk/simcity_incidents.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_the_slow_step_promise_holds_on_a_day_new_york_trades_at_midnight_utc}
- [x] **A halt writer that finds the halt file's lock held stops at once, naming the file, and leaves the halts in force untouched**
      {id: money-halt-writer-takes-lock; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_a_writer_beside_a_held_lock_is_refused_naming_the_file_and_the_halts_stay_whole}
- [x] **SimCity's "a rehearsal step whose gateway read times out is named, and the next step still runs" holds on every day a world draws, so the deep night turns green**
      {id: money-slow-step-calendar-moment; files: desk/simcity_incidents.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_the_slow_step_promise_holds_on_a_day_new_york_trades_at_midnight_utc}
- [x] **Every five-minute order is traced from signal to fill: before it is sent, the desk keeps the bar its signal read and that bar's close**
      {id: money-intraday-chain-kept; files: desk/bar_rounds.py, desk/book.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_order_keeps_its_chain_with_the_bar_it_read_before_it_is_sent}
- [x] **SimCity keeps a promise that the broker never holds a line short, so a stop that sells a share no side holds turns the night red**
      {id: money-simcity-never-short; files: desk/simcity.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_world_whose_stop_sells_a_share_no_side_holds_breaks_the_never_short_promise}
- [x] **A line found short names the order that sold more than its buy, so the next oversold day points at its cause**
      {id: money-short-names-oversold-order; files: desk/day.py, tests/unit/test_day.py; check: tests/unit/test_day.py::test_a_short_line_names_the_stop_that_sold_more_than_its_buy}
- [x] **A trade made and closed inside one day can be charged its share's own real spread, as IBKR quoted it, instead of one guess for every line**
      {id: money-quoted-spread-intraday; files: desk/orders.py, desk/orders_parts.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_intraday_trade_pays_its_lines_own_quoted_spread_and_a_line_without_one_is_refused}
- [x] **A rule can decide on ten- and thirty-minute bars as well as one, five and fifteen**
      {id: money-intraday-ten-and-thirty; files: desk/intraday.py, tests/unit/test_intraday.py; check: tests/unit/test_intraday.py::test_a_rule_decides_on_ten_and_thirty_minute_bars_alike_in_the_backtest_and_at_the_desk}
- [x] **A bar round trades an intraday rule only on a line whose spread is quoted, and names each line it leaves out, so no intraday fill can ever land on a line the quoted pricing cannot price.**
      {id: money-intraday-lines-quoted-first; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_round_sends_nothing_on_a_line_with_no_quoted_spread_names_it_once_and_every_other_line_trades}
- [x] **An intraday rule's new fills are priced at their line's own quoted spread and a daily rule's are not, while fills already in the ledger on lines with no quoted spread keep the price they were booked at, so the book still prices whole.**
      {id: money-intraday-fills-quoted-ledger; after: money-intraday-lines-quoted-first; files: desk/orders.py, desk/book_fills.py, tests/unit/test_orders.py, tests/unit/test_book_story.py; check: tests/unit/test_book_story.py::test_a_ledger_holding_an_intraday_fill_on_an_unquoted_line_still_prices_whole_and_a_new_intraday_fill_pays_its_quoted_spread}

- [x] **A holding that is well up cannot fall back to a loss: its stop locks half the gain at five per cent up and three quarters at ten** (STP-03)
      {id: money-stop-locks-the-gain; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_stop_locks_half_the_gain_at_five_per_cent_up_and_three_quarters_at_ten_and_never_falls}

- [x] **A simulated week is judged by FIRST-LIGHT's own day clauses, and each drill turns exactly its own clause red** (TST-22)
      {id: money-simulated-week-by-first-light-clauses; files: desk/simcity_night.py, desk/simcity_checks.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_a_clean_week_holds_every_first_light_clause_and_each_drill_turns_exactly_its_own_red}
- [x] **On a weekend, the gap-through-a-resting-stop promise is broken once on purpose, and the deep line says one planted and one caught**
      {id: money-weekend-break-gap-stop; files: desk/simcity_checks.py, desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_weekend_plants_one_break_in_the_gap_through_a_stop_promise_and_the_deep_line_counts_it_caught}
- [x] **A world can be lived with one planted break of the money path, and each of the 3 gap-through-a-stop promises turns red under its own break**
      {id: money-breaks-gap-promises-planted; files: desk/simcity_world.py, desk/simcity_checks.py, tests/unit/test_simcity_gaps.py; check: tests/unit/test_simcity_gaps.py::test_each_gap_promise_turns_red_under_its_own_planted_break}
- [x] **An intraday buy is refused, naming the index, when its market's index line is parked or has no bar of the session before, as the daily round already does**
      {id: money-intraday-index-fresh; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_is_refused_naming_its_index_line_when_that_line_is_parked_or_stale_and_a_sell_still_goes}
- [x] **Every round asks one function whether a buy is refused, so a check the daily round gains is the five-minute round's and the zoo's the same day**
      {id: money-one-refusal-for-every-buy; after: money-intraday-index-fresh; files: desk/day_send.py, desk/day.py, desk/day_zoo.py, desk/bar_rounds.py, tests/unit/test_day_send.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_day_send.py::test_every_refusal_of_a_buy_is_said_alike_by_the_daily_the_zoo_and_the_five_minute_round}
- [x] **An intraday buy is refused, naming the index, when its market's index line is parked or has no bar of the session before, as the daily round already does**
      {id: money-intraday-index-fresh-recut; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_buy_is_refused_naming_its_index_line_when_that_line_is_parked_or_stale_and_a_sell_still_goes}
- [x] **One function says whether a buy is refused, the trend and market filters included; the daily round, the zoo and the five-minute round each ask it**
      {id: money-trend-in-the-one-refusal; files: desk/day_send.py, desk/day.py, desk/day_zoo.py, desk/bar_rounds.py, desk/incubation.py, tests/unit/test_day_send.py, tests/unit/test_day.py; check: tests/unit/test_day_send.py::test_the_one_refusal_refuses_a_buy_against_the_trend_or_market_filter}
- [x] **One table plants each refusal of a buy once (ISA, retail, parked by hand, held already, against the trend, market index parked) and the daily round, the zoo and the five-minute round give the same words and blocker for it**
      {id: money-every-round-refuses-alike; files: desk/day_send.py, desk/bar_rounds.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_every_refusal_of_a_buy_is_said_alike_by_the_daily_the_zoo_and_the_five_minute_round}
- [x] **A line sold this morning is refused by one function in one set of words, each round saying which sales count (the daily round the desk's own, the zoo and the incubation every side's), so the refusal is no longer written out three times**
      {id: money-sold-this-morning-recut; waits: 2026-12-14; files: desk/day_send.py, desk/day.py, desk/day_zoo.py, desk/incubation.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_line_sold_this_morning_is_refused_in_one_set_of_words_on_the_sides_each_round_counts}


- [x] **SimCity plays link news a second time while the desk is putting its book right after the first (the 10 Dec desk-day, which died at 16:19 on "2110" and again at 16:25 on its recovery), for every link message, and keeps its four promises**
      {id: money-simcity-link-news-during-recovery; files: desk/simcity_faults.py, desk/broker.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_link_news_during_recovery_is_built_for_every_link_class_and_keeps_its_promises}
- [x] **One place says whether a broker fault stops one order, one line or the whole desk, and an order of unknown fate still pulls the kill switch**
      {id: money-fault-reach-one-home; files: desk/book.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_one_home_says_how_far_each_broker_fault_reaches}
- [x] **A broker fault on one line's profit-taking names that line, and every other line still takes its profit and is told of its stop**
      {id: money-profit-fault-one-line; after: money-restop-unasked-go-first; files: desk/restop.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_a_broker_fault_on_one_lines_profit_names_it_and_every_other_line_goes_on}
- [x] **A stop the broker was never asked about because it was silent is asked first at the next step, so no line's stop starves all day**
      {id: money-restop-unasked-go-first; files: desk/restop.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_a_line_left_unasked_by_a_silent_broker_is_asked_first_at_the_next_step}
- [x] **The trading day hands back what it judged: how many strategy and line pairs it decided, and each line it dropped with why**
      {id: money-day-hands-back-what-it-judged; files: desk/day.py, tests/unit/test_day_judged.py; check: tests/unit/test_day_judged.py::test_a_day_hands_back_the_pairs_it_decided_and_each_line_dropped_with_its_reason}
- [x] **Each venue's daily round keeps a record of what it judged: the lines due, the pairs decided, and each line left out with its reason**
      {id: money-round-records-its-judging; files: desk/rounds.py, tests/unit/test_rounds_index.py; after: money-day-hands-back-what-it-judged; check: tests/unit/test_rounds_index.py::test_a_due_round_records_its_pairs_and_names_each_line_left_out_with_its_reason}
- [x] **A round that was due and judged no line is a fault: he is told once that day, the round stays owed, and the other venue still trades**
      {id: money-round-counts-what-it-judged; files: desk/rounds.py, tests/unit/test_rounds_index.py; after: money-round-records-its-judging; check: tests/unit/test_rounds_index.py::test_a_round_that_was_due_and_judged_no_line_is_told_as_a_fault_never_done}
- [x] **The five-minute round records each line it could not judge, and one that should have judged and judged none is a fault**
      {id: money-bar-round-counts-what-it-judged; files: desk/bar_rounds.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_a_five_minute_round_names_each_line_with_no_fresh_bar_and_one_that_judged_none_is_a_fault}
- [x] **SimCity's night names every finding as its own row and sets it beside the night before, so a figure that worsens is red and none is only printed**
      {id: money-simcity-night-names-every-finding; files: desk/simcity_night.py, desk/simcity.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_a_finding_that_is_new_or_doubled_since_last_night_turns_the_night_red_by_name}
- [x] **One refused cancel never loses the record of the orders that were cancelled**
      {id: money-refused-cancel-keeps-the-others; after: paper-refused-cancel-names-the-cancelled; files: desk/book_parts.py, tests/unit/test_book_retry.py; check: tests/unit/test_book_retry.py::test_a_refused_cancel_still_keeps_the_orders_that_were_cancelled}
- [x] **The record of a stop move still owed has one home beside the stop moves themselves**
      {id: money-owed-stop-record-moves-to-restop; files: desk/restop.py, desk/bar_rounds.py, desk/rounds.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_the_owed_record_of_a_venues_stops_is_written_and_read_by_the_stop_mover_alone}
- [x] **A stop move owed on a line whose prices are then parked is still said to be owed**
      {id: money-owed-stop-survives-a-parked-line; files: desk/restop.py, tests/unit/test_rounds_restop.py; after: money-owed-stop-record-moves-to-restop; check: tests/unit/test_rounds_restop.py::test_a_stop_move_owed_on_a_parked_line_is_still_said_to_be_owed}
- [x] **A broker that refuses to list its resting stops is named once, and no other line's stop or profit waits for it**
      {id: money-restop-sides-refusal-named; files: desk/restop.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_a_broker_that_refuses_its_list_of_stops_is_named_and_no_level_is_lost}
- [x] **Every question the stop pass asks the broker goes through one door, in place of a guard written at each call**
      {id: money-one-door-for-every-stop-call; after: money-restop-sides-refusal-named; files: desk/restop.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_every_broker_call_the_stop_pass_makes_failing_on_one_line_names_it_and_every_other_line_goes_on}
- [x] **A stop the broker refuses at every round is told to him once a day for that line, and is still tried each time**
      {id: money-refused-stop-told-once-a-day; after: money-one-door-for-every-stop-call; files: desk/rounds.py, desk/bar_rounds.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_a_stop_refused_at_every_round_is_told_once_that_day_for_its_line_and_still_tried}
- [x] **A day's list of blocked orders is added to, never swapped whole, so a file another program holds for a moment cannot end the desk's step**
      {id: money-blocked-list-added-to; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_a_days_blocked_list_is_kept_while_another_program_holds_it_open_and_reads_as_it_did}
- [x] **A day's buys refused only because buying was halted are asked again once the halt lifts the same day, each judged afresh**
      {id: money-halted-buys-asked-again; files: desk/rounds.py, tests/unit/test_rounds_again.py; check: tests/unit/test_rounds_again.py::test_buys_the_pre_flights_halt_refused_are_judged_again_once_it_lifts_and_a_hand_halts_are_not}
- [x] **A healthy line's stop is moved by the second step however many silent lines stand before it**
      {id: money-restop-silent-goes-last-recut; files: desk/restop.py, tests/unit/test_restop_order.py; check: tests/unit/test_restop_order.py::test_a_healthy_stop_behind_two_silent_lines_is_moved_by_the_second_step}
- [x] **A step that asks the broker about many silent stops ends inside its time and names the lines it did not reach**
      {id: money-restop-pass-ends-inside-its-time; after: money-restop-silent-goes-last-recut; files: desk/restop.py, tests/unit/test_restop_time.py; check: tests/unit/test_restop_time.py::test_a_pass_over_more_silent_lines_than_its_time_allows_ends_in_its_share_and_names_those_not_reached}
- [x] **An order the broker went silent on is looked for by its number before the desk stops everything, and the fault matrix judges a silence the look answered as known**
      {id: money-silent-place-read-back-recut; files: desk/book.py, desk/simcity_faults.py, tests/unit/test_book_silent_place.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_book_silent_place.py::test_a_silent_send_the_broker_holds_leaves_the_switch_off_and_one_it_cannot_read_pulls_it}
- [x] **A buy the zoo's own rule made replays to the same answer the desk recorded, never refused for the desk's five holdings**
      {id: money-zoo-buy-replays-as-recorded; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_zoo_buy_beside_five_desk_holdings_replays_as_it_was_recorded}
- [x] **An order says whether it is a market order or a limit at a price, and every order the desk sends today stays a market order**
      {id: money-order-carries-a-limit-price; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_order_is_a_market_order_or_a_limit_at_a_positive_price_and_a_price_of_zero_is_refused}
- [x] **The pretend broker fills a limit order only at or better than its price, leaves it resting otherwise, and lets a cancel take it away**
      {id: money-pretend-broker-rests-a-limit; after: money-order-carries-a-limit-price; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_limit_order_fills_at_its_price_rests_short_of_it_and_is_cancelled}
- [x] **The risk rules can tell a line bought more than three times in a day**
      {id: money-risk-names-a-line-bought-four-times; files: desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_a_line_whose_buys_filled_four_times_in_a_day_is_named}
- [x] **The risk gate says when the next order may go, so no more than ten leave the desk in a rolling minute**
      {id: money-risk-rate-wait-answer; files: desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_the_eleventh_order_in_a_rolling_minute_is_told_to_wait_until_the_first_leaves_it}
- [x] **A line whose fourth buy has filled today is parked by the desk itself, so a fifth buy is refused by name and its sale still goes**
      {id: money-risk-parks-a-line-bought-four-times; after: money-risk-names-a-line-bought-four-times; files: desk/day_send.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_line_whose_fourth_buy_filled_today_is_parked_by_the_desk_and_its_sale_still_goes}
- [x] **SimCity plays a broker that falls silent while a stop rests**
      {id: money-simcity-silent-while-stop-rests; files: desk/simcity_faults.py, desk/simcity_world.py, desk/simcity_checks.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_a_broker_silent_while_a_stop_rests_leaves_no_share_bare_and_no_buy_twice}
- [x] **A desk that dies after the broker has its order comes back with its book the broker's**
      {id: money-simcity-crash-restart-book-is-brokers; files: desk/simcity_world.py, desk/day.py, desk/book.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_desk_dying_after_the_broker_has_its_order_restarts_with_the_brokers_book}
- [x] **The pretend broker can refuse the stop a buy asks for, leaving the shares held with no stop**
      {id: money-pretend-refuses-a-stop; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_refused_stop_leaves_the_shares_held_with_no_stop_resting_and_other_buys_keep_theirs}
- [x] **SimCity plays one broker fault on each of two lines in one day, and both buys keep every promise**
      {id: money-simcity-two-faults-one-day-recut; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py; check: tests/unit/test_simcity_faults.py::test_two_faults_on_two_lines_in_one_day_buy_each_once_and_keep_every_promise_recut}
- [x] **A soak night lives a thousand fresh worlds, ten times the hundred it lives now**
      {id: money-simcity-soak-ten-times-recut; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_soak_lives_a_thousand_fresh_worlds_ten_times_the_hundred_of_before_recut}
- [x] **The pretend broker can answer a line's order late, so SimCity can be drilled with a slow broker**
      {id: money-simcity-lagging-broker; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_lagging_line_answers_working_at_once_and_fills_at_its_next_market_and_no_other_line_lags}
- [x] **A zoo daily buy whose last bar was rewritten since is named by that bar, never told as a changed signal**
      {id: money-zoo-daily-replay-names-a-rewritten-bar; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_zoo_daily_buy_whose_bar_was_rewritten_since_names_the_bar_never_a_changed_signal}
- [x] **A buy the desk's story kept no decision bar for is counted as not judged, never told as a changed signal**
      {id: money-fills-replay-unkept-bar-counted-unjudged; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_zoo_buy_the_story_kept_no_bar_for_is_counted_unjudged_never_told_as_a_changed_signal}
- [x] **A buy the desk's story kept no decision bar for is counted as not judged, never told as a changed signal**
      {id: money-fills-replay-unkept-bar-counted-unjudged-recut; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_zoo_buy_the_story_kept_no_bar_for_is_counted_unjudged_never_told_as_a_changed_signal}
- [x] **The weekend's deep SimCity run lives one block of at most forty of the hundred worlds a night, so it ends well inside its six hours, and three nights in a row live every world**
      {id: money-deep-night-one-block-of-worlds; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_full_night_lives_one_block_of_the_worlds_and_three_nights_in_a_row_live_them_all}
- [x] **A day with one stray line still writes each side's own profit**
      {id: money-withheld-day-own-lines-profit; files: desk/day.py, desk/day_parts.py, tests/unit/test_day.py, tests/unit/test_day_short.py; check: tests/unit/test_day_short.py::test_a_stray_line_withholds_the_whole_profit_but_never_the_agreeing_sides}
- [x] **An order or a sale for part of a share is refused by name**
      {id: money-order-whole-shares-only; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_order_or_a_sale_of_anything_but_whole_shares_is_refused_by_name}
- [x] **The weekend run breaks every gap promise on purpose, and counts each one caught**
      {id: money-weekend-breaks-every-gap-promise; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_weekend_plants_a_break_in_each_gap_promise_and_the_deep_line_counts_each_caught}
- [x] **A buy priced a hundred times away from the line's last days is refused by name as a unit fault**
      {id: money-buy-refused-on-a-hundredfold-price; files: desk/day_send.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_buy_on_a_price_a_hundred_times_the_days_before_is_refused_by_name_as_a_unit_fault}
- [x] **Refused signals are counted by the rule that refused them, with how those lines then did**
      {id: money-refused-signals-tallied-by-rule; files: desk/missed.py, tests/unit/test_missed.py; check: tests/unit/test_missed.py::test_the_weeks_refused_signals_are_counted_by_rule_with_how_each_rules_lines_then_did}
- [x] **A strategy is kept for the next day without deep-copying its memory, so every simulated day, night run and builder's test run is quicker, and a day's work still does not grow**
      {id: money-rules-kept-without-deep-copy-recut; files: desk/strategy.py, desk/strategy_parts.py, desk/orders.py, desk/book_fills.py, desk/day_parts.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_keeping_a_rule_for_tomorrow_deep_copies_nothing_and_answers_as_one_worked_afresh}
- [x] **Every order sent keeps how its size was worked out**
      {id: money-order-size-breakdown-kept; files: desk/book.py, desk/book_parts2.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_each_order_sent_keeps_once_how_its_size_came_to_be}
- [x] **A buy still resting unfilled counts toward the five lines the desk may hold**
      {id: money-resting-buys-count-to-five-lines; files: desk/day.py, desk/day_send.py, desk/orders.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_buy_still_resting_unfilled_counts_toward_the_five_lines}
- [x] **A load drill runs every daily zoo rule over every line through a broker that fills late, and names each promise broken**
      {id: money-simcity-load-drill-lagging; files: desk/simcity.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_the_load_drill_asks_every_daily_zoo_rule_of_every_line_through_late_fills}
- [x] **A buy filled at a price in the wrong unit never moves its stop to match, and its line is named**
      {id: money-fill-price-unit-never-sets-stop; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_fill_a_hundred_times_the_last_close_never_sets_its_stop}
- [x] **Every sized order keeps the limits it was sized by**
      {id: money-order-keeps-its-size-breakdown; files: desk/orders.py, desk/orders_size.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_a_sized_order_keeps_each_limit_it_was_sized_by}
- [x] **Each week the desk says how many signals each rule stopped, proven in a test file with room for it**
      {id: money-weekly-blocked-signals-told; files: desk/day.py, desk/day_told.py, tests/unit/test_day_told.py; check: tests/unit/test_day_told.py::test_the_weeks_blocked_signals_are_told_by_the_rule_that_stopped_them}
- [x] **A buy made before the London fees changed is checked against the fees of its own day**
      {id: money-fills-replay-fees-of-its-day; files: desk/simcity_fills.py, desk/orders.py, desk/orders_parts.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_buy_sized_under_an_earlier_fee_schedule_replays_under_the_fees_of_its_day}
- [x] **The deep SimCity night lives its worlds in several processes at once, started the same way on every machine, so it ends inside its time**
      {id: money-simcity-worlds-across-spawned-cores; files: desk/simcity.py, desk/simcitycmd.py, desk/simcity_world.py, desk/simcity_census.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_the_nights_worlds_are_lived_by_spawned_processes_across_cores_and_give_the_same_night}
- [x] **The weekend run breaks the book's agreement with the broker on purpose, and sees it caught**
      {id: money-weekend-break-book-apart; after: money-simcity-worlds-across-spawned-cores; files: desk/simcity.py, desk/simcity_world.py, desk/simcity_checks.py, desk/simcitycmd.py, tests/unit/test_simcity_gaps.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcity_gaps.py::test_a_weekend_break_of_the_books_agreement_turns_its_promise_red}
- [x] **A day after a withheld one says its loss limit cannot be judged**
      {id: money-unknown-loss-is-said; files: desk/day_parts.py, tests/unit/test_day_short.py; check: tests/unit/test_day_short.py::test_a_day_after_a_withheld_one_tells_him_the_loss_limit_cannot_be_judged}
- [x] **A red deep run ends by saying what turned it red**
      {id: money-red-deep-run-names-its-cause; files: desk/simcitycmd.py, tests/unit/test_simcitycmd.py; check: tests/unit/test_simcitycmd.py::test_a_red_deep_run_ends_by_naming_what_turned_it_red}
- [x] **A buy made before the capital changed is checked against the capital and pound rate of its own day**
      {id: money-fills-replay-capital-of-its-day; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_buy_made_before_the_capital_changed_replays_under_the_capital_and_pound_rate_of_its_day}
- [x] **A stop set under an earlier stop rule is checked against the rule of its own day**
      {id: money-fills-replay-stop-rules-of-its-day; after: money-fills-replay-capital-of-its-day; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_stop_set_under_an_earlier_stop_rule_replays_as_the_rule_of_its_day_set_it}
- [x] **One SimCity world lives on its own and hands back a plain account of itself**
      {id: money-simcity-world-lived-alone; files: desk/simcity.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_one_world_is_lived_from_its_seed_alone_and_hands_back_an_account_that_crosses_processes}
- [x] **An order whose exchange rate arrives the wrong way round is refused by name, never sized**
      {id: money-order-refuses-an-inverted-rate; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_order_priced_at_dollars_per_pound_instead_of_pounds_per_dollar_is_refused_by_name}
- [x] **Each buy keeps the live price its shares were counted at**
      {id: money-size-row-keeps-its-live-price; files: desk/book_parts2.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_a_buys_size_row_keeps_the_live_price_its_shares_were_counted_at}
- [x] **The fills replay sizes a buy at its kept live price, one with none kept named not judged**
      {id: money-replay-sizes-at-the-kept-live-price; outcome: fl; goal: FL; after: money-size-row-keeps-its-live-price; files: desk/simcity_fills.py, desk/book.py, desk/book_parts2.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_a_buy_counted_at_its_live_price_replays_at_the_live_price_the_desk_kept}
- [x] **The fills replay prices a London buy before 5 December on the fee of its day**
      {id: money-replay-fees-of-its-day; outcome: fl; goal: FL; after: money-replay-sizes-at-the-kept-live-price; files: desk/simcity_fills.py, desk/orders.py, desk/orders_parts.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_a_london_buy_made_before_the_fee_changed_replays_on_the_fee_of_its_day}

- [ ] **His 3x funds' own dips decide where their stops sit: after a gap up, sell half and trail the rest under the highest high by the fund's measured normal dip** (his Mon 21 Dec 2026 order, on his 3x funds).
      Must be true: from a fund's stored 1-minute bars of its last 20 sessions, its normal dip is the 80th percentile of the fall from each session's first-half-hour high to its later low, as a share of that high; a gap up is an open 5% or more over the last close; after one the guidance is sell half now and trail the rest under the highest high since the gap's open by one normal dip, the stop only ever rising; a stop nearer the price than one normal dip is named TOO TIGHT; a holding with no pending stop is named UNPROTECTED. A 2 ATR chandelier is not used: on his 3x funds it sits far too deep under the high.
      Seen failing: 21 Dec, on his 3x funds: stops nearer the price than the funds' own normal dip were hit by dips that came back within minutes, and one holding was left with no stop.
      Done when: planted 1-minute sessions give the 80th-percentile dip exactly; a planted gap day gives the sell-half line with its trailing stop; a lower high never lowers the stop; a stop nearer than the dip is TOO TIGHT and a holding with no stop is UNPROTECTED. Model: sonnet.
      {id: money-t212-guide-dips-gap-chandelier; waits: 2026-12-24; outcome: fl; goal: enabler; evidence: his-2026-12-21; files: desk/t212_guide.py, tests/unit/test_t212_guide.py, manifest/money.toml; check: tests/unit/test_t212_guide.py::test_a_gap_up_says_sell_half_and_trail_the_rest_under_the_high_by_the_funds_own_measured_dip}
- [ ] **His Trading 212 watch sends that guidance to Telegram: sell half on a gap up, raise the trailing stop, a stop too tight, a holding with no stop** (his Mon 21 Dec 2026: "please raise a card to track this behaviour and provide telegram messages as guidance"). The watch already tells each fill, stop, take-profit and RSI/CCI crossing through the one sender; this adds that guidance and reads his pending orders by one more read-only request, still no order path.
      Must be true: each guidance state is one Telegram when it is new and none again until it clears (the watch's own rule); a trailing stop raised by 1% or more is a new state each time; a holding with no pending stop is told UNPROTECTED at the first look after its stop goes; the client still sends only GETs.
      Seen failing: 21 Dec, on his 3x funds: a holding stood with its stop cancelled and no message said so, and none told him to sell half at the gap.
      Done when: a planted account with a gap-up holding sends the sell-half message once and not at the next look; one whose stop is cancelled sends UNPROTECTED once; a raised high sends one raise-the-stop message. Model: sonnet.
      {id: money-t212-guide-in-the-watch; waits: 2026-12-24; after: money-t212-guide-dips-gap-chandelier; outcome: fl; goal: enabler; evidence: his-2026-12-21; files: desk/t212.py, desk/t212_watch.py, tests/unit/test_t212.py, tests/unit/test_t212_watch.py; check: tests/unit/test_t212_watch.py::test_a_gap_up_holding_is_told_sell_half_once_and_a_holding_with_no_stop_is_told_unprotected}
- [x] **The fills replay checks a trailing stop raised before 8 December at the unrounded level its day set**
      {id: money-replay-trail-unrounded-before-the-grid; outcome: fl; goal: FL; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_a_trail_raised_before_trails_kept_the_price_grid_replays_unrounded_as_the_rule_of_its_day}
- [x] **URGENT day-2026-12-21: a SimCity night is set beside each world's own last night, never a night of other worlds**
      {id: money-simcity-night-beside-its-own-worlds; outcome: fl; goal: FL; files: desk/simcity_night.py, desk/simcity.py, tests/unit/test_simcity_night.py; evidence: his-2026-12-21; check: tests/unit/test_simcity_night.py::test_a_night_is_set_beside_each_worlds_own_last_night_never_a_night_of_other_worlds}
- [x] **The desk's trail and the replay's older trail come from one sum in the stops' own module**
      {id: money-trail-one-unrounded-sum; files: desk/restop.py, desk/simcity_fills.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_the_desks_trail_is_the_one_unrounded_trail_floored_onto_the_grid}
- [x] **No buy of the five is refused for its market's index under its 200-day average, nor for its own line's 200-day unless its rule names that filter**
      {id: money-five-buys-no-added-trend-gate; files: desk/trend.py, desk/day_send.py, desk/day.py, tests/unit/test_trend.py, tests/unit/test_day_send.py; check: tests/unit/test_trend.py::test_a_buy_by_the_five_under_a_falling_index_is_sent}
- [x] **The order's settings can hold a buy to one share, for the paper desk's five**
      {id: money-settings-hold-a-buy-to-one-share; outcome: fl; goal: FL; files: desk/orders.py, tests/unit/test_orders.py; evidence: his-2026-12-22; check: tests/unit/test_orders.py::test_a_buy_under_settings_of_one_share_is_one_share_and_a_line_held_buys_no_more}
- [x] **URGENT day-2026-12-22: a halt costs a paper day only if it was in force while a market the desk trades was open**
      {id: money-halt-costs-a-day-only-while-a-market-is-open; outcome: fl; goal: FL; files: desk/halt.py, desk/day.py, tests/unit/test_day.py, tests/unit/test_halt.py; evidence: his-2026-12-22; check: tests/unit/test_day.py::test_a_halt_lifted_before_any_market_opened_costs_no_day_and_one_in_force_in_london_hours_does}
- [ ] **The desk sells no thirds of a holding of the five and trails no stop under it, scene 7 still charging every cost and the golden figures re-pinned by the desk** Replaces money-five-run-faithfully-golden-repinned. Root-blocker row 539; his 22 Dec: "as we are in a purely test phase then let the strategies run faithfully". The set-aside box stopped because scene 7 failed on the currency cost, and it lacked the file that held the cause. Measured on its kept branch, 24 Dec: on main, sold thirds and trails keep freeing the room, so 14 lines trade, five of them US lines, and the currency cost is 9.24 pounds. Without them, four London lines hold the scene's 10,000 pounds of room for the whole fourteen months, no US line is ever bought, and the currency cost is 0.00. So the cause is the scene's room, not the planted prices. Start from the kept branch lane/money-1224-130321-s2. Under his 22 Nov ruling the desk approves a golden figure, its plain-English reason written in the decisions.
      Must be true: a holding of the five, whose authors state no stop, target or trail, is sold only by its rule; a stop it already has stays resting where it is, never raised or cancelled; an author's own stop is kept exactly; gates, limits, halts and kill switches are untouched; scene 7 keeps every assertion it has, every cost line charged, lived with room enough that the five buy a US line by their own rules, its room and every golden figure that moves re-pinned with their reason in the decisions, naming his ruling.
      Seen failing: 24 Dec on main, nine planted shares bought by rsi2_pullback, past one and two times their risk, are sold down to three; on the kept branch scene 7 finds the currency cost 0.00 over fourteen months, four London lines and no US line ever bought.
      Done when: nine shares bought by each of the five, lived past one and two times their risk, are all still held, their stop resting at its first level, and no sale is said; scene 7 passes with every assertion kept and every cost line charged; the golden run and every test that pinned a third or a trail of the five pass on their re-pinned figures, each change explained in the decisions.
      {id: money-five-run-faithfully-scene-seven-whole; outcome: fl; goal: FL; files: desk/restop.py, tests/unit/test_restop.py, tests/unit/test_rounds_restop.py, tests/unit/test_simcity_fills.py, tests/scenes/test_scenes.py, docs/DECISIONS.md; evidence: his-2026-12-22; check: tests/unit/test_restop.py::test_a_holding_of_the_five_sells_no_third_and_trails_no_stop}
- [x] **A SimCity world deals each line's broker faults from its own seed, day and line, so one more order elsewhere never changes the faults every later order meets** (root-blocker row 564)
      {id: money-simcity-faults-dealt-by-line-and-day; outcome: fl; goal: FL; files: desk/simcity_world.py, desk/simcity.py, tests/unit/test_simcity.py, tests/unit/test_simcity_morning.py, tests/unit/test_simcity_gaps.py, tests/unit/test_simcity_night.py, tests/unit/test_simcity_incidents.py; evidence: his-2026-12-22; check: tests/unit/test_simcity.py::test_one_more_order_on_another_line_never_re_deals_the_faults_a_lines_orders_meet}
- [x] **SimCity's gap promises are each proven on a world that lives only its last few sessions, the weeks before kept as history, so the gap tests take seconds** (root-blocker row 551)
      {id: money-simcity-gap-cases-live-their-last-days; outcome: fl; goal: enabler; after: money-simcity-faults-dealt-by-line-and-day; evidence: his-2026-12-22; files: tests/unit/test_simcity.py, tests/unit/test_simcity_gaps.py; check: tests/unit/test_simcity_gaps.py::test_a_gap_still_owed_at_a_worlds_end_is_named_and_one_lived_is_not_within_two_dozen_days}
- [x] **SimCity's night says how many of its worlds held ten counted days in a row, so a desk change that would stop FIRST-LIGHT from ever counting shows the same night** (root-blocker row 561)
      {id: money-simcity-night-tells-ten-counted-days; outcome: fl; goal: FL; files: desk/simcity_night.py, tests/unit/test_simcity_night.py; evidence: his-2026-12-22; check: tests/unit/test_simcity_night.py::test_a_world_with_no_fault_tells_ten_counted_days_in_a_row_and_one_whose_days_failed_tells_none}
- [x] **The broker fault matrix that only its own tests run moves beside those tests, freeing 264 lines of room in the desk for the rehearsal and the cards behind it**
      {id: money-delete-fault-matrix-into-its-tests; outcome: fl; goal: enabler; evidence: check-desk-ceiling-2026-12-24; files: desk/simcity_faults.py, tests/unit/test_simcity_faults.py, manifest/money.toml; check: tests/unit/test_simcity_faults.py::test_the_fault_matrix_lives_beside_its_tests_and_takes_no_room_in_the_desk}
- [x] **The five buy one share a line from his 22 Dec ruling on, and the replay of their buys reads the same rule** (root-blocker row 633)
      {id: money-five-buy-one-share-from-his-ruling; outcome: fl; goal: FL; files: desk/orders.py, desk/day.py, desk/simcity_fills.py, tests/unit/test_day.py, tests/unit/test_orders.py; evidence: his-2026-12-22; check: tests/unit/test_day.py::test_a_buy_of_the_five_decided_since_his_ruling_is_one_share_and_one_before_is_sized_by_room}
- [x] **The nightly fills replay sizes each desk buy at the live price the desk kept for it, and names a buy with no kept price as not judged, never as a wrong size** (root-blocker row 751) (root-blocker row 273)
      {id: money-replay-command-reads-the-kept-live-price; outcome: fl; goal: FL; files: desk/simcity_fills.py, desk/book_parts2.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_the_command_sizes_each_desk_buy_at_the_live_price_its_size_row_kept}
- [ ] **The nightly fills replay sizes each old buy at the live price its shares were counted at** Root-blocker row 751: the replay sizes every buy at its close, never at the live price its size row keeps. Mend the replay, never the record.
      Must be true: each buy replays at its kept live price; one with none kept is named not judged, never a wrong size.
      Seen failing: 23 Dec, the ISF buy of 3 Dec replayed 187 shares where 186 were kept.
      Done when: over a lived ledger the command is clean, names a buy whose kept price is doubled, and names one with no size row not judged.
      {id: money-replay-counted-price-from-its-size-row; outcome: fl; goal: FL; files: desk/simcity_fills.py, desk/book_parts2.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_the_command_replays_each_buy_at_the_live_price_its_size_row_kept_and_names_one_with_none}
- [x] **A rehearsal lives a stretch of a planted day through the desk's own step at every five minutes on a fixed clock, and says what each step did** (root-blocker row 560)
      {id: money-rehearse-lives-a-day-through-the-desks-step; outcome: fl; goal: FL; evidence: his-2026-12-22; files: desk/rehearse.py, tests/unit/test_rehearse.py, manifest/money.toml; check: tests/unit/test_rehearse.py::test_a_rehearsed_hour_lives_every_five_minutes_through_the_desks_own_step_and_names_each_fault}
- [x] **A SimCity night red only because it was set beside other worlds no longer keeps the next night red** (root-blocker row 755)
      {id: money-simcity-red-judged-again-beside-its-own-worlds; outcome: fl; goal: FL; evidence: job-deep; files: desk/simcity_night.py, tests/unit/test_simcity_night.py; check: tests/unit/test_simcity_night.py::test_a_red_night_kept_without_alarms_is_judged_again_only_beside_nights_of_its_own_worlds}
- [ ] **A buy that follows a buy-back past flat is named in the fills replay, never a crash** SimCity's replay of real fills is how a paper day's trades are proven faithful; a crash there proves no line at all.
      Must be true: when a buy-back bought more than the line was short and the same side then buys, the replay finishes and names that buy's shares as wrong.
      Seen failing: read on main 22 Dec by the chat seat's review of the replay, root-blocker row 466 (1), reproduced 25 Dec: the count has no opening buy for those shares and stops with a missing-key error.
      Done when: the test shows the buy-back's size and the later buy's shares each named once, and no error.
      {id: money-fills-buy-after-overbuyback-named; outcome: fl; goal: FL; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; evidence: his-2026-12-22; check: tests/unit/test_simcity_fills.py::test_a_buy_after_a_buy_back_past_flat_is_named_never_a_crash}
- [ ] **The whole book is sold when it falls a fifth from its highest point** His 22 Dec ruling sets 20 per cent from the peak as the most he accepts; the desk stops new buys at 15 but has no level that sells everything. Must be true: once the book stands a fifth or more of its capital below its highest point the desk says the whole book is to be sold, in words naming the fall and the limit, and says nothing while it is nearer the high. Seen failing: 22 Dec, his ruling of 20 per cent found no sale level anywhere in the desk's limits. Done when: the test shows a book 2,000 pounds below its high on 10,000 of capital is told to sell everything, and one 1,999 below is not.
  {id: money-whole-book-sold-at-a-fifth-down; outcome: fl; goal: FL; files: desk/risk.py, tests/unit/test_risk.py; evidence: his-2026-12-22; check: tests/unit/test_risk.py::test_a_book_a_fifth_below_its_high_is_told_to_sell_everything}
- [x] **The paper book knows when it has fallen a quarter from its highest point, the level at which every holding is to be sold** (root-blocker row 529)
      {id: money-book-sale-level-a-quarter-down; outcome: fl; goal: FL; files: desk/risk.py, tests/unit/test_risk.py; evidence: his-2026-12-22; check: tests/unit/test_risk.py::test_a_paper_book_a_quarter_below_its_high_is_due_its_whole_sale_and_a_pound_less_is_not}
- [x] **A SimCity world whose desk was halted by a gap past the loss limit has that halt lifted by its own operator after the day, so later one-line tests are judged on a desk that may trade** (root-blocker row 759)
      {id: money-simcity-operator-lifts-a-gap-halt; outcome: fl; goal: FL; files: desk/simcity_world.py, tests/unit/test_simcity_morning.py; evidence: job-deep-2026-12-24; check: tests/unit/test_simcity_morning.py::test_a_gap_halt_in_a_world_is_lifted_by_its_operator_after_the_day}
- [ ] **A paper book a quarter below its highest point raises go flat, so every holding is sold** Replaces money-whole-book-sold-at-a-fifth-down. Its premise was right that nothing sells the book: the level of a quarter, his 22 Dec, is known on main but no step asks it, so a book past it keeps its holdings. Must be true: when the day's records show the book a quarter or more of its capital below its highest point, the desk raises its go-flat flag in its own folder and tells him once, so the next step halts buying and sells every line; a book a pound short of the quarter raises nothing. Seen failing: read on main 25 Dec, the quarter's level is asked only by its own test and no running step. Done when: the test shows the flag raised and him told at a quarter down, and no flag at a pound less.
  {id: money-book-a-quarter-down-goes-flat; outcome: fl; goal: FL; files: desk/day_told.py, tests/unit/test_day_standing.py; evidence: his-2026-12-22; check: tests/unit/test_day_standing.py::test_a_book_a_quarter_below_its_high_raises_go_flat_and_a_pound_less_does_not}
- [ ] **URGENT: a night on which the desk rightly called a gap halt is owed again, never judged as a broken promise of one line's stops or prices** (root-blocker row 764: SimCity must be green before Mon 28 Dec 14:30; world 74, 28 Jan 2020, a stop sold past the loss limit, the desk rightly halted buying and the judge blamed it).
      Must be true: on a night of the one-line stops or one-line prices incident, when the desk called a new gap halt while that day was lived, the night stays owed, neither kept nor broken, as a line sold whole already is; a new halt of any other caller that day still breaks the promise; a new halt is told by the kept halts before and after the day, never by its date.
      Seen failing: 25 Dec, the deep SimCity run on 4a34206c7, world 74 broke the stops promise and the no-bar promise on the day a rightful gap halt stopped three buys.
      Done when: planted nights on which a gap halt is called are judged on none, and planted nights on which an operator halt is called are each judged broken.
      {id: money-simcity-gap-halt-night-owed; outcome: fl; goal: FL; evidence: job-deep; files: desk/incidents/one_line_stops.py, desk/incidents/one_line_prices.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_a_night_the_desk_called_a_gap_halt_on_is_owed_and_one_of_another_halt_is_broken}
- [ ] **A book a quarter below its highest raises go flat by itself, so the whole book is sold** His 22 Dec ruling sets the whole-book sale at a 25% fall; the level is written but no step of the day ever asks it. Must be true: when the paper book stands a quarter of its capital below its highest point, the day raises the go-flat flag itself, so buying halts and every held line is sold, and he is told the sale was called; a smaller fall raises nothing. Seen failing: 25 Dec, the sale level has no caller anywhere in the desk, so a 25% fall would sell nothing. Done when: the test plants a fall past the sale level and sees the flag raised and the sale told, and a 20% fall leaves no flag. Measured on main: no step calls the 25% sale level (0 callers) at 9b826d4bd.
  {id: money-quarter-fall-raises-go-flat; outcome: fl; goal: FL; files: desk/day_told.py, tests/unit/test_day_told.py; evidence: his-2026-12-22; check: tests/unit/test_day_told.py::test_a_book_a_quarter_below_its_high_raises_go_flat_and_a_fifth_does_not}
- [ ] **A SimCity night is set beside only the nights whose worlds were dealt the same way, and an alarm already standing is never cleared by a change of dealing** Root-blocker row 765: since faults were dealt anew on 24 Dec, seeds 40 to 79 are no longer the worlds they were, so their counts rose with nothing wrong and stay red; the record keeps seeds but not how they were dealt. Must be true: each night's record keeps a mark of how its worlds were dealt; counts are compared only between nights of one mark, so a true doubling under one mark is still red; an alarm a red night left standing still stands on a night of a new mark until its count falls. Seen failing: deep runs of 24 and 25 Dec red on four counts that first rose when the dealing changed (all book-apart days fell, 244 to 221). Done when: the test shows a doubled count red beside a night of the same mark and not beside one of another mark, and a standing alarm still red on a night of a new mark.
  {id: money-simcity-night-compared-only-under-one-dealing; outcome: fl; goal: FL; files: desk/simcity_night.py, desk/simcity.py, tests/unit/test_simcity_night.py; evidence: job-deep-2026-12-24; check: tests/unit/test_simcity_night.py::test_a_night_is_compared_only_with_nights_dealt_the_same_way_and_a_standing_alarm_outlives_a_new_dealing}
- [ ] **A SimCity night's dealing mark changes when the tradable lines change, so a re-dealt world is never set beside its old self** Root-blocker row 769, part one. Must be true: the mark a night keeps for how its worlds were dealt is made from its seeds and from the set of lines it may trade, so adding or removing a tradable line gives a new mark and the same lines give the same mark whatever their order; nights of different marks are never set beside each other. Seen failing: 22 Dec, four more funds made tradable re-dealt every world, worlds 44, 46 and 48 went from 26, 70 and 70 round trips to 73, 25 and 18 on the same prices, and the deep runs of 24 and 25 Dec stood red on counts that rose only because of it. Done when: the test shows two nights of the same seeds but one more tradable line carry different marks, the same lines in another order the same mark, and a doubled count is not compared across the two marks.
  {id: money-simcity-mark-changes-with-tradable-lines; after: money-simcity-night-compared-only-under-one-dealing; outcome: fl; goal: FL; files: desk/simcity_night.py, desk/simcity.py, tests/unit/test_simcity_night.py; evidence: job-deep; check: tests/unit/test_simcity_night.py::test_a_nights_dealing_mark_changes_when_its_tradable_lines_change}
- [ ] **Delete the unused strategy decision wrappers, to make room for the SimCity gap-halt and data-repair cards** root-blocker row 767: the desk folder is 46 lines under its ceiling, under the 50 a card needs, and the ceiling never moves; these wrappers free about 97 lines. Must be true: no module-level decision wrapper that only tests call stays in the nine library strategies; every rule, its library row and its tests stay, the tests calling the rule itself; the breadth-thrust strategy is untouched. Seen failing: 25 Dec, two SimCity and data cards waited for room under the desk ceiling. Done when: the test shows none of these wrappers is still defined and every rule test passes. Deletes: no test
  {id: money-delete-unused-strategy-decision-wrappers; outcome: fl; goal: enabler; files: desk/eponymous_bollinger_squeeze.py, desk/eponymous_breakouts.py, desk/eponymous_clenow_momentum.py, desk/eponymous_connors.py, desk/eponymous_connors_three_day_high_low.py, desk/eponymous_faber_tactical.py, desk/eponymous_keltner_channel_trend.py, desk/eponymous_raschke_swing.py, desk/eponymous_williams_r.py, tests/unit/test_eponymous_bands.py, tests/unit/test_eponymous_bollinger_squeeze.py, tests/unit/test_eponymous_connors.py, tests/unit/test_eponymous_connors_three_day_high_low.py, tests/unit/test_eponymous_faber_tactical.py, tests/unit/test_eponymous_keltner_channel_trend.py, tests/unit/test_eponymous_williams_r.py; evidence: his-2026-12-25; check: tests/unit/test_eponymous_bands.py::test_no_library_strategy_keeps_a_decision_wrapper_only_tests_call}
- [ ] **Every SimCity incident is lived by a night, or says why it cannot be** Root-blocker row 768: three incidents are tried by their own unit test alone, so their promises never meet a night's worlds. Must be true: each incident in the incidents folder is drawn on nights, or carries its written reason why not, and a new one listed nowhere is named by a failing test. Seen failing: 25 Dec, read on main, the outside, dropped and one-line store incidents are drawn by no night and excused nowhere. Done when: the test names no incident that is neither drawn nor excused.
  {id: money-simcity-every-incident-drawn-or-excused; outcome: fl; goal: FL; after: money-simcity-night-compared-only-under-one-dealing; files: desk/incidents/__init__.py, desk/incidents/outside.py, desk/incidents/dropped.py, desk/incidents/one_line_store.py, tests/unit/test_simcity_incidents.py; evidence: job-deep-2026-12-24; check: tests/unit/test_simcity_incidents.py::test_every_incident_module_is_drawn_by_the_registry_or_says_why_it_cannot_be}

## Phase 3 — the money path, on paper

Begun alongside phase 2 by his ruling of 13 November: "Five lanes, phase 3 now".

- [ ] **FIRST-LIGHT: ten consecutive clean trading days**
- [ ] **One pre-flight each trading morning, before the open:** the whole check green on main;
      one SimCity world lived; each rung's known-answer cases (a planted edge passes, noise
      fails); the paper Gateway's handshake; every line's data fresh and its checksums whole;
      a canary bar compared across two sources; the messenger's delivery proven; a halt in
      force named. One record, one go/no-go line; a no-go halts buying for the day, never
      silently (OPS-04, GOV-13)
- [ ] **One deep run each night after the US close, and a full one each weekend:** the hundred
      SimCity worlds with faults and drills, the stress scenarios, the rungs' null and power
      calibration, a synthetic round trip of every order type through the pretend broker,
      every trade's lifecycle traced end to end; the weekend run adds the deliberate breaks
      of the money path. One record each, folded into the morning line (TST-20)

### The paper lane's book

- [x] **A conformance run's own shares that no book records are booked from the broker and sold**
      {id: paper-conformance-books-the-brokers-orphans; outcome: fl; evidence: records-2026-12-16; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_shares_under_the_runs_own_stop_that_no_book_records_are_booked_and_sold}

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

- [x] **A broker that falls silent on the account read leaves a record of what it did send**
      {id: paper-silence-kept; after: paper-conformance-silence-named; files: desk/conformance.py, desk/conformance_parts.py, desk/paper.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_an_account_read_that_gets_no_end_keeps_what_the_broker_did_send_with_its_times}
- [x] **The order test varies what it sends from run to run**
      {id: paper-conformance-varied; after: paper-silence-kept; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_the_seed_draws_the_order_of_the_steps_and_no_order_leaves_a_share_bare}
- [x] **A cancel the broker gives no answer to within its time is settled by reading the account, never by pulling the kill switch**
      {id: paper-cancel-silence-never-kills; files: desk/placing.py, tests/unit/test_paper_contract.py; check: tests/unit/test_paper_contract.py::test_a_cancel_the_broker_is_silent_on_is_settled_by_the_account_and_the_kill_switch_stays_off}
- [x] **A sale of a line held under two or more of the desk's own stops cancels them all first and sells, never refusing for ever**
      {id: paper-sale-under-several-own-stops; files: desk/placing.py, tests/unit/test_paper_contract.py; check: tests/unit/test_paper_contract.py::test_a_sale_under_two_of_the_desks_own_stops_cancels_both_and_sells}
- [x] **The order test sends limit orders, one of which never fills**
      {id: paper-conformance-limit-unfilled; after: paper-conformance-varied, money-limit-order; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_limit_that_cannot_fill_is_cancelled_and_seen_gone}
- [x] **The order test works two tickers at once, restarts halfway and sends one order twice**
      {id: paper-conformance-two-and-restart; after: paper-conformance-varied; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_restart_at_any_step_and_a_repeated_send_leave_one_share_and_its_stop}
- [x] **A line the broker never answers for does not keep the lines behind it without their stops**
      {id: paper-silent-lines-asked-last; after: paper-fills-unlisted-line-alone; files: desk/running_parts.py, desk/running_notes.py, tests/unit/test_running_parts.py; check: tests/unit/test_running_parts.py::test_two_lines_always_silent_never_keep_a_third_without_its_stop}
- [x] **A sale that never left, as its line's old stop did not answer, holds back that line alone**
      {id: paper-sale-never-left-holds-its-line; after: paper-silent-lines-asked-last; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_sale_that_never_left_holds_back_its_own_line_and_the_switch_stays_off}
- [x] **A refused cancel says which orders were cancelled and names every one refused**
      {id: paper-refused-cancel-names-the-cancelled; after: paper-sale-never-left-holds-its-line; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_refused_cancel_gives_the_orders_cancelled_and_names_every_one_refused}
- [x] **The door to the broker holds no question the desk never asks, so a time limit is kept in one place and not also in a spare copy nobody runs**
      {id: paper-door-no-unasked-question; waits: 2026-12-14; after: data-one-live-question; files: desk/paper.py, tests/unit/test_paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper.py::test_every_question_the_door_can_ask_is_asked_by_the_desk}
- [x] **The paper door reads a US line's every trade, read-only**
      {id: paper-us-rtvolume-door; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_rtvolume_ticks_are_read_as_trades_an_empty_price_skipped_and_a_refusal_named}

- [x] **A restart re-stops each side apart, never a second stop on the zoo's shares**
      {id: money-recover-per-side; after: money-short-line-fault; files: desk/running_parts.py, desk/paper.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_line_only_the_zoo_holds_under_its_own_stop_is_left_as_it_is_after_a_restart}
- [x] **A cancel the broker already holds as pending never stops the rehearsal**
      {id: paper-pending-cancel-waits; files: desk/placing.py, desk/placing_parts.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_cancel_already_pending_is_named_waiting_never_refused}
- [x] The read-only check of the paper account's positions and open orders against the
- [x] Each of the twenty lines as the broker lists it, read-only: its number there, its
- [x] The fills and the orders the broker reports, read-only: each fill under the broker's
      id with its price back in the line's currency, and the desk's own orders and stops
      told from anyone else's (`desk/reports.py`, #86; real gateway 13 November: 21 fills,
      none the desk's, no order open; before real fills are written, the broker's later
      corrections of a fill, R-PAPER-5; the true shape of an open order is seen on the first
      real one) {id: paper-reports; files: desk/reports.py, desk/paper.py,
      tests/unit/test_reports.py, tests/unit/test_paper.py, manifest.toml}
- [x] The Gateway known before any order: its daily restart and the weekly re-login handled
      answering.) {id: paper-gateway; files: desk/gateway.py, tests/unit/test_gateway.py,
      manifest.toml}
- [x] The check run every day and before any order: the adapter refuses to send until
      {id: paper-check; files: desk/clearance.py, desk/paper.py,
      tests/unit/test_clearance.py, tests/unit/test_paper.py, manifest.toml; after: paper-reports}
- [x] The real paper-broker adapter behind the same interface as `broker.Pretend`, speaking
      {id: paper-adapter; files: desk/placing.py, desk/paper.py, desk/reports.py,
      tests/unit/test_placing.py, tests/unit/test_paper.py, tests/unit/test_reports.py,
      manifest.toml; after: paper-reports, paper-check}
- [x] Stops resting at the broker, each rounded down to its line's price step (done in #123)
      {id: paper-stops; files: desk/placing.py, desk/listing.py,
      tests/unit/test_placing.py, tests/unit/test_listing.py; after: paper-adapter}
- [x] No paper order before the kill switch is drilled, held by the code (done in #113; remains: the
      `after` once it has an id) {id: paper-drill; files: desk/placing.py,
      tests/unit/test_placing.py; after: paper-adapter, paper-stops}
- [x] Morning and evening messages, and an alarm on silence (#142; remains: paper-running calls it, something outside the desk runs `messenger.watch`, his bot key in the desk's environment)
      {id: paper-messages; files: desk/messenger.py, tests/unit/test_messenger.py,
      manifest.toml}
- [x] Unattended running, and recovery from a restart (#152; remains: the process that asks for a step, the price store's door, DATA's rates)
      {id: paper-running; files: desk/running.py, desk/placing.py,
      tests/unit/test_running.py, tests/unit/test_placing.py, manifest.toml; after: paper-adapter, paper-stops, paper-messages}
- [x] **No paper order until the money lane's kill switch has been drilled** (EMG-02)
      {id: paper-kill-drilled; files: desk/running.py, tests/unit/test_running.py; after: money-kill, paper-drill, paper-running}
- [x] Conformance trades, on paper, one London and one US line, each in its market's hours:
      {id: paper-conformance; files: *; after: paper-gateway, paper-check, paper-stops, 
      paper-drill; waits: 2026-11-16}
- [x] The desk's own process supervised: one supervisor, health judged from outside by dated
      operator actions proving seven days without one, bar the ruled Gateway re-login (OPS-01, OPS-02, OPS-04, OPS-10, NS-01)
      {id: paper-supervised; files: desk/supervisor.py, tests/unit/test_supervisor.py; check: tests/unit/test_supervisor.py::test_seven_days_without_an_operator_action_are_counted_from_the_ledger}
- [x] The kill drill: a test in test_supervisor.py kills the supervisor's real step child mid-run and sees it restarted with a dated receipt (G3 split, runner ops 123); never the live desk in market hours (#1993: the real `supervise` loop, the step's child killed from outside, receipts dated 08:00 and 08:05)
      {id: paper-supervised-drill; files: desk/supervisor.py, tests/unit/test_supervisor.py; after: paper-running}
- [x] The running process always on main's latest code, and a money-path change reaching
      it only at a safe point, never mid-send (OPS-05, OPS-16) (#752: the supervisor pulls main fast-forward only between runs with every job's lock held; a failed pull is a receipt and the old code runs on; remains: Windows starting the supervisor)
      {id: paper-on-main; files: desk/supervisor.py, tests/unit/test_supervisor.py}
- [x] The messages: a start-of-day card by 05:40; an end-of-day summary with the profit,
      record, the merge line and the runner's alerts behind the same door (MSG-02, MSG-03,
      MSG-04, MSG-09, MSG-11)
      Remains: hourly P&L (#471, #492), the kill and halt line (#502) and the email fallback (#484, wired into the step in #1309; the runner must hand SMTP_*, a preflight line is owed) landed; desk/messenger.py is at its 400-line limit and desk/ has 92 of 10,500 lines left, so the new messages are a fold inside the desk/ ceiling: shrink or merge messenger code first, as split-desk-keeper did, never a ceiling raise (coordinator 54, 22 Nov: re-carded so it is not blocked; a raise would be his). The daily messages end the last-day lines with the verdict and streak (#1636, MSG-03); the 05:40 start-of-day card (#1864; only the card moved, notes and reminders stay at his 08:00) and the 09:30 "not trading" line (#1852 wired `messenger.idle` into `running._say`; #1880 proves it through the step) landed; the pre-flight line now names the email door (#1925; unset email is READY, phone alone works; the runner must still hand SMTP_*, runner ops) (the streak shows as N of 10, #1665; the streak-above-0 test landed, #1675; messenger.py shrunk to 395 lines, #1698). The evening message now names each lost stop (#805); messenger split to 349 lines (#782)
      {id: paper-cards; files: desk/running.py, tests/unit/test_running*.py, tests/unit/test_command.py, desk/messenger.py, desk/messenger_parts.py, manifest.toml,
      tests/unit/test_messenger.py, tests/unit/test_messenger_parts.py, desk/command.py; after: paper-messages, paper-running}
- [x] FIRST-LIGHT counted by the desk itself: ten consecutive clean days, and a day that
      sent nothing cannot be green (NS-10) (#511: `desk/streak.py`; remains: showing the streak in the day's message and the pre-flight line)
      {id: paper-first-light; files: desk/streak.py, tests/unit/test_streak.py,
      manifest.toml; after: paper-running}
- [x] An independent watcher of the supervisor, which is restarted weekly (OPS-03)
      {id: paper-watcher; files: desk/watcher.py, tests/unit/test_watcher.py; check: tests/unit/test_watcher.py::test_the_watcher_raises_when_the_supervisor_receipt_is_stale}
- [x] The desk supervisor proved in SimCity: a SimCity week run under the supervisor on the pretend broker and
      {id: paper-supervisor-simcity; files: tests/unit/test_supervisor_simcity.py; check: tests/unit/test_supervisor_simcity.py::test_a_simcity_week_under_the_supervisor_restarts_a_killed_step_without_the_operator}
- [x] Backups: the fill ledger and the day records copied twice, one copy off the PC, and a
      restore drilled every quarter (DQ-05, DQ-09) (#515: `desk/records_kept.py`; remains: the runner calling it nightly, runner-side work, coordinator 54, 22 Nov: not his)
      {id: paper-backups; files: desk/backup.py, tests/unit/test_backup.py, manifest.toml}

- [x] **ONE DOOR FOR PRICES, the command's pound**
      {id: paper-door-pound; files: desk/command_parts.py, desk/conformance_parts.py, tests/unit/test_command*.py, tests/unit/test_conformance*.py}
- [x] The desk step's time beside the fill wait (#1868) (split from money-round-cap by runner ops 106, 23 Nov: the lane wall bars
      {id: paper-step-time; files: desk/paper.py, tests/unit/test_paper*.py}
- [x] Running fixtures carry a traded volume (split from money-small by runner ops 108, 23 Nov: the lane wall bars
      {id: paper-small-volume; files: tests/unit/test_running.py, tests/unit/test_running_tell.py}
- [x] The step's two ledger reads hand the book what it needs to halt on a gapped stop (for money-time-gaps, its
      {id: paper-collect-callers; files: desk/running.py, desk/running_parts.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_the_steps_ledger_and_recovery_hand_collect_the_lines_settings_and_tell}
- [x] The step's fixtures carry a real move (for money-small, its 28 Nov ending: a thin-trade flag in the day's buy
      {id: paper-running-move; files: tests/unit/test_running.py, tests/unit/test_running_tell.py; check: tests/unit/test_running.py::test_the_fixtures_buys_clear_twice_their_round_trip_cost}
- [x] One order cap per desk step, PAPER's half (card paper-step-one-cap, R-RUNNER-576; coordinator 333, Sat 28 Nov,
      {id: paper-step-one-cap; files: desk/running.py, tests/unit/test_running_cap.py; after: money-again-carried; check: tests/unit/test_running_cap.py::test_a_step_with_a_day_and_an_intraday_round_sends_at_most_the_cap}
- [x] The paper door keeps the desk's stop and the zoo's stop on one ticker apart (coordinator 284, 28 Nov;
      {id: paper-side-stops; files: desk/paper.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_two_stops_on_one_ticker_rest_apart_by_side}
- [x] The paper account moves and cancels one side's stop alone (coordinator 358, 29 Nov; for zoo-own-side,
      {id: paper-side-moves; files: desk/placing.py, tests/unit/test_placing_restop.py; check: tests/unit/test_placing_restop.py::test_the_zoos_stop_moves_and_cancels_and_the_desks_rests}
- [x] A zoo buy's stop rests on the zoo's own side, and both brokers list both sides' stops (coordinator 403,
      {id: paper-zoo-stop-rests; after: paper-zoo-readers, paper-door-free; files: desk/placing.py, desk/paper.py, desk/running_parts.py, tests/unit/test_placing_restop.py, tests/unit/test_paper.py; check: tests/unit/test_placing_restop.py::test_a_zoo_buys_stop_rests_on_the_zoos_side_and_is_moved_there}
- [x] The paper account's readers take the zoo's client as the desk's own (coordinator 475, 1 Dec; readers
      {id: paper-zoo-readers; files: desk/reports.py, desk/clearance.py, tests/unit/test_reports.py, tests/unit/test_clearance.py; check: tests/unit/test_reports.py::test_a_fill_and_a_stop_under_the_zoos_client_are_the_desks_own}
- [x] A step's second order never finds its client id still taken (coordinator 477, 1 Dec; his 21:4x "Ensure
      {id: paper-door-free; files: desk/paper.py, tests/unit/test_paper.py, tests/unit/test_gateway.py; check: tests/unit/test_paper.py::test_a_conversation_back_to_back_under_one_client_id_is_answered}
- [x] FIRST-LIGHT: the rehearsal ends inside its time and leaves nothing working (coordinator 298, 28 Nov; tag: coordinator 300, Monday's rehearsal reads NO-GO until it lands): Saturday's zoo-on
      {id: paper-rehearsal-wait; files: desk/command.py, desk/placing.py, tests/unit/test_command.py, tests/unit/test_placing.py; check: tests/unit/test_command.py::test_a_rehearsal_of_many_orders_ends_inside_its_time_with_none_working}
- [x] Conformance sees its own shares: on 30 Nov 08:35 (and Fri 27 Nov 13:54) conformance-london refused to
      (client 229, read-only, kestrel2_data/conformance/o417-account-read-20261130.txt) shows the broker holds
      {id: paper-conformance-own-share; files: desk/conformance.py, desk/conformance_tape.py, desk/conformance_parts.py, tests/unit/test_conformance*.py; check: tests/unit/test_conformance.py::test_a_holding_of_the_runs_own_is_read_as_its_own_and_one_both_hold_is_named}
- [x] Conformance never leaves its own shares without a stop (PAPER-s1's finding in #2760, 30 Nov): `settle`
      {id: paper-conformance-stop-kept; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_settle.py, docs/DECISIONS.md; after: paper-conformance-own-share; check: tests/unit/test_conformance_settle.py::test_settle_never_leaves_its_own_held_line_without_a_stop}
- [x] Conformance's settling sale is never barred by the check it must come before (coordinator 461, his 06:1x
      {id: paper-settle-before-check; files: desk/clearance.py, tests/unit/test_clearance.py, tests/unit/test_conformance.py, desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_settle.py, docs/DECISIONS.md; check: tests/unit/test_conformance_settle.py::test_settle_sells_its_own_leftover_on_a_day_not_yet_checked}
- [x] **One line's account difference never stops the desk**
      {id: paper-one-line-account; files: desk/running.py, desk/clearance.py, desk/command.py, desk/placing.py, tests/unit/test_running.py, tests/unit/test_clearance.py, tests/unit/test_command.py, docs/PLAN.md; check: tests/unit/test_running.py::test_a_line_the_check_names_is_refused_alone_and_every_other_line_trades}
- [x] Conformance never draws a line its own buy would be refused on (coordinator 501, Thu 3 Dec): 10 of 20
      {id: paper-conformance-stale-stop; files: desk/conformance_parts.py, tests/unit/test_conformance_soak.py; check: tests/unit/test_conformance_soak.py::test_a_line_trading_under_its_sized_stop_is_never_drawn}
- [x] Conformance never draws a line with no price of today (coordinator 504, Thu 3 Dec): at 15:24 the store held
      {id: paper-conformance-no-price; after: paper-conformance-stale-stop, money-simcity-price-of-today; files: desk/conformance_parts.py, tests/unit/test_conformance.py, tests/unit/test_conformance_soak.py, tests/unit/test_conformance_store.py; check: tests/unit/test_conformance.py::test_a_line_with_no_price_of_today_is_never_drawn}
- [x] Conformance always progresses: one line's fault never stops every run (his Thu 3 Dec: "you must goal and
      {id: paper-conformance-progress; after: money-unprotected-line-found; files: desk/conformance.py, desk/conformance_tape.py, desk/command.py, docs/FAILURE_PATTERNS.md, tests/unit/test_command.py, tests/unit/test_conformance_progress.py; check: tests/unit/test_conformance_progress.py::test_a_line_found_protected_after_unprotected_leaves_the_switch_off_and_the_next_run_sends}
- [x] The hourly Day figure is the day record's own (O209, pattern 8): Tue 1 Dec the 20:03 Telegram said -27.65 while
      {id: paper-pnl-one-figure; files: desk/pnl.py, tests/unit/test_pnl.py; check: tests/unit/test_pnl.py::test_the_hourly_day_figure_is_the_day_records_own}
- [x] The 05:40 card says when the day is checked, never "NOT ready" before its check (his Telegram Thu 3 Dec 05:40:
      {id: paper-morning-card-honest; files: desk/messenger.py, tests/unit/test_messenger.py; check: tests/unit/test_messenger.py::test_the_morning_message_says_whether_anything_stops_the_desk_today}
- [x] The rehearsal's NO-GO names what failed (card nogo-line-names-cause, R-RUNNER-442): a rehearsal whose first
      {id: nogo-line-names-cause; files: desk/command.py, tests/unit/test_command*.py; check: tests/unit/test_command.py::test_an_early_stopped_rehearsal_counts_only_the_steps_it_ran}
- [x] **The paper desk trades his pot's size: 234,000 pounds**
      {id: paper-capital-234k; files: desk/command.py, tests/unit/test_command.py, tests/unit/test_conformance_action.py; after: paper-conformance-reference, rungs-capital-any; check: tests/unit/test_command.py::test_the_paper_capital_is_his_pot_of_234000}
- [x] **The pre-flight names all its items**
      {id: paper-preflight-names-all; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_names_the_check_a_world_the_rungs_the_canary_and_the_checksums}
- [x] **Conformance's tests name only lines that stay**
      {id: paper-conformance-reference; files: tests/unit/test_conformance.py, desk/conformance_parts.py, desk/conformance.py; check: tests/unit/test_conformance.py::test_conformance_holds_with_spy_and_qqq_out_of_lines}

- [x] **The hourly P&L's tests follow the desk's cost rates**
      {id: paper-pnl-follows-rates; files: tests/unit/test_pnl.py; check: tests/unit/test_pnl.py::test_the_hourly_figures_hold_at_doubled_cost_rates}

- [x] **Conformance meets the IDTL morning live**
      {id: paper-conformance-other-side; files: desk/conformance_parts.py, tests/unit/test_conformance_action.py; after: money-one-line-fault; check: tests/unit/test_conformance_action.py::test_a_run_buys_a_zoo_line_under_a_desk_side_stop_and_restops_it}

- [x] **A conformance run with no line priced today does nothing and says so**
      {id: paper-conformance-unpriced; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_store.py; check: tests/unit/test_conformance_store.py::test_a_run_with_no_line_priced_today_does_nothing_and_names_each_line}
- [x] **A part fill at the broker is the same step at the pretend**
      {id: paper-conformance-part-fill; after: paper-conformance-unpriced; files: desk/conformance_parts.py, tests/unit/test_conformance.py, desk/conformance.py; check: tests/unit/test_conformance.py::test_a_part_fill_at_the_broker_is_the_same_step_at_the_pretend}

- [x] **Each order's first fill moment read back from the kept times**
      {id: paper-fill-moments; files: desk/order_times.py, tests/unit/test_order_times.py; check: tests/unit/test_order_times.py::test_each_orders_first_fill_moment_is_read_back_from_the_kept_times}
- [x] **A NO-GO pre-flight halts buying for the day, and the next READY one lifts it** (OPS-04)
      {id: paper-preflight-no-go-halts; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_no_go_preflight_halts_buying_and_the_next_ready_one_lifts_its_halt}
- [x] **The pre-flight proves his phone by a delivered message** (OPS-04)
      {id: paper-preflight-delivered; files: desk/command.py, tests/unit/test_command.py; after: paper-preflight-no-go-halts; check: tests/unit/test_command.py::test_the_preflight_proves_his_phone_by_a_delivered_message}
- [x] **A line that differs names each side's shares beside the broker's**
      {id: paper-gap-by-side; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_a_holding_gap_names_each_sides_shares_beside_the_brokers}

- [x] The pre-flight lifts its own NO-GO halt once that halt's cause is gone, even while another probe is NOT READY (O365,
      {id: paper-preflight-halt-lifts; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_preflight_whose_no_go_cause_is_gone_lifts_its_halt_though_another_probe_is_not_ready}
- [x] Go flat sells every held line it can, and a line it cannot sell is named, never ending the sales of the rest
      {id: paper-goflat-one-line; files: desk/goflat.py, tests/unit/test_goflat.py; check: tests/unit/test_goflat.py::test_go_flat_sells_every_other_line_when_one_line_cannot_be_sold}
- [x] A rehearsal is refused while New York's after-hours can still fill an order past midnight UTC (R-RUNNER-415, the
      {id: paper-trading-hours-midnight; files: desk/trading_hours.py, tests/unit/test_trading_hours.py; check: tests/unit/test_trading_hours.py::test_an_order_could_fill_in_new_yorks_after_hours_past_midnight_utc}
- [x] The gateway's UK clock is the calendar's, changing at 01:00 UTC on the clocks' two Sundays (canon B3, one calendar
      {id: paper-gateway-one-uk-clock; files: desk/gateway.py, tests/unit/test_gateway.py; check: tests/unit/test_gateway.py::test_the_gateways_uk_clock_changes_at_one_in_the_morning_utc_as_the_calendars}
- [x] An SMTP_PORT that is not a number is refused when the email door is made, so the pre-flight's email probe never says
      {id: paper-smtp-port-on-entry; files: desk/messenger_parts.py, tests/unit/test_messenger_parts.py; check: tests/unit/test_messenger_parts.py::test_a_port_that_is_no_number_is_refused_when_the_door_is_made}

- [x] A step whose crash-watch messages his phone did not take still runs its rounds, then fails loudly naming each
      money-watch-phone-down): desk/running.py:258-271 takes `watch.look`'s answer; once `Look.unsent` exists it must
      {id: paper-running-tells-unsent; files: desk/running.py, tests/unit/test_running.py; after: money-watch-phone-down, money-day-standing-real-look; check: tests/unit/test_running.py::test_a_step_runs_its_rounds_then_names_each_message_his_phone_did_not_take}

- [x] The records backup and its quarterly restore drill copy the morning lists of blockers beside the csv records, so a
      restore never loses what the day's verdict reads (`halt.stopped`, `halt.morning`; DQ-05, DQ-09): records_kept.py:33
      {id: paper-backup-blocked-lists; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_the_backup_copies_the_mornings_lists_of_blockers_beside_the_csv_records}
- [x] **The paper account's check counts a short line**
      {id: paper-clearance-short-line; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_a_line_short_in_both_the_book_and_the_account_is_no_difference}
- [x] **A buy that leaves a line flat rests no stop**
      {id: paper-buyback-no-stop; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_buy_that_leaves_a_line_flat_rests_no_stop}
- [x] **The supervisor gives the step the time its fills may take**
      {id: paper-supervisor-step-limit; files: desk/supervisor.py, tests/unit/test_supervisor.py; check: tests/unit/test_supervisor.py::test_the_steps_limit_holds_every_fill_wait_a_round_may_take}
- [x] **His phone is told when a daily message never went**
      {id: paper-watcher-tells-silence; files: desk/watcher.py, tests/unit/test_watcher.py; check: tests/unit/test_watcher.py::test_a_look_tells_him_once_of_a_daily_message_never_delivered}
- [x] **How long a market order waits for its fill is measured**
      {id: paper-order-waits-measured; files: desk/order_times.py, tests/unit/test_order_times.py; check: tests/unit/test_order_times.py::test_each_orders_wait_from_sent_to_first_fill_is_measured_and_an_unfilled_one_named}
- [x] **A moved desk holding is said by one function**
      {id: paper-tape-one-moved; files: desk/conformance_tape.py, tests/unit/test_conformance_soak.py; check: tests/unit/test_conformance_soak.py::test_the_tape_keeps_no_copy_of_the_runs_moved_holding_check}
- [x] **The gateway's 1101 and 1102 are link news**
      {id: paper-link-codes-1101; files: desk/paper.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_the_gateways_1101_and_1102_are_link_news_never_a_kill}
- [x] **A conformance run's shares are its own fills**
      {id: paper-conformance-own-fills; files: desk/conformance.py, desk/conformance_tape.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_zoo_buy_mid_run_never_moves_the_runs_own_shares}
- [x] **A market buy the broker leaves unfilled is a named no-fill, and what needs its fill is not tried**
      {id: paper-conformance-no-fill; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_market_buy_the_broker_leaves_unfilled_is_a_named_no_fill_and_its_sale_is_not_tried}
- [x] **The day's pound takes no broker it never asks**
      {id: paper-pound-no-broker; files: desk/command_parts.py, desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_days_pound_and_the_desks_doors_are_given_no_broker_to_ask}
- [x] **A day's record is owed when the store holds its closes, never by the clock alone**
      {id: paper-record-owed-when-held; files: desk/running.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_day_the_store_has_not_readied_is_not_yet_owed_and_the_step_is_done}
- [x] **A venue the keeper has not readied leaves out only its own lines**
      {id: paper-stale-venue-own-lines; after: paper-record-owed-when-held; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_venue_the_keeper_has_not_readied_parks_only_its_own_lines}
- [x] **Each market's conformance run has its own gateway client id**
      {id: paper-conformance-own-client; files: desk/conformance.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_each_markets_run_talks_to_the_gateway_under_its_own_client_id}
- [x] **Go flat names a line held short, never passes it in silence**
      {id: paper-goflat-names-short; files: desk/goflat.py, tests/unit/test_goflat.py; check: tests/unit/test_goflat.py::test_go_flat_names_a_line_held_short_and_still_sells_the_rest}
- [x] **The step's order cap counts each order's close beside its fill wait**
      {id: paper-cap-counts-close; files: desk/paper.py, tests/unit/test_paper.py; after: money-bar-rounds-by-cap; check: tests/unit/test_paper.py::test_the_steps_orders_with_their_fill_waits_and_closes_leave_the_margin_whole}
- [x] **The account check is handed every line's signed shares, a short line included**
      {id: paper-clearance-signed-shares; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_a_line_held_short_reaches_the_account_check_signed}
- [x] **A conformance run with no live store is a named store fault, never 'no price of today'**
      {id: paper-conformance-store-missing; files: desk/conformance_parts.py, tests/unit/test_conformance_store.py; check: tests/unit/test_conformance_store.py::test_a_run_with_no_live_store_names_the_missing_store_never_a_price_outage}
- [x] **The fill-wait test reads the cap from its one home, never a pinned 7**
      {id: paper-cap-test-no-literal; after: paper-cap-counts-close; files: tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_the_cap_holds_at_a_doubled_fill_wait}
- [x] **A fill the broker corrects is read once, at its latest version, never a refusal of the whole reading**
      {id: paper-reports-correction-kept; files: desk/reports.py, tests/unit/test_reports.py; check: tests/unit/test_reports.py::test_a_corrected_fill_is_read_once_at_its_latest_version_and_a_repeat_still_raises}
- [x] **The morning message tells each halt in force with its reason and the days it has run**
      {id: paper-morning-halt-said; files: desk/messenger.py, tests/unit/test_messenger.py; check: tests/unit/test_messenger.py::test_the_morning_message_tells_each_halt_in_force_with_its_reason_and_days_run}
- [x] **A stop's move counts the other side's cover through the one door, never its own sum**
      {id: paper-restop-one-cover; files: desk/placing.py, tests/unit/test_placing_restop.py; check: tests/unit/test_placing_restop.py::test_a_stops_move_counts_the_other_sides_cover_through_paper_covered}
- [x] **The messenger reads his UK clock from the one calendar, never the gateway's private wrapper**
      {id: paper-messenger-calendar-clock; after: paper-morning-halt-said; files: desk/messenger.py, tests/unit/test_messenger.py; check: tests/unit/test_messenger.py::test_the_messenger_tells_his_uk_hours_with_no_clock_of_the_gateways}
- [x] **The step judges the morning wake on the one calendar's UK clock, never the gateway's private wrapper**
      {id: paper-running-calendar-clock; after: paper-running-tells-unsent; files: desk/running.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_step_after_the_wake_owes_the_check_with_no_clock_of_the_gateways}
- [x] **The account check knows each market's conformance run as conformance's, London's and the US's alike**
      {id: paper-clearance-conformance-ids; after: paper-clearance-short-line; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_the_us_conformance_runs_own_client_is_told_as_conformances_never_a_strangers}
- [x] **The records backup keeps his release of the fall halt beside the csv records** (DQ-05 DQ-09)
      {id: paper-backup-keeps-release; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_the_backup_keeps_his_fall_release_beside_the_csv_records}
- [x] **The desk's record of what it did is added to, never rewritten whole**
      {id: paper-running-notes-append; files: desk/running_notes.py, tests/unit/test_running_notes.py; check: tests/unit/test_running_notes.py::test_a_note_is_appended_and_the_record_before_it_is_never_rewritten}
- [x] **A backup's leftover it cannot clear is named, never ignored** (DQ-05 DQ-09)
      {id: paper-backup-leftover-named; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_a_leftover_partial_copy_that_cannot_be_removed_is_raised_by_name}
- [x] **A rehearsal is refused while any market's fill window opens inside its longest run**
      {id: paper-hours-whole-run; files: desk/trading_hours.py, tests/unit/test_trading_hours.py, tests/unit/test_command.py; check: tests/unit/test_trading_hours.py::test_a_rehearsal_is_refused_when_new_yorks_pre_market_opens_inside_its_longest_run}
- [x] **The day's listings are kept beside another job's unfinished copy, never refused by it**
      {id: paper-listing-own-temp; files: desk/listing.py, tests/unit/test_listing.py; check: tests/unit/test_listing.py::test_a_listing_kept_beside_another_jobs_unfinished_copy_is_kept}
- [x] **A note row cut short is named by its file and row, never a bare unpacking error**
      {id: paper-notes-short-row-named; files: desk/running_notes.py, tests/unit/test_running_notes.py; check: tests/unit/test_running_notes.py::test_a_note_row_cut_short_is_named_by_its_file_and_row}
- [x] **Whether the desk has an email door is one rule, in the email door's own module**
      {id: paper-email-door-one-rule; files: desk/messenger_parts.py, tests/unit/test_messenger_parts.py; check: tests/unit/test_messenger_parts.py::test_the_environment_gives_an_email_door_only_when_its_settings_are_set}
- [x] **A supervisor gone while his Telegram is down still reaches him by email** (OPS-03)
      {id: paper-watcher-mails-gone; after: paper-email-door-one-rule; files: desk/watcher.py, tests/unit/test_watcher.py; check: tests/unit/test_watcher.py::test_a_supervisor_gone_while_telegram_refuses_is_emailed}
- [x] **A restart gives a line back a kept stop only under the desk's own newest buy, never under an id made of nothing**
      {id: paper-recover-no-none-stop; files: desk/running_parts.py, tests/unit/test_running_parts.py; check: tests/unit/test_running_parts.py::test_a_line_with_no_buy_of_the_desks_is_given_no_kept_stop_back_after_a_restart}
- [x] **A day's kept listings that cannot be read are named by their file, never a bare parse error**
      {id: paper-listing-unreadable-named; files: desk/listing.py, tests/unit/test_listing.py; check: tests/unit/test_listing.py::test_a_kept_listings_file_that_is_not_json_is_refused_naming_its_path}
- [x] **A stop that cannot be moved because it is not resting says so, never "1 stops" as if it could**
      {id: paper-restop-unmovable-named; files: desk/placing_parts.py, tests/unit/test_placing_parts.py; check: tests/unit/test_placing_parts.py::test_a_lone_stop_not_resting_is_refused_naming_its_reference_and_state}
- [x] **A row of the order times cut short is named by its file and row, never skipped or a bare TypeError**
      {id: paper-times-short-row-named; files: desk/order_times.py, tests/unit/test_order_times.py; check: tests/unit/test_order_times.py::test_a_times_row_cut_short_is_named_by_its_file_and_row}
- [x] **A drills log the backup cannot read is named by its path, never a bare IndexError** (DQ-05 DQ-09)
      {id: paper-drill-log-unreadable-named; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_a_drills_log_with_no_moment_is_refused_naming_its_path}
- [x] **The rehearsal never calls an order the broker has ended still working**
      {id: paper-rehearsal-ended-orders; files: desk/command_parts.py, tests/unit/test_command_parts.py; check: tests/unit/test_command_parts.py::test_the_rehearsal_calls_an_order_the_broker_ended_never_still_working}
- [x] **A count the broker gives as no number is named as an answer the desk does not read, never a bare int() error**
      {id: paper-listing-count-not-number; files: desk/listing.py, tests/unit/test_listing.py; check: tests/unit/test_listing.py::test_a_count_the_broker_gives_as_no_number_is_refused_as_a_shape_never_a_bare_int}
- [x] **An email port no server can have is refused when the door is made, never at the first send** (OPS-03)
      {id: paper-smtp-port-in-range; files: desk/messenger_parts.py, tests/unit/test_messenger_parts.py; check: tests/unit/test_messenger_parts.py::test_a_port_no_server_can_have_is_refused_when_the_door_is_made}
- [x] **A watcher note that holds no UTC moment is named by its path, never a bare error that silences the watcher** (OPS-03)
      {id: paper-watcher-note-unreadable-named; files: desk/watcher.py, tests/unit/test_watcher.py; check: tests/unit/test_watcher.py::test_a_watcher_note_that_is_no_utc_moment_is_refused_naming_its_path}
- [x] **The pre-flight tells the day's pound from the price store, never from a log no code writes**
      {id: paper-preflight-pound-from-store; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_tells_the_pound_from_the_price_store_never_a_log_no_one_writes}
- [x] **A gateway that hangs up mid-answer is a broken link, never a fault that pulls the kill switch**
      {id: paper-hangup-is-disconnected; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_gateway_hanging_up_mid_answer_is_disconnected_never_a_plain_fault}
- [x] **Link news that the gateway is back, with nothing of this step sent, ends no step**
      {id: paper-link-back-before-send-reads-on; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_sec_def_farm_broken_before_any_send_ends_no_step}
- [x] **The desk's check reads a conformance run's own resting orders as that run's, never a stranger's**
      {id: paper-check-reads-conformance-orders-as-its-own; files: desk/clearance.py, tests/unit/test_clearance.py; check: tests/unit/test_clearance.py::test_a_conformance_runs_resting_orders_mid_run_never_refuse_the_desks_step}
- [x] **An alert says what the machine did, never asks him to look at the PC**
      {id: paper-alerts-say-what-was-done; files: desk/gateway.py, desk/messenger.py, desk/supervisor.py, desk/watcher.py, tests/unit/test_supervisor.py; check: tests/unit/test_supervisor.py::test_every_alert_says_what_the_machine_did_and_asks_him_nothing}
- [x] **A broken European contract-lookup service during a US run, with nothing of the step sent yet, ends no step**
      {id: paper-secdef-farm-before-send-reads-on; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_sec_def_farm_broken_before_any_send_ends_no_step}
- [x] **A connection the gateway resets mid-send is a broken link, never a fault that turns the kill switch on**
      {id: paper-reset-is-disconnected; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_connection_the_gateway_resets_is_disconnected_never_a_plain_fault}

- [x] **One listing the desk cannot trust is named on its line, never a fault that stops every line's read**
      {id: paper-one-listing-fault-named; files: desk/listing.py, tests/unit/test_listing.py; check: tests/unit/test_listing.py::test_one_untrusted_kept_listing_is_named_on_its_line_and_every_other_line_reads}
- [x] **A history question waits as long as IBKR's history farm answers, never the account read's 30 s**
      {id: paper-history-own-wait; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_question_answered_after_thirty_one_seconds_is_read_whole_and_an_account_read_still_times_out}
- [x] **The zoo's stop is the zoo's own at the broker: its sale cancels it first, and one share never rests two stops**
      {id: paper-zoo-stop-is-the-zoos-own; files: desk/placing.py, desk/placing_parts.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_zoo_sale_cancels_the_zoos_own_stop_first_and_one_share_rests_one_stop}
- [x] **A conformance run that did nothing is a failed run, never a green one**
      {id: paper-conformance-nothing-done-fails; files: desk/conformance.py, desk/conformance_tape.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_conformance_run_with_no_price_of_today_fails_naming_its_lines}
- [x] **A run whose last read timed out leaves its own book as the broker's fills say, so the next run begins**
      {id: paper-conformance-own-book-follows-fills; files: desk/conformance.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_an_own_book_share_the_broker_sold_is_settled_from_its_fills_and_the_run_begins}
- [x] **A rehearsal step whose gateway read times out is named, and the next step still runs**
      {id: paper-rehearsal-timeout-step-runs-on; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_rehearsal_step_whose_read_times_out_is_named_and_the_next_step_runs}
- [x] **A conformance step whose link drops mid-send is that step's named SKIP, never a pass or the end of the run**
      {id: paper-conformance-link-drop-skips; files: desk/conformance.py, desk/conformance_parts.py, desk/conformance_tape.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_link_lost_inside_one_conformance_step_skips_it_by_name_and_the_rest_run}
- [x] **The shares a side's stop is for have one home, used by the stop move and the restart alike**
      {id: paper-one-uncovered-sum; files: desk/paper.py, desk/placing.py, desk/running_parts.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_the_shares_a_sides_stop_is_for_have_one_home_used_by_the_restop_and_the_restart}
- [x] **IBKR's answers live in one table, each code with its one typed meaning, replayed through the paper door and the
      'RR.' 28 Nov; root-blocker row 16 (notes register); his Fri 11 Dec 11:47): each gateway code the paper door and the
      written first: every code in the table, replayed through a recorded-tape fake gateway, gives its one typed answer; a code
      {id: paper-gateway-answer-table; files: desk/paper.py, desk/listing.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_every_gateway_code_in_the_answer_table_replays_to_its_one_typed_answer}
- [x] **A conversation with the gateway ends at one overall time limit, however slowly the gateway sends, never a job left hanging on a read**
      {id: paper-dial-one-whole-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_question_the_gateway_trickles_news_into_ends_at_its_one_deadline}
- [x] **Every read from the gateway under `paper.bars` has a deadline, so a gateway that accepts and then says nothing never holds a keeper**
      {id: paper-read-has-a-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_gateway_that_accepts_and_never_answers_ends_the_bars_question_at_its_deadline}
- [x] **Every conversation with the gateway ends at one overall time limit, not only a bars question, so a gateway that keeps sending routine news never holds an account read or a keeper's round open for half an hour**
      {id: paper-every-talk-one-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_an_account_read_the_gateway_trickles_news_into_ends_at_its_one_deadline}
- [x] **A bars question ends within the time its caller has, so a job given 55 seconds is never killed inside the door's 120-second wait**
      {id: paper-bars-callers-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_question_given_its_callers_limit_ends_within_it}
- [x] **A gateway answer that arrives a few bytes at a time still ends at the conversation's one time limit, so a slow bars answer never holds a keeper job past its 55 seconds**
      {id: paper-one-message-one-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_answer_trickled_byte_by_byte_ends_at_its_one_deadline}
- [x] **A conformance run's buy of the desk's size passes the desk's own 3% open-risk cap, so a test of the broker never fails on its own sizing**
      {id: paper-conformance-buy-within-risk-cap; files: desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_the_runs_desk_size_buy_is_sized_within_the_open_risk_cap_the_gate_holds}
- [x] **A conformance run whose earlier sale filled while its read timed out enters that fill before the next run, so one slow answer never stops a market's runs for an hour**
      {id: paper-conformance-catchup-timed-out-sale; files: desk/conformance.py, tests/unit/test_conformance.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_a_sale_filled_while_its_read_timed_out_is_caught_up_and_the_next_run_begins}
- [x] **How the broker lists a line is asked within the time its caller has, so a job given 55 seconds is never killed inside the listing's 150-second wait**
      {id: paper-listing-callers-deadline; files: desk/listing.py, tests/unit/test_listing.py; check: tests/unit/test_listing.py::test_a_listing_read_given_its_callers_limit_ends_within_it}
- [x] **One quiet spell never ends a conversation with the gateway: a read that timed out can be asked again**
      {id: paper-quiet-wait-leaves-the-wire-readable; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_read_that_timed_out_is_asked_again_and_gives_the_whole_message}
- [x] **A conversation the caller means to hold open (the resident US stream) runs to the caller's own time limit, never the door's 150 seconds**
      {id: paper-dial-takes-callers-whole-limit; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_talk_given_its_callers_overall_limit_reads_on_past_the_doors_default}
- [x] **A gateway conversation has one time limit, given one way, and every way it can end is proven through every door**
      {id: paper-one-limit-every-ending; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_every_ending_of_a_conversation_reaches_its_caller_as_itself_through_every_door}
- [x] **The tests' desk holds its venues' index lines, so MONEY can refuse a buy when the index is missing**
      {id: paper-test-desk-holds-its-index; files: tests/unit/test_running.py; check: tests/unit/test_running.py::test_the_tests_desk_holds_each_venues_index_line}
- [x] **His hourly message names the close its Day figure is measured from, and lists only the lines the desk holds**
      {id: paper-day-figure-names-its-base; files: desk/pnl.py, tests/unit/test_pnl.py; check: tests/unit/test_pnl.py::test_the_day_names_the_close_it_is_measured_from_and_a_short_bought_back_is_not_listed}
- [x] **A conversation's spent time limit is told apart from a quiet spell, so no caller that waits out silences can mistake it for one and spin deaf**
      {id: paper-spent-limit-never-a-quiet-spell; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_spent_overall_limit_is_told_apart_from_a_steps_silence}

- [x] **A job's record older than its cadence is NOT READY in the morning's pre-flight, never a pass** (GOV-13 OPS-04)
      {id: paper-preflight-refuses-a-stale-record; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_deep_or_quality_record_older_than_its_cadence_is_not_ready_with_its_age_and_a_fresh_one_passes}
- [x] **A fill of the desk's own on a line the broker no longer lists is named and parked alone, and the fills of every other line are still read**
      {id: paper-fills-unlisted-line-alone; files: desk/reports.py, tests/unit/test_reports.py; check: tests/unit/test_reports.py::test_a_fill_on_an_unlisted_line_is_named_alone_and_every_listed_lines_fills_are_still_read}
- [x] **The door to the broker holds no spare question: the one that reads every trade of a US line is gone, and the five-minute newest-bars question stays**
      {id: paper-door-unasked-trades-gone; after: data-one-live-question; files: desk/paper.py, tests/unit/test_paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper.py::test_every_question_the_door_can_ask_is_asked_by_the_desk}
- [x] **A step that meets six silent orders, a recovery and every stop still ends inside its time, so the runner never kills it part-way through his orders**
      {id: paper-silent-step-ends-inside-its-time; after: paper-silent-lines-asked-last; files: desk/running.py, desk/running_parts.py, tests/unit/test_running_cap.py; check: tests/unit/test_running_cap.py::test_a_step_of_six_silent_orders_a_recovery_and_every_stop_ends_inside_its_time}
- [x] **Inside the file that places orders, the three places that cancel an order read one typed answer, what ended and what was refused, and the cancel the rest of the desk calls is untouched**
      {id: paper-cancel-one-answer-inside-placing; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_the_sale_the_stop_move_and_the_kill_switch_read_one_answer_of_what_ended_and_what_was_refused}
- [x] **Asking the broker to cancel can give one plain answer, what went and what was refused, while every caller keeps working as it does today**
      {id: paper-cancel-answer-beside-the-raise; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_a_cancel_answer_gives_the_ended_and_the_refused_together_and_raises_nothing}
- [x] **A halt in force whose broker refuses to cancel a buy tells him which orders were refused, and the day's kill-switch drill still runs**
      {id: paper-halt-cancel-refusal-told-drill-runs; files: desk/running.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_halt_whose_cancel_is_refused_names_the_refused_and_the_ended_and_the_drill_still_runs}
- [x] **The morning's rehearsal that cannot cancel what it left behind answers NO-GO naming those orders, never ends on a raised error**
      {id: paper-rehearsal-cancel-refused-is-no-go; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_rehearsal_whose_cancel_is_refused_answers_no_go_naming_the_refused_orders}
- [x] **Asking the broker to cancel gives one plain answer inside the placing code, so the kill switch, a sale and a stop's move each read it and none catches an error to learn it**
      {id: paper-cancel-answer-inside-placing; files: desk/placing.py, desk/placing_parts.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_the_kill_switch_a_sale_and_a_stops_move_each_read_one_cancel_answer_and_none_catches_a_refusal}
- [x] **A stop the desk puts right and the broker refuses again is told to him once a day, not at every step**
      {id: paper-put-right-told-once-a-day; files: desk/running.py, desk/running_notes.py, tests/unit/test_running.py, tests/unit/test_running_notes.py; check: tests/unit/test_running.py::test_a_put_right_repeated_at_every_step_is_told_once_a_day_and_a_new_one_is_told_at_once}
- [x] **An order test never counts a step it did not try as done**
      {id: paper-conformance-untried-said; files: desk/conformance.py, desk/conformance_parts.py, desk/conformance_tape.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_run_with_a_step_not_tried_reads_part_by_name_never_whole}
- [x] **An order test whose broker falls silent says which question went unanswered, and leaves no share without a stop**
      {id: paper-conformance-silence-named; after: paper-conformance-untried-said; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_broker_silent_at_any_question_is_named_by_it_and_no_share_is_left_bare_unsaid}
- [x] **Each zoo line's RSI is read on its finished fifteen-minute bars, and a crossing is found once**
      {id: paper-rsi-crossing-read; files: desk/rsi_alarm.py, manifest/paper.toml, tests/unit/test_rsi_alarm.py; check: tests/unit/test_rsi_alarm.py::test_a_line_entering_overbought_or_oversold_on_a_finished_bar_alarms_once_until_it_comes_back}
- [x] **The RSI alarms reach the operator's Telegram, once each, in market hours**
      {id: paper-rsi-alarm-told; after: paper-rsi-crossing-read; files: desk/running.py, desk/rsi_alarm.py, tests/unit/test_running.py, tests/unit/test_rsi_alarm.py; check: tests/unit/test_running.py::test_each_rsi_alarm_is_told_once_in_market_hours_and_never_stops_a_trade}
- [x] **The desk answers whether going live may even be considered, and why not**
      {id: paper-golive-answer; files: desk/golive.py, manifest/paper.toml, tests/unit/test_golive.py; check: tests/unit/test_golive.py::test_going_live_may_be_considered_only_with_both_gates_whole_and_no_open_fault_each_short_one_named}
- [x] **The desk's book comes back whole from its newest copy on an empty machine**
      {id: paper-book-back-from-copy; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_an_empty_machine_given_the_newest_copy_answers_the_same_holdings_cash_and_stops}
- [x] **A conformance run does not begin when the paper gateway is already slow to answer, so it never sends into a silence that pulls the kill switch and bars every later run**
      {id: paper-conformance-slow-gateway-not-begun; files: desk/conformance.py, tests/unit/test_conformance_slow.py; check: tests/unit/test_conformance_slow.py::test_a_run_on_a_gateway_slow_to_answer_its_first_read_sends_nothing_and_leaves_the_switch_off}
- [x] **A conformance run settles a share its book holds beyond its stop, so one share never bars every later run**
      {id: paper-conformance-share-beyond-its-stop-settled; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_a_share_the_book_holds_beyond_the_runs_own_stop_is_sold_and_the_account_found_quiet}
- [x] **The London conformance run judges only London's lines, so a US line's leftover stop never bars it**
      {id: paper-conformance-quiet-judged-per-market; files: desk/conformance.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_another_clients_stop_on_a_line_of_the_other_market_is_named_and_does_not_bar_this_markets_run}
- [x] **The stop test never drops the stop of a share an earlier, withdrawn sale left held**
      {id: paper-stop-step-keeps-an-earlier-shares-stop; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_stop_step_after_a_withdrawn_sale_leaves_the_earlier_shares_stop_resting}
- [x] **Every answer from the paper broker is timed, and a call slower than half its time limit is named before it ever times out**
      {id: paper-broker-answer-times-kept; files: desk/paper.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_a_broker_call_slower_than_half_its_limit_is_named_with_its_time_and_a_quick_one_is_not}
- [x] **Every kept conformance tape is replayed against the pretend broker, and a step where the pretend answers otherwise than the real broker did is named**
      {id: paper-tapes-replayed-against-the-pretend; files: desk/conformance_parts.py, tests/unit/test_conformance_parts.py; check: tests/unit/test_conformance_parts.py::test_a_kept_tape_replays_against_the_pretend_and_a_step_it_answers_otherwise_is_named}
- [x] **The trading day starts only on code whose check passed on main, and its record names that code**
      {id: paper-day-runs-only-checked-code; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_day_starts_only_on_a_commit_checked_on_main_and_names_it_and_a_changed_file_refuses}
- [x] **The paper door sends an order that carries a limit price to the broker as a limit order, never as a market order**
      {id: paper-door-sends-a-limit-price; files: desk/placing.py, desk/placing_parts.py, tests/unit/test_paper_contract.py; check: tests/unit/test_paper_contract.py::test_an_order_with_a_limit_goes_to_the_broker_as_a_limit_order_at_its_price_and_one_without_stays_at_the_market}
- [x] **A share the paper broker holds that no book records and no stop covers is booked from its own fills and sold, so one stray holding never stops every day from counting**
      {id: paper-conformance-bare-leftover-booked-and-sold; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_a_share_the_broker_holds_with_no_book_and_no_stop_is_booked_from_its_own_fills_and_sold_and_one_not_its_own_is_left_named}
- [x] **A desk stop resting one share short of the book is put right even when the zoo holds shares on the same line or the stop sits under an older buy, so no conformance run is barred by it**
      {id: paper-stop-short-put-right-beside-the-zoo; files: desk/running_parts.py, tests/unit/test_running_parts.py; check: tests/unit/test_running_parts.py::test_a_desk_stop_one_share_short_is_put_right_beside_the_zoos_shares_and_under_an_older_buy}
- [x] **The account read, the day's ended orders and the day's fills can each be given a wait**
      {id: paper-reads-take-a-wait; files: desk/paper.py, desk/reports.py, tests/unit/test_reports.py; check: tests/unit/test_reports.py::test_each_broker_reading_given_a_wait_waits_that_long_and_one_not_given_waits_the_usual}
- [x] **A limit order the broker itself ended unfilled is seen gone by the conformance step, never failed because the desk's own cancel had nothing left to name, while one still working after its cancel still fails**
      {id: paper-limit-ended-by-the-broker-is-gone; files: desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_limit_the_broker_itself_ended_unfilled_is_seen_gone_though_the_desks_cancel_names_nothing}
- [x] **The 486 NVDA shares a conformance run bought and never booked go into conformance's own book, so the desk's daily check agrees with the broker and the paper day can count**
      {id: paper-died-runs-shares-booked-from-its-trail; files: desk/conformance.py, desk/conformance_parts.py, desk/order_times.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_shares_a_died_run_bought_whose_stop_was_since_cancelled_are_booked_from_its_own_kept_fills}
- [x] **When the desk looks up an order by its number, each of the broker's three answers gets the same 120 seconds as the order's own fill, so a slow gateway no longer pulls conformance's kill switch over an order that had filled**
      {id: paper-lookup-given-the-fill-wait-measured; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_an_order_looked_up_by_its_number_is_given_the_orders_own_fill_wait_on_each_of_the_three_answers}
- [x] **URGENT day-2026-12-18: when a conformance run died after its buy and an earlier run had bought and sold the same line out, the shares the broker holds are still booked once into its own book from its own record, so the paper day counts**
      {id: paper-orphan-round-trip-told-from-its-sale; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_every_way_a_conformance_run_can_end_leaves_the_shares_booked_once_from_its_own_trail}
- [x] **A conformance run that loses its link just after sending its limit order cancels that limit once the link is back, so nothing it sent is left resting and the run ends clean**
      {id: paper-link-drop-cancels-its-own-limit; files: desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_link_lost_after_the_limit_was_sent_cancels_it_when_the_link_is_back_and_the_run_ends_clean}
- [x] **No conformance run begins within ten minutes of a desk round, nor after three runs of its market that day, so order tests never crowd the desk's own trading**
      {id: paper-conformance-three-runs-ten-minutes-clear; files: desk/conformance.py, desk/conformance_tape.py, tests/unit/test_conformance_gate.py; check: tests/unit/test_conformance_gate.py::test_no_run_begins_within_ten_minutes_of_a_desk_round_nor_after_three_runs_of_its_market_that_day}
- [x] **Every account read a sale makes while it goes is given the order's own wait, so one slow gateway no longer fails a sale that is still going through**
      {id: paper-sale-reads-take-the-fill-wait; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_every_account_read_a_sale_makes_is_given_the_orders_own_fill_wait}
- [x] **The 486 NVDA a died conformance run left at the broker are booked from that run's own fills, so the desk's daily check agrees with the broker and the paper day can count**
      {id: paper-died-run-booked-from-its-latest-run; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_the_486_nvda_a_died_run_left_are_booked_from_its_own_run_never_from_the_runs_its_stop_sold}
- [x] **The one VUSA share a London run died buying is booked from its own accepted buy, so the last share beside the desk's book is put right and the paper day can count**
      {id: paper-died-buy-booked-from-its-accepted-order; after: paper-died-run-booked-from-its-latest-run; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_the_one_vusa_a_run_died_buying_is_booked_from_its_accepted_buy_and_a_clean_line_is_not}
- [x] **A died order test's shares are booked when an earlier day's test of the same line ran at the same minute, so the broker's holding and the desk's book agree and the paper day can count**
      {id: paper-same-minute-runs-told-apart-by-day; after: paper-died-buy-booked-from-its-accepted-order; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_two_runs_of_one_line_at_the_same_minute_on_different_days_are_two_runs_and_only_the_latest_is_booked}
- [x] **A limit order reaches the broker on its line's own price step and in the broker's own unit, as its stop does, so no limit is refused and no limit sale on a pence-priced line is sent at a hundredth of its price**
      {id: paper-limit-sent-on-its-step-and-unit; files: desk/placing.py, tests/unit/test_paper_contract.py; check: tests/unit/test_paper_contract.py::test_a_limit_goes_to_the_broker_on_its_lines_price_step_and_in_its_unit_as_its_stop_does}
- [x] **A died order test's shares are booked into the order tests' own book even when the kill switch is on or the day's three runs are used, so the desk's evening check agrees with the broker and the paper day can count**
      {id: paper-died-shares-booked-when-barred; files: desk/conformance.py, tests/unit/test_conformance_gate.py; check: tests/unit/test_conformance_gate.py::test_a_died_runs_shares_are_booked_even_when_the_switch_is_on_or_the_days_runs_are_used}
- [x] **Every morning's pre-flight line is kept on record, so a paper day can be shown to have been checked before the open**
      {id: paper-preflight-line-kept; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_each_preflight_line_is_kept_on_record}
- [x] **A stop that would die at the end of the day is named and protects nothing, so every held paper position stays covered at the broker if the desk's computer dies**
      {id: paper-day-only-stop-told-apart-at-the-door; files: desk/paper.py, desk/clearance.py, tests/unit/test_clearance.py, tests/unit/test_paper.py; check: tests/unit/test_clearance.py::test_a_stop_for_the_day_only_is_named_and_protects_nothing}
- [x] **The morning pre-flight says when the daily order test has not run since the last trading day, so a broken order path is seen before the open**
      {id: paper-preflight-names-a-stale-order-test; after: paper-preflight-line-kept; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_preflight_with_no_conformance_run_since_the_last_trading_day_is_not_ready}
- [x] **The order tests' cancel of their own leftover orders can be run by itself, selling nothing**
      {id: paper-order-test-leftovers-cancelled-alone; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_leftover_orders_are_cancelled_alone_and_nothing_is_sold}
- [x] **A zoo holding whose stop is gone from the broker is given its stop back, so every held paper position stays covered if the desk's computer dies**
      {id: paper-zoo-stop-gone-is-put-back; files: desk/running_parts.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_held_zoo_line_whose_stop_is_gone_is_given_its_stop_back}
- [x] **A morning with no order test since the last trading day stops buying until one has run, so the desk never buys through an order path nobody has tried**
      {id: paper-stale-order-test-halts-buying; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_preflight_with_a_stale_order_test_halts_buying_until_one_has_run}
- [x] **Orders an order test left resting at the broker are cancelled before the desk's daily check, so the desk's own orders are not held back and the paper day can count**
      {id: paper-order-test-leftovers-cancelled-before-the-days-check; after: paper-order-test-leftovers-cancelled-alone; files: desk/running.py, desk/running_parts.py, desk/paper.py, desk/conformance.py, desk/conformance_parts.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_an_order_test_leftover_is_cancelled_by_the_days_first_step_before_any_order}
- [x] **Going flat on a line both the desk and the zoo hold sells each side's shares under its own side's name, so neither side's stop is left resting on shares already sold**
      {id: paper-go-flat-sells-each-side-by-name; files: desk/goflat.py, tests/unit/test_goflat.py; check: tests/unit/test_goflat.py::test_go_flat_sells_each_sides_shares_as_that_sides_own_order}
- [x] **A sale that filled in full but got no answer from the broker is booked as filled, and the desk keeps trading**
      {id: paper-silent-sale-filled-whole-booked; files: desk/placing.py, desk/paper.py, desk/placing_parts.py, tests/unit/test_placing_silent_sale.py; check: tests/unit/test_placing_silent_sale.py::test_a_sale_the_broker_never_answers_but_filled_whole_is_told_as_filled}
- [x] **The morning pre-flight reads the nightly price-quality result where that job writes it, so a red quality night stops buying**
      {id: paper-preflight-reads-quality-where-written; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_reads_the_quality_record_where_the_nightly_job_writes_it_and_a_red_one_halts_buying}
- [x] **The morning pre-flight sets the last session's closes beside a second source, and prices that disagree halt buying**
      {id: paper-preflight-asks-the-price-canary; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_sets_the_last_sessions_closes_beside_a_second_source_and_a_red_canary_halts_buying}
- [x] **The morning pre-flight checks the price databases whole before the open, and a broken one halts buying**
      {id: paper-preflight-checks-the-price-databases-whole; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_checks_the_price_databases_whole_and_a_broken_one_halts_buying}
- [x] **The morning pre-flight reads each nightly record from the one place its writer puts it**
      {id: paper-preflight-reads-each-record-from-its-writers-home; files: desk/command.py, desk/conformance.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_each_record_the_preflight_reads_is_read_from_the_one_home_its_writer_writes}
- [x] **When go flat is called before the day's first check, its sales go on that same step and are not refused as "not checked today"**
      {id: paper-goflat-sells-after-the-days-first-check; outcome: fl; goal: FL; files: desk/running.py, tests/unit/test_running.py; evidence: his-2026-12-19; check: tests/unit/test_running.py::test_go_flat_called_before_the_days_first_check_sells_on_that_same_step}
- [x] **Shares an order test died holding are booked to the order test's own book by the desk's first step, before the day's check**
      {id: paper-first-step-books-a-died-order-tests-shares; outcome: fl; goal: FL; files: desk/running_parts.py, tests/unit/test_running.py; evidence: his-2026-12-18; check: tests/unit/test_running.py::test_shares_a_died_order_test_left_held_are_booked_to_its_own_book_by_the_desks_first_step}
- [x] **A buy the broker filled in full is judged by its own fills, so shares from another order landing beside it never leave the line unprotected**
      {id: paper-buy-judged-by-its-own-fills; outcome: fl; goal: FL; files: desk/placing.py, tests/unit/test_placing.py; evidence: job-conformance-us-20261217-1510; check: tests/unit/test_placing.py::test_a_buy_filled_whole_is_judged_by_its_own_fills_when_an_earlier_orders_shares_land_beside_it}
- [x] **Go flat sells what a part-filled sale left behind, on the same day, until nothing is held**
      {id: paper-goflat-sells-what-a-part-fill-left; outcome: fl; goal: FL; files: desk/goflat.py, tests/unit/test_goflat.py; evidence: his-2026-12-19; check: tests/unit/test_goflat.py::test_go_flat_sells_the_shares_a_part_filled_sale_left_until_none_is_held}
- [x] **Go flat names a line the broker is silent on and still sells every other line on the same step**
      {id: paper-goflat-goes-on-past-a-silent-line; files: desk/goflat.py, tests/unit/test_goflat.py; after: paper-goflat-sells-what-a-part-fill-left; check: tests/unit/test_goflat.py::test_go_flat_names_a_line_the_broker_is_silent_on_and_still_sells_the_rest}
- [x] **Go flat halts buying on the step he calls it, even when an earlier duty of that step fails**
      {id: paper-goflat-halts-though-the-step-fails; files: desk/goflat.py, desk/running.py, tests/unit/test_running_goflat.py; check: tests/unit/test_running_goflat.py::test_go_flat_halts_buying_on_a_step_whose_ledger_or_drill_fails_and_sells_nothing_on_it}
- [x] **A failed round of orders in one market never costs the other market its round**
      {id: paper-one-markets-failed-round-alone; files: desk/running.py, tests/unit/test_running_markets.py; check: tests/unit/test_running_markets.py::test_one_markets_failed_round_leaves_the_other_markets_made_and_a_lost_link_ends_the_step}
- [x] **One message that cannot be made never keeps the desk's other messages from him**
      {id: paper-one-unmade-message-alone; files: desk/running.py, tests/unit/test_running_say.py; check: tests/unit/test_running_say.py::test_a_message_that_cannot_be_made_is_an_error_and_every_other_message_is_still_told}
- [x] **One share an earlier order test left on a line sits that line out, named, and the order test goes on with the market's next line**
      {id: paper-order-test-leftover-sits-its-line-out; files: desk/conformance.py, tests/unit/test_conformance_market.py; check: tests/unit/test_conformance_market.py::test_an_earlier_runs_leftover_share_sits_its_line_out_named_and_the_run_tests_the_next_line}
- [x] **A leftover share's sale the broker accepts and never fills is tried once more as a limit sale just under the last price, so the leftover clears and the paper day can count**
      {id: paper-leftover-sale-unfilled-tried-once-as-a-limit; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_a_leftover_sale_the_broker_never_fills_is_tried_once_more_as_a_limit_under_the_last_price}
- [x] **Go flat halts buying and cancels the working buys even on a step whose broker listings cannot be read**
      {id: paper-goflat-halts-when-listings-cannot-be-read; files: desk/running.py, tests/unit/test_running_goflat.py; check: tests/unit/test_running_goflat.py::test_go_flat_halts_buying_on_a_step_whose_listings_cannot_be_read_and_sells_nothing_on_it}
- [x] **Each market's order test clears up only its own market's lines, so shares left in New York never stop London's tests**
      {id: paper-order-test-settles-its-own-market; outcome: fl; goal: FL; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_market.py, tests/unit/test_conformance_settle.py; evidence: records-2026-12-18; check: tests/unit/test_conformance_market.py::test_a_run_settles_only_its_own_markets_leftovers_and_the_others_never_bar_it}
- [x] **After a restart, one order the broker will not cancel never keeps every other line without its stop**
      {id: paper-refused-cancel-parks-its-line-in-recovery; outcome: fl; goal: FL; files: desk/running_parts.py, tests/unit/test_running_parts.py, tests/unit/test_running_parts_refused.py; evidence: his-2026-12-19; check: tests/unit/test_running_parts_refused.py::test_a_cancel_refused_after_a_restart_leaves_its_own_line_and_every_other_gets_its_stop_back}
- [ ] **The morning pre-flight counts only an order test that finished clean, read from the order tests' one ledger** Replaces paper-preflight-order-test-done-clean. That box was set aside because its test could not fit in the command's full test file, and it lacked the module that keeps the order tests' ledger, which keeps no date of the last clean run. Today a failed order test leaves its file behind, and the pre-flight takes that file alone as the day's order test done, so a desk whose only order test failed starts buying unwarned; the ledger already knows which runs failed (failure pattern 8, two homes for one fact; his O518 yes of 19 Dec, standing id TRD-15). Must be true: the pre-flight calls the order test done only when a run in either market finished clean since the last trading day, read from the one order-test ledger; a failed or part-done run counts as none, halting buying by name. Seen failing: on main at 64d6b132 a Friday London run that failed at its limit's cancel (the same kind of failure as the London run of Fri 18 Dec 16:20) reads on Monday as "the newest conformance run is 3 days old", READY, and nothing is halted. Done when: the test plants Friday's failed run, sees Monday's pre-flight NO-GO naming the conformance run with its halt in force, then adds a clean Friday run and sees READY with the pre-flight's halt lifted.
      {id: paper-preflight-order-test-clean-from-the-ledger; outcome: fl; goal: FL; files: desk/command.py, desk/conformance_tape.py, tests/unit/test_command.py, tests/unit/test_command_preflight.py; evidence: his-2026-12-19; after: paper-held-account-rehearsal-lives-one-day; check: tests/unit/test_command_preflight.py::test_the_preflight_counts_only_an_order_test_done_clean_and_a_failed_one_halts_buying}
- [x] **A leftover share whose sale will not fill sits out its own line, and the order test goes on with the market's next line**
      {id: paper-leftover-sits-out-its-own-line; outcome: fl; goal: FL; files: desk/conformance.py, tests/unit/test_conformance_market.py; evidence: his-2026-12-21; check: tests/unit/test_conformance_market.py::test_a_leftover_share_its_sale_cannot_sell_sits_out_its_own_line_and_the_run_tests_the_next}
- [x] **The morning pre-flight clears what an order test left resting before it reads the paper account, and names each order it cleared**
      {id: paper-preflight-asks-the-steps-clear-up-first; outcome: fl; goal: FL; files: desk/command.py, tests/unit/test_command_preflight.py; evidence: his-2026-12-18; check: tests/unit/test_command_preflight.py::test_the_preflight_cancels_what_an_order_test_left_resting_before_it_reads_the_account}
- [x] **Every order that ended without a fill and with none of the broker's words kept is named, so no stall goes unexplained**
      {id: paper-unfilled-order-without-words-named; files: desk/order_times.py, tests/unit/test_order_times_wordless.py; check: tests/unit/test_order_times_wordless.py::test_an_order_that_ended_unfilled_with_none_of_the_brokers_words_kept_is_named}
- [x] **An order the desk withdrew unfilled is told with the broker's own reason first, so his phone line leads with why**
      {id: paper-withdrawn-order-reason-first; files: desk/placing.py, tests/unit/test_placing_words.py; check: tests/unit/test_placing_words.py::test_an_order_withdrawn_unfilled_is_told_with_the_brokers_own_words_first}
- [x] **A store fault in a round made again or an intraday round never costs a later round or the day's record**
      {id: paper-store-fault-leaves-later-duties-made; files: desk/running.py, tests/unit/test_running_duties.py; check: tests/unit/test_running_duties.py::test_a_store_fault_in_a_round_made_again_or_an_intraday_round_leaves_every_later_duty_made}
- [x] **The rehearsal's tests that no box names move to a file of their own, so the pre-flight's tests have room to grow**
      {id: paper-rehearsal-unnamed-tests-own-file; files: tests/unit/test_command.py, tests/unit/test_command_rehearsal.py; check: tests/unit/test_command_rehearsal.py::test_the_rehearsals_unnamed_tests_live_in_their_own_file_and_the_preflights_file_has_room}
- [x] **Go flat tells a sale the broker took as gone, even when the broker then goes silent, so in an emergency he is never told a line is still waiting when its sale is already at the broker**
      {id: paper-goflat-sale-gone-told-though-broker-then-silent; files: desk/goflat.py, tests/unit/test_goflat_after_the_sale.py; check: tests/unit/test_goflat_after_the_sale.py::test_go_flat_tells_a_sale_the_broker_took_before_it_went_silent_as_gone_and_sells_every_line}
- [x] **His hourly line of the order tests names each of today's orders that ended unfilled with none of the broker's words kept, so a stall nobody can explain reaches him the hour it happens**
      {id: paper-hourly-names-todays-wordless-order-test-orders; files: desk/conformance_tape.py, desk/order_times.py, tests/unit/test_conformance_tape_wordless.py; check: tests/unit/test_conformance_tape_wordless.py::test_his_hourly_names_todays_order_test_orders_that_ended_unfilled_with_no_words_of_the_broker}
- [x] **A nightly record that is not on file leaves the morning pre-flight NOT READY, and never lifts a halt the pre-flight called**
      {id: paper-preflight-missing-nightly-record-lifts-no-halt; files: desk/command.py, tests/unit/test_command.py, tests/unit/test_command_preflight.py; check: tests/unit/test_command_preflight.py::test_a_nightly_record_not_on_file_lifts_no_halt_and_is_named_not_ready}
- [x] **Go flat halts buying and cancels the working buys even on a step whose day records cannot be read**
      {id: paper-goflat-halts-though-day-records-unread; files: desk/running.py, tests/unit/test_running_goflat.py; check: tests/unit/test_running_goflat.py::test_go_flat_halts_buying_on_a_step_whose_day_records_cannot_be_read_and_sells_nothing}
- [x] **Whichever duty of the desk's step fails, the emergency halt is still called and every duty that does not need it is still made**
      {id: paper-step-every-duty-fails-one-table; files: desk/running.py, tests/unit/test_running_every_duty.py; check: tests/unit/test_running_every_duty.py::test_each_duty_of_a_step_failed_in_turn_leaves_the_halt_called_and_the_rest_made}
- [x] **The order tests' one ledger says when a run last finished clean, in either market, so a failed run can never stand in for a clean one** (TRD-15)
      {id: paper-ledger-says-when-an-order-test-last-finished-clean; files: desk/conformance_tape.py, tests/unit/test_conformance_tape_clean.py; check: tests/unit/test_conformance_tape_clean.py::test_the_ledger_says_when_an_order_test_last_finished_clean_and_a_failed_one_never_counts}
- [x] **Order tests barred alike are told once**
      {id: paper-order-tests-alike-told-once; files: desk/conformance_tape.py, tests/unit/test_conformance_tape_alike.py; check: tests/unit/test_conformance_tape_alike.py::test_three_runs_barred_alike_are_told_once}
- [x] **A pre-flight that lifts its own halt tells him it is lifted, and the telling of halts has a part of its own**
      {id: paper-preflight-halts-told-after-the-lift; files: desk/command.py, tests/unit/test_command_preflight_halts_told.py; check: tests/unit/test_command_preflight_halts_told.py::test_a_preflight_that_lifts_its_own_halt_says_lifted_and_one_of_his_still_standing_in_force}
- [x] **His hourly profit line names each of the desk's own orders of today that ended unfilled with none of the broker's words kept, so a stall of the desk's own reaches him the hour it happens**
      {id: paper-hourly-names-the-desks-own-wordless-orders; files: desk/pnl.py, tests/unit/test_pnl_wordless.py; check: tests/unit/test_pnl_wordless.py::test_his_hourly_names_the_desks_own_orders_of_today_that_ended_unfilled_with_no_words_kept}
- [x] **The rehearsal's tests live one whole day, once, and every other case on a short day through the same code, so they take seconds and prove what they prove now**
      {id: paper-rehearsal-cases-on-a-short-day; files: tests/unit/test_command_rehearsal.py, tests/unit/test_command_rehearsal_brief.py; check: tests/unit/test_command_rehearsal_brief.py::test_a_day_of_half_hour_steps_gives_the_whole_days_verdict_and_every_many_day_test_lives_it}
- [x] **A SimCity night that died with no verdict is told in the morning and halts no buying; a night red for its own findings still halts**
      {id: paper-preflight-died-night-told-never-a-halt; outcome: fl; goal: FL; files: desk/command.py, tests/unit/test_command_preflight_died.py; evidence: his-2026-12-22; check: tests/unit/test_command_preflight_died.py::test_a_simcity_night_that_died_with_no_verdict_is_told_never_a_halt_and_a_red_one_still_halts}
- [x] **His hourly line never says no order test was begun on a day whose three runs are already made**
      {id: paper-order-test-alarm-reads-the-days-cap; outcome: fl; goal: enabler; files: desk/conformance_tape.py, tests/unit/test_conformance_roll_call_cap.py; evidence: his-2026-12-22; check: tests/unit/test_conformance_roll_call_cap.py::test_three_runs_made_today_that_left_no_step_raise_no_fault_of_none_begun}
- [x] **The order test proves at the paper broker that a stop gone missing under a held share is put back by the desk's own recovery** (root-blocker row 683)
      {id: paper-order-test-sees-a-missing-stop-put-back; outcome: fl; goal: FL; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_restored.py; evidence: his-2026-12-19; check: tests/unit/test_conformance_restored.py::test_a_stop_cancelled_under_a_held_share_is_put_back_by_the_desks_own_recovery}
- [x] **The rehearsal beside a held account lives one day, and each other way it can leave that account is judged by the rehearsal's own ending, so its test file runs in seconds**
      {id: paper-held-account-rehearsal-lives-one-day; outcome: fl; goal: enabler; files: tests/unit/test_command_rehearsal.py, tests/unit/test_command.py; evidence: his-2026-12-22; check: tests/unit/test_command_rehearsal.py::test_the_held_account_rehearsal_lives_one_day_and_its_ending_judges_the_rest}
- [x] **The commit a day trades on stays on the desk's record and never reaches his phone as a bare code** (root-blocker row 705)
      {id: paper-commit-kept-never-told-bare; outcome: fl; goal: enabler; files: desk/command.py, desk/running_say.py, tests/unit/test_running_say_commit.py; evidence: his-2026-12-23; check: tests/unit/test_running_say_commit.py::test_the_commit_a_day_trades_on_is_kept_on_the_record_and_never_told_to_him_as_a_bare_code}
- [ ] **A SimCity night red only by counts risen against another night is told, never a halt** His north star T6 and M9. Must be true: such a night is told in the morning's line, no halt; a book apart with no fault planted still halts. Seen failing: 23 Dec, a rise of 21 to 45 days halted buying 07:15-12:24, the day lost; 24 Dec's night is red alike. Done when: the test sees such a night told with no NO-GO, and a book apart NO-GO with a halt.
      {id: paper-preflight-simcity-rise-told-never-a-halt; outcome: fl; goal: FL; files: desk/command.py, tests/unit/test_command_preflight_simcity_told.py; evidence: records-preflight-2026-12-23; check: tests/unit/test_command_preflight_simcity_told.py::test_a_simcity_night_red_only_by_counts_risen_against_another_night_is_told_never_a_halt}
- [ ] **The rehearsal's one whole day of five-minute steps stands alone in its test, so no rehearsal test runs past the time limit** His 20 Dec ruling that a small test takes seconds and a large one is lived once. The box that was to live the whole day once is ticked, yet its test lives the whole day and then four more half-hour days in the same test, and the check that was to catch this passes any test that merely mentions half-hour steps somewhere in its text (failure pattern 1, a word anywhere excusing the whole). The held-account test is another box's; this is the whole-day test alone. Measured on main: the whole-day test 245 s alone, over the 200 s limit and red, about 0.77 s a step over 335 steps, at 865937f4. Must be true: exactly one rehearsal test lives a whole day of five-minute steps, and it makes that one run and nothing else; every other case it held lives half-hour steps in a test of its own, each case's assertions unchanged; the old word check in the brief file gives way to this one. Seen failing: 25 Dec on this PC, the whole-day rehearsal test failed the unit time limit at 245 s, holding nine runs after its whole day began. Done when: the test finds one whole-day rehearsal test making a single run, every other lived rehearsal test on half-hour steps before its first run, and the moved cases passing.
      {id: paper-rehearsal-whole-day-run-alone; outcome: fl; goal: enabler; files: tests/unit/test_command_rehearsal.py, tests/unit/test_command_rehearsal_brief.py; evidence: his-2026-12-20; check: tests/unit/test_command_rehearsal_brief.py::test_the_one_whole_day_run_stands_alone_and_every_other_case_lives_half_hour_steps}
- [ ] **Go flat names every held line and finishes its step when one sale's place goes silent and pulls the kill switch** A re-cut of the set-aside box paper-goflat-silent-place-names-every-line: that box was refused because its red run passed through the send path's own file, which this lane does not own; the fault is that go flat lets the send path's alarm out, so the cure is go flat's alone (his yes of 19 Dec to go flat proven end to end; one line never stops the desk). Replaces paper-goflat-silent-place-names-every-line. Must be true: on a go-flat step where one sale's place goes silent at the broker, buying stays halted, the kill switch stays on, that line is named as possibly sent, every other held line is named with why it was not sold, no sale goes twice or past the switch, and go flat returns so the rest of the step goes on. Seen failing: 25 Dec, on main, three held London lines with the flag set: the first sale's place goes silent, the kill switch is pulled and its alarm leaves go flat, so nothing is said of the other two lines and the step's later duties are skipped. Done when: the test plants that step and sees go flat return, each of the three lines named, the silent one as possibly sent, buying halted, the kill switch on, and exactly one sale sent.
  {id: paper-goflat-keeps-the-send-paths-alarm; outcome: fl; goal: FL; files: desk/goflat.py, tests/unit/test_goflat_silent_place.py; evidence: his-2026-12-19; check: tests/unit/test_goflat_silent_place.py::test_go_flat_names_every_line_when_one_sales_place_goes_silent_and_the_step_goes_on}
- [ ] **No order test begins too late to finish before its market closes, so a half day's early close never leaves its shares held overnight** Root-blocker row 596 (half days, NORTH_STAR line D5) and his 18 Dec words on conformance leftovers: the order test's shares left at the broker beside the desk's book cost the paper days of 15 and 16 Dec. Must be true: an order test begins only while the time left before its market's close is at least its longest run (half an hour), on a half day as on any other; inside that last half hour it sends nothing, says plainly that the close is too near, and that is all well. Seen failing: on main today (25 Dec), on Thursday 31 Dec a London order test may begin at 12:10 with London closing at 12:30, and on Thursday 24 Dec a New York one at 17:45 with New York closing at 18:00; a run takes up to thirty minutes, so its sale and clear-up would meet a shut market and leave its share held. Done when: the test shows no run begins at 12:10 on 31 Dec in London or 17:45 on 24 Dec in New York, each told as all well naming the close, while runs still begin at 11:55 and 17:25 on those days and in the middle of a normal day.
  {id: paper-order-test-begins-only-with-a-run-left-before-the-close; outcome: fl; goal: FL; files: desk/conformance.py, tests/unit/test_conformance_close.py; evidence: his-2026-12-18; check: tests/unit/test_conformance_close.py::test_no_order_test_begins_with_less_than_its_longest_run_left_before_the_close}
- [ ] **The shadow desk's door can never reach the paper broker, so a shadow order can never touch the paper account** Root-blocker row 578, his words of Tue 22 Dec to chat seat 1001: every strategy is to run all day as if trading, on real prices through the desk's own round code to the pretend broker, in its own folder and book, with no order to the account. Before any shadow round is built, the one hard line it rests on comes first: nothing given the shadow's door ever opens a connection to the paper port, whatever it asks. Must be true: the desk has a shadow door, and every reading or order asked through it is refused by name before any connection is opened, so the shadow can never place, cancel or read anything at the paper account. Seen failing: on main today (25 Dec) the desk has no shadow door at all; the only doors it has dial the paper port, so a shadow desk built today on the real round code would reach the paper account. Done when: the test, with every connection out of the process made to fail loudly, asks the account through the shadow door both ways the desk reads it and sees each refused, naming the shadow, with no connection ever attempted.
      {id: paper-shadow-door-never-dials; outcome: fl; goal: FL; files: desk/paper.py, tests/unit/test_paper_shadow.py; evidence: his-2026-12-22; check: tests/unit/test_paper_shadow.py::test_no_conversation_through_the_shadow_desks_door_ever_reaches_the_paper_port}
- [ ] **The desk reads a line's live price from the paper broker, stamped with where it came from and when it arrived** Root-blocker row 704, his words of 23 Dec: his Trading 212 alerts said LATE by 6 to 17 minutes because the newest price the desk had was a stored bar that old, and he asked for the root fix, live quotes from IBKR, read only, on the paper port, never a wider lateness mark; root-blocker row 706 asks the same quotes stamped with their source and the moment received, so a stale price can be refused before any signal or order. This is the first step, the one read every later use takes its price from. Must be true: the desk can ask the paper broker once for a line's live bid, ask and last trade price, through the one door and with a question that places nothing, and gets them back with where they came from and the moment they arrived; a line the broker gives no live price for is refused by its name, never priced from an old bar or a guess. Seen failing: on 23 Dec his alerts for held lines came 6 to 17 minutes late, and on main today (25 Dec) the desk has no way to ask the paper broker for a line's live price at all, only for bars already formed. Measured on main: 0 live prices readable from the paper broker at b960768e. Done when: the test hands the door a broker's answer of a bid of 101.25, an ask of 101.30 and a last trade of 101.27 for SMGB and sees those three prices read back, stamped as from the IBKR paper broker at the moment the clock gave, the question sent being one of the read-only kind; and an answer that ends with no price at all is refused with the line named.
  {id: paper-live-quote-read-stamped-at-the-door; outcome: fl; goal: enabler; files: desk/paper.py, tests/unit/test_paper_quote.py; evidence: his-2026-12-23; check: tests/unit/test_paper_quote.py::test_a_lines_live_quote_is_read_once_stamped_with_its_source_and_arrival_and_one_with_no_price_is_refused_by_name}
- [ ] **The phone's overbought and oversold alarm reads the price store only at a step where a fifteen-minute bar has just finished** Root-blocker row 752 (the pre-flight's rehearsal tests still slow) and his 20 Dec ruling that a small test takes seconds. Measured on main: 3.9 s at 1e6e4ad8b, the time this alarm takes of the 17.6 s the rehearsal test that names each failed step takes alone, reading every open zoo line's fifteen-minute bars at every five-minute step (1,544 store reads over 136 steps), though such a bar finishes only one step in three; the desk's live steps pay the same reads. A step between two finished bars has nothing new to alarm on, and an alarm a missed step left untold is still told at the next step that reads, since every alarm not yet on the delivery record is told. Must be true: at a step where no fifteen-minute bar has finished since the step before, the alarm asks the store nothing; at a step just after one finished, it reads each open zoo line as today and tells each new alarm once. Seen failing: on main on 25 Dec, three steps at 10:05, 10:10 and 10:15 on a London trading Monday each read every open zoo line, the first two for nothing. Done when: the test steps the alarm at 10:05, 10:10 and 10:15 and sees no store read at the first two and every open zoo line read at the third.
      {id: paper-rsi-alarm-reads-only-a-finished-bar; outcome: fl; goal: enabler; files: desk/rsi_alarm.py, tests/unit/test_rsi_alarm.py; evidence: his-2026-12-20; check: tests/unit/test_rsi_alarm.py::test_the_rsi_alarm_reads_the_store_only_at_a_step_where_a_fifteen_minute_bar_has_just_finished}

## Phase 4 — the ladder

Runs now as two lanes, GRID and RUNGS, by his ruling of 13 November. `lab/` may use numpy
and nothing else beyond the standard library and `desk/`. Its ceiling rises from 1,500 to
7,000 lines (`BUDGET.json`, his ruling) when he merges the pull request that carries it.

### The grid lane's book

- [x] **PLUMB 3b: what a strategy holds becomes one daily account book, right to the penny**
      {id: grid-judge-one-daily-book; after: rungs-judge-world-maker; files: manifest/grid.toml, lab/judge_book.py, tests/unit/test_lab_judge_book.py; check: tests/unit/test_lab_judge_book.py::test_the_one_daily_book_agrees_to_the_penny_with_a_separate_calculation}
- [x] **PLUMB 3c: the daily book is right with pounds and dollars, a holiday, a split, a dead line and too many signals**
      {id: grid-judge-book-hard-days; after: grid-judge-one-daily-book; files: manifest/grid.toml, lab/judge_book.py, tests/unit/test_lab_judge_book.py; check: tests/unit/test_lab_judge_book.py::test_the_book_is_right_across_currencies_holidays_splits_deaths_and_copies}
- [x] **PLUMB 11a: the four trend strategies are written down as plain holdings before any result is seen**
      {id: grid-judge-trend-strategies; after: data-judge-broad-funds-held; files: lab/judge_strategies.py, manifest/grid.toml, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_each_trend_strategy_holds_what_its_published_rule_says}
- [x] **PLUMB 2a-i, the reader: a line's prices are read for two units, and the day and both prices are said**
      {id: grid-judge-units-read; after: grid-judge-one-daily-book; files: lab/judge_inputs.py, manifest/grid.toml, tests/unit/test_lab_judge_inputs.py; check: tests/unit/test_lab_judge_inputs.py::test_a_line_of_two_units_or_an_unrecorded_split_is_refused_by_day_and_prices}
- [x] **PLUMB 2b-i, the reader: a line too new or with missing sessions is said to be so by name, never a fault**
      {id: grid-judge-histories-read; after: grid-judge-units-read; files: lab/judge_inputs.py, manifest/grid.toml, tests/unit/test_lab_judge_inputs.py; check: tests/unit/test_lab_judge_inputs.py::test_a_young_a_holed_and_an_adjusted_line_are_each_said_by_name_and_the_rest_are_fit}
- [x] **PLUMB 4-i, costs: the account's mean daily gain is read from the one daily book with every cost doubled**
      {id: grid-judge-costs-read; after: grid-judge-book-hard-days, grid-judge-histories-read; files: lab/judge_costs.py, manifest/grid.toml, tests/unit/test_lab_judge_costs.py; check: tests/unit/test_lab_judge_costs.py::test_the_gain_read_with_every_cost_doubled_equals_the_separate_calculation_to_the_penny}
- [x] **The twenty strategies' pretend accounts are kept every trading day and told to him once, after New York closes**
      {id: grid-twenty-shadow-daily; after: grid-twenty-shadow-books; files: lab/shadow.py, manifest/grid.toml, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_the_twenty_accounts_go_on_each_day_from_one_first_day_and_are_told_to_him_once}
- [x] **The twenty strategies' daily board is printed for the runner to send, and its command opens no phone line and needs no key**
      {id: grid-twenty-shadow-printed; after: grid-twenty-shadow-daily; files: lab/shadow.py, manifest/grid.toml, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_the_days_board_is_printed_once_marked_to_send_and_the_command_needs_no_key}
- [x] **PLUMB 5a-i, luck: how far the mean day stands above cash, over its honest error, is read from the one daily book**
      {id: grid-judge-luck-read; after: grid-judge-costs-read; files: lab/judge_luck.py, manifest/grid.toml, tests/unit/test_lab_judge_luck.py; check: tests/unit/test_lab_judge_luck.py::test_the_mean_day_over_its_widened_error_equals_the_separate_calculation_and_is_never_narrowed}
- [x] **PLUMB 6-i, years: each whole calendar year's gain and its error are read from the one daily book**
      {id: grid-judge-years-read; after: grid-judge-luck-read; files: lab/judge_years.py, manifest/grid.toml, tests/unit/test_lab_judge_years.py; check: tests/unit/test_lab_judge_years.py::test_each_whole_years_gain_equals_the_separate_calculation_and_a_part_year_is_never_whole}
- [x] **PLUMB 7-i, walk-forward: a strategy's settings are chosen on the years before each window alone and the unseen windows become one daily book**
      {id: grid-judge-walk-read; after: grid-judge-years-read; files: lab/judge_walk.py, manifest/grid.toml, tests/unit/test_lab_judge_walk.py; check: tests/unit/test_lab_judge_walk.py::test_each_window_is_chosen_on_the_days_before_it_alone_and_the_unseen_windows_join_into_one_book}
- [x] **PLUMB 8-i, market: what is left of a strategy's daily book after the market's share, and after holding its own lines equally, is read with its error**
      {id: grid-judge-market-read; after: grid-judge-walk-read; files: lab/judge_market.py, manifest/grid.toml, tests/unit/test_lab_judge_market.py; check: tests/unit/test_lab_judge_market.py::test_a_line_counts_on_its_judged_days_alone_and_what_is_left_after_the_market_equals_the_separate_calculation}
- [x] **PLUMB 9a-i, crashes: what each named crash and a planted night's gap cost is read against the whole capital given**
      {id: grid-judge-crash-read; after: grid-judge-market-read; files: lab/judge_crash.py, manifest/grid.toml, tests/unit/test_lab_judge_crash.py; check: tests/unit/test_lab_judge_crash.py::test_each_crash_is_read_against_the_whole_capital_and_one_never_traded_through_is_untested}
- [x] **PLUMB 5b-i, tries: every rule ever tried is counted once, and the luck mark for that count is worked out**
      {id: grid-judge-tries-count; after: grid-judge-crash-read; files: lab/judge_tries.py, manifest/grid.toml, tests/unit/test_lab_judge_tries.py; check: tests/unit/test_lab_judge_tries.py::test_a_rule_with_its_settings_is_one_try_whatever_its_lines_folds_and_windows_and_the_mark_rises_with_the_count}
- [x] **PLUMB 9b-i, size: histories drawn again from the daily book name the largest size that keeps the worst fall inside a limit**
      {id: grid-judge-size-read; after: grid-judge-tries-count; files: lab/judge_survival.py, manifest/grid.toml, tests/unit/test_lab_judge_survival.py; check: tests/unit/test_lab_judge_survival.py::test_tripled_swings_give_a_third_of_the_size_and_the_gain_is_halved_before_any_history_is_drawn}
- [x] **PLUMB 10a-i: each piece of a pass is kept under exactly what made it, so a stopped pass finds what is done and an edit redoes only what it touched**
      {id: grid-judge-kept-store; after: grid-judge-size-read; files: lab/judge_kept.py, manifest/grid.toml, tests/unit/test_lab_judge_kept.py; check: tests/unit/test_lab_judge_kept.py::test_a_piece_is_given_back_only_under_everything_that_made_it_and_one_cut_short_is_made_again}
- [x] **PLUMB 11b-i: the other four strategies are written down as plain holdings before any score of them exists**
      {id: grid-judge-other-four-written; after: grid-judge-parity-read; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_each_of_the_other_four_holds_what_its_published_rule_says_and_never_reads_a_later_day}
- [x] **PLUMB 7-0, the markets of walk-forward: a planted market can be given ten settings to choose from**
      {id: grid-judge-worlds-settings; after: grid-judge-walk-read, rungs-judge-years; files: lab/worlds.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_a_market_of_ten_settings_holds_its_edge_where_it_was_planted_and_older_markets_do_not_move}
- [x] **PLUMB 8-0, the markets of the market rung: a planted strategy can be given a share of the market's ride**
      {id: grid-judge-worlds-market; after: grid-judge-market-read, grid-judge-worlds-settings; files: lab/worlds.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_a_planted_strategys_link_to_the_market_is_read_back_and_an_early_rise_stands_before_it_joins}
- [x] **PLUMB 9a-0, the markets of the crash rung: a planted crash costs the strategy what it is asked to**
      {id: grid-judge-worlds-crash; after: grid-judge-crash-read, grid-judge-worlds-market; files: lab/worlds.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_a_planted_crash_costs_what_it_was_asked_to_and_a_late_strategy_holds_nothing_in_it}

- [x] **The trawl's board step pools each line into every setting's book and lets the line's results go, keeping only where its journal is**
      {id: grid-trawl-board-pools-line-by-line; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The trawl's board is written from the winners' lines read back from their journals, the same file as before**
      {id: grid-trawl-board-rereads-winners; after: grid-trawl-board-pools-line-by-line; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **Twenty strategies each keep a pretend account of their own on his tickers, shown on one board each day**
      {id: grid-twenty-shadow-books; after: rungs-judge-power-curve-deleted; files: lab/shadow.py, manifest/grid.toml, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_twenty_strategies_each_keep_their_own_account_and_no_order_leaves_the_machine}
- [x] **The grid's pooled row is judged by the ladder's five checks, never by a stricter bar of its own** (LAD-03)
      {id: grid-pooled-row-by-the-five-checks; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The catalogue may be a folder of files, one a set, so two lanes adding strategies never edit the same one**
      {id: grid-catalogue-reads-a-folder; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_the_catalogue_is_read_from_every_file_of_its_folder_and_a_row_named_twice_is_refused}
- [x] **The transfer study fits on his held lines, so its pass can finish**
      {id: grid-transfer-fits-on-held-lines; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_settings_are_tried_on_the_fit_lines_only_and_each_fit_is_scored_on_every_other_line}
- [x] **The ladder hashes its code once per change, never once per run**
      {id: grid-code-version-once; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_the_code_version_reads_an_unchanged_file_once}
- [x] **The grid chain went on 24 December; each setting it tried, a step either side of the published one, is still ranged so**
      {id: grid-chain-real-door; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_ranges_are_the_published_value_and_a_step_either_side}
- [x] **The ladder's cell feeds a ratio row its ratio bars**
      {id: grid-ratio-rows; files: lab/cell.py, tests/unit/test_lab_cell.py; after: rungs-ratio-declared, rungs-epon-first; check: tests/unit/test_lab_cell.py::test_a_ratio_row_decides_on_its_ratio_and_trades_the_line}
- [x] **The transfer rung judges behind a rule's reproductions**
      {id: grid-transfer-reproductions; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_reproduced_rule_is_judged_behind_its_reproductions_on_transfer}

**Lane objective:** auto-tune, so a pass can never take the PC down; then the cell's key, the
first pass and the rest. (A cell names its line and venue, R-DATA-1: done in #73.) Order:
grid-tune and grid-key side by side; then grid-pass, grid-week, grid-declared, grid-weekend.

- [x] The unit of work, keyed by code and data version (`lab/cell.py`)
- [x] A batch service that survives a bad cell and a restart (`lab/batch.py`)
- [x] Results kept, keyed by code and data version; only what changed is re-run (`lab/batch.py`)
- [x] The fast grid engine, its parity with the desk's engine proven on the golden data
- [x] The unit of work on the grid, the desk's engine deciding what the grid refuses
- [x] A cell names its ticker's venue: a `Line` of the research list, its bars read from
      its venue's folder (R-DATA-1). Remains: a cell can still be made from a symbol alone,
      only for the rungs lane's files (R-GRID-2) {id: grid-venue; files: lab/cell.py, lab/batch.py,
      tests/unit/test_lab_cell.py, tests/unit/test_lab_batch.py}
- [x] Auto-tune, so a pass can never take the PC down: a hard memory ceiling held by
      {id: grid-tune; files: lab/tune.py, tests/unit/test_lab_tune.py, manifest.toml}
- [x] The cell's key carries the cost model's version and the rung's code, so a change to
      either re-runs what it touches (BT-04). Remains: nothing stamps a verdict with the new key yet (R-GRID-3) {id: grid-key; files: lab/cell.py,
      tests/unit/test_lab_cell.py; after: grid-venue}
- [x] The grid's first pass over the research universe: every strategy at every setting on
      every ticker, each cell kept by code and data version. Remains: a command the runner can start, a lock, a journal per worker (grid-week) {id: grid-pass; files:
      lab/sweep.py, lab/batch.py, lab/tune.py, tests/unit/test_lab_sweep.py,
      tests/unit/test_lab_batch.py, tests/unit/test_lab_tune.py, manifest.toml; after:
      grid-venue, grid-tune, grid-key}
- [x] **The pass runs his 22 held lines, each cell a trial first**
      {id: grid-held-pass; files: lab/sweep.py, tests/unit/test_lab_sweep.py; after: rungs-lab-room; check: tests/unit/test_lab_sweep.py::test_a_pass_runs_each_held_line_by_every_daily_rule_entered_as_a_trial_first}
- [x] The week's clone runs current main's code, not pre-#1210: a pass runs the code at its own home
      {id: grid-week-clone; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_the_week_clone_runs_mains_code}
- [x] Each strategy judged on its own declared universe; the everything-on-everything grid
      kept as a transfer study, never a verdict; sweeps on the declared universe (LAD-01,
      LAD-13) {id: grid-declared; files: lab/sweep.py, tests/unit/test_lab_sweep.py}
- [x] A full sweep within a weekend, its time measured (LAD-10). Remains: nothing; a cold transfer study took 17 min, the declared pass about 8 min, against 48 h {id: grid-weekend; files: *}

- [x] THE STORE'S CSV HALF UNUSED BY THE GRID (done #2007): the `.faults` filter in `lab/sweep.py` deleted; the batch
      {id: grid-door-writer; files: lab/sweep.py, lab/transfer.py, tests/unit/test_lab_sweep.py,
      tests/unit/test_lab_batch.py, tests/unit/test_lab_transfer.py}
- [x] **ONE DOOR FOR PRICES, the transfer study's pound**
      {id: grid-door-pound; files: lab/transfer.py, tests/unit/test_lab_transfer*.py; after: rungs-door-pound}


- [x] TRAWL, a cell names its timeframe (#2961; remains: reading intraday bars through `history_bars.reader` into `run` belongs to grid-trawl-pass): `Cell` carries its span, read through the one door, and its key
      differs per span, so a 1h result is never mistaken for a daily one (LAD-13, BT-04). Gate: two cells
      {id: grid-trawl-cell-span; files: lab/cell.py, tests/unit/test_lab_cell.py; after: rungs-trawl-bars-span; waits: 2026-12-03; check: tests/unit/test_lab_cell.py::test_a_cells_key_names_its_span}
- [x] TRAWL, presets (#2921): `lab/presets.py` gives a row's settings for quick, standard, thorough and exhaustive,
      over budget is refused by name, never cut silently (LAD-13). Gate: standard gives 10 values per
      {id: grid-trawl-presets; files: lab/presets.py, tests/unit/test_lab_presets.py; after: rungs-trawl-range-form; waits: 2026-12-03; check: tests/unit/test_lab_presets.py::test_a_preset_spreads_its_values_evenly_ends_included}
- [x] TRAWL, combinations (#2946): `presets.combos` makes INDICATOR_COMBO's sets of 3 to 5 filters from the spec
      book's filter blocks, seeded, under the same 100,000 budget, each set a trial (LAD-13). Gate: the
      {id: grid-trawl-combos; files: lab/presets.py, tests/unit/test_lab_presets.py; after: grid-trawl-presets, rungs-trawl-combo-spec; waits: 2026-12-03; check: tests/unit/test_lab_presets.py::test_combos_are_three_to_five_filters_under_the_budget}
- [x] TRAWL, the pass: `python -m lab.trawl <preset>` runs every row of the spec book at its preset's (#2981; remains: stop overlays have no run of their own, non-daily spans wait on the cell reading Timed bars)
      (LAD-12, BT-08, BT-04). Gate: a two-row, two-line fixture pass enters every setting as a trial before
      {id: grid-trawl-pass; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-cell-span, grid-trawl-presets; waits: 2026-12-03}
- [x] TRAWL, progress and ETA: (#3001; remains: runner ops restart the grid week job, outside the claim) each pass logs cells done, cells per second, and the hours left for each
      only if exhaustive needs more than a weekend on the CPU (LAD-10). Gate: a fixture pass
      {id: grid-trawl-eta; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-pass; waits: 2026-12-03}
- [x] TRAWL, the board, ticker by ticker: (#2994; remains: callers feeding a pass's journals into surfaces, folds and the engine re-run) `lab/trawl_board.py` reads a pass's cells. Each is judged after
      engine and must match. The board writes `trawl-winners.json` for the ladder (BT-10, LAD-04, LAD-08,
      BT-08, B2). Gate: a planted lone peak is refused, its plateau's centre wins
      {id: grid-trawl-board; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py; after: grid-trawl-pass; waits: 2026-12-03}
- [x] TRAWL, the board, generic: (#3013; remains: a caller must pass a walk, the engine re-run on the pooled surface and the whole family count) one setting per rule and span judged on all its lines pooled, one Sharpe
      for the rule over its universe (LAD-03), beside the ticker-specific winners, each kind labelled
      (STR-20). Gate: a setting that wins on one line only is ticker-specific, never generic
      {id: grid-trawl-generic; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py; after: grid-trawl-board; waits: 2026-12-03}
- [x] TRAWL, auto-tune to 95%: the workers' memory ceiling is 95% of the PC's memory, and every core works at
      {id: grid-trawl-tune95; files: lab/tune.py, tests/unit/test_lab_tune.py; waits: 2026-12-03; check: tests/unit/test_lab_tune.py::test_the_ceiling_is_95_percent_and_load_never_stops_the_pass}
- [x] His 22 held lines on the grid (O157, O158 b): the grid's specs take each of his 22 held lines by every daily
      {id: grid-his-22; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_declared_cells_include_each_held_line_by_each_daily_rule}

- [x] **The rule files are read once per process**
      {id: grid-rulebook-once; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_thousand_rule_lookups_glob_the_eponymous_folder_once}
- [x] **The transfer study names its day, code and run**
      {id: grid-transfer-dated; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_the_study_names_its_day_code_and_run_so_a_stale_one_is_seen}
- [x] **A finished trawl pass reads back as each row's surface on each line** (LAD-04)
      {id: grid-trawl-surfaces; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The trawl pass writes the board the ladder reads**
      {id: grid-trawl-writes-board; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-surfaces}

- [x] **The grid chain went on 24 December; a ticker in both the research list and the trading lines is still the desk's own line**
      {id: grid-chain-research-lines; files: lab/universe.py, tests/unit/test_lab_universe.py; check: tests/unit/test_lab_universe.py::test_a_ticker_that_is_also_a_trading_line_is_the_masters_own_line}
- [x] A catalogue rule asked for twice is the same class, made once per text of the book, so each cell's `rulebook.rule`
      stops building about 23 new classes (speed-up, R-RUNGS-64): lab/rulebook.py:103 calls `_made(s)` (:90) for every
      catalogue-only row on every `rules()` call and `rule()` (:106) calls `rules()`; `rule('connors_double_7') is
      {id: grid-rulebook-one-class; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_catalogue_rule_asked_twice_is_one_class_read_once}
- [x] The trawl's board reads each line's journal once for all its rows, not once per row (speed-up, pattern 26):
      {id: grid-board-journal-once; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py}
- [x] A transfer score that could not be judged keeps its reason in words in the study, never a bare NONE (pattern 10):
      {id: grid-transfer-says-why; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_score_that_could_not_be_judged_keeps_its_reason_in_words}
- [x] The pass sizes its spare threads by the desk's one UK clock, not its own sum for summer time (canon B3, pattern 8):
      {id: grid-tune-one-uk-clock; files: lab/tune.py, tests/unit/test_lab_tune.py; check: tests/unit/test_lab_tune.py::test_the_threads_left_free_read_the_desks_one_uk_clock}

- [x] The batch's resume holds only records the loaded code can reuse (speed-up and memory; STATUS GRID found, not fixed,
      {id: grid-resume-loaded-only; files: lab/batch.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_the_resume_holds_only_records_the_loaded_code_can_reuse}
- [x] **A same-day holding is one trade a day in the cell**
      {id: grid-same-day-nights; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_a_same_day_rule_in_three_days_running_is_three_trades}
- [x] **One daily door to the rule book**
      {id: grid-one-daily-door; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_five_minute_row_never_reaches_a_daily_job}
- [x] **A cell's key takes in the rates it was priced with**
      {id: grid-key-holds-rates; after: grid-same-day-nights; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_a_cells_key_changes_with_the_rates_it_was_priced_with}
- [x] **The trawl's board holds each rule's generic setting** (LAD-03 STR-20)
      {id: grid-board-writes-generic; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A kept journal row is read back by the batch alone**
      {id: grid-batch-record-door; files: lab/batch.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_a_journal_row_reads_back_as_the_record_its_cell_ran}
- [x] **The transfer study fits each catalogue row's settings**
      {id: grid-transfer-catalogue-grids; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_catalogue_row_is_a_family_of_its_chain_settings}
- [x] **A cell of an intraday span never runs on daily bars** (BT-04)
      {id: grid-cell-refuses-wrong-span; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_an_hourly_cell_given_daily_bars_is_refused_by_name}
- [x] **The fast grid is driven at its edges**
      {id: grid-parity-edge-series; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_on_flat_runs_and_huge_prices_the_grid_holds_what_the_desk_holds_or_refuses}
- [x] **The board reads a pass one way**
      {id: grid-board-reads-batch-door; after: grid-batch-record-door; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **A pass that dies still leaves its line**
      {id: grid-tune-logs-failed-pass; files: lab/tune.py, tests/unit/test_lab_tune.py; check: tests/unit/test_lab_tune.py::test_a_pass_that_raises_still_logs_its_line_and_its_error}
- [x] **The grid chain went on 24 December; a second plan sharing a set's register still counts the first's trials**
      {id: grid-chain-counts-its-variants; files: lab/ladder.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_two_plans_sharing_a_register_count_each_others_trials_and_one_naming_none_is_unchanged}
- [x] **The trawl takes only the rows the one daily door hands it**
      {id: grid-trawl-daily-door; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A journal names a cell's timeframe, so an hourly result is never a daily one** (BT-04 LAD-13)
      {id: grid-journal-names-span; files: lab/batch.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_a_daily_and_an_hourly_cell_of_one_rule_are_two_journal_rows}
- [x] **A variant asked by name is one class, its book read once**
      {id: grid-rulebook-variant-once; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_a_thousand_asks_for_a_variant_read_the_book_once_and_give_one_class}
- [x] **The trawl plans its pass once**
      {id: grid-trawl-plans-once; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A worker loads the cell in a fraction of a second**
      {id: grid-rungs-one-walk; after: grid-cell-refuses-wrong-span; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_the_rungs_list_each_folder_once_and_read_each_file_once}
- [x] **The grid chain went on 24 December; a row the daily door does not name is still no daily row**
      {id: grid-chain-daily-door; after: grid-chain-counts-its-variants; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_row_the_daily_door_does_not_name_is_no_daily_row}
- [x] **A board refused for a pair written twice names that pair**
      {id: grid-board-names-twice; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The rulebook builds a row's rule by the row's own maker**
      {id: grid-rulebook-made-by-spec; after: rungs-spec-declares-span; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_the_daily_door_leaves_out_a_row_on_five_minute_bars}
- [x] **The transfer study scores each setting on each line once**
      {id: grid-transfer-scores-once; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_the_study_asks_each_setting_on_each_line_once}
- [x] **A line whose worker died never stops the trawl's board**
      {id: grid-board-past-died-line; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A worker holds one line's prices at a time, never every line it has met**
      {id: grid-cell-memo-one-line; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_the_data_memo_holds_only_the_last_lines_bars}
- [x] **The board for the whole store is written in seconds**
      {id: grid-board-counts-once; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The trawl's board proves each rule once, not once per line**
      {id: grid-board-proves-once; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **The transfer study reads each line's bars and journal once**
      {id: grid-transfer-line-once; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_the_study_asks_each_line_once_for_all_its_settings}
- [x] **The trawl never runs a ratio row on share prices**
      {id: grid-trawl-own-prices-only; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A transfer row names how many settings its fit was picked from**
      {id: grid-transfer-names-its-trials; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_fitted_row_names_how_many_settings_it_was_picked_from}
- [x] **The board chooses each line's plateau once**
      {id: grid-board-chooses-once; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **A line's prices are made once for the desk's five rules, never once per rule**
      {id: grid-cell-prices-once; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_a_lines_prices_are_made_once_for_all_five_rules}
- [x] **A pass killed outright is named by the next pass, never left silent**
      {id: grid-tune-names-killed-pass; files: lab/tune.py, tests/unit/test_lab_tune.py; check: tests/unit/test_lab_tune.py::test_a_pass_killed_outright_is_named_by_the_next_pass}
- [x] **A ratio rule handed only share prices is refused, never run on them**
      {id: grid-cell-ratio-needs-its-feed; files: lab/cell.py, tests/unit/test_lab_cell.py; after: rungs-published-ratio-feed; check: tests/unit/test_lab_cell.py::test_a_ratio_row_given_no_ratio_is_refused_by_name}
- [x] **The transfer study never fits a ratio rule on share prices**
      {id: grid-transfer-own-prices-only; after: grid-trawl-own-prices-only; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_the_study_holds_no_ratio_or_breadth_row}
- [x] **A pass's log names each line whose worker died**
      {id: grid-tune-names-died; files: lab/tune.py, tests/unit/test_lab_tune.py; check: tests/unit/test_lab_tune.py::test_a_pass_log_names_each_item_whose_worker_died}
- [x] **The rule book is read again only when its file changes, never on every ask**
      {id: grid-rulebook-book-stat-once; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; after: rungs-fast-peak-bounded; check: tests/unit/test_lab_rulebook.py::test_a_thousand_rule_asks_read_the_books_bytes_once_and_an_edit_again}
- [x] **The grid chain went on 24 December; a ladder's kept results are still left whole by a stop mid-rewrite**
      {id: grid-chain-done-mark-last; files: lab/ladder_kept.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_superseded_lines_compact_to_one_per_cell_and_a_stop_mid_rewrite_leaves_the_file_whole}
- [x] **The board never judges a cell kept under other code**
      {id: grid-board-current-code-only; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **A changed pinned dependency changes every cell's code version** (BT-04)
      {id: grid-code-version-pins; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_a_changed_pinned_dependency_changes_the_code_version}
- [x] **Two passes never share the PC at once**
      {id: grid-tune-one-pass-at-once; files: lab/tune.py, tests/unit/test_lab_tune.py; check: tests/unit/test_lab_tune.py::test_a_pass_started_beside_a_live_one_is_refused_by_name}
- [x] **One rule's fault on a line leaves the line's other rules scored in the transfer study**
      {id: grid-transfer-one-rule-fault; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_one_rules_fault_on_a_line_leaves_its_other_rules_scored}
- [x] **The batch's refusal of changed code names both code versions and the journal**
      {id: grid-batch-refusal-names-code; files: lab/batch.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_changed_code_is_refused_naming_both_versions_and_the_journal}
- [x] **A kept result is never reused under another Python** (BT-04)
      {id: grid-code-python-version; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_another_python_changes_the_code_version}
- [x] **The grid chain went on 24 December; the transfer study still names the code and day that made it**
      {id: grid-chain-names-code; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_the_study_names_its_day_code_and_run_so_a_stale_one_is_seen}
- [x] **The trawl's board names the code that made it**
      {id: grid-board-names-code; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The generic row of a rule the first rung cannot judge says so**
      {id: grid-generic-names-unproven; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A garbled line in a pass's journal is refused naming the journal and its line**
      {id: grid-batch-garbled-line-named; files: lab/batch.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_a_garbled_journal_line_is_refused_naming_the_journal_and_its_line}
- [x] **A held-lines pass refused because the folder is taken names the pass that holds it**
      {id: grid-pass-names-holder; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_a_pass_refused_for_a_held_folder_names_the_pid_that_holds_it}
- [x] **The transfer study fits only rules that have a published rule on file, and names the ones it leaves out**
      {id: grid-transfer-published-rules-only; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_row_with_no_published_rule_on_file_is_never_fitted_and_is_named_left_out}
- [x] **The transfer study fits on all 23 of his held lines, his London ones too**
      {id: grid-transfer-lines-from-history; files: lab/transfer.py, tests/unit/test_lab_transfer.py; after: grid-transfer-published-rules-only; check: tests/unit/test_lab_transfer.py::test_the_study_takes_his_held_lines_from_the_history_database_never_the_csv_folder}
- [x] **The trawl asks his held lines and its rules' declared lines only, so its first pass can finish and set TRAWL has a board to judge**
      {id: grid-trawl-held-lines; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **The transfer study names each of his held lines it could not fit on, never drops it silently**
      {id: grid-transfer-names-unheld-fit-lines; files: lab/transfer.py, tests/unit/test_lab_transfer.py; check: tests/unit/test_lab_transfer.py::test_a_held_line_the_store_lacks_is_named_in_the_study_never_dropped}
- [x] **Every setting of the full grid is run under each of three stops, on every ticker it tries, not only counted under them** (BT-08)
      {id: grid-trawl-runs-its-stops; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py, tests/unit/test_lab_trawl_board.py}
- [x] **The full grid is run on every ticker the store holds, and a setting is judged on all of them together**
      {id: grid-trawl-every-ticker; after: grid-trawl-runs-its-stops; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py, tests/unit/test_lab_trawl_board.py}
- [x] **The search a winner came from is run again on shuffled history**
      {id: grid-search-shuffled; files: lab/shuffled_search.py, manifest/grid.toml, tests/unit/test_lab_shuffled_search.py; check: tests/unit/test_lab_shuffled_search.py::test_a_search_over_noise_is_matched_often_and_a_planted_edge_hardly_ever}
- [x] **The board says beside each winner how often luck's search did as well**
      {id: grid-board-says-lucks-search; after: grid-search-shuffled; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py}
- [x] **A cell can hold a short-term rule: the two intraday rules' names are known to it on an intraday span, and only there**
      {id: grid-cell-takes-intraday-names; files: lab/intraday_names.py, lab/cell.py, manifest/grid.toml, tests/unit/test_lab_intraday_names.py; check: tests/unit/test_lab_intraday_names.py::test_a_cell_takes_an_intraday_rules_name_on_an_intraday_span_and_only_there}
- [x] **The grid chain went on 24 December; a cell that fails the first rung still runs no later one**
      {id: grid-chain-skips-failed-rules; files: lab/ladder.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_a_cell_that_fails_the_first_rung_runs_no_later_rung}
- [x] **The grid chain went on 24 December; plans sharing one register still count each other's trials**
      {id: grid-chain-own-files; after: rungs-plan-names-its-register; files: lab/ladder.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_two_plans_sharing_a_register_count_each_others_trials_and_one_naming_none_is_unchanged}
- [x] **The grid chain went on 24 December; nothing now starts a second pass beside a set's own**
      {id: grid-chain-refuses-a-live-pass; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_old_ladders_retired_sets_are_offered_by_no_door}

- [x] **A journal of finished cells is read a line at a time, so a pass over the held lines' 2.4 GB of journals never holds one whole beside its parsed rows**
      {id: grid-journal-read-by-line; files: lab/batch.py, lab/sweep.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_a_journal_is_resumed_and_counted_a_line_at_a_time_never_read_whole}
- [x] **PLUMB 9b-i, size (re-cut of the set-aside grid-judge-size-read, GRID alone owning the new module): histories drawn again from the daily book name the largest size that keeps the worst fall inside a limit**
      {id: grid-judge-size-read-recut; after: grid-judge-tries-count; files: lab/judge_survival.py, manifest/grid.toml, tests/unit/test_lab_judge_survival.py; check: tests/unit/test_lab_judge_survival.py::test_tripled_swings_give_a_third_of_the_size_and_the_gain_is_halved_before_any_history_is_drawn}
- [x] **PLUMB 12b-i, held together: one size cut for strategies whose days are drawn again side by side**
      {id: grid-judge-together-read; after: grid-judge-size-read-recut; files: lab/judge_together.py, manifest/grid.toml, tests/unit/test_lab_judge_together.py; check: tests/unit/test_lab_judge_together.py::test_books_that_move_together_are_cut_alike_until_their_joint_fall_fits_and_unpaired_days_are_caught}
- [x] **PLUMB 12a-i, the comparison: one strategy's daily account made again in the desk's own engine, and every day that differs named**
      {id: grid-judge-parity-read; after: grid-judge-together-read; files: lab/judge_parity.py, manifest/grid.toml, tests/unit/test_lab_judge_parity.py; check: tests/unit/test_lab_judge_parity.py::test_a_planted_strategys_account_is_the_desk_engines_own_to_the_penny_or_the_day_is_named}
- [x] **A search's best rule is believed only when it beats a named benchmark by Hansen's superior predictive ability test, never only zero**
      {id: grid-search-beats-its-benchmark; files: lab/shuffled_search.py, tests/unit/test_lab_shuffled_search.py; check: tests/unit/test_lab_shuffled_search.py::test_a_best_rule_that_only_equals_holding_is_refused_and_a_true_edge_over_it_passes}
- [x] **Strategies that pass are combined into one book weighted by how much each moves and how little they move together, and the book is judged by the same ladder**
      {id: grid-passing-strategies-one-book; files: lab/judge_together.py, tests/unit/test_lab_judge_together.py; check: tests/unit/test_lab_judge_together.py::test_two_weak_uncorrelated_edges_judge_better_as_one_book_than_either}
- [x] **The trawl's board pools each setting as running totals and its daily book, and asks the luck test from them, so the pool holds no line's trades**
      {id: grid-trawl-pool-running-totals; files: lab/trawl_board.py, tests/unit/test_lab_trawl_board.py}
- [x] **The eight strategies are one closed list, and a ninth, or a changed setting, is counted as one more trial before it is judged**
      {id: grid-judge-eight-closed-list; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_the_eight_are_one_closed_list_and_a_ninth_raises_the_count}
- [x] **A check's unit tests run in sixteen shares, balanced on the seconds main measured, so GitHub's whole check ends in about three minutes**
      {id: grid-check-sixteen-unit-shards; files: check.py, tests/unit/test_check.py, .github/workflows/check.yml; check: tests/unit/test_check.py::test_the_workflow_runs_the_unit_step_in_sixteen_shares}
- [x] **The Supertrend rule for the leveraged lines is written as two plain holdings: one that enters only above the 200-bar average and leaves by a chandelier, and the plain flip beside it**
      {id: grid-shadow-supertrend-two-holdings; files: lab/shadow_supertrend.py, manifest/grid.toml, tests/unit/test_lab_shadow_supertrend.py; check: tests/unit/test_lab_shadow_supertrend.py::test_a_rise_is_held_by_both_a_fall_by_neither_and_a_bounce_in_a_fall_by_the_plain_flip_alone}
- [x] **The eight strategies are one closed list, and a ninth is counted as one more trial before it is judged**
      {id: grid-judge-eight-closed-list-recut; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_the_eight_are_one_closed_list_and_a_ninth_raises_the_count}
- [x] **The shadow books grow from twenty strategies to fifty, the twenty first and thirty more daily rules after them, each once**
      {id: grid-shadow-fifty-books; files: lab/shadow.py, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_the_fifty_are_the_twenty_and_thirty_more_daily_rules_each_once}
- [x] **A check's unit tests run in sixteen shares, balanced on the seconds main measured, so GitHub's whole check ends in about three minutes**
      {id: grid-check-sixteen-unit-shards-recut; files: check.py, tests/unit/test_check.py, .github/workflows/check.yml; check: tests/unit/test_check.py::test_the_workflow_runs_the_unit_step_in_sixteen_shares}
- [x] **Strategies whose daily gains move together more than six tenths of the way are counted as one bet, never as two**
      {id: grid-judge-eight-one-bet; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_strategies_whose_days_move_together_over_six_tenths_count_as_one_bet}
- [x] **Each of the eight strategies names its published source, where its author ran it and where we run it, before any result is seen**
      {id: grid-judge-eight-sources-named; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_each_of_the_eight_names_its_source_where_its_author_ran_it_and_where_we_do}
- [x] **The nightly shadow board keeps all fifty pretend accounts, not the first twenty**
      {id: grid-shadow-board-runs-fifty; files: lab/shadow.py, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_the_days_board_keeps_all_fifty_accounts_and_says_fifty}
- [x] **The Supertrend rule for the leveraged lines is written as two plain holdings: one that enters only above the 200-bar average and leaves by a chandelier, and the plain flip beside it**
      {id: grid-shadow-supertrend-two-holdings-recut; files: lab/shadow_supertrend.py, manifest/grid.toml, tests/unit/test_lab_shadow_supertrend.py; check: tests/unit/test_lab_shadow_supertrend.py::test_a_rise_is_held_by_both_a_fall_by_neither_and_a_bounce_in_a_fall_by_the_plain_flip_alone}
- [x] **The trawl's board uses the same memory for twelve lines as for eighteen, so a pass over every held line ends in a written board**
      {id: grid-trawl-board-flat-past-ten-lines; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py, tests/unit/test_lab_trawl_board.py}
- [x] **The Supertrend rule for the leveraged lines is written as two plain holdings: one that enters only above the 200-bar average and leaves by a chandelier, and the plain flip beside it**
      {id: grid-shadow-supertrend-two-holdings-held; files: lab/shadow_supertrend.py, manifest/grid.toml, tests/unit/test_lab_shadow_supertrend.py; check: tests/unit/test_lab_shadow_supertrend.py::test_a_rise_is_held_by_both_a_fall_by_neither_and_a_bounce_in_a_fall_by_the_plain_flip_alone}
- [x] **Each of the two Supertrend holdings keeps its own pretend £5,000 account on a leveraged line, filled at the next bar's open with every cost taken**
      {id: grid-shadow-supertrend-accounts; files: lab/shadow_supertrend.py, tests/unit/test_lab_shadow_supertrend.py; check: tests/unit/test_lab_shadow_supertrend.py::test_each_supertrend_holding_keeps_its_own_pretend_account_filled_at_the_next_open_with_every_cost}
- [x] **The trawl's board judges each kept cell once and works out each setting's spread in the same pass, so a whole trawl's board step does half the judging it does today**
      {id: grid-trawl-board-judges-each-cell-once; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py, tests/unit/test_lab_trawl_board.py}
- [x] **The nightly shadow board lists both Supertrend books on every studied leveraged line, kept on its stored hour bars**
      {id: grid-shadow-board-lists-supertrend-books; files: lab/shadow.py, lab/shadow_supertrend.py, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_the_days_board_lists_both_supertrend_books_on_each_studied_leveraged_line_from_its_hour_bars}
- [x] **A studied line whose hour bars stop before the day is named as left out, and every other line's Supertrend books still show**
      {id: grid-shadow-supertrend-stale-line-named; after: grid-shadow-board-lists-supertrend-books; files: lab/shadow.py, lab/shadow_supertrend.py, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_a_studied_line_whose_hour_bars_stop_before_the_day_is_named_left_out_and_the_rest_are_listed}
- [x] **Two strategies that are one bet are never counted as two because one of them has a day with no figure**
      {id: grid-judge-one-bet-refuses-a-blank-day; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_a_twin_with_a_day_of_no_figure_is_refused_by_name_never_counted_as_a_second_bet}
- [x] **Each week five of the fifty shadow rules are named as the ones on one-share paper orders, and ten weeks name all fifty, each once**
      {id: grid-shadow-five-rotate-weekly-recut; files: lab/shadow.py, tests/unit/test_lab_shadow.py; check: tests/unit/test_lab_shadow.py::test_five_of_the_fifty_take_one_share_paper_orders_each_week_and_ten_weeks_take_every_one_once}
- [x] **The wide search's board step says, line by line, how long it spent judging, pooling and shuffling, so its hours can be found and cut**
      {id: grid-trawl-board-says-its-time; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **The wide search says when its planning begins and ends, so hours spent before the first cell are seen and not mistaken for a dead run**
      {id: grid-trawl-planning-says-where-it-is; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **Each night every strategy is asked for its signals, and one that fires nothing or crashes three nights running is red by name**
      {id: grid-nightly-emission-smoke; files: lab/emission.py, manifest/grid.toml, tests/unit/test_lab_emission.py; check: tests/unit/test_lab_emission.py::test_a_strategy_silent_or_crashing_three_nights_running_is_red_by_name}
- [x] **The wide search's board says how many it refused for each cause, so hundreds refused for one reason are seen at once**
      {id: grid-trawl-board-counts-its-causes; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **The nightly strategy check is run by one command on the stored daily prices, and names the silent, the crashed and the red**
      {id: grid-nightly-emission-on-stored-prices; files: lab/emission.py, tests/unit/test_lab_emission.py; check: tests/unit/test_lab_emission.py::test_the_nights_command_asks_every_daily_rule_on_stored_prices_and_names_the_red}
- [x] **A trading rule written outside the places strategies live is found and named**
      {id: grid-no-rule-outside-its-home; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_no_trading_rule_is_written_outside_the_places_strategies_live}
- [x] **The wide search's board says why the first rung cannot judge a rule, so hundreds of refusals show their cause**
      {id: grid-trawl-board-names-why-unjudged; files: lab/trawl.py, tests/unit/test_lab_trawl.py}
- [x] **A wide search's board step stopped part-way takes up at the line it reached, so hours of judging are never done twice**
      {id: grid-trawl-board-takes-up-where-stopped; files: lab/trawl.py, lab/trawl_resume.py, manifest/grid.toml, tests/unit/test_lab_trawl.py}
- [x] **The grid's weekly log says which version of the code each pass ran on, so a kept result can be traced to the code that made it**
      {id: grid-pass-log-names-its-code; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_the_weeks_log_names_the_commit_each_pass_ran_on}
- [x] **No test file is bigger than one share of GitHub's check: a file heavier than a share is split by its tests across the shares, so the slowest share stops setting the whole check's time**
      {id: grid-check-heavy-file-split-by-tests; files: check.py, tests/unit/test_check.py; check: tests/unit/test_check.py::test_a_file_heavier_than_a_share_is_split_by_its_tests_so_no_share_runs_a_quarter_over_the_mean}
- [x] **A wide search's winner is believed only when it beats simply holding its own line by Hansen's test, otherwise it is refused by name, written in the room the old variant maker frees**
      {id: grid-trawl-winner-beats-holding-recut; after: grid-sweep-pass-calls-no-variant-maker; files: lab/trawl.py, lab/trawl_board.py, tests/unit/test_lab_trawl.py}
- [x] **The grid's daily pass builds no variants for the stopped old ladder; the variant maker stays only for the ladder sets and the tests that still use it**
      {id: grid-sweep-pass-calls-no-variant-maker; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_a_grid_pass_calls_no_variant_maker_and_still_writes_its_count}
- [x] **Each strategy its author ran at month-end, given its days, changes what it holds only at a month's turn**
      {id: grid-month-end-held-monthly-given-days; files: lab/judge_strategies.py, lab/judge_sources.py, tests/unit/test_lab_judge_strategies.py; check: tests/unit/test_lab_judge_strategies.py::test_given_its_days_each_month_end_strategy_changes_what_it_holds_only_on_a_months_first_session}
- [x] **The local check skips a unit test file that last passed when nothing it reads has changed, so every rung build's own check takes minutes less; a failed file always runs again and GitHub still runs every test**
      {id: grid-check-reuses-an-unchanged-pass; files: check.py, tests/unit/test_check.py; check: tests/unit/test_check.py::test_a_passed_unit_file_whose_reads_are_unchanged_is_not_run_again_and_a_failed_one_is}
- [x] **When the ship command's only red is a test over the unit time limit on a loaded PC, it times each such test again alone and ships if each is under the limit, the two times written in the pull request**
      {id: grid-ship-retimes-ceiling-cases-alone; files: check.py, tests/unit/test_check.py; check: tests/unit/test_check.py::test_a_ship_red_only_on_the_ceiling_retimes_each_case_alone_and_says_both_times}
- [x] **Every strategy in the book that crashes or never buys on planted prices is named, with its error or "never bought", so a dead strategy is seen before it is judged or traded** (STR-08)
      {id: grid-every-rule-fires-or-is-named; files: lab/rulebook.py, tests/unit/test_lab_rulebook.py; check: tests/unit/test_lab_rulebook.py::test_each_rule_that_crashes_or_never_buys_on_planted_bars_is_named_and_no_other}
- [x] **Each winner of the wide search has its own trades made again from its line's stored prices, exactly as its search cell made them, so its daily account can be built and judged on the new ladder**
      {id: grid-trawl-winner-own-trades; files: lab/trawl_trades.py, manifest/grid.toml, tests/unit/test_lab_trawl_trades.py}
- [x] **Each winner of the wide search gets a daily account made from its own trades on its line's stored prices, so the new ladder can judge a real winner and not only a planted one**
      {id: grid-trawl-winner-book-from-its-trades; files: lab/trawl_books.py, manifest/grid.toml, tests/unit/test_lab_trawl_books.py}
- [x] **Each winner of the wide search has its own trades read back from that search's kept results, so its daily account can be made from what it really did**
      {id: grid-trawl-winner-trades-read-back; outcome: ag; goal: AG; files: lab/trawl_trades.py, manifest/grid.toml, tests/unit/test_lab_trawl_trades.py; evidence: his-2026-12-19}
- [x] **Each winner of the wide search is given its answer by the new ladder, made from the trades its search really kept and its line's stored prices, and a winner that cannot be read is named while the others are still judged**
      {id: grid-trawl-winners-judged-from-their-kept-trades; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/trawl_judged.py, manifest/grid.toml, tests/unit/test_lab_trawl_judged.py}
- [x] **The fast grid engine lays his fixed 3% stop over each strategy and leaves exactly where the lab's own stop leaves**
      {id: grid-stops-fixed-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_his_fixed_three_per_cent_stop_on_the_grid_leaves_where_the_stop_block_leaves}
- [ ] **Nothing on main still names the old ladder's variant maker, already deleted, so the set-aside delete box can close** Replaces grid-delete-old-ladder-variant-maker. Its premise is gone: the maker and its tests were deleted with the library backtest on 24 Dec, so the set-aside box can never be built as written, and one leftover still names the deleted test file.
  Must be true: the old ladder's variant maker and its test file stand nowhere, and no module, test or module list names either. The daily pass's test still checks that the pass ends on its count. Nothing the desk or the new ladder runs changes.
  Seen failing: 25 Dec 2026, the maker is gone but the unit timing table still names its deleted test file.
  Done when: the test finds no variant maker file and no test file for it, and no module, test or module list that still names it.
  Deletes: no test.
      {id: grid-old-variant-maker-named-nowhere; outcome: ag; goal: enabler; evidence: his-2026-12-23; files: tests/unit/test_check.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_the_old_ladders_variant_maker_is_gone_and_nothing_names_it}
- [x] **The fast grid engine lays his 5-bar support trail over each strategy and leaves exactly where the lab's own trail leaves**
      {id: grid-stops-support-trail-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-stops-fixed-on-whole-arrays; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_his_five_bar_support_trail_on_the_grid_leaves_where_the_trail_block_leaves}
- [ ] **The fast grid engine lays his ATR ratchet over each strategy and leaves exactly where the lab's own ratchet leaves**
  His third stop for the full-grid search (23 Dec). He said all three stops are always laid over every strategy. The fast engine gets the fixed stop and the support trail from the two boxes before this one. Without the ratchet, a third of his search still cannot be run on it.
  Must be true: given one of the five strategies and his ATR ratchet, the fast engine says after every bar whether the strategy is in the market. The engine takes the stop the same way as the fixed stop and the trail. The level starts at the buying close less 2 times the 14-bar average true range known at the buy. It steps up by 1 such range each time the close gains another 1 of it, is never lowered, and fires on a close at or under it. After a stop, the strategy comes back in only when it would enter again. His 14, 2 and 1 are read from the one place his stops are kept, never typed again. Bar for bar, the answer matches a step-by-step walk of the lab's own ratchet. The answer for the early bars is the same whether or not later bars are given. Where the engine cannot be exact, it refuses as it does now.
  Seen failing: 25 Dec 2026, the fast engine has no way to lay a stop over a strategy, so it cannot be given his ratchet. Measured on main: 0 of the five strategies can be given his ATR ratchet on the fast engine at 58d978ead. On the same three walks the lab's own ratchet takes a strategy out 1,812 times where the strategy alone would have stayed in.
  Done when: on three 1,200-day planted price walks, whole and cut at 300 and 777 bars, all five strategies with his ratchet hold exactly what the step-by-step walk of the lab's ratchet holds. The ratchet fires at least once, and the engine answers at least 12 of the 45 cases.
      {id: grid-stops-atr-ratchet-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-stops-support-trail-on-whole-arrays; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_his_atr_ratchet_on_the_grid_leaves_where_the_ratchet_block_leaves}
- [ ] **The fast grid engine hands each strategy's trades, the bar it bought after and the bar it sold after, exactly as the desk's own decisions make them, so the ladder can price the grid's answers**
  His full-grid search (23 Dec) needs every cell priced by the ladder's one pricing. The fast engine only says whether a strategy is in after each bar, so none of its answers reaches the rung.
  Must be true: from a strategy's position after every bar, the engine gives its trades in order, each the bar its buy was decided on and the bar its sale was decided on, or none for one still held at the end. They are the same trades the desk's own decisions make on the same prices. Where the engine refuses a strategy it hands no trades.
  Seen failing: 25 Dec 2026, the engine has no way to hand trades. Measured on main: 0 of the five strategies' trades can be read from the fast engine at ae40875a4.
  Done when: on three planted 1,200-day walks, every strategy's trades from the engine equal the trades of the desk's own buy and sell decisions, and the strategies trade at least once on each walk.
      {id: grid-hands-its-trades-to-the-rung; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_hands_each_strategys_trades_as_the_desks_decisions_make_them}
- [ ] **The fast grid engine answers the breakout and the trend cross at every setting of their sweeps, holding what the desk holds at each**
  His full-grid search (23 Dec) is coarse first, then fine around plateaus, and the plateau rule asks each winner's neighbours. The desk already lists each rule's neighbouring settings, but the fast engine answers each rule at its published setting only, so no neighbour can be searched on it.
  Must be true: asked for the breakout or the trend cross at any one other setting the desk lists for it, by the name the desk gives that setting, the fast engine says after every bar whether the rule is in the market, the same as the desk's own decisions at that setting. Its lengths come from the desk's one list of settings, never typed again. Where it cannot be exact it refuses, as it does now; a setting the desk does not list is refused by name.
  Seen failing: 25 Dec 2026, the engine refuses every setting but the published one with an unknown-name error. Measured on main: 0 of the 8 other settings of the breakout and trend sweeps can be answered by the fast engine at d2532ea19.
  Done when: on three planted 1,200-day walks, whole and cut at 300 and 777 bars, all 8 settings hold exactly what the desk's decisions hold, none is refused, and each setting trades on every walk.
      {id: grid-breakout-and-trend-at-every-swept-setting; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_breakout_and_trend_sweeps}
- [ ] **The fast grid engine answers the Bollinger pullback and Supertrend at every setting of their sweeps, holding what the desk holds at each**
  The second step of the same search: the band rules, whose widths are part-pound multiples, so their exactness is the hard part.
  Must be true: asked for the Bollinger pullback or Supertrend at any one other setting the desk lists for it, by the name the desk gives that setting, the fast engine says after every bar whether the rule is in the market, the same as the desk's own decisions at that setting. Its lengths, widths and multiples come from the desk's one list of settings, never typed again. Where it cannot be exact it refuses, as it does now.
  Seen failing: 25 Dec 2026, the engine refuses every setting but the published one with an unknown-name error. Measured on main: 0 of the 8 other settings of the Bollinger and Supertrend sweeps can be answered by the fast engine at d2532ea19.
  Done when: on three planted 1,200-day walks, whole and cut at 300 and 777 bars, all 8 settings hold exactly what the desk's decisions hold, none is refused, and each setting trades on every walk.
      {id: grid-bands-at-every-swept-setting; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-breakout-and-trend-at-every-swept-setting; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_bollinger_and_supertrend_sweeps}
- [ ] **The fast grid engine answers the RSI pullback at every setting of its sweep, holding what the desk holds at each**
  The last of the five rules for the same search: its sweep has four settings to vary, the most of any rule, so without it a third of the desk's listed neighbours cannot be searched fast.
  Must be true: asked for the RSI pullback at any one other setting the desk lists for it (its RSI length, trend length, exit length or entry level), by the name the desk gives that setting, the fast engine says after every bar whether it is in the market, the same as the desk's own decisions at that setting. Every setting comes from the desk's one list, never typed again. Where it cannot be exact it refuses, as it does now.
  Seen failing: 25 Dec 2026, the engine refuses every setting but the published one with an unknown-name error. Measured on main: 0 of the 8 other settings of the RSI pullback's sweep can be answered by the fast engine at d2532ea19.
  Done when: on three planted 1,200-day walks, whole and cut at 300 and 777 bars, all 8 settings hold exactly what the desk's decisions hold, none is refused, and each setting trades on at least one walk.
      {id: grid-rsi-pullback-at-every-swept-setting; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-bands-at-every-swept-setting; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_rsi_pullback_sweep}
- [ ] **A strategy tried on another timeframe counts as another try, and a winner picked for one ticker is charged for every ticker it was picked among**
  His full-grid search (23 Dec) runs every strategy on eight timeframes and wants two kinds of winner: one setting on any ticker, and one ticker's own (his example, a 3x fund with Supertrend on hour bars). The luck mark a winner must reach rises with the number of tries, and the count today sees neither the timeframe nor the choice of ticker, so a winner picked from many would face the mark of a few.
  Must be true: a strategy with its settings on another timeframe is another try; a record that names no timeframe is a daily one, so every count made so far stays as it was. A winner picked for one ticker is charged, beside that, for every ticker it was chosen among, each with its settings and timeframe once. A fold, a window or the same run recorded twice still never adds a try, and the mark is still 3.16 or the 5% chance shared over every try.
  Seen failing: 25 Dec 2026, a try cannot say its timeframe, so a search of eight timeframes counts as one, and no count charges a winner for the tickers it was picked among. Measured on main: 3 settings on 4 tickers and 2 timeframes count 3 tries at dc88183fe.
  Done when: the test shows the same strategy on daily and hour bars counted twice, a record with no timeframe counted as a daily one, and 3 settings on 4 tickers and 2 timeframes counted 6 for any ticker and 24 for one ticker's winner, a repeat on another fold adding nothing.
      {id: grid-tries-count-timeframes-and-picked-tickers; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/judge_tries.py, tests/unit/test_lab_judge_tries.py; check: tests/unit/test_lab_judge_tries.py::test_a_rule_on_another_timeframe_is_another_try_and_a_winner_picked_for_one_ticker_is_charged_every_ticker}

### The rungs lane's book

- [x] **A new rung of the new ladder goes in its own file, so the judge's one file stops growing with each rung**
      {id: rungs-judge-rung-files-recut; outcome: ag; evidence: his-2026-12-14, LAD-01; files: lab/judge.py, lab/judge_board.py, lab/judge_rung.py, lab/judge_rung_costs.py, lab/judge_rung_luck.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_rungs.py; check: tests/unit/test_lab_judge_rungs.py::test_a_rung_in_a_new_file_is_asked_in_its_place_with_no_older_file_changed}
- [x] **PLUMB: the years and the walk-forward rungs move to files of their own, and nothing of any rung is left in the judge**
      {id: rungs-judge-rung-files-rest; after: rungs-judge-rung-files-recut; files: lab/judge.py, lab/judge_rung_years.py, lab/judge_rung_walk.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py; check: tests/unit/test_lab_judge_rungs.py::test_the_judges_own_file_names_no_rung}
- [x] **PLUMB 1a: the old power curve is deleted, for the room the simulator needs**
      {id: rungs-judge-power-curve-deleted; files: lab/power.py, lab/ladder_sets.py, manifest/rungs.toml, tests/unit/test_lab_power.py, tests/unit/test_lab_reproduce.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_old_power_curve_is_no_set_the_ladder_offers}
- [x] **PLUMB 1b: one seed makes one market in memory, with a true edge or with none**
      {id: rungs-judge-world-maker; files: lab/worlds.py, manifest/rungs.toml, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_a_planted_edge_comes_back_as_planted_and_one_seed_is_one_market}
- [x] **PLUMB 1c: each kind of planted market comes back as planted: an edge of 1.0, 0.7 or 0.4, none, or only the market's ride**
      {id: rungs-judge-world-kinds; after: rungs-judge-world-maker; files: lab/worlds.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_every_kind_of_market_comes_back_as_planted_over_many_seeds}
- [x] **PLUMB 1h: the pretend lines swing and move together as real shares do**
      {id: rungs-judge-world-swings; waits: 2026-12-14; after: rungs-judge-world-kinds; files: lab/worlds.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_the_lines_swing_and_move_together_inside_the_range_of_real_shares}
- [x] **PLUMB 1d-i: the new ladder's command refuses every set of real prices while one planted answer is empty or wrong, and opens one rung at a time**
      {id: rungs-judge-answer-table-door; after: rungs-judge-world-kinds; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_no_set_of_real_prices_starts_while_one_planted_world_has_no_right_answer_yet}
- [x] **PLUMB 1d-ii: one board shows the planted markets right of how many, each rung seen red when broken, inside its time limits**
      {id: rungs-judge-answer-table; after: rungs-judge-answer-table-door; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_the_board_names_for_each_planted_market_the_one_rung_that_must_refuse_it}
- [x] **PLUMB 1e-i: a day in pence, a true 70% fall and a line that died are planted, one fault a market**
      {id: rungs-judge-broken-prices; after: rungs-judge-answer-table; files: manifest/rungs.toml, lab/worlds.py, lab/judge.py, tests/unit/test_lab_worlds.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_worlds.py::test_a_pence_day_a_true_fall_and_a_dead_line_each_stand_in_their_own_market}
- [x] **PLUMB 1e-ii: a line too new, missing sessions and a market's own history a session short are planted, one fault a market**
      {id: rungs-judge-broken-worlds; after: rungs-judge-broken-prices; files: manifest/rungs.toml, lab/worlds.py, lab/judge.py, tests/unit/test_lab_worlds.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_worlds.py::test_each_planted_fault_is_in_its_own_market_and_in_no_other}
- [x] **PLUMB 1f: the false edges that fooled the old ladder are planted, one a market**
      {id: rungs-judge-false-edges; waits: 2026-12-14; after: rungs-judge-broken-worlds; files: lab/worlds.py, lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_worlds.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_worlds.py::test_each_false_edge_is_in_its_own_market_and_in_no_other}
- [x] **PLUMB 1g: every night the rungs built so far are put through fresh pretend markets until morning, and every wrong answer is kept as a test**
      {id: rungs-judge-night-loop; waits: 2026-12-14; after: rungs-judge-answer-table; files: lab/judge.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_a_rung_broken_on_purpose_is_caught_by_the_night_and_its_seed_is_red_again_alone}
- [x] **PLUMB 2a: the ladder's command refuses a line that mixes two units, and judges a real crash or split**
      {id: rungs-judge-inputs-proven; after: rungs-judge-broken-worlds, grid-judge-units-read; files: lab/judge.py, lab/worlds.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_judge.py::test_the_command_refuses_a_line_of_two_units_by_name_and_judges_a_true_fall_and_a_recorded_split}
- [x] **PLUMB 2b: the command leaves out a line too new, holed or wrongly adjusted by name, and judges the rest**
      {id: rungs-judge-histories-proven; after: rungs-judge-inputs-proven, grid-judge-histories-read; files: lab/judge.py, lab/worlds.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_judge.py::test_the_command_names_a_young_a_holed_and_a_wrongly_adjusted_line_and_judges_the_rest}
- [x] **PLUMB 4, costs, the first rung: an edge thinner than twice its costs is refused over many planted worlds**
      {id: rungs-judge-costs; after: grid-judge-costs-read, rungs-judge-histories-proven; files: lab/worlds.py, lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_judge.py::test_an_edge_thinner_than_twice_its_costs_is_refused_over_many_planted_worlds}
- [x] **PLUMB 4b-i: a board shows each strategy's answer at every rung that stands, on planted prices**
      {id: rungs-judge-board-of-cells; after: rungs-judge-costs; files: lab/judge.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_each_strategy_shows_its_answer_at_every_rung_that_stands_and_no_row_is_a_pass_while_one_is_missing}
- [x] **A strategy's settings and marks are written down, dated, before it is first judged**
      {id: rungs-judge-board-settings-dated; files: lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge_board.py; after: rungs-judge-board-of-cells; check: tests/unit/test_lab_judge_board.py::test_a_strategys_file_dated_after_its_first_run_is_refused}
- [x] **The board judges each strategy on real prices read through the one price door, its row dated**
      {id: rungs-judge-board-real-prices; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; after: rungs-judge-board-settings-dated, grid-judge-trend-strategies, grid-judge-book-hard-days, rungs-judge-histories-proven; check: tests/unit/test_lab_judge_board.py::test_the_board_judges_each_strategy_on_prices_read_through_the_one_door_and_dates_its_row}
- [x] **A new rung adds its own column to the board and leaves the older answers as they were judged**
      {id: rungs-judge-board-by-rung; files: lab/judge_board.py, lab/judge.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge.py; after: rungs-judge-board-settings-dated, rungs-judge-board-real-prices; check: tests/unit/test_lab_judge_board.py::test_a_new_rung_adds_its_column_without_judging_the_older_ones_again}
- [x] **One command shows what the four trend strategies score on real prices, from settings filed before the run**
      {id: rungs-judge-board-command; after: rungs-judge-board-by-rung; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_command_prints_the_four_strategies_scores_from_settings_filed_before_the_run_and_names_a_missing_fund}
- [x] **A strategy's filed settings are the ones written down that day, so a setting changed later is refused, and its yearly growth is shown compounded**
      {id: rungs-judge-filed-settings-fixed; after: rungs-judge-board-command; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_a_setting_or_mark_changed_after_its_file_is_refused_by_name_and_growth_is_shown_compounded}
- [x] **PLUMB 5a-i, luck: the planted markets can be given their years, the size of their swings and a cash rate**
      {id: rungs-judge-luck-worlds; after: rungs-judge-false-edges, rungs-judge-world-swings; files: lab/worlds.py, tests/unit/test_lab_worlds.py; check: tests/unit/test_lab_worlds.py::test_a_market_given_years_swings_and_a_cash_rate_keeps_its_edge_and_one_given_none_is_unchanged}
- [x] **PLUMB 5a, luck: the mean day must stand too far above cash for chance**
      {id: rungs-judge-luck; after: grid-judge-luck-read, rungs-judge-costs, rungs-judge-luck-worlds; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_no_edge_hardly_ever_passes_and_a_true_one_does_at_its_fixed_rate}
- [x] **PLUMB 5a-ii, luck: the rung's answer grows with the years, and copies, bigger swings and cash's own rate never move it**
      {id: rungs-judge-luck-holds; after: rungs-judge-luck; files: lab/judge.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_longer_histories_pass_more_often_and_ten_copies_tripled_swings_and_cash_change_nothing}
- [x] **The four strategies are scored with dividends in, beside simply holding US shares**
      {id: rungs-judge-board-dividends; after: data-judge-funds-dividends-kept; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_command_scores_dividends_in_refuses_a_fund_without_them_and_prints_holding_us_shares}
- [x] **The luck rung is asked of the four strategies on their real prices**
      {id: rungs-judge-board-luck; after: rungs-judge-board-dividends, rungs-judge-luck-holds; files: lab/judge_board.py, lab/judge.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_command_asks_the_luck_rung_of_each_strategys_own_book_with_cash_taken_off}
- [x] **A rung that stands on planted markets and is not asked of the real strategies turns the board red by its name**
      {id: rungs-judge-board-names-unasked; after: rungs-board-asks-years, rungs-board-luck-mark-from-tries; files: lab/judge_board.py, tests/unit/test_lab_judge_board_unasked.py; check: tests/unit/test_lab_judge_board_unasked.py::test_a_rung_that_has_landed_and_is_not_asked_turns_the_board_red_by_its_name}
- [x] **PLUMB 5b: the luck mark rises with every rule ever tried, and a figure too good to be true is stopped**
      {id: rungs-judge-tries-and-stop; waits: 2026-12-14; after: grid-judge-tries-count, rungs-judge-luck-holds; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_the_mark_rises_with_each_rule_tried_never_a_line_or_a_fold_and_a_sharpe_of_three_is_stopped}
- [x] **PLUMB 6, years: the last five whole years must together have earned, and none have lost badly**
      {id: rungs-judge-years; waits: 2026-12-14; after: grid-judge-years-read, rungs-judge-tries-and-stop; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_an_edge_that_died_five_years_ago_is_refused_and_a_living_one_is_not}
- [x] **PLUMB 7, walk-forward: a strategy is judged on years it was not chosen on**
      {id: rungs-judge-walk-forward; after: grid-judge-walk-read, grid-judge-worlds-settings, rungs-judge-years; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_a_setting_fitted_to_the_whole_history_is_refused_on_years_it_never_saw}
- [x] **PLUMB 7-ii, walk-forward holds: a setting that changes half-way is told apart, and a later day changes nothing chosen**
      {id: rungs-judge-walk-holds; after: rungs-judge-rung-files-rest, rungs-judge-walk-forward; files: lab/judge.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_a_setting_that_changes_half_way_is_told_apart_and_a_later_day_changes_nothing_chosen}
- [x] **PLUMB 8, market: the strategy must earn more than its share of the market's ride and more than simply holding its own funds**
      {id: rungs-judge-market; after: rungs-judge-rung-files-rest, grid-judge-market-read, grid-judge-worlds-market, rungs-judge-walk-forward; files: lab/judge_rung_market.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py; check: tests/unit/test_lab_judge.py::test_a_ride_on_the_market_and_holding_its_own_funds_are_refused_and_a_true_edge_passes}
- [x] **PLUMB 8-ii, market holds: a rise before a line joins changes nothing**
      {id: rungs-judge-market-holds; after: rungs-judge-market; files: lab/judge_rung_market.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_a_rise_before_a_line_joins_changes_nothing}
- [x] **PLUMB 9a, survival: a named crash may cost at most 20% of the capital the strategy is given, at any size**
      {id: rungs-judge-crash; after: grid-judge-crash-read, grid-judge-worlds-crash, rungs-judge-market; files: lab/judge_rung_crash.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py; check: tests/unit/test_lab_judge.py::test_a_crash_past_the_limit_fails_at_every_size_and_one_never_traded_is_untested}
- [x] **PLUMB 9b, survival: it names the largest size at which the strategy keeps the account inside the 15% limit**
      {id: rungs-judge-survival; after: grid-judge-size-read, rungs-judge-crash; files: lab/judge_rung_survival.py, manifest/rungs.toml, docs/DECISIONS.md, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py; check: tests/unit/test_lab_judge.py::test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on}
- [x] **PLUMB 9b-ii, survival holds: wilder swings get a smaller size, and the gain is halved before any history is drawn**
      {id: rungs-judge-survival-holds; after: rungs-judge-survival; files: lab/judge_rung_survival.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_tripled_swings_get_a_third_of_the_size_and_a_gain_not_halved_is_caught}
- [x] **PLUMB 10a-ii: the board keeps each strategy's answer to each rung, so a second run asks nothing again**
      {id: rungs-judge-board-keeps-answers; after: grid-judge-kept-store; files: lab/judge_board.py, tests/unit/test_lab_judge_board_kept.py; check: tests/unit/test_lab_judge_board_kept.py::test_a_second_run_asks_no_rung_and_a_changed_mark_asks_that_rung_alone}
- [x] **PLUMB 10a-iii: a strategy that runs past its time is stopped and named, and the rest are answered**
      {id: rungs-judge-hung-strategy-named; after: rungs-judge-board-keeps-answers; files: lab/judge_board.py, tests/unit/test_lab_judge_board_hung.py; check: tests/unit/test_lab_judge_board_hung.py::test_a_strategy_past_its_time_is_stopped_and_named_and_the_rest_are_answered}
- [x] **PLUMB 10a: a pass stopped part-way goes on from where it stopped, and an edit to one rung judges that rung alone**
      {id: rungs-judge-stop-and-resume; after: rungs-judge-board-keeps-answers, rungs-judge-hung-strategy-named; files: lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_an_edit_to_one_rung_judges_only_that_rung_and_a_killed_pass_judges_nothing_twice}
- [x] **PLUMB 10b-0: one strategy gets one final answer from all its rungs: passed, paper trial or refused, with its reasons and its size**
      {id: rungs-judge-final-answer; after: rungs-judge-walk-holds, rungs-judge-market-holds, rungs-judge-survival-holds; files: lab/judge_final.py, manifest/rungs.toml, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_one_strategy_gets_one_answer_with_its_reasons_and_size_and_a_silent_rung_is_a_fault}
- [x] **PLUMB 10b-a: a planted market carries one strategy whose true edge is stated after the desk's costs**
      {id: rungs-judge-planted-after-costs; after: rungs-judge-final-answer; files: lab/judge_planted.py, manifest/rungs.toml, tests/unit/test_lab_judge_planted.py; check: tests/unit/test_lab_judge_planted.py::test_the_planted_yearly_sharpe_is_the_one_left_after_the_desks_costs}
- [x] **PLUMB 10b-b: the final answer asks every rung of the one strategy's own book, the costs rung too**
      {id: rungs-judge-final-asks-one-book; after: rungs-judge-planted-after-costs; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_the_costs_rung_is_asked_of_the_strategys_own_book_and_not_of_its_probe}
- [x] **PLUMB 10b-ii: a faulty run is said aloud, and the whole ladder answers inside ten minutes**
      {id: rungs-judge-whole-ladder; waits: 2026-12-14; after: rungs-judge-door-final-answers-small-markets, rungs-judge-ladder-passes-true-edges-at-frozen-rates; files: manifest/rungs.toml, lab/judge.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_the_whole_ladder_gives_every_planted_world_its_known_answer_at_the_frozen_rates}
- [x] **PLUMB 12a: a strategy that passed gives the same daily account in the desk's own engine, to the penny**
      {id: rungs-judge-same-as-the-desk; waits: 2026-12-14; after: grid-judge-parity-read; files: lab/judge.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_a_passed_strategys_daily_account_is_the_desks_own_to_the_penny}
- [x] **The ladder's board tests share one built board, so their file runs in under a minute and every card's check is minutes faster**
      {id: rungs-judge-board-tests-one-board; files: tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_board_built_once_for_the_file_answers_each_rung_as_it_did_built_per_test}
- [x] **One function says which catalogue rules the board can judge, and names each it cannot, with the code's reason** (LAD-03)
      {id: rungs-tens-membership; after: grid-catalogue-reads-a-folder; files: lab/judge_catalogue.py, tests/unit/test_lab_judge_board_catalogue.py; check: tests/unit/test_lab_judge_board_catalogue.py::test_every_catalogue_rule_is_judged_by_its_name_or_refused_by_name_with_the_reason}
- [x] **The catalogue rules of the first two sets of ten are judged by name on the board, which took the sets' place on 24 December**
      {id: rungs-tens-first-two; after: rungs-tens-membership, rungs-verdict-for-a-pooled-line; files: lab/judge_catalogue.py, tests/unit/test_lab_judge_board_catalogue.py; check: tests/unit/test_lab_judge_board_catalogue.py::test_every_catalogue_rule_is_judged_by_its_name_or_refused_by_name_with_the_reason}
- [x] **Every catalogue rule is judged by its name on the board, or is named with why not** (LAD-03)
      {id: rungs-catalogue-in-tens; after: rungs-tens-membership, rungs-tens-first-two, rungs-verdict-for-a-pooled-line, grid-catalogue-reads-a-folder; files: lab/judge_catalogue.py, tests/unit/test_lab_judge_board_catalogue.py; check: tests/unit/test_lab_judge_board_catalogue.py::test_every_catalogue_rule_is_judged_by_its_name_or_refused_by_name_with_the_reason}
- [x] **An EPON cell's memory grows with one line, never with its variants**
      {id: rungs-epon-cell-memory; files: lab/folds.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_rules_pool_peaks_the_same_with_six_lines_as_with_two}
- [x] **The lab makes room: the two modules no verdict reads go**
      {id: rungs-lab-room; files: lab/regime.py, lab/weather_intraday.py, tests/unit/test_lab_regime.py, tests/unit/test_lab_weather_intraday.py, tests/unit/test_lab_weather.py; check: tests/unit/test_lab_weather.py::test_every_regime_and_weather_module_is_read_by_the_ladder}
- [x] **A declared soft rung's WEAK counts in the row's one answer**
      {id: rungs-declared-one-answer; files: lab/ladder_parts.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_ladder_parts.py::test_a_declared_soft_rungs_weak_counts_in_the_rows_one_answer}
- [x] **The A-GATE's target is compared exactly**
      {id: rungs-agate-exact; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; check: tests/unit/test_lab_feasibility.py::test_a_sum_exactly_at_the_target_is_never_short_by_a_last_digit}
- [x] **Clenow's rising score is worked out in a constant time a bar**
      {id: rungs-score-quick; files: lab/blocks_parts.py, tests/unit/test_lab_blocks.py; after: money-clenow-rolling-score; check: tests/unit/test_lab_blocks.py::test_a_rising_score_bar_costs_the_same_whatever_its_window}
- [x] **HAND SIGNALS try EPON's survivors**
      {id: rungs-hand-epon; files: lab/hand_choice.py, tests/unit/test_lab_hand_choice.py, lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_choice.py::test_an_epon_survivor_is_a_candidate_and_counted_a_trial}
- [x] **A rule row says which bars it reads**
      {id: rungs-ratio-declared; files: lab/spec.py, tests/unit/test_lab_spec.py, lab/catalogue.toml; check: tests/unit/test_lab_spec.py::test_a_row_declares_the_bars_it_decides_on}
- [x] **The stop study reads the desk's one ATR**
      {id: rungs-stop-rules-desk-atr; files: lab/stop_rules.py, tests/unit/test_lab_stop_rules.py, lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: money-atr-home; check: tests/unit/test_lab_hand_signals.py::test_a_buy_names_its_stop_and_three_targets_by_its_atr}
- [x] **The rung tests' costs follow the desk's rates**
      {id: rungs-rung-costs-from-rates; files: tests/unit/test_lab_rung.py; check: tests/unit/test_lab_rung.py::test_a_rungs_costs_follow_the_desks_rates_when_they_change}
- [x] **The known-answer paid edge holds at any cost rates**
      {id: rungs-paid-edge-any-cost; files: tests/unit/test_lab_rung_known_answer.py, tests/unit/test_lab_rung_known_answer_noise.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung_known_answer.py::test_the_known_answers_hold_at_doubled_cost_rates}
- [x] **Every other lab test's figures follow the desk's cost rates**
      {id: rungs-tests-follow-rates; files: tests/unit/test_lab_holding.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_spec.py, tests/unit/test_lab_market.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_stress.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_the_planted_edges_hold_at_doubled_cost_rates}

**Lane objective:** in-sample and out-of-sample folds: a strategy's history cut into folds,
each judged after costs, the two shown side by side, and the verdict given on the worst
fold; every fold is a trial the luck rung counts (canon B6, AG-01).

- [x] **ONE DOOR FOR PRICES, the ladder's pound**
      {id: rungs-door-pound; files: lab/ladder.py, lab/rung.py, lab/montecarlo.py, tests/unit/test_lab_ladder*.py, tests/unit/test_lab_rung*.py, tests/unit/test_lab_montecarlo*.py}
- [x] The first rung proven: it catches a planted edge and rejects a planted non-edge, after
- [x] Luck correction counting every trial: a verdict's chance multiplied by the number of
- [x] In-sample and out-of-sample folds, side by side after costs, the worst fold reported
      {id: rungs-folds; files: lab/folds.py, tests/unit/test_lab_folds.py, manifest.toml}
- [x] The count kept from batch to batch: one register of every trial ever tried on a
      {id: rungs-trials; files: lab/trials.py, tests/unit/test_lab_trials.py, manifest.toml}
- [x] The luck test fixed before any result: a deflated Sharpe with bands of 0.90 and 0.50,
      rule over the named rungs (LAD-03, LAD-08, LAD-09)
      {id: rungs-deflated; files: lab/deflated.py, tests/unit/test_lab_deflated.py, manifest.toml}
- [x] Plateaus over peaks: the centre of a plateau promoted, never a lone peak. Remains: nothing
      {id: rungs-plateau; files: lab/plateau.py, tests/unit/test_lab_plateau.py, manifest.toml}
- [x] Periods and regimes: replays across periods and regimes; a strategy never failed for
      working in only one; out-of-regime trades tagged on paper (LAD-05, REG-03, STR-20).
      Remains: the weather (REG-01) and handing home regimes to the desk (before paper). Built: `weather.edges` per fold (#866) and `weather.against_trend` (#875), wired into no verdict; `weather.contest` and `weather.write` (#907: calm/shallow/broad layers, worst fold beside trend's, 3 trials, an unscorable layer "cannot score") are built; remains (R-RUNNER-205): run the contest as a plain-code job on the real store, run volatility, drawdown and breadth through them on the real store with trial count and worst fold, wire the winners into the regime rung, then macro series from the data-collector
      {id: rungs-regimes; files: lab/regime.py, tests/unit/test_lab_regime.py, manifest.toml; after: rungs-folds}
- [x] Failing fairly: too few effective trades is "not enough evidence", never a fail; a
      (LAD-06, STR-12). Remains: plateau and regime rungs read only pass or not
      {id: rungs-fair; files: *; after: rungs-folds, rungs-trials, rungs-deflated, rungs-plateau, rungs-regimes}
- [x] Its costs whole: spread, slippage and the sale's own fees, from the desk's one cost
- [x] The edge judged against the market risk it took (its beta, or a leverage-matched
      with the A-GATE profit split by correlated cluster (BIC-01, BIC-02). Built: BIC-01,
      `lab/market.py` (#131); BIC-02, `lab/bets.py` (#136). Remains: wiring (the caller with
      {id: rungs-beta; files: lab/beta.py, tests/unit/test_lab_beta.py, manifest.toml}
- [x] Connors' Double 7's as a catalogue row (R-RUNGS-10; re-carded from MONEY's money-connors7 by coordinator 541,
      {id: rungs-double-7; files: lab/blocks.py, lab/blocks_parts.py, lab/fast_parts.py, lab/catalogue.toml, lab/published_epon.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_fast.py, tests/unit/test_lab_catalogue.py, tests/unit/test_lab_published_epon.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_published_epon.py::test_double_sevens_row_buys_a_seven_day_closing_low_and_sells_a_seven_day_high}
- [x] **A trade clears cash, not nothing**
      {id: rungs-cash-hurdle; files: lab/rung_ci.py, tests/unit/test_lab_rung_ci.py; after: rungs-reproduce; check: tests/unit/test_lab_rung_ci.py::test_a_trade_must_clear_the_bills_rate_for_its_days_held}
- [x] **The ladder judges on total return**
      {id: rungs-total-return; files: lab/history_bars.py, tests/unit/test_lab_history_bars.py; check: tests/unit/test_lab_history_bars.py::test_the_daily_reader_serves_total_return_bars}
- [x] Reproduces a published strategy's own published result. Built: `lab/reproduce.py`
      {id: rungs-reproduce; files: lab/reproduce.py, lab/rung.py, lab/ladder_parts.py, lab/stress.py, lab/regime.py, lab/verdict.py,
      tests/unit/test_lab_verdict.py, tests/unit/test_lab_reproduce.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_ladder_epon.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_regime.py; after: rungs-double-7, grid-transfer-reproductions; check: tests/unit/test_lab_reproduce.py::test_every_published_rule_reproduces_its_authors_figure}
- [x] Stress scenarios: the 2020 crash, flash crashes, a leveraged product's gap (2008 lies
      before the history) (TST-06). Built: `lab/stress.py` (#140). Remains: nothing calls it;
      {id: rungs-stress; files: lab/stress.py, tests/unit/test_lab_stress.py, manifest.toml}
- [x] **The eleven rungs made trustworthy before any verdict counts** (LAD-03 LAD-08 LAD-09)
      {id: rungs-trustworthy; files: *; after: rungs-beta}
- [x] **LADDER READY, the cards (his ruling, 15 November: "done properly and to elite desk
  - [x] L1 TAPE-CACHE: a rule on a line simulated once into a kept tape (trades, daily
        {id: rungs-tape-cache; files: lab/tape.py, tests/unit/test_lab_tape.py}
  - [x] L2 THE RUNG MAP: each of the eleven rungs above named to its module and test, built
        {id: rungs-rung-map; files: lab/ladder.py, tests/unit/test_lab_ladder_map.py; after: rungs-tape-cache}
  - [x] L3-L13 ONE CARD PER RUNG, built or proven to one standard, one module each so they
        {id: rungs-each-rung; files: lab/ladder.py, tests/unit/test_lab_ladder.py, lab/rung_*.py, tests/unit/test_lab_rung_*.py, lab/stop_rules.py, tests/unit/test_lab_stop_rules.py, lab/deflated.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_trials_clustered.py, lab/rung.py, tests/unit/test_lab_calibration.py, lab/basket.py, tests/unit/test_lab_basket.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py, lab/ladder_parts.py, tests/unit/test_lab_ladder_parts*.py, lab/calibration.py; after: rungs-rung-map; check: tests/unit/test_lab_rung_registry.py::test_every_rung_module_is_on_the_ladders_path_and_the_map_names_none_unwired}
  - [x] L14 one clustered set of trials for the deflated Sharpe, its spread measured
        {id: rungs-clustered-trials; files: lab/trials.py, lab/rung_dsr.py, tests/unit/test_lab_trials_clustered.py; after: rungs-rung-map}
  - [x] L15 the blind review of the whole ladder (R-RUNNER-40), every blocking finding fixed
        {id: rungs-blind-review; files: lab/ladder*.py, tests/unit/test_lab_ladder*.py; after: rungs-each-rung, rungs-clustered-trials}
  - [x] L15b the known-answer kit: a planted edge goes forward and planted noise is refused, through the
        {id: rungs-known-answer-kit; files: tests/unit/test_lab_known_answer.py, tests/unit/test_lab_ladder_known_answer.py, tests/unit/test_lab_rung.py; waits: 2026-11-27; check: tests/unit/test_lab_ladder_known_answer.py::test_a_planted_edge_reads_pass_through_the_whole_ladder}
  - [x] L16 the gate: the runner runs the catalogue 24x7, each change re-running only its
        Done (#2257, #2189, #2312, #2428): a stale or missing market under a basket FAULTs the retail rung with its gap named and the table is still published. job-ladder.hold released (runner ops 292, 28 Nov; R-RUNGS-52 met). O95: a gap refusal exits `ladder_sets.WAITS` (3); the runner's halves (the greenkeeper's fill kicks the ladder, exit 3 is a wait not a miss, the ticked RUNGS checks in item 10's gate) are queued with the B builder (O89)
        {id: rungs-gate; files: lab/ladder_sets.py, lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py, lab/basket.py; check: tests/unit/test_lab_ladder_pool.py::test_a_stale_market_publishes_a_named_gap_never_a_crash}
  - [x] L17 A PASS CAN EXIST: `verdict.UNRUN` names plateau on every cell and `goes()` needs no rung unrun, so
        {id: rungs-plateau-wired; files: lab/plateau.py, lab/verdict.py, lab/ladder.py, lab/ladder_sets.py, tests/unit/test_lab_plateau.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_epon.py; after: rungs-faults-not-answers}
  - [x] L18 TRIALS COUNTED HONESTLY: `trials.family` counts every line ever entered and never shrinks (3,435 per
        {id: rungs-trials-live; files: lab/verdict.py, tests/unit/test_lab_verdict.py, lab/trials.py, lab/deflated.py, tests/unit/test_lab_trials.py, tests/unit/test_lab_deflated.py, lab/ladder.py, lab/ladder_sets.py, lab/ladder_pool.py, lab/basket.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_sets.py, tests/unit/test_lab_ladder_pool.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_variants.py; after: rungs-clustered-trials}
  - [x] THE POUND'S MISSING DAY A NAMED GAP: a fold whose pound-per-dollar rate is missing reads it from the stored
        {id: rungs-pound-gap; files: lab/ladder.py, tests/unit/test_lab_ladder.py, lab/history_bars.py, tests/unit/test_lab_history_bars*.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py; after: data-pound-history}
  - [x] L19 ONE VERDICT RULE: the eased scorecard (`verdict.scorecard`, MAX_WEAK) is built but never called, so one
        {id: rungs-scorecard; files: lab/verdict.py, lab/rung_regimes.py, lab/deflated.py, lab/promotion.py, lab/ladder_parts.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_rung_regimes.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_promotion.py}
  - [x] L20 FAULTS ARE NOT ANSWERS: 6,788 lines read FAULT at market (SPY has no bar on a day, e.g. 2022-09-28) and
      {id: rungs-faults-not-answers; files: tests/unit/test_lab_ladder_sets.py; after: rungs-rung-map, rungs-window-too-young; check: tests/unit/test_lab_ladder_sets.py::test_epon_publishes_with_under_one_percent_faults}
  - [x] L20b A NAMED HOLE IS NOT A GAP TO WAIT FOR (card rungs-named-holes, R-RUNNER-575; coordinator 333, Sat 28 Nov;
        {id: rungs-named-holes; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py, lab/ladder_preflight.py, lab/market.py, lab/folds.py, tests/unit/test_lab_market.py, tests/unit/test_lab_folds.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder_sets.py::test_a_named_hole_never_refuses_the_set_and_an_unnamed_one_does}
- [x] **STRATEGIES AS DATA (his goal: 1,000+ strategies over 1,000+ tickers):**
      {id: rungs-blocks; files: lab/block_base.py, lab/blocks.py, lab/spec.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_spec.py, manifest.toml}
      {id: rungs-spec; files: lab/spec.py, tests/unit/test_lab_spec.py}
      {id: rungs-rows-as-rules; files: lab/catalogue.toml, tests/unit/test_lab_catalogue*.py; after: rungs-spec; check: tests/unit/test_lab_catalogue.py::test_zweig_breadth_thrust_row_trades_as_its_python_twin}
      {id: rungs-b5; files: lab/spec.py, lab/variants.py, lab/catalogue.toml, tests/unit/test_lab_variants.py; check: tests/unit/test_lab_variants.py::test_twelve_variants_all_counted_and_the_pick_is_the_plateau_centre}
      {id: rungs-quarry-rows; files: lab/catalogue.toml, tests/unit/test_lab_catalogue*.py, lab/ladder_epon.py, tests/unit/test_lab_ladder_epon*.py; check: tests/unit/test_lab_catalogue.py::test_quarry_rows_carry_hand_derived_cases}
      {id: rungs-grid-chain; files: lab/plateau.py, tests/unit/test_lab_plateau.py; check: tests/unit/test_lab_plateau.py::test_the_centre_of_a_plateau_is_promoted_and_the_lone_peak_is_not}
- [x] Each indicator known-answer tested against a published reference series (STR-14).
      {id: rungs-indicators; files: lab/published.py, lab/published_tables.py, manifest.toml,
      tests/unit/test_lab_published*.py}
- [x] Before paper: a kill condition declared for each strategy; promotion only after at
      least thirty effective paper trades, net positive (STR-17, LAD-11). Built:
      The desk reads it: the ladder writes KILLED (rungs-killed-file, #3956) and a round hands the day the killed
      strategies, so a killed one buys nothing (money-rounds-read-killed, #3917; R-RUNGS-7 met). Its check passes on
      main (#3972, 10:52); a real candidate's kill numbers come with the first ladder-passed rule, the ladder job's
      {id: rungs-promotion; files: lab/promotion.py, tests/unit/test_lab_promotion.py; after: rungs-killed-file; check: tests/unit/test_lab_promotion.py::test_a_candidate_declares_its_kill_numbers}
- [x] **The kill fall's ceiling is his AG-05, 15% of the paper capital**
      {id: rungs-kill-fall-ag05; files: lab/promotion.py, tests/unit/test_lab_promotion.py; after: money-drawdown-stop; check: tests/unit/test_lab_promotion.py::test_no_candidate_without_the_ladders_pass_and_a_kill_condition_that_can_bite}
- [x] At least three ladder-passed strategies and a feasibility number before A-GATE paper
      (NS-04). Built: `lab/feasibility.py` (#415); ticking needs three real rules through the ladder (#416),
      {id: rungs-feasibility; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; after: rungs-trustworthy, rungs-eponymous, rungs-agate-exact; check: tests/unit/test_lab_feasibility.py::test_three_ladder_passed_rules_give_a_feasibility_number}
- [x] **The A-GATE judged in percent**
      {id: rungs-agate-percent; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; after: paper-capital-234k; check: tests/unit/test_lab_feasibility.py::test_the_agate_is_judged_in_percent_of_the_capital}
- [x] Every rung's verdict on the fixture pinned (O95 I6, pattern 14's debt, B5): the cells' golden pins every
      {id: rungs-golden-basket; files: tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung_golden.py::test_the_basket_answer_on_the_fixture_book_is_pinned}
- [x] The plateau rung's variants are no trial, as a fold is none (O95 I8, B6: the rung picks nothing, the cell's
      {id: rungs-plateau-trials; files: lab/plateau.py, tests/unit/test_lab_plateau.py, docs/DECISIONS.md; check: tests/unit/test_lab_plateau.py::test_the_plateau_rung_picks_nothing_so_its_variants_cost_no_trial_and_a_lone_peak_fails}
- [x] Promotion never excuses a missing author's figure for an old row (O95 I9): `verdict.NO_FIGURE` in `unrun`
      {id: rungs-promotion-figure; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_an_old_row_without_its_authors_figure_is_never_promoted}
- [x] One pool start method on every machine (O95 I11): GitHub's workers start as the PC's, never inheriting what
      {id: rungs-pool-start; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_the_pool_starts_its_workers_one_way_on_every_machine}
- [x] A line missing from the history database is a named fault in the Monte Carlo rung, never a stop of the
      {id: rungs-montecarlo-missing; files: lab/montecarlo.py, tests/unit/test_lab_montecarlo.py; check: tests/unit/test_lab_montecarlo.py::test_a_line_missing_from_history_is_a_named_fault_never_a_stop}
- [x] **The Monte Carlo job finishes a pass**
      {id: rungs-montecarlo-flat; files: lab/montecarlo.py, tests/unit/test_lab_montecarlo.py; check: tests/unit/test_lab_montecarlo.py::test_a_pass_holds_memory_flat_as_the_grid_doubles}
- [x] A ladder cell's key names the numpy its bootstrap rung draws with, and keeps its trials, as
      {id: rungs-cell-key; files: lab/ladder.py, tests/unit/test_lab_ladder.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_a_cells_key_names_the_numpy_version_and_keeps_its_trials}
- [x] A market short of its window refuses the set: the pre-flight counts a market's holes from the cell's
      {id: rungs-market-preflight; files: lab/market.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_market_that_begins_after_its_window_is_short_by_its_missing_sessions}
- [x] A ladder cell starts no earlier than its market's first bar, as it starts no earlier than its own
      {id: rungs-market-start; files: lab/ladder_parts.py, tests/unit/test_lab_ladder.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_a_line_older_than_its_market_is_judged_from_the_markets_first_bar}
- [x] A trade still open at the window's end is priced at the window's last close with its full exit
      {id: rungs-open-marked; files: lab/rung.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_market.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_rung_known_answer_noise.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung.py::test_a_trade_open_at_the_windows_end_is_priced_at_the_last_close_with_its_exit_costs}
- [x] A cell that starts on its market's first bar is judged against the market from its second day, the
      {id: rungs-market-first-day; files: lab/market.py, tests/unit/test_lab_market.py; check: tests/unit/test_lab_market.py::test_a_cell_starting_on_its_markets_first_bar_is_judged_from_its_second_day}
- [x] The canary on its committed fixture: a set of every EPON rule on a fixture of lines with a market
      LAD-09 stands (no trade at all is a FAULT, pinned in four tests): the fixture's lines move enough
      {id: rungs-canary-faults; files: tests/unit/test_lab_ladder_sets.py, check.py, tests/unit/test_check.py; after: rungs-market-preflight, rungs-market-start, rungs-open-marked, rungs-market-first-day; check: tests/unit/test_lab_ladder_sets.py::test_a_canary_set_on_its_fixture_faults_under_one_percent_and_publishes}
- [x] Easing 1 as registered (O193; his 16 Nov 19:20 yes; DECISIONS R-RUNNER-225): a cell's luck correction
      {id: rungs-family-register; files: lab/trials.py, lab/deflated.py, lab/verdict.py, lab/ladder_parts.py, lab/ladder_pool.py, lab/ladder_table.py, tests/unit/test_lab_deflated.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_ladder*.py, docs/DECISIONS.md; waits: 2026-12-03; check: tests/unit/test_lab_deflated.py::test_a_cells_luck_counts_every_variant_its_family_ever_ran_abandoned_sets_included}
- [x] Easing 2 as registered (O193; DECISIONS R-RUNNER-225 "the pooled basket is what is judged"): the basket row
      {id: rungs-basket-judged; files: lab/basket.py, lab/promotion.py, lab/verdict.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_promotion.py, tests/unit/test_lab_verdict.py, docs/DECISIONS.md; after: rungs-family-register; waits: 2026-12-03; check: tests/unit/test_lab_promotion.py::test_the_pooled_basket_is_what_is_judged_and_a_line_alone_promotes_nothing}
- [x] Easing 3's ladder side (O193): an INCUBATE row is promoted only on its live paper record and his yes;
      {id: rungs-incubation-promoted; files: lab/promotion.py, tests/unit/test_lab_promotion.py; after: rungs-basket-judged; waits: 2026-12-03; check: tests/unit/test_lab_promotion.py::test_an_incubate_row_is_promoted_only_on_its_paper_record_and_his_yes}
- [x] Easing 6 as registered (O193): the scorecard hard-fails only on a negative after-cost mean, a failed
      {id: rungs-scorecard-registered; files: lab/verdict.py, lab/promotion.py, lab/basket.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_promotion.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder*.py, docs/DECISIONS.md; after: rungs-basket-judged; waits: 2026-12-03; check: tests/unit/test_lab_verdict.py::test_the_scorecard_hard_fails_only_as_registered}
- [x] Every gap in EPON's inputs answered by its kind before Thursday's run (O196, 405 after the token-free
      {id: rungs-epon-gaps; files: lab/ladder_preflight.py, lab/market.py, tests/unit/test_lab_folds.py, docs/DECISIONS.md; check: tests/unit/test_lab_folds.py::test_each_kind_of_gap_in_a_sets_inputs_is_answered_by_its_rule}
- [x] **EPON reads the lines it was judged ready on, never the grid's**
      {id: rungs-epon-lines; files: lab/ladder_set_epon.py, tests/unit/test_lab_ladder_epon.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder_epon.py::test_a_line_only_the_russell_list_holds_is_never_an_epon_cell}
- [x] **The eponymous strategies through the ladder first** (BT-15 STR-14)
      {id: rungs-epon-first; files: lab/reproduce.py, tests/unit/test_lab_reproduce.py, lab/ladder_table.py, lab/published_epon.py, tests/unit/test_lab_published_epon.py; after: rungs-epon-lines, rungs-golden-basket, rungs-plateau-trials, rungs-promotion-figure, rungs-cell-key, rungs-pool-start, rungs-montecarlo-missing, rungs-market-preflight, rungs-market-start, rungs-open-marked, rungs-canary-faults, rungs-family-register, rungs-basket-judged, rungs-incubation-promoted, rungs-scorecard-registered, money-costs-calibrated, money-incubation-wired, rungs-trawl-bars-span, stooq-into-desk, rungs-epon-gaps, rungs-reproduce, rungs-copied-bodies, rungs-double-7, rungs-family-own-trials, paper-capital-234k, money-atr-stop-risk-size, money-drawdown-stop, money-cost-not-below-measured, data-inverse-lines, data-stamp-duty, money-stop-ratchet, money-take-profit-thirds, money-fees-tiered, rungs-cash-hurdle, rungs-total-return, rungs-faber-cash; check: tests/unit/test_lab_reproduce.py::test_the_epon_table_publishes_only_behind_connors_double_7_reproduced_on_spy}
- [x] The ladder's eponymous test accepts spec-only catalogue rows (R-MONEY-77, #2368; for money-epon-room, which
      {id: rungs-epon-spec-only; files: tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_the_set_from_the_specs_matches_the_python_rules_beside_rows_whose_file_is_gone}
- [x] A published eponymous row served by a spec alone (#2798) counts as having its rule (coordinator 475, 1 Dec, for
      {id: rungs-published-specs; files: tests/unit/test_lab_published_wiring.py; check: tests/unit/test_lab_published_wiring.py::test_a_published_row_served_by_a_spec_alone_has_its_rule_and_one_with_neither_is_named}
- [x] **Published figures without buying books** (BT-15)
      {id: rungs-secondary-figures; files: lab/published_epon.py, tests/unit/test_lab_published_epon.py}
- [x] **The ladder in sets, each published as it finishes:** (LAD-03 LAD-09)
      {id: rungs-sets; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py; check: tests/unit/test_lab_ladder_sets.py::test_each_finished_set_writes_its_results_file_and_summary}
- [x] **Graduation to paper:** (LAD-11 MIG-07 STR-17)
      {id: rungs-eponymous; files: *; after: rungs-faults-not-answers; check: tests/unit/test_lab_promotion.py::test_a_graduate_is_named_in_the_plan_with_its_kill_condition}
- [x] His paramount case: long and inverse leveraged-ETP trend strategies through the ladder
      (STR-18). Built: set LEV, six trend rules on the leveraged lines (#423). Left at the time: inverse
      (hub-split, 28 Nov, O79/O77 A5's split (4): '*' named as the set's own code and tests; the Line's inverse field is DATA's, the wait R-RUNGS-21)
      {id: rungs-leveraged; files: tests/unit/test_lab_ladder_sets*.py; after: rungs-trustworthy; check: tests/unit/test_lab_ladder_sets.py::test_the_old_ladders_retired_sets_are_offered_by_no_door}
- [x] The ladder prices an overnight holding (card holding-overnight, R-RUNNER-374; his 'Yes, card it' Thu 19 Nov
      {id: holding-overnight; files: lab/rung.py, lab/spec.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_spec*.py; check: tests/unit/test_lab_rung.py::test_an_overnight_holding_buys_at_the_close_and_sells_at_the_next_open}
- [x] Row 101's overnight baseline through the ladder (card holding-overnight-row101, R-RUNNER-375, part 2 of 3):
      {id: holding-overnight-row101; after: holding-overnight; waits: R-RUNGS-53; files: lab/catalogue.toml, lab/blocks.py, lab/fast.py, tests/unit/test_lab_catalogue*.py, tests/unit/test_lab_fast*.py; check: tests/unit/test_lab_catalogue.py::test_the_overnight_baseline_buys_every_close_and_holds_one_night}
- [x] The ladder prices a same-day holding (card holding-same-day, R-RUNNER-376, part 3 of 3): 'same_day' in the
      costs whole, daily bars only. Gate, written first: hand-worked prices; future-blind (the day-t decision
      the pricing is built on lane/rungs-1208-152350-s7 (429a7e5f, hand-worked prices, seen red first), but its blind
      review refused it: `lab/cell.py` `_trades` pairs a same-day rule's turns as one long trade, so five days wanted
      holding first: every holding but next-open is one trade per day the rule wants in. When it is ticked, this box
      {id: holding-same-day; after: grid-same-day-nights; files: lab/rung.py, lab/spec.py, tests/unit/test_lab_rung.py, tests/unit/test_lab_spec*.py; check: tests/unit/test_lab_rung.py::test_a_same_day_holding_buys_at_the_open_and_sells_at_the_close}
- [x] His own tickers, overnight against same-day (his 'Yes, card it' Sun 29 Nov 12:3x, O158): set GAP on his
      IESU PLTR, each the store holds), row 101's overnight baseline and the same-day holding judged on each, after
      costs, in-sample and out-of-sample side by side, by weekday and by ADX regime, its trial count kept. Research
      only: a stop never guards the night's gap; leveraged lines decay. A pre-run read of the store (29 Nov) found
      {id: rungs-his-gap-set; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py; after: holding-same-day}
- [x] **TRAWL, the rungs lane's part** (LAD-12 LAD-13 STR-14)
      {id: rungs-trawl-bars-span; files: lab/history_bars.py, tests/unit/test_lab_history_bars.py; after: data-trawl-2h; waits: 2026-12-03; check: tests/unit/test_lab_history_bars.py::test_a_reader_serves_each_span_and_names_one_it_lacks}
      {id: rungs-trawl-range-form; files: lab/spec.py, lab/variants.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_variants.py; waits: 2026-12-03; check: tests/unit/test_lab_variants.py::test_a_from_to_step_range_with_an_order_rule_expands_once}
      {id: rungs-trawl-block-ema; files: lab/block_trend.py, lab/fast_trend.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_trend.py; waits: 2026-12-03; check: tests/unit/test_lab_block_trend.py::test_ema_cross_and_stack_known_answers}
      {id: rungs-trawl-block-macd; files: lab/block_trend.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py; after: rungs-trawl-block-ema; waits: 2026-12-03; check: tests/unit/test_lab_block_trend.py::test_macd_and_adx_known_answers}
      {id: rungs-trawl-block-supertrend; files: lab/block_trend.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py; after: rungs-trawl-block-macd; waits: 2026-12-03; check: tests/unit/test_lab_block_trend.py::test_the_supertrend_block_matches_the_desk_rule}
      {id: rungs-trawl-block-cci-z; files: lab/block_oscillators.py, lab/fast_oscillators.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_oscillators.py; waits: 2026-12-03; check: tests/unit/test_lab_block_oscillators.py::test_cci_and_zscore_known_answers}
      {id: rungs-trawl-block-stoch-mfi; files: lab/block_oscillators.py, lab/fast_oscillators.py, lab/fast.py, tests/unit/test_lab_block_oscillators.py; after: rungs-trawl-block-cci-z; waits: 2026-12-03; check: tests/unit/test_lab_block_oscillators.py::test_stoch_rsi_mfi_and_rsi_over_known_answers}
      {id: rungs-trawl-block-vwap; files: lab/block_vwap.py, lab/fast_vwap.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_vwap.py; waits: 2026-12-03; check: tests/unit/test_lab_block_vwap.py::test_vwap_and_avwap_anchor_known_answers}
      {id: rungs-trawl-block-stops; files: lab/block_stops.py, lab/fast_parts.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_block_stops.py, tests/unit/test_lab_fast.py; waits: 2026-12-03; check: tests/unit/test_lab_block_stops.py::test_each_of_his_three_stops_exits_on_its_known_bar}
      {id: rungs-rsi-exact; files: lab/block_oscillators.py, lab/fast_oscillators.py, tests/unit/test_lab_block_oscillators.py; waits: 2026-12-03; check: tests/unit/test_lab_block_oscillators.py::test_the_rsi_is_exact_at_its_known_answers_and_ties}
      {id: rungs-desk-step-quick; files: lab/spec.py, lab/block_oscillators.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_the_rsi_stays_bounded_in_size_and_sure_of_every_decision}
      {id: rungs-rsi-shared; files: lab/spec.py, lab/block_oscillators.py, lab/block_trend.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_block_trend.py; after: rungs-desk-step-quick; check: tests/unit/test_lab_spec.py::test_an_rsi_rules_entry_and_exit_compute_one_rsi_per_bar}
      {id: rungs-trawl-rows-trend; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/block_trend.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py; after: rungs-trawl-block-stoch-mfi, rungs-rsi-exact, rungs-desk-step-quick, rungs-rsi-shared; check: tests/unit/test_lab_catalogue.py::test_his_six_trend_rows_trade_their_cases}
      {id: rungs-trawl-rows-breakout; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/block_bands.py, lab/fast_trend.py, tests/unit/test_lab_block_trend.py, lab/block_trend.py, lab/blocks.py, lab/fast_bands.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_variants.py; after: rungs-trawl-block-supertrend, rungs-trawl-rows-trend; check: tests/unit/test_lab_catalogue.py::test_his_four_breakout_rows_trade_their_cases}
      {id: rungs-cci-over-ema-back; files: lab/block_oscillators.py, lab/block_trend.py, tests/unit/test_lab_block_oscillators.py, tests/unit/test_lab_block_trend.py, lab/fast_trend.py, lab/fast_oscillators.py; check: tests/unit/test_lab_block_trend.py::test_a_close_back_over_its_ema_sells_at_a_half_per_cent_distance}
      {id: rungs-trawl-rows-macd-cci; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; after: rungs-trawl-rows-breakout, rungs-cci-over-ema-back; check: tests/unit/test_lab_catalogue.py::test_his_macd_and_cci_rows_trade_their_cases}
      {id: rungs-trawl-rows-revert; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; after: rungs-trawl-rows-macd-cci; check: tests/unit/test_lab_catalogue.py::test_his_mean_revert_rows_trade_their_cases}
      {id: rungs-trawl-rows-vwap; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/spec.py, tests/unit/test_lab_spec.py, lab/block_vwap.py, lab/fast_vwap.py, lab/blocks.py, lab/fast.py, tests/unit/test_lab_variants.py; after: rungs-trawl-block-vwap, rungs-trawl-rows-revert; check: tests/unit/test_lab_catalogue.py::test_his_vwap_rows_trade_their_cases}
      {id: rungs-trawl-rows-vwap-session; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py, lab/block_vwap.py, lab/fast_vwap.py, lab/spec.py, tests/unit/test_lab_variants.py; after: rungs-trawl-rows-vwap, grid-one-daily-door, grid-rulebook-made-by-spec; check: tests/unit/test_lab_catalogue.py::test_his_session_vwap_rows_trade_intraday_and_a_daily_span_is_refused}
      {id: rungs-spec-declares-span; after: money-five-minute-bar; files: lab/spec.py, lab/variants.py, tests/unit/test_lab_spec.py, tests/unit/test_lab_variants.py; check: tests/unit/test_lab_spec.py::test_a_row_naming_five_minute_bars_makes_a_rule_declaring_them}
      {id: rungs-trawl-combo-spec; files: lab/spec.py, tests/unit/test_lab_spec.py; after: rungs-trawl-range-form; waits: 2026-12-03; check: tests/unit/test_lab_spec.py::test_a_row_of_three_filters_buys_only_when_all_hold}
      {id: rungs-trawl-mtf; files: lab/block_daily.py, lab/blocks.py, lab/fast.py, lab/catalogue.toml, tests/unit/test_lab_block_daily.py; after: rungs-trawl-bars-span, rungs-trawl-block-ema; waits: 2026-12-03; check: tests/unit/test_lab_block_daily.py::test_an_hour_never_reads_its_own_days_close}
      {id: rungs-trawl-ladder-set; files: lab/ladder_set_trawl.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_set_trawl.py; after: grid-trawl-board; waits: 2026-12-03}
- [x] **HAND SIGNALS, the levels**
      {id: rungs-hand-levels; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py, lab/stop_rules.py, manifest/rungs.toml; check: tests/unit/test_lab_hand_signals.py::test_a_buy_names_its_stop_and_three_targets_by_its_atr}
- [x] **HAND SIGNALS, the door**
      {id: rungs-hand-door; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-levels; check: tests/unit/test_lab_hand_signals.py::test_two_runs_send_each_event_once_and_name_a_missing_line}
- [x] **HAND SIGNALS, one rule a line, measured**
      {id: rungs-hand-choice; files: lab/hand_choice.py, tests/unit/test_lab_hand_choice.py; after: rungs-hand-door; check: tests/unit/test_lab_hand_choice.py::test_a_line_takes_its_in_sample_winner_and_a_losing_line_takes_none}
- [x] **HAND SIGNALS, said by the chosen rule only**
      {id: rungs-hand-choice-door; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-choice, rungs-hand-door; check: tests/unit/test_lab_hand_signals.py::test_a_line_is_told_only_its_chosen_rules_events}
- [x] **HAND SIGNALS, the hour**
      {id: rungs-hand-hour; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-door, rungs-trawl-bars-span; check: tests/unit/test_lab_hand_signals.py::test_an_hours_signal_never_reads_a_later_bar}
- [x] **HAND SIGNALS, the 9/21 cross**
      {id: rungs-hand-ema; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-door; check: tests/unit/test_lab_hand_signals.py::test_the_9_21_cross_buys_on_the_close_it_crosses_and_not_before}
- [x] **HAND SIGNALS, said short**
      {id: rungs-hand-short; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_signal_says_itself_in_three_short_lines_with_its_bar_moment}
- [x] **HAND SIGNALS, one message a round, one line a ticker**
      {id: rungs-hand-one-message; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_round_sends_one_message_one_line_per_ticker_sell_winning}
- [x] Four copied bodies in the rungs lane merged into one each (coordinator 523, 4 Dec; runner health BREACH; A1.3):
      {id: rungs-copied-bodies; files: lab/block_box.py, lab/hand_choice.py, lab/intraday.py, lab/scalping.py, lab/promotion.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_hand_choice.py, tests/unit/test_lab_intraday.py, tests/unit/test_lab_scalping.py, tests/unit/test_lab_promotion.py; after: money-copied-bodies; check: tests/unit/test_lab_blocks.py::test_no_two_rungs_functions_share_one_body}
- [x] **The zoo's rules tell him their signals by hand**
      {id: rungs-zoo-hand-signals; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; after: rungs-hand-one-message; check: tests/unit/test_lab_hand_signals.py::test_a_zoo_buy_on_a_watched_line_with_no_chosen_rule_reaches_the_message}
- [x] **The ladder's tests hold at his pot of 234,000 as at 10,000**
      {id: rungs-capital-any; files: tests/unit/test_lab_ladder.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_spec.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_rung_known_answer.py, tests/unit/test_lab_rung_known_answer_noise.py, tests/unit/test_lab_rung_liquidity.py, tests/unit/test_lab_verdict.py, docs/DECISIONS.md; check: tests/unit/test_lab_ladder.py::test_a_share_dearer_than_a_fifth_of_his_pot_is_refused_by_the_desks_sizing}
- [x] **The ladder's tests hold with SPY and QQQ out of LINES**
      {id: rungs-line-for; files: lab/market.py, tests/unit/test_lab_market.py; check: tests/unit/test_lab_market.py::test_a_symbol_out_of_lines_is_found_among_the_reference_lines}
      {id: rungs-line-for-parts; after: rungs-line-for; files: lab/ladder_parts.py, lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py; check: tests/unit/test_lab_ladder_preflight.py::test_the_preflight_finds_a_market_held_only_among_the_reference_lines}
      {id: rungs-line-for-sets; after: rungs-line-for; files: lab/ladder_table.py, lab/ladder_set_epon.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_epon_and_its_table_find_a_market_held_only_among_the_reference_lines}
      {id: rungs-line-for-studies; after: rungs-line-for; files: lab/power.py, lab/reproduce.py, tests/unit/test_lab_reproduce.py, lab/market.py, lab/rung.py; check: tests/unit/test_lab_reproduce.py::test_the_reproduction_finds_spy_held_only_among_the_reference_lines}
      {id: rungs-reference-lines; after: rungs-line-for-parts, rungs-line-for-sets, rungs-line-for-studies; files: lab/ladder.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_known_answer.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder.py::test_the_ladder_tests_hold_with_spy_and_qqq_out_of_lines}
- [x] **A pre-registered family is charged only its own trials**
      {id: rungs-family-own-trials; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_preregistered_family_counts_only_its_own_trials}

- [x] **EPON runs in two hours, not five**
      {id: rungs-epon-two-hours; files: lab/ladder_pool.py, lab/ladder_sets.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_run_reads_its_verdicts_once_by_key_and_skips_unchanged_cells}
- [x] **EPON's rehearsal command went on 24 December, nothing ran it; a set's pre-flight still refuses an unnamed hole and leaves out a named one**
      {id: rungs-epon-preflight-seconds; files: lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py; check: tests/unit/test_lab_ladder_preflight.py::test_a_named_hole_in_the_market_leaves_out_its_cells_never_the_set}
- [x] **A ladder run says how many cells it plans, so the phone can say how far EPON is**
      {id: rungs-epon-planned-cells; files: lab/ladder_set_epon.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_a_ladder_run_writes_its_planned_cells_at_its_start}

- [x] **A rule's basket is judged as soon as its lines are, not only when the whole set ends**
      {id: rungs-basket-each-rule; files: lab/ladder_table.py, tests/unit/test_lab_basket.py; check: tests/unit/test_lab_basket.py::test_a_rule_whose_lines_are_all_judged_gets_its_basket_row_though_the_set_is_cut_short}
- [x] **The basket is handed the rungs its pooled trades can answer**
      {id: rungs-basket-handed; files: lab/basket.py, lab/ladder_table.py, tests/unit/test_lab_basket.py; after: rungs-basket-each-rule; check: tests/unit/test_lab_basket.py::test_a_basket_is_handed_every_rung_its_pooled_trades_can_answer}
- [x] **A rule's family counts its looks, not its folds or its windows twice**
      {id: rungs-family-true-looks; files: lab/trials.py, lab/verdict.py, tests/unit/test_lab_trials.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_trials.py::test_a_fold_is_never_a_trial_of_its_rules_family}
- [x] **The market rung reads the window its pre-flight checked, and doubts before it fails**
      {id: rungs-market-one-window; files: lab/market.py, lab/ladder_preflight.py, tests/unit/test_lab_market.py, tests/unit/test_lab_ladder_preflight.py, lab/hand_choice.py, tests/unit/test_lab_hand_choice.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_market.py::test_a_market_one_session_short_is_refused_by_the_preflight_never_faulted_in_the_cell}
- [x] **One line's missing input faults that line, never the rule's folds**
      {id: rungs-folds-own-line; files: lab/folds.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_one_lines_missing_rate_faults_that_line_never_the_rules_folds}
- [x] **A trade held over New Year is never sold on paper at 31 December**
      {id: rungs-folds-year-end; files: lab/folds.py, tests/unit/test_lab_folds.py, tests/unit/test_lab_folds_pooled.py, tests/unit/test_lab_rung_golden.py; after: rungs-basket-handed, rungs-market-one-window; check: tests/unit/test_lab_folds_pooled.py::test_a_trade_held_over_new_year_pays_its_sale_costs_once}
- [x] **The stress rung can fail a trade**
      {id: rungs-stress-bites; files: lab/stress.py, tests/unit/test_lab_stress.py, tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; after: rungs-regime-graded; check: tests/unit/test_lab_stress.py::test_the_gap_limit_is_capital_over_holdings_so_a_gap_past_a_lines_share_fails}
- [x] **A shuffle never run is not a FAIL**
      {id: rungs-shuffle-thin; files: lab/shuffle.py, lab/verdict.py, tests/unit/test_lab_shuffle.py; after: rungs-family-true-looks, rungs-basket-handed, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_shuffle.py::test_a_trial_under_two_trades_is_thin_never_a_shuffled_fail}
- [x] **The costs rung answers by its own multiple, and the CI rung says what it skipped**
      {id: rungs-costs-own-answer; files: lab/rung_costs.py, lab/rung_ci.py, tests/unit/test_lab_rung_costs.py, tests/unit/test_lab_rung_ci.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_rung_costs.py::test_costs_answers_by_its_own_multiple_never_the_first_rungs}
- [x] **CPCV claims only what it measures, and purges per split**
      {id: rungs-cpcv-honest; files: lab/rung_cpcv.py, tests/unit/test_lab_rung_cpcv.py, tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; check: tests/unit/test_lab_rung_cpcv.py::test_cpcv_names_stretch_consistency_never_a_probability_of_overfitting}
- [x] **One regime rung, graded, and one regime is enough for a long-only rule**
      {id: rungs-regime-one; files: lab/rung_regimes.py, lab/regime.py, lab/verdict.py, tests/unit/test_lab_rung_regimes.py, tests/unit/test_lab_regime.py; after: rungs-shuffle-thin, rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_rung_regimes.py::test_a_long_only_breakout_with_no_down_day_trades_is_judged_on_its_up_days}
- [x] **The windows rung graded, never failed on a raw answer**
      {id: rungs-regime-graded; files: lab/rung_regimes.py, tests/unit/test_lab_rung_regimes.py, tests/unit/test_lab_rung_golden.py, lab/verdict.py, tests/unit/test_lab_verdict.py, docs/DECISIONS.md; after: rungs-regime-one, rungs-declared-one-answer; check: tests/unit/test_lab_rung_regimes.py::test_a_true_edge_whose_halves_are_each_short_of_two_errors_is_doubt_never_fail}
- [x] **A plateau whose own setting is THIN answers THIN, never FAIL** (LAD-06)
      {id: rungs-plateau-thin-own; files: lab/plateau.py, tests/unit/test_lab_plateau.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_plateau.py::test_a_plateau_whose_own_setting_is_thin_answers_thin_never_fail}
- [x] **Fit and late count a trade still held as the first rung does**
- [x] **A planted true edge passes the whole ladder and noise does not**
      {id: rungs-planted-edge; files: tests/unit/test_lab_ladder_sets.py; after: rungs-basket-handed, rungs-family-true-looks, rungs-market-one-window, rungs-folds-own-line; check: tests/unit/test_lab_ladder_sets.py::test_a_planted_edge_passes_the_whole_ladder_and_noise_does_not}
- [x] **A market hole the greenkeeper named leaves out its cells, never the whole set**
      {id: rungs-market-hole-named; files: lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py; check: tests/unit/test_lab_ladder_preflight.py::test_a_named_hole_in_the_market_leaves_out_its_cells_never_the_set}
- [x] **An idle or overrun ladder worker is a named fault that frees its memory, never a stall**
      {id: rungs-pool-idle-worker; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_planted_hung_worker_ends_the_set_naming_its_group}

- [x] **EPON never judges a ratio-bar rule on share prices**
      {id: rungs-epon-own-bars-only; files: lab/ladder_epon.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_a_row_that_reads_ratio_or_breadth_bars_is_left_out_of_epon_never_fed_share_prices}
- [x] **One home for a block's days range**
      {id: rungs-days-one-home; files: lab/block_base.py, lab/block_stops.py, lab/block_oscillators.py, tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_every_block_s_days_range_is_the_one_in_the_block_base}
- [x] **Two hours that finish before one round are both told**
      {id: rungs-hand-two-hours; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_two_hours_finished_before_one_round_both_reach_the_message}
- [x] **The ladder's reader refuses spans under five minutes** (LAD-13)
      {id: rungs-history-five-up; files: lab/history_bars.py, tests/unit/test_lab_history_bars.py; check: tests/unit/test_lab_history_bars.py::test_a_span_under_five_minutes_is_refused_by_the_ladders_reader}
- [x] **A folded window hands out no trials**
      {id: rungs-folded-no-trials; files: lab/folds.py, tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_folded_window_hands_the_luck_rung_no_trials}
- [x] **One rule is charged to one family only**
      {id: rungs-family-once; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_rule_in_one_family_is_refused_a_second_family}
- [x] **A cell whose window is too short to trade is too young, never a FAULT**
      {id: rungs-window-too-young; files: lab/verdict.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_a_cell_whose_window_holds_too_few_bars_is_too_young_however_long_its_line}
- [x] **Faber's reproduction earns bills on cash**
      {id: rungs-faber-cash; files: lab/reproduce.py, tests/unit/test_lab_reproduce.py; check: tests/unit/test_lab_reproduce.py::test_a_pound_out_of_the_market_earns_the_bills_rate_month_by_month}

- [x] **Faber's figure on file, on his own market** (BT-15)
      {id: rungs-faber-figure; files: lab/reproduce.py, tests/unit/test_lab_reproduce.py; after: rungs-faber-cash, data-sp500-month-end; check: tests/unit/test_lab_reproduce.py::test_fabers_figure_is_on_file_word_for_word_and_a_planted_month_line_meets_it}

- [x] **Faber's figure handed its bills through the ladder's door**
      {id: rungs-faber-bills-door; files: lab/ladder_parts.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_ladder_parts.py::test_a_figure_naming_cash_is_handed_its_bills_bars_through_the_ladders_door}

- [x] A rule made from a catalogue row is keyed by the code that runs it, `spec.py`'s `SpecRule` class included, so an
      {id: rungs-spec-rule-keyed; files: lab/tape.py, tests/unit/test_lab_tape.py; check: tests/unit/test_lab_tape.py::test_a_catalogue_rule_is_keyed_by_the_spec_rule_class_that_runs_it}
- [x] The ladder's results file is opened once to compact it or to read every row, not once per cell, so EPON's
      {id: rungs-kept-one-open; files: lab/ladder_kept.py, tests/unit/test_lab_ladder_kept.py; check: tests/unit/test_lab_ladder_kept.py::test_compacting_the_results_file_opens_it_once_whatever_the_cells}
- [x] Set INTRADAY never starts its register of trials again while a table from an earlier run stands, so its luck count
      {id: rungs-intraday-register-once; files: lab/intraday.py, tests/unit/test_lab_intraday.py; check: tests/unit/test_lab_intraday.py::test_a_missing_register_beside_an_earlier_table_is_refused_never_begun_again}

- [x] The Calibration line measures every declared rung on noise, never on a flat fixture (R-MONEY-43; pattern 10, a check
      {id: rungs-calibration-moving-bars; files: lab/calibration.py, tests/unit/test_lab_calibration.py; check: tests/unit/test_lab_calibration.py::test_every_rung_reading_the_bars_judges_noise_worlds_on_bars_that_move}
- [x] A pre-registered family names its rules as single words, so a rule already tried can never open a new family (canon
      {id: rungs-family-one-word; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_family_rule_is_one_word_or_refused}
- [x] The EPON table's survivorship line counts a line it left out as left out only, never also as not corrected
      `survivorship_said` (ladder_survivors.py:88-94) counts not corrected only for lines with no left-out note, over the
      {id: rungs-survivors-left-out-once; files: lab/ladder_survivors.py, tests/unit/test_lab_ladder_survivors.py; check: tests/unit/test_lab_ladder_survivors.py::test_a_left_out_line_is_counted_left_out_never_also_not_corrected}
- [x] The set table's "rungs built: n of m" counts both sides in rows of the rung map (printed at the head of every set
      {id: rungs-built-counts-rows; files: lab/ladder_map.py, tests/unit/test_lab_ladder_map.py; check: tests/unit/test_lab_ladder_map.py::test_rungs_built_counts_each_row_whose_module_declares_a_rung}
- [x] **EPON's workers stay inside their memory**
      {id: rungs-epon-memory; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_worker_holds_no_lines_bars_after_its_group_ends}
- [x] **A group that dies is a fault row on every cell it held**
      {id: rungs-group-fault-keeps-keys; after: rungs-epon-memory; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_group_that_raises_writes_a_fault_row_for_each_of_its_cells}
- [x] **The fit rung's memo is bounded**
- [x] **The ladder's kill verdicts kept for the desk** (STR-17)
      {id: rungs-killed-file; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_killed_candidate_is_the_one_name_the_killed_file_holds}
- [x] **Rung 3 clears only a rule that beats the bills** (BIC-03)
      {id: rungs-cash-hurdle-wired; files: lab/verdict.py, lab/verdict_parts.py, lab/ladder.py, lab/ladder_parts.py, lab/rung.py, lab/rung_ci.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_ladder_parts.py, tests/unit/test_lab_rung_ci.py; check: tests/unit/test_lab_verdict.py::test_a_rule_earning_under_the_bills_is_never_a_pass_at_rung_three}
- [x] **Stoch RSI quick on his rows' path**
      {id: rungs-stoch-rsi-quick; files: lab/block_oscillators.py, tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_stoch_rsi_keeps_its_known_answers_with_no_fraction_per_bar}
- [x] **The plateau is asked only of a cell that passes every other rung**
      {id: rungs-plateau-only-passers; after: rungs-cash-hurdle-wired; files: lab/verdict.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_a_cell_failing_a_later_rung_asks_no_plateau}
- [x] **His three stops are building blocks a catalogue row can name**
      {id: rungs-stops-in-blocks; files: lab/blocks.py, lab/fast.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_fast.py; check: tests/unit/test_lab_blocks.py::test_his_three_stops_are_blocks_a_catalogue_row_can_name}
- [x] **The wall says what his hand signals tell**
      {id: rungs-hand-signals-wall-line; files: manifest/rungs.toml, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_the_manifest_says_the_hand_signals_tell_the_chosen_rule_hourly_and_the_zoo}
- [x] **A trade's size has one home, the desk's sizer**
      {id: rungs-size-one-home; files: lab/block_base.py, lab/blocks.py, lab/spec.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_spec.py, manifest/rungs.toml; check: tests/unit/test_lab_spec.py::test_a_row_naming_a_size_is_refused_for_the_desks_one_sizer}
- [x] **The shuffle's known answer in a minute**
      {id: rungs-shuffle-quick; files: lab/shuffle.py, lab/tape.py, tests/unit/test_lab_shuffle.py, tests/unit/test_lab_tape.py, tests/unit/test_lab_ladder_known_answer.py; check: tests/unit/test_lab_shuffle.py::test_a_cells_hundred_shuffles_hash_no_history}
- [x] **Doubled-cost known answers in a minute**
      {id: rungs-known-doubled-quick; files: tests/unit/test_lab_rung_known_answer.py, lab/rung.py, tests/unit/test_lab_rung.py; check: tests/unit/test_lab_rung_known_answer.py::test_the_doubled_rates_run_simulates_no_history_again}
- [x] **The chain's slow sweep test went with the chain on 24 December**
      {id: rungs-pool-sweep-quick; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_old_ladders_retired_sets_are_offered_by_no_door}
- [x] **The EPON canary in a minute** (LAD-09)
      {id: rungs-canary-quick; files: tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_canary_judges_no_day_before_its_five_folds_need}
- [x] **The pool's memory test in a minute**
      {id: rungs-folds-pool-quick; files: tests/unit/test_lab_folds.py; check: tests/unit/test_lab_folds.py::test_a_rules_pool_peaks_the_same_with_six_lines_as_with_two}
- [x] **An RSI rule's buy and sell read one RSI**
      {id: rungs-rsi-under-one-rsi; files: lab/blocks.py, lab/block_oscillators.py, tests/unit/test_lab_blocks.py; check: tests/unit/test_lab_blocks.py::test_an_rsi_rows_entry_and_exit_read_one_rsi}
- [x] **A family is refused a rule another set's register has tried**
      {id: rungs-family-every-register; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_family_tried_in_another_sets_register_is_refused}
- [x] **Set VAR went on 24 December, so no QUARRY row's variants can enter it: no door offers the set**
      {id: rungs-var-no-quarry; files: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_old_ladders_retired_sets_are_offered_by_no_door}
- [x] **The lab makes room: the book's concentration count, which nothing reads, goes** (BIC-02)
      {id: rungs-bets-unread-go; files: lab/bets.py, tests/unit/test_lab_bets.py, tests/unit/test_lab_market.py; check: tests/unit/test_lab_market.py::test_the_books_concentration_is_read_by_a_verdict_or_not_kept}
- [x] **The lab makes room: the stop-rule study, never run, goes; the hand signals keep their own ATR window**
      {id: rungs-stop-study-unrun-go; files: lab/stop_rules.py, tests/unit/test_lab_stop_rules.py, lab/hand_signals.py, tests/unit/test_lab_hand_signals.py, manifest/rungs.toml, docs/lanes/rungs.md; check: tests/unit/test_lab_hand_signals.py::test_the_first_stop_reads_its_own_atr_window_and_no_unrun_study_is_kept}
- [x] **A block's days have one home**
      {id: rungs-blocks-days-one-home; files: lab/blocks.py, tests/unit/test_lab_blocks.py; check: tests/unit/test_lab_blocks.py::test_every_blocks_days_are_the_one_days_range}
- [x] **A stop of no width is refused at the row**
      {id: rungs-stop-no-width; files: lab/block_stops.py, lab/block_base.py, tests/unit/test_lab_block_stops.py; check: tests/unit/test_lab_block_stops.py::test_a_stop_of_no_width_is_refused_and_a_stop_at_the_support_is_not}
- [x] **A line left out for one lost session says "1 session"**
      {id: rungs-preflight-one-session; files: lab/ladder_preflight.py, tests/unit/test_lab_ladder_preflight.py, tests/unit/test_lab_folds.py, tests/unit/test_lab_ladder_sets.py, tests/unit/test_lab_ladder_survivors.py; check: tests/unit/test_lab_ladder_preflight.py::test_one_lost_session_is_said_as_one_session}
- [x] **A cell whose market is stale starts from its own first bar, pinned**
      {id: rungs-resolve-stale-market; files: tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_ladder_parts.py::test_a_cell_whose_market_is_stale_starts_from_its_own_first_bar}
- [x] **The published proof hands a ratio rule its feed**
      {id: rungs-published-ratio-feed; files: lab/published.py, tests/unit/test_lab_published.py; check: tests/unit/test_lab_published.py::test_a_ratio_rules_proof_is_handed_a_feed_of_ones}
- [x] **EPON's known answer is made on SPY's plain prices, as Connors counted, so EPON's table can publish**
      {id: rungs-known-on-prices; files: lab/reproduce.py, lab/ladder_table.py, lab/history_bars.py, tests/unit/test_lab_reproduce.py; check: tests/unit/test_lab_reproduce.py::test_double_7_through_the_ladders_door_is_made_on_spys_prices_never_its_total_return}
- [x] **The A-GATE's count of ladder-passed rules is read from a judged set by one command**
      {id: rungs-agate-count-read; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; check: tests/unit/test_lab_feasibility.py::test_the_count_of_ladder_passed_rules_is_read_from_a_judged_sets_results}
- [x] **His hand signals say each zoo event on a chosen line once**
      {id: rungs-hand-zoo-told-once; files: tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_chosen_lines_zoo_events_are_each_told_once}
- [x] **The money-flow block is held to bars whose high, low and close differ**
      {id: rungs-mfi-typical-price; files: tests/unit/test_lab_block_oscillators.py; check: tests/unit/test_lab_block_oscillators.py::test_mfi_reads_the_typical_price_of_bars_whose_high_low_and_close_differ}
- [x] **A cell's memory peak is bounded whatever its variant count, proven at scale**
      {id: rungs-fast-peak-bounded; files: tests/unit/test_lab_variants.py; check: tests/unit/test_lab_variants.py::test_a_cells_peak_at_a_thousand_variants_is_within_a_tenth_of_its_peak_at_ten}
- [x] **The ladder command reports faults for every set that keeps a results file**
      {id: rungs-door-every-set; files: lab/ladder.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_door_says_the_faults_of_every_set_that_keeps_a_results_file}
- [x] **The cash hurdle's planted stop loss is charged the bills, and too few trades are THIN, both pinned**
      {id: rungs-hurdle-stop-pinned; files: tests/unit/test_lab_rung_ci.py; check: tests/unit/test_lab_rung_ci.py::test_the_cash_hurdles_planted_stop_is_charged_the_bills_and_too_few_trades_are_thin}
- [x] **Rungs modules name only files that exist**
      {id: rungs-named-modules-exist; files: lab/rung_fit.py, lab/weather.py, tests/unit/test_lab_weather.py; check: tests/unit/test_lab_weather.py::test_every_module_a_rungs_module_names_exists}
- [x] **A rule goes on paper at incubation's size only when the ladder ran every rung it asks**
      {id: rungs-incubate-every-rung-run; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_an_incubate_row_with_a_rung_unrun_never_goes_on_paper}
- [x] **A basket's row is made only with the rungs the ladder ran for it, never a default**
      {id: rungs-basket-told-its-rungs; files: lab/basket.py, tests/unit/test_lab_basket.py; check: tests/unit/test_lab_basket.py::test_a_baskets_row_is_never_made_without_the_rungs_the_ladder_ran}
- [x] **A ladder pass begun short of memory takes more workers when memory returns**
      {id: rungs-pool-grows-with-memory; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_pass_begun_short_of_memory_takes_more_workers_when_it_returns}
- [x] **The block bootstrap keeps no key that nothing reads**
      {id: rungs-bootstrap-key-go; files: lab/rung_ci.py, tests/unit/test_lab_rung_bootstrap.py; check: tests/unit/test_lab_rung_bootstrap.py::test_the_block_bootstrap_keeps_no_key_that_nothing_reads}
- [x] **The market rung says who calls it**
      {id: rungs-market-caller-said; files: lab/market.py, tests/unit/test_lab_market.py; check: tests/unit/test_lab_market.py::test_no_rungs_module_says_nothing_calls_it_while_one_does}
- [x] **The Calibration line says when the first rung passes noise outside its stated band**
      {id: rungs-calibration-band; files: lab/calibration.py, tests/unit/test_lab_calibration.py; check: tests/unit/test_lab_calibration.py::test_the_line_says_out_of_band_when_the_first_rung_passes_noise_beyond_its_stated_rate}
- [x] **The A-GATE's count reads only rules a blind review has cleared**
      {id: rungs-agate-count-reviewed; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; check: tests/unit/test_lab_feasibility.py::test_a_passed_rule_counts_toward_the_three_only_once_its_blind_review_is_recorded}
- [x] **A running ladder pass writes its heartbeat and where each of its processes waits**
      {id: rungs-pool-stacks-written; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_running_pass_writes_its_heartbeat_and_where_each_of_its_processes_waits_to_the_ladder_folder}
- [x] **A rule that closed no trade on a line is "not enough evidence", never a fault that withholds the whole table**
      {id: rungs-no-trade-is-thin; files: lab/rung.py, lab/folds.py, lab/rung_cpcv.py, tests/unit/test_lab_rung.py; check: tests/unit/test_lab_rung.py::test_a_rule_with_no_closed_trade_on_its_line_is_thin_never_a_fault}
- [x] **A rule still holding its one buy at the window's end says so, never "0 trades judged"**
      {id: rungs-held-open-said; after: rungs-no-trade-is-thin; files: lab/rung.py, tests/unit/test_lab_rung.py; check: tests/unit/test_lab_rung.py::test_a_rule_still_holding_its_only_buy_at_the_windows_end_says_so_in_its_thin_reason}
- [x] **Every zoo line gets his hand signals, by each of its zoo rules**
      {id: rungs-hand-zoo-all-lines; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_zoo_line_off_the_watchlist_gets_its_zoo_rules_signal}
- [x] **A hand signal names its price, stop, three targets and its rule**
      {id: rungs-hand-message-full; files: lab/hand_signals.py, tests/unit/test_lab_hand_signals.py; check: tests/unit/test_lab_hand_signals.py::test_a_buy_signal_names_its_stop_three_targets_and_its_rule}
- [x] **The basket books a sale on its venue's calendar, so a missing market bar is a named hole, never the next bar**
      {id: rungs-basket-one-calendar; files: lab/basket.py, tests/unit/test_lab_basket.py; check: tests/unit/test_lab_basket.py::test_a_sale_on_a_session_whose_market_bar_is_missing_is_a_named_hole_never_the_next_bar}
- [x] **The register of trials is read a line at a time, never whole**
      {id: rungs-trials-register-streamed; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_the_register_of_trials_is_read_a_line_at_a_time_never_whole}
- [x] **The ladder command judges a set's faults on the cells its pass judged, never on old kept cells its plan no longer holds**
      {id: rungs-door-faults-own-cells; files: lab/ladder.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_door_judges_faults_on_the_sets_planned_cells_never_an_old_kept_cell}
- [x] **A rule's cells are judged across every worker, never one after another on one**
      {id: rungs-group-cells-across-the-pool; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_group_of_six_cells_keeps_three_workers_busy_and_writes_the_serial_rows}
- [x] **A rule's pool holds its lines' bars packed, so an EPON worker needs a fraction of its 5 GB and a pass runs a worker per core**
      {id: rungs-pool-lines-packed; after: rungs-baskets-from-judged-cells; files: lab/ladder_parts.py, lab/ladder_pool.py, tests/unit/test_lab_ladder_parts.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_parts.py::test_a_rules_pool_holds_its_bars_packed_and_gives_the_same_rows}
- [x] **A pass publishing its table keeps its heartbeat and reads its results and bars once**
      {id: rungs-epon-publish-beats; files: lab/ladder_pool.py, lab/ladder_table.py, lab/ladder_set_epon.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_pass_publishing_its_table_keeps_writing_its_heartbeat_naming_its_phase}
- [x] **A cell that fails the first rung is not run through the costly rungs, so a pass judges its 39,300 cells in a fraction of the time**
      {id: rungs-first-fail-stops-the-cell; files: lab/ladder.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_a_cell_that_fails_the_first_rung_runs_no_later_rung}
- [x] **A pooled basket is one book of one capital, so its return can never fall past everything it holds**
      {id: rungs-basket-one-capital; files: lab/basket.py, tests/unit/test_lab_basket.py; check: tests/unit/test_lab_basket.py::test_a_basket_of_many_lines_is_one_capital_and_no_day_loses_more_than_it}
- [x] **A basket's stress is the worst its own book met, never the worst of its 1,900 lines, so the rung can open**
      {id: rungs-basket-stress-own-book; after: rungs-basket-one-capital; files: lab/ladder_table.py, lab/basket.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_table.py; check: tests/unit/test_lab_ladder_table.py::test_a_baskets_stress_is_its_pooled_books_worst_never_its_worst_lines}
- [x] **The basket table is made from the cells the pass judged, so publishing takes minutes, not three hours on one core**
      {id: rungs-baskets-from-judged-cells; files: lab/ladder_table.py, lab/ladder_pool.py, lab/ladder.py, tests/unit/test_lab_ladder_table.py; check: tests/unit/test_lab_ladder_table.py::test_publishing_a_judged_set_judges_no_line_again}
- [x] **The ladder command stops re-telling the grid's transfer study, freeing room in lab/ for the EPON pass to finish publishing**
      {id: rungs-delete-set-two-transfer; files: lab/ladder_set_transfer.py, lab/ladder_sets.py, manifest/rungs.toml, tests/unit/test_lab_ladder_set_transfer.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_ladder_door_has_no_second_home_for_the_grids_transfer_study}
- [x] **The ladder drops set SCALP, which has never run, so lab/ has room for the three EPON speed-ups waiting on its ceiling**
      {id: rungs-delete-set-scalp; files: lab/scalping.py, lab/ladder_sets.py, manifest/rungs.toml, tests/unit/test_lab_scalping.py, tests/unit/test_lab_ladder_sets.py, tests/unit/test_lab_blocks.py; check: tests/unit/test_lab_ladder_sets.py::test_the_ladder_door_has_no_scalping_set_that_never_ran}
- [x] **The basket table is made from the cells the pass judged, landed from its approved build with every file it needs claimed, so EPON publishes in minutes, not three hours**
      {id: rungs-baskets-handed-from-the-pass; files: lab/ladder_table.py, lab/ladder_pool.py, lab/ladder.py, lab/ladder_parts.py, lab/verdict.py, tests/unit/test_lab_ladder_table.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_table.py::test_publishing_a_judged_set_judges_no_line_again}
- [x] **A pooled rule's day is what its book was worth that day, marked to each close, never its whole gain on the day it sold**
      {id: rungs-basket-days-marked; files: lab/basket.py, lab/power.py, tests/unit/test_lab_power.py, tests/unit/test_lab_promotion.py, lab/ladder_parts.py, lab/ladder_table.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_basket.py::test_a_baskets_days_are_marked_to_each_close_and_a_holding_shows_the_fall_it_sat_through}
- [x] **A rule's basket is judged against its market like a single line is, so a pooled rule is no longer held back by a "market: not judged" gap**
      {id: rungs-basket-market-rung; after: rungs-basket-days-marked; files: lab/basket.py, lab/ladder_parts.py, lab/ladder_table.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_basket.py::test_a_baskets_market_rung_is_read_from_its_pooled_days_beside_its_market}
- [x] **Monte Carlo can fail a rule: the worst fall a book he could hold might bring stays inside the account's 15% limit**
      {id: rungs-montecarlo-fails-a-rule; after: rungs-basket-days-marked; files: lab/montecarlo.py, tests/unit/test_lab_montecarlo.py; check: tests/unit/test_lab_montecarlo.py::test_a_book_whose_resampled_fall_passes_the_accounts_limit_fails_the_rung}
- [x] **The five checks' one rule, written once: five named answers in, PASS, PAPER TRIAL or FAIL out**
      {id: rungs-five-checks-rule; files: lab/verdict.py, lab/verdict_parts.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_the_five_checks_give_one_answer_and_a_sixth_is_refused}
- [x] **A ladder pass that judged nothing, or whose cells ended in errors, is never published** (LAD-03)
      {id: rungs-empty-pass-never-published; outcome: ag; evidence: his-2026-12-12; files: lab/ladder_parts.py, lab/folds.py, tests/unit/test_lab_folds.py, tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_folds.py::test_a_pass_with_no_judged_cell_or_only_errors_is_never_published}
- [x] **Two of his ten video strategies, Donchian 20 and the 9/21 average cross, are in the spec book**
      {id: rungs-ten-donchian-ema; outcome: ag; evidence: his-2026-12-12; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; check: tests/unit/test_lab_catalogue.py::test_the_videos_donchian_and_ema_rows_buy_stop_and_sell_and_epon_does_not_move}
- [x] **A rule's pool is asked how bad its book could have run, and its survival is one answer**
      {id: rungs-pool-survival; outcome: ag; evidence: his-2026-12-12, ladder-epon-2026-12-12-baskets-unrun, LAD-03; after: rungs-basket-market-rung, rungs-montecarlo-fails-a-rule; files: lab/basket.py, lab/montecarlo.py, lab/ladder_table.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_montecarlo.py, tests/unit/test_lab_ladder_table.py; check: tests/unit/test_lab_basket.py::test_a_pools_survival_is_the_lesser_of_its_stress_and_its_resampled_book}
- [x] **EPON's pooled rules are judged by the five checks and no other rung holds one back, so a pass started after this is the new ladder**
      {id: rungs-five-checks; outcome: ag; evidence: his-2026-12-12, ladder-epon-2026-12-12-baskets-unrun, LAD-01; after: rungs-five-checks-rule, rungs-pool-survival; files: lab/basket.py, lab/ladder_table.py, lab/ladder_map.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_map.py, tests/unit/test_lab_ladder_table.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_basket.py::test_a_rule_passes_on_its_five_checks_and_no_other_rung_holds_it}
- [x] **A rule that passes the five checks can be put on paper, and never at a size larger than its Monte Carlo passed**
      {id: rungs-promotion-reads-five-checks; outcome: ag; evidence: his-2026-12-12, LAD-11; after: rungs-five-checks; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_five_check_pass_is_a_candidate_at_its_monte_carlo_size_and_no_larger}
- [x] **A cell's first rung is judged once and kept, so a pass after any new trial or lab change goes straight to the cells that passed it**
      {id: rungs-first-rung-kept; outcome: ag; evidence: his-2026-12-11; after: rungs-baskets-from-judged-cells; files: lab/tape.py, lab/verdict.py, tests/unit/test_lab_tape.py, lab/ladder.py, lab/ladder_kept.py, lab/ladder_pool.py, tests/unit/test_lab_ladder_kept.py; check: tests/unit/test_lab_ladder_kept.py::test_a_grown_register_and_a_changed_later_rung_judge_no_first_rung_again}
- [x] **A line's verdict can leave out what its pool's five checks never read**
      {id: rungs-verdict-for-a-pooled-line; outcome: ag; evidence: his-2026-12-12; files: lab/verdict.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_verdict.py::test_a_pooled_line_is_asked_no_folds_weather_shuffle_or_plateau}
- [x] **A set says its rules are judged on the pool, and its cells are judged so**
      {id: rungs-plan-says-pooled; outcome: ag; evidence: his-2026-12-12; after: rungs-verdict-for-a-pooled-line; files: lab/ladder.py, lab/ladder_pool.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_a_line_of_a_pooled_plan_is_asked_only_what_the_five_checks_read}
- [x] **Sets EPON and LEV are judged on the pool**
      {id: rungs-epon-lev-pooled; outcome: ag; evidence: his-2026-12-12; after: rungs-plan-says-pooled; files: lab/ladder_set_epon.py, tests/unit/test_lab_ladder_epon.py; check: tests/unit/test_lab_ladder_epon.py::test_a_pooled_sets_rule_answers_do_not_move_when_its_lines_are_asked_less}
- [x] **A worker builds a rule's pool once, however many slices of it come**
      {id: rungs-worker-keeps-its-rules-pool; outcome: ag; evidence: his-2026-12-12; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_two_slices_of_one_rule_on_one_worker_build_its_pool_once}
- [x] **A long rule is cut fine, so no worker idles while its lines wait**
      {id: rungs-long-rule-in-small-slices; outcome: ag; evidence: his-2026-12-12; after: rungs-worker-keeps-its-rules-pool; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_rule_with_one_slow_line_leaves_no_worker_idle_while_lines_wait}
- [x] **A slow pass says so**
      {id: rungs-slow-pass-says-so; outcome: ag; evidence: his-2026-12-12; after: rungs-long-rule-in-small-slices; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_pass_under_its_floor_says_slow_and_one_over_it_does_not}
- [x] **A rule that names its weather is pooled on that weather's trades alone, and its market over the same days**
      {id: rungs-pool-keeps-its-weather; outcome: ag; files: lab/ladder_table.py, lab/ladder_set_simple.py, tests/unit/test_lab_ladder_table.py; evidence: his-2026-12-12, REG-01; check: tests/unit/test_lab_ladder_table.py::test_a_basket_whose_rule_names_a_weather_pools_only_that_weathers_trades}
- [x] **Set SIMPLE runs on EPON's lines on its own register, the triple EMA stack judged only in up days, a changed weather counted as a new trial**
      {id: rungs-rule-judged-in-its-weather; outcome: ag; files: lab/ladder_sets.py, lab/ladder_set_simple.py, manifest/rungs.toml, tests/unit/test_lab_ladder_sets.py, tests/unit/test_lab_basket.py; evidence: his-2026-12-12, REG-01; after: rungs-pool-keeps-its-weather; check: tests/unit/test_lab_basket.py::test_a_rule_with_a_named_weather_is_judged_on_that_weathers_trades_alone}
- [x] **The grid's 18 ranged strategies with no worked answers on file are proven, so one that wins can go to the ladder**
      {id: rungs-grid-rows-proven; outcome: ag; evidence: his-2026-12-12, STR-12; files: lab/published.py, lab/published_spec.py, manifest/rungs.toml, tests/unit/test_lab_published.py; check: tests/unit/test_lab_published.py::test_every_ranged_row_of_the_grid_is_proven_on_its_worked_trades}
- [x] **A leveraged fund has a daily history through 2000 and 2008, made once from its index fund and checked against the real one**
      {id: rungs-leveraged-history; outcome: ag; evidence: his-2026-12-12, STR-18; files: lab/leveraged.py, manifest/rungs.toml, tests/unit/test_lab_leveraged.py; check: tests/unit/test_lab_leveraged.py::test_a_modelled_leveraged_fund_matches_the_real_one_or_is_refused}
- [x] **Set LEV tried each of its six rules under its own exit and his three stops until it retired with the old ladder on 24 December**
      {id: rungs-lev-stops-by-name; outcome: ag; evidence: his-2026-12-12; files: tests/unit/test_lab_ladder_sets.py; check: tests/unit/test_lab_ladder_sets.py::test_the_old_ladders_retired_sets_are_offered_by_no_door}
- [x] **Set LEV judged a leveraged fund on a history modelled from its index fund until it retired with the old ladder on 24 December; git keeps the model (468ad2b26)**
      {id: rungs-lev-modelled-bars; outcome: ag; evidence: his-2026-12-12; after: rungs-lev-stops-by-name; files: tests/unit/test_lab_ladder_sets.py, manifest/rungs.toml; check: tests/unit/test_lab_ladder_sets.py::test_the_old_ladders_retired_sets_are_offered_by_no_door}
- [x] **A short-term rule's trades on every line pool into one first-rung verdict and one book of dated pounds**
      {id: rungs-intraday-one-dated-book; outcome: ag; evidence: his-2026-12-12, LAD-01; after: grid-cell-takes-intraday-names; files: lab/intraday_book.py, manifest/rungs.toml, tests/unit/test_lab_intraday_book.py; check: tests/unit/test_lab_intraday_book.py::test_an_intraday_rules_trades_pool_into_one_verdict_and_one_book_of_dated_pounds}
- [x] **A short-term rule is judged by the same five checks as a daily one, on its pooled book, with the same bars**
      {id: rungs-intraday-pooled-five-checks; outcome: ag; evidence: his-2026-12-12, LAD-01; after: rungs-intraday-one-dated-book; files: lab/intraday.py, lab/intraday_book.py, tests/unit/test_lab_intraday.py, manifest/rungs.toml; check: tests/unit/test_lab_intraday.py::test_an_intraday_book_is_judged_by_the_five_checks_and_an_episode_its_bars_miss_is_untested}
- [x] **The short-term rules are tried on one-, five-, ten-, fifteen- and thirty-minute bars, each try counted**
      {id: rungs-intraday-every-span; outcome: ag; evidence: his-2026-12-12; after: rungs-intraday-pooled-five-checks, money-intraday-ten-and-thirty; files: lab/intraday.py, tests/unit/test_lab_intraday.py; check: tests/unit/test_lab_intraday.py::test_each_rule_is_tried_at_every_span_and_every_try_is_counted}
- [x] **A cell is judged from its rule's pool handed in, never by pricing every other line of the rule itself, so a pass can later go share by share**
      {id: rungs-cell-takes-its-pool; outcome: ag; evidence: his-2026-12-12, ladder-epon-2026-12-11-worker-idle; files: lab/ladder.py, lab/ladder_pool.py, lab/ladder_parts.py, tests/unit/test_lab_ladder.py; check: tests/unit/test_lab_ladder.py::test_a_cell_is_judged_from_its_handed_pool_reading_no_other_lines_bars}
- [x] **A rule's folds are read from the one pooled daily book its retail rung already reads, so the basket's two figures can no longer disagree**
      {id: rungs-basket-folds-from-marked-book; outcome: ag; evidence: check-g13-ladder-table-2026-12-12, LAD-01; after: rungs-five-checks; files: lab/ladder_table.py, lab/basket.py, lab/folds.py, tests/unit/test_lab_basket.py, tests/unit/test_lab_ladder_table.py, tests/unit/test_lab_rung_golden.py, docs/DECISIONS.md; check: tests/unit/test_lab_basket.py::test_a_baskets_folds_are_read_from_the_one_pooled_daily_book}
- [x] **Every catalogue rule is judged by its name on the board, or is named with why not**
      {id: rungs-tens-third-and-whole; outcome: ag; evidence: his-2026-12-12, LAD-03; after: rungs-tens-membership, rungs-tens-first-two; files: lab/judge_catalogue.py, tests/unit/test_lab_judge_board_catalogue.py; check: tests/unit/test_lab_judge_board_catalogue.py::test_every_catalogue_rule_is_judged_by_its_name_or_refused_by_name_with_the_reason}
- [x] **A set's plan may name its trials register apart from its results, so a second plan can share a register and count the first's trials**
      {id: rungs-plan-names-its-register; outcome: ag; evidence: job-grid-held-2026-12-12, LAD-13; after: rungs-epon-lev-pooled; files: lab/ladder.py, lab/ladder_table.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_ladder_table.py; check: tests/unit/test_lab_ladder.py::test_two_plans_sharing_a_register_count_each_others_trials_and_one_naming_none_is_unchanged}

- [x] **A line's warming is one task, its bars read and hashed once**
      {id: rungs-line-warmed-in-one-task; outcome: ag; evidence: his-2026-12-12; after: rungs-long-rule-in-small-slices, rungs-plan-says-pooled; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_cells_window_and_fold_years_are_warmed_by_one_task_reading_its_bars_once}
- [x] **A rule whose worker hung is judged once more before it is a FAULT**
      {id: rungs-hung-rule-asked-once-more; outcome: ag; evidence: his-2026-12-12; after: rungs-slow-pass-says-so; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_hung_rule_is_judged_once_more_and_no_other_rule_again}
- [x] **A pool's last sale on a day its market is shut still counts in survival**
      {id: rungs-survival-keeps-last-shut-day; outcome: ag; evidence: his-2026-12-12; files: lab/basket.py, tests/unit/test_lab_basket.py; check: tests/unit/test_lab_basket.py::test_a_loss_sold_on_a_day_the_market_is_shut_is_in_the_survival_book}
- [x] **A modelled leveraged history is whole days, not closes alone**
      {id: rungs-leveraged-whole-days; outcome: ag; evidence: his-2026-12-12; files: lab/leveraged.py, tests/unit/test_lab_leveraged.py; check: tests/unit/test_lab_leveraged.py::test_a_modelled_day_carries_its_open_high_and_low_by_the_multiple}
- [x] **The folds judge a rule's years from one dated daily book and the days its trades were bought, over the same five years with the same pass marks as today**
      {id: rungs-folds-judge-a-dated-book; outcome: ag; evidence: check-g13-ladder-table-2026-12-12, LAD-01; files: lab/folds.py, tests/unit/test_lab_folds_pooled.py; check: tests/unit/test_lab_folds_pooled.py::test_a_dated_book_and_its_buys_give_the_years_the_lines_marks_give}
- [x] **The A-GATE's "n of 3" counts the rules that passed in every set, each once, not in one set at a time**
      {id: rungs-agate-counts-every-set; outcome: ag; evidence: his-2026-12-12; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py; check: tests/unit/test_lab_feasibility.py::test_the_three_are_counted_over_every_set_each_rule_once}
- [x] **A line whose first rung could not be read is never left out of its rule's pool without a word: the slice's cells are error rows naming the line, none is judged against a pool one line short**
      {id: rungs-pool-names-an-unread-line; outcome: ag; evidence: ladder-epon-2026-12-12-tape-race, LAD-01; files: lab/ladder_parts.py, tests/unit/test_lab_ladder_parts.py; check: tests/unit/test_lab_ladder_parts.py::test_a_line_whose_first_rung_cannot_be_read_faults_its_slice_by_name_and_no_cell_is_judged_one_line_short}
- [x] **Set SIMPLE can be run from the ladder's door: `python -m lab.ladder simple` judges the triple EMA stack in up days only, on EPON's lines, on its own register**
      {id: rungs-set-simple-runs-at-the-door; outcome: ag; files: lab/ladder_sets.py, lab/ladder_set_simple.py, tests/unit/test_lab_ladder_sets.py; evidence: his-2026-12-12, REG-01; after: rungs-pool-keeps-its-weather; check: tests/unit/test_lab_ladder_sets.py::test_the_door_given_simple_judges_only_the_rules_weather_names_under_its_own_plan}
- [x] **A hung rule's told fault names its own line per row, never the group's whole list of lines**
      {id: rungs-fault-row-own-line-only; outcome: ag; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool_faults.py; evidence: ladder-epon-2026-12-12; check: tests/unit/test_lab_ladder_pool_faults.py::test_a_faulted_groups_rows_each_name_only_their_own_line}
- [x] **A short-term rule's trade is charged each leg at its line's quoted spread, as the desk's own intraday fills are, and a line with no quoted spread is refused by name**
      {id: rungs-intraday-quoted-legs; waits: 2026-12-17; outcome: ag; evidence: his-2026-12-12, LAD-01; files: lab/intraday.py, tests/unit/test_lab_intraday.py; check: tests/unit/test_lab_intraday.py::test_an_intraday_trade_is_charged_at_its_lines_quoted_spread_and_a_line_without_one_is_refused}
- [x] **Each strategy is asked the years rung on its own book, on the funds' own dates**
      {id: rungs-board-asks-years; outcome: ag; after: rungs-judge-rung-files-rest; files: lab/judge.py, lab/judge_board.py, tests/unit/test_lab_judge_board.py; evidence: his-2026-12-13, LAD-01; check: tests/unit/test_lab_judge_board.py::test_the_command_fails_the_years_of_a_strategy_whose_edge_died_five_years_ago}
- [x] **The luck mark the strategies are judged at is the one the count of tries sets**
      {id: rungs-board-luck-mark-from-tries; outcome: ag; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; evidence: his-2026-12-13, LAD-01; check: tests/unit/test_lab_judge_board.py::test_a_raised_count_of_tries_raises_the_luck_mark_the_command_judges_at}
- [x] **The years rung judges a book on the dates it is handed**
      {id: rungs-years-reads-handed-dates; outcome: ag; files: lab/judge.py, tests/unit/test_lab_judge.py; evidence: his-2026-12-13, LAD-01; check: tests/unit/test_lab_judge.py::test_the_years_rung_judges_a_book_on_the_dates_it_is_handed}
- [x] **The final answer for a planted strategy also asks the market rung and the walk-forward rung of its own daily book**
      {id: rungs-judge-final-asks-market-walk; outcome: ag; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; evidence: his-2026-12-13, LAD-01; after: rungs-judge-final-asks-one-book; check: tests/unit/test_lab_judge_final.py::test_the_final_answer_asks_the_market_and_walk_forward_rungs_of_the_strategys_own_book}
- [x] **The final answer for a planted strategy also asks the crash rung, so no strategy passes that a named crash would ruin**
      {id: rungs-judge-final-asks-crash; outcome: ag; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; evidence: his-2026-12-13, LAD-01; after: rungs-judge-final-asks-market-walk; check: tests/unit/test_lab_judge_final.py::test_the_final_answer_asks_the_crash_rung_at_the_size_survival_names_and_an_untested_crash_is_never_a_pass}
- [x] **The whole ladder refuses a planted strategy with no edge, and one that only rides the market, at the rates frozen beforehand**
      {id: rungs-judge-ladder-refuses-no-edge-and-rider; outcome: ag; files: lab/judge.py, lab/judge_final.py, tests/unit/test_lab_judge.py; evidence: his-2026-12-13, LAD-01; after: rungs-judge-final-asks-crash; check: tests/unit/test_lab_judge.py::test_a_planted_strategy_with_no_edge_or_only_riding_the_market_is_refused_at_the_frozen_rates}
- [x] **One planted strategy gets one final answer from every rung, on one market, with a crash it trades through**
      {id: rungs-judge-final-one-seed-every-rung; outcome: ag; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; evidence: his-2026-12-13, LAD-01; after: rungs-judge-ladder-refuses-no-edge-and-rider; check: tests/unit/test_lab_judge_final.py::test_one_seeded_strategy_is_answered_by_every_rung_on_one_market_with_a_crash_it_trades_through}
- [x] **The walk-forward rung's pass mark is set from the number of years it is shown, so a true edge passes as often as the frozen rates say and no edge still fails as often**
      {id: rungs-walk-mark-from-the-years-it-is-shown; outcome: ag; evidence: his-2026-12-13, LAD-01; files: lab/judge_rung_walk.py, tests/unit/test_lab_judge_rung_walk.py; check: tests/unit/test_lab_judge_rung_walk.py::test_the_walk_mark_lets_a_true_edge_through_at_the_frozen_rate_and_no_edge_no_more_than_luck}
- [x] **The planted strategy's market is 25 years long, the length the 12 Dec frozen rates were measured on**
      {id: rungs-planted-market-twenty-five-years; outcome: ag; evidence: records-rungs-2026-12-18-0630-blocked, LAD-01; files: lab/judge_planted.py, tests/unit/test_lab_judge_planted.py, manifest/rungs.toml; check: tests/unit/test_lab_judge_planted.py::test_a_planted_market_is_twenty_five_years_as_the_frozen_rates_were_measured_on}
- [x] **A planted true edge on one line is the Sharpe left after that line's own share, so the market rung judges a strategy that times its only line by the rule it applies to every strategy**
      {id: rungs-planted-edge-pure-timing; outcome: ag; evidence: records-rungs-2026-12-18-0630-blocked, LAD-01; after: rungs-planted-market-twenty-five-years; files: lab/judge_planted.py, tests/unit/test_lab_judge_planted.py; check: tests/unit/test_lab_judge_planted.py::test_a_planted_edge_left_after_its_line_is_the_planted_sharpe_and_a_ride_is_still_refused}
- [x] **A book that every rung but luck passes, its luck figure from 2 to its mark, is given the paper trial, as his 12 Dec ruling says (ended in part by O742, 23 Dec: luck and survival no longer refuse real money; the walk still does)**
      {id: rungs-trial-when-only-luck-refuses; outcome: ag; evidence: records-rungs-2026-12-18-0630-blocked, his-2026-12-12, LAD-01; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_paper_opens_to_any_gain_after_doubled_costs_and_real_money_only_to_every_rung}
- [x] **The crash rung reads a fall against the account's highest value before it, never against the money it started with**
      {id: rungs-crash-fall-from-peak; outcome: ag; evidence: his-2026-12-18, LAD-01; after: rungs-trial-when-only-luck-refuses; files: lab/judge_final.py, lab/judge_rung_crash.py, tests/unit/test_lab_judge_crash.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_crash.py::test_a_five_per_cent_fall_on_a_grown_account_reads_five_per_cent}
- [x] **A book that the walk or survival rung refuses only by a figure from 2 to its mark is given the paper trial, as one luck refuses so is (ended in part by O742, 23 Dec: luck and survival no longer refuse real money; the walk still does)**
      {id: rungs-trial-on-walk-and-survival; outcome: ag; evidence: his-2026-12-18, LAD-01; after: rungs-trial-when-only-luck-refuses, rungs-trial-on-walk-recut; files: lab/judge_final.py, lab/judge_rung_survival.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_paper_opens_to_any_gain_after_doubled_costs_and_real_money_only_to_every_rung}
- [x] **The whole ladder passes a planted true edge as often as the frozen rates say, at each of the three sizes of edge**
      {id: rungs-judge-ladder-passes-true-edges-at-frozen-rates; outcome: ag; files: lab/judge.py, lab/judge_final.py, lab/judge_rates.py, manifest/rungs.toml, tests/unit/test_lab_judge_rates.py; evidence: his-2026-12-18, his-2026-12-13, LAD-01; after: rungs-planted-market-twenty-five-years, rungs-planted-edge-pure-timing, rungs-trial-when-only-luck-refuses, rungs-judge-door-final-answers-small-markets, rungs-crash-fall-from-peak, rungs-trial-on-walk-recut, rungs-trial-on-walk-and-survival; check: tests/unit/test_lab_judge_rates.py::test_a_planted_true_edge_passes_as_often_as_the_frozen_bands_say_at_each_size}
- [x] **The luck test gives the same answer from a setting's running totals as from every one of its gains, so the trawl's board never holds every trade of every line to ask it**
      {id: rungs-luck-test-takes-running-totals; outcome: ag; evidence: job-trawl; files: lab/deflated.py, tests/unit/test_lab_deflated.py; check: tests/unit/test_lab_deflated.py::test_the_luck_test_answers_the_same_from_running_totals_as_from_every_gain}
- [x] **NIGHT GOLD: the ladder judges a gold line held overnight, bought at the close and sold at the next open, on its own**
      {id: rungs-night-gold; outcome: ag; evidence: his-2026-12-17; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; check: tests/unit/test_lab_catalogue.py::test_night_gold_buys_only_a_gold_line_at_the_close_and_sells_it_at_the_next_open}
- [x] **The weather names the US-open storm: each intraday trade on a line priced from a US market is told whether it was entered in London alone, in the first half hour of the US cash session, or after it**
      {id: rungs-weather-us-open-storm; outcome: ag; evidence: his-2026-12-17; files: lab/weather.py, tests/unit/test_lab_weather.py; check: tests/unit/test_lab_weather.py::test_a_trade_is_named_by_the_us_open_phase_on_new_yorks_own_clock_and_a_london_line_never_is}
- [ ] **Two intraday strategies from the 17 Dec search go to the ladder: MORNING MEND (a US-priced line bought at 11:00 London after a falling morning, sold at 13:30 or a 1% stop) and NIGHT REBOUND (a line bought at the close of a day that opened with a gap down, sold at 10:30 next morning or a 1% stop)** Must be true: two catalogue rows; each records the variants it was picked from (34,335 on 3NVD; 5,544 a line) and is priced at each line's quoted spread.
      Seen failing: 17 Dec research on IBKR one-minute bars: MORNING MEND, chosen on 3NVD's first 60% (71 bp a trade before costs, t 5.05, past luck's 4.0), held on the unseen 40% (38 bp, t 2.66) and on 3AMD and 3SMH; after a gap-down day a night beat an ordinary night on 3LGO, 3NVD, 3AMD and 3SMH in both halves, eight of eight, and after a gap-up day earned less.
      Done when: the test plants a falling and a rising morning, and a gap-down and a gap-up day, and sees each row buy only its own case and sell at its time or its stop.
      {id: rungs-morning-mend-and-night-rebound; outcome: ag; evidence: his-2026-12-17; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; check: tests/unit/test_lab_catalogue.py::test_morning_mend_and_night_rebound_each_buy_only_their_own_case_and_sell_at_their_time_or_stop}
- [x] **How much of a family's best is luck is told three ways: Holm's step-down over its winners, the share of its passes luck alone would give (Benjamini-Yekutieli), and its probability of backtest overfitting by combinatorially symmetric cross-validation (never per rule, as O314 refused)**
      {id: rungs-family-luck-told-three-ways; outcome: ag; evidence: his-2026-12-17; files: lab/luck.py, lab/search_pbo.py, tests/unit/test_lab_luck.py, tests/unit/test_lab_search_pbo.py, manifest/rungs.toml; check: tests/unit/test_lab_luck.py::test_a_family_names_its_false_share_and_overfitting_chance_and_the_step_down_keeps_a_planted_edge}
- [x] **The last twelve months of every line are a sealed vault: no search, rung or table reads them before a rule's final judgement, which reads them once**
      {id: rungs-sealed-vault; outcome: ag; evidence: his-2026-12-17; files: lab/history_bars.py, lab/judge_final.py, tests/unit/test_lab_history_bars.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_the_vault_is_read_once_by_the_final_judge_and_never_by_a_search}
- [x] **A search's whole grid is filed and dated before it reads one price, and a grid changed after a run is a new family whose trials are all counted**
      {id: rungs-search-grid-filed-first; outcome: ag; evidence: his-2026-12-17; files: lab/trials.py, tests/unit/test_lab_trials.py; check: tests/unit/test_lab_trials.py::test_a_grid_changed_after_its_run_is_refused_until_refiled_and_both_are_counted}
- [x] **Each condition of a rule that passes is taken out in turn and the rule judged again, so a condition that adds no edge is named idle**
      {id: rungs-idle-conditions-named; outcome: ag; evidence: his-2026-12-17; after: rungs-search-grid-filed-first; files: lab/ablation.py, tests/unit/test_lab_ablation.py, manifest/rungs.toml; check: tests/unit/test_lab_ablation.py::test_only_the_condition_that_adds_no_edge_is_named_idle}
- [x] **A promoted strategy's paper results are set each week against the range its backtest promised, and one outside it two weeks running is paused by name**
      {id: rungs-edge-decay-watch; outcome: ag; evidence: his-2026-12-17; after: rungs-idle-conditions-named; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_strategy_under_its_promised_range_two_weeks_running_is_paused_by_name}
- [x] **Every research method the desk holds is pinned by one test, so none is lost: each of the 28 published methods of the 17 Dec review is named with how it acts (one of the five checks, a figure told beside the answer, a nightly job, the grid's search or a desk step), the module that does it and the test that fails without it, or the open card that will build it**
      {id: rungs-methods-register; outcome: ag; evidence: his-2026-12-17; files: tests/unit/test_lab_judge_final_methods.py; check: tests/unit/test_lab_judge_final_methods.py::test_every_published_method_has_a_home_that_does_it_and_a_test_or_an_open_card}
- [x] **The new ladder's answer tells, beside its five checks and as information never a gate (his 12 Dec: every other rung is information), the worst purged and embargoed fold and the most pounds the strategy can trade (the study of lines never tuned on stays in lab/transfer.py)**
      {id: rungs-judge-tells-folds-capacity-unseen-lines; outcome: ag; evidence: his-2026-12-17; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_the_final_answers_record_holds_the_worst_fold_and_the_thin_volume_of_a_three_stretch_book}
- [x] **A rule whose result differs from its author's figure is still judged on every line, and never promoted (Faber, and Connors' Double 7 on any line but the author's market)**
      {id: rungs-unreproduced-figure-judged-never-promoted; outcome: ag; files: lab/verdict.py, lab/reproduce.py, tests/unit/test_lab_verdict.py, tests/unit/test_lab_reproduce.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_montecarlo.py; evidence: his-2026-12-11; check: tests/unit/test_lab_verdict.py::test_a_rule_whose_figure_misses_its_authors_is_judged_on_every_rung_with_a_doubt_reproduce_and_never_promoted}
- [x] **His video rules are judged by name on the board and stand in no numbered set of ten, so none is judged twice**
      {id: rungs-ten-leaves-video-rules; outcome: ag; evidence: his-2026-12-12; files: lab/judge_catalogue.py, tests/unit/test_lab_judge_board_catalogue.py; check: tests/unit/test_lab_judge_board_catalogue.py::test_every_catalogue_rule_is_judged_by_its_name_or_refused_by_name_with_the_reason}
- [x] **The judge's own test file runs in under three minutes in the GitHub check, so a slow file stops holding every ladder card back**
      {id: rungs-judge-test-file-under-three-minutes; outcome: ag; evidence: his-2026-12-18; files: tests/unit/test_lab_judge.py, manifest/rungs.toml; check: tests/unit/test_lab_judge.py::test_the_slow_judge_cases_share_one_built_ladder_and_each_still_shows_its_verdict}
- [x] **A planted strategy's market can be made shorter than 25 years, with 25 still the default**
      {id: rungs-planted-market-of-a-given-length; outcome: ag; files: lab/judge_planted.py, tests/unit/test_lab_judge_planted.py, manifest/rungs.toml; evidence: his-2026-12-13, LAD-01; check: tests/unit/test_lab_judge_planted.py::test_a_planted_market_of_five_years_is_five_years_and_the_default_is_the_twenty_five_year_one}
- [x] **The rates a strategy's final answer must hold on short markets are measured once and frozen in one place**
      {id: rungs-final-answer-rates-frozen-on-short-markets; outcome: ag; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py, manifest/rungs.toml; evidence: his-2026-12-13, LAD-01; after: rungs-planted-market-of-a-given-length; check: tests/unit/test_lab_judge_final.py::test_the_final_answers_on_short_planted_markets_hold_their_frozen_rates}
- [x] **Real prices start only when the whole ladder's final answers hold the frozen rates, shown on small planted markets that end inside the check's time**
      {id: rungs-judge-door-final-answers-small-markets; outcome: ag; files: lab/judge.py, tests/unit/test_lab_judge.py, manifest/rungs.toml; evidence: his-2026-12-13, LAD-01; after: rungs-planted-market-of-a-given-length, rungs-final-answer-rates-frozen-on-short-markets, rungs-judge-test-file-under-three-minutes; check: tests/unit/test_lab_judge.py::test_the_door_shuts_on_a_broken_rung_or_a_missed_frozen_rate_in_the_final_answers_on_small_markets}
- [x] **A book the walk-forward rung refuses only narrowly, its figure from 2 to its unchanged mark, is given the paper trial, as one luck refuses narrowly already is (ended in part by O742, 23 Dec: luck and survival no longer refuse real money; the walk still does)**
      {id: rungs-trial-on-walk-recut; outcome: ag; evidence: his-2026-12-18, LAD-01; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_final.py::test_paper_opens_to_any_gain_after_doubled_costs_and_real_money_only_to_every_rung}
- [x] **Each condition of a passing rule is taken out in turn and the rule judged again, so a condition that adds no edge is named idle**
      {id: rungs-idle-conditions-named-recut; outcome: ag; evidence: his-2026-12-17; files: lab/ablation.py, tests/unit/test_lab_ablation.py, manifest/rungs.toml; check: tests/unit/test_lab_ablation.py::test_only_the_condition_that_adds_no_edge_is_named_idle}
- [x] **A catalogue case can name the clock time of each of its bars, so a rule that trades at 11:00 or 13:30 can have a known answer**
      {id: rungs-case-bars-carry-clock-times; outcome: ag; evidence: his-2026-12-17; files: lab/spec.py, tests/unit/test_lab_spec.py; check: tests/unit/test_lab_spec.py::test_a_case_names_each_bars_clock_time_and_one_without_times_or_short_of_them_is_told}
- [x] **A strategy's row can be made again with one of its conditions taken out, so a later step can judge each condition's worth**
      {id: rungs-spec-drops-one-place; outcome: ag; evidence: his-2026-12-17; files: lab/spec.py, tests/unit/test_lab_spec.py; check: tests/unit/test_lab_spec.py::test_a_spec_with_one_place_dropped_keeps_every_other_place_and_its_settings}
- [x] **A research method whose card has landed is pinned to the module that now holds it, so ticking that card never turns the methods check red**
      {id: rungs-methods-point-to-landed-homes; outcome: ag; goal: enabler; evidence: his-2026-12-18; files: tests/unit/test_lab_judge_final_methods.py; check: tests/unit/test_lab_judge_final_methods.py::test_a_method_whose_cards_own_check_already_exists_is_pinned_to_its_module_not_the_card}
- [x] **A ladder block's measured cost counts only its own work, so a card's check never goes red because of what another test left behind**
      {id: rungs-blocks-cost-counts-its-own-work; outcome: ag; goal: enabler; evidence: his-2026-12-18; files: tests/unit/test_lab_blocks.py; check: tests/unit/test_lab_blocks.py::test_a_bars_cost_counts_its_own_work_never_a_collection_of_what_other_tests_left}
- [x] **One strategy is judged alone by its name and gets the same answer it gets in the whole list, reading no other strategy**
      {id: rungs-board-one-strategy-alone; outcome: ag; goal: AG; evidence: his-2026-12-13, LAD-01; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_one_strategy_judged_alone_reads_no_other_and_gives_the_answer_it_gives_in_the_list}
- [x] **Strategies held together stay inside the desk's fall limit before a second one is sent on, each cut by the same part**
      {id: rungs-judge-held-together-own-file; outcome: ag; goal: AG; evidence: his-2026-12-13, LAD-01; files: lab/judge_rung_survival.py, tests/unit/test_lab_judge_rung_survival.py, manifest/rungs.toml; check: tests/unit/test_lab_judge_rung_survival.py::test_strategies_held_together_are_cut_alike_inside_the_desks_limit_and_unpaired_days_are_refused}
- [x] **PLUMB 13a: each real strategy on the board is asked whether its own holdings keep the account inside the desk's fall limit, so the survival rung counts toward its verdict**
      {id: rungs-board-asks-survival; outcome: ag; goal: AG; evidence: his-2026-12-13, LAD-01; files: lab/judge_board.py, lab/judge_rung_survival.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_board_asks_each_strategys_own_holdings_whether_they_keep_the_account_inside_its_fall_limit}
- [x] **The board starts in seconds, not three minutes: the proof that each rung still answers its planted markets is kept, and redone only for a rung whose code changed**
      {id: rungs-board-start-keeps-rung-proof; outcome: ag; goal: AG; evidence: his-2026-12-13, LAD-01; files: lab/judge_board.py, tests/unit/test_lab_judge_board_kept.py; check: tests/unit/test_lab_judge_board_kept.py::test_a_new_start_with_the_store_proves_no_rung_on_its_planted_markets_again_and_a_changed_rung_alone}
- [x] **Strategies held together stay inside the desk's 15% limit on draws the cut was never fitted on: twenty twin pairs, all twenty**
      {id: rungs-judge-held-together-twenty-of-twenty; outcome: ag; goal: AG; evidence: his-2026-12-18; files: lab/judge_rung_survival.py, tests/unit/test_lab_judge_rung_survival.py; check: tests/unit/test_lab_judge_rung_survival.py::test_twenty_twin_pairs_held_together_are_each_cut_and_stay_inside_the_limit_on_fresh_histories}
- [x] **One ladder cell on a line no list holds is a named fault, never the end of every cell's Monte Carlo**
      {id: rungs-montecarlo-unlisted-line-named; outcome: ag; goal: AG; evidence: job-montecarlo; files: lab/montecarlo.py, tests/unit/test_lab_montecarlo.py; check: tests/unit/test_lab_montecarlo.py::test_a_cell_on_a_line_no_list_holds_is_a_named_fault_and_the_other_cells_go_on}
- [x] **The judge's promised pass rates are again proven on as many markets as they were fixed on**
      {id: rungs-judge-rates-on-their-full-samples; outcome: ag; goal: AG; evidence: his-2026-12-18; files: tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_samples.py, manifest/rungs.toml; check: tests/unit/test_lab_judge_samples.py::test_the_frozen_rates_are_judged_on_every_market_they_were_fixed_on}
- [x] **Each winner of the wide search is put to the new ladder, at a luck bar set by how many settings the search tried**
      {id: rungs-judge-takes-the-trawl-winners; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_trawl.py, lab/judge_final.py, tests/unit/test_lab_judge_trawl.py, manifest/rungs.toml; check: tests/unit/test_lab_judge_trawl.py::test_each_trawl_winner_is_judged_by_the_new_ladder_at_the_mark_its_own_tries_set}
- [x] **A second, simple judge sizes each trade by the chance its signal works, learnt from past trades and judged on unseen ones**
      {id: rungs-second-judge-sizes-by-chance; outcome: ag; goal: AG; evidence: his-2026-12-18; files: lab/meta_label.py, tests/unit/test_lab_meta_label.py, manifest/rungs.toml; check: tests/unit/test_lab_meta_label.py::test_a_rule_whose_wins_come_on_one_kind_of_morning_is_better_sized_out_of_sample}
- [x] **One strategy is answered within two minutes of a fresh start, with forty lines and ten thousand old answers on file**
      {id: rungs-board-one-strategy-in-two-minutes; outcome: ag; goal: AG; evidence: his-2026-12-13; after: rungs-board-start-keeps-rung-proof; files: lab/judge_board.py, tests/unit/test_lab_judge_board_alone.py; check: tests/unit/test_lab_judge_board_alone.py::test_one_strategy_on_forty_lines_of_twenty_years_is_answered_within_two_minutes}
- [x] **The board asks each real strategy what is left of its gains after the market and after simply holding its own funds**
      {id: rungs-board-asks-market; outcome: ag; goal: AG; evidence: his-2026-12-13, LAD-01; after: rungs-board-start-keeps-rung-proof; files: lab/judge_board.py, lab/judge_rung_market.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_board_market.py; check: tests/unit/test_lab_judge_board_market.py::test_the_board_asks_what_is_left_of_each_strategy_after_the_market}
- [x] **The ten-month average is judged on the century of month ends, against the same luck mark**
      {id: rungs-judge-long-history-recut; outcome: ag; goal: AG; evidence: his-2026-12-14; files: lab/judge_long.py, manifest/rungs.toml, tests/unit/test_lab_judge_long.py; check: tests/unit/test_lab_judge_long.py::test_an_edge_that_passes_on_the_century_does_not_pass_on_21_years_and_no_setting_is_chosen_from_it}
- [x] **The board asks each real strategy what the named crashes would have cost it**
      {id: rungs-board-asks-crash; outcome: ag; goal: AG; evidence: his-2026-12-13, LAD-01; after: rungs-board-asks-market; files: lab/judge_board.py, lab/judge_board_crash.py, lab/judge_rung_crash.py, manifest/rungs.toml, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_board_crash.py; check: tests/unit/test_lab_judge_board_crash.py::test_the_board_refuses_a_strategy_that_fell_in_a_named_crash_and_passes_a_steady_one}
- [x] **The new ladder's door asks the years and survival rungs of a strategy**
      {id: rungs-judge-door-asks-years-and-survival; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge.py, lab/judge_rung.py, lab/judge_rung_years.py, lab/judge_rung_survival.py, lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_rungs.py::test_the_door_asks_the_years_and_survival_rungs_of_a_strategy}
- [x] **The new ladder's door asks the market rung in its own place, so a strategy that only rides the market counts against its verdict**
      {id: rungs-judge-door-asks-market; outcome: ag; goal: AG; evidence: his-2026-12-19; after: rungs-judge-door-asks-walk-whole, rungs-board-asks-market; files: lab/judge.py, lab/judge_rung.py, lab/judge_rung_market.py, lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_board_market.py; check: tests/unit/test_lab_judge_rungs.py::test_the_door_asks_the_market_rung_in_its_place_on_its_own_markets}
- [x] **The new ladder's door asks the years and survival rungs of a strategy, and its final answer reads them**
      {id: rungs-judge-door-asks-years-survival-recut; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge.py, lab/judge_rung.py, lab/judge_rung_years.py, lab/judge_rung_survival.py, lab/judge_board.py, lab/judge_final.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_rungs.py::test_the_door_asks_the_years_and_survival_rungs_of_a_strategy}
- [x] **A market where one line truly falls 70% in a few days is refused, by one stress rung**
      {id: rungs-judge-rung-stress; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_rung_stress.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_stress.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge_rung_stress.py::test_a_market_where_one_line_truly_falls_seventy_per_cent_is_refused_by_the_stress_rung_alone}
- [ ] **Every rung of the new ladder is in its place, so a strategy gets a final verdict** Root-blocker row 276, its last box, after every other rung box. His words, 19 Dec: "You must build all rungs checks ... Verify when done".
      Must be true: every planted market's owning rung is a placed rung the door asks, so no rung is still to come; a strategy's row can read that it passes every rung; and a planted edge put through every placed rung gets one final answer naming each refusing rung.
      Seen failing: 19 Dec, the ladder's first run on the operator's PC read nine rungs still to come for every strategy and gave none a verdict; 20 Dec on main the door asks only costs and luck.
      Done when: the test named in check: sees no owning rung left unplaced, a row with every rung saying yes read as 0 rungs still to come and passing every rung, and a planted edge's final answer read from every placed rung. Measured on main: 9 rungs still to come at fceaeda7. A6 blind review.
      {id: rungs-judge-every-rung-placed; outcome: ag; goal: AG; evidence: his-2026-12-19; after: rungs-judge-door-asks-years-survival-recut, rungs-judge-rung-alive-ship, rungs-judge-door-asks-walk-whole, rungs-judge-door-asks-market, rungs-judge-rung-chance-owns-none, rungs-judge-rung-command-own-file, rungs-judge-rung-stress, rungs-judge-rung-span-recut; files: lab/judge.py, lab/judge_final.py, manifest/rungs.toml, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_rungs.py::test_the_door_has_no_rung_to_come_and_a_planted_edge_gets_a_final_verdict}
- [x] **The A-GATE counts only strategies the new ladder passed, never a pass written by the old ladder his order of 13 Dec stopped**
      {id: rungs-agate-counts-the-new-ladder; outcome: ag; goal: AG; evidence: his-2026-12-13; files: lab/feasibility.py, tests/unit/test_lab_feasibility.py, manifest/rungs.toml; check: tests/unit/test_lab_feasibility.py::test_the_three_are_counted_from_the_new_judges_passed_verdicts_never_the_stopped_old_ladder}
- [x] **A market whose history stops short, starts late or has a hole is refused by a span rung, written in the room the old ladder's deleted rungs free**
      {id: rungs-judge-rung-span-recut; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_rung_span.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_span.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge_rung_span.py::test_a_market_every_line_of_which_lacks_its_last_first_or_a_middle_session_is_refused_by_the_span_rung_alone}
- [x] **A market where one line truly falls 70% in a few days is refused by a stress rung, which the board also asks of every real strategy**
      {id: rungs-judge-rung-stress-board; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_rung_stress.py, lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_stress.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge_rung_stress.py::test_a_true_seventy_per_cent_fall_of_one_line_is_refused_by_the_stress_rung_alone_and_the_board_asks_it}
- [x] **The stopped old ladder's fit and one-bar-late rungs are deleted from the kept, reviewed branch and shipped, so the new rungs have room under the lab's limit**
      {id: rungs-judge-delete-old-fit-and-late-rungs-ship; outcome: ag; goal: enabler; evidence: his-2026-12-19; files: lab/rung_fit.py, lab/rung_late.py, lab/ladder_map.py, lab/verdict.py, manifest/rungs.toml, tests/unit/test_lab_rung_fit.py, tests/unit/test_lab_rung_late.py, tests/unit/test_lab_ladder_map.py, tests/unit/test_lab_ladder.py, tests/unit/test_lab_rung_registry.py, tests/unit/test_lab_rung_known_answer.py, tests/unit/test_lab_rung_golden.py, tests/unit/test_lab_calibration.py, tests/unit/test_lab_verdict.py; check: tests/unit/test_lab_ladder_map.py::test_the_old_ladders_fit_and_one_bar_late_rungs_are_gone_and_its_map_ends_at_thirteen}
- [x] **The judge's slowest proof, the sizing case, sizes its 200 markets on all the machine's cores, with every market still sized and the same verdict, so every rung still to build fits under the unit time limit**
      {id: rungs-judge-slow-cases-across-cores-plumb; outcome: ag; goal: AG; evidence: his-2026-12-20; after: rungs-judge-rates-on-their-full-samples; files: tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_speed.py, manifest/rungs.toml; check: tests/unit/test_lab_judge_speed.py::test_the_slowest_sizing_case_is_judged_across_cores_never_one_market_at_a_time}
- [x] **The kept alive rung is merged with main and shipped**
      {id: rungs-judge-rung-alive-ship; outcome: ag; goal: AG; evidence: his-2026-12-19; after: rungs-judge-delete-old-fit-and-late-rungs-ship; files: lab/judge_rung_alive.py, lab/judge.py, lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_alive.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_rung_alive.py::test_a_market_with_a_line_that_stopped_for_good_is_refused_by_the_alive_rung_alone}
- [x] **The board's tests take the proven rungs as given, so the board's test file runs in under a minute and rung builds stop hitting the time limit**
      {id: rungs-judge-board-tests-given-the-proof; outcome: ag; goal: AG; evidence: his-2026-12-20; files: tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_board_tests_are_given_the_standing_rungs_and_never_prove_them_again}
- [x] **The new ladder's door asks the walk-forward rung in its own place, and the board, the final answer and the samples read it there**
      {id: rungs-judge-door-asks-walk-whole; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge.py, lab/judge_rung.py, lab/judge_rung_walk.py, lab/judge_board.py, lab/judge_final.py, manifest/rungs.toml, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_rung_walk.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_samples.py; check: tests/unit/test_lab_judge_rungs.py::test_the_door_asks_the_walk_rung_in_its_place_on_its_own_markets}
- [x] **The board asks each rung through that rung's own file, so a new rung never changes the board and two rung boxes can build at once**
      {id: rungs-judge-board-asks-each-rung-through-its-file; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/judge_board.py, lab/judge_rung_costs.py, lab/judge_rung_luck.py, lab/judge_rung_market.py, lab/judge_rung_stress.py, lab/judge_rung_survival.py, lab/judge_rung_years.py, tests/unit/test_lab_judge_board_rungs.py; check: tests/unit/test_lab_judge_board_rungs.py::test_the_board_imports_no_rung_file_and_asks_each_rung_through_its_own_file}
- [x] **A rung's proof is kept by the hash of its code and read by every test and process, so the board's tests take seconds instead of proving every rung again**
      {id: rungs-judge-proof-kept-by-code-hash; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge_proof.py; check: tests/unit/test_lab_judge_proof.py::test_a_rungs_proof_is_kept_by_the_hash_of_its_code_and_a_new_process_reads_it_never_proving_again}
- [x] **Each strategy's row on the board ends with the final judge's one answer, or names the rungs still to come**
      {id: rungs-judge-board-gives-each-strategy-its-final-answer; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/judge_board.py, lab/judge_final.py, lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_board.py::test_each_strategys_board_row_ends_with_its_final_answer_or_names_the_rungs_still_to_come}
- [x] **A market with a line in pence, too young, missing or on adjusted prices is refused by one command rung in its own file**
      {id: rungs-judge-rung-command-own-file; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_rung_command.py, lab/judge.py, lab/judge_board.py, lab/judge_final.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_command.py, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_samples.py; check: tests/unit/test_lab_judge_rung_command.py::test_a_market_in_pence_young_missing_or_adjusted_is_refused_by_the_command_rung_in_its_own_file}
- [x] **A market with no edge is refused by the chance rung alone, and the market and its name live in that rung's own file**
      {id: rungs-judge-rung-chance-owns-none; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_rung_chance.py, lab/judge.py, lab/judge_final.py, lab/judge_rates.py, lab/judge_board.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_chance.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_samples.py; check: tests/unit/test_lab_judge_rung_chance.py::test_a_market_with_no_edge_is_refused_by_the_chance_rung_alone_and_the_judge_names_it_nowhere}
- [x] **Promotion names a strategy from the board by the board's own name, so a board pass can reach paper**
      {id: rungs-promotion-names-board-strategies; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_board_strategy_the_final_judge_passed_is_named_by_promotion_by_the_boards_own_name}
- [x] **One command walks the whole path from a planted strategy to a paper ticket and names the first step that is broken**
      {id: rungs-judge-path-check-whole-answer; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/judge_path.py, manifest/rungs.toml, tests/unit/test_lab_judge_path.py; check: tests/unit/test_lab_judge_path.py::test_the_path_check_asks_each_step_in_order_and_names_the_first_broken_one}
- [x] **A strategy the board passes and promotion names gets its paper ticket, made by the desk's own order sizing and never sent**
      {id: rungs-judge-promoted-gets-paper-ticket; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/judge_ticket.py, lab/judge_path.py, manifest/rungs.toml, tests/unit/test_lab_judge_ticket.py, tests/unit/test_lab_judge_path.py; check: tests/unit/test_lab_judge_ticket.py::test_a_promoted_board_strategy_gets_one_paper_ticket_sized_by_the_desks_own_rule_and_none_sent}
- [x] **Once the door is open, the ladder job has the board judge every strategy of the real book on the store's prices and keeps each answer, so EPON tests strategies again**
      {id: rungs-ladder-job-judges-the-real-book; outcome: ag; goal: AG; evidence: job-ladder; files: lab/judge_job.py, manifest/rungs.toml, tests/unit/test_lab_judge_job.py; check: tests/unit/test_lab_judge_job.py::test_an_open_door_has_the_board_judge_the_real_book_and_a_shut_one_judges_none}
- [x] **A market with no edge is refused by the chance rung alone, and the board's and the path's planted strategies still pass it**
      {id: rungs-judge-rung-chance-with-its-plants; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_rung_chance.py, lab/judge_rung.py, lab/judge.py, lab/judge_final.py, lab/judge_rates.py, lab/judge_board.py, lab/judge_path.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_chance.py, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_samples.py, tests/unit/test_lab_judge_path.py; check: tests/unit/test_lab_judge_rung_chance.py::test_a_market_with_no_edge_is_refused_by_the_chance_rung_alone_and_the_judge_names_it_nowhere}
- [x] **A rule of the research catalogue says what it holds on the board's ten funds, so the new ladder has something of it to judge**
      {id: rungs-catalogue-rule-holds-the-funds; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/judge_catalogue.py, manifest/rungs.toml, tests/unit/test_lab_judge_catalogue.py; check: tests/unit/test_lab_judge_catalogue.py::test_a_catalogue_rule_holds_a_ninth_of_the_account_in_each_fund_it_is_in_and_never_reads_a_later_day}
- [x] **The luck mark a catalogue rule must beat counts every rule and setting ever tried, so the best of hundreds is not taken for skill**
      {id: rungs-catalogue-luck-mark-counts-every-try; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/judge_catalogue_tries.py, manifest/rungs.toml, tests/unit/test_lab_judge_catalogue_tries.py; check: tests/unit/test_lab_judge_catalogue_tries.py::test_a_catalogue_rules_luck_mark_counts_every_rule_and_setting_and_193_rules_of_no_edge_all_miss_it}
- [x] **The board judges any rule of the research catalogue by its name on every rung it asks, at the mark that counts every rule tried**
      {id: rungs-board-judges-a-catalogue-rule; outcome: ag; goal: AG; evidence: his-2026-12-21; after: rungs-catalogue-rule-holds-the-funds, rungs-catalogue-luck-mark-counts-every-try; files: lab/judge_board.py, lab/judge_holdings.py, lab/judge_rung_walk.py, lab/judge_catalogue.py, manifest/rungs.toml, tests/unit/test_lab_judge_board.py, tests/unit/test_lab_judge_board_catalogue.py; check: tests/unit/test_lab_judge_board_catalogue.py::test_the_board_judges_a_catalogue_rule_by_its_name_at_the_mark_of_every_rule_tried}
- [x] **The ladder job judges every rule of the research catalogue after the real book, so EPON tests real strategies and not only four**
      {id: rungs-ladder-job-judges-the-catalogue; outcome: ag; goal: AG; evidence: his-2026-12-21, job-ladder; after: rungs-board-judges-a-catalogue-rule; files: lab/judge_job.py, manifest/rungs.toml, tests/unit/test_lab_judge_job.py; check: tests/unit/test_lab_judge_job.py::test_the_ladder_job_judges_every_catalogue_rule_after_the_real_book_and_names_one_it_cannot}
- [x] **The board refuses to judge any strategy while a rung that has landed is left out of what it asks, and names that rung**
      {id: rungs-board-refuses-a-left-out-rung; outcome: ag; goal: AG; evidence: his-2026-12-20; files: lab/judge_board.py, tests/unit/test_lab_judge_board_registry.py; check: tests/unit/test_lab_judge_board_registry.py::test_the_board_asks_every_manifest_rung_and_refuses_to_judge_when_one_is_left_out}
- [x] **Each answer the board keeps says which code gave it, and the luck figure and mark it was judged at**
      {id: rungs-kept-answer-names-its-code-and-mark; outcome: ag; goal: AG; evidence: job-ladder; files: lab/judge_board.py, lab/judge_final.py, tests/unit/test_lab_judge_board_kept.py, tests/unit/test_lab_feasibility.py; check: tests/unit/test_lab_judge_board_kept.py::test_a_kept_answer_names_the_code_that_gave_it_and_the_luck_figure_and_mark_it_was_judged_at}
- [x] **The final judge walks and counts a strategy on its own holdings, never on the planted rule's, so a trawl winner cannot pass on another rule's record**
      {id: rungs-final-judge-reads-own-holdings; outcome: ag; goal: AG; evidence: his-2026-12-19; files: lab/judge_final.py, lab/judge_planted.py, tests/unit/test_lab_judge_final.py, tests/unit/test_lab_judge_final_own_holdings.py; check: tests/unit/test_lab_judge_final_own_holdings.py::test_a_strategy_is_walked_and_counted_on_its_own_holdings_never_the_planted_rules}
- [x] **A trawl winner's own book is made from the stored prices, so the new ladder can judge it**
      {id: rungs-trawl-winner-book-from-the-store; outcome: ag; goal: AG; evidence: his-2026-12-19; after: rungs-final-judge-reads-own-holdings; files: lab/judge_trawl.py, manifest/rungs.toml, tests/unit/test_lab_judge_trawl.py; check: tests/unit/test_lab_judge_trawl.py::test_a_trawl_winners_book_is_its_own_rule_on_its_own_lines_stored_prices}
- [x] **A strategy the new ladder puts on paper trial is named for the small paper line, so a near miss earns its record instead of being dropped**
      {id: rungs-paper-trial-gets-its-small-line; outcome: ag; goal: AG; evidence: his-2026-12-12; files: lab/promotion.py, lab/judge_final.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_strategy_the_final_judge_put_on_trial_is_named_for_the_small_paper_line_and_no_other}
- [x] **Each of the board's four strategies can be held as its author traded it, deciding at a month's last close, under its own new name beside its daily form**
      {id: rungs-judge-holdings-at-month-ends; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/judge_holdings.py, manifest/rungs.toml, tests/unit/test_lab_judge_holdings.py; check: tests/unit/test_lab_judge_holdings.py::test_each_of_the_four_is_held_at_its_authors_month_ends_under_its_own_name_and_daily_under_its_old}
- [x] **The board can be asked each of the four strategies in its author's month-end form, right after the four, and judges it on its own days**
      {id: rungs-judge-board-asks-the-four-at-month-ends; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/judge_board.py, tests/unit/test_lab_judge_board.py; check: tests/unit/test_lab_judge_board.py::test_the_board_can_be_asked_each_of_the_four_at_its_authors_month_ends_beside_its_daily_form}
- [x] **The one run of the frozen strategy list is written: the nine rules asked once each in the list's own order, every answer kept, and no second run**
      {id: rungs-search-run-the-nine-once; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/search_run.py, manifest/rungs.toml, tests/unit/test_lab_search_run.py; check: tests/unit/test_lab_search_run.py::test_the_one_run_asks_the_nine_in_their_order_keeps_every_row_and_is_refused_unready_or_twice}
- [x] **A strategy holding less than the whole market is set against its funds held at its own risk by the market rung, so a true edge is never refused merely for carrying less risk**
      {id: rungs-judge-market-rung-at-equal-risk; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/judge_rung_market.py, lab/judge_results.py, manifest/rungs.toml, tests/unit/test_lab_judge_rung_market.py; check: tests/unit/test_lab_judge_rung_market.py::test_a_day_in_a_second_fund_or_a_fixed_mix_leaves_a_holder_no_better_than_its_funds}
- [x] **The frozen strategy list's one run can be started: its command asks the board itself for each of the nine and keeps each answer where the A-GATE reads a pass**
      {id: rungs-frozen-list-run-has-its-command; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/search_run.py, tests/unit/test_lab_search_run.py; check: tests/unit/test_lab_search_run.py::test_the_runs_command_asks_the_board_itself_for_each_of_the_nine_and_keeps_each_answer}
- [x] **A rule of the frozen strategy list that the board passed gets its paper ticket, made from the rule's own decision on the sessions' days**
      {id: rungs-frozen-rule-passed-gets-its-ticket; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/judge_ticket.py, lab/judge_catalogue.py, tests/unit/test_lab_judge_ticket.py; check: tests/unit/test_lab_judge_ticket.py::test_a_rule_of_the_frozen_list_the_board_passed_gets_its_paper_ticket_from_its_own_decision}
- [x] **A rule of the frozen strategy list that the final judge passed can be named in the plan as a graduate, by its own name**
      {id: rungs-promotion-names-a-frozen-rule; outcome: ag; goal: AG; evidence: his-2026-12-21; files: lab/promotion.py, tests/unit/test_lab_promotion.py; check: tests/unit/test_lab_promotion.py::test_a_rule_of_the_frozen_list_the_final_judge_passed_is_named_by_promotion_by_its_own_name}
- [x] **The paper bench has one door: a strategy sits on it, labelled UNPROVEN, when its data checks pass, it gains after plain costs, and its luck and market figures reach 2.0 and 1.5**
      {id: rungs-paper-bench-door; outcome: ag; goal: AG; evidence: his-2026-12-22; files: lab/judge_bench.py, manifest/rungs.toml, tests/unit/test_lab_judge_bench.py; check: tests/unit/test_lab_judge_bench.py::test_the_bench_takes_a_strategy_on_its_data_gain_luck_and_market_and_tells_every_other_rung}
- [x] **The ladder job judges a named set in one start**
      {id: rungs-job-judges-a-named-set-in-one-start; outcome: ag; goal: enabler; evidence: his-2026-12-22; files: lab/judge_job.py, tests/unit/test_lab_judge_job_set.py; check: tests/unit/test_lab_judge_job_set.py::test_a_named_set_in_one_start_reads_each_fund_once_and_says_what_each_name_says_alone}
- [x] **Naming the ladder's proofs parses each source file once a start**
      {id: rungs-proof-files-parsed-once; outcome: ag; goal: enabler; evidence: his-2026-12-22; files: lab/judge_counted.py, tests/unit/test_lab_judge_counted_once.py; check: tests/unit/test_lab_judge_counted_once.py::test_naming_every_rungs_proof_parses_each_source_file_of_the_ladder_once}
- [x] **The market rung is asked of every shape of account through one table, its parts replaced and not mended again**
      {id: rungs-market-rung-asked-of-every-shape-of-account; outcome: ag; goal: AG; evidence: his-2026-12-13; files: lab/judge_rung_market.py, lab/judge_results.py, tests/unit/test_lab_judge_rung_market.py; check: tests/unit/test_lab_judge_rung_market.py::test_every_shape_of_account_is_asked_the_market_rung_from_one_table}
- [x] **The A-GATE is told as its six criteria met, of six, each named met or not with its reason, so the second progress number is counted at last**
      {id: rungs-agate-told-as-six-criteria; outcome: ag; goal: AG; files: lab/feasibility.py, manifest/rungs.toml, tests/unit/test_lab_feasibility.py; evidence: his-2026-12-22; check: tests/unit/test_lab_feasibility.py::test_the_a_gate_is_told_as_criteria_met_of_six_and_first_light_meets_only_its_own}
- [x] **Each saved answer keeps the paper door's two figures, and a refusal at the door says in words which one shut it** (root-blocker row 762)
      {id: rungs-saved-answer-keeps-the-door-figures; outcome: ag; goal: AG; files: lab/judge_final.py, tests/unit/test_lab_judge_final_door.py; evidence: his-2026-12-23; check: tests/unit/test_lab_judge_final_door.py::test_a_book_that_passes_costs_and_falls_under_holding_is_saved_with_both_figures_and_why}
- [ ] **A strategy's sealed last year can be opened once in each window, so a strategy that opened last year's can still reach real money when the window moves on a year** Root-blocker row 654: the one honest look at unseen days is spent once per name for ever, so when the window's end moves on a year a strategy that already opened its last year can never pass a real-money door again.
      Must be true: the record that a strategy's last year was opened belongs to that window alone; once the window's end moves on, the new last year, days never seen, may be opened once more by the ladder as it is then; a second opening in the same window is still refused, and the first window's record stays as it was written.
      Seen failing: 22 Dec, the third reading of what passed: the opening is kept under the strategy's name alone, while its answer is read for the current window only, so after the window moves the answer is gone and the door stays shut.
      Done when: the test named in check: opens a passed strategy's last year, is refused a second look, moves the window's end on a year, is given the new year once, is refused a second look at it, and finds both openings kept, each naming its own window.
      {id: rungs-sealed-year-opened-once-a-window; outcome: ag; goal: AG; files: lab/judge_trial.py, tests/unit/test_lab_judge_trial.py; evidence: his-2026-12-22; check: tests/unit/test_lab_judge_trial.py::test_a_window_moved_on_a_year_opens_its_new_last_year_once_and_never_twice}

## Phase 5 — the edge

- [ ] The stops deferred from the scenes: ratcheting stops, and one protective sell across
      every position in a crash, the 3LGO lesson (STP-03; the sale of every position in a crash is met and ticked: money-swan-goes-flat)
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
- [x] Pre-flight for a RUNNER box runs its `drives:` check on an export of master, never
      {id: runner-preflight; files: runner:preflight.py, drives:drive_runnerpreflight.py; check: drives:drive_runnerpreflight.py}
- [x] A runner commit may name a RUNNER box id of main's plan beside an O, G or item id
      {id: runner-boxid; files: runner:hooks/boxid.py, drives:drive_boxid.py; check: drives:drive_boxid.py}
- [x] The greenkeeper never re-asks what it landed (O205, coordinator 497 Thu 3 Dec 12:3x): every run on 3 Dec asked 7
      {id: runner-greenkeeper-no-reask; files: runner:greenkeeper.py, drives:drive_greenreask.py; check: drives:drive_greenreask.py}
- [x] The jobs log is never torn, and never read whole (O203): two jobs ending together append to logs/jobs.jsonl
      {id: runner-jobs-log-whole; files: runner:jobrun.py, runner:health.py, drives:drive_jobslog.py; check: drives:drive_jobslog.py}
- [x] A batch never stalls on an approval its members still hold (chat 498, Thu 3 Dec 16:37): BATCH #2845 (#2832 #2830
      {id: runner-batch-behind; files: runner:train.py, drives:drive_batchbehind.py; check: drives:drive_batchbehind.py}
- [x] The tick: the runner opens the PLAN tick pull request for a RUNNER box only when the
      {id: runner-tick; files: runner:rounds.py, drives:drive_runnertick.py; check: drives:drive_runnertick.py}
- [x] More alarms (his Sun 29 Nov 19:0x "add multiple alarms"): a job's `missed` news reaches his Telegram through
      {id: runner-missed-alarm; files: runner:hourly.py, drives:drive_missedalarm.py; check: drives:drive_missedalarm.py}
- [x] Pre-flight prices a head once: a box whose check names a test not collected at that head is red without a
      {id: runner-preflight-once; files: runner:preflight.py, drives:drive_preflightonce.py; check: drives:drive_preflightonce.py}
- [x] A restart keeps a RUNNER run's work as a RUNNER run's (runner ops 404, 29 Nov): runner-preflight-once's run
      {id: runner-leftover-kept; files: runner:procs.py, runner:runnerlane.py, drives:drive_runnerleftover.py; check: drives:drive_runnerleftover.py}
- [x] A start tidies only the folders the runner made (O213, chat 498 16:4x Thu 3 Dec): `procs.leftovers` takes every
      {id: runner-own-folders; files: runner:procs.py, runner:runner.py, drives:drive_ownfolders.py; check: drives:drive_ownfolders.py}
- [x] A go-live sweep is never starved (coordinator 505, Thu 3 Dec): the fix for the dead hourly Telegram (runner
      {id: runner-sweep-room; files: runner:vigil.py, runner:governor.py, drives:drive_sweeproom.py; check: drives:drive_sweeproom.py}
- [x] One session takes its box to landed (his 4 Dec 10:1x, "yes...do this now"; CANON Part C): a lane session waits for
      {id: runner-one-session-landed; files: runner:runner.py, runner:slots.py, runner:runnerlane.py, drives:drive_fastcheck.py; check: drives:drive_fastcheck.py}
- [x] READY comes from the plan (his 4 Dec): an open box naming its files and check, its waits met and its files free of
      {id: runner-ready-from-plan; files: runner:ready.py, drives:drive_readyplan.py, drives:drive_readycallers.py; after: runner-one-session-landed; check: drives:drive_readyplan.py}
- [x] A box handed twice with no new green test is set aside (CANON Part C): recorded as set aside (runner-card-hourly shows
      {id: runner-set-aside; files: runner:outcome.py, drives:drive_setaside.py; check: drives:drive_setaside.py}
- [x] The hourly shows each card (his 4 Dec 10:2x, "how can we monitor this card by card?"): every open or landed-today box
      {id: runner-card-hourly; files: runner:hourly.py, drives:drive_cardhourly.py; check: drives:drive_cardhourly.py}
- [x] No stale worktree is left: a session's %TEMP% worktree is removed at its end and what is left is counted for
      {id: runner-worktree-clean; files: runner:procs.py, drives:drive_worktreeclean.py; after: runner-own-folders; check: drives:drive_worktreeclean.py}

- [x] **The train merges back to back, never a cool-down**
      {id: runner-train-no-wait; files: runner:train.py, drives:drive_approvecarried.py, drives:drive_trainnowait.py; check: drives:drive_trainnowait.py}
- [x] **A chained box starts on its predecessor's green branch**
      {id: runner-stacked-no-carry; files: runner:slots.py, runner:governor.py, runner:runner.py, runner:train.py, drives:drive_stackchain.py; after: runner-review-seconds; check: drives:drive_stackchain.py}
- [x] **His phone hears EPON's gate, any stall and every rehearsal each 30 minutes, in code**
      {id: runner-epon-watch; files: runner:hourly.py, runner:bands.py, runner:jobrun.py, drives:drive_eponwatch.py; check: drives:drive_eponwatch.py}
- [x] **The review is mechanical first; a model reads only money and rungs diffs**
      {id: runner-review-seconds; files: runner:reviewer.py, runner:runner.py, drives:drive_reviewseconds.py, drives:drive_reviewnow.py; after: runner-train-no-wait; check: drives:drive_reviewseconds.py}

- [x] **Every card's steps timed, the slowest named each hour, in code**
      {id: runner-card-steps; files: runner:goals.py, drives:drive_cardsteps.py; check: drives:drive_cardsteps.py}
- [x] **A box never starts on a file another session is writing**
      {id: runner-writers-wait; files: runner:slots.py, drives:drive_writerswait.py; check: drives:drive_writerswait.py}
- [x] **Each lane keeps five cards ahead, never only refilled at none**
      {id: runner-five-ahead; files: runner:actors.py, drives:drive_fiveahead.py; check: drives:drive_fiveahead.py}

## The requirements

The requirements live in `docs/NORTH_STAR.md`, which maps every old id. Here is only where the work
on each of the 237 old ids stands: a step above, the standing practice below, or a decision in
`docs/DECISIONS.md` that dropped or replaced it (`tests/guards/test_requirements.py`).

**Standing, delivered by the canon, the guards, the scenes or code already built:** BT-08
BT-10 BT-15 CODE-01 CODE-02 CODE-03 CODE-05 CODE-06 CODE-07 CODE-08 CODE-09 DQ-02 DQ-06
DQ-07 EMG-06 FIL-03 FIL-06 GOV-01 GOV-02 GOV-04 GOV-05 GOV-06 GOV-10 GOV-14 LAD-02 LAD-04
LAD-07 LAD-12 LIV-06 MIG-02 MSG-08 NS-08 NS-11 NS-12 OPS-08 OPS-09 OPS-12 OPS-14 SIZ-01
SIZ-06 SIZ-11 STP-02 STP-06 STP-08 STP-09 STR-01 STR-02 STR-04 STR-08 STR-16 TRD-02 TRD-04
TRD-07 TRD-08 TRD-13 TRD-15 TST-01 TST-10 TST-12 TST-13 TST-17 TST-19 UNI-02 UNI-04 UNI-06
OPS-11 (no secret in a tracked file: `tests/guards/test_guards.py::test_no_secret_is_committed`) TST-11 (dead and
duplicate code: `tests/guards/test_ratchets.py::test_duplicate_function_bodies_never_rise` and
`::test_unused_definitions_never_rise`, every change), both his Fri 11 Dec 'take all four recommendations'

**Deferred by his Thu 10 Dec ruling ("Yes, build it", `docs/DECISIONS.md`): their boxes left this plan
(git keeps them) until FIRST-LIGHT reads 10 of 10 and the A-GATE 1 of 3; a card for one comes back
only from a red outcome record:** BIC-07 BIC-08 BIC-09 BIC-10 CODE-04 FIL-01 FIL-07 LIV-01 LIV-02
LIV-03 LIV-04 LIV-05 LIV-07 LIV-09 MIG-01 MIG-03 MIG-04 MIG-05 MIG-06 NS-03 NS-07 NS-14
OPS-15 REG-02 REG-04 REG-05 REG-08 REG-09 SIZ-02 SIZ-03 SIZ-08 STP-05 STR-05 STR-07 STR-13 TRD-05
TST-23 UNI-01 (STR-05, a shadow book per strategy, and REG-02, the day's bull, bear or chop label on every trade, come
back as the first cards after FIRST-LIGHT reads 10 of 10, not after the A-GATE: both need history gathered before it, his Fri
11 Dec 'take all four recommendations'). Q4 desk-wide risk (drawdown, correlation, volatility sizing; after FIRST-LIGHT, its box removed 10 Dec 22:4x to pay for paper-one-listing-fault-named). Side-by-side candidates on one paper account (after the A-GATE; its RUNNER box removed 11 Dec 08:2x to pay for money-zoo-ledger-agrees-with-broker). The expected day's gap (money-expected-gap, after money-expected-registered) and SimCity's lost-stop census (money-restop-census, after money-restop): removed 11 Dec 09:2x, each behind an unbuilt box, to pay for paper-conformance-nothing-done-fails and data-store-read-deadline; they return when the box before them lands. The expected day's replay (money-expected-registered, outcome ag): removed 11 Dec 11:2x to pay for paper-conformance-link-drop-skips; it returns with money-expected-gap after the A-GATE's first strategy.

---

## Rules of the plan

Finished session notes and settled history moved from this plan, word for word: `docs/archive/PLAN-HISTORY.md`.

A batch is one session, one lane, one objective, one merge. A batch that adds net lines must name
the scene it advances. No new capability until every scene passes.

Estimates are from size, not measurement, and are re-made after phase 0 and after the
first three sessions of phase 2. Actual against estimate is reported every week.
Checked 20 Nov (MONEY, s4): R-PAPER-35's remainder is still PAPER's files (`desk/goflat.py`, `desk/conformance_parts.py`, `desk/placing.py:248`); R-RUNNER-401 has no R-RUNNER-397 "park one line" file on main to reuse and `desk/book.py` (382 of 400 lines) has no room, so it needs a design card; nothing built.
Checked 21 Nov (MONEY, scribe): R-RUNNER-407 part is on main (#1255, the gate refuses a buy at or under its stop); remains the live price into Order.market and the first stop from the fill (PAPER, R-MONEY-60), then the SimCity scene 'a gap down past the stop'. R-RUNNER-317, 319, 409 built (#1022, #1245, #1279); R-RUNNER-414 book side built (#1272), the prefix at order-id creation and the MSTR rows 6-7 remain.
