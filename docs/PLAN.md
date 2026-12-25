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

<!-- cards: data -->






- [x] The rehearsal data in a file of its own (`tests/scenes/rehearsal.py`)
- [x] The rehearsal data lengthened to about fourteen months, the five rules buying and
- [x] The scenes moved onto the whole fourteen months, each line on its own venue's
      calendar; the six-week window is gone (R-MONEY-2)
- [x] One line the archive refuses is parked, not the whole fetch stopped (`archive.gather`, `store.Refused`)
- [x] The research list: 1,065 tickers with their venue and currency (the four lists
- [x] The research list's daily bars since 2010, fetched and kept through the one store's
- [x] A frozen feed: a week of one bar repeated is dropped and parks a recent line
- [x] A suspension recorded on its line is no gap
- [x] A one-day crash is kept and parks until recorded; only a hundredfold bar is a wrong unit
- [x] Each line's UK tax a fact on the line, from one table of two rates: nil for a fund or
      an exchange-traded product, stamp duty for a UK share; the twenty lines each state nil,






- [x] **Each old-store day the archive replaces is written down with its old and new close, so a repair says what it changed** Root-blocker row 748 (RB-748). The repair must report the old and new close of every day it changed. Today the replacement says only how many days each line had replaced. For EWU that would be about 5,000 days changed with nothing saying which, or by how much.
  Must be true: each day that the archive's bar replaces in place of an old-store row is added to one record kept beside the store, one row per day: line, venue, day, old close, old source, new close. A day the archive lacks, the broker's day and a day already from the archive add no row. A second run adds nothing. No price row is deleted, and the old row is still kept as a correction, as now.
  Seen failing: 24 Dec 2026: the repair of EWU and DBC asked for every changed day's old and new close, and the replacement keeps no such record. Measured on main: 0 rows written down for 2 planted replaced days at 618f27d7a.
  Done when: the test plants two old-store days at 64 and 65 and one archive day, the archive answers 100, 101 and 103, and the record holds exactly two rows, with their old closes, the old source and the new closes. A second run returns nothing and the record still holds two rows.
  {id: data-old-rows-replaced-told-day-by-day; outcome: ag; goal: AG; files: desk/backfill.py, tests/unit/test_backfill.py; evidence: his-2026-12-23; check: tests/unit/test_backfill.py::test_each_old_day_the_archive_replaces_is_kept_in_a_record_with_its_old_and_new_close_and_a_second_run_adds_none}
- [x] **A macro series the desk holds no history of is asked for its whole history once, then only for its newest figures, so the strategies that read it are judged on it** Must be true: the evening collector asks a macro series it holds no figure of for its whole published history in one request, and after that only for its newest figures as now, every figure kept with the moment it was fetched, so no test reads a figure before it was known. Seen failing: 22 Dec 2026: nine of the collector's macro series held only 6 to 32 figures each, because every request asks for the newest five, and 17 strategy cards waited for their history. Done when: the test hands the collector a series of 40 monthly figures, sees all 40 kept after the first run and asked for whole only that once, and sees the second run ask only for the newest. Measured on main: 5 of 40 figures kept after one run at 6516e9194. Part of RB-514.
  {id: data-collector-asks-each-macro-series-whole-once; outcome: ag; goal: AG; files: desk/collector.py, tests/unit/test_collector.py; evidence: his-2026-12-22; check: tests/unit/test_collector.py::test_a_macro_series_held_nowhere_is_asked_for_its_whole_history_once_then_only_its_newest}
- [x] **The broker's still-forming five-minute bar is never kept as ended** (root-blocker row 601)
      {id: data-broker-door-drops-its-forming-bar; outcome: fl; goal: FL; files: desk/live.py, tests/unit/test_live.py; evidence: records-2026-12-22; check: tests/unit/test_live.py::test_a_late_feeds_forming_bar_is_never_kept_as_ended_by_the_clock_alone}
- [x] **The funds the next strategy cards wait for are on the research list, so the store keeps their prices and the cards can be judged**
      {id: data-research-list-holds-the-funds-cards-wait-for; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: his-2026-12-22; check: tests/unit/test_lab_universe.py::test_the_funds_the_waiting_strategy_cards_trade_are_plain_us_research_lines}
- [x] **Twelve more held funds are kept with their dividends added back, so the cards that read total return are judged on it** Root-blocker rows 640 and 517: only twelve funds carry a series with dividends, so the board refuses a card on any other; bills, high yield, inflation bonds, small caps, the Dow, property, corporate bonds, Japan, Europe, total bonds and emerging markets wait.
  Must be true: the evening's dividend fetch asks the archive for the dividend-added history of twelve more held US funds (bills, the two high-yield funds, inflation bonds, small caps, the Dow, property, corporate bonds, Japan, Europe, total bonds and emerging markets) beside the ten it asks now, each kept under its own twin name and never over the price as traded; one the archive refuses is named and the others are kept.
  Seen failing: 22 Dec 2026: the faithful cards' needs list found only twelve funds with a dividend series, and cards on bills and high yield refused for want of one.
  Done when: the test refuses every fetch and sees each of the twelve funds' dividend twins named as refused, proving each was asked; today none of them is asked.
  {id: data-dividend-twins-for-the-funds-cards-read; outcome: ag; goal: AG; after: data-research-list-holds-the-funds-cards-wait-for; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: his-2026-12-22; check: tests/unit/test_lab_universe.py::test_the_funds_cards_read_with_dividends_are_each_asked_for_their_dividend_twin}
- [x] **When every London line's five-minute bars run late together, the keeper says the whole London feed is delayed and names its known cause first** Root-blocker rows 600 and 622: a late feed on every line at once is a delayed market-data feed, not a slow line, and its cure is the Gateway login that holds the price subscriptions. Measured on main: no London feed line written for two lines 12 minutes late at d343dd5ce.
  Must be true: when each London line in the watch reads late at the same reading, the keeper's watch adds one line for London saying its whole feed is delayed, naming first the measured cause of 22 Dec (the paper account's shared market data set to a login without the subscriptions, and the broker's different-address error 162); a London watch with any line on time adds no such line.
  Seen failing: 22 Dec 2026 from 08:43, every London line came 10 to 14 minutes late in every round; the keeper named each line late on its own and nothing named the feed or its cause, so the cause was found by hand at 12:53.
  Done when: the test plants two London lines whose newest bars ended 12 minutes ago and sees a London entry reading late that names the shared market data login and error 162, then makes one line timely and sees no London entry; today no London entry is written.
  {id: data-whole-london-feed-late-named-with-its-cause; outcome: fl; goal: FL; files: desk/keeper.py, tests/unit/test_keeper_park.py; evidence: records-2026-12-22; check: tests/unit/test_keeper_park.py::test_every_london_line_late_together_names_the_whole_feed_delayed_and_its_login_cause}
- [ ] **The nightly roll of the live prices also records that day's market weather, so the weather is kept every trading day and not only when someone runs it by hand** Root-blocker row 753 (RB-753): the weather command (each line's volatility, the market's trend and breadth, advances and declines, the yield curve, credit spread and the fear index) is finished and tested, and nothing runs it, so no weather has been recorded and the regime work has nothing to read.
  Must be true: each nightly roll of the live price store, after its roll, records the market weather of every day not yet recorded, through the weather command's own code, once a day however often it runs; a weather step that fails is told as a failure of the roll's run, never as done, and the roll's own copying is kept.
  Seen failing: 24 Dec 2026: the runner seat making room in the desk found the weather command called by nothing, so no weather row exists for any trading day.
  Done when: the test plants seventy weekdays of the American index fund in the live store and the macro figures the collector keeps, runs the nightly roll, and finds the market weather file holding one row for each day past the trend's fifty; today no weather file is written.
  {id: data-nightly-roll-records-the-weather; outcome: ag; goal: enabler; files: desk/keeper.py, tests/unit/test_keeper_roll.py; evidence: REG-07; check: tests/unit/test_keeper_roll.py::test_the_nightly_roll_records_the_days_market_weather}
- [x] **A stretch repair can be tried first without writing, and a source that answers too few days withdraws nothing** Root-blocker row 763. The repair landed on 24 Dec but has no way to show what it would change before it changes it, and a feed that answers only a few days of a stretch today withdraws every held day it left out, so a silent broker could take years of a line's prices out of the judge's reach.
  Must be true: a trial repair returns every day it would change with its old and new close and every day it would withdraw, and leaves the store exactly as it was; a repair whose source leaves more than five held days of the stretch unanswered is refused by the line's name and changes nothing.
  Seen failing: 25 Dec 2026, SGLN still held 15 false moves of over 25 per cent in 2011, its repair on main unrun because the only way to run it writes at once and withdraws whatever the source leaves out.
  Done when: on ten planted old-store days answered for nine, the trial tells nine changes and one withdrawal and every close still reads as before; answered for two, the repair is refused naming the line and every close still reads as before.
  {id: data-repair-tries-first-and-refuses-a-silent-source; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_a_trial_repair_tells_each_change_and_writes_nothing_and_a_silent_source_withdraws_nothing}
- [x] **Every stretch of a line's daily prices where the old store's adjusted rows sit among traded rows is found, so the repair already built can be run on each** Root-blocker rows 699 and 523. The repair that reads a spliced stretch again from one source is on main and called by nothing, because nothing says which stretches are spliced; the judge still reads them.
  Must be true: for any line, the store names each stretch, first day to last, in which rows from the old desk's stores lie among rows of another source, or end beside a traded row more than a quarter away in price. A line whose old rows join its traded rows with no gap in price, or a line held from one source alone, names none. Nothing is changed by asking.
  Seen failing: 23 and 25 Dec 2026: the history database holds the old store's dividend-adjusted rows interleaved with the archive's on QYLD (about 12 beside about 25, day after day) and beside the broker's on MSFT and JPM, the false jumps of late 1999 the measurement run found, and VLUE and QYLD were named as holding bad bars on 22 Dec; nothing on main finds these stretches.
  Done when: the test plants QYLD with old rows at 12 alternating with archive rows at 25, EWU with old rows at 20 followed by broker rows at 31, and VLUE with old rows at 30 followed by broker rows at 30.10, and the finder names QYLD's stretch from its first to its last old row, EWU's old rows as one stretch, and nothing for VLUE; today there is no finder. Part of RB-748.
  {id: data-spliced-stretches-found-for-the-repair; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_each_stretch_where_the_old_stores_rows_sit_among_traded_rows_is_found_and_a_clean_join_is_not}
- [x] **One command repairs a named line's stretch from the broker's history, showing it first and writing only when told** Root-blocker row 763. No command calls the repair, so SGLN's nineteen archive rows in dollars among its pound rows in 2011 are still read by the judge as false jumps.
  Must be true: the command takes a line the desk polls, a first and a last day, asks the source for that stretch and prints each day it would change with its old and new close; it writes only when told to write; an unknown line is refused by name before anything is asked; an empty answer changes nothing.
  Seen failing: 25 Dec 2026 at 04:15, SGLN held its 15 false moves of over 25 per cent from April to October 2011 though the repair had been merged the day before.
  Done when: on a planted SGLN stretch with three closes in the wrong currency, the plain run prints those three days with both closes and leaves the store as it was; told to write, no day-to-day move over 25 per cent is read back; an unknown line and an empty answer each end with a failure and change nothing.
  {id: data-repair-command-for-a-named-stretch; outcome: ag; goal: AG; after: data-repair-tries-first-and-refuses-a-silent-source; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_the_repair_command_shows_a_stretch_first_and_writes_only_when_told}
- [x] **The history job keeps each line's broker listing where the collector reads units, so a London line's pence close is kept in pounds and never refused** Replaces data-collector-unit-from-every-kept-listing. That box was set aside: it changed the collector's unit step, which the halting-check replay record (another lane's file) fingerprints, so it could never land. The collector's reader is left as it is; the history job, which already asks the broker for every polled line's listing each pass, keeps that listing in the desk's one listings folder instead of its own, so the reader finds it.
  Must be true: a London line's price unit learned by the history job is read by the collector's one reader, so a vendor's close told in pence is kept in pounds; a line with no listing kept anywhere is still refused by name, and a price a hundred times out is still red at the canary, for no step of the canary changes.
  Seen failing: 21 Dec 2026: the real-price replay found that any of the 18 watched London lines, once traded, would turn the canary red and halt all buying the next morning for want of a listing the data folder already held, kept by the history job in a folder the collector never reads; 25 Dec 2026: the box that would have mended it in the collector was set aside, blocked on the replay record.
  Done when: the test runs the history job with the broker listing a London line at one hundredth, hands the collector a vendor close of 5534 pence for it, and sees one price of 55.34 kept with nothing refused; today it is refused as a line whose unit is not known.
  {id: data-history-job-keeps-listings-where-the-collector-reads; outcome: fl; goal: FL; files: desk/history_write.py, tests/unit/test_history_write.py; evidence: his-2026-12-21; check: tests/unit/test_history_write.py::test_a_london_price_is_turned_by_the_listing_the_history_job_kept}
- [x] **A share that leaves the research list keeps its prices and the day it left, so no study is judged on survivors only** Root-blocker row 570: a leaver not kept today is lost for good.
  Must be true: when the night runs on a list that no longer holds a share, its prices stay readable and the first night it was missing is written down once and kept.
  Seen failing: 22 Dec 2026: the data review found a dropped share leaves no mark; the night keeps only the list's size and fingerprint.
  Done when: the test runs the night with two shares, then one, then one again; the leaver still reads all its prices and keeps the second night's day.
  {id: data-research-leavers-kept-with-their-day; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: BT-09; check: tests/unit/test_lab_universe.py::test_a_share_left_out_of_the_research_list_still_reads_and_keeps_the_day_it_left}
