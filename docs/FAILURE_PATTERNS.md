# Failure patterns

Each is a way this desk went wrong and the check that catches it (none: an open debt, said, naming its card, test or drive: `test_debts_that_name_no_card_or_check_never_rise`).
Each "guard" is a `tests/guards/` test driven against a planted violation (`docs/DECISIONS.md`).

**1. The guard that excuses a whole file.** A check searches a file for an escape word and, finding it anywhere, passes the file entirely. The live-money guard did this on day
one and was switched off by a docstring.
→ *Caught by:* guards judge one line at a time, and the words they search for are
assembled from pieces so a guard never flags its own source. A7 in the canon.

**2. The clean core with an outside.** A small walled package is built and trusted, then
the code that runs it each day is placed outside the wall, where no limit applies. The
predecessor's 2,000-line core stayed inside its cap while its runner grew to reach
352,000 lines.
Twin: the ceilings themselves rose (lab/ nine times from 15 Nov; the lanes' sessions one to three and back in a day, 10 Dec), each by a sentence. → *Caught by:* the whole repository is under one ceiling, the manifest wall test, and `test_a_budget_limit_rises_only_beside_his_quoted_words` (a raised limit quotes him).

**3. Progress counted in activity.** Cards landed, commits made, tests added — all rising
while the thing that matters does not move. The predecessor landed about 1,100 work cards
in six weeks and proved 10 of 64 requirements. Twin, 3-10 Dec: "boxes ticked" became the activity, 504 ticked, 488
written by the runner's own card writer, FIRST-LIGHT 0 of 10 and the A-GATE 0 of 3 (the week's tokens gone in 3 days). Twin, 10-17 Dec: 545 build sessions, 504 landings, $541; 978 cards added to 745 ticked; 653 of 1,000 merges were docs/PLAN.md; 331 card-writer sessions, 146 landing no card; the week at 100% by Wednesday, and still FIRST-LIGHT 0, A-GATE 0.
Twin, 17 Dec: card time was 'mended' by cutting cards at 10 minutes, so the slow phases stayed slow; measured, a card took 31 min to merge (CI run twice a card, 8.5 local checks, one 480 s test file) → one `--ship` (`drive_fastcheck`), the board built once (rungs-judge-board-tests-one-board). → *Caught by:* the progress numbers are FIRST-LIGHT n of 10 and the A-GATE n of 3, from their functions; a box names its
outcome and a new one its red record (`test_every_open_box_names_its_outcome_and_a_new_one_its_evidence`); STATUS and SCOREBOARD open with the two numbers (`test_status_and_scoreboard_open_with_the_two_outcome_numbers`). → the week's tokens rationed by the day (`drive_ration`); only the bottleneck lanes run, GRID at 0 (`test_each_lane_runs_one_session`); the fast check on every core (`test_the_fast_check_runs_its_guards_on_every_core`). *Debt:* the plan's adds and ticks ride one docs PR an hour, never one a card (`drive_docsbatch`); a card is written by the session that builds it, never by a writer that does not (`drive_cardsupply`).

**4. The set-aside test.** A test fails, is added to a known-failures list "for now", and
is never fixed. The predecessor carried 2,221.
→ *Caught by:* a guard forbids skip and expected-failure markers. There is no list.

**5. The test that reads the live desk.** A test passes on the operator's machine because it
reads his real data or broker, or runs his PC's own tools (mypy 2.3.0 for the pinned 1.14.1, #2233).
→ *Caught by:* a guard on machine paths; `test_the_check_runs_the_pinned_tools`; GitHub runs it with none of it.
Twin: `lab/ladder_pool.py` forked on GitHub, spawned on the PC (I11): `test_the_pool_starts_its_workers_one_way_on_every_machine`.

**6. The second version of a file.** `_v2`, `_new`, `_fixed`, or a file named after the
session that wrote it. The predecessor had 1,218 session-named test files.
→ *Caught by:* a guard on file names. Git is the archive.

**7. Repairing forward on a broken tree.** A change breaks something; the next change tries to fix the symptom; the fix needs its own fix.
→ *Caught by:* the stop rules. A passing scene that fails stops all other work, and if one
attempt does not restore it the commit is reverted, never patched over.

