# The grid lane

The grid lane's own decisions, each a dated `###` entry saying what was decided, the
options, why, and the evidence; newest last. Only this lane's scribe writes here, so no
other lane's pull request touches these lines. Held to a size a session reads whole
(`BUDGET.json`, `max_lines_per_lane_doc`): when it is full, the scribe folds the oldest
settled entries into one short summary entry; git keeps every word.

## Decisions

### 2026-11-13 — the fast grid engine: it holds what the desk holds, or it refuses

**Decided.** The grid engine (`lab/grid.py`) works out, for one strategy on one line, whether
it is in the market after every bar, on whole arrays at once. It is a second implementation
of the five rules, so it stays only while a parity test shows it holds what the desk's own
engine holds after every bar (canon B2). Where it cannot be sure it raises `TooClose` and
gives no answer: the desk's own engine must decide that cell.

**The choices, and why.**
- *The arithmetic.* The desk works in exact decimals at 28 digits; numpy works in floating
  point, which is fast and rounds at about 16. Options: trust floating point and accept a
  rare different answer; do the grid in decimals too (no faster than the desk); floating
  point that knows when it cannot be sure. Chosen: the last. Prices become whole numbers of
  the line's last decimal place; while a rule's sums of them stay under 2**53 they are
  exact and a tie is a true tie, called as the desk calls it. Everything else (prices as
  long as the archive's seventeen digits, Wilder's smoothing) is trusted only when the two
  sides differ by more than one part in a thousand million of the prices they were worked
  out from, ten thousand times further than rounding can move them. Closer than that is
  refused, never guessed. Prices too long for the desk's own 28 digits to add exactly are
  refused whole. On prices like the archive's nothing was refused; on made-up prices on a
  coarse tick, a close exactly on a Supertrend band is.
- *A refusal is not a failure.* The desk's engine is the truth and the grid is its
  shortcut. When the unit of work is moved onto the grid, a refused cell is run by the
  desk's engine, the one other path, and its record is the same record.
- *What it answers.* Options: the desk's `Decision` for every bar; the position after each
  bar as an array. Chosen: the array. Making one object per bar costs more than the rules
  do, and a cell needs only the days a position opens and closes.
- *The settings.* The five rules at their published settings only. The desk's rules take
  no settings, so parity at any other setting cannot be shown yet; a grid over settings
  waits for the desk's rules to take theirs (asked of the money lane in `docs/STATUS.md`).
- *The golden data.* The series in the money lane's `tests/unit/test_strategy.py` on which
  a second implementation written apart agreed with the desk (five walks of 1,200 days and
  two short jumpy series), read from that file, never copied; each also cut short either
  side of every rule's warm-up. Beside them, three walks of 1,500 days at prices as long
  as the archive's, since the golden series sit on a 25p tick and real prices do not.

**Evidence.** The parity test was seen failing first (no engine), and each later fix's test
was seen failing on the engine before the fix. On the golden series the grid answers 477 of
490 askings (seven series, five rules, fourteen lengths) and refuses 13, every one a close
exactly on a Supertrend band; the test holds that count. Measured from outside the
repository on 4,000 days of one line: the desk's engine about 100 ms for the five rules,
the grid about 6 to 8 ms, after 17 ms once per line to read the prices in.

Two blind reviews, each comparing the grid with the desk on thousands of random series of
its own making. The first found one wrong answer: an RSI on days that move a
thousand-millionth of the price, where the day's change is mostly rounding (53 of 1,201
placements wrong). The second, of the repaired engine, found two more: a Supertrend band
when a close sits far outside its day's range, and exact ties called among prices of 26
digits and more, which the desk's own 28 digits cannot add exactly. None arises on prices
like the archive's, but the rule is never a different answer, so each was made a failing
test and fixed at its cause: a comparison's margin is now measured against the prices it
was worked out from, and prices too long for the desk are refused. The second review's
whole comparison was then run again on the repaired engine: twelve kinds of series, 120 of
each, every rule, no difference from the desk and no error; its three searches that had
found wrong answers found none. There was no third blind review.

Deliberate breaks: 64 in the first round, 42 caught. The 22 left showed that a bar on which
a rule would enter and would not stay never arose in any test, that five safeguards
(a tie on each Supertrend band, the RSI's tie, the edge of exact arithmetic, the margin
itself) were held by none, and one piece of code that could never run, since removed.
Tests were added and those breaks driven again: all caught. What still survives, each
recorded in `docs/STATUS.md`: breaks that cannot differ (a tie's direction where ties are
already refused), a more cautious margin, and a few no series found can show.

### 2026-11-13 — the unit of work on the grid: one record, whichever engine answered

**Decided.** A cell's trades (`lab/cell.py`) now come from the grid engine's answer, and from
the desk's own engine whenever the grid refuses (`TooClose`). The record is the same record
either way, and the same as before the change.

**The choices, and why.**
- *Does the record say which engine answered?* Options: mark each record "grid" or "desk";
  say nothing. Chosen: nothing. The grid is kept only while it holds what the desk holds, so
  the answer does not depend on who gave it, and two records with one key must be one
  result. A count of refusals belongs to a pass's log, when a pass exists.
- *What goes to the desk's engine.* Only a refusal. Any other error from the grid is a
  fault and fails the cell loudly (the batch records it and carries on); the desk's engine
  never hides it. A test holds this.
- *The code version.* The grid's file is reached through the cell's imports, so a change to
  the grid changes every key and every result is run again. numpy's own version is not in
  the key; it is pinned in `requirements.txt`.
- *Trades from positions.* The grid answers "in or out after each bar", so a trade is now
  the day the position turns in and the day it turns out, on both paths; the desk's
  decisions are first read into the same in-or-out list.