- [x] **A line's half spread is measured from bid and ask minutes at the open, the close and over the day, so the ladder's cost comes from a measure** Root-blocker row 649 (RB-649): the spread the ladder charges was never measured.
  Must be true: from a line's minute quotes the desk gives the median half spread and its worst tenth, as a per cent of the middle, for the first and last half hour and the whole session; a crossed quote is refused by line and minute.
  Seen failing: 22 Dec 2026: the true-costs review found no way to turn the broker's quotes into a spread.
  Done when: the test hands one planted London day and reads the three medians and worst tenths exactly, and a crossed quote refused by name.
  {id: data-half-spread-measured-from-quotes; outcome: ag; goal: AG; files: desk/spreads.py, manifest/data.toml, tests/unit/test_spreads.py; evidence: NS-05; check: tests/unit/test_spreads.py::test_a_lines_half_spread_is_measured_at_the_open_the_close_and_the_whole_day}
- [x] **The research list holds the 33 American funds that waiting strategy cards name, so the greenkeeper fills their history into both databases** Root-blocker rows 515, 659 and 660. The country funds, the 2x and inverse funds, the petrol fund and the short Treasuries fund are not on the research list, so nothing fetches them and the cards that read them cannot be judged.
  Must be true: each of the 33 funds is on the research list as an American line in dollars, held once, and no ticker the desk trades or watches gets different facts. The two country funds already held as London listings stay London lines and are not added a second time.
  Seen failing: 22 Dec 2026: the data-needs register counted these funds as not held, with about thirty strategy cards waiting on them. On 25 Dec the research list still holds none of the 33.
  Done when: the test finds every one of the 33 funds on the research list as an American line in dollars; today all 33 are missing. Part of RB-515.
  {id: data-research-list-holds-the-missing-us-funds; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe.py; evidence: his-2026-12-22; check: tests/unit/test_lab_universe.py::test_the_us_funds_the_waiting_cards_name_are_held_once_as_us_lines_in_dollars}
- [ ] **Remove the unused month-end module for other kinds of asset, its test going with it, so the research code has room again (re-cut of set-aside data-delete-uncalled-month-end-kinds)** Root-blocker row 776 (RB-776). The set-aside box ended blocked at a ceiling; this cut adds one short test only and takes the whole module and its own test file out together, so both counts fall.
  Must be true: the month-end kinds module and its manifest entry are gone; the American month-end reader is unchanged; no database row is deleted.
  Seen failing: 25 Dec 2026: the set-aside box ended blocked at a ceiling, and the research code still holds the module that nothing calls.
  Done when: the test finds no month-end kinds module in the research code and no entry for it in the data lane's list; today both are there.
  Deletes: the month-end kinds module's own test file, whole.
  {id: data-month-end-kinds-module-gone; outcome: ag; goal: enabler; files: lab/longrun_kinds.py, manifest/data.toml, tests/unit/test_lab_longrun_kinds.py, tests/unit/test_lab_longrun.py; evidence: his-2026-12-22; check: tests/unit/test_lab_longrun.py::test_no_uncalled_month_end_kinds_module_is_kept}
- [x] **After New York shuts, the five-minute round folds the day's kept minutes instead of asking the broker for every line** Root-blocker row 732 (RB-732): once the close has settled, the round finds no streamed minutes and asks the broker for all nine lines again. Must be true: after the US close, a line's minutes kept today are still read for folding until the next session opens. Seen failing: 23 Dec, after the close the five-minute rounds asked the broker for all nine lines and kept 0 of 9. Done when: the test shows a US line's minute kept at 20:50 is read back at 23:00 the same evening. Deletes: no test.
  {id: data-after-close-round-folds-the-days-minutes; outcome: fl; goal: FL; files: desk/keeper_live.py, tests/unit/test_keeper_live.py; evidence: records-2026-12-23; check: tests/unit/test_keeper_live.py::test_after_the_us_close_the_days_kept_minutes_are_still_read_for_folding}
- [ ] **The greenkeeper's deep pull of intraday history asks the broker as fast as its pacing allows, never four pages a pass** Part of RB-700. Must be true: each greenkeeper pass keeps asking the broker for older five-minute and one-minute pages, line after line, until the broker slows it or the pass's own time ends, so the history fills as fast as the paper link allows, as he ordered on 23 Dec. Seen failing: on 25 Dec the pass stops after a fixed four pages in all however fast the broker answers, so most polled lines get no older page on a pass. Done when: a pass over six polled lines whose broker answers at once asks a page of every one of them.
  {id: data-greenkeeper-deep-pass-paced-not-four-pages; outcome: fl; goal: enabler; files: desk/history_write.py, tests/unit/test_history_write.py; evidence: his-2026-12-23; check: tests/unit/test_history_write.py::test_a_greenkeeper_pass_asks_every_line_a_page_when_the_broker_answers_at_once}
- [x] **A live decision reads only the broker's own intraday prices: a free-archive bar in the fast store is never handed to a round** Part of RB-703. Must be true: the read a desk round decides on gives back only bars the paper broker sent (or bars rolled up from them); a bar from the free archive or any other source sitting in the same store is left out, so a Yahoo price can never become a trade. Seen failing: 25 Dec, the store's one intraday read returns every source's bars alike, so a planted archive bar reaches the round as if it were the broker's. Done when: the test writes broker bars and one archive bar for other moments, and the broker-only read returns the broker's bars alone while the plain read still returns all.
  {id: data-live-read-takes-the-brokers-bars-alone; outcome: fl; goal: FL; files: desk/bars_read.py, desk/bars.py, tests/unit/test_bars.py; evidence: his-2026-12-23; check: tests/unit/test_bars.py::test_the_live_read_gives_the_brokers_bars_alone_and_never_an_archive_bar}
- [x] **The hourly data table counts, for each database, the days its daily prices hold in the wrong unit, so a pence-for-pounds day kept in either database is told with its line and day, goal none** Part of RB-703. Must be true: the hourly table the greenkeeper prints says, for the long database and the short one alike, how many held days the store's own checks judge to be in the wrong unit, and names the first line and day, so the nightly re-check he ordered tells the count and its goal of none can be seen. Seen failing: 25 Dec 2026, a pence day planted in a database's daily prices is found by the store's checks, yet the table tells only freshness, faults and gaps and no count of wrong units at all. Done when: the test plants one day a hundredfold under its neighbours and sees the table say one wrong unit with that line and day, and a clean database say none.
  {id: data-hourly-table-counts-wrong-unit-days; outcome: ag; goal: AG; files: desk/quality.py, tests/unit/test_quality.py; evidence: his-2026-12-23; check: tests/unit/test_quality.py::test_the_hourly_table_counts_each_databases_wrong_unit_days_and_names_the_first}
- [ ] **The repair mends a London fund's days kept in dollars from the pound rate, not from silence** root-blocker row 839 (RB-839). URGENT: SGLN's 15 false jumps stand in the history the A-GATE judges, and the one command built to mend them refuses.
  Must be true: when the broker holds no bar on a day the old store priced in dollars, and that day's kept close is the broker's neighbouring close times the day's pound rate, the repair names it a wrong-currency day and withdraws it with that reason, its old row kept; such days are not counted as silent, and a day that does not fit the rate is still silent and refused by name over the limit, which stays as it is.
  Seen failing: 25 Dec 17:22, a dry repair of SGLN from 1 April to 31 October 2011 refused 19 days as unanswered and wrote nothing; the broker holds no bar on exactly those 19 dollar days.
  Done when: the test shows a stretch of seven dollar days among broker days named as wrong-currency and withdrawn, the one day that fits no rate named unavailable, and the repair landing rather than refusing.
  {id: data-repair-names-dollar-days-by-the-pound-rate; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: his-2026-12-23; check: tests/unit/test_store_repair.py::test_a_london_day_kept_in_dollars_that_the_broker_lacks_is_withdrawn_by_the_pound_rate_not_as_silence}
- [x] **The repair command mends a London fund's days held in dollars from the day's dollar rate, so SGLN's 19 false jumps of 2011 go without raising the limit on silent days** root-blocker row 839 (RB-839). Must be true: when the broker holds no bar for a day of a pound line whose stored close stands from its neighbours by that day's dollar rate, the repair names it a wrong-currency day and turns it into pounds at the stored rate, the old row kept, and does not count it against the limit on silent days; a silent day that does not fit the rate is still refused by name. Seen failing: 25 Dec 2026, a dry run over SGLN from April to October 2011 refused all 19 dollar days as unanswered and wrote nothing. Done when: the test holds six dollar days among pound days the broker answers, and the repair turns each into pounds at its day's rate rather than refusing them as unanswered.
  {id: data-repair-mends-dollar-days-at-the-days-rate; outcome: ag; goal: AG; files: desk/store_repair.py, tests/unit/test_store_repair.py; evidence: job-greenkeeper; check: tests/unit/test_store_repair.py::test_a_pound_line_day_held_in_dollars_is_turned_into_pounds_at_its_rate}

## Phase 2 — the money path, in simulation