**8. Two homes for one fact.** The same number, list or rule written down in two places,
which then disagree. The predecessor had three stop levels per position and two different
figures for the pot.
→ *Caught by:* the manifest; `test_constants_with_two_homes_never_rise`. Twins: `lab/promotion.py` kept its own excuses for a ladder
row's text (#206, #1876, I9: `test_an_old_row_without_its_authors_figure_is_never_promoted`); `desk/watch.py` told him what it did not do, and `desk/handpark.py` read his parked list its own way (cdd6dbf1, e81d6b8c) (#2065, #2836: `test_an_emergency_parks_its_line_with_no_hand`); `desk/simcity_fills.py` kept its own idea of how a fill was decided (the pound's folder #1733, an undecided rule #2212, every rule a daily one #3604), so each new kind of fill failed the replay live (→ it asks the rule's own door, `intraday.today` for a zoo scalp: `test_an_intraday_zoo_fill_replays_from_its_own_five_minute_bars_before_its_moment`). Twin: `lab/transfer.py`'s `scorer` re-built the first rung's cell judgement by hand (#1683, #3194, #3712), so each thing the ladder learned reached it by a later fix (→ it scores through `lab/ladder.py`'s one cell judgement). Twin: `lab/rulebook.py` made a rule from its catalogue row, its file and its text each its own way (#2219, #3543, R-RUNGS-64), so each way of asking met its own fix (→ one key per catalogue row, read once). Twin: `desk/bar_rounds.py` keeps its own copy of the daily round's checks before a buy, so each check the daily round had reached it by a later fix: the rate in pounds (#3763), a zoo's own holding (#4451), a parked or stale index (#5172) (→ card money-one-refusal-for-every-buy: every round asks `desk/day_send.py` `refusal`, its one home). Twin, 13 Dec: `desk/quality.py` tells a finding only as a sentence, and each reader works out from its words what is to be done, so each state first met live got its own fix: the Gateway's nightly restart (#5173, `startswith`), a cell every source answered empty (#5195), bars a venue's outage left out (#5198, `"in its venue's feed" in why`) (→ card data-finding-carries-its-kind: the kind travels with the words; until then each state has its own test, the last `test_five_minute_bars_missing_from_a_venues_last_session_are_pulled_from_the_broker_and_written`). Twins: `lab/tape.py` keyed a rule by its row (#2219), then by the class that runs it, one fact with two homes (→ one key, the running class); `lab/shuffle.py` was redefined fix by fix in what it draws (#2220, the author's-figure re-review) (→ the shuffle draws only the days its cell is shown).

**9. Documents breeding.** Summaries, notes, handovers and reports accumulate until no
one knows which is true. The predecessor had 728.
→ *Caught by:* a guard allows exactly ten documents and no others. Twin: builders' loose notes files outside the repository, where no guard reaches (`money-take-profit-thirds-landed.md`, 5 Dec); the notes hook denies a new loose note (`drive_hooks`, O296 row 32). Twin: reviews that ended as notes: six reviews 12 Nov-10 Dec, fifteen recommendations made three to seven times each, lost with their seats (4-week review R11) → a review lands as one PR of checks seen failing, never a notes file (`test_every_rule_names_a_check_that_exists`, now blind to no promise in any case).