**Evidence.** The test was seen failing first (the cell never asked the grid). It runs each
of the five rules on three golden series: on the long walk the desk's engine is never
asked; on each of the two jumpy series it is asked exactly once, for the Supertrend cell
the grid refuses; every trade day is the golden one. A blind review rebuilt the old code
from the diff and compared 88,815 cells (5,921 series, five rules, three windows each, each
once as it runs and once with the grid made to refuse): no difference and no error;
nothing blocking. Its test gap (any error, not only a refusal, could have been sent to the
desk's engine unseen) is closed and was seen failing; the rest is in `docs/STATUS.md`.
Twenty deliberate breaks of the new code: nineteen caught, the twentieth being that same
gap, caught since. Measured from outside the repository on 4,000 days: a cell about 25 ms
for any of the five rules, where the desk's engine alone took 90 to 100 ms; 17 ms of the
25 is reading the line's prices in, paid again by each cell.

### 2026-11-13 — a cell names its line and venue (R-DATA-1)

**Decided.** A cell holds the whole `Line`, not symbol plus venue. Options: the Line; two
strings. Chosen the Line: the data lane asked for it, the first rung needs the line's facts
(currency, leverage, UK tax) to price a trade, and they then have one home.
- A cell does not check its line against the research list. Options: check membership; trust
  the typed Line. Chosen the latter: checking would put the list inside every result's code
  version, so adding one ticker would re-run every kept cell; a line with no stored prices
  already fails its own cell loudly and the rest carry on.
- A symbol alone is still accepted, meaning one of the twenty. Options: break the rungs
  lane's tests, which this lane may not edit; hold the change until they move, which they
  cannot do first; accept both for now and ask them to move (R-GRID-2). Chosen the last; the
  door is named as temporary in the code.
- The journal names a cell by strategy, symbol, venue and window; a kept record is found by
  those plus the code and data versions. The line's other facts are not written: the days a
  rule bought and sold do not depend on them.

**Evidence.** Four deliberate breaks, each caught and undone: every line read from the US
folder; the journal leaving the venue out; a kept record never found; a cell given a line
quietly taking the trading line of the same symbol. Blind review, nothing blocking.

### 2026-11-13 — the grid lane's open boxes ordered for the runner (#71)

**Decided.**
- The cell's key (BT-04) comes before the first pass. Options: keep the book's order (pass
  first, key later); move the key up. Chosen: up. A change to the key re-runs every kept cell,
  so changing it after a pass over the research universe would throw that pass away.
- Auto-tune lives in `lab/tune.py`, not inside `lab/batch.py`. Options: grow the batch
  service; a new module around it. Chosen the module: auto-tune and the venue box then share
  no file, two sessions can build them at once, and the batch keeps its one job.
- The pass lives in `lab/sweep.py`: it owns which cells make a pass and the busy flag the
  runner reads (`autotune.json`).
- grid-weekend claims every file of the lane (`*`): making a sweep fast enough can touch the
  engine, the cell and the batch alike, and it is last, so running alone costs nothing.

### 2026-11-13 — a key per rung (grid-key, #88)

**Decided.** Each rung (a module of `lab/` that builds on the cell) has a code version of its own, covering every file it reaches; the first rung reaches the cost model (`desk/orders.py`), so a change of costs moves every verdict's key and leaves the trades' keys alone.
- *One key or a key per rung?* (a) fold the cost model and every rung's code into the cell's one key; (b) a key per rung. Chosen (b): under (a) a one-line commission change re-runs every trade search, hours of work, though the days a rule bought and sold cannot depend on costs. Under (b) a change re-runs exactly what it touches.
- *The cost model's version.* A number someone must raise, or the code's own text. Chosen the text: a number kept by hand is a rule in prose.
- *Chained, not swapped.* The rung's key hashes the record's code with the rung's, so trades made by older code never pass for this code's under a verdict's key.
- *When read.* First asked, or at load. Chosen at load, every rung at once: the first showed a cost model edited after the process loaded the old one.
- *What is a rung.* A `lab/` module reaching the cell through its imports; any other name is refused, no list kept by hand.

**Evidence.** Test seen failing first; 27 deliberate breaks, 27 caught; a blind review's one blocking finding fixed. Open: nothing stamps a verdict with the key yet (R-GRID-3).

### 2026-11-13 — the auto-tune: finish the kept work (grid-tune, #94)

**Decided.**
- *Which branch.* The kept branch, or a fresh one. Chosen the kept branch, as the restore instruction says, keeping the earlier three commits.
- *Finish or delete.* Chosen finish: complete, green with main, review found no blocker.
- *The review's minor findings.* Fix now or carry to grid-pass. Chosen carry: none is wrong behaviour today and the change sat at 296 of 300 lines allowed.
- *UK clock.* `tune.spare` works out summer time itself because the calendar keeps its rule private. Keep and ask DATA for a public one (R-GRID-4), or wait. Chosen keep: proven on both sides of both hours.

**Evidence.** 18 deliberate breaks, 18 caught; proven with the real Windows ceiling (a gigabyte cell under 400 MB was refused and the rest finished); blind review found nothing blocking.

### 2026-11-13 — the grid's first pass (grid-pass, #102)

**Decided.**
- *What "every setting" means.* (a) whatever the desk's engine can make (`strategy.STRATEGIES`, five today); (b) settings invented in the grid. Chosen (a): the grid is trusted only where it matches the desk's engine (canon B2); settings are MONEY's (R-GRID-1).
- *The unit handed to a worker.* A cell with a shared journal, or a ticker with a journal each. Chosen the ticker: prices read once instead of five times and two workers never write one journal.
- *Which tickers.* Only the 864 clean ones, or all 1,065 through research's own reading. Chosen all 1,065: DATA built that reading for it (R-DATA-7), and a parked ticker can still be studied.
- *Window.* The whole history, one window per cell; folds are RUNGS'.
- *The research store.* A scratch folder rebuilt from cached answers, or a permanent home now. Chosen scratch: the home is DATA's box (R-GRID-5) and kept cells do not depend on it.
- *A ticker listed twice is refused*, not quietly counted once: a repeat is a mistake in the list.

**Evidence.** The pass run for real: 5,325 cells run and kept in 200 s, none failed; a second pass ran none, in 45 s. 14 deliberate breaks, all caught after the test was strengthened; a blind review's one blocking finding fixed.

### 2026-11-14 — the grid's week: who starts it, how it runs, what breaks it (grid-week, #111)

**Decided.** By the GRID lane as the desk's mentor, no one watching.
- *Who starts the seven-day run.* This session, now, detached, from a pinned copy of the code, or a command left for the operator. Chosen now: the box cannot close for seven days, so each hour unstarted is an hour later; paper research only, below-normal priority under the memory ceiling, one process to end. His ruling: always go with recommended.
- *Ticks: none.* Tick when the service runs, or when the log shows seven days. Chosen the log: "runs seven days" is a measurement nobody has seen. Recommended to the scribe: let grid-declared start now, as it waited on the shared file, not the week.
- *Each pass in a fresh process*, not one long-lived process: five lanes change code day and night, and a crash or leak should cost one pass, not the week.
- *A pass every hour*, not back to back or daily: prices change daily and code a few times a day; hourly picks changes up and leaves the PC to the lanes.
- *What breaks "without stopping".* A failed pass, a pass holding no cell, a gap over an hour. Chosen to break on a failed pass: a service alive and producing nothing is not the grid running. One dead ticker does not break it.
- *The window ends today*, so each midnight every cell is new; the cost is growth of results (Found, not fixed).
- *A failed cell is written once*, only where the outcome differs from its last line; a cell's last line is its outcome now.
- *No time limit on a pass*: any number is a guess; a hung pass writes no line, so the log shows the stop.

**Evidence.** 36 deliberate breaks over two rounds: 30 caught at first, 4 after strengthening, 1 changes nothing, 1 left uncaught (named). Two blind reviews; two blocking defects fixed. Real run: 5,325 cells in 3 min 58 s; a short week of four passes read 17 min 50 s.

### 2026-11-14 — what "seven days" is measured to (grid-week, #118)

**Decided.** By the GRID lane as the desk's mentor, no one watching.
- *The measure.* (a) loosen it, counting to the last pass's start plus an hour; (b) have someone start one more pass by hand on 20 November; (c) the week runs until a pass has ended its whole length after the first began. Chosen (c): the measure is honest; a proof needing a person at the right hour is no proof for a desk no one watches.
- *Restart the running week now.* Chosen now, between two passes: the gap was ten minutes, inside the hour allowed, so the count carried on. His ruling: always go with recommended.
- *The earlier short passes count*, from 22:45 UTC on 13 November, as the rule reads; either reading passes seven days, the run going to 21 November 00:44 UTC.
- *Ticks: none*, as in #111.

**Evidence.** A clean week read 6 days 23 hours before the fix (seen failing first), exactly seven after. 10 deliberate breaks: 9 caught, the tenth after one line strengthened. One blocking review finding fixed.

### 2026-11-14 — a limit on a pass of the week (grid-week, #125)

**Decided.** By the GRID lane as the desk's mentor, no one watching.
- *A limit, and its length.* #111 chose none. Options: (a) none; (b) a few hours; (c) 48 hours. Chosen (c): the desk already requires a full sweep to fit a weekend (LAD-10), so a longer pass has failed that whatever the week does; a hung pass was the one failure the week could not survive alone. A short limit refused for #111's reason. Cost: a hang costs up to two days.
- *The running week stays on its pinned code.* Options: (a) restart it between passes as #118 did; (b) leave it. Chosen (b): a hang breaks the count either way, so the change cannot save this run; a restart risks a clean count.
- *The busy flag stays the pass's own.* Options: (a) the week writes "not busy" after ending a pass; (b) the next pass writes its own. Chosen (b): a second writer could end the week on a refused write and could say "not busy" over another pass.
- *A hung pass is a failed pass in the log*, so it breaks the unbroken time (#111's rule).
- *Ticks: none*, as #111 and #118.

**Evidence.** A real pass ended at a 20 s limit (error at 20.0 s, no worker left, lock free); the next pass ran whole (5,325 cells, 115 kept). 11 deliberate breaks, 9 caught; uncaught: the limit multiplied, and the count read from a successful pass's file (the real pass is the evidence). Blind review: nothing blocking; pipes replaced by files so a leftover worker cannot hold the week.

### 2026-11-14 — the week waits; the blocking request first (#171)

**Decided.** By the GRID lane as the desk's mentor, on his standing ruling "always go with recommended".
- *grid-week waits until 20 November; the lane carries on with the boxes after it.* Options: hold the whole lane; or let the run go on and build grid-declared, then grid-weekend. Chosen the second: the run needs nobody. The running process is left alone.
- *The blocking request alone.* Options: R-RUNNER-4 alone; or with grid-declared. Chosen alone: another lane was blocked, and the canon allows one objective a session.
- *AAPL and NVDA stand in for SPY and QQQ*: both US lines in dollars at leverage 1, so no test's meaning moves.

### 2026-11-14 — an unlisted held ticker (R-RUNNER-19, #197)

**Decided.** By the GRID lane as the desk's mentor. Options: (a) skip it; (b) a plain line in its venue's currency, London shares charged stamp duty, US none; (c) look facts up elsewhere. Chosen (b): nothing is dropped and the cost is the cautious one; duty-exempt London funds are slightly over-charged in this study only.

### 2026-11-15 — the transfer study and the rule book (R-RUNNER-82, 89, 128; #263, #281, #360)

**Decided.** By the GRID lane as the desk's mentor.
- *Transfer study:* own module `lab/transfer.py` rather than a flag on the 268-line sweep. Variants are only the plateau centre of a fitted grid, never by eye. Resumable by kept cells; first-rung judging recomputed on a rerun. Window and rates are set 1's, so a dollar line with no rate is counted as not judged.
- *Rule book:* a file with no EPONYMOUS is skipped (refusing would fail every Cell, five included, while 14 files lack it); the ladder already refuses such a file by name.
- *Catalogue specs:* the catalogue is a subset of the Python names, so "exactly the rules it names" is read as: every catalogue name is a Python rule, none invented. Not folded into `rules()` (a SpecRule is not a Rule class; only the five are A-GATE candidates).

### 2026-11-15 — fast engine tested on built rows; the memo keyed by identity (R-RUNNER-140, 167; #330, #359)

**Decided.** By the GRID lane as the desk's mentor.
- *"EPON rows" read as spec rows* (`lab/spec.py`): the catalogue does not exist yet. Options: wait (blocks the box) or test on built rows now (chosen); the catalogue's rows join by adding them to ROWS.
- *The data-version memo* is keyed by (line, end) guarded by the identity and length of the bars object, because placebo and shuffle callers pass different bars for the same line. Plain (line, end) would give wrong keys there.

### 2026-11-16 — a rung's key narrowed; the pass declared; time measured (R-RUNNER-170, grid-declared, grid-weekend; #372, #399, #403)

**Decided.** By the GRID lane as the desk's mentor.
- *Key:* exclude files that themselves reach the rung (no list to keep) rather than a fixed list of orchestration modules (a second home for a fact). Kept rows get a new key once.
- *Default pass = declared universe*, not the research list with a flag: transfer is never a verdict. Lines matched by full Line, not symbol.
- *Pass time* is a field on `Pass` (a separate timer script would be forbidden scaffolding).

### 2026-11-21 — the week's failing cells: ask the runner for fresh code, not a guard in the sweep

2,810 cells failed each hourly pass because the week's clone ran pre-#1210 code on a store the nightly refresh had
rewritten in the new format. Options: (a) make `lab/sweep.py` refuse a store newer than its code, (b) have the runner
update the week's clone before each pass, (c) wait. **Decided (b)**, as R-GRID-8: the code a pass runs is the runner's to
supply, and (a) would guard a symptom; (c) loses days. The grid-week wait is 2026-11-28 (seven unbroken days from the restart).

### 2026-11-22 — variants run as cells; the transfer study stays on the five

R-RUNNER-362: `sweep.cells()` now adds a cell per variant of each rule declaring the line (`desk.strategy.VARIANTS` joins the
rule book; a variant named like an existing rule is refused). Question: should `transfer=True` include the variants?
Options: (a) include them; (b) keep transfer on the published five. **Decided (b)**: the request says the fast grid stays on
the published five and transfer is on STRATEGIES; variants go through the desk engine unchanged (no edit to `lab/cell.py`).

### 2026-11-22 — the grid-week wait stays 2026-11-28; no stale-clone guard in lab/

#1555 traced the 2,810 failing cells (`ValueError: Invalid isoformat string: ''`) to the week's own clone, frozen at 6793651f
(14 Nov, before #1210); main's code reads the new store's blank-day fault rows and the same cells do not fail there. Options:
(a) change `lab/` to guard against a stale clone (growing process code, refused by A1.7); (b) leave it to the runner's clone
update (R-GRID-8). **Decided (b)**, on his words "always go with recommended". The 15 Nov 11:22 to 21 Nov 00:21 stop left no
record (week-out/err empty); consistent with the week job being down until restarted.

### 2026-11-22 — a raising pass is logged; failures name their causes (grid-week; #1562, #1563)

2,810 cells failed each pass with `Invalid isoformat string: ''`, no location: pre-#1370 code in the week's stale clone.
Options: (a) restart the seven days now; (b) wait for the clone to reach current main; (c) make cell code tolerate the old
format (rejected: a second path). **Decided (b)**, wait stays 2026-11-28, on his "always go with recommended". Also: `week` logs
a pass that raises as an error row and carries on (an unlogged exception was one route to the 15 Nov stop); each pass line
carries `why`, its three commonest errors with counts. The stop's exact trigger is unproven.


### 2026-11-22 — old .faults notes skipped in held() (grid-week; #1612)

2,810 cells (7,650 in the held folder) failed because #1555 dropped `held()`'s `.faults` filter, believing the store no
longer wrote those notes; 348 LSE and as many US `*.faults.csv` notes still sit beside the bars and were swept as tickers
(`KeyError: 'day'`). Options: (A) delete the old files (deletes data, not GRID's to do); (B) skip them in `held()`.
**Decided (B)**, recommended, on his "always go with recommended". Remains: the runner restarts the week job on current
code; the grid-week wait stays 2026-11-28; old rows of the phantom journals in grid/held are inert.

### 2026-11-22 — grid-week wait kept after the stale-clone finding (#1700)

The 2,810 failures are `ValueError: Invalid isoformat string: ''` from the week's pre-#1210 clone (lines without
`[file:line]`, so before #1370); on current main the same cells run. The 15 Nov 11:22 stop left empty logs, no trigger
provable. Options: (a) re-date the wait; (b) drop it; (c) keep 2026-11-28. **Decided (c)**, recommended, on his
"always go with recommended". Remains: the runner brings the clone to current main and restarts the week.

### 2026-11-22 — only the sweep failures of a two-part card done (#1748)

The card's first item (why 2,810 cells fail) was done: the cause is the week's pre-#1210 clone against the new-format
store, and the pass line now carries the causes. Its second item, R-RUNGS-34 (`rule()` with `[`), is already met on
main (`lab/rulebook.py`). Options: (a) do both; (b) the sweep only. **Decided (b)**, recommended, on his "always go with
recommended". Remains: the runner brings the clone to current main and restarts the week job.

### 2026-11-23 — grid-week wait recorded as 2026-11-28 (#2007)

The 2,810 failed cells were journals written on 21 Nov by the old door that read the store's CSV (`Invalid isoformat
string: ''`); current code on 3IN gives a Record, so they heal on the next full pass, and the `.faults` journals are
fixed by #1612. The week stopped 15-21 Nov because a raising pass ended the job; #1562 logs it and carries on. Options:
wait for the date, or run again earlier. **Decided** the date, recommended (his 13 Nov "always go with recommended"):
the root causes are fixed on main and a full week needs a clean run.

### 2026-11-23 — grid-week wait kept at 2026-11-28 (#2021)

#2007 dropped the `.faults` filter, so each line's `<SYM>.faults.csv` note was swept as a ticker (about 2,810 of 5,325
failing cells); #2021 restores it with a test. Options: start the week sooner, or wait for the date. **Decided** the date,
recommended (his standing "always go with recommended"): the runner holds the box to that date. Remains: why the job
stopped 15-21 Nov (no log), held lines from the history database alone.

### 2026-11-23 — catalogue-only rows made into rules inside rulebook (#2104)

A catalogue row with no `desk/eponymous_*.py` twin was refused by `specs()`. Options: make the rule through
`variants.rule` (takes bracketed names only, outside the claim), or a tiny `SpecRule` subclass in `lab/rulebook.py`.
**Decided** the subclass, inside the claim. `specs()` keeps an unused `folder` argument for `lab/ladder.py:384`.

### 2026-11-26 — chain.py skips the pooled BASKET row (#2190)

A catalogue row for the pooled BASKET is no tradable line. Options: skip it, or refuse it. **Decided** skip.
Ranges ignore a row's own catalogue ranges and use the published value (x2/3, x3/2).

### 2026-11-26 — chain.sweep picks its plan by tag (#2202)

Options: pass a Plan, or look it up by the set's tag in EPON and LEV. **Decided** tag, as the request's signature. The test patches `published.proven` and the ranges, because the real ladder refuses a variant name (R-GRID-9, to RUNGS).

### 2026-11-26 — chain.report uses plateau.choose for the centre (#2227)

Options: add `variants.centre` (outside the claim; rejected), or call `plateau.choose` on a ranged copy of the row. **Decided** `plateau.choose`: the centre has one home, plateau. The request named `variants.centre`, which does not exist.

### 2026-11-27 — lab.chain chains only the known sets (#2247)

Options: chain every json in ladder/sets, or only the sets `chain.sweep` knows (EPON, LEV). **Decided** the known sets: grid-transfer.json and *.cells.json are not set tables. A failed chain does not fail the sweep pass (its line says so), since a failed pass would lose its count line.

### 2026-11-28 — the stale clone refused in the sweep, and the wait moved to 29 Nov (#2430)
Options for the week's clone running pre-#1210 code: (a) the sweep refuses a pass whose home is behind origin/main; (b) the runner brings the clone to main (R-GRID-8, still open); (c) wait. Chose (a) and (b), as the box says (his "please always go with recommended"). The grid-week wait: re-date, drop or keep; kept, re-dated to 2026-11-29 because its run ended BLOCKED.


### 2026-11-29 — grid-week wait dated 2026-11-28 (#2638)

Options: leave the wait at 29 Nov, or date it 28 Nov as the runner's hold ordered. Chose 28 Nov (his "always go with recommended"): the cause of the 2,810 failures is found and fixed on main, so only the clone's restart is outstanding.

### 2026-11-29 — an overnight trade's sale day is the next bar's day (#2648)

Options: price the sale on the same day as the buy, or on the next bar's day. Chose the next bar's day (the rung prices from `bought`; the overnight rule is sold at the next open). No new ruling beyond his standing one. Found, not fixed: `rung_late.py`, `stop_rules.py`, `rung_fit.py` still assume next-open trades; fix before row 101 (RUNGS).

### 2026-11-29 — one home for the week's code: its clone, fast-forwarded each pass (#2707)

Options: (A) `sweep.behind` fast-forwards the week's clone to origin/main before every pass, refusing by name (`StaleClone`) only when the clone has changes of its own; (B) the runner's grid-held passes write the journal. **Decided** A: B is a second path for one job. His words: "please always go with recommended". The restart of the week job is runner ops', outside this lane's files; grid-week's wait stays 2026-12-06 until it is restarted.

### 2026-11-29 — his 22 lines get the daily rules the register can name; variants wait (#2702)

Options: include the desk VARIANTS in `held_cells` (they cannot be named by `trials.rule_hash`, so they would run unregistered, a B6 hole) or leave them out until the register can name them. **Decided** the second: no unregistered trial is ever run. Result: 28 rules, 616 cells.

### 2026-11-29 — chain variants resolved in `rulebook.rule`, not carried in `specs()` (#2718)

Options: carry the chain's ranges in `rulebook.specs()` (adds every row's variants to `variants.family` and the trial count, an unasked change to the register) or resolve at `rule()`. **Decided** `rule()`. `ranges` moved into rulebook because lab/variants.py is RUNGS's and a lazy import of chain broke the rung reach.

### 2026-12-03 — the trawl's memory ceiling is 95% (#2814)

Options: keep `lab/tune.py` CEILING at 0.60, or raise it to 0.95. **Decided** 0.95: his ask, DECISIONS 29 Nov TRAWL item 5. Workers already run below normal priority and load only steps them down to a minimum of one, so a PC with no memory free and every core busy still finishes the pass. The runner-ops follow-up (restart the grid week job on current main, re-date grid-week's wait) is outside the lane's claim: left to runner ops, not done here.

### 2026-12-04 — trawl presets: a seeded draw per equal slice, overlays crossed in (#2921)

Options for the seed's meaning: jitter, or none. **Decided** a seeded draw from each equal slice, so values are spread and repeatable (same seed, same values). Overlays (none, fixed, support trail, ATR ratchet) are a separate crossing dimension, not a stop block. A row over 100,000 settings is refused by name. The first blind review blocked (second value never drawn, count 2 crashed); fixed, re-reviewed, approved at 4a64f869.

### 2026-12-04 — combos: over budget is refused, not sampled (#2946)

Options: sample down to the budget, or refuse. **Decided** refuse, as `settings` does: a silent cut hides trials from the luck correction. Sets are counted with the 4 overlays against the same 100,000 budget.

### 2026-12-04 — a cell's span defaults to daily, keyword-only (#2961)

Options: a required argument (rejected: touches files outside the claim, 141 existing callers) or a daily default. **Decided** the default, keyword-only so positional unpackings stay typed. The span is part of the cell's key and of the data-hash memo.

### 2026-12-04 — the trawl's pass and boards (#2981, #2994, #3001, #3013)

Options and choices, each with his "always go with recommended":
- Trial register: one question per row, `trawl <row>`, opened once and added to by later passes (options: one per pass, restarting each count; one for the whole trawl, over-correcting a row by other rows). Chosen per row. Each stop overlay is its own trial, since the engine has no overlay run yet and counting more only errs towards caution; a row with no ranges is one trial (#2981).
- Progress: one empty marker file per ticker under the pass's lock (options: per-worker files, parent-reported); one writer a name, no content to corrupt (#3001).
- Board: the winner's trial count is passed in as the whole family's (`trials.family`), not recomputed; the refusal when it is below the settings tried lives in the shared judge step, so ticker and generic boards refuse alike (#2994, #3013).
- "Generic" needs at least 2 lines winning alone (options: a majority, or 2); took 2, the gate's "one line only". The pooled line is labelled ALL (#3013).
- Restarting the grid week job and re-dating grid-week's wait is runner ops' alone, outside every claim here; left to them.

### 2026-12-04 — the transfer rung judges behind reproductions (#3194)

- Decided: `lab/transfer.py` takes the ladder's door (`history_bars.reader`) and makes each rule's reproductions once via `ladder_parts._made`, as montecarlo does.
- Restarting the grid week job and re-dating grid-week's wait is runner ops' alone (his "always go with recommended"), outside the claim; taken as recommended and left under Remains.

### 2026-12-09 — an unjudged transfer score keeps its reason (#3712), and the grid-week ruling

- Decided: #3712 restored by merging main (its one red was the churn guard, answered by pattern 8's twin naming `lab/transfer.py`, #3908). Options: close it, or land it; landed, as the work was green on every other step.
- His standing ruling ("please always go with recommended to avoid waiting for me to attend"): restart the grid week job on a clone of current main, then re-date grid-week's wait to the restart date plus seven days. It needs the runner and `docs/PLAN.md`, both outside a lane's claim: left to runner ops, recommended option taken.

## 9 Dec: a same-day holding is one trade a day (grid-same-day-nights)
Decision: `cell._trades` sends every holding but NEXT_OPEN to `_nights`. Options: name SAME_DAY only (breaks when a holding is added) or all but next_open (chosen, as the card says). The gate drives a stand-in member, as RUNGS adds the real one after this.
Runner-ops order (restart the grid week, re-date grid-week's wait in docs/PLAN.md) needs docs/PLAN.md and the runner, outside this claim: not done here. His words: "always go with recommended".

## 10 Dec: the transfer study fits on his held lines (grid-transfer-fits-on-held-lines)
Decision: `transfer.study` takes `fit_on`; settings are tried only on the fit lines (`universe.WATCHLIST` held in the store), each fit is scored on every other line, the five as published on all. Options: ask every line first then drop (no saving), or two phases (chosen: other lines are asked once, after the fits, for the published rules and the fitted settings). `main` prints `planned` (the cells asked before any fit is known); `counts` ends with the cells asked.
Runner-ops order (restart the grid week on current main, re-date grid-week's wait) needs the runner and docs/PLAN.md, outside this claim: not done here. His words: "always go with recommended".

## 11 Dec — grid-week restart and re-dating (his "always go with recommended")
Options: restart the grid week job and re-date its wait in PLAN (runner ops), or leave it. Recommended: restart
from current main and re-date to restart date + 7 days. This lane session cannot do it: it needs the runner's
job control and `docs/PLAN.md`, both outside the claim. Left for the runner; this change only lands
grid-pass-names-holder (`pass.holder` beside the lock names the holder's pid and UTC start).

## 12 Dec — the transfer study fits only rules with a published rule on file (grid-transfer-published-rules-only)
Options: fit every catalogue row (96 of 216 fits faulted "no published rule on file", read as "no plateau"), or leave
out the 16 rows with none and name them in the report. Recommended and taken: leave them out, named. The
grid-week restart (his "always go with recommended") is still runner ops, outside the claim: left for the runner.

## 12 Dec — the transfer study's lines come from the history database (grid-transfer-lines-from-history)
Options: keep `sweep.held(root)` (the CSV folder, last written 22 Nov: 6 American lines, no London), or take the
lines from the one door, `history_bars.lines`, over the research and watch lists (all 23 held lines). Recommended
and taken: `transfer.lines(data)`; fitting stays on WATCHLIST. The grid-week restart and re-dating (his "always go
with recommended") is runner ops and `docs/PLAN.md`, outside the claim: left for the runner.

- 12 Dec, grid-trawl-held-lines: `trawl.lines(data)` is the declared universe plus his WATCHLIST lines the history database holds (as the transfer study, grid-transfer-fits-on-held-lines); `main` prints its cell count first. Ruling "always go with recommended" (13 Nov): the grid-week restart and the re-dating of its wait in docs/PLAN.md are runner ops outside the lane's files (docs/PLAN.md), left to the runner.

- 12 Dec, grid-transfer-names-unheld-fit-lines: `transfer.study` names each held line the store lacks (`Study.unheld`, the report line and the JSON), never drops it (pattern 10). The grid-week restart and its re-dating stay runner ops outside the claim, left for the runner (his "always go with recommended").

## 12 Dec — the trawl runs each setting under his three stops (grid-trawl-runs-its-stops)
Options: (a) keep counting the stops as trials while one cell ran, as before; (b) run a cell per stop. His 12 Dec
"put three tests on all of the full grid backtests", "at least 3 exit strategies" settle it: (b). A setting's cell under
a stop is `setting|<block>` (`presets.STOPS`: fixed 3, support trail 5/0.5, ATR ratchet 14/2/1, his 29 Nov), made by
`rulebook.rule` with that block in the row's stop place; its trial is that cell's own name, so trials and cells are
the same count and none is charged twice. The board reads each stop as its own surface against the row's whole family;
a line's winner is the stop likeliest beyond luck (its rule names the stop), a FAULT is never hidden. Each stop replaces
the row's stop block (the spec has one stop place); `lab/cell.py` is untouched. The grid-week restart and its re-dating
(his "always go with recommended") stay runner ops outside the claim, left for the runner.

- 12 Dec, grid-trawl-every-ticker (his Sat 12 Dec "all tickers"): `trawl.lines` gives every line the history database holds (the research list and his watch list, plus the rules' declared lines); `trawl.share` takes `PASS_LINES` (300) of them a pass, oldest asked first (a line never asked first, the store's order among equals), marked in `<preset>.asked.json` beside the journals by `trawl.remember` after the pass, so a pass stopped is asked again from the same lines and `batch.run` runs no kept cell twice. Options: enter only the share's trials each pass (a winner corrected for the lines so far) or enter every held line's at once (chosen: the correction covers the whole search, his "against the row's whole trial count"). The board judges over the lines done so far. Generic rule changed: a pooled setting was generic only if it passed the first rung on two lines each by itself, so a little on each of forty lines could never win; it is now generic if the pool of the other lines, without the line it earns most on, still passes (`carried by <line>` otherwise), and the winner names its line count (`Winner.lines`, 1 for a ticker's own). `test_the_trawl_asks_the_declared_lines_and_his_held_lines_only` now holds every held line. The grid-week restart and its re-dating stay runner ops outside the lane's files, as above.

## 12 Dec: grid-week restart (runner ops) left to the runner
His standing ruling, 13 Nov: "please always go with recommended to avoid waiting for me to attend". Recommended: restart the grid week from current main and re-date its wait to restart plus seven days. That edits the runner's job and docs/PLAN.md, neither in GRID's claim, so this session did not do it; the runner ops owner does. Options: restart now (recommended), or keep the 6 Dec wait.

- 12 Dec, the grid week's held restart ("always go with recommended"): restarting the week job and re-dating its wait are runner ops and PLAN.md, outside this lane's claim; left to the runner, not done here.

## 12 Dec: the pooled row is judged by the ladder's five checks
His 12 Dec "FIX AT ROOT" of the grid's 0 winners. Options: (a) loosen the plateau/fold bars, a figure picked to let rules through; (b) the ALL row asks `verdict.luck_answer` (at the family's whole trial count) and `verdict.years_answer` on its pooled trades' weekday pounds, plus the yearly-Sharpe flag and the engine's re-run, with no plateau or fold of its own. Took (b), the recommended: one home for the bars. Luck must PASS (a DOUBT is the paper trial, never a board winner). A single line's row is unchanged. The plateau still names the setting to judge. Test: `test_a_planted_edge_wins_pooled_by_the_five_checks_and_no_edge_never_does` (no edge, a losing edge and a thin edge never win).
- Found, not fixed (12 Dec): the board now writes pooled `generic` winners under their own key, because `lab/ladder_set_trawl.py` (RUNGS) refuses any winner on a line the store does not hold (`ALL`); set TRAWL still reads only ticker winners. A RUNGS card is needed to judge a pooled winner as a basket through the rungs.
- Found, not fixed (12 Dec, blind review): the pooled row books each trade's pounds on its sale day (`trawl_board._book`), not marked to each close as `basket.marked` does, because the board holds verdicts and no bars. It screens only: a pooled winner sits apart from the ladder, which judges it on marked days. A card is needed to hand the pooled door the bars, and a planted multi-day hold test with it.

## 12 Dec: the chain refuses a set whose pass is running
His standing ruling "always go with recommended". The runner's held-back ruling (restart the grid week job, re-date grid-week's wait to the restart date plus seven days) is runner ops and a docs/PLAN.md edit: neither is in this lane's claim and a lane never touches the runner's folder, so it is left to RUNNER. Options for the chain: (a) refuse by name while the set's heartbeat is under four beats old and unfinished (taken: a refusal main already prints as "not chained"); (b) separate result files per chain, which waits on RUNGS's pinned register count. Check: `test_a_chain_asked_beside_a_live_pass_is_refused_by_name`.

## 13 Dec - grid-chain-own-files

The chain now runs under a copy of its set's plan with its own tag and results name (`EPON-chain`) and the set's one register (`Plan.register`), so the set's results and heartbeat stand and a variant is judged on the set's trials plus the chain's. Held card (his "always go with recommended"): restarting the grid week job and re-dating its wait is runner ops, outside the GRID claim; left for the runner.

## 13 Dec - grid-cell-takes-intraday-names

A cell takes the two intraday rules' names on a non-daily span only (`lab/intraday_names.py`, imports nothing; a daily cell or a made-up name is still refused by `rulebook.rule`). The constant is `INTRADAY_NAMES`, not the card's `NAMES`, because `NAMES` already has a home (`test_constants_with_two_homes_never_rise`). Held card (his "always go with recommended"): restarting the grid week job and re-dating its wait is runner ops and PLAN.md, outside the GRID claim; left for the runner.

- 13 Dec: his standing ruling "always go with recommended": the grid-week restart and its re-dating in docs/PLAN.md are runner ops, outside this lane's claim (PLAN.md and the job's clone are not grid files); left to the runner. Option taken: build grid-search-shuffled (`lab/shuffled_search.py`, 200 searches, hash-ordered draw so no new suppression) and not touch the job.

## 13 Dec - grid-board-says-lucks-search

`trawl.board` now asks `shuffled_search.share` for each ticker-specific winner and writes it as `Winner.shuffled` (empty on an old board, "not asked" for a pooled winner or a row over `MOST_CELLS` = 150 cells); information only, no check or bar moves. Held card (his "always go with recommended"): restarting the grid week job and re-dating grid-week's wait is runner ops and PLAN.md, outside the GRID claim; left for the runner.

## 13 Dec - grid-journal-read-by-line

`batch._lines` reads a journal a line at a time to its last whole line; `rows`, `stream`, `count` and `_resume` are built on it, and the sweep counts with `batch.count` and tallies from `batch.stream`. The grid-week restart ruling (his "always go with recommended") stays runner ops, outside this claim.

## 13 Dec - grid-twenty-shadow-books

His 13 Dec: "Is there any chance we can have 20 strategies to use for paper trading against a list of tickers". `lab/shadow.py` is a pure board: bars in, one row per strategy out. Options taken (his "always go with recommended"): the twenty are the zoo's daily rules less its ten Grimes ones (sixteen, `SIXTEEN`) and Double 7, weekly reversal, Weinstein, Minervini (`FOUR`); each £5,000 is cut into one equal slot a line, so no rule keeps another off a ticker; fills at the next open through `orders.charges`; an account enters only on a fresh BUY on or after its first day; open holdings are valued net of their sale. It imports no broker, book or paper door, and reads no desk state. Wiring it to a daily job and a message is a later card. Check: `test_twenty_strategies_each_keep_their_own_account_and_no_order_leaves_the_machine`. Held card: the grid-week restart and re-dating are runner ops and PLAN.md, outside the GRID claim; left for the runner.
- Blind review (opus), fixed: one exchange rate priced a foreign line's whole history, so a later day moved earlier ones; each day's own rate is now asked (`fx[currency][day]`, a missing day refused by name), and the fixture's closes differ from its opens so a fill at the open is proven. Found, not fixed: the daily job that feeds `board` the stored bars and rates and shows the board each day is a later card.

## 13 Dec - grid-judge-one-daily-book

`lab/judge_book.py` `run`: holdings (basis points a line) and closes in whole pence in, equity in pence and daily returns out; traded at each close in whole shares, costs (commission with a floor, half spread, each rounded half up) charged, marked to the close; a day over 10,000 basis points or short of cash is refused by name. Options taken (his "always go with recommended"): integer pence, not floats, so the test can agree to the penny; costs are not reserved when sizing, so a strategy leaves room. Blind review (opus): APPROVE; PF24's test now collapses prices. Held card: the grid-week restart and re-dating are runner ops and PLAN.md, outside the GRID claim; left for the runner.

## 13 Dec - grid-judge-trend-strategies

His 13 Dec: "give me strategies to use". `lab/judge_strategies.py`: trend blend (Hurst, Ooi, Pedersen 2017: 1, 3, 12 months, a ninth of the account a risky kind by the share of looks up), dual momentum (Antonacci 2014: US against other developed shares over 252 sessions, when US shares beat cash, all in the better of the two, else cash), asset-class ranking (Faber 2007: top three of nine by summed 63-, 126-, 252-session growth, a third each) and ten-month average (Faber 2007: 210 sessions, a ninth a kind). Options taken (his "always go with recommended"): we decide at every close, not month-ends, since no date is in the grid; the book fills at the next close, a day after the open the card names, as it has only closes; dual momentum's bonds are cash, being long or cash only. `held` shifts a decision one session. Check: `test_each_trend_strategy_holds_what_its_published_rule_says`. Held card: the grid-week restart and re-dating are runner ops and PLAN.md, outside the GRID claim; left for the runner.
## 13 Dec - grid-judge-book-hard-days

`lab/judge_book.py`: `run` takes optional per-day rates (PPM, pence a unit), market-sat days and splits; a shut market keeps its last close and its holding, a split multiplies shares (price already the day's, charges on the trade's pence so never on extra shares), a close of 0 is a total loss booked, a held or asked-for line with no rate is refused by day and line. `take(asks, places)` picks lines in the grid's own column order, fixed before any result. Options taken (his "always go with recommended"): column order over random or best-first (any result-based order would leak); a split is refused on a shut day. Check: `test_the_book_is_right_across_currencies_holidays_splits_deaths_and_copies`. Held card: the grid-week restart and re-dating are runner ops and PLAN.md, outside the GRID claim; left for the runner.
Blind review (opus), fixed: a holiday on a held line left the other lines sized from the whole account, so a rotation crashed as over-invested (the lines trading now share only the money the shut ones leave, weights cut alike); `take` invests nine tenths so costs fit; the ten-copies check now compares ten places against one on a large account. Option taken: each foreign share is priced in whole pence (rounded down) once, so the book and the plain calculation agree to the penny; the error is under a penny a share.

## 13 Dec - grid-judge-units-read

`lab/judge_inputs.py` `refusal(days, closes, splits)`: None when fit, else a `Refusal` naming the day and both closes. Refused: an overnight move of 20 times or more, or within 2% of a 2, 3, 4, 5 or 10-for-1 fall, unless that day's recorded split explains the move. Options taken (his "always go with recommended"): a recorded split explains only its own day and ratio; a recorded split whose price did not move (already mended prices) is fit. Seen failing with the split rule taken out. Held card: the grid-week restart and re-dating are runner ops and PLAN.md, outside the GRID claim; left for the runner.

## 13 Dec - grid-judge-histories-read

`lab/judge_inputs.py` `read_lines(lines, sessions, first_judged, wanted)`: each line is fit or left out by name (`Left`), counted by `Reading.count`. Left out: prices on another `Basis` than the figure wants (adjusted for a traded figure, named); under 252 days before the first judged day (too young); any market session from the line's first day to the newest absent (each named, never filled; the newest session absent is a hole). A line is judged alone. Options for the young/holed order: young first (a young line's holes are moot). Taken by his standing ruling "always go with recommended".

Held-back ruling (restart the grid week job on current main, re-date grid-week's wait to restart plus seven days): runner ops and docs/PLAN.md, outside this lane's claim and the PR rule (never edit PLAN); not done here, left for the runner.

## 13 Dec - grid-judge-costs-read

`lab/judge_costs.py` `read(closes, weights, capital, costs, ...)` makes the one daily book again at twice every cost (commission, its floor, half the spread) and returns `Read(gain, doubled, times)`: mean daily gain in pence at the schedule and at double, and how many times the schedule could be paid before the gain is gone (straight line through the two books; 0 when the gain is already gone; infinite when it moves not at all). Option taken: the line through two books over re-running at each multiple (cheaper, one more run only); his "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last card.

## 13 Dec - grid-twenty-shadow-daily

`lab/shadow.py` `run(records, home, now, post)`: reads the stored daily bars of the 22 lines (`bars.daily`, a reader's connection) and the pound's rate on each foreign bar day from `keeper.pound`; the board goes on from `FIRST_DAY` Monday 14 Dec 2026 and is told in one message through `messenger.send` under the name `shadow-<UK date>`, so a second run the same day sends nothing. A line due a bar that day and without one, or a foreign day with no rate, is named and left out; before the first day or on a day no venue trades nothing is sent. Decided (his "always go with recommended"): the day is the UK date, the runner runs it after New York closes (21:00 UK), before midnight. Options: the UTC date (rejected, wrong after 00:00 UTC); a line missing its bar held at its last value (rejected, his card says left out). Held-back ruling (restart the grid week job, re-date grid-week's wait): runner ops and docs/PLAN.md, outside this claim; not done here.
Blind review (opus): fixed, the board is only told from 22:00 UK (the closes stored) and the words returned are those delivered. Found, not fixed: `messenger` and `keeper` load the order modules at import, though shadow never calls them (the test reads shadow's own imports); a line left out one day resizes every account's slot that day; a past gap is not named again; one day without a rate leaves its line out of every later board; `keeper.pound` re-reads the pound per day.

## 13 Dec - grid-judge-luck-read

`lab/judge_luck.py` `read(book, cash, trades, mark)`: mean daily return above the daily cash rate over its error, the error a Newey-West sum (Bartlett weights, lags 4(n/100)^(2/9)) never under the plain one, so days that move together lower the figure and days that swing against each other leave it plain; returns `Read(figure, years)` (years = n/252 * (mark/figure)^2, infinite when the figure is not above zero) or `Nothing(why)` for under two trades or days that do not move. Options: a plain error only (rejected, the card says widened); a block bootstrap (rejected, not exact against a separate calculation). The trade count is handed in because the book holds none. Negative figures also shrink toward zero when widened. His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 13 Dec - grid-twenty-shadow-printed

`lab/shadow.py` `run(records, home, now)` no longer opens a phone line or reads a key: after 22:00 UK on a day with accounts it prints the board once as `SEND: <words>` (the mark the runner already posts for the data monitor), and a second run that day prints the same words unmarked; the day told is kept in an empty file `records/shadow_told_<day>`. Before the closes or on a day with no accounts the plain line, no mark. `desk.messenger` is no longer imported (the test bans it). Options: keep the phone line beside the printed one (rejected, the card says one way); keep the told day in the delivery record (rejected, it imports the sender). His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 13 Dec - grid-judge-years-read

`lab/judge_years.py` `read(book, days)`: one date a daily return; each calendar year's days compounded to a gain, and its errors from nothing (sum of the daily returns over their sample spread times the root of the days; `None` when the days do not move). A year is whole when its first day is by 7 January and its last on or after 24 December, so a part year at either end, or one with a hole over ten days, is named and never whole; the last five whole years read as one span (`None` under five or not each the year after the last); the count of whole years. Options: the first and last calendar year always part (rejected, a book starting 2 January holds a whole year); gain as pence from equity (rejected, the book holds no starting capital). His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

### 2026-12-13 — walk-forward (grid-judge-walk-read)
- *The standing ruling "always go with recommended" on re-dating grid-week.* Restarting the week job and editing PLAN's wait are runner ops and PLAN, outside this lane's claim: left to the runner, not done here.
- *Choosing a setting.* Options: the best score (a lone peak wins), or the best worst-of-three among a setting and its neighbours. Chosen the second; the two ends of the list never win; two settings are refused, one setting chooses nothing and says so (`lab/judge_walk.py`).

## 14 Dec - grid-judge-market-read

`lab/judge_market.py` `read(book, market, lines)`: link = slope of the book's days on the market's; the book less link times market, and the book less the equal-weight mean of the lines judged that day (each `Line` from its first to its last day only), each as a mean day and its widened errors from nothing (`judge_luck.stand`, the luck read's one error). Options: a cash rate taken off first (rejected, the card hands none); a day with no line judged yardsticked at 0 (rejected, a named ValueError). His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 14 Dec - grid-judge-crash-read

`lab/judge_crash.py` `falls(book, capital, crashes, trading_from, history)`: each crash's worst peak-to-close drop from the highest close since the day before it began (the capital if it began on day 0), in whole pence and as a share of the whole capital given; untested, with why, when it began before the first day held or before the days of history a decision needs. `gaps(book, held, capital, gap_bp)`: each day's held pence times the gap, half-up, over the capital. Options: a fall as a share of what was held (rejected, a smaller size would loosen it); a crash that only ends after trading starts read in part (rejected, it began where nobody could trade). His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 14 Dec - grid-judge-tries-count

`lab/judge_tries.py` `count(record)`: distinct (rule, sorted settings) over the `Try` rows handed, never a line, fold or window; `mark(tries)`: the higher of 3.16 and the normal figure at 5% shared over the tries (100 gives 3.29, eight gives 3.16). Options: 5% shared by one minus the root (rejected, the same at 100 to two places and dearer to explain); a fold counted as a try (rejected, pattern 14 twins). His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 14 Dec - grid-judge-size-read

`lab/judge_survival.py` `size(book, limit, share, years, seed, most)`: the book's days drawn again in runs of 20 (500 histories), mean halved and swings kept, sizes tried from `most` down in 5% steps on the same draws, so a larger limit never gives a smaller size; the first size whose worst fall is inside the limit in `share` of histories, else None. Checked against a book of one repeated loss worked out in closed form.
- *The standing ruling "always go with recommended" on re-dating grid-week.* Restarting the week job and editing PLAN's wait are runner ops and PLAN, outside this lane's claim: left to the runner, not done here.

- 14 Dec, his standing ruling "always go with recommended": the grid-week restart on a clone brought up to date with main, and the re-dating of its wait in docs/PLAN.md, are runner ops outside GRID's claim (the plan and the runner are not GRID's files); not done in this session, left to the runner. The kept store `lab/judge_kept.py` (grid-judge-kept-store) is built: pieces named from all their parts, written aside and linked in place, a damaged one named and made again.

## 14 Dec - grid-judge-together-read

`lab/judge_together.py` `together(books, sizes, limit, share, years, seed)`: the books' days drawn again in the same runs for every book (one index draw, so a day is paired with the others' of that day), the sum of each book's calm return times its size, and every size cut by one part in 5% steps until the joint worst fall is inside the limit in `share` of histories; `Cut(sizes, part)` or None. The draw, the halving and the fall test are now `judge_survival`'s `days_drawn`, `calm` and `stays_inside`, one home for the size read and this. Options: part as 5% steps of each size (chosen; one book at size 1.0 gives the size read's answer exactly) against 5% steps of the account (rejected, a size under 5% would be cut to nothing). His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 14 Dec - grid-judge-parity-read

`lab/judge_parity.py` `compare(closes, weights, capital, costs, open_, splits, desk_charged)`: the ladder book (it now also keeps the shares held each day, `Book.held`) made again in the desk pretend broker with the desk one cost model, the same shares bought and sold at each close, a split as shares given, a shut market keeping its last close; says how many days differ and the first, both figures. Differences named, neither bent: the desk keeps costs exact and rounds once, half to even, the ladder rounds each part of each trade half up; the ladder default costs (5bp, half spread 5bp, a pound least) are not the desk schedule (0.05% a pound least, exchange fees, 0.11% spread and as much slippage), so `DeskCosts` prices by the desk. Pound lines on London only; the pretend broker fills at the open, so bars are planted open = close; the test trades in whole hundreds of pounds, where the two round alike.

## 14 Dec - grid-judge-other-four-written

`lab/judge_strategies.py` `OTHER_FOUR` and `held(name, closes, dates)`: index pullback (Connors and Alvarez 2008: US shares over the 200-session average with a plain-sum RSI(2) of ours under 5, not Wilder's, held until over the 5-session average), month-end rebalancing flow (our rule, motivated by Etula et al. 2020; from the 25th, the Treasuries if shares beat them since the last month's close, shares if they lagged), risk-balanced holding (inverse 252-session volatility over the nine risky kinds, no borrowing), turn of the month (Lakonishok and Smidt 1988: a close on the 28th to the 2nd holds shares). The calendar rules take the sessions' own days, refused if absent, unequal in count or not rising; they read the day of the month of the close itself, never a later session's date, so truncating the days moves nothing. Options: the last or first sessions of a month by counting (rejected, needs days not yet given); the month's end read from the next session's date (rejected, a later day). Settings beyond the sources (25th, 28th, 252, the nine kinds) are ours, said in each docstring. His "always go with recommended". Held-back grid-week restart ruling: runner ops and docs/PLAN.md, outside the claim; left for the runner, as on the last cards.

## 14 Dec - grid-judge-worlds-settings

`lab/worlds.py` `settings_market(seed, kind)`: ten settings' daily gains apart from `make` (so every older market is untouched, digest pinned), kind none / stretch (settings 3-5 at 0.8 Sharpe all through) / change (setting 2 at 2.0 to half-way, setting 7 after). Options for the plant: a field on `Plant` (touches every market's signature) or a separate door (chosen). The runner-ops item (restart the grid week, re-date grid-week's wait) is no lane work and needs docs/PLAN.md outside the claim; his "always go with recommended" leaves it to the runner.

## 14 Dec - grid-judge-worlds-market

`lab/worlds.py` `strategy_market(seed, link, edge, rise)`: the ride-planted market of `make` (untouched, digest pinned) and a book of `link` times the market's day plus its own noise (link None: the lines held equally, the market itself); `edge` adds a yesterday-sign gain; `rise` moves line 3 wholly before session `RISE_AT`, its first judged day. The first item (restart the grid week job, re-date grid-week) is runner ops and PLAN, outside this lane's claim: not done here, left to the runner.

## 14 Dec - grid-week restart (his "always go with recommended")

The restart of the grid week job and the re-dating of its wait are runner ops, outside this lane's claim: left to the runner; PR 5494 was restored first (review fixes: the planted edge is now read back on paid markets, market taken after the rise).

## 14 Dec - grid-judge-worlds-crash

`lab/worlds.py` `crash_market(seed, cost, gap, late)`: the held market as a book that falls `cost` of the capital given across ten sessions (spread evenly in log, from the close before, so the worst fall is exact), `gap` one night's loss, `late` a book of nothing until after the crash. Options: a field on `strategy_market` or a new door (chosen: older markets untouched, digest pinned). The grid-week restart is runner ops and PLAN, outside this claim, left to the runner (his "always go with recommended").

## 17 Dec - grid-trawl-board-pools-line-by-line (his "always go with recommended")

`lab/trawl_board.py` `Pool`: the board step pools each line's whole surface into each setting's book as the line is judged, then lets the line's verdicts go (`del tried`), keeping only the trades and the journal's place; the generic row's carrier test reads back only the winning setting's verdict of each line (`trawl.reread`). Options: keep every line's verdicts (the four out-of-memory ends); re-judge each line twice (slow). Taken: pool and read back one setting. The grid-week restart and its re-dating are runner ops outside this claim, left to the runner as on 14 Dec.

## 18 Dec - grid-week restart, again (his "please always go with recommended to avoid waiting for me to attend")

Restarting the grid week job needs the runner's folder, and re-dating its wait needs `docs/PLAN.md`: both outside this lane's claim, so not acted on; left to the runner, as on 14 Dec.

## 18 Dec - grid-trawl-board-memory-flat, its first step (his "always go with recommended")

The board's `Pool` kept every setting's priced trades of every line until the end: the board's memory grew with the lines (job-trawl MemoryError 16 and 17 Dec). Now each setting keeps only `Figures` (its window, trades counted, gains summed in `basket.pool`'s order, its lowest stop); the spread about each mean is a second read of the lines, one at a time, so every pooled t is bit for bit `basket.pool`'s (a test pins it on 40 lines, and 120 lines peak as 40 do). Options: (a) running sums of squares, one pass: rejected, the t is not the same number; (b) keep compact gains: rejected, still grows with the lines; (c) two reads, chosen: the pooled rows' judging is read twice. Left for the box: the winning setting is still pooled whole (one setting of every line) because `lab/deflated.py` and `lab/luck.py` read every gain of a verdict (outside this claim); the t's arithmetic now has a second home beside `rung.mean_and_error` until `lab/rung.py` takes streamed figures (found, not fixed).

## 18 Dec 06:40 - grid-week restart, a third time; #5772 made the file shorter (his "please always go with recommended to avoid waiting for me to attend")

The ruling to restart the grid week job on current main and re-date grid-week's wait in `docs/PLAN.md` to the restart plus seven days needs the runner's folder and `docs/PLAN.md`: both outside this lane's claim, so not acted on; left to the runner, as on 14 Dec. #5772 (grid-trawl-pool-running-totals) was held by `test_a_third_fix_makes_its_file_shorter_or_its_replacement_is_carded`: the third fix of `lab/trawl_board.py` in two days (#5656, #5759), the file growing 393 to 441 lines. Options: (a) retitle it: refused, a relabel; (b) card a replacement in `docs/PLAN.md`: outside the claim; (c) chosen: delete the part that kept breaking, the board's second route to a generic row (`trawl_board.generic`, pooling every line's whole surface and every trade, and `Figures.of` for it): a generic row is now judged only through `Pool` (`generic_pooled(row, grid, pool, trials, rerun)`), the tests pool their planted lines through it, and the file ends 3 lines shorter than main's.

## 18 Dec - grid-search-beats-its-benchmark: the test, its first step (his "please always go with recommended to avoid waiting for me to attend")

`shuffled_search.superior` gives Hansen's superior predictive ability p-value of a family's best rule over holding (studentised, block bootstrap over the whole family, poor rules recentred as Hansen 2005); a planted family equal to holding is refused, one with a true edge passes. Options: (a) a plain max-t over zero: rejected, the very flaw named; (b) SPA, chosen. The table's naming of the benchmark and the trawl's use of it are left for a next box (found, not fixed). The grid-week restart ruling needs the runner's folder and `docs/PLAN.md`, outside this claim: left to the runner, as on 18 Dec 06:40.

## 18 Dec - grid-shadow-fifty-books, its first step (his "always go with recommended")

`shadow.fifty()` names the twenty then thirty more daily rules of the book in name order, leaving out settings variants (`name[..]`) and any rule the twenty hold as itself or as its `zoo_` copy. Options: (a) take the first thirty of the whole book: rejected, variants and twins; (b) chosen, sorted filter. The grid-week restart ruling needs the runner's folder and `docs/PLAN.md`, outside this claim: left to the runner, as before.

## 18 Dec - grid-check-sixteen-unit-shards-recut (his "always go with recommended")

The workflow's unit step is cut into sixteen shares (1/16 to 16/16), balanced by `check.shard` on main's measured seconds; a test reads the workflow and sees exactly sixteen. Options: eight (kept, slowest 422 s) or sixteen (chosen). The grid-week restart ruling needs the runner's folder and `docs/PLAN.md`, outside this claim: left to the runner, as before.

## 19 Dec - grid-judge-eight-one-bet (his "always go with recommended")

`judge_strategies.bets` counts strategies whose daily gains move together by more than 0.6, directly or through a third, as one bet; a strategy that never moves is its own. Options: pairwise only (rejected: the card's chain case), joined through links (chosen). The grid-week restart ruling needs the runner's folder and `docs/PLAN.md`, outside this claim: left to the runner, as before.

19 Dec: `judge_strategies.SOURCES` names, for each of the eight, its author, work, year, the market and timing its author ran it on, and ours (the ten broad kinds, decided at every close, held from the next session). Options: prose only (rejected, nothing a reader can check), one typed record each (chosen). The grid-week restart ruling needs the runner's folder and `docs/PLAN.md`, outside this claim: left to the runner, as before.

## 19 Dec - grid-trawl-board-flat-past-ten-lines (his "please always go with recommended to avoid waiting for me to attend")

The generic row no longer holds every line's trades at its centre: `Pool.carried` reads each line back one at a time for its t and pools the rest through `Pool`, and the pooled engine rerun (`trawl.judging`'s `pooled_rerun`) pools as `Pool` does, so the rerun is checked on its t and answer, its trades let go. Options: (a) a rerun returning only the count and t, every stub changed (the last run's cut, too wide); (b) chosen: the same `Verdict` contract, the trades-free pooled verdict compared on t (to the last digit) and answer. The grid-week restart ruling needs the runner's folder and `docs/PLAN.md`, outside this claim: left to the runner, as before.

- 19 Dec, ruling "always go with recommended": the grid-week restart (runner ops plus a re-date in docs/PLAN.md) lies outside the lane's claim; left to the runner. The Supertrend accounts box is built: each holding keeps its own £5,000 shadow row, filled at the next open.

- 19 Dec, grid-shadow-supertrend-stale-line-named: a leveraged line whose last stored hour bar is dated before the board's UK day is named "Left out, <SYM>: hour bars missing on <day>" and gets no Supertrend row; others go on. Standing ruling "always go with recommended". The runner op to restart the grid week job and re-date its wait is outside this claim (runner folder, docs/PLAN.md): left for runner ops.

- 19 Dec, grid-judge-one-bet-refuses-a-blank-day: `bets` refuses a strategy with a day of no figure (not a number or endless), naming it and the day. Options: drop the day (rejected: hides missing data), refuse (chosen). The grid-week restart ruling (his "always go with recommended") needs the runner folder and docs/PLAN.md, outside this claim: left to the runner, as before.

- 2026-12-19, grid-trawl-board-says-its-time: the 100,000-row board write test failed on a busy
  PC (clock time over 5 s; alone 2.6 s clock, 1.25 s processor). Options: (a) raise the limit,
  refused: a loosened test; (b) rerun until green, refused by A3; (c) keep 5 s and time the
  write's own processor time, so a quadratic write still fails and other processes do not count.
  Took (c), under his ruling: "please always go with recommended to avoid waiting for me to
  attend".

- 2026-12-19, grid-trawl-board-counts-its-causes: a cause is the reason up to its first colon or comma, less a count or yearly Sharpe figure that differs by line; the causes follow the counts on the same line. The ruling handed with it (his "please always go with recommended to avoid waiting for me to attend": restart the grid week job on current main and re-date grid-week's wait) needs the runner's folder and docs/PLAN.md, outside this claim: left to the runner, as before.

- 2026-12-19, grid-trawl-planning-says-where-it-is: a pass says on stderr, flushed, how many lines it is planning and then that it is entering its trials. The ruling handed with it (his "please always go with recommended to avoid waiting for me to attend": restart the grid week job on current main and re-date grid-week's wait to the restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim: left to runner ops.

- 2026-12-19, grid-shadow-five-rotate-weekly-recut: `shadow.five` names the week's five as the next
  five of `fifty()` in its own order, weeks counted from his first Monday, ten weeks a turn. Options:
  that order (chosen) or a shuffle (rejected: nothing to gain in a machinery test). The ruling handed
  with it ("always go with recommended": restart the grid week job on current main, re-date
  grid-week's wait) needs the runner's folder and docs/PLAN.md, outside this claim: left to runner ops.
- 2026-12-19, grid-nightly-emission-smoke: "running" means the last three recorded nights (a night the check did not run neither counts nor clears); silent one night and crashing the next both count. Options: calendar days (rejected: a missed run would clear a dead strategy), recorded nights (chosen). Real prices each night, and the job that runs it, are a later step. The ruling handed with it (his "please always go with recommended to avoid waiting for me to attend": restart the grid week job on current main and re-date grid-week's wait) needs the runner's folder and docs/PLAN.md, outside this claim: left to runner ops.

- 2026-12-19, grid-nightly-emission-on-stored-prices: "stored prices" are the daily history of the desk's lines and his held ones. Options: every stored line (rejected: a silent rule would walk some two thousand histories a night), these (chosen). A change of position is found at the first buy from flat, so the rest of a line is not walked. Rules that read a ratio or breadth series are asked on share prices here, as handed; one red for that reason is a finding, not yet fixed. First run on the real store (19 Dec): none silent, one crashed, zweig_breadth_thrust (it needs a breadth series nothing here hands it), so it reads red from its third night. The ruling handed with this card (his "please always go with recommended to avoid waiting for me to attend": restart the grid week job on current main and re-date grid-week's wait) needs the runner's folder and docs/PLAN.md, outside this claim: left to runner ops.
- 2026-12-19, grid-trawl-board-names-why-unjudged: the counts keep the first rung's why after "the first rung cannot judge it: ", less the rule's name, up to the first colon, comma or bracket, so rules refused alike are counted together; no rule is judged differently. The ruling handed with it (his "please always go with recommended to avoid waiting for me to attend": restart the grid week job on current main and re-date grid-week's wait to the restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim: left to runner ops.

- 2026-12-19, grid-trawl-board-takes-up-where-stopped: each line's judged rows are kept beside its journal until the board is written. They are taken up only under the same journal, code, bars, trial counts and planned cells; a line with a faulted row is judged again. Options: keep the pooled running totals (rejected: one changed line could not be taken out), keep each line's rows (chosen). The ruling handed with it (his "please always go with recommended to avoid waiting for me to attend": restart the grid week job on current main and re-date grid-week's wait to the restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim: left to runner ops.

- 2026-12-20, grid-check-heavy-file-split-by-tests: a unit file weighing more than one share's portion is handed out test by test, its seconds split equally; the seconds two shares measure for it are added, in `check.py` and in the workflow's merge (kept as the last one, it would look light and go whole again). The ruling handed with it (his "always go with recommended": restart the grid week job with its clone brought up to current main, then re-date grid-week's wait to the restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim: not done here, left to runner ops (docs/PLAN.md holds no open grid-week box today).

- 2026-12-20, grid-no-rule-outside-its-home: a trading rule is a class whose `step` takes two inputs (bar and holding), whatever they are called; its homes are desk/strategy.py, desk/eponymous_*.py, desk/intraday.py, desk/grimes.py, lab/intraday.py and lab/spec.py, where rules are written today. A rule written some other way (a bare function) is not seen. The ruling handed with it (his "always go with recommended": restart the grid week job with its clone brought up to current main, then re-date grid-week's wait to the restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim: not done here, left to runner ops (docs/PLAN.md holds no open grid-week box today).

- 2026-12-20, grid-pass-log-names-its-code: each line of the week's log carries `commit`, the clone's
  HEAD read after the pass (the pass brings the clone forward first). A pass refused as StaleClone
  logs the clone's own commit. The ruling handed with it (his "always go with recommended": restart
  the grid week job with its clone brought up to current main, then re-date grid-week's wait to the
  restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim: not done
  here, left to runner ops.

- 2026-12-20, grid-sweep-pass-calls-no-variant-maker: the pass, daily or transfer, no longer calls
  `chain.main`; `lab/chain.py` stays for the ladder sets and their tests. The ruling handed with it
  (his "please always go with recommended to avoid waiting for me to attend": restart the grid week
  job with its clone brought up to current main, then re-date grid-week's wait to the restart plus
  seven days) needs the runner's folder and docs/PLAN.md, outside this claim: not done here, left to
  runner ops.

- 2026-12-20, grid-trawl-winner-beats-holding-recut: a ticker's winner is compared with holding its
  own line by Hansen's test, over every setting of every stop it was picked from. Each trade's gain
  falls on the day it sold, holding is the line's daily change in pounds, holding's own costs are
  left out (so holding is the harder to beat). The pooled `generic` rows have no single line and are
  not asked: options were to ask them against an average of their lines, or leave them (chosen:
  the card says "its own line"). The test's arithmetic moved to numpy, same draws. The ruling
  handed with it (his "please always go with recommended to avoid waiting for me to attend":
  restart the grid week job with its clone brought up to current main, then re-date grid-week's wait
  to the restart plus seven days) needs the runner's folder and docs/PLAN.md, outside this claim:
  not done here, left to runner ops (docs/PLAN.md holds no open grid-week box today).

- 2026-12-20, grid-trawl-winner-beats-holding-recut, landing: with main's new ladder rung the lab sat
  32 lines over its ceiling. The chain's command (`python -m lab.chain`) lost its only caller when the
  grid pass stopped building variants, so it and its test are deleted; the functions the ladder's
  tests use stay. Options: raise the ceiling (his alone) or delete (chosen).

**20 Dec, ruling taken by his standing words ("please always go with recommended to avoid waiting for me to attend"):** restart the grid week job on a clone of current main and re-date grid-week's wait to the restart plus seven days. Not done by this lane: the restart is runner ops (the runner's folder, outside every lane's claim) and the wait lives in `docs/PLAN.md`, which a lane PR may not edit. Options: (a) lane does it, refused by the claim; (b) the runner does both in one step, recommended. Left for the runner.
**20 Dec, month-end strategies held monthly:** the five whose authors ran them at month-end (trend blend, dual momentum, asset-class ranking, ten-month average, risk-balanced holding) now decide only at a month's last close when given the sessions' days; their record of our timing is derived from the author's, one home (`judge_sources.MONTH_TURN`). Without days the first four still decide daily (the board passing days is RUNGS' card).

- 2026-12-20, grid-every-rule-fires-or-is-named: the nightly emission check (19 Dec) already listed silent and crashed rules, so `rulebook.silent` is not a second copy: the asking and the sorting now live once in `lab/rulebook.py` and `lab/emission.py` calls them. Options: a second function beside emission (rejected: two homes), close against the emission test (the box can only tick on its own named check), one home (chosen).

## 20 Dec: grid-week restart ruling (his standing words: "please always go with recommended to avoid waiting for me to attend")
Asked: restart the grid week job on a clone of current main and re-date grid-week's wait in docs/PLAN.md to the restart plus seven days. Options: do it from this lane, or leave it to the runner. Taken: left to the runner, because a lane may not touch the runner's folder or docs/PLAN.md (both outside the GRID claim). BLOCKED: C:\Users\mtrem\PYTHON\kestrel2_runner (the job), docs/PLAN.md (the wait's date).

- 20 Dec, grid-week's wait (2026-12-06, past): his standing ruling, "please always go with recommended to avoid waiting for me to attend", says restart the grid week job on a clone of current main and re-date the wait to the restart plus seven days. Options: (a) do it here, (b) leave it to runner ops. Taken: (b), because the job is the runner's (its folder and scheduled tasks are barred to a lane) and docs/PLAN.md is outside the claim; the lane recorded it and built its box.

- 21 Dec, grid-week restart ruling (his standing words: "please always go with recommended to avoid waiting for me to attend"): same as 20 Dec. Options: do it here, or leave it to runner ops. Taken: runner ops, since the job is in the runner's folder and the wait is in docs/PLAN.md, both outside the claim. BLOCKED for the lane: C:\Users\mtrem\PYTHON\kestrel2_runner (the job), docs/PLAN.md (the date).
- 21 Dec, grid-trawl-winner-own-trades: `lab/trawl_trades.py` makes a winner's trades from its cell over the line's whole stored history; one home for the cell run, so no second trade maker.

- 21 Dec: grid-week's restart (clone brought to main, wait re-dated to restart + 7 days) is runner ops; by his standing ruling "always go with recommended" it is taken as recommended and left to the runner, which this lane may not touch or edit PLAN for. Options: restart now (chosen) or leave held.
- 21 Dec: `lab/trawl_books.py` makes a trawl winner's daily book from its trades (held buy..sale exclusive, open to the last day), through the one book `judge_book.run`; the next step wires it as `judge_trawl`'s `BookOf`.

- 22 Dec, grid-week restart ruling again (his standing words: "please always go with recommended to avoid waiting for me to attend"). Options: restart and re-date here, or leave to runner ops. Taken: runner ops, as on 20 and 21 Dec: the job lives in the runner's folder and the wait in docs/PLAN.md, both barred to a lane; a third hand-out of this ruling to a lane is a runner fault, not lane work.
- 22 Dec, grid-trawl-winner-trades-read-back: `trawl_trades.trades_of` reads a winner's trades from its line's kept journal (where `sweep.journal` puts it), only its rule's row under the board's code; a failed row, another code or no journal is refused by line, rule and code. The line's name is split at its last dot, so `RR..LSE` is `RR.` on LSE.
- 22 Dec, RB-621 (his "yes remove it"): the old wide search is deleted: `lab/trawl.py`, `trawl_board`, `trawl_books`, `trawl_judged`, `trawl_resume`, `trawl_trades`, `ladder_set_trawl` and their tests (the one on `daily_rows` living on in `test_lab_transfer.py`). Its results stay in the data folder. `lab/judge_trawl.py` stays and now holds the board's reader (`winners`, `Winner`); `daily_rows` moved to `lab/transfer.py`. The 41 ticked boxes those tests proved keep their notes without a `check:`.
- 24 Dec, RB-741, first half of the signal list: connors_three_day_high_low is left as it was: cards T5-5 and T5-5b (two web pages, the book not opened) add a close under the 5-day average, and T5-5 says never to run that under the authors' names, so a traded rule is not changed on it; until the book is read it is DIFFERENT too. Also DIFFERENT, the author's rule not certain or not runnable, so never read as his: ag01 to ag10 (Grimes prints judgement, the numbers are ours), clenow_momentum (ranks past and present S&P 500 members, not held), dan_zanger_breakout and darvas_box (no author's numbers on hand), demark_sequential (no entry or exit printed), donchian_channel_breakout (second-hand, long only) and donchian_fade_chop (no author's rule). Both forms of asset-class ranking are DIFFERENT too: Faber's relative-strength rule is the card row `lab/cards/T5-3.toml` (a fund form).
- 25 Dec, grid-week restart ruling a fourth time (his standing words: "please always go with recommended to avoid waiting for me to attend"). Options: restart and re-date here, or leave to runner ops. Taken: runner ops, as on 20 to 22 Dec: the job lives in the runner's folder and the wait in docs/PLAN.md, both barred to a lane.
- 25 Dec, grid-stops-fixed-on-whole-arrays: `grid.stopped` lays the stop named in `presets.STOP_BLOCKS` over a rule in one walk along the bars, each close against its buying close in whole numbers (100 x close <= 97 x bought), refused with `TooClose` where floating point cannot call it. The trailing two stops are refused the same way (options: refuse, or walk them here too); refused, as their levels move bar by bar and the desk's own engine walks them.

- 25 Dec: ruling "always go with recommended": the grid-week restart is runner ops (runner folder, not a lane file); not done here, left to the runner. Weighting now refuses a book moved on under 20 in-sample days.
- 25 Dec, grid-week restart ruling a fifth time (his words: "please always go with recommended to avoid waiting for me to attend"). Options: restart and re-date here, or leave to runner ops. Taken: runner ops again: the job is in the runner's folder and the wait in docs/PLAN.md, both barred to a lane.
- 25 Dec, grid-moving-average-families-at-every-length: `grid` answers EMA_CROSS, TRIPLE_EMA_STACK and PRICE_VS_EMA_VS_TIME for many settings at once. Options for a near tie in floating point: call it, or refuse it; refused with `TooClose` (as `lab.grid` does), so a level line is never called.
- 25 Dec, #7120 red on `test_no_module_of_the_lab_is_a_second_engine_for_the_spec_rows` (canon B2: the cell alone
  reads the fast engine). Options: widen the guard (his alone), or fold the families into `lab/grid.py`;
  folded, `lab/grid_averages.py` deleted. The channel, momentum and z-score cards' own modules meet the same guard.
- 25 Dec, grid-week restart ruling a sixth time (his words: "please always go with recommended to
  avoid waiting for me to attend"). Options: restart the job and re-date its wait here, or leave both
  to runner ops. Taken: runner ops: the job is the runner's and the wait sits in docs/PLAN.md, both
  barred to a lane session; nothing was restarted or re-dated by this session.
- 25 Dec, grid-momentum-families-at-every-setting: `grid` answers MACD_ZERO_CROSS, CCI_TREND,
  CCI_MEAN_REVERT and RSI_TREND_50 for many settings at once, folded into `lab/grid.py` (not the card's
  `lab/grid_momentum.py`) for the one-engine guard, as #7120 was. The CCI is compared on whole sums as
  the lab's block is; the RSI over 50 as its smoothed gain less loss over nothing (100 with no loss),
  an exact tie trusted only on whole prices, any other near tie refused with `TooClose`.
- 25 Dec, grid-week restart ruling a seventh time (his words: "please always go with recommended
  to avoid waiting for me to attend"). Options: restart and re-date here, or leave to runner ops.
  Taken: runner ops: the job is in the runner's folder and the wait in docs/PLAN.md, both barred.
- 25 Dec, grid-ema-distance-at-every-setting: the card names `lab/grid_distance.py`, but a lab module
  reading `lab.grid` is red on `test_no_module_of_the_lab_is_a_second_engine_for_the_spec_rows` (seen).
  Options: widen the guard (his alone), or fold into `lab/grid.py`; folded, as #7120 was.
- 25 Dec, grid-channel-families-at-every-setting (#7141, restored): `grid` answers the Donchian,
  Keltner and squeeze rows for a block of settings, folded into `lab/grid.py` by the one-engine
  guard as #7120 was. A close on an average, a band or a tied squeeze width is refused with
  `TooClose` (options: refuse, or work the averages exactly); refused: the desk's engine decides.
- 26 Dec, grid-week restart ruling an eighth time (his words: "please always go with recommended
  to avoid waiting for me to attend"). Options: restart and re-date here, or leave to runner ops.
  Taken: runner ops: the job is in the runner's folder and the wait in docs/PLAN.md, both barred.
- 25 Dec, grid-relative-volume-breakout-at-every-setting: `lab/grid_relvol.py` stands alone (it
  imports nothing of `lab.grid`, so the one-engine guard holds). A volume of nought is read as
  missing and refused by the line's name. Options: refuse, or skip the bar; refused, as the card says.

## 26 Dec — grid-week restart and re-dating, again (his "always go with recommended")
Options: restart the grid week job on a clone of current main and re-date grid-week's wait in
docs/PLAN.md to the restart plus seven days, or leave it. Recommended: restart and re-date. Not
done by this lane: the job is the runner's and docs/PLAN.md is never a lane's file, so a lane can
neither restart it nor move the wait; left to runner ops, as on 11 Dec. His words: "please always
go with recommended to avoid waiting for me to attend".

## 26 Dec — the family search's costs and its unknowns (grid-search-runs-a-whole-family-and-carries-on)
- Costs: each leg pays the desk's pound-line table (`judge_book.Costs`) on the paper desk's capital,
  so the floor is met and a pound's gain is what the desk's own stake would make. Options: the
  floor on a pound (every trade dear beyond sense), or no floor. Chosen the desk's capital.
- A trade open at the last bar is listed, never counted: what it fetches is not known. A buy
  decided on the last bar is not made: there is no next open. A setting floating point cannot call
  is a row `refused` with its reason and no figures; a Sharpe of days that never varied is None.
- The one-engine guard (`test_lab_blocks`) lets only the cell read the fast engine's arrays, and
  #7349 went red reading them from the search. Options: loosen the guard (his alone, refused), or
  read them through the cell. Chosen: `cell.family` gives each setting's decided trades a stop.

### 2026-12-26 — the grid week's restart ruling, held back (grid-week waits on 2026-12-06)

Ruling taken for him ("please always go with recommended to avoid waiting for me to attend"):
restart the week job on a clone brought to current main, and re-date grid-week's wait to the
restart plus seven days. Found: `grid/week.pid` names 41976, no such process; week-out and
week-err are empty since 14 Nov. Options: (a) start the week from this lane session; (b) leave
the restart and the PLAN re-date to the runner. Chosen (b): the clone and its restart are the
runner's to supply (R-GRID-8), a lane may not touch the runner or a scheduled task, and
docs/PLAN.md is never a lane's to edit. The runner restarts the week and re-dates the wait.
- RB-946 (1): the grind passes over a line with no bar before the seal, naming it in its day,
  and leaves it out of the settings left; before, the search raised IndexError and the walk stopped.

### 2026-12-27 — the grid week's restart ruling, held back again (grid-week waits on 2026-12-06)
Ruling taken for him ("please always go with recommended to avoid waiting for me to attend"):
restart the week job on a clone of current main and re-date grid-week's wait to the restart
plus seven days. Options: (a) restart from this lane; (b) leave both to the runner. Chosen (b),
as on 11 and 26 Dec: the job's clone is the runner's, a lane may not touch it, and docs/PLAN.md
is never a lane's file (the train sends it back), so neither step is within a lane's claim.
- grid-combo-search: a family's answers not one row a setting, one answer a day of the gains,
  are refused by the family's name before any combination is judged, as the card says.
- 27 Dec (grid-finished-line-known-from-its-note session), the restart ruling once more (his words:
  "please always go with recommended to avoid waiting for me to attend"): (b) again, left to the
  runner; the job's clone and docs/PLAN.md are outside a lane's claim. A finished line now keeps a
  note of each asking beside its file, so a walk over finished lines opens no kept rows (RB-994).

### 2026-12-27 — grid-week's restart ruling, and an hour's day (RB-995, grid-search-on-hourly-bars-year-in-days)

- *The runner's ruling "restart the grid week job with its clone brought up to date with current main, then re-date
  grid-week's wait to the restart date plus seven days"*, taken for him by "please always go with recommended to avoid
  waiting for me to attend". Not acted on in this lane: no week job runs on the PC (process list, 27 Dec 07:55), its
  clone is the runner's (R-GRID-8) and a lane may not touch the runner's folder nor edit docs/PLAN.md. Options: (a)
  this lane restarts it, refused by its brief; (b) the runner restarts it and re-dates the wait. Recommended (b).
- *An hour's day.* Options: the UTC date of its start; the venue's local date. Chosen UTC: every bar is UTC inside
  (B3), the seal is a date, and no line trades across midnight UTC, so the two never differ. The yearly return
  counts the distinct days the bars cover, the Sharpe's year the bars those days make (daily figures unchanged).
- The restart ruling again on 27 Dec at 10:49, 13:26, 14:0x, 15:56, 16:0x, 16:2x and 19:1x (his
  words: "please always go with recommended to avoid waiting for me to attend"): (b) each time, left
  to the runner; the week job's clone is in the runner's folder and docs/PLAN.md is never a lane's.
- The ADX search (grid-adx-filter-search-through-the-family-runner) spaces its range, every k-th
  setting, so settings by 12 filters by 3 stops stay within `PHASE_CAP`; options: spacing, or the
  first settings only (one corner). Chosen spacing.

### 2026-12-27 — the combination search's one command (RB-830, grid-combination-search-run-by-one-command)

- The restart ruling once more (his words: "please always go with recommended to avoid waiting for
  me to attend"): (b), left to the runner; the week job's clone and docs/PLAN.md lie outside this
  lane's claim, so neither step was taken.
- *Which setting a family brings.* Options: (a) the best of every setting; (b) the best of 40 spread
  evenly over its range, with the stop it traded under, after costs, on the first half. Chosen (b):
  the card asks for a spread, and the whole of ema_cross (19,306) would take the run past minutes.
- *A day's gain.* Its open to the next open, held where the setting's trade is in from that open;
  the last bar has no next open and is not judged. Gains are before costs; the file says so.

- 27 Dec 2026: the fast opening range breakout now sells under the range low as the lab rule does (RB-1065). The grid-week restart is runner ops outside this lane's files; his "always go with recommended" ruling stands, left to the runner.

27 Dec: the runner-ops ruling (restart grid week, re-date its wait in PLAN) is outside a lane's
claim (runner folder, PLAN); his words "always go with recommended": left to the runner, not done here.

### 2026-12-27 - superseded or unasked pieces of lab/ go, for room under its ceiling (RB-1089)
Decided on the 25 Dec entry of docs/DECISIONS.md ("code nothing calls still goes"); the ceiling is not moved. (1) The old search's pass in `lab/sweep.py` and `rulebook.held_cells`, which only it called: its job stands held since 22 Dec, when he said "yes remove it" of the old search (RB-621); `lab/grind.py`, `lab/grid_search.py` and `lab/pooled_run.py` search in its place. Its store reader, journals and lock stay for Monte Carlo, the transfer study and the smoke test. (2) `lab/longrun_kinds.py`: no words of his asked for it, nothing fills or reads it. Option refused: `lab/tune.py` too, since he asked for it on 13 Nov. Lost: the pass's hourly week and its log. No mark, rung, guard or kept result changes. **28 Dec, the same ground:** (3) `lab/judge_trawl.py`: no caller and no command, and the search that wrote its winners is gone (the open box rungs-delete-old-trawl-judge-and-second-judge asks it). (4) The old ladder's set INTRADAY (`lab/intraday_book.py` and the judging half of `lab/intraday.py`): no job ran it, it never wrote a table, and the approved plan of 24 Dec (row 9) deletes the old ladder; the three rules and `intraday.lines` stay. Refused: `lab/montecarlo.py`, for his 12 Dec words "do not remove the monte carlo testing rungs", and `lab/meta_label.py`, which he asked for. Lost: a verdict on the short-term rules, which the board refuses by name until it reads minute bars.

## 27 Dec: grid-week restart (standing ruling, "always go with recommended")
Options: restart the week job now and re-date its wait to 3 Jan, or leave it held. Recommended: the restart is runner ops and PLAN is not this lane's; this session did not restart it and says so.