- [x] One strategy template; the five frozen daily strategies (his choice: five textbook
- [x] Sizing from one capital number; stops set at entry; a leveraged line sized by what
- [x] **Scenes 2 to 7 pass in simulation**

### The money lane's book — scenes 4 to 7, in order


<!-- cards: money -->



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

- [x] **A SimCity day costs the same however many days lie behind it, in the rules' replays too**
      {id: money-replay-copy-flat; files: desk/strategy.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_keeping_a_rule_for_tomorrow_costs_the_same_whatever_the_days_behind}
- [x] The pretend broker: fills at the day's prices, rejects, partial fills, disconnection,
- [x] The send path: every order through the one gate, sent once however often the desk
- [x] The book built from the broker: what is held and what is left, so the gate enforces
- [x] The day run: decisions dated that day only, a rule's position read from the book,
- [x] Reconciliation, before every order: the desk's book against the broker's positions
- [x] One rule for "is the book the broker's?", for the pretend broker and the paper account
- [x] Any broker behind the send path and the day run, not the pretend one by name, giving










- [x] **A strategy is kept for the next day without deep-copying its memory, so every simulated day, night run and builder's test run is quicker, and a day's work still does not grow**
      {id: money-rules-kept-without-deep-copy-recut; files: desk/strategy.py, desk/strategy_parts.py, desk/orders.py, desk/book_fills.py, desk/day_parts.py, tests/unit/test_strategy.py; check: tests/unit/test_strategy.py::test_keeping_a_rule_for_tomorrow_deep_copies_nothing_and_answers_as_one_worked_afresh}

- [ ] **His 3x funds' own dips decide where their stops sit: after a gap up, sell half and trail the rest under the highest high by the fund's measured normal dip** (his Mon 21 Dec 2026 order, on his 3x funds).
      Must be true: from a fund's stored 1-minute bars of its last 20 sessions, its normal dip is the 80th percentile of the fall from each session's first-half-hour high to its later low, as a share of that high; a gap up is an open 5% or more over the last close; after one the guidance is sell half now and trail the rest under the highest high since the gap's open by one normal dip, the stop only ever rising; a stop nearer the price than one normal dip is named TOO TIGHT; a holding with no pending stop is named UNPROTECTED. A 2 ATR chandelier is not used: on his 3x funds it sits far too deep under the high.
      Seen failing: 21 Dec, on his 3x funds: stops nearer the price than the funds' own normal dip were hit by dips that came back within minutes, and one holding was left with no stop.
      Done when: planted 1-minute sessions give the 80th-percentile dip exactly; a planted gap day gives the sell-half line with its trailing stop; a lower high never lowers the stop; a stop nearer than the dip is TOO TIGHT and a holding with no stop is UNPROTECTED. Model: sonnet. Part of RB-610.
      {id: money-t212-guide-dips-gap-chandelier; waits: 2026-12-24; outcome: fl; goal: enabler; evidence: his-2026-12-21; files: desk/t212_guide.py, tests/unit/test_t212_guide.py, manifest/money.toml; check: tests/unit/test_t212_guide.py::test_a_gap_up_says_sell_half_and_trail_the_rest_under_the_high_by_the_funds_own_measured_dip}
- [ ] **His Trading 212 watch sends that guidance to Telegram: sell half on a gap up, raise the trailing stop, a stop too tight, a holding with no stop** (his Mon 21 Dec 2026: "please raise a card to track this behaviour and provide telegram messages as guidance"). The watch already tells each fill, stop, take-profit and RSI/CCI crossing through the one sender; this adds that guidance and reads his pending orders by one more read-only request, still no order path.
      Must be true: each guidance state is one Telegram when it is new and none again until it clears (the watch's own rule); a trailing stop raised by 1% or more is a new state each time; a holding with no pending stop is told UNPROTECTED at the first look after its stop goes; the client still sends only GETs.
      Seen failing: 21 Dec, on his 3x funds: a holding stood with its stop cancelled and no message said so, and none told him to sell half at the gap.
      Done when: a planted account with a gap-up holding sends the sell-half message once and not at the next look; one whose stop is cancelled sends UNPROTECTED once; a raised high sends one raise-the-stop message. Model: sonnet. Part of RB-610.
      {id: money-t212-guide-in-the-watch; waits: 2026-12-24; after: money-t212-guide-dips-gap-chandelier; outcome: fl; goal: enabler; evidence: his-2026-12-21; files: desk/t212.py, desk/t212_watch.py, tests/unit/test_t212.py, tests/unit/test_t212_watch.py; check: tests/unit/test_t212_watch.py::test_a_gap_up_holding_is_told_sell_half_once_and_a_holding_with_no_stop_is_told_unprotected}
- [x] **The five buy one share a line from his 22 Dec ruling on, and the replay of their buys reads the same rule** (root-blocker row 633)
      {id: money-five-buy-one-share-from-his-ruling; outcome: fl; goal: FL; files: desk/orders.py, desk/day.py, desk/simcity_fills.py, tests/unit/test_day.py, tests/unit/test_orders.py; evidence: his-2026-12-22; check: tests/unit/test_day.py::test_a_buy_of_the_five_decided_since_his_ruling_is_one_share_and_one_before_is_sized_by_room}
- [x] **The nightly fills replay sizes each desk buy at the live price the desk kept for it, and names a buy with no kept price as not judged, never as a wrong size** (root-blocker row 751) (root-blocker row 273)
      {id: money-replay-command-reads-the-kept-live-price; outcome: fl; goal: FL; files: desk/simcity_fills.py, desk/book_parts2.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_the_command_sizes_each_desk_buy_at_the_live_price_its_size_row_kept}
- [x] **The nightly fills replay sizes each old buy at the live price its shares were counted at** Root-blocker row 751: the replay sizes every buy at its close, never at the live price its size row keeps. Mend the replay, never the record.
      Must be true: each buy replays at its kept live price; one with none kept is named not judged, never a wrong size.
      Seen failing: 23 Dec, the ISF buy of 3 Dec replayed 187 shares where 186 were kept.
      Done when: over a lived ledger the command is clean, names a buy whose kept price is doubled, and names one with no size row not judged.
      {id: money-replay-counted-price-from-its-size-row; outcome: fl; goal: FL; files: desk/simcity_fills.py, desk/book_parts2.py, tests/unit/test_simcity_fills.py; evidence: job-fills-replay; check: tests/unit/test_simcity_fills.py::test_the_command_replays_each_buy_at_the_live_price_its_size_row_kept_and_names_one_with_none}
- [x] **A buy that follows a buy-back past flat is named in the fills replay, never a crash** SimCity's replay of real fills is how a paper day's trades are proven faithful; a crash there proves no line at all.
      Must be true: when a buy-back bought more than the line was short and the same side then buys, the replay finishes and names that buy's shares as wrong.
      Seen failing: read on main 22 Dec by the chat seat's review of the replay, root-blocker row 466 (1), reproduced 25 Dec: the count has no opening buy for those shares and stops with a missing-key error.
      Done when: the test shows the buy-back's size and the later buy's shares each named once, and no error.
      {id: money-fills-buy-after-overbuyback-named; outcome: fl; goal: FL; files: desk/simcity_fills.py, tests/unit/test_simcity_fills.py; evidence: his-2026-12-22; check: tests/unit/test_simcity_fills.py::test_a_buy_after_a_buy_back_past_flat_is_named_never_a_crash}
- [x] **A SimCity world whose desk was halted by a gap past the loss limit has that halt lifted by its own operator after the day, so later one-line tests are judged on a desk that may trade** (root-blocker row 759)
      {id: money-simcity-operator-lifts-a-gap-halt; outcome: fl; goal: FL; files: desk/simcity_world.py, tests/unit/test_simcity_morning.py; evidence: job-deep-2026-12-24; check: tests/unit/test_simcity_morning.py::test_a_gap_halt_in_a_world_is_lifted_by_its_operator_after_the_day}
- [x] **A paper book a quarter below its highest point raises go flat, so every holding is sold** Replaces money-whole-book-sold-at-a-fifth-down. Its premise was right that nothing sells the book: the level of a quarter, his 22 Dec, is known on main but no step asks it, so a book past it keeps its holdings. Must be true: when the day's records show the book a quarter or more of its capital below its highest point, the desk raises its go-flat flag in its own folder and tells him once, so the next step halts buying and sells every line; a book a pound short of the quarter raises nothing. Seen failing: read on main 25 Dec, the quarter's level is asked only by its own test and no running step. Done when: the test shows the flag raised and him told at a quarter down, and no flag at a pound less.
  {id: money-book-a-quarter-down-goes-flat; outcome: fl; goal: FL; files: desk/day_told.py, tests/unit/test_day_standing.py; evidence: his-2026-12-22; check: tests/unit/test_day_standing.py::test_a_book_a_quarter_below_its_high_raises_go_flat_and_a_pound_less_does_not}
- [x] **URGENT: a night on which the desk rightly called a gap halt is owed again, never judged as a broken promise of one line's stops or prices** (root-blocker row 764: SimCity must be green before Mon 28 Dec 14:30; world 74, 28 Jan 2020, a stop sold past the loss limit, the desk rightly halted buying and the judge blamed it).
      Must be true: on a night of the one-line stops or one-line prices incident, when the desk called a new gap halt while that day was lived, the night stays owed, neither kept nor broken, as a line sold whole already is; a new halt of any other caller that day still breaks the promise; a new halt is told by the kept halts before and after the day, never by its date.
      Seen failing: 25 Dec, the deep SimCity run on 4a34206c7, world 74 broke the stops promise and the no-bar promise on the day a rightful gap halt stopped three buys.
      Done when: planted nights on which a gap halt is called are judged on none, and planted nights on which an operator halt is called are each judged broken.
      {id: money-simcity-gap-halt-night-owed; outcome: fl; goal: FL; evidence: job-deep; files: desk/incidents/one_line_stops.py, desk/incidents/one_line_prices.py, tests/unit/test_simcity_incidents.py; check: tests/unit/test_simcity_incidents.py::test_a_night_the_desk_called_a_gap_halt_on_is_owed_and_one_of_another_halt_is_broken}
- [x] **A book a quarter below its highest raises go flat by itself, so the whole book is sold** His 22 Dec ruling sets the whole-book sale at a 25% fall; the level is written but no step of the day ever asks it. Must be true: when the paper book stands a quarter of its capital below its highest point, the day raises the go-flat flag itself, so buying halts and every held line is sold, and he is told the sale was called; a smaller fall raises nothing. Seen failing: 25 Dec, the sale level has no caller anywhere in the desk, so a 25% fall would sell nothing. Done when: the test plants a fall past the sale level and sees the flag raised and the sale told, and a 20% fall leaves no flag. Measured on main: no step calls the 25% sale level (0 callers) at 9b826d4bd.
  {id: money-quarter-fall-raises-go-flat; outcome: fl; goal: FL; files: desk/day_told.py, tests/unit/test_day_told.py; evidence: his-2026-12-22; check: tests/unit/test_day_told.py::test_a_book_a_quarter_below_its_high_raises_go_flat_and_a_fifth_does_not}
- [x] **A SimCity night is set beside only the nights whose worlds were dealt the same way, and an alarm already standing is never cleared by a change of dealing** Root-blocker row 765: since faults were dealt anew on 24 Dec, seeds 40 to 79 are no longer the worlds they were, so their counts rose with nothing wrong and stay red; the record keeps seeds but not how they were dealt. Must be true: each night's record keeps a mark of how its worlds were dealt; counts are compared only between nights of one mark, so a true doubling under one mark is still red; an alarm a red night left standing still stands on a night of a new mark until its count falls. Seen failing: deep runs of 24 and 25 Dec red on four counts that first rose when the dealing changed (all book-apart days fell, 244 to 221). Done when: the test shows a doubled count red beside a night of the same mark and not beside one of another mark, and a standing alarm still red on a night of a new mark.
  {id: money-simcity-night-compared-only-under-one-dealing; outcome: fl; goal: FL; files: desk/simcity_night.py, desk/simcity.py, tests/unit/test_simcity_night.py; evidence: job-deep-2026-12-24; check: tests/unit/test_simcity_night.py::test_a_night_is_compared_only_with_nights_dealt_the_same_way_and_a_standing_alarm_outlives_a_new_dealing}
- [x] **Delete the unused strategy decision wrappers, to make room for the SimCity gap-halt and data-repair cards** root-blocker row 767: the desk folder is 46 lines under its ceiling, under the 50 a card needs, and the ceiling never moves; these wrappers free about 97 lines. Must be true: no module-level decision wrapper that only tests call stays in the nine library strategies; every rule, its library row and its tests stay, the tests calling the rule itself; the breadth-thrust strategy is untouched. Seen failing: 25 Dec, two SimCity and data cards waited for room under the desk ceiling. Done when: the test shows none of these wrappers is still defined and every rule test passes. Deletes: no test
  {id: money-delete-unused-strategy-decision-wrappers; outcome: fl; goal: enabler; files: desk/eponymous_bollinger_squeeze.py, desk/eponymous_breakouts.py, desk/eponymous_clenow_momentum.py, desk/eponymous_connors.py, desk/eponymous_connors_three_day_high_low.py, desk/eponymous_faber_tactical.py, desk/eponymous_keltner_channel_trend.py, desk/eponymous_raschke_swing.py, desk/eponymous_williams_r.py, tests/unit/test_eponymous_bands.py, tests/unit/test_eponymous_bollinger_squeeze.py, tests/unit/test_eponymous_connors.py, tests/unit/test_eponymous_connors_three_day_high_low.py, tests/unit/test_eponymous_faber_tactical.py, tests/unit/test_eponymous_keltner_channel_trend.py, tests/unit/test_eponymous_williams_r.py; evidence: his-2026-12-25; check: tests/unit/test_eponymous_bands.py::test_no_library_strategy_keeps_a_decision_wrapper_only_tests_call}
- [x] **Every SimCity incident is lived by a night, or says why it cannot be** Root-blocker row 768: three incidents are tried by their own unit test alone, so their promises never meet a night's worlds. Must be true: each incident in the incidents folder is drawn on nights, or carries its written reason why not, and a new one listed nowhere is named by a failing test. Seen failing: 25 Dec, read on main, the outside, dropped and one-line store incidents are drawn by no night and excused nowhere. Done when: the test names no incident that is neither drawn nor excused.
  {id: money-simcity-every-incident-drawn-or-excused; outcome: fl; goal: FL; files: desk/incidents/__init__.py, desk/incidents/outside.py, desk/incidents/dropped.py, desk/incidents/one_line_store.py, tests/unit/test_simcity_incidents.py; evidence: job-deep-2026-12-24; check: tests/unit/test_simcity_incidents.py::test_every_incident_module_is_drawn_by_the_registry_or_says_why_it_cannot_be}
- [x] **A SimCity night's dealing mark changes when the tradable lines change, so a re-dealt world is never set beside its old self** Root-blocker row 769, part one. Must be true: the mark a night keeps for how its worlds were dealt is made from its seeds and from the set of lines it may trade, so adding or removing a tradable line gives a new mark and the same lines give the same mark whatever their order; nights of different marks are never set beside each other. Seen failing: 22 Dec, four more funds made tradable re-dealt every world, worlds 44, 46 and 48 went from 26, 70 and 70 round trips to 73, 25 and 18 on the same prices, and the deep runs of 24 and 25 Dec stood red on counts that rose only because of it. Done when: the test shows two nights of the same seeds but one more tradable line carry different marks, the same lines in another order the same mark, and a doubled count is not compared across the two marks.
  {id: money-simcity-mark-changes-with-tradable-lines; after: money-simcity-night-compared-only-under-one-dealing; outcome: fl; goal: FL; files: desk/simcity_night.py, desk/simcity.py, tests/unit/test_simcity_night.py; evidence: job-deep; check: tests/unit/test_simcity_night.py::test_a_nights_dealing_mark_changes_when_its_tradable_lines_change}
- [x] **A five-times fund is never bought while its market swings 15 per cent a year or more** His 22 Dec ruling lets five-times funds trade only when the trend is clear and the market calm: one of its conditions is that the market's 20-day swing is under 15 per cent a year, since at 25 per cent a year five times loses about a quarter. No limit of the desk asks it. Measured on main: a five-times buy at a 25 per cent swing is refused by nothing, at c69f8c0a2.
      Must be true: a buy of a line at five times its market is refused, in words naming its swing and the limit, when its market's last twenty days swing 15 per cent a year or more; a three-times line at the same swing and a five-times line at 10 per cent are not refused by it.
      Seen failing: 22 Dec, his ruling's five-times conditions found no limit in the desk that refuses a five-times buy at any swing.
      Done when: the test shows a five-times buy refused at a 25 per cent swing, and neither a three-times buy at 25 per cent nor a five-times buy at 10 per cent refused.
  {id: money-five-times-refused-on-a-wild-market; outcome: fl; goal: FL; files: desk/risk.py, tests/unit/test_risk.py; evidence: his-2026-12-22; check: tests/unit/test_risk.py::test_a_five_times_buy_is_refused_when_its_market_swings_fifteen_per_cent_a_year_or_more}
- [x] **The one gate refuses a fourth buy of a line in one day** Root-blocker row 789 (RB-789): the limit of three buys a line a day exists and nothing calls it, while the canon says every order passes the order-rate limits. Must be true: a buy of a line already bought three times that day is refused at the one pre-trade gate, naming the line and the limit; a sale is never refused by it. Seen failing: 25 Dec, by reading main, no caller of the buys-a-day limit in the desk or the lab. Done when: the gate, handed the day's fills, refuses a fourth buy order of the line and lets a third through and a sale through.
  {id: money-gate-refuses-a-fourth-buy-a-day; outcome: fl; goal: FL; files: desk/orders.py, tests/unit/test_orders.py; evidence: his-2026-12-25; check: tests/unit/test_orders.py::test_the_gate_refuses_a_fourth_buy_of_a_line_in_one_day}
- [x] **Each day a SimCity book stands apart from the broker's is judged by itself, so a day after a fault with no fault of its own is an alarm by world, day and line** Root-blocker row 772 (RB-772), the second part of root-blocker row 769. Today the name of a fault is carried on to every apart day after it, so a book left apart for sessions after one fault is excused under that fault's name and turns red only when its count rises over an older night's; the seeds of the second forty worlds stand red on such counts that no night of their own can clear.
      Must be true: a day the book is apart is explained only by a fault planted that day, on that line where the fault names one; the next session is square unless a further planted fault held it open; every other apart day is red that night by itself, naming its world, its day and its lines, whatever the dealing of the nights before; a day so explained is counted under its fault as now; a true doubling of a fault's count under one dealing is still red.
      Seen failing: the deep nights of 24 and 25 Dec stood red on doubled counts of the book apart after a disconnect and after a line whose prices fail, counts that carried later apart days under the first day's fault.
      Done when: the test shows a world still apart the session after a disconnect, with no fault of its own that day, said red naming world 3, that day and its line; the disconnect counted only on the days it was planted; and a world square the session after its disconnect says nothing.
      {id: money-simcity-apart-day-judged-by-itself; after: money-simcity-mark-changes-with-tradable-lines; outcome: fl; goal: FL; files: desk/simcity.py, desk/simcity_world.py, tests/unit/test_simcity_night.py; evidence: job-deep; check: tests/unit/test_simcity_night.py::test_a_book_apart_the_session_after_its_fault_with_none_of_its_own_is_red_by_world_day_and_line}
- [ ] **His Trading 212 stop is named too tight when it sits nearer the price than the fund's own normal dip, and a holding with no stop is named unprotected** Re-cuts money-t212-guide-dips-gap-chandelier, set aside because the new file it named never existed: the fund's normal dip and the gap up are already measured in the file this lane owns, so only the judgement of his stop is missing. Must be true: given the price, his resting stop and the fund's measured normal dip as a share of the price, a stop nearer the price than one normal dip is named TOO TIGHT, no stop at all is named UNPROTECTED, and a stop at least one dip away is named nothing. Seen failing: 21 Dec, on his 3x funds, stops nearer than the funds' own dip were hit by dips that came back within minutes, and one holding had no stop. Done when: the test shows a stop 1 per cent under the price with a 2 per cent dip told TOO TIGHT, no stop told UNPROTECTED, and a stop 5 per cent under told nothing. Part of RB-610.
  {id: money-t212-stop-too-tight-or-unprotected; outcome: fl; goal: enabler; files: desk/t212_dip.py, tests/unit/test_t212_dip.py; evidence: his-2026-12-21; check: tests/unit/test_t212_dip.py::test_a_stop_nearer_than_the_normal_dip_is_too_tight_and_none_is_unprotected}
- [ ] **Each strategy's measured paper fill cost is judged against the A-GATE's limit: at most 1.25 times the cost model, else told over; too few fills is unjudged, never a pass** (the A-GATE's fourth condition reads this figure; the nightly measure gives a gap but no verdict). Part of RB-794.
      Must be true: each strategy's sentence from the nightly fill measure ends within or over the A-GATE's limit of 1.25 times the model's charge, and a strategy with too few fills is named unjudged.
      Seen failing: 25 Dec, the by-strategy measure landed giving each strategy a gap and no verdict, so the A-GATE's cost condition has nothing to read.
      Done when: planted fills at the market's price read within the limit, fills a whole per cent dear read over it, and a strategy under the least count reads unjudged. Model: sonnet.
      {id: money-slippage-judged-at-g2s-limit; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/slippage.py, tests/unit/test_lab_slippage.py; check: tests/unit/test_lab_slippage.py::test_each_strategys_slip_is_judged_against_the_a_gates_limit_of_one_and_a_quarter_times_the_model}
- [ ] **SimCity still lives every scenario in a world whose desk trades quietly, so the five can run faithfully without turning the fourteen months red** Re-cuts the premise of the set-aside box money-five-run-faithfully-scene-seven-whole, whose run ended blocked: its own restore session measured that the faithful five make 13 round trips in world 7 where main makes 55, the seeded morning draws shift, and 11 scenarios never happen, so the fourteen-month tests go red by chance and not for a broken desk; changing the seed would be a relabel. Root-blocker row 539 (RB-539).
      Must be true: on each morning fit for a scenario the one-in-eight draw is still made, so a world whose draws already carry every scenario lives exactly as before; once the sessions left can no longer carry the scenarios still owed, a scenario is done on every fit morning whatever the draw; the test that a scenario never done is named lives a world too short to hold them all, keeping every assertion it has.
      Seen failing: 25 Dec, world 7 of the fourteen months with the five run faithfully: 32 of 43 scenarios done and 11 never happened, among them the kill switch drill and the broker that fills nothing, on 287 fit days where main has 289.
      Done when: the test shows, over forty seeds, that with a million sessions left and one scenario owed the morning is decided by the one-in-eight draw alone and the later draws are unmoved, and that with as many sessions left as scenarios owed every morning has one done, its draws still made.
      {id: money-simcity-every-scenario-owed; after: money-simcity-apart-day-judged-by-itself; outcome: fl; goal: FL; files: desk/simcity.py, tests/unit/test_simcity.py; evidence: his-2026-12-22; check: tests/unit/test_simcity.py::test_a_quiet_desk_is_owed_every_scenario_before_its_sessions_run_out_and_a_busy_one_draws_as_before}
- [x] **What each strategy's real paper fills cost against the cost model, strategy by strategy, and a strategy with too few fills says so, never a pass** Part of RB-794. The A-GATE's cost condition reads measured costs at most 1.25 times the model per strategy; today the measure is by line only, so no strategy's figure exists to judge.
      Must be true: the fills measured against the market at their moment are grouped by the strategy that sent each order, each strategy given its fills, its measured cost, the model's charge and the gap; a strategy under the least count of fills reads too few fills and gives no gap, so it can never be taken as a pass.
      Seen failing: 25 Dec 2026, the measure groups fills by line alone, so two strategies trading one line share one figure and none has its own.
      Done when: planted fills of two strategies on one line give each strategy its own measured cost beside the model, and a strategy with one fill reads too few fills with no gap.
      {id: money-slippage-by-strategy-too-few-said; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/slippage.py, tests/unit/test_lab_slippage.py; check: tests/unit/test_lab_slippage.py::test_each_strategy_has_its_own_slip_and_too_few_fills_say_so}
- [x] **His Trading 212 stop sits twice the fund's daily range under its recent highest close, or at its lowest low of the last five days, whichever is nearer the price** URGENT: his words of 23 Dec, the suggested stops are far too wide on his 3x funds, so his guidance tells him to risk two to three times what he means to. Part of RB-714 (its pounds-at-risk part stays open) and Part of RB-774 (the MONEY triage list's fourth item).
      Must be true: the agreed stop of each holding he has on Trading 212 is the nearer to the price of two levels, twice the fund's daily average range under its highest close of recent days, and the lowest low of its last five days; the take-profits and the shares to sell follow from that stop as they do today.
      Seen failing: 23 Dec, he read a suggested stop of 198p on 5SPY at 267p and 566p on 3ANT at 1027p, both far wider than any ordinary day's move.
      Done when: on two planted funds, one where the five-day low is the nearer and one where the range under the high close is, the stop the desk reads is that nearer level and never the old one far under the last swing low.
      {id: money-t212-stop-nearer-of-range-and-five-day-low; outcome: fl; goal: enabler; evidence: his-2026-12-23; files: desk/t212_track.py, tests/unit/test_t212_track.py; check: tests/unit/test_t212_track.py::test_his_stop_is_the_nearer_of_two_ranges_under_the_high_close_and_the_five_day_low}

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

<!-- cards: paper -->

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


- [x] The read-only check of the paper account's positions and open orders against the
- [x] Each of the twenty lines as the broker lists it, read-only: its number there, its










- [x] **The desk's book comes back whole from its newest copy on an empty machine**
      {id: paper-book-back-from-copy; files: desk/records_kept.py, tests/unit/test_records_kept.py; check: tests/unit/test_records_kept.py::test_an_empty_machine_given_the_newest_copy_answers_the_same_holdings_cash_and_stops}
- [x] **His hourly line never says no order test was begun on a day whose three runs are already made**
      {id: paper-order-test-alarm-reads-the-days-cap; outcome: fl; goal: enabler; files: desk/conformance_tape.py, tests/unit/test_conformance_roll_call_cap.py; evidence: his-2026-12-22; check: tests/unit/test_conformance_roll_call_cap.py::test_three_runs_made_today_that_left_no_step_raise_no_fault_of_none_begun}
- [x] **The order test proves at the paper broker that a stop gone missing under a held share is put back by the desk's own recovery** (root-blocker row 683)
      {id: paper-order-test-sees-a-missing-stop-put-back; outcome: fl; goal: FL; files: desk/conformance_parts.py, desk/conformance.py, tests/unit/test_conformance_restored.py; evidence: his-2026-12-19; check: tests/unit/test_conformance_restored.py::test_a_stop_cancelled_under_a_held_share_is_put_back_by_the_desks_own_recovery}
- [x] **The rehearsal beside a held account lives one day, and each other way it can leave that account is judged by the rehearsal's own ending, so its test file runs in seconds**
      {id: paper-held-account-rehearsal-lives-one-day; outcome: fl; goal: enabler; files: tests/unit/test_command_rehearsal.py, tests/unit/test_command.py; evidence: his-2026-12-22; check: tests/unit/test_command_rehearsal.py::test_the_held_account_rehearsal_lives_one_day_and_its_ending_judges_the_rest}
- [x] **The commit a day trades on stays on the desk's record and never reaches his phone as a bare code** (root-blocker row 705)
      {id: paper-commit-kept-never-told-bare; outcome: fl; goal: enabler; files: desk/command.py, desk/running_say.py, tests/unit/test_running_say_commit.py; evidence: his-2026-12-23; check: tests/unit/test_running_say_commit.py::test_the_commit_a_day_trades_on_is_kept_on_the_record_and_never_told_to_him_as_a_bare_code}
- [x] **The rehearsal's one whole day of five-minute steps stands alone in its test, so no rehearsal test runs past the time limit** His 20 Dec ruling that a small test takes seconds and a large one is lived once. The box that was to live the whole day once is ticked, yet its test lives the whole day and then four more half-hour days in the same test, and the check that was to catch this passes any test that merely mentions half-hour steps somewhere in its text (failure pattern 1, a word anywhere excusing the whole). The held-account test is another box's; this is the whole-day test alone. Measured on main: the whole-day test 245 s alone, over the 200 s limit and red, about 0.77 s a step over 335 steps, at 865937f4. Must be true: exactly one rehearsal test lives a whole day of five-minute steps, and it makes that one run and nothing else; every other case it held lives half-hour steps in a test of its own, each case's assertions unchanged; the old word check in the brief file gives way to this one. Seen failing: 25 Dec on this PC, the whole-day rehearsal test failed the unit time limit at 245 s, holding nine runs after its whole day began. Done when: the test finds one whole-day rehearsal test making a single run, every other lived rehearsal test on half-hour steps before its first run, and the moved cases passing.
      {id: paper-rehearsal-whole-day-run-alone; outcome: fl; goal: enabler; files: tests/unit/test_command_rehearsal.py, tests/unit/test_command_rehearsal_brief.py; evidence: his-2026-12-20; check: tests/unit/test_command_rehearsal_brief.py::test_the_one_whole_day_run_stands_alone_and_every_other_case_lives_half_hour_steps}
- [x] **Go flat names every held line and finishes its step when one sale's place goes silent and pulls the kill switch** A re-cut of the set-aside box paper-goflat-silent-place-names-every-line: that box was refused because its red run passed through the send path's own file, which this lane does not own; the fault is that go flat lets the send path's alarm out, so the cure is go flat's alone (his yes of 19 Dec to go flat proven end to end; one line never stops the desk). Replaces paper-goflat-silent-place-names-every-line. Must be true: on a go-flat step where one sale's place goes silent at the broker, buying stays halted, the kill switch stays on, that line is named as possibly sent, every other held line is named with why it was not sold, no sale goes twice or past the switch, and go flat returns so the rest of the step goes on. Seen failing: 25 Dec, on main, three held London lines with the flag set: the first sale's place goes silent, the kill switch is pulled and its alarm leaves go flat, so nothing is said of the other two lines and the step's later duties are skipped. Done when: the test plants that step and sees go flat return, each of the three lines named, the silent one as possibly sent, buying halted, the kill switch on, and exactly one sale sent.
  {id: paper-goflat-keeps-the-send-paths-alarm; outcome: fl; goal: FL; files: desk/goflat.py, tests/unit/test_goflat_silent_place.py; evidence: his-2026-12-19; check: tests/unit/test_goflat_silent_place.py::test_go_flat_names_every_line_when_one_sales_place_goes_silent_and_the_step_goes_on}
- [x] **No order test begins too late to finish before its market closes, so a half day's early close never leaves its shares held overnight** Root-blocker row 596 (half days, NORTH_STAR line D5) and his 18 Dec words on conformance leftovers: the order test's shares left at the broker beside the desk's book cost the paper days of 15 and 16 Dec. Must be true: an order test begins only while the time left before its market's close is at least its longest run (half an hour), on a half day as on any other; inside that last half hour it sends nothing, says plainly that the close is too near, and that is all well. Seen failing: on main today (25 Dec), on Thursday 31 Dec a London order test may begin at 12:10 with London closing at 12:30, and on Thursday 24 Dec a New York one at 17:45 with New York closing at 18:00; a run takes up to thirty minutes, so its sale and clear-up would meet a shut market and leave its share held. Done when: the test shows no run begins at 12:10 on 31 Dec in London or 17:45 on 24 Dec in New York, each told as all well naming the close, while runs still begin at 11:55 and 17:25 on those days and in the middle of a normal day.
  {id: paper-order-test-begins-only-with-a-run-left-before-the-close; outcome: fl; goal: FL; files: desk/conformance.py, tests/unit/test_conformance_close.py; evidence: his-2026-12-18; check: tests/unit/test_conformance_close.py::test_no_order_test_begins_with_less_than_its_longest_run_left_before_the_close}
- [x] **The desk reads a line's live price from the paper broker, stamped with where it came from and when it arrived** Root-blocker row 704, his words of 23 Dec: his Trading 212 alerts said LATE by 6 to 17 minutes because the newest price the desk had was a stored bar that old, and he asked for the root fix, live quotes from IBKR, read only, on the paper port, never a wider lateness mark; root-blocker row 706 asks the same quotes stamped with their source and the moment received, so a stale price can be refused before any signal or order. This is the first step, the one read every later use takes its price from. Must be true: the desk can ask the paper broker once for a line's live bid, ask and last trade price, through the one door and with a question that places nothing, and gets them back with where they came from and the moment they arrived; a line the broker gives no live price for is refused by its name, never priced from an old bar or a guess. Seen failing: on 23 Dec his alerts for held lines came 6 to 17 minutes late, and on main today (25 Dec) the desk has no way to ask the paper broker for a line's live price at all, only for bars already formed. Measured on main: 0 live prices readable from the paper broker at b960768e. Done when: the test hands the door a broker's answer of a bid of 101.25, an ask of 101.30 and a last trade of 101.27 for SMGB and sees those three prices read back, stamped as from the IBKR paper broker at the moment the clock gave, the question sent being one of the read-only kind; and an answer that ends with no price at all is refused with the line named.
  {id: paper-live-quote-read-stamped-at-the-door; outcome: fl; goal: enabler; files: desk/paper.py, tests/unit/test_paper_quote.py; evidence: his-2026-12-23; check: tests/unit/test_paper_quote.py::test_a_lines_live_quote_is_read_once_stamped_with_its_source_and_arrival_and_one_with_no_price_is_refused_by_name}
- [x] **The phone's overbought and oversold alarm reads the price store only at a step where a fifteen-minute bar has just finished** Root-blocker row 752 (RB-752) (the pre-flight's rehearsal tests still slow) and his 20 Dec ruling that a small test takes seconds. Measured on main: 3.9 s at 1e6e4ad8b, the time this alarm takes of the 17.6 s the rehearsal test that names each failed step takes alone, reading every open zoo line's fifteen-minute bars at every five-minute step (1,544 store reads over 136 steps), though such a bar finishes only one step in three; the desk's live steps pay the same reads. A step between two finished bars has nothing new to alarm on, and an alarm a missed step left untold is still told at the next step that reads, since every alarm not yet on the delivery record is told. Must be true: at a step where no fifteen-minute bar has finished since the step before, the alarm asks the store nothing; at a step just after one finished, it reads each open zoo line as today and tells each new alarm once. Seen failing: on main on 25 Dec, three steps at 10:05, 10:10 and 10:15 on a London trading Monday each read every open zoo line, the first two for nothing. Done when: the test steps the alarm at 10:05, 10:10 and 10:15 and sees no store read at the first two and every open zoo line read at the third.
      {id: paper-rsi-alarm-reads-only-a-finished-bar; outcome: fl; goal: enabler; files: desk/rsi_alarm.py, tests/unit/test_rsi_alarm.py; evidence: his-2026-12-20; check: tests/unit/test_rsi_alarm.py::test_the_rsi_alarm_reads_the_store_only_at_a_step_where_a_fifteen_minute_bar_has_just_finished}
- [x] **A fill told on his phone says what was bought or sold and never the order's raw id** Root-blocker row 705, his words of 23 Dec that the phone's order lines carry raw ids and are too long and confusing, and his approved design of that morning (rule 13: an order's message says in words what was bought or sold, by its name, how many and the price, and nothing of its id). Must be true: a fill whose order no rule of the desk can be read from is told by its time, its line, whether it was bought or sold, how many shares and the price, with no order id and no word "order" in it; a fill whose rule is known is told as today. Seen failing: read on main 25 Dec, such a fill is told with the order's own id in its line, and a test pins those words. Done when: the test shows a fill under an id no rule reads told in plain words with the id nowhere in its text, the change taking no line of room under the desk ceiling.
  {id: paper-fill-told-without-its-order-id; outcome: fl; goal: enabler; files: desk/messenger.py, tests/unit/test_messenger.py, tests/unit/test_messenger_plain.py; evidence: his-2026-12-23; check: tests/unit/test_messenger_plain.py::test_a_fill_whose_order_names_no_rule_is_told_in_plain_words_without_its_order_id}
- [x] **A broker warning the desk has no entry for is read past, never taken for a fault that stops buying** Root-blocker row 796, his words of 25 Dec to card what we must not forget. Must be true: the notices IBKR itself calls warnings (codes 2100 to 2169, among them 2100 and 2109) are read past as news, while any other code the desk does not know still stops the reading as a fault. Seen failing: 25 Dec, played to the desk's reader, the warnings 2100 and 2109 each raise a fault, which read while an order is placed pulls the kill switch. Done when: the test hands the reader warnings 2100 and 2109 and sees each read past, and an unknown code 9999 still refused as a fault.
      {id: paper-broker-warnings-read-past; outcome: fl; goal: FL; files: desk/paper.py, tests/unit/test_paper_warnings.py; evidence: his-2026-12-25; check: tests/unit/test_paper_warnings.py::test_ibkr_warnings_are_read_past_and_an_unknown_code_still_stops}
- [x] **No message to his phone carries a commit mark, a register row or a pull request number** Root-blocker row 705 (RB-705), his words of 23 Dec: the phone messages are too long and confusing, with order lines holding raw ids and a bare commit hash. Must be true: whatever a sender hands the one message door, the words that reach his phone hold no commit mark, no register row number and no pull request number, while the record keeps the words as handed and nothing about a stop, a sale or a halt is dropped. Seen failing: 23 Dec, a message that was only a commit number reached his phone; on main today a message naming commit 21ce1602, row root-blocker row 705 and pull request #7002 is sent with all three. Done when: the test hands the door such a message and sees the posted words hold none of the three, the rest of the words kept.
  {id: paper-phone-words-hold-no-raw-ids; outcome: fl; goal: enabler; files: desk/messenger.py, tests/unit/test_messenger_raw_ids.py; evidence: his-2026-12-23; check: tests/unit/test_messenger_raw_ids.py::test_a_message_naming_a_commit_a_row_and_a_pull_request_reaches_his_phone_without_them}
- [x] **A failed order test puts its record away under its own name, so the morning never counts it as the day's order test done** Replaces paper-preflight-order-test-clean-from-the-ledger. That box was set aside because changing the pre-flight's own order-test check needs the replay record of every halting check made again, a file this lane does not own; this cut leaves the pre-flight's check as it is and fixes where the wrong answer comes from: a run that did not finish clean keeps its record under a name the pre-flight does not read, while it still counts as one of the day's tries (failure pattern 8; his O518 yes of 19 Dec, standing id TRD-15). Must be true: the morning's check of the order test is green only when a run in either market finished clean since the last trading day; a failed or part-done run counts as none, and the check's red halts buying by name; a failed run is still counted among the day's tries, and its end is still told to the desk's own check. Seen failing: on main at 7ed26255 a Monday London run that failed at its stop (the same kind of failure as the London run of Fri 18 Dec 16:20) reads on Tuesday as the day's order test done, nothing halted. Done when: the test makes Monday's only run fail and sees Tuesday's order-test check red, naming the conformance run, so the pre-flight is NO-GO with its halt in force; then adds a clean Monday run and sees the check green, the pre-flight READY with its halt lifted. Part of RB-811.
      {id: paper-failed-order-test-kept-apart-from-done; outcome: fl; goal: FL; files: desk/conformance.py, desk/conformance_tape.py, tests/unit/test_conformance.py, tests/unit/test_conformance_tape_failed.py; evidence: his-2026-12-19; check: tests/unit/test_conformance_tape_failed.py::test_a_failed_order_test_is_never_the_days_order_test_done_and_a_clean_one_is}
- [x] **A broker warning the desk does not know is told and read past, never taken for a fault that stops an order** root-blocker row 796 (RB-796). Must be true: a gateway message whose code IBKR lists as a warning (its 2100 to 2169 range, and its 399 when the words begin with a warning) and that the desk's table does not name is told in one line naming its code and read past, so an order being placed is still answered and the kill switch stays off; every other code the table lacks still stops the desk, named in the gateway's words. Seen failing: 25 Dec, the warnings 2100, 2109 and 399 played to the door each stop it as a fault, and one read while an order is placed is taken as a place that failed unknown, which pulls the kill switch and loses the day. Done when: the test sees 2100, 2109 and a 399 warning each read past and told by code, and an unknown code that is no warning, and a 399 that is no warning, still stopped with the table's lack named.
      {id: paper-broker-warning-told-never-a-fault; outcome: fl; goal: FL; files: desk/paper.py, tests/unit/test_paper_door.py; evidence: his-2026-12-25; check: tests/unit/test_paper_door.py::test_a_gateway_warning_the_table_lacks_is_told_and_read_past_and_any_other_still_stops}
- [ ] **No unit test can open a connection to the paper broker through the desk's one door** root-blocker row 629 (RB-629). Must be true: when the desk's one door to the paper broker is asked to dial while a unit test is running, it refuses at once, before any connection opens, with a plain message saying unit tests never dial the broker. Seen failing: 22 Dec, several local runs of an existing test opened real connections to the paper gateway under the desk's own client id; that one test was stubbed and nothing stops another. Done when: a planted unit test that asks the door to dial is refused by name and no connection is attempted, so broker connections from tests are 0.
  {id: paper-door-refuses-to-dial-inside-a-unit-test; outcome: fl; goal: enabler; files: desk/paper.py, tests/unit/test_paper_door.py; evidence: records-2026-12-22; check: tests/unit/test_paper_door.py::test_the_door_refuses_to_dial_inside_a_unit_test_and_opens_nothing}
- [x] **A shadow desk's door can never reach the paper broker, so a shadow order can never touch the paper account** Re-cut of the set-aside box paper-shadow-desk-never-dials, root-blocker row 578 (RB-578), his words of Tue 22 Dec that every strategy should run all day as if trading, to reveal faults, without touching the paper account. That box, and the earlier paper-shadow-door-never-dials, were each set aside because their builder had to change the paper door's own test file, which neither card named; this cut puts its test in that file and is the one hard line alone, the door, before any shadow day is lived. Must be true: the desk has a door marked as the shadow's, and the account asked through it, either way the desk reads it, is refused by a refusal naming the shadow before any connection is opened, so nothing given that door can read, place or cancel at the paper account. Seen failing: 25 Dec, on main the desk has no shadow door at all; every door it has dials the paper port, so a shadow desk built today on the real round code would reach the paper account. Done when: the test, with every connection out of the process recorded and made to fail, asks the account through the shadow door both ways the desk reads it, sees each refused naming the shadow, and sees no connection attempted.
      {id: paper-shadow-door-refused-before-it-dials; outcome: fl; goal: FL; files: desk/paper.py, tests/unit/test_paper_door.py; evidence: his-2026-12-22; check: tests/unit/test_paper_door.py::test_the_shadow_desks_door_is_refused_by_name_both_ways_and_never_dials}
- [ ] **Each closed paper trade's review line says the worst and best price it stood at while held, by code alone** Part of RB-795. Must be true: for every closed trade of the desk's book, its review line gives the lowest and highest price the line touched from the day it was bought to the day it was sold, read from that line's daily bars, with no model asked. Seen failing: 25 Dec, he asked for one review line per closed paper trade and no part of the desk yet says how far a trade stood against or for him while held. Done when: the test buys ten shares on a Monday, sells them on the Wednesday, gives four days of bars and sees the review's worst and best taken from the three held days only.
  {id: paper-trip-review-worst-and-best-held; outcome: fl; goal: FL; files: desk/trip_review.py, manifest/paper.toml, tests/unit/test_trip_review.py; evidence: his-2026-12-25; check: tests/unit/test_trip_review.py::test_a_closed_trip_names_its_worst_and_best_while_held}

## Phase 4 — the ladder

Runs now as two lanes, GRID and RUNGS, by his ruling of 13 November. `lab/` may use numpy
and nothing else beyond the standard library and `desk/`. Its ceiling rises from 1,500 to
7,000 lines (`BUDGET.json`, his ruling) when he merges the pull request that carries it.

### The grid lane's book

<!-- cards: grid -->


**Lane objective:** auto-tune, so a pass can never take the PC down; then the cell's key, the
first pass and the rest. (A cell names its line and venue, R-DATA-1: done in #73.) Order:
grid-tune and grid-key side by side; then grid-pass, grid-week, grid-declared, grid-weekend.

- [x] The unit of work, keyed by code and data version (`lab/cell.py`)
- [x] A batch service that survives a bad cell and a restart (`lab/batch.py`)
- [x] Results kept, keyed by code and data version; only what changed is re-run (`lab/batch.py`)
- [x] The fast grid engine, its parity with the desk's engine proven on the golden data
- [x] The unit of work on the grid, the desk's engine deciding what the grid refuses







- [x] **Nothing on main still names the old ladder's variant maker, already deleted, so the set-aside delete box can close** Replaces grid-delete-old-ladder-variant-maker. Its premise is gone: the maker and its tests were deleted with the library backtest on 24 Dec, so the set-aside box can never be built as written, and one leftover still names the deleted test file.
  Must be true: the old ladder's variant maker and its test file stand nowhere, and no module, test or module list names either. The daily pass's test still checks that the pass ends on its count. Nothing the desk or the new ladder runs changes.
  Seen failing: 25 Dec 2026, the maker is gone but the unit timing table still names its deleted test file.
  Done when: the test finds no variant maker file and no test file for it, and no module, test or module list that still names it.
  Deletes: no test.
      {id: grid-old-variant-maker-named-nowhere; outcome: ag; goal: enabler; evidence: his-2026-12-23; files: tests/unit/test_check.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_the_old_ladders_variant_maker_is_gone_and_nothing_names_it}
- [x] **The fast grid engine lays his 5-bar support trail over each strategy and leaves exactly where the lab's own trail leaves**
      {id: grid-stops-support-trail-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-stops-fixed-on-whole-arrays; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_his_five_bar_support_trail_on_the_grid_leaves_where_the_trail_block_leaves}
- [x] **The fast grid engine lays his ATR ratchet over each strategy and leaves exactly where the lab's own ratchet leaves**
  His third stop for the full-grid search (23 Dec). He said all three stops are always laid over every strategy. The fast engine gets the fixed stop and the support trail from the two boxes before this one. Without the ratchet, a third of his search still cannot be run on it.
  Must be true: given one of the five strategies and his ATR ratchet, the fast engine says after every bar whether the strategy is in the market. The engine takes the stop the same way as the fixed stop and the trail. The level starts at the buying close less 2 times the 14-bar average true range known at the buy. It steps up by 1 such range each time the close gains another 1 of it, is never lowered, and fires on a close at or under it. After a stop, the strategy comes back in only when it would enter again. His 14, 2 and 1 are read from the one place his stops are kept, never typed again. Bar for bar, the answer matches a step-by-step walk of the lab's own ratchet. The answer for the early bars is the same whether or not later bars are given. Where the engine cannot be exact, it refuses as it does now.
  Seen failing: 25 Dec 2026, the fast engine has no way to lay a stop over a strategy, so it cannot be given his ratchet. Measured on main: 0 of the five strategies can be given his ATR ratchet on the fast engine at 58d978ead. On the same three walks the lab's own ratchet takes a strategy out 1,812 times where the strategy alone would have stayed in.
  Done when: on three 1,200-day planted price walks, whole and cut at 300 and 777 bars, all five strategies with his ratchet hold exactly what the step-by-step walk of the lab's ratchet holds. The ratchet fires at least once, and the engine answers at least 12 of the 45 cases.
      {id: grid-stops-atr-ratchet-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-stops-support-trail-on-whole-arrays; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_his_atr_ratchet_on_the_grid_leaves_where_the_ratchet_block_leaves}
- [x] **The fast grid engine hands each strategy's trades, the bar it bought after and the bar it sold after, exactly as the desk's own decisions make them, so the ladder can price the grid's answers**
  His full-grid search (23 Dec) needs every cell priced by the ladder's one pricing. The fast engine only says whether a strategy is in after each bar, so none of its answers reaches the rung.
  Must be true: from a strategy's position after every bar, the engine gives its trades in order, each the bar its buy was decided on and the bar its sale was decided on, or none for one still held at the end. They are the same trades the desk's own decisions make on the same prices. Where the engine refuses a strategy it hands no trades.
  Seen failing: 25 Dec 2026, the engine has no way to hand trades. Measured on main: 0 of the five strategies' trades can be read from the fast engine at ae40875a4.
  Done when: on three planted 1,200-day walks, every strategy's trades from the engine equal the trades of the desk's own buy and sell decisions, and the strategies trade at least once on each walk.
      {id: grid-hands-its-trades-to-the-rung; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_hands_each_strategys_trades_as_the_desks_decisions_make_them}
- [x] **The fast grid engine answers the breakout and the trend cross at every setting of their sweeps, holding what the desk holds at each**
  His full-grid search (23 Dec) is coarse first, then fine around plateaus, and the plateau rule asks each winner's neighbours. The desk already lists each rule's neighbouring settings, but the fast engine answers each rule at its published setting only, so no neighbour can be searched on it.
  Must be true: asked for the breakout or the trend cross at any one other setting the desk lists for it, by the name the desk gives that setting, the fast engine says after every bar whether the rule is in the market, the same as the desk's own decisions at that setting. Its lengths come from the desk's one list of settings, never typed again. Where it cannot be exact it refuses, as it does now; a setting the desk does not list is refused by name.
  Seen failing: 25 Dec 2026, the engine refuses every setting but the published one with an unknown-name error. Measured on main: 0 of the 8 other settings of the breakout and trend sweeps can be answered by the fast engine at d2532ea19.
  Done when: on three planted 1,200-day walks, whole and cut at 300 and 777 bars, all 8 settings hold exactly what the desk's decisions hold, none is refused, and each setting trades on every walk. Part of RB-611.
      {id: grid-breakout-and-trend-at-every-swept-setting; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_breakout_and_trend_sweeps}
- [ ] **The fast grid engine answers the Bollinger pullback and Supertrend at every setting of their sweeps, holding what the desk holds at each**
  The second step of the same search: the band rules, whose widths are part-pound multiples, so their exactness is the hard part.
  Must be true: asked for the Bollinger pullback or Supertrend at any one other setting the desk lists for it, by the name the desk gives that setting, the fast engine says after every bar whether the rule is in the market, the same as the desk's own decisions at that setting. Its lengths, widths and multiples come from the desk's one list of settings, never typed again. Where it cannot be exact it refuses, as it does now.
  Seen failing: 25 Dec 2026, the engine refuses every setting but the published one with an unknown-name error. Measured on main: 0 of the 8 other settings of the Bollinger and Supertrend sweeps can be answered by the fast engine at d2532ea19.
  Done when: on three planted 1,200-day walks, whole and cut at 300 and 777 bars, all 8 settings hold exactly what the desk's decisions hold, none is refused, and each setting trades on every walk. Part of RB-611.
      {id: grid-bands-at-every-swept-setting; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-breakout-and-trend-at-every-swept-setting; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_bollinger_and_supertrend_sweeps}
- [x] **A fund whose price stood still most of a year never takes the whole account in the risk-balanced strategy**
      Must be true: the risk-balanced strategy refuses, naming the kind, any kind whose close stood unchanged on more than half of the year's sessions, instead of handing it almost all of the account because its tiny movement reads as no risk; kinds that move every day are balanced as before. Seen failing: root-blocker row 730, found 24 Dec by the review helper checking the false pass and confirmed on main 25 Dec: a kind whose close moved one penny in a year is weighted, not refused. Done when: the test shows a planted year of moving kinds balanced and the same year with one kind moved once refused by that kind's name.
      {id: grid-risk-balanced-refuses-a-stale-kind; outcome: ag; goal: AG; files: lab/judge_strategies.py, tests/unit/test_lab_judge_strategies.py; evidence: his-2026-12-25; check: tests/unit/test_lab_judge_strategies.py::test_a_kind_whose_price_stood_still_most_of_the_year_is_refused_by_name_never_given_the_account}
- [x] **A strategy that hardly ever traded never takes the weight of the combined book**
      Must be true: when strategies are weighted into one book, a strategy that moved on fewer than 20 of its in-sample days is refused by name, since a spread read from so few moves measures nothing and today hands it almost all the weight; a strategy in the market one day in five is still weighted. Seen failing: root-blocker row 730, found 24 Dec by the review helper and confirmed on main 25 Dec: a book that moved on 3 of 500 days is weighted, not refused. Done when: the test shows a seasonal book weighted beside a busy one and a book of three moved days refused with its count.
      {id: grid-together-refuses-a-book-of-few-moves; outcome: ag; goal: AG; files: lab/judge_together.py, tests/unit/test_lab_judge_together.py; evidence: his-2026-12-25; check: tests/unit/test_lab_judge_together.py::test_a_book_that_moved_on_too_few_in_sample_days_is_refused_by_name_never_given_the_weight}
- [ ] **The fast grid engine answers the RSI pullback at every setting of its sweep, holding what the desk holds at each**
  The last of the five rules for the same search: its sweep has four settings to vary, the most of any rule, so without it a third of the desk's listed neighbours cannot be searched fast.
  Must be true: asked for the RSI pullback at any one other setting the desk lists for it (its RSI length, trend length, exit length or entry level), by the name the desk gives that setting, the fast engine says after every bar whether it is in the market, the same as the desk's own decisions at that setting. Every setting comes from the desk's one list, never typed again. Where it cannot be exact it refuses, as it does now.
  Seen failing: 25 Dec 2026, the engine refuses every setting but the published one with an unknown-name error. Measured on main: 0 of the 8 other settings of the RSI pullback's sweep can be answered by the fast engine at d2532ea19.
  Done when: on three planted 1,200-day walks, whole and cut at 300 and 777 bars, all 8 settings hold exactly what the desk's decisions hold, none is refused, and each setting trades on at least one walk. Part of RB-611.
      {id: grid-rsi-pullback-at-every-swept-setting; outcome: ag; goal: AG; evidence: his-2026-12-23; after: grid-bands-at-every-swept-setting; files: lab/grid.py, tests/unit/test_lab_grid.py; check: tests/unit/test_lab_grid.py::test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_rsi_pullback_sweep}
- [x] **A strategy tried on another timeframe counts as another try, and a winner picked for one ticker is charged for every ticker it was picked among**
  His full-grid search (23 Dec) runs every strategy on eight timeframes and wants two kinds of winner: one setting on any ticker, and one ticker's own (his example, a 3x fund with Supertrend on hour bars). The luck mark a winner must reach rises with the number of tries, and the count today sees neither the timeframe nor the choice of ticker, so a winner picked from many would face the mark of a few.
  Must be true: a strategy with its settings on another timeframe is another try; a record that names no timeframe is a daily one, so every count made so far stays as it was. A winner picked for one ticker is charged, beside that, for every ticker it was chosen among, each with its settings and timeframe once. A fold, a window or the same run recorded twice still never adds a try, and the mark is still 3.16 or the 5% chance shared over every try.
  Seen failing: 25 Dec 2026, a try cannot say its timeframe, so a search of eight timeframes counts as one, and no count charges a winner for the tickers it was picked among. Measured on main: 3 settings on 4 tickers and 2 timeframes count 3 tries at dc88183fe.
  Done when: the test shows the same strategy on daily and hour bars counted twice, a record with no timeframe counted as a daily one, and 3 settings on 4 tickers and 2 timeframes counted 6 for any ticker and 24 for one ticker's winner, a repeat on another fold adding nothing. Part of RB-618.
      {id: grid-tries-count-timeframes-and-picked-tickers; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/judge_tries.py, tests/unit/test_lab_judge_tries.py; check: tests/unit/test_lab_judge_tries.py::test_a_rule_on_another_timeframe_is_another_try_and_a_winner_picked_for_one_ticker_is_charged_every_ticker}
- [ ] **The fast grid engine finds his EMA cross at any pair of lengths he lists, on the very bars the lab's own cross finds it**
  His full-grid search (23 Dec) names the EMA cross first, fast 5 to 201 against slow 5 to 201, and his own example of a one-ticker winner is a 9 against 21 cross; the fast engine knows only the desk's five strategies, so his first family cannot be searched fast at all.
  Must be true: given a line's prices and any fast and slow length of his ranges, the fast engine says, for every bar at once, whether the faster exponential average crossed over the slower and whether it crossed under, the same bars the lab's own cross over and cross under fire on; where floating point cannot call a cross it refuses, never guesses, as the engine does now.
  Seen failing: 25 Dec 2026, the fast engine has no EMA cross: asked for one it has nothing to answer with. Measured on main: 0 of his EMA cross settings can be answered by the fast engine at df80f02b1.
  Done when: on five planted 1,200-day walks at five pairs from 5 against 21 to 5 against 201, every pair answered fires over and under on exactly the lab's cross bars, and at least half of all the pairs are answered. Part of RB-611.
      {id: grid-ema-cross-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid_ema.py, manifest/grid.toml, tests/unit/test_lab_grid_ema.py; check: tests/unit/test_lab_grid_ema.py::test_his_ema_cross_on_the_grid_fires_where_the_labs_cross_blocks_fire}
- [ ] **A strategy that barely moves cannot take almost all of a combined book** Must be true: when strategies are combined into one book, one whose in-sample days hardly move at all is refused by name, as one that never moves already is, so it cannot be handed nearly the whole weight on the strength of a near-zero spread. Seen failing: the review helper found on 24 Dec that only an exact zero spread is refused; a planted book moving a billionth a day beside two ordinary books takes over 99% of the weight today. Done when: the test shows the combine refuses the near-idle book with an error and still weights ordinary books as before. Part of RB-730.
  {id: grid-together-refuses-near-idle-book; outcome: ag; goal: AG; files: lab/judge_together.py, tests/unit/test_lab_judge_together.py; evidence: his-2026-12-25; check: tests/unit/test_lab_judge_together.py::test_a_near_idle_book_is_refused_not_given_the_whole_weight}
- [ ] **One command searches a whole family of settings over one line and carries on where it was stopped** Root-blocker row RB-823. Must be true: given a line's bars and a family, the search tries every setting in the family's range with each of the three stops, buying at the next bar's open and after costs; keeps each setting's trades, yearly gain, worst fall and Sharpe, and the count tried; a stopped search carried on ends with the same rows as one never stopped; it prints settings a second. The first family is EMA_CROSS, fast and slow from 5 to 201 with fast below slow: 19,306 settings. No bar of the sealed last year is read, at any timeframe. Seen failing: his search list of 22, 23 and 25 Dec 2026 had no command that ran it; the old wide search is deleted. Done when: on made-up bars a planted best setting is found, every kept row equals a plain loop's on a sample of settings, a search stopped half way and carried on equals the unbroken one, and a bar inside the sealed year is refused.
  {id: grid-search-runs-a-whole-family-and-carries-on; outcome: ag; goal: AG; files: lab/grid_search.py, tests/unit/test_lab_grid_search.py, manifest/grid.toml; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_search.py::test_a_stopped_search_carried_on_equals_the_unbroken_one}
- [x] **The fast engine answers his three moving-average families at every length** Root-blocker row RB-824. Must be true: EMA_CROSS, TRIPLE_EMA_STACK and PRICE_VS_EMA_VS_TIME each answer every bar for a whole block of settings at once and hold exactly what the lab's own slow rule for that catalogue row holds after every bar, bars before a rule's longest look-back holding nothing. Each family is a rule in the fast engine's own shape, whether it would enter if out and stay if in after every bar, for many settings at once (settings by bars). Changing any later bar changes no earlier answer. Seen failing: on 25 Dec 2026 the fast engine knew only the desk's five rules at one setting each, so none of his ranges could be searched. Done when: the test holds each family to the lab's slow rule on made-up bars at several settings, the shortest and longest among them, and a planted rule that reads the next bar is caught.
  {id: grid-moving-average-families-at-every-length; outcome: ag; goal: AG; files: lab/grid_averages.py, tests/unit/test_lab_grid_averages.py, manifest/grid.toml; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_averages.py::test_each_moving_average_family_holds_what_the_labs_rule_holds}
- [ ] **The fast engine answers his three channel breakout families at every setting** Root-blocker row RB-824. Must be true: DONCHIAN_BREAKOUT and KELTNER_BREAKOUT, and RB-825's BB_SQUEEZE_BREAKOUT, each answer every bar for a whole block of settings at once and hold exactly what the lab's own slow rule for that catalogue row holds after every bar, bars before a rule's longest look-back holding nothing. Each family is a rule in the fast engine's own shape, whether it would enter if out and stay if in after every bar, for many settings at once (settings by bars). Changing any later bar changes no earlier answer. Seen failing: on 25 Dec 2026 the fast engine knew only the desk's five rules at one setting each, so none of his ranges could be searched. Done when: the test holds each family to the lab's slow rule on made-up bars at several settings, the shortest and longest among them, and a planted rule that reads the next bar is caught.
  {id: grid-channel-families-at-every-setting; outcome: ag; goal: AG; files: lab/grid_channels.py, tests/unit/test_lab_grid_channels.py, manifest/grid.toml; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_channels.py::test_each_channel_family_holds_what_the_labs_rule_holds}
- [ ] **The fast engine answers his MACD, CCI and RSI trend families at every setting** Root-blocker row RB-825. Must be true: MACD_ZERO_CROSS, CCI_TREND and CCI_MEAN_REVERT, and RB-826's RSI_TREND_50, each answer every bar for a whole block of settings at once and hold exactly what the lab's own slow rule for that catalogue row holds after every bar, bars before a rule's longest look-back holding nothing. Each family is a rule in the fast engine's own shape, whether it would enter if out and stay if in after every bar, for many settings at once (settings by bars). Changing any later bar changes no earlier answer. Seen failing: on 25 Dec 2026 the fast engine knew only the desk's five rules at one setting each, so none of his ranges could be searched. Done when: the test holds each family to the lab's slow rule on made-up bars at several settings, the shortest and longest among them, and a planted rule that reads the next bar is caught.
  {id: grid-momentum-families-at-every-setting; outcome: ag; goal: AG; files: lab/grid_momentum.py, tests/unit/test_lab_grid_momentum.py, manifest/grid.toml; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_momentum.py::test_each_momentum_family_holds_what_the_labs_rule_holds}
- [ ] **The fast grid engine holds his z-score mean reversion at any setting of his ranges, as the lab's own z-score blocks hold it**
  Part of RB-825. His full-grid search (23 Dec) names the z-score mean reversion, length 20 to 120, in under minus 2.5 to minus 0.5 and out over 0 or 0.5, and the fast engine knows only the desk's five strategies, so none of his band and oscillator families can be searched fast.
  Must be true: given a line's prices, a length, an entry level and an exit level, the engine says after every bar whether the rule is in the market: in when the close stands further under its average than the entry level in standard deviations, out when it stands over the exit level, the same as a bar-by-bar walk of the lab's own z-score blocks. Where floating point cannot call a comparison it refuses, never guesses, as the engine does now. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no z-score rule. Measured on main: 0 of his z-score settings can be answered by the fast engine at 6962473d3.
  Done when: on two planted 1,200-day walks, cut at 300 and 777 bars and whole, four settings from length 20 to 60 that each trade on every walk hold exactly what the blocks' walk holds wherever answered, and at least half of the cases are answered.
  {id: grid-z-score-family-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid_revert.py, manifest/grid.toml, tests/unit/test_lab_grid_revert.py; check: tests/unit/test_lab_grid_revert.py::test_the_z_score_family_on_whole_arrays_holds_what_the_labs_z_score_blocks_hold}
- [ ] **The fast grid engine holds his rate-of-change momentum at every length and level of his ranges, as a plain bar-by-bar walk holds it**
  Part of RB-833. His wider set (25 Dec) adds rate-of-change momentum, over 5 to 252 bars and above 0, 2 or 5 per cent, and the fast engine has no such rule, so none of its settings can be searched fast.
  Must be true: given a line's closes and a block of settings, each a length and a level, the engine says after every bar for every setting at once whether the rule is in the market: in when the close has risen over that many bars by more than the level, out otherwise, nothing before the length has passed, the same as a plain bar-by-bar walk in exact fractions. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no rate-of-change rule and none of his rate-of-change settings can be answered.
  Done when: on a planted 1,200-bar walk, twelve settings from length 5 to 252 at each of the three levels, each of which trades, hold exactly what the plain walk holds after every bar, and the answers for the walk cut at 300 and 777 bars equal the whole walk's answers on those bars, so a rule that reads one bar ahead is red.
  {id: grid-roc-momentum-at-every-setting; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/grid_roc.py, manifest/grid.toml, tests/unit/test_lab_grid_roc.py; check: tests/unit/test_lab_grid_roc.py::test_rate_of_change_on_whole_arrays_holds_what_the_plain_walk_holds}
- [ ] **The fast grid engine holds his on-balance volume trend at every length, and refuses by name a line whose volume is missing or not to be trusted**
  Part of RB-833. His wider set (25 Dec) adds on-balance volume over its own average of 5 to 201 bars, and says a line whose volume is missing or not to be trusted is refused by name; the fast engine reads no volume at all.
  Must be true: given a line's name, closes, volumes and a block of lengths, the engine says after every bar for every length at once whether running on-balance volume stands above its own exponential average of that length, nothing before the length has passed, the same as a plain walk in exact fractions wherever the two are not a hair apart. A volume that is missing or below nothing stops the whole line with an error naming it, never a guess. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no volume rule and none of his on-balance volume settings can be answered.
  Done when: on a planted 1,200-bar walk with volumes, lengths 5, 21, 50, 120 and 201, each of which trades, hold what the plain walk holds after every clear bar, the walk cut at 300 and 777 bars answers as the whole walk did on those bars, and a missing volume and a volume below nothing are each refused with the line's name.
  {id: grid-obv-trend-refuses-untrusted-volume; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/grid_volume.py, manifest/grid.toml, tests/unit/test_lab_grid_volume.py; check: tests/unit/test_lab_grid_volume.py::test_obv_trend_on_whole_arrays_holds_the_plain_walk_and_refuses_bad_volume_by_name}
- [ ] **The fast grid engine holds his Ichimoku cloud rule at his usual settings, the cloud drawn only from bars already past**
  Part of RB-833. His wider set (25 Dec) adds Ichimoku at 9, 26 and 52 and its usual faster and slower sets, the cloud drawn only from bars already past; the cloud is plotted ahead of the price, the easiest look-ahead there is, and the fast engine has no such rule.
  Must be true: given a line's highs, lows and closes and a block of settings, each a short, middle and long span, the engine says after every bar for every setting at once whether the close stands above both edges of the cloud, each edge worked out as it stood the middle span of bars earlier, with the short line above the middle line; nothing until the middle and long spans have both passed; the same as a plain walk in whole numbers. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no Ichimoku rule and none of his Ichimoku settings can be answered.
  Done when: on a planted 1,200-bar walk, four settings from 7, 22, 44 to 20, 60, 120, each of which trades, hold exactly what the plain walk holds after every bar, and the walk cut at 300 and 777 bars answers as the whole walk did on those bars, so a cloud shifted the wrong way is red.
  {id: grid-ichimoku-cloud-from-past-bars-only; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/grid_ichimoku.py, manifest/grid.toml, tests/unit/test_lab_grid_ichimoku.py; check: tests/unit/test_lab_grid_ichimoku.py::test_the_ichimoku_cloud_on_whole_arrays_holds_the_plain_walk_and_reads_only_past_bars}
- [ ] **The fast grid engine holds his RSI range rule at any setting of his ranges, as the lab's own RSI blocks hold it**
  Part of RB-826. His full-grid search (23 Dec) names the RSI range rule, RSI length 5 to 55, bought under an oversold level of 1 to 40 and sold over an overbought level of 60 to 90, and the fast engine answers RSI only at the desk's one published setting, so none of his RSI families can be searched fast.
  Must be true: given a line's prices, an RSI length and the two levels, the engine says after every bar whether the rule is in the market: in when Wilder's RSI is under the oversold level, out when it is over the overbought level, the same as a bar-by-bar walk of the lab's own RSI under and RSI over blocks. Where floating point cannot call a level it refuses, never guesses, as the engine does now. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no RSI range rule. Measured on main: 0 of his RSI range settings can be answered by the fast engine at 6962473d3.
  Done when: on two planted 1,200-day walks, cut at 300 and 777 bars and whole, four settings from length 5 to 55 that each trade on every walk hold exactly what the blocks' walk holds wherever both answer, and at least half of the cases are answered.
  {id: grid-rsi-range-family-on-whole-arrays; outcome: ag; goal: AG; evidence: his-2026-12-23; files: lab/grid_rsi.py, manifest/grid.toml, tests/unit/test_lab_grid_rsi.py; check: tests/unit/test_lab_grid_rsi.py::test_the_rsi_range_family_on_whole_arrays_holds_what_the_labs_rsi_blocks_hold}
- [ ] **The fast grid engine holds his parabolic stop-and-reverse rule at every step and ceiling of his ranges, as a plain bar-by-bar walk holds it**
  Part of RB-833. His wider set (25 Dec) adds the parabolic stop-and-reverse, its step 0.01 to 0.04 and its ceiling 0.1 to 0.3, and the fast engine has no such rule, so none of its settings can be searched fast.
  Must be true: given a line's highs, lows and closes and a block of settings, each a step and a ceiling, the engine says after every bar for every setting at once whether the rule is long, by Wilder's own walk: the stop moves toward the extreme by the step, the step grows by itself at each new extreme up to the ceiling, the stop never passes the two bars before, and the side flips when a bar crosses it; nothing on the first bar; the same as a plain bar-by-bar walk in exact fractions. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no parabolic rule and none of his parabolic settings can be answered.
  Done when: on a planted walk, nine settings, each step 0.01, 0.02 and 0.04 with each ceiling 0.1, 0.2 and 0.3, each of which is both in and out, hold exactly what the plain walk holds after every bar, and the walk cut part way answers as the whole walk did on those bars, so a rule that reads one bar ahead is red.
  {id: grid-parabolic-sar-at-every-setting; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/grid_sar.py, manifest/grid.toml, tests/unit/test_lab_grid_sar.py; check: tests/unit/test_lab_grid_sar.py::test_the_parabolic_rule_on_whole_arrays_holds_the_plain_walk_and_reads_only_past_bars}
- [ ] **The fast grid engine finds his heavy-volume breakout at every setting of his ranges, and refuses by name a line whose volume is missing or not to be trusted**
  Part of RB-833. His wider set (25 Dec) adds the relative-volume breakout: volume over its 10 to 50 bar mean by 1.5, 2 or 3 times, with a new 10 to 80 bar high, and says a line whose volume is missing or not to be trusted is refused by name; the fast engine reads no volume at all.
  Must be true: given a line's name, highs, closes, volumes and a block of settings, each a volume length, a multiple and a high length, the engine says for every bar and every setting at once whether the breakout fires: the close above the highest high of that many bars before, and the volume above the multiple of the mean volume of that many bars before, nothing until both lengths have passed, the same as a plain walk in exact fractions. A volume that is missing or below nothing stops the whole line with an error naming it, never a guess. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no volume breakout and none of his settings can be answered.
  Done when: on a planted 1,200-bar walk with heavy days planted in its volume, twenty-seven settings, volume lengths 10, 20 and 50 at each multiple and high lengths 10, 40 and 80, each of which fires, fire on exactly the plain walk's bars, the walk cut at 300 and 777 bars answers as the whole walk did on those bars, and a missing volume and a volume below nothing are each refused with the line's name.
  {id: grid-heavy-volume-breakout-refuses-untrusted-volume; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/grid_relvolume.py, manifest/grid.toml, tests/unit/test_lab_grid_relvolume.py; check: tests/unit/test_lab_grid_relvolume.py::test_heavy_volume_breakout_on_whole_arrays_fires_where_the_plain_walk_fires_and_refuses_bad_volume_by_name}
- [ ] **The fast grid engine holds his opening-range breakout for each of his three opening ranges, out by every close, and refuses a range that is not whole bars**
  Part of RB-833. His wider set (25 Dec) adds the opening-range breakout over the first quarter hour, half hour or hour, intraday only and out by the close, and the fast engine has no such rule, so none of its settings can be searched fast.
  Must be true: given a line's intraday bars, each with its session day and its place since the open, and a block of opening ranges, the engine says after every bar for every range at once whether the rule is in the market: out until the range is complete, in from the first close above the range's high, held to the session's last bar, which is always out; the same as a plain bar-by-bar walk. A range that is not a whole number of bars, daily bars above all, is refused by name, never answered. The answer for the early bars is the same whether or not later bars are given.
  Seen failing: 25 Dec 2026, the fast engine has no opening-range rule and none of his opening-range settings can be answered.
  Done when: on planted days of short intraday bars, his three ranges, each of which trades, hold exactly what the plain walk holds after every bar, every session's last bar is out, the walk cut part way through a day answers as the whole walk did on those bars, and a range on hourly or daily bars that is not whole bars raises naming the range.
  {id: grid-opening-range-breakout-out-by-the-close; outcome: ag; goal: AG; evidence: his-2026-12-25; files: lab/grid_orb.py, manifest/grid.toml, tests/unit/test_lab_grid_orb.py; check: tests/unit/test_lab_grid_orb.py::test_the_opening_range_breakout_holds_the_plain_walk_is_out_by_every_close_and_refuses_a_part_bar_range}

### The rungs lane's book

<!-- cards: rungs -->

**Lane objective:** in-sample and out-of-sample folds: a strategy's history cut into folds,
each judged after costs, the two shown side by side, and the verdict given on the worst
fold; every fold is a trial the luck rung counts (canon B6, AG-01).

- [x] The first rung proven: it catches a planted edge and rejects a planted non-edge, after
- [x] Luck correction counting every trial: a verdict's chance multiplied by the number of
- [x] Its costs whole: spread, slippage and the sale's own fees, from the desk's one cost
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


- [x] **Fit and late count a trade still held as the first rung does**





- [x] **The fit rung's memo is bounded**

- [ ] **Two intraday strategies from the 17 Dec search go to the ladder: MORNING MEND (a US-priced line bought at 11:00 London after a falling morning, sold at 13:30 or a 1% stop) and NIGHT REBOUND (a line bought at the close of a day that opened with a gap down, sold at 10:30 next morning or a 1% stop)** Must be true: two catalogue rows; each records the variants it was picked from (34,335 on 3NVD; 5,544 a line) and is priced at each line's quoted spread.
      Seen failing: 17 Dec research on IBKR one-minute bars: MORNING MEND, chosen on 3NVD's first 60% (71 bp a trade before costs, t 5.05, past luck's 4.0), held on the unseen 40% (38 bp, t 2.66) and on 3AMD and 3SMH; after a gap-down day a night beat an ordinary night on 3LGO, 3NVD, 3AMD and 3SMH in both halves, eight of eight, and after a gap-up day earned less.
      Done when: the test plants a falling and a rising morning, and a gap-down and a gap-up day, and sees each row buy only its own case and sell at its time or its stop. Part of RB-770.
      {id: rungs-morning-mend-and-night-rebound; outcome: ag; evidence: his-2026-12-17; files: lab/catalogue.toml, tests/unit/test_lab_catalogue.py; check: tests/unit/test_lab_catalogue.py::test_morning_mend_and_night_rebound_each_buy_only_their_own_case_and_sell_at_their_time_or_stop}
- [ ] **Every rung of the new ladder is in its place, so a strategy gets a final verdict** Root-blocker row 276 (RB-276), its last box, after every other rung box. His words, 19 Dec: "You must build all rungs checks ... Verify when done".
      Must be true: every planted market's owning rung is a placed rung the door asks, so no rung is still to come; a strategy's row can read that it passes every rung; and a planted edge put through every placed rung gets one final answer naming each refusing rung.
      Seen failing: 19 Dec, the ladder's first run on the operator's PC read nine rungs still to come for every strategy and gave none a verdict; 20 Dec on main the door asks only costs and luck.
      Done when: the test named in check: sees no owning rung left unplaced, a row with every rung saying yes read as 0 rungs still to come and passing every rung, and a planted edge's final answer read from every placed rung. Measured on main: 9 rungs still to come at fceaeda7. A6 blind review.
      {id: rungs-judge-every-rung-placed; outcome: ag; goal: AG; evidence: his-2026-12-19; after: rungs-judge-door-asks-years-survival-recut, rungs-judge-rung-alive-ship, rungs-judge-door-asks-walk-whole, rungs-judge-door-asks-market, rungs-judge-rung-chance-owns-none, rungs-judge-rung-command-own-file, rungs-judge-rung-stress, rungs-judge-rung-span-recut; files: lab/judge.py, lab/judge_final.py, manifest/rungs.toml, tests/unit/test_lab_judge_rungs.py, tests/unit/test_lab_judge_final.py; check: tests/unit/test_lab_judge_rungs.py::test_the_door_has_no_rung_to_come_and_a_planted_edge_gets_a_final_verdict}
- [x] **The market rung is asked of every shape of account through one table, its parts replaced and not mended again**
      {id: rungs-market-rung-asked-of-every-shape-of-account; outcome: ag; goal: AG; evidence: his-2026-12-13; files: lab/judge_rung_market.py, lab/judge_results.py, tests/unit/test_lab_judge_rung_market.py; check: tests/unit/test_lab_judge_rung_market.py::test_every_shape_of_account_is_asked_the_market_rung_from_one_table}
- [x] **The A-GATE is told as its six criteria met, of six, each named met or not with its reason, so the second progress number is counted at last**
      {id: rungs-agate-told-as-six-criteria; outcome: ag; goal: AG; files: lab/feasibility.py, manifest/rungs.toml, tests/unit/test_lab_feasibility.py; evidence: his-2026-12-22; check: tests/unit/test_lab_feasibility.py::test_the_a_gate_is_told_as_criteria_met_of_six_and_first_light_meets_only_its_own}
- [x] **Each saved answer keeps the paper door's two figures, and a refusal at the door says in words which one shut it** (root-blocker row 762)
      {id: rungs-saved-answer-keeps-the-door-figures; outcome: ag; goal: AG; files: lab/judge_final.py, tests/unit/test_lab_judge_final_door.py; evidence: his-2026-12-23; check: tests/unit/test_lab_judge_final_door.py::test_a_book_that_passes_costs_and_falls_under_holding_is_saved_with_both_figures_and_why}
- [x] **A sealed last year opens once a window** Root-blocker row 654.
      Must be true: a moved window gives one new look. Seen failing: 22 Dec, the look is kept by name for ever. Done when: the test opens, is refused, moves the window, opens once more, is refused.
      {id: rungs-sealed-year-once-a-window; outcome: ag; goal: AG; files: lab/judge_trial.py, tests/unit/test_lab_judge_trial.py; evidence: his-2026-12-22; check: tests/unit/test_lab_judge_trial.py::test_a_window_moved_on_a_year_opens_its_new_last_year_once_and_never_twice}
- [x] **A known rule marked as judged on prices as traded is reproduced at every ladder cell from those prices, so Double 7 stops reading as not reproduced** Root-blocker row 773 (RB-773), his ruling of 24 Dec that known answers must pass before the ladder is trusted. The published table already makes Connors' Double 7 from the prices as traded, but every cell's own reproduction is made from the dividend-added series, so the same known edge is reproduced in the table and refused in every cell. Must be true: wherever the ladder makes an author's figure that is marked as counted on prices as traded, it is made from the line's prices as traded, through one maker shared by the table and the cells; a door that holds no prices as traded refuses that figure by name and never falls back to the other series; no figure, tolerance or mark moves, and the change takes no line of room in the research code. Seen failing: 25 Dec, run by hand on main's code and the store, the cells made Double 7 from the dividend-added series, 159 trades and 85.18 points against the author's 153 and 122.36, not reproduced, while the prices as traded give 153 trades and 120.53 points, reproduced. Done when: the test plants a line whose two series differ, sees the traded figure made from the traded one and only it, and sees a plain door refuse that figure by name.
      {id: rungs-cell-door-makes-traded-figures-from-traded-prices; outcome: ag; goal: AG; files: lab/ladder_parts.py, lab/ladder_table.py, tests/unit/test_lab_ladder_parts.py; evidence: his-2026-12-24; check: tests/unit/test_lab_ladder_parts.py::test_a_figure_counted_on_prices_as_traded_is_made_from_them_at_every_cell}
- [ ] **PLUMB's one-strategy run says each rung's proof as it lands, so a run cut short never leaves an empty record** PLUMB's one-strategy job left an empty record on 25 Dec: the board proves every rung on planted markets, one after another, before it writes a line, so its time bound ends it wordless and no one can tell which rung held it. Measured on main: no line written in 600 s, the costs rung's proof alone about 391 s, at 1072d6dcf. Must be true: before its rows, the board writes one line a rung as its proof is found kept or made, naming the rung, whether it stands, whether it was kept or made, and the seconds it took. Seen failing: 25 Dec, the plumb-one job's record held no words at all, and a rerun of the same command on main was stopped with an empty output, every stack dump inside the costs rung's planted proof. Done when: the test shows the board's proof of two rungs writes a line for each, said made the first time and kept the second, and the one-strategy command's rows are still read past those lines.
  {id: rungs-board-says-each-proof-as-it-lands; outcome: ag; goal: AG; files: lab/judge_board.py, tests/unit/test_lab_judge_board_kept.py, tests/unit/test_lab_judge_traded.py; evidence: job-plumb-one; check: tests/unit/test_lab_judge_board_kept.py::test_the_board_says_each_rung_proof_as_it_lands}
- [ ] **A strategy that earned its paper trial keeps its way to the desk when the ladder's code changes** Re-cut of the set-aside box rungs-standing-asked-again-after-a-ladder-change, now with its failing test. Part of RB-787: no passed strategy has ever reached the paper desk.
      Must be true: before the tickets are made, each strategy whose newest answer is a paper trial or a pass given by an older ladder is asked again, alone, by the ladder as it is, through the board's one door and kept by its one writer, and the new answer alone decides: a paper trial or a pass gives its ticket, a refusal gives none. An older ladder's answer never makes a ticket, a strategy this ladder has already answered is not asked again, and one whose asking fails is named and stops no other. Seen failing: 25 Dec 10:4x, a dry run on main 5b96b590d made 0 tickets for the 12 on paper trial, because a change that moved no pass rule changed the ladder's mark and only the plumb line's four are asked again. Done when: on a planted store with three paper trials kept under an older mark, the one the ladder grants again ends as a ticket the desk reads, the one it now refuses ends as none, the one whose asking fails is named in what is said, and a second run asks again only the one that failed.
      {id: rungs-trial-asked-again-when-the-ladder-moves; outcome: ag; goal: AG; files: lab/judge_handoff.py, tests/unit/test_lab_judge_handoff.py; evidence: his-2026-12-25; check: tests/unit/test_lab_judge_handoff.py::test_a_paper_trial_of_an_older_ladder_is_asked_again_and_its_new_answer_alone_makes_its_ticket}
- [ ] **A strategy picked as the best of many tries cannot reach paper on luck alone** root-blocker row 831 (RB-831). URGENT: the grid is about to try millions of settings (GRIND F), and today one in ten planted strategies with no edge reaches paper.
      Must be true: when a strategy comes with a count of the settings it was picked from, the paper door shuts unless its luck figure beats the best that many tries of no edge would give by chance; a strategy with no search behind it is judged exactly as today, and no mark is lowered anywhere. Seen failing: 25 Dec, a planted eight-year market with no edge (seed 11) reaches paper trial alone, and reaches it still when told it was the best of 1,000 tries; the door counts luck as a label only. Done when: that same no-edge book told as the best of 1,000 tries is refused with luck named, alone it is still a paper trial, and a planted true edge of 1.0 told as the best of 1,000 tries still passes every rung.
      {id: rungs-paper-door-weighs-the-tries-behind-a-find; outcome: ag; goal: AG; files: lab/judge_final.py, tests/unit/test_lab_judge_final.py; evidence: his-2026-12-25; check: tests/unit/test_lab_judge_final.py::test_the_best_of_a_thousand_no_edge_tries_is_refused_at_the_paper_door_and_a_true_edge_tried_as_often_passes}
- [ ] **A paper strategy's fall line is written from its own backtest before its first trade: one and a half times the deepest fall the backtest ever showed** Part of RB-788, the kill board: death conditions written before a strategy's first paper trade, his words of 25 Dec ('ensure you card anything we will use lest we forget'). This is its first number, the worst fall; cost, turnover and the share index's pull follow as their own cards once this one stands.
      Must be true: given a strategy's backtest account at each close, one maker writes its fall line, dated the day written, at one and a half times the deepest fall from a high that backtest ever showed; a paper record whose fall from its own high goes past that line is named broken, saying the fall, the line and the backtest's figure, and one short of the line is not; a backtest that never fell is refused by name, for a line of nothing would stop every strategy at its first loss. It stops a whole strategy and never a single trade, and no pass mark, rung or door moves. Seen failing: 25 Dec, the only kill condition a paper strategy can carry is a fall in pounds and a run of losing trades typed by hand into the plan; nothing reads a strategy's own backtest to set one, so the 1.5 times rule of the kill board has no home. Done when: the test plants a backtest whose deepest fall is a quarter, sees a line of 37.5 per cent written, sees a paper fall of 38 per cent named broken with all three figures and one of 36 per cent not, and sees a backtest that only rose refused.
      {id: rungs-kill-board-fall-line-from-the-backtest; outcome: ag; goal: AG; files: lab/kill_board.py, tests/unit/test_lab_kill_board.py, manifest/rungs.toml; evidence: his-2026-12-25; check: tests/unit/test_lab_kill_board.py::test_a_paper_fall_past_one_and_a_half_times_its_backtests_deepest_is_named_and_one_short_of_it_is_not}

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