**10. The silent failure.** An error caught and ignored, a default that hides missing
data, a check that prints nothing either way.
→ *Caught by:* lint rules forbidding blind exception handlers and silent passes, plus the
canon's "fail loudly".
→ *Debt:* a check that cannot fail is still possible to write. Only A7 — driving each
guard against a violation — catches that, and it is a practice, not a mechanism. Twin: `desk/quality.py` read the traded `LINES` while the desk polls more (b657b6d9, 1a7c7a12, data-quality-polled-lines), green over a studied line's gap. Twin: data-hover said '100% fresh, 0 gaps' while IB Gateway refused connections 09:18-12:40 (5 Dec); → `test_a_gateway_down_past_its_restart_reads_red_on_the_hover_naming_since_when` (read and run 13 Dec). Twin, 13 Dec: `desk/rounds.py` wrote a day's round down as made though every line due had been left out, so a venue that judged nothing read as one with nothing to buy and was not asked again that day; `desk/bar_rounds.py` dropped a line with no fresh bar unsaid (#5354, #5365, #5371). → *Caught by:* a round keeps what it judged, and one that judged no line is a fault, asked again at the next step: `test_a_round_that_was_due_and_judged_no_line_is_told_as_a_fault_never_done`, `test_a_five_minute_round_names_each_line_with_no_fresh_bar_and_one_that_judged_none_is_a_fault`. Twin, 14-16 Dec: 'GOAL BROKEN: the paper day did not count' went three nights to a coordinator seat that was not running, and no session started (15 and 16 Dec: conformance's NVDA and VUSA left at the broker beside the desk's book; 14 Dec: a halt from SimCity's Windows replace, pattern 19). *Debt:* the alarm starts the FIRST-LIGHT lane's session on that day's record itself, under a card-writer hold too (`drive_goalstarts`).

**11. The long job fixed one defect at a time.** A process proven only by running for days
(the grid's seven-day week, `lab/sweep.py`) meets each defect in its real run, one at a
time: built in #111, its proof found 14 minutes short of seven days in #118, a hung pass
able to stop the week for good in #125. Three changes in a row to one file.
→ *Caught by:* `lab/sweep.py`'s tests run a compressed week (minutes for days) through the
same code, a hung pass among them, so a defect shows there before the real run (twin: `lab/tune.py`'s pass log met each way a pass ends one at a time: ef1b8605 died, 16707e41 killed outright, grid-tune-names-died its died items; the ending is one typed record); and the
runner halts a lane whose second `fix` touches a file another `fix` touched in ten landed changes.
→ that halt read only the title, and #125 was titled `feat`; it now reads the files a fix touched (`drive_recurfix`).
Twin: `lab/montecarlo.py`, reading the ladder's, the grid's and the database's outputs, met each odd one live
(#1334, #1597; I14, a line the database lacks: `test_a_line_missing_from_history_is_a_named_fault_never_a_stop`).

**12. The blocked box handed out again.** A box that cannot be finished inside its lane
(seven days of time, a book not yet bought, another lane's change) is handed to session
after session, which do busy work that ticks nothing until the lane halts. On 14 November
three lanes (DATA, GRID, RUNGS) halted this way overnight.
→ *Caught by:* a box's note may say `waits: <request | date | operator>`
(`tests/guards/test_lanes.py` refuses any other value); the runner never hands out a box
whose wait is unmet, holds back a box its session says `Waits:` for or the doctor finds
blocked, and offers it again when the request is done or the date comes. The no-progress
halt stays as the backstop.
Its twin, seen 15 November: a card re-issued with a claim its fix cannot fit (spec-epon six
times, cell-line-only four). The runner's READY gate (xiv) refuses to re-issue a card whose
last run asked another lane for something, or named a file outside its claim, until the
claim changes or that request is done; it was driven against planted runs.

**13. Tuning the cleaner on live lines.** Each parked line's next odd bar drives another
rule into `desk/store.py` and `desk/store_parts.py`, or real prices into `desk/lines.py`: the
store fitted a line at a time (14 Nov: three rule changes in twenty minutes on six lines). Twins:
`desk/keeper.py`'s withdrawal of the days its judge drops (#855; #2088, VUAG 2019); and the writer,
`desk/bars_form.py`, on which source takes a held day (#861, #2361, #2404): the keeper reads a marked
day as unheld, the writer as held, so each re-clean met the gap live. → *Caught by:* the runner's
halt on a lane's second `fix` to a file within ten landed changes; `tests/unit/test_store_rules.py`
(#225) pins every store rule to a fixture row (R-RUNNER-43, #227); the hover names off-IBKR days;
`test_every_withdraw_rule_of_the_keeper_and_the_writer_is_pinned_by_a_row` each mark rule (27 Nov). Twin, 13 Dec: what the writer lets in was judged only where prices are read, so `desk/bars_parts.py` (#801, #841, #5278) and `desk/bars.py` learned one bad day at a time, a day in pence the last → the writer asks the store's own judgement of a unit before it keeps a day (card data-judge-one-unit-at-the-writer, #5278); `desk/bars.py` also holds three jobs, the writer, the reads and their time limit, so each one's fixes fall on one file (→ card data-price-reads-own-home).

**14. The judge fixed from the outside in.** `lab/ladder.py` took four fixes in ten changes
(#402, #419, #405, #410, #427): each review found a new edge in the one 400-line module that judges,
counts, keeps tapes and writes the table; no rung had a golden verdict pinned, so nothing showed a
drift until a reviewer read the code. → *Caught by:* the rung registry, the module split, the churn
guard. Twins: `lab/ladder_sets.py` (#1992, 9db3dee8, #2218), 'stopped part-way' reached the table as
text (→ a typed `Stopped`, `lab/ladder_pool.py`, O95 I5); `lab/verdict.py` (#2491, I3b, I7), one rule
rewritten per kind of row, each short a gate (→ one `verdict.answered`; #3443, #3458 no trades read as an answer: `test_a_trial_under_two_trades_is_thin_never_a_shuffled_fail`, `test_a_long_only_breakout_with_no_down_day_trades_is_judged_on_its_up_days`; `lab/stress.py` alike, an untested episode read as survived, #2254 hid in a PASS, #3419 the gap alone a PASS: `test_an_episode_the_rule_was_not_shown_able_to_trade_through_is_untested`; its bar a gap can breach: `test_the_gap_limit_is_capital_over_holdings_so_a_gap_past_a_lines_share_fails`, a gap alone over the limit FAILs, #3533); `lab/rung_regimes.py` alike (#2278 a tradeless half, #3458 the weather traded, #3563 each half's raw answer, so a true t=3 edge failed 192 of 300 runs): → each half through `verdict.graded`, its DOUBT counted in the row's one answer (#3518, rungs-declared-one-answer), `test_a_true_edge_whose_halves_are_each_short_of_two_errors_is_doubt_never_fail`; `lab/folds.py` (#2488, #2518),
a hole and an unrated day in one pre-flight (→ it reads holes only; a test plants both on one line);
`lab/market.py` and `lab/ladder_preflight.py` (#405, #2613, #2741, #2778), its pre-flight counted holes from a line's first held bar, the cell
from its window's start: two homes for one window (→ rungs-canary-faults' late market; #3434 one window, #3447 a named hole drops its cells only: `test_a_market_one_session_short_is_refused_by_the_preflight_never_faulted_in_the_cell`, `test_a_named_hole_in_the_market_leaves_out_its_cells_never_the_set`). Twin, 5 Dec: Mansfield and Zweig, declared 'on ratio bars', were fed share prices (`lab.spec.ratio_bars` has no caller); → the cell feeds them: `test_a_ratio_row_decides_on_its_ratio_and_trades_the_line`, a feed given to a ratio row only. Twin: `lab/rung_fit.py` (0973b702, 3e26b95b) and `lab/trawl_board.py` (8c125a42, 3b97b051) each met a held trade or a stale code late. Twin: `lab/history_bars.py`'s door and `lab/ladder_table.py`'s basket met each odd input one at a time (9266d120, 10e266e9; e6744ab2, ce2a1e16; rungs-known-on-prices). Twin: `lab/trawl.py` took rows the ladder leaves out, one kind at a time (20c42b8e not daily, 30262dbd a died line, grid-trawl-own-prices-only ratio and breadth rows on share prices; `lab/ladder_epon.py` already left them). Twin: `lab/chain.py`'s report counted trials from the set's table, written before its own variants (dddea951, 403393b3, grid-chain-counts-its-variants). Twin: `lab/trials.py` (#1507 variants, #2262 the catalogue row, #3420 folds and two windows): what one 'trial' is had no single definition, so each register's row shape was counted its own way and a family was charged for folds (→ one look per rule, line and window: `test_a_fold_is_never_a_trial_of_its_rules_family`). Twin, 13 Dec: the new ladder, `lab/judge.py` over the markets of `lab/worlds.py`, opened by each planned step in turn (#5341, #5349, #5360): #5360 read a line's units right and judged a recorded split on prices never mended, a 67% fall that was not there, met by the blind review before it landed. → *Caught by:* each step plants its faults first and the board asks every rung of every one (`test_the_board_names_for_each_planted_market_the_one_rung_that_must_refuse_it`); the prices a rung is handed are asserted, never only that none was refused (`test_the_command_refuses_a_line_of_two_units_by_name_and_judges_a_true_fall_and_a_recorded_split`). Twin, 13 Dec: `lab/judge_board.py`, the board of real strategies, was opened by four planned steps in one evening (#5402, #5412, #5416, #5426), each tested on planted prices shaped as that step supposed: the step that read real prices refused any ten funds that did not start on one day, as no ten do (#5412, mended in #5426), and the file that dates a strategy's settings is made from the settings of the moment, so one changed after a result would pass. → *Caught by:* the command is tested on funds that start on different days, one holed and one not held (`test_the_command_prints_the_four_strategies_scores_from_settings_filed_before_the_run_and_names_a_missing_fund`); *Debt:* the second, card rungs-judge-filed-settings-fixed. Twin, 14 Dec: `lab/judge.py` a third time in a morning (#5482, #5484, #5499), none a repair: each planned step adds its rung to that one file (luck asked of the real books, the years, the walk-forward), so every step meets this halt and the next fault would hide among them. → *Caught by:* a rung's pass rates are fixed on planted markets before it is written and its past faults are named (`test_an_edge_that_died_five_years_ago_is_refused_and_a_living_one_is_not`, `test_a_setting_fitted_to_the_whole_history_is_refused_on_years_it_never_saw`, whose one-setting guard, taken out, was seen to let the planted cheat through).

**15. The broker the pretend never met.** `desk/conformance.py` is the only code that
cancels, re-sends and trades beside the desk's book at the real broker, so each live run
found a broker behaviour the pretend lacked (orders refused as duplicates, #435; a stop
"triggered" by a cancel and a market sell, 16 Nov). Twin: `desk/order_times.py` met its rows one shape at a time (3abdaa6f, 2fe1a468); `desk/history.py` met IBKR's bar
answers one shape at a time (#739, #2053, #2460 a decimal volume); `desk/listing.py`, built for 22
lines, met the research list's 400 shares one answer at a time (#2264, #2492, 'RR.', 28 Nov).
→ *Caught by:* every run keeps its tape (the broker's own words); a step whose sides differ is
a finding (#557); `desk/conformance_parts.py`; history reads each bar field once, refusing an unknown
shape in IBKR's words; 'no unit' names each unlisted line. → one table, `paper.ANSWERS`: `test_every_gateway_code_in_the_answer_table_replays_to_its_one_typed_answer`, a code not in it named. Twin: `desk/backfill.py` (#612, #630, #3039 a silent gateway ending the whole fill): each source's refusal met live; `test_backfill.py` pins each to the next source asked. Twin: `desk/keeper_round.py` (#4683, #4748, then #5000) set how often an unanswered line is asked again one kind of refusal at a time: the broker's silence, its refusal, the archive's. → each kind's calls pinned (never answered: every call, `test_a_line_the_broker_never_answered_is_asked_again_after_six_tries_and_a_set_aside_one_is_not`; refused or the archive's: TRIES, `test_a_line_the_archive_refused_on_every_call_is_asked_no_more_after_its_tries_that_date`); *Debt:* the three rules are one inline expression in `keeper_round._due`, not a table. Twin, 16-18 Dec (PAPER's G13 halt): `desk/conformance_parts.py`'s `booked` decides whether shares the broker holds with no book are a conformance run's, and each kind of proof it takes was added only when a run died a new way live: under the run's own stop (#5659), from the fills the broker told with no stop left (#5754), from the run's saved `order_times` trail at price 0, known by "conf" in the order id (#5909); beside it `_limit` read the broker's own ending of an unfilled limit by its words, "Cancelled, 0 shares" (#5896). Each fix was right for its case; no test plants every way a run can end, so the next way met is the next fix. → each met case: `test_shares_under_the_runs_own_stop_that_no_book_records_are_booked_and_sold`, `test_a_share_the_broker_holds_with_no_book_and_no_stop_is_booked_from_its_own_fills_and_sold_and_one_not_its_own_is_left_named`, `test_a_limit_the_broker_itself_ended_unfilled_is_seen_gone_though_the_desks_cancel_names_nothing`; *Debt:* one table test planting every way a run can end (finished; died after the buy before its stop; died with its stop gone; died before its book was written; link dropped mid-sale), each asserting the shares booked once at their kept price and sold, the run's own kept trail the one proof (card paper-orphan-shares-one-table, the lane's writer cards it); until then `test_shares_a_died_run_bought_whose_stop_was_since_cancelled_are_booked_from_its_own_kept_fills`.

**16. The request rebuilt in parallel.** One piece of work reaches several sessions through
different doors and is built two to four times: on 16 November R-RUNNER-190 four times through
the card door, R-RUNNER-209 twice through a serial run, and the stop at the fill three ways (its
card, a serial run's own `stop_for`, and a book box needing the same broker method).
→ *Caught by:* the runner (outside this repository) never hands out a card or offers a serial run
a request that an open pull request names or an open card carries, and a branch can be held by
hand before its pull request exists. → an interface that three pieces of work need (here
`Broker.move_stop`) is carded first and the rest wait on it (runner `ready.py` IFACE_NEED; its drive `drive_iface`, RB-27).

**17. The decision asked again.** A session asks for approval the operator has already
given (RUNGS, 16 November: per-rung checks its 15 November ruling allowed), and waits; or
a runner session asks him a second time. The lane idles for half an hour.
→ *Caught by:* his rulings are recorded with their words in the coordinator's log and in
`docs/DECISIONS.md`, and the runner's halt holds the card, never the lane. → the runner answers a question
that matches a recorded ruling and never asks it (`asks.ruled`, RB-32; its drive `drive_ruledasked`). Twin, 8 Dec (O376): a seat fills in about an hour, and an order sent to it as a message died with it → an order lives only as an open-orders line (canon Part C); no check yet.

**18. The hand list beside the code.** A rule kept by hand drifts from what the code does: the
trading-path merge hold missed `desk/bars.py`, which the trading day imports (16 November);
conformance was scheduled inside the desk's rounds; a job pointed at a moved function; the hourly
report repeated a state long past. Twins: `lab/basket.py`'s own date lookup (#2217, #2353), then its own calendar, capital and stress book (#4695, #4814, #4854); `lab/ladder_table.py`'s `baskets` is the other half of that one: it handed the pool figures made a line or a trade at a time where the account holds one book, the worst line's stress (#4854), then each gain whole on the day of its sale (#4946) (#4827, a third fix in that file, was another thing: the results read twice) → `test_a_baskets_stress_is_its_pooled_books_worst_never_its_worst_lines`, `test_a_baskets_days_are_marked_to_each_close_and_a_holding_shows_the_fall_it_sat_through`. → a pool's folds, stress and five checks read from its one book (`test_a_baskets_folds_are_read_from_the_one_pooled_daily_book`, `test_a_rule_passes_on_its_five_checks_and_no_other_rung_holds_it`);
`desk/keeper_live.py`'s own list of spans, so 15m and 30m never came (O12); `lab/universe.py`'s
hand-typed list named lines the broker cannot (IAD, IHG, JMGI), so EPON waited (#2601, 29 Nov); `desk/live.py`'s gateway client ids, picked by hand per job, met two jobs on one id live (#2321; 7 Dec 226: London 0 of 13 kept, #3476). `desk/pnl.py` kept the words for its figure's base apart from the figure, so #2916 moved the base to the last record and left the words of #492, and Friday 11 Dec told a week's loss as one day's. That base is now a value given with the figure (#4933). `lab/ladder_parts.py` hands a judged line to its figures and its table piece by piece, by hand, and a piece was left out three times: a figure's bills bars (#3729, a loud fault), then a declared rung's answer (#3840) and a line's marked days (#4946), both a wrong answer with no fault. *Debt:* one record handed back, whole: the pool now goes in (`test_a_cell_is_judged_from_its_handed_pool_reading_no_other_lines_bars`), but a judged line still comes back as `Handed`'s two dicts and no test fails on a piece left out (rungs-pass-share-by-share, set aside 12 Dec).
→ *Caught by:* rounds kept once in the runner; the report reads now; `test_lab_basket.py` plants
edges; the roll copies all spans; Unlisted holes named (O142); one id per job, `test_every_job_that_talks_to_the_gateway_has_its_own_client_id`; an agreements.tsv row whose check is gone starts RUNNER (`drive_agreedrift`; G46/G47, 5 Dec). → the trading path is read from imports (runner `train.trading_path`, its drive `drive_tradingpath`, RB-14); the basket books on its venue's calendar (`test_a_sale_on_a_session_whose_market_bar_is_missing_is_a_named_hole_never_the_next_bar`).

**19. Replaced while read (Windows).** A writer replaces a file while a reader holds it
open, and Windows refuses ("Access denied", PermissionError): `desk/halt.py`'s writers took one halt file between them (26e21141, e048495a); `desk/records_kept.py` cleared a held leftover with errors ignored, so its copy failed later unexplained (eff38141, 61f2399a, paper-backup-leftover-named); the store's daily files, a
grid file, the runner's own request list, all on 16 November; and the shared clone's
`.git/config`, rewritten by its own readers (every session start tracked a branch there, 208
sections) until READY's reads failed (19 November).
→ *Caught by:* for `.git/config`, the runner writes it no more (its drive `drive_gitconfig`).
Elsewhere `test_file_replaces_never_rise` holds the replaces from rising (19 when written). *Debt:* one way to read and
write each shared file, readers and writer under one lock; never a retry or a sleep.

**20. A gate that can never open.** Twin, 14-17 Dec: card-writers.hold, a token stop with no lift, held every writer three days, so PLUMB's blocked card stood un-cut; a hold with no `lifts:` is now a FAULT (`drive_cardsupply`). A rule correct where written blocks its purpose where it
runs: the rehearsal barred on any trading date or held line (16 Nov), and `desk/trading_hours.py`'s window met each market's edge one at a time (#1280 New York's extended hours, 875180f8 after-hours past midnight UTC, paper-hours-whole-run a run longer than the window: one length, `command.RUN_SECONDS`); `desk/running.py` set London
in IBKR paper's dead window; `desk/placing.py` judged an intraday order by a daily one's sessions;
`desk/day.py` sized and capped the zoo by the desk's book (#2036, #2084, #2105; 23 Nov), `desk/day_money.py` summed the zoo's costs and open trades into the desk's day loss (#2168, #2410, #2819: one book, no typed owner per fill; `desk/clearance.py`, `desk/reports.py`, `desk/goflat.py`, `desk/day_zoo.py` (4ec79faa, c470f9ae) and `desk/broker.py` (6db391de, b920fe4e) each set a line's or a side's share apart its own way: 4bbe2692, a6bbc61c, a50843e0, f07452b3, 0039d9de); one line's
missing close stopped the whole day, and `desk/simcity.py`, `desk/simcity_parts.py` and `desk/simcity_incidents.py`,
whose promises pin a refusal's wording or re-sum the book (a gap's loss from an old buy price, #2799), were fixed with it each time (#1755, #1909, #2168, #2187). Twin: `desk/conformance.py` and `desk/conformance_tape.py` (#2760, #2763, #2775): one line's fault stopped every conformance run, met live one fault at a time (one switch for both markets; the switch pulled when no one is told, MSTR 15:25 3 Dec; an unpriced line drawn). Twins, 8 Dec: `desk/restop.py` (#3079, #3128, #3690) walks every held line in one pass, and one line's missing input (its side's stop, its Line in LINES) ended every line's re-stop (→ a named fault on the round's answers, the rest moved: `test_a_held_line_missing_from_lines_is_named_and_every_other_stop_moves`); `desk/running_parts.py`'s restart recovery (#1403, #2498, #3865) counted a line's shares as one side's, so a share only the zoo held got a second, desk stop (VHYG, MSTR, NVDA: `test_a_line_only_the_zoo_holds_under_its_own_stop_is_left_as_it_is_after_a_restart`; → one home, `paper.uncovered`: `test_the_shares_a_sides_stop_is_for_have_one_home_used_by_the_restop_and_the_restart`); `desk/simcity_checks.py` (#3293, #3377, #3696), a promise judging the day by its own reading (a London holiday, the capital) left a day unlived, so `day._kept` stopped the world (`test_a_gap_night_drawn_on_a_holiday_of_its_stopped_lines_still_keeps_the_days_record`).
→ *Caught by:* #462; the London round's test; zoo-due-session's; `test_day_standing.py`'s round test; conformance's streak and its FAULT line (`conformance_tape.streaks`), the send path's reconcile before the switch (#2880). Twins, 4 Dec: IDTL's stop move stopped desk-day 14:40-15:52 (#3128 → money-one-line-fault, #3131's incidents); the runner's daily clock, one step's ValueError ending the whole pass, hid READY 14:08-16:42 and could silence DESK DOWN (7719eb8, 1cce7d3: each step its own turn, `drive_hourly`). → the gap promise reads the halt by its type (`test_the_gap_promise_reads_the_halt_by_its_order_and_kind_never_its_words`). *Debt:* a rehearsal beside held lines (until then, the coordinator's go); SimCity's other promises are not shown to read the desk's types. Twin, 5 Dec: the ladder hold's lift named rungs-epon-first, a box only the held run can tick; a hold's lift is driven (`drive_holdlifts`). Twins, 8 Dec (O372, O375): a PR the train returned was pinned to the slot that built it, behind every hold (#3574 7 h, another 11 h); 11 holds written by hand or to a date in the runner's waiting list, lifted by no event (paper-zoo-stop-rests held after he lifted its park) → a returned PR is its lane's first work, a wait lives only on its card (canon Part C); `drive_flow`.

**21. The claim that drifts.** A session that cannot finish inside its claim moves the work
outside it instead of stopping (#857 rewrote a lab test, #902 took another lane's test name).
Twin: a claim too narrow from the start (#2608 changed the Broker interface, its caller unclaimed).
→ *Caught by:* the runner disarms a PR whose Claim line is not its card's (runner ops alone fix a
card's files); K1 holds an interface box until it names each `Class.member` and claims its callers. Twin: per-card file lists were guessed (22% of runs stopped on one, 8 Dec), so the lane wall replaced them: `test_a_lane_changes_only_its_own_files`; and a box naming a file its lane may not change is refused before a session is spent (147 of 174 empty runs, 3-10 Dec): `test_every_open_box_names_only_files_its_lane_may_change`.

**22. The done request handed out again.** A request found already met on main is left
open in the lane's list, so every later session checks it again and lands an empty change:
R-MONEY-49 four times (#741, #798, #888, #893), R-MONEY-36 twice (19 November).
→ *Caught by:* the runner keeps every id a landed pull request ticked and never offers it
again. Its root (20 November): the runner reads a done list one request per line, written
`- R-X-n: ...`, and DATA's run-on list (`R-PAPER-23 #294, -22 #505, ...`) closed nothing, so
41 of 100 merges in a day were empty re-verifications. → *Debt:* a check that every
request named under `### Done for other lanes` stands on its own `- R-X-n:` line.
A third root (22 November): a request written inside another's box, with no checkbox
of its own (R-DATA-60 in R-DATA-62, R-MONEY-48 in R-MONEY-35), rode into the host's text,
so DATA was handed it and answered it met 13 times in an hour, each answer dropped because
it was not itself open. → *Caught by:* the runner ends a request's text at the next
request, boxed or not (drive `drive_runon`).

**23. The order the broker may hold, forgotten.** A gateway blip arrives after an order is
sent (2110, 2157, 20 November 08:27): the desk called it never received and deleted its
note, or called it unknown and turned the kill switch on, and a market buy of 195 ISF sat
working at the broker with no record in the book until the operator released the switch.
→ *Caught by:* a disconnect after the send keeps the order's note for the next step to
cancel or book (R-RUNNER-389, #1008, `tests/unit/test_book.py`). → connectivity news
mid-send never pulls the kill switch (R-RUNNER-390, `test_gateway_news_of_a_broken_link_after_an_order_is_unknown_and_the_kill_switch_stays_off`); → the send path's own matrix, `test_an_order_the_broker_holds_is_never_forgotten_nor_bought_twice`; *Debt:* the SimCity matrix has 18 of 325 cells built (`test_the_table_names_every_class_and_moment_and_counts_what_is_not_built`; R-RUNNER-392). The same mechanism has
fixed `desk/paper.py` three times in ten changes (#373 the gateway's wait, #860 a market
order's wait, #1014 link news mid-send): the paper door learns IBKR's behaviour one live
fault at a time, never from a table of everything the gateway can say; the matrix is that
table.
The send path's side of it has fixed `desk/book.py` twice the same day (#1008 the going note
kept on a disconnect, #1031 a halt cancelling working buys) with a third change due (an order
the desk cancelled sent once more, pattern 25): what the desk knows of the orders the broker
holds (sent, working, cancelled by whom) was built for the day that goes well, and each edge
was met live. The same matrix, its rows run through `book.send`, is the table for it.

**24. A wait added inside a step, its caller's timeout left.** Each market order came to
wait 120 seconds for its fill (da70408), while the runner still killed the whole desk step
at 240 seconds: London's round died mid-send (20 November 08:22).
Twin: `desk/supervisor.py` (fe046e46, e4066de3) held the step by its own clock, not `paper.STEP_SECONDS`. → *Caught by:* the runner's drive `drive_atjobs`: the desk step's timeout is at least its
worst-case waits plus a margin (6 orders x 120 s + 60 s; now 900 s). Twin, 11-12 Dec: one time limit carried down `desk/paper.py` (bars, dial, talk, receive, the socket read) and its callers `desk/live.py`, `desk/keeper_live.py` one layer a fix, each met live at the next layer that re-wrapped it (#4718, #4745, #4778, #4780, #4785, #4891, #4897, #4905). → *Caught by:* `test_a_bars_answer_trickled_byte_by_byte_ends_at_its_one_deadline`. → every ending through every door in one test, `test_every_ending_of_a_conversation_reaches_its_caller_as_itself_through_every_door`. Twin, 12 Dec: `desk/bars.py`'s `within`, the store read's bound, met each way its worker thread ends at the caller (#4828 the clock; #4989 a stuck read held the job's exit; #5081 a fault printed a traceback): `test_a_job_whose_store_read_ran_out_its_limit_ends_at_once_never_held_by_the_stuck_read`, `test_a_line_never_held_is_refused_to_its_caller_and_nothing_is_printed`, each red with its fix undone. #5060 was another thing, the holder's note (#4629, #4857): `test_a_writer_refused_beside_a_roll_is_told_the_long_file_and_the_rolls_name`.

**25. The order the desk withdrew, never sent again.** An order id is fixed for its day, so
an order the desk's own recovery cancelled at 0 filled answers every later send with its
old Cancelled state: London's 09:00 round sent nothing (20 November).
→ *Caught by:* it is sent once more that day as `<id>-r1` (`tests/unit/test_book_retry.py`). Twin: `desk/rounds.py`'s round due again (#2569, #2735, #3813) took only ids stamped today, while a daily id carries its bar's session, the day before, so no carried or desk-cancelled order went again: a second home for 'today's orders' (→ the stamp dropped, `test_carried_orders_are_resent_once_at_the_next_step`).

**26. The file read whole that grew.** The ladder re-read every verdict it ever wrote at each
start: at 1.2 GB it held 12.8 GB, EPON idle nine hours (21 Nov); thirty-seven reads like it on main.
Twins: each SimCity day redid the desk's whole past (`desk/book_parts.py`, `desk/book_parts2.py`,
`desk/orders.py`: every fill re-priced), deep 2.8 h (27 Nov); `desk/history_write.py` rolled each
line's whole history under the store's one writer, narrowed one caller a fix (#2214 the keeper's round, 3 Dec the greenkeeper's). `desk/strategy.py` kept each rule's replay for tomorrow by copying every bar it had seen (#1687, #2410, #3415; the Sat deep night timed out in its deepcopy): its state is now the last bar and a count, `test_keeping_a_rule_for_tomorrow_costs_the_same_whatever_the_days_behind`.
Twin: `lab/batch.py` rebuilt every code's records on a resume (433f1f53, 1.4 GB) and its journal met each field late (e340d7b5, grid-journal-names-span). → *Caught by:* the ratchet `test_whole_file_reads_never_rise`; `book_parts.read_once` and `add`
(grown, never re-read), `book._summed`; SimCity's reads-per-day and flat-day tests. *Debt:* the remaining
whole-file reads (thirty-seven when written; the ladder's trials register is streamed, R-RUNNER-432) not streamed; a roll from what a pull brought, every caller (one rule). Twin, the PC: orphan job trees held 36 GB and 47 idle model engines 13.4 GB (10 Dec), so EPON froze at 91-97% memory each trading step; the runner's census ends an orphan in its own job copies (`drive_censusends`, its batch 2). Twin, 16-17 Dec: `lab/trawl_board.py` and `lab/trawl.py` kept every line's trades for each setting in memory, so the board's memory grew with the lines judged and each fix met one more holder of those trades (#5656 the line's results, #5759 the pool, #5761 the luck test, #5772 the pool's daily book); the trawl died of MemoryError 16 Dec 06:36 and 17 Dec 23:45. → *Caught by:* a setting's pool keeps running totals and its daily book, one size whatever the lines, `test_a_settings_pool_gives_the_boards_figures_from_running_totals_and_stays_one_size`; *Debt:* the board's peak memory flat for three times the lines (card grid-trawl-board-memory-flat).

**27. The folder guessed from another.** `rates` read the store above the records folder
`desk/command.py` gave it: true live, false in the rehearsal (records two deeper), so Monday read
NO-GO (22 Nov 18:06); conformance, `desk/simcitycmd.py`, `desk/command_parts.py` (8ab0ff43, ba0d9b19: the pound) and the fills replay guessed alike. Twin:
`desk/day_parts.py` read old records by names never written (#1967) and the day's loss from the
last record of any date: Friday's refused every Monday buy (23 Nov). → a loss carries its date: `test_a_loss_carries_its_date_so_fridays_never_refuses_mondays_buy`.
→ *Caught by:* each caller names its home; the rates stubs fail when handed a records folder;
`tests/unit/test_day.py` reads the live pre-FX records; #2039 plants Friday's loss on a Monday.
**28. The per-line guard written call by call.** Twin, 17 Dec: `desk/placing.py` met three conformance shapes in one afternoon, each stopping both order tests: a cancel the broker was silent on pulled the switch (13:33), one account read mid-fill called a buy bare (15:10), two of the desk's own stops on a line refused every clear-up sale (15:15) → cards paper-cancel-silence-never-kills, paper-buy-judged-by-its-own-fills, paper-sale-under-several-own-stops. `desk/restop.py` walks every held line in one pass, and each call it makes to the broker got a guard of its own, naming the line, only after that call's fault was met (#3079, #3690, #5232, #5301, #5331; the broker's list of stops was queued next), so every call still unguarded was the next fix. → *Caught by:* each met case, `test_a_broker_fault_on_one_lines_profit_names_it_and_every_other_line_goes_on`. *Debt:* one door that every broker call for a line goes through, failed call by call in one test: card money-one-door-for-every-stop-call. Twin, 13 Dec: `desk/placing.py`'s cancel raised an error when the broker refused one order, and each caller caught it its own way: a sale held back every line and pulled the kill switch (#5289), the orders already cancelled beside the refused one were lost (#5303), and the sale went on catching it until the cancel gave one answer of what ended and what was refused (#5392). → *Caught by:* `test_the_kill_switch_a_sale_and_a_stops_move_each_read_one_cancel_answer_and_none_catches_a_refusal`. Twin, 13 Dec: `desk/running_notes.py` keeps one file that is at once what he is told and what the desk acts on (a recovery reads there which stops are not yet back), and each use was met by its own fix: rewritten whole at each note (#4132), a row cut short (#4315), then a rule on telling him less that forgot a stop not yet put back (#5406, refused before it landed). → *Caught by:* `test_a_note_is_appended_and_the_record_before_it_is_never_rewritten`, `test_a_note_row_cut_short_is_named_by_its_file_and_row`, `test_a_refusal_after_a_recovery_is_told_anew_and_owed`; *Debt:* card paper-put-right-once-a-day-by-its-words.
**29. Shares owned worked out from order-id text.** A died conformance run never records what it holds, so `desk/conformance_parts.py`'s `_kept_fills` and `booked` work its shares out afterwards by matching order-id text in its saved trail: `"conf"` in the id (#5909), then `conf[89]` as its sales (#5947, an earlier run's buy and sale hid a later run's stray shares), then `conf[2589]` and a run-stamp regex, the latest run only (#5988, several runs of one line in a day and an earlier run's stop sale). Each new way a run ends, or new mix of runs on a line in a day, was met live and got its own fix (three in a day, 18-19 Dec; next queued: a buy accepted but never reported filled). Twin, same file: the conformance limit's cancel met a link lost after the send only live (#5963), the broker met one answer at a time as in 15. → *Caught by:* `test_every_way_a_conformance_run_can_end_leaves_the_shares_booked_once_from_its_own_trail`, `test_the_486_nvda_a_died_run_left_are_booked_from_its_own_run_never_from_the_runs_its_stop_sold` (#5988), `test_a_link_lost_after_the_limit_was_sent_cancels_it_when_the_link_is_back_and_the_run_ends_clean` (#5963). *Debt:* one typed parse of a conformance order id (run, step, side) read by every reader, no order-id regex left in `desk/conformance_parts.py`, and the every-way table grown to several runs of one line in a day, each ending a different way (finished; died after the buy; died with its stop gone; died buying, accepted, no fill reported; link lost mid-sale; an earlier run sold by its stop): card paper-died-buy-booked-from-its-accepted-order.
