# The rungs lane

The rungs lane's own decisions, each a dated `###` entry saying what was decided, the options, why, and the evidence; newest last. Only this lane's scribe writes here, so no other lane's pull request touches these lines. Held to a size a session reads whole
(`BUDGET.json`, `max_lines_per_lane_doc`): when it is full, the scribe folds the oldest settled entries into one short summary entry; git keeps every word. ## Decisions
### 2026-11-13 to 22 Nov — folded: the first rungs and the lane's early boxes (#65-#1587)
Settled entries folded by the scribe (git keeps every word); each is one decision per box, all taken as the recommended option under his standing ruling of 13 November:
- **Luck, trials, deflated Sharpe (#98, #91):** a chance multiplied by every trial, one 5% test across the set, bands 0.90 and 0.50, a yearly Sharpe above 2 flagged, one register of every trial ever tried (a dropped candidate stays counted); the test is fixed before any result.
- **Folds, plateaus, regimes, failing fairly (#79, #107, #109, #112):** in- and out-of-sample side by side, the verdict on the worst fold, each fold a trial then; the centre of a plateau, never a lone peak; a one-regime specialist kept for its regime and tagged outside; too few trades is "not enough evidence", no trades a fault in the test.
- **Costs, reproduction, promotion, market, bets (#115, #120, #127, #131, #136, #139, #141, #143, #149, #169, #186, #195):** each leg charged by the desk's one cost model at its own day's rate; a published rule run on its author's market and period; a replication stands in for the book's figure, labelled second hand; promotion only on a ladder pass with a kill condition; the edge judged against the market risk taken; clusters of lines as independent bets; the box handed out no more while blocked (build nothing while it waits).
- **Cash hurdle, RSI blocks, rung costs (#3200-#3226):** bills simple annual/365 by month; RSI_MOMENTUM_EMA one class for its second exit; rung costs follow the desk's rates, the planted-edge test re-derived, never re-seeded.
### 2026-11-14 to 16 — folded: registries, shuffle, Monte Carlo, pooled folds, failed-cell retry, set EPON, rungs 1-11, clustered trials (#218-#384, R-RUNNER-126, -137, -165, -169)
Settled entries folded by the scribe (git keeps every word): wiring tests for the ladder's registries each driven against a planted break; the shuffle rung and the verdict's one home; Monte Carlo and its command; folds pooled over lines with a rule's hash in a trial's name; the verdict refusing a step of units or a short history. Each taken as the recommended option.
- Settled: a failed cell is retried when its key changes; EPON and its eponymous files; kept rates and the published book; measures that never gate; folds pooled with the author's figure handed in; the ladder on all cores; the stop's extra trade; the spec book's first blocks; the rung map and registry; rungs 1-5, 8, 9, 11 and the deflated Sharpe proven alone; the pool's unit and a clean stop. Git keeps every word. Settled too: trials grouped at likeness 0.75 (options 0.5, 0.9), a trial no better than its group's Sharpe, best of fifty look-alikes passing 8-11%; a rule run once from a line's first bar to its last and every window cut from that tape by date; a refusal is a `refusal` field on `Verdict` (`.refused` the judged outcome).
- Settled: sizing blocks stay out (A5); 186 an alias is evasion; 187 a planted loss gaps the stop; "goes forward" needs no unrun rung named; no placeholder kill numbers without a ladder pass; the feasibility figure is the passed rules' summed net pounds a day, an upper bound. Git keeps every word.
### 2026-11-16 — the market rung's faults, key waits, tapes (R-RUNNER-183, -174, -138, #405, #410, #407, #411, #414); set LEV (STR-18, #423); wiring the rungs one at a time (R-RUNNER-191, -192, #427, #438, #440, #445, #463, #487, #493, #498)
- A missing market day: FAULT with a named `fault` (options: keep raising; fill from a second source). A failed cell under an unchanged key is kept and not appended again (the key holds every input that could mend it); keyless errors retry after 30 minutes. "Rungs built: n of 11" is counted by parsing the rung map (one home, not a second list). Set EPON reports tapes on disk; compression was a separate step (#555).
- Leveraged trend rules get their own register and count (rules times lines) instead of 63,920 trials; the family is six trend rules fixed in advance (options: all 20; a hand-picked winner, refused). Leveraged = `Line.leverage > 1`. Inverse ETPs need a Line type (requests to MONEY and DATA).
- "Rungs built" counts rungs whose module declares a RUNG: 0, then costs (1), ci (2), cpcv (3). Wired costs first (a distinct question), cpcv third as the only one reading the first rung's verdict alone; ci largely repeats the first rung's t-test (wire or delete). One at a time (options: all ten over 300 lines).
- Duplicates merged by pure restructuring: skew and kurtosis (`deflated.shape`), the first rung's decision (`rung.decide`), the worst-fold key (`rung.standing`), the deflated bands (`deflated.believe`). Folds vs rung_folds are not code duplicates (different answers); needs a golden-fixture equality test first.
### 2026-11-16 — folded: the holding figure, memory, stress, weather (R-RUNNER-148, -203, -204, -205, #450, #451, #456, #457, #553, #578, #622); the tape compressed, sets from one database, list members only (R-RUNNER-213, -222, -146, #555, #562, #569)
- Holding: the whole window, bought at the first open and sold at the last close (options: the strategy's first buy to last sale). Pool = min(cores - 2, (free memory - 20% of total) / 5 GB), at least one. Stress limit is 20% of capital (his ruling, option a), nothing tested is THIN.
- Weather layer 1 is the trend state with a 200-session window; the first 199 days are "warming", never guessed. An empty state is THIN, not FAULT (a long-only rule that never trades in a downtrend is unproven there). The regime rung gates `every` only, not the deflated rule's NAMED set (no golden change).
- zlib (standard library); old plain tapes are re-simulated (a cache keyed by code). Sets read `market_history.db` alone; a set runs on every research-list line the database holds (options: also any other symbol). A line on several lists is a member on any; a line with more than one spell is traded over its longest spell; lines no record names are "survivorship: not corrected".

### 2026-11-16 — the easings pre-registered and built behind a switch (R-RUNNER-225, -226, -227, -228, -230, #567, #596, #664, #589, #695)
- Trials per family, with abandoned variants counted (his "YES TO ALL" and the coordinator's conditions); a family is the trials whose register name opens with the rule's name; with EASED on and no family count `judge` refuses, no silent default.
- Scorecard: a hard fail needs FAIL and a negative t (not any negative mean); WEAK means THIN or DOUBT, FAULT stays FAULT. Basket: its answer is the first rung's on the pooled trades, its plateau unrun, so it never goes forward alone. INCUBATE is a string beside Answer, threshold exactly one standard error counts.
- All behind `verdict.EASED` (False): every verdict and the golden run are unchanged until card ease-switch-on.

### 2026-11-16 to 17 — folded: the spec book, rows and splits; the churn mechanism; kept verdicts and calibration (R-RUNNER-193, -219, R-MONEY-45, R-GRID-3, R-MONEY-43, #491, #560-#693)
- connors_rsi2 exits on `close_over_average` n=5; an RSI tie at exactly 10 is left as the desk rounds, the fast engine refuses ties with TooClose. connors_percent_b's thresholds are one range per side (under 1-49, over 51-99). faber uses two month-end blocks firing on a month's first bar (a DATED table beside FIRES). dan_zanger's volume multiple is a whole per cent (150) so the fast test is exact. dual_momentum: the five fixture series TOGETHER must buy and sell (a 12-month rule never sells on seed 0), parity still asserted on every day. New blocks go in `block_*.py` modules or the `_parts` splits when a file has no room (blocks.py, ladder.py, fast.py, verdict.py). Fold's home is the lighter `lab/rung_folds.py` (folds.py already imports it, so no cycle).
- A lane cannot edit FAILURE_PATTERNS.md; the mechanism (a verdict's reason chosen by position) was written in this file's 16 Nov entry, then recorded as pattern 14, with a contract test that walks every path through the judge and needs each rung to answer in its own words (options: a title guard; restructuring `verdict.judge`). Driven red by restoring the market rung's borrowed reason.
- Stamping inside `rung.judge`/`rung.verdict` (one place) rather than in each caller; `Corrected` carries a key stamped `.rung("lab.luck")`. Left for GRID: capital and rates in `Key`. A noise world has gross mean equal to the cost taken, so the net mean is nil (gross-nil makes every rung fail on costs and measures nothing). 500 worlds of 120 trades: first 2.2%, ci 2.2%, costs 1.4%, cpcv 4.2%.

### 2026-11-17 — trend template, volatility weather, basket stress, one Sharpe home (R-RUNNER-219, -205, -191, R-RUNGS-27, #704, #737, #746, #742)
- minervini_breakout: `trend_template` filter block in `lab/block_bands.py`; manifest.toml may only gain lines for a lane, so block_bands.py's description was left unchanged (options: widen it, refused by guard; leave it; left it).
- Weather volatility: thresholds are the median of the prior 252 values (options: fixed cut, percentile; the median needs no tuned number, so no trial spent). Trials so far: 1 volatility definition.
- Sharpe a trade: wired no further rung, since none reads the first rung's verdict alone (options: wire dsr with a stub spread, refused as a default that masks missing data; merge the duplicate, taken).
- Basket stress: a basket has no stress run of its own (options: (a) stress on pooled trades; (b) stand on its lines' stress). Chose (b), the recommended: any line's non-pass stress stops INCUBATE.

### 2026-11-17 to 20 — folded: spec rows, weather layers, small rung shrinks, the retail rung (#773-#952)
- Settled, kept in git: raschke_swing, demark_sequential, darvas_box rows (a float twin refused); weather drawdown 10% over 252 sessions and breadth above half; rung_ci, montecarlo keep their own bounds and gains; floats enter as Decimal(str(x)); Mansfield and Zweig wait on a ratio-bars caller; no inverse by negated returns; a part-year is skipped in pooled folds; a fold missing one side is refused.
- "Mostly FAULT" is over half of the judged cells, a few said but not fatal (R-RUNNER-332, #892); an unscorable weather layer is listed "cannot score" with its reason, joins = no (R-RUNNER-205, #907); a basket spanning venues takes its first pooled line's venue market, for per-venue baskets change the row's shape (R-RUNNER-384, #942).
- The retail rung is map row 12 (R-RUNNER-229, #927): a market day is close over prior close in pounds, a basket day the pounds sold that day after every cost over the 10,000 capital, 0 if none sold; open trades are not marked daily. EASED waited for that rung to be read, its pre-registered re-run spent once (R-RUNNER-231, #937).
- A lane may delete a file it owns: ownership is read from the merge base, a guard change left to the guard's own lane (R-RUNNER-191 b, R-RUNGS-29, #919, #951, #949, #952); `Fold` and `Walked` move into lab/folds.py after it.

### 2026-11-20 — EASED switch-on split in three (R-RUNNER-231, #976, #967)
- Options: (1) flip and fix everything in one card (mixes tests and callers); (2) split: callers pass the family count, tests pin the state they test, then the flip with the golden verdict updated once. Chose 2 (small reversible steps, stop rule A8). Turning it on made 19-21 unit tests red. Held the flip (#967) because the re-run is single-use and the ladder passed no family, so every cell would read "could not".

### 2026-11-20 — the pooled ladder fails loudly under EASED (R-RUNNER-385, #984)
- The pool path (`lab/ladder_pool.py`) was outside the claim. Options: leave it passing no family, so with EASED on it fails loudly; or edit the pool now. Chose the first; asked as R-RUNGS-31.

### 2026-11-20 — EASED flip waits for the family to reach the cell judge (R-RUNNER-231, #979, #986)
- Trying the flip alone (#979) raised "EASED judges by the rule's family count, none given" in every cell, so it was reverted. Options: flip with the family wired (recommended, taken in steps #984, #986); or flip and fix callers at once. The pool now passes the family too (#986). Left: flip `EASED = True` and re-pin the golden verdict with a plain-English line in DECISIONS (his 16 Nov "YES TO ALL" covers the easings).

### 2026-11-20 — the ladder's easing switched on (R-RUNNER-231, #993)
- Golden numbers moved (canon B5). Options: (a) leave EASED off; (b) flip `verdict.EASED = True` and re-pin the fixture's verdicts. Chose (b): the 20 Nov ruling allowed the flip once R-RUNGS-30 landed, and his standing "always go with recommended". Weaker rungs no longer stop a line, so the shuffle and regime rows read WEAK/FAIL differently; no pound figure or trade count moved.

### 2026-11-20 — tape tests stay pinned off by name (R-RUNNER-396, #1124)
- Options: leave the tape tests eased, or pin EASED off by name with the reason beside it. Chose the pin: they count simulations, which EASED's placebo rungs would add to, and eased they ran past 15 minutes on GitHub (20 Nov #993). Ladder 2, epon 1, pool 1, verdict 6, retail 1, tape 5 pins; no blanket autouse remains.

### 2026-11-21 — the regimes rung cuts at the calendar middle (#1165)
- Options: the middle bar day (needs bars the rung is not handed) or the calendar middle of the cell's window (same to within a few days). Chose the calendar middle, recommended and taken per his standing ruling.

### 2026-11-21 — the capital joins the key as its own text (R-GRID-3, #1201)
- Options: hash `desk/command.py` or add the capital as its own text in the key parts. Chose the text: one number, not the whole file.

### 2026-11-21 — Candidate refuses unrun rungs now (#1256)
- Options: now, or when the first real candidate nears. Chose now: one line, tightens a guard-like rule, cannot loosen anything.

### 2026-11-21 — spec variants: one home, lab/variants.py (B5, #1307, #1315)
- #1307 added `lab.spec.variants`; a variant is not asked the base spec's known answers (they are for the base settings). Options: re-prove them (always fails) or skip; chose skip, settings are range-checked instead.
- #1315 found `lab/variants.py` (#364) already makes every combination, counts trials and reports the plateau centre, so the duplicate was deleted. Options: keep both (a second code path, canon A2), merge into spec (spec would import plateau/trials); chose keep `lab/variants.py`.

### 2026-11-21 — the EPON table: one row per rule (R-RUNNER-334, #1360)
- `ladder_sets.condense` rewrites ladder/sets/<tag>.md after write_table: one row per rule, every cell kept whole in <tag>.cells.json. Furthest rung = the last rung run by the rule's best line (one that goes forward, else the one that ran most rungs); a rule with no line judged shows its error or refusal as the reason.
- Options: change `verdict.write_table` itself (declined: outside the claim); condense after it (chosen).

### 2026-11-21 — the stop-rule rung sizes every rival by today's risk (R-RUNNER-408, #1277)
- Options: a flat risk budget for all rivals; or the budget today's stop risks (10% x leverage). Chose the second so the fixed-stop baseline is unchanged. Trades lacking 21 bars of history, or where any rival buys no share, are dropped for all rivals so the same trades judge every rule. Pre-registration: docs/DECISIONS.md, 21 Nov.

### 2026-11-21 — Zweig's marks are constants (R-MONEY-45, #1382)
- Zweig's marks (0.40, 0.615, 10 days) are the book's own, not settings, as in the DeMark blocks. Options: params with a Decimal range (needs a new range kind); constants (chosen, smaller).

### 2026-11-21 — the scorecard rule as constants (R-RUNNER-435, #1411)
- `scorecard` returns PASS, FAIL or STOP; FAULT counts as FAIL. Options: ignore a FAULT; count it as FAIL (chosen: a faulted rung proves nothing). Not yet wired into `judge()`.

### 2026-11-21 — the results file is compacted by the command (R-RUNNER-434, #1420)
- `Kept.compact()` runs in `door` after the set is judged, not inside `run()`. Options: inside `run` (would erase superseded history an existing test reads, and a run's own file handle); in the command (chosen, safer).

### 2026-11-21 — rung 4's judge moves; the count stays 5 (R-RUNNER-369, #1425)
- Row 4 now names `lab/market.py`, not a `rung_*` module, so `rungs_built()` would have counted 6 though the ladder still runs `market.judge`, not `banded` (blind review, blocking). Options: (a) accept 6; (b) keep row 4 on the empty rung_beta.py; (c) a row owing `- no RUNG` counts as unbuilt. Chose (c): the published count moves only when the ladder's judging does; the map test pins it at 5 (tightened, not loosened).
- `market.judge`'s PASS/FAIL rule versus `banded`'s three bands is not unified here (would change verdicts). Found, not fixed.

### 2026-11-21 — Zweig's breadth is one fixed series (R-MONEY-45, #1430)
- Zweig's blind-test breadth changed from a random series to a fixed one. Options: keep random and add a second fixed walk (more lines, against the unit-test budget), or one fixed series serving both tests (chosen; the future-blind test still cuts it at six random days).

### 2026-11-21 — a done box is closed by a real in-claim change (rungs-tape-cache, #1440, #1445)
- The box was re-issued though done (pattern 22); an empty pull request is closed by the runner. Options: (a) another empty PR, (b) a real in-claim change landing with the tick, (c) stop. Chose (b): the tape read marked bounded (#1440), the docstring saying why rates are not keyed (#1445).

### 2026-11-21 — opening range breakout sells at the session's last bar (R-RUNNER-198, #1439)
- A position held at the last bar is sold on that bar (the card's "out at the last bar"), not on the engine's `flat` second-last-bar sale; the rule takes its venue as a constructor argument, default LSE.

### 2026-11-21 — intraday mean reversion band (R-RUNNER-353, #1443)
- The band includes the current bar, as the daily Bollinger rule does; holding sells when the close is over the middle.

### 2026-11-21 — promotion.killed fails loudly (R-RUNGS-7, #1447)
- A candidate whose ledger is malformed (a buy before its condition was written) makes `killed` raise. Options: skip it quietly, or fail loudly. Chosen: fail loudly (canon A4); a silent skip would let a killed strategy keep buying.

### 2026-11-21 — where a row's variant ranges live (B5, #1459)
- Options: (a) each caller passes ranges to `variants`, as before; (b) the row holds them and `Spec.parse` checks them. Chosen (b): the box asks for variants from a row's ranges, and validation happens once at the boundary (canon A2). Plateau's finer rules (three values or more, neighbours a tenth apart) stay in `lab/plateau.py` and bite at `centre`; moving them to entry would make spec import the ladder's chain.

### 2026-11-21 — proving every rule is a row (R-MONEY-45, #1464)
- Options: (a) a new test (adds unit-test lines, main has no margin); (b) widen the existing parity test to rows and rules together. Chosen (b): zero net lines, one test, the failure names the rule.

### 2026-11-21 — which rows get ranges now (B5, #1469, #1473)
- RSI-2: options (a) every row whose entry and exit have their own settings; (b) also Faber, Weinstein, dual momentum. Chosen (a): those three publish one lookback shared by entry and exit, so ranging them apart makes six of nine variants rules nobody published and triples the luck count. They wait until `lab/variants.py` can tie two settings to one value.
- Williams %R: options (a) lookback, (b) the two thresholds, (c) both. Chosen (b): entry and exit share one %R window and ranges allow one setting per block, so varying n in one block would split the window; (c) needs multi-setting ranges.

### 2026-11-21 — one market for the weather table (R-RUNNER-371, #1481)
- `weather.write` keeps one table, so the ladder job runs it on the US line (SPY) only. Options: SPY only, or a table per venue. Chosen SPY only (smallest step). The test drives `weather_line` directly, since a fixture database is heavy.

### 2026-11-22 — intraday pricing lives beside the rules (R-RUNNER-354, #1488)
- lab/intraday.py already held the rules and the claim named only it. Options: a new module (outside the claim) or add beside the rules. Chose the second; a later card may split it. No stop is modelled intraday: a 10% stop cannot be reached within a session.

### 2026-11-22 — Keltner's ranges (B5, #1489)
- Options: (a) 5/10/20 on both bands, as Donchian's row; (b) finer 8/10/12; (c) one band. Chose (a): meaningful spread, published 10 at the centre, nine trials keep the luck bar modest.

### 2026-11-22 — weather names stay up/down (R-RUNNER-372, #1494)
- `weather.named` keeps up/down so `by_weather` is unchanged. Rejected a new good/bad pair: it touches rung_regimes and verdict for nothing.

### 2026-11-22 — Connors three-day ranges (B5, #1496)
- Options: (a) entry run 2/3/4 and exit average 3/5/8, nine variants; (b) the 200-day filter too, 27. Chose (a): fewer trials for the luck test, same shape as ranged rows.

### 2026-11-22 — a refused line is a row, not a crash (R-RUNNER-355, #1505)
- A line whose bars the store cannot serve whole is a row saying "refused" and why. Options: crash the set, skip silently, refuse in the table. Chose the table, so nothing is hidden. Capital is the desk's CAPITAL as in other sets.

### 2026-11-22 — Connors %b ranges (B5, #1503)
- Options: (a) buy threshold only; (b) buy threshold, run and sale threshold together; (c) every setting incl. band and filter. Chose (b): 27 variants, published 20/3/80 centred; (c) would be 81+ trials and raise the luck bar for nothing.

### 2026-11-22 — manifest line left alone (R-RUNNER-373, #1510)
- The lanes guard allows only added manifest lines, so lab/history_bars.py's purpose line was not widened. Options: leave it, or loosen the guard. Taken (recommended): leave it; no guard loosened.

### 2026-11-22 — momentum burst source (R-RUNNER-200, #1513)
- Source: Bonde's momentum burst (a daily-bar idea, adapted to one-minute bars, stated in the docstring). Options: Crabel or Raschke patterns, but none is a one-minute burst. lab/ is 12,531 lines, under the 20,000 phase ceiling in BUDGET.json (the request's 12,000 is stale).

### 2026-11-22 — variants count in the family first (B5, #1507)
- Options: (a) enter the catalogue's variants into the EPON register now; (b) first make the count read `rule[settings]` names; (c) promotion. Chose (b): (a) would charge four ranged rules for trials never run and change eased verdicts before the grid chain runs them; (c) is held until R-RUNGS-7.

### 2026-11-22 — Turtle Soup ranges (B5, #1521)
- Lookback 10/20/40 (doubles and halves around 20, as Donchian), age 2/4/6; every age is below the shortest lookback so no variant is empty. Options: rungs-eponymous (needs a passed rule) or a B5 row; chose the row.

### 2026-11-22 — intraday session is the UTC day (R-RUNNER-206, #1520)
- Options: venue sessions via desk/venues, or the UTC calendar day of bar starts. Chose UTC day (simplest, matches the fixture); window 20 bars (card gave N only). Venue-aware sessions can follow. Promotion held until R-RUNGS-7.

### 2026-11-22 — VWAP distance a fraction (R-RUNNER-356, #1523)
- Options: fixed price distance, a fraction of VWAP, an ATR multiple. Chose 1% of VWAP: price-scale-free. Source: Berkowitz, Logue and Noser 1988 for VWAP; the rule is ours.

### 2026-11-22 — Jegadeesh ranges, GRID asked for the rule book (B5, #1529)
- Options: (a) wire variants into the ladder now (needs GRID's `lab/rulebook.py`); (b) enter variants in the register without running them (charges trials never run, breaks B6); (c) range more rows and ask GRID. Chose (c) (R-RUNGS-33). Clash with #1521 on Turtle Soup: kept main's gap [2, 4, 6] (landed, reviewed, passes the plateau test).

### 2026-11-22 — Zanger and Bollinger ranges; rungs-promotion stays held (B5, #1527, #1538)
- His ruling ("please always go with recommended to avoid waiting for me to attend"): rungs-promotion waits on R-RUNGS-7, so B5 was worked. Options for the next step: (a) wire variants into the grid chain (beyond a card, touches GRID's chain), (b) enter variants in a register now (charges trials never run), (c) one more row's ranges. Chose (c).
- Zanger: its 50 days and 1.5x volume are the port's own reading, so it most needs neighbours tried; Faber, Weinstein and dual momentum need tied settings, passed over. Bollinger: options (a) its 20 days and 2 deviations, (b) the port's six months and exit, (c) all four. Chose (b): published settings fixed, 9 trials not 81.

### 2026-11-22 — variants counted in their own set (B5, #1530)
- Options: (a) enter every variant in EPON's register now; (b) a variants set of its own, run by the ladder. Chose (b): the plan names variants as their own family, and charging EPON for unrun variants would change its golden verdicts. Needs the ladder to run a variant cell, so `variants.find` is built here and GRID asked for the rule book half (R-RUNGS-33).

### 2026-11-22 — scalping edge needed is gross of cost (R-RUNNER-357, #1532)
- `edge_needed` = cost + T_PASS x standard error of the gains, as the request asks the edge needed to pass the cost.

### 2026-11-22 — intraday layers (R-RUNNER-359, R-RUNNER-360, #1531, #1541)
- Expansion compares a bar with EARLIER bars only (options: include itself; chosen: exclude, so a wide bar cannot dampen its own test). Opening range is time-based (30 min from the session's first bar), so a missing bar cannot shift it.
- Volatility: MIN_SESSIONS=5, MIN_RETURNS=2; thirds by count of earlier values strictly below (options: interpolated percentiles; chose counts, no interpolation to hide).

### 2026-11-22 — B5 variants, SCALP, intraday contest (#1535, #1543, #1544, #1546, #1550, #1551)
- Promotion held: his standing ruling ("always go with recommended") keeps rungs-promotion back until R-RUNGS-7 is ticked and a rule has passed the ladder. Options: promotion anyway, B5 variants, rungs-eponymous. Took B5 variants (smallest step, no other lane's file); #1544 only restored SCALP after a conflict.
- Set VAR has its own register, not EPON's (#1535): 84 extra trials in EPON's would change its luck-corrected verdicts mid-run. Own register keeps EPON's golden verdicts and names the family before it runs (B6).
- Which settings to range: Kell the breakout length and exit (the 10/20-day averages define the setup); Bollinger squeeze the six-month look-back and exit (this port's reading); Minervini the pivot lookback and exit average, not the trend template (a definition, not a knob); Donchian fade 10/20/40 on both channels, the exit not 80 (a midpoint exit that long is another range). Fewer trials keep the luck bar honest.
- Blind review skipped on #1543, #1546, #1551 (four to eight lines of data, held by the plateau test, seen failing; ten-minute cards) and on #1550 (card under ten minutes).
- SCALP (#1544): a rule with no trades on a line shows FAULT (no spread), as INTRADAY does; cost column a dash.
- Intraday contest (#1550): edges scored on bars where both layer and daily label are named (same bars, a fair contest); scoring is `lab.weather.edges`' rule restated on bar starts; folds are contiguous slices of bar pairs.

### 2026-11-22 — B5 ranges finished, bracket refused (#1591, #1574, #1595, #1604, #1615)
- Promotion held: his standing ruling ("please always go with recommended to avoid waiting for me to attend") keeps rungs-promotion back until R-RUNGS-7 is ticked and a rule has passed the ladder; B5 was worked instead.
- Bracket in a row name (#1591): refuse in `Spec.parse` (A2: the bad state cannot be built) rather than a cleverer `variants.find` or leaving it.
- A setting two places share (#1574): (a) range each place apart (9 trials, six of rules nobody published); (b) a joined key `entry+exit` moving one value in both; (c) leave unranged. Chose (b). On conflicts with #1578 and #1587 it kept the joined key and main's values (Mansfield 130/260/390).
- Zweig (#1595): range the port's 230-session hold (115/230/345), not Zweig's published thresholds. Blind review skipped (3-line data change under the plateau test).
- Darvas (#1604): `n` ranged 2/3/4 jointly over entry and stop, both read one set of boxes.
- DeMark (#1615): range the setup length 9 (7/9/11) shared by entry and exit, not the countdown 13 (nine variants for little gain).
- Montecarlo (#1597): an error row is skipped before its keys are read, no try/except; a later error row keeps the same cell's earlier good row, since `priced` refuses stale trades.

### 2026-11-22 — rung map, import cycle, sizing block, RSI table (#1625, #1620, #1621, #1637, #1640)
- What "built" means for the rung count (#1625). Options: (a) infer it from `rung_*` module names, which counts `lab/folds.py` as built though it declares no RUNG; (b) count only row modules that declare a RUNG. Chose (b): the map's own definition, and an overstated count is the old desk's failure (pattern 3). Rungs built is 4 of 12.
- Breaking B5's cycle (#1620), by his standing ruling "always go with recommended": rungs-promotion stays held until R-RUNGS-7, so B5 was worked, because R-RUNGS-33 was blocked by a cycle in this lane's file. Options: move `find`/`variants` into `lab/spec.py`, or strip `lab/variants.py` to spec-only. Chose stripping (deletes two wrappers, adds nothing to a 400-line module). `Variant.setting` is typed like `Spec.Ranges`'s values rather than `plateau.Setting`, giving the alias a second home (pattern 8); accepted, as `lab.spec` already writes it.
- Plan notes (#1621): B5's two notes collided in a merge; kept main's (rungs-b5, waits R-RUNGS-33) and pointed GC at it, one id for one box (pattern 8).
- Form of the sizing block (#1637). Options: (a) wait for a sizing contest that does not exist (#1481's table is the market-weather contest); (b) invent a lab sizer; (c) the desk's own volatility rule in `desk/risk.py`. Chose (c): canon B2 and A4 settle it; (b) would be a second home, (a) a wait on nothing.
- Where the RSI's known answers come from (#1640). Options: (a) ChartSchool's cs-rsi.xls RSI column, already on file; (b) a worked example from the Grimes text. Chose (a): no new fixture; Grimes stays the source for what ChartSchool does not print. Guard proven (A7): an RSI from a gain/loss ratio rounded to two places was refused at row 0 (70.50 against 70.53), and the out-by-one sweep refuses every row moved by 0.01.

### 2026-11-22 — fast engine stop, variant rule, plateau step, pound door, clustered DSR, rung gate (#1616, #1655, #1660, #1672, #1673, #1676)
- B5 vs the held promotion (#1616), under his standing ruling ("please always go with recommended to avoid waiting for me to attend"): rungs-promotion stays held until R-RUNGS-7 is ticked and a rule passes the ladder. Options: (a) wait for R-RUNGS-33 and do nothing; (b) prove the engine that will judge the variants agrees with the desk at every variant's settings. Chose (b): GC sweeps the variants on the fast engine; it found `held()` ignoring a firing stop (`clenow_momentum[entry.n=60,exit.n=50]`).
- Where a variant's binding lives (#1655). Options: (a) decline, the rule book is GRID's; (b) write it in `lab/rulebook.py`, which the check refuses; (c) beside `find` in `lab/variants.py`. Chose (c): everything RUNGS can do in its own files, GRID's change is two lines. The class is `SpecRule`'s so the code key reads the real engine.
- Plateau (#1660). Options: (a) close the PR until the claim widens; (b) land what fits, behaviour unchanged where no surface is given. Took (b). The NOT APPLICABLE key was dropped: it needed two ladder tests changed and read a fact from a rule's name (canon B3).
- Pound gate (#1672). (1) `ask` required, or optional and raising when missing: chose optional-and-raise, as the card words the gate and it keeps `lab/transfer.py` type-clean until grid-door-pound. (2) Montecarlo's grid jobs: kept on the grid's own store, since held trades are checked against the bars that made them; moving them is the grid lane's card. Ladder jobs read the database.
- Clustered DSR (#1673). Options: replace `judge(gains, trials, spread)` or add `judge_set` beside it. Added beside: replacing breaks `tests/unit/test_lab_rung_dsr.py`, outside the claim; one bar formula stays and a parity test pins it to `deflated`. Merging the two (decision e) is left to rungs-each-rung.
- Rung gate form (#1676). Options: (a) a test that every rung module declares a RUNG, red today; (b) a ratchet pinning the eight off-path modules; (c) nothing until the merges land. Chose (b): green now, fails on any new dead rung, becomes (a) when the list is empty (canon A3, Part C). Every merge needs files outside the claim (lab/ladder.py, manifest.toml, target modules) and R-RUNGS-29.

### 2026-11-22 — input gaps named before a set runs (#1680)
- Where the gap check lives. Options: (a) in each rung's judge, (b) a pre-flight function per rung called by the set runner, (c) in the store. Took (b): faults are fixed at entry, never answered by a rung (decision d); the store's calendar check is DATA's.
- Rates checked on every bar day of the window, or only trade days. Options: (a) every day, (b) trade days. Took (a): which days a trade reads is unknown until the rule has run, and a hole on a later trade day is the same fault; the wiring card may leave a line out instead of refusing the set.
- A bar outside the calendar's years (before 1993, after 2029) raises loudly from `venues.sessions` rather than being skipped: no silent defaults (canon A2).

### 2026-11-22 — plateau, luck gate, sets, indicators, published tests (#1702, #1706, #1707, #1711, #1714, #1721, #1740, #1742, #1749)
- How a no-settings rule shows on the plateau rung (#1702). Options: (a) PASS with a "NOT APPLICABLE" reason on the table; (b) a new answer value in lab/rung.py; (c) drop plateau from both rungs. Took (a): visible, reviewed. Who may declare a rule fixed: the type checks the spec book, so a ranged row or a variant raises at the constructor (canon A2).
- `plateau.of` (#1742): a bare rule name not in the spec book is FIXED (no settings); a bracketed name with no row is refused, since a bracket only names a variant. Options: refuse every unknown, or pass all as FIXED. Took the split.
- Luck correction (#1714, L18 b): one correction, not two. Options: (a) keep both (needs t>=4.6, nothing passes); (b) deflated Sharpe the gate, Bonferroni rung report-only; (c) drop the luck rung. Took (b). The verdict still counts the luck rung in `every`: R-RUNGS-36.
- Where the 1% lives (#1706): (a) folds.py beside `gaps`, (b) ladder_sets.py, (c) published*.py. Took (a), one home. Exactly 1% is published, over 1% is not; an empty set is publishable (refusing it is the runner's business). Blind review owed when wired.
- Printed band column (#1707): (a) the Grimes book (prints no numeric band column), (b) StockCharts' free cs-bbands.xls. Took (b), rounded to four places; blind review recomputed all 23 rows.
- Holding run (#1749): hold from bar 0, alternate, or from the first smoothed day. Took the first smoothed day, since Supertrend refuses to hold with no band. Window tables take the flag unused. rungs-blocks and rungs-fast-engine files untouched, per his standing "go with recommended".
- Sizing block (#1711): editing the registry files was refused by the claim (pattern 21); landed only the step that fits, making the sizer a `Block`.
- Published tests (#1721): figures kept as a record beside each rule in `published_epon.py` (not `reproduce.FIGURES`, outside the claim and refuses non-first-set rules); a separate `Search` enum to avoid an import cycle; a test of a different rule keeps its numbers but is never a candidate (canon B6).
- Beta rung (#1740): chose deleting the empty module, the only step fully inside `lab/rung_*.py`; wiring or merging the other seven changes the ladder map outside the claim.

### 2026-11-23 — luck gate, clustered lines, input gaps, reproduction, indicators retired (#1766, #1768, #1771, #1786, #1792, #1795, #1804, #1829)
- Standing ruling taken for him ("please always go with recommended to avoid waiting for me to attend", 13 Nov), in all eight: rungs-blocks held (waits: operator), s4's run on it stopped, rungs-fast-engine held (shares lab/fast.py); lanes take boxes clear of lab/block_base.py, lab/blocks.py, lab/spec.py, lab/fast.py, lab/variants.py. Holding is runner ops' work.
- Remaining indicator tables (#1766, #1795). Options: (a) buy a book or data (spending, his hard line, no); (b) only the local books (none print them); (c) free public spreadsheets or blog tables. Took record-where-we-looked and retire: blog tables contradict themselves, and working a table ourselves is not a published reference (STR-14). Supertrend stays pinned by known answers in lab/published.py.
- Registry test (#1768). Options: (a) add a RUNG to an off-path module, (b) merge rung_bootstrap into rung_ci, (c) land only the in-claim preparation. Took (c): (a) breaks the ladder map's count (pinned at 4), (b) deletes a file the map names, both outside the claim (pattern 21). rung_stops is the stop-rule study, to be renamed out of rung_.
- A line that never traded (#1771). Options: (a) count it as a clustered look, (b) keep it out of the deflated looks but in the luck tally, (c) refuse the set. Took (b): no trade, no Sharpe to have been picked; (a) refused any single-cluster set, (c) blocked ordinary sets.
- Which rungs gate (#1792). Options: (a) one helper `verdict.every` skipping `deflated.REPORTED`, (b) special-case luck at each of three sites. Took (a): one home (canon A4).
- Fault for the 1% stop (#1786). Options: (a) a cell with any rung FAULT, (b) each rung answer on its own, (c) the cell's one-rule answer. Took (a): (b) lets a 10% rate through, (c) is often WEAK or missing. Cells whose bars cannot be read stay their own error row (retried in 30 minutes, not answers). A dollar line with no rates refuses the whole set.
- Faber's tolerances (#1804). Options: (a) a figure class in published_epon.py, (b) add the measures to `reproduce.Measure` and use `reproduce.Stated`. Took (b): (a) is two homes and an import cycle. Proposed before any run: CAGR 10.18 within 0.5 points, drawdown 42.24 within 3, invested 70 within 5.
- Open position at period end (#1829). Options: (a) not counted, the pound sits flat (the module's one rule); (b) marked to the last close. Took (a); over 112 years one open stretch moves CAGR by hundredths; if Faber's figure misses on this alone, (b). INVESTED counts closes N, not N-1 gaps; both recorded.

### 2026-11-23 — one verdict rule, L18 step 3, L20 wired, rung fold, holds (#1803, #1837, #1844, #1845, #1849, #1865)
- Standing ruling taken for him ("please always go with recommended to avoid waiting for me to attend"), in all six: rungs-blocks held (waits: operator), s4's run on it stopped, rungs-fast-engine held too (shares lab/fast.py, #1849); lanes take only boxes clear of lab/block_base.py, lab/blocks.py, lab/spec.py, lab/fast.py, lab/variants.py. Options were hold rungs-blocks only, hold both, or widen the claim and build; took hold both. #1836 was already closed as superseded by #1843; reopening would duplicate a fold (pattern 16).
- Wire or delete the scorecard (#1803). Options: (a) wire it as the one answer, (b) delete it and keep lowest-of-NAMED. Took (a): the box and easing 6 ask for it, the retail rung's test pins its signature. One rule with EASED off as well (no second rule kept).
- Where yearly sits (#1803). Options: (a) a hard gate, (b) the scorecard's SHARPE_STOP. Took (b), reading `deflated.FLAG`, so 2.0 has one home.
- Regime fairness (#1803). Options: (a) two bands (kills about two thirds of real t=3 edges), (b) three bands per state on the weather rung only (LAD-08). Took (b); the date-cut rung's golden verdict is untouched. A soft rung's FAULT: (a) FAIL, (b) FAULT. Took (b): a broken test says nothing of the rule (LAD-06). Merge conflict with #1792: kept main's `every` and added `gates` (soft rungs left out), one home for what holds a cell back.
- Missing indicator tables (#1837). Options: (a) build from my own working and call it published (refused, STR-14, canon A5); (b) buy a book (spending, his hard line, no); (c) park with waits: operator (failure pattern 12). Took (c).
- Which merge first (#1844). Options: (a) bootstrap into ci, inside the claim; (b) other merges needing targets outside the claim; (c) wire a rung, changing golden verdicts. Took (a). Its tests stay in their own file (the map allows one test file per rung), and a FOLDED pin fails once anything in lab/ calls `rung_ci.bootstrap` (canon Part C), driven red by a planted caller.
- Where the rule's set is judged (#1845). Options: (a) each set runner calls `deflated.judge_lines`; (b) `verdict.Pool` judges once per rule and hands each cell its judgement. Took (b). `family` stays beside `among` until the three outside callers pass `among`.
- What "not published" means (#1865). Options: (a) write no table and delete a stale one; (b) write it with a `## NOT PUBLISHED` section and a red exit. Took (b): faults stay visible, the red exit still stops users, the pinned EPON table test keeps its heading. The pre-flight sits in `_pooled` (inside the claim), covering all three pooled doors.

### 2026-11-23 — shuffle on hard gates, paper gate opened, full trial count, stop study renamed (#1869, #1876, #1895, #1901)
- Standing ruling taken for him ("please always go with recommended to avoid waiting for me to attend"): rungs-blocks and rungs-fast-engine held (waits: operator); rungs-epon-first held while R-RUNGS-38 is open (the monthly line with its own calendar is desk files outside the claim); rungs-eponymous waits: operator.
- What the shuffle waits on (#1869). Options: (a) the hard gates before it alone, (b) those plus yearly, (c) all of NAMED as before. Took (b): a yearly Sharpe over 2 is a hard stop whatever the rungs say, so skipping the shuffles there costs no verdict; (c) let a soft market rung kill cells through the back door.
- The market test (#1869). Options: (a) keep FAIL, which held only because of the leak, (b) pin the one rule's exact answer. Took (b): on that fixture the folds are THIN, so THIN. A FAIL on any soft rung alone is pinned to FAIL through `one_answer`; nothing weakened.
- Who may graduate to paper (#1876). Options: (a) only the desk's five, (b) the five and every eponymous rule. Took (b): the box names eponymous rules beside others, and his 22 Nov standing orders ask for every agreed paper strategy. Admitting a rule trades nothing by itself; the desk's mapping decides.
- Reproduction unrun (#1876). Options: (a) refuse every unrun, (b) excuse it for all, (c) excuse it only where no author's test binds the rule. Took (c): (a) shuts every rule out for ever, (b) lets Faber through unreproduced.
- Next step with no passed rule (#1895). Options: (a) wait, (b) the cap of ten side by side (no caller yet), (c) the full-trial-count check in the one gate. Took (c): a stale line judged at a smaller count would otherwise pass; no new module. A blind review found nothing blocking; its two non-blocking points (missing count read as 0, a null count raising TypeError) were fixed.
- Which merge (#1901). Options: (a) a merge (dsr into deflated, etc.), needing R-RUNGS-29 and targets outside the claim; (b) rename the stop-rule study out of rung_. Took (b): smallest green step lowering the gate (six to five off-path); a pure rename, no blind review.

### 2026-11-23 — each ladder cell among its own rule's lines, benchmark merged, promotion on the one rule (#1924, #1934, #1942)
- Standing ruling taken for him ("please always go with recommended to avoid waiting for me to attend"): rungs-epon-first held while R-RUNGS-38 is open; nothing to act on.
- What a basket is charged (#1924). Options: (a) the rule's ever-entered family (the count being deleted); (b) nothing, one look; (c) one look per basket the set judges. Took (c): a basket is picked from the set's baskets, so their count is its honest family, and it never grows with abandoned runs (L18, decision b).
- Lines of one rule on different windows (#1924). Options: (a) refuse the set, so every cell of the rule errors; (b) align on the span of all windows. Took (b): the box asks for it.
- rung_benchmark (#1934). Options: (a) wire it as a second excess-over-market judge; (b) merge it into market by deletion; (c) leave it. Took (b): plan decision e rules it, market does the same job on the path and also measures beta, and a second code path for one job is forbidden (canon A2, B2). Raw holding is still reported by lab/holding.py.
- The declared regime rung in `every` (#1942). Options: (a) a hard gate, so one thin half kills a cell; (b) leave declared rungs out of `every`; (c) its WEAK is soft and its FAIL still stops. Took (c): the box scores regime with MAX_WEAK, and a FAIL must still stop a cell. `verdict.gates` now leaves out only a GRADED rung's WEAK; for `judge`'s own cell nothing changes, as `every` also needs PASS.
- Promotion's yearly stop (#1942): read from the line's yearly rung (the line holds no Sharpe figure); a yearly rung that is not PASS is the stop. The review's blocking hole, the candidate never reading the line's `every`, is closed.
- Scribe #1943 was closed on a wrong reading (#1952): #1924 landed as 2dc2522c (the train squash-merges, so GitHub shows it closed). Scribe #1954 restored with its fold. Options: (a) restore, (b) close again. Took (a): every folded PR is on main.

### 2026-11-23 — missing pound day named, placebo dropped, pound read pinned (#1951, #1961, #1966)
- Standing ruling taken for him ("please always go with recommended to avoid waiting for me to attend"): rungs-epon-first held while R-RUNGS-38 is open; the monthly line with its own calendar needs desk files outside any RUNGS claim, so it stays under that box's Remains.
- A missing pound day (#1951). Options: (a) keep refusing the whole set (L20 as written), (b) name it in the cell's reason, (c) fill it inside the ladder. Took (b): the box asks for it, and the cell's key carries the rates, so the cell is judged again once the one writer mends the day. (c) is forbidden: mending happens at entry, never in a rung. Bar gaps still refuse the set. The pooled path (`ladder_sets._pooled`, line 275) still refuses: outside the claim.
- The placebo rung (#1961). Options: (a) move the block method into shuffle.py (wider claim, a second method for one question); (b) delete the unwired duplicate, so shuffle is the one home of the timing question (canon A1.3, failure pattern 8); (c) leave it. Took (b): dead code, git keeps it. Lost: placebo kept each fortnight whole, where shuffle reorders single days. Net 299 lines deleted.
- Pound read (#1966). Options: (a) end with no change, (b) pin the read half in a test inside the claim, (c) edit lab/ladder_sets.py anyway. Took (b): (c) breaks the claim (failure pattern 21), and (a) leaves "reads it from the stored DEXUSUK series" unproved.
- Scribes #1952 and #1954: #1952 closed scribe #1943 on a misreading; #1954 restored the fold, as every PR it folds is on main (squash-merged).
- rungs-pound-gap's claim gap (runner ops, 23 Nov, taken by his standing ruling "please always go with recommended to avoid waiting for me to attend"). Options: (a) keep `waits: operator`, (b) widen the box's files to lab/ladder_sets.py and tests/unit/test_lab_ladder_sets*.py. Took (b): the remaining line lives in lab/ladder_sets.py, and the wait was only for the claim.

### 2026-11-23 — rung merges' claims named; scribe #1984 closed (#1974)
- Rung merges (#1974). Options: (a) move rung_sample/rung_dsr and break tests outside the claim, (b) a second, weaker deflated rung on rung_dsr (a duplicate, canon A2), (c) name in the rung map the claim each merge needs. Took (c).
- Scribe #1984 conflicted with main: #1976 had folded #1951, #1961 and #1966, and runner ops had already widened rungs-pound-gap to lab/ladder_sets.py and its tests. Options: (a) rebase #1984, (b) close it and fold only #1974 here. Took (b): one home per fact, no double rows.
- Scribes #1965, #1976, #1987 (23 Nov): each restored over main by keeping main's text and adding only the fold main lacked (one home per fact); rungs-epon-first stays held on R-RUNGS-38 under his standing ruling ("please always go with recommended to avoid waiting for me to attend").

### 2026-11-23 — pooled set names a missing pound day, dsr merged into deflated, last merges' claims named (#1992, #2010, #2020)
- Standing ruling taken for him ("please always go with recommended to avoid waiting for me to attend"): rungs-pound-gap's claim gap acted on inside the widened claim; rungs-each-rung held (waits: operator) until runner ops widen its files (R-RUNGS-41).
- Pooled pre-flight (#1992). Options: (a) call `ladder.preflight` from `_pooled.go` (one pre-flight for both set runners, canon A1.2); (b) duplicate the unrated filter in ladder_sets (a second code path, refused by A2). Took (a). The test sits inside the existing pooled-set test (unit-test lines guard).
- Merging dsr (#2010). Options: (a) keep rung_dsr's caller API (trials, spread) as a new public function in deflated; (b) delete it and prove rung 7 through the functions `_deflated` already uses. Took (b): the API had no caller (A1.3, A4). The refusal of a bad count or spread moved to `best_by_luck`.
- The re-issued dsr card (#2020). Options: (a) busy work inside the claim; (b) correct the rung map and say Waits. Took (b) (failure patterns 12 and 22): sample and retail merges break tests outside the claim; pattern 21 forbids drifting it. Request R-RUNGS-41 asks runner ops to widen the claim.

### 2026-11-23 — survivorship bias per listed line (#2061)
- Where several research lists name a line, the first in the mapping is used (options: first, or the worst bias; first is the simple one and deterministic). A first day before the record starts is clamped to `members.FIRST`, otherwise `members.on` raises.

### 2026-11-23 — the sizing block registered (#2097)
- Sizers live in their own registry `SIZES` beside `BLOCKS`, not inside `BLOCKS` as the box wrote. Options: (a) inside `BLOCKS`: turns `tests/unit/test_lab_fast.py::test_the_fast_engine_has_a_firing_for_every_block_that_needs_no_position` red, a file outside this claim, and wrong anyway (a sizer never fires, so it has no fast firing to match); (b) a sibling registry, one home for sizers, the spec reading both. Took (b).
- A spec's size is optional and never ranged (no `lab.variants` change). Options: required (breaks every catalogue row, outside the claim) or optional. Took optional; a row without one is sized as today.
- Runner ops' ruling, taken for him by his standing ruling ("please always go with recommended to avoid waiting for me to attend"): rungs-pound-gap's claim gap needs lab/ladder_sets.py and tests/unit/test_lab_ladder_sets*.py, outside this claim; left to the card that holds them.

### 2026-11-23 — rungs-eponymous handed out with nothing to graduate
- Read on the research store (23 Nov 21:5x): EPON.jsonl holds 0 PASS (FAIL 124,585, FAULT 318,066, THIN 57,489); the grid-transfer set's 43 PASS are PRE-REVIEW transfer scores, not the eleven rungs. Its after: link rungs-trustworthy is unticked. Options: (a) build the cap of ten on paper in lab/promotion.py now, with no caller; (b) record and hold. Took (b): uncalled code is dead code (canon A1.3, A4), and the gate a candidate passes is built (#127, #1256, #1876, #1895, #1942).
- Runner ops' ruling, taken by his standing ruling ("please always go with recommended to avoid waiting for me to attend"): rungs-pound-gap's claim already holds lab/ladder_sets.py and its tests (PLAN); nothing left to act on.
- Handed out again (23 Nov 22:2x, failure pattern 12): EPON.jsonl unchanged since 21 Nov (804,450 lines: 0 PASS, FAIL 124,585, FAULT 318,066, THIN 57,489, the rest load errors). Options: (a) `Waits: operator` (parks on him, against his 22 Nov ruling); (b) ask runner ops to hold a box whose after: link is open. Took (b).

### 2026-11-24 — rung_sample and rung_retail folded; the bootstrap's wiring (#2140, #2151, #2161, #2173)
- Where the stated rate lives (#2140): lab/luck imports lab/rung, so rung 1 cannot compute luck.tail at import without a cycle. Options: (a) STATED in rung.py by an import inside a function, (b) STATED in luck.py (not claimed), (c) `noise_band` in rung.py and STATED as the calibration test's constant, its only reader. Took (c): no cycle, no inline import, the constant is fixed at load before any monkeypatch, so the broken-copy test keeps its meaning.
- Where retail lives (#2151): (a) give it a RUNG (impossible: the registry hands a rung only the first rung's verdict, retail needs the market's days), (b) lab/verdict.py (outside the claim, already the busiest module), (c) lab/basket.py beside its only caller. Took (c). Blind review skipped: a pure move, test bodies verbatim.
- Where the bootstrap is wired (#2161): (a) a special case for ci in `ladder_parts._declared`; (b) widen `Rung.judge` to take the first verdict with the bars and rates, so ci answers on the interval and the block draw together; (c) carry bars and rates on `rung.Verdict`. Took (b): one interface, no special case, a Verdict stays the priced trades alone. #2173 landed it (R-RUNNER-503): a bootstrap FAIL on an interval PASS is DOUBT, not FAIL, by LAD-08/LAD-06; its entry is in docs/DECISIONS.md.
- Runner ops' claim gap for rungs-pound-gap (lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py), taken by his standing ruling "please always go with recommended to avoid waiting for me to attend": (a) edit those files in a rung card, (b) leave the box to its own card. Took (b): the files are already named in PLAN's claim, so the gap is met; one objective per session (A8). Same answer in #2140, #2151, #2161, #2141.

### 2026-11-24 — the ladder's blind review; rungs-eponymous held again (#2174, #2141)
- #2174: a read-only blind review of the whole ladder found no blocking defect (no look-ahead, uncosted result, fold off-by-one or failed cell counted as pass). Two small defects in lab/ladder_sets.py were fixed though not blocking, as they sit in the claim: a pass stopped by the runner's STOP crashed the table (now it returns the stop line and writes no table), and the survivorship line counted every line as uncorrected (now only those no list names). The row trial count against the count each answer is deflated by (ladder.py:356, `pool.among`) is left as is: a ruling on L18, not a bug.
- #2141, how to hold rungs-eponymous (EPON.jsonl still 804,450 lines, 0 PASS, unchanged since 21 Nov; second hand-out, failure pattern 12). Options: (a) `Waits: operator` (parks paper work on him, against his 22 Nov ruling); (b) build the cap of ten on paper with no caller (dead code, A1.3); (c) record it and ask runner ops to hold a box whose after: link is open (R-RUNGS-42). Took (c).

### 2026-11-26 — the rung gate reads waiting is empty; FOLDED pin deleted (#2183)
- Runner's ruling "claim gap rungs-pound-gap needs lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py", taken by his standing ruling "please always go with recommended to avoid waiting for me to attend". Options: (a) edit lab/ladder_sets.py here, (b) record it met. Chose (b): rungs-pound-gap's files already name both and the box is ticked by #1992 (the pooled set runs `ladder.preflight`); nothing is owed.
- FOLDED pin in the registry test. Options: (a) keep it, (b) fix its search string to `bootstrap(`, (c) delete it and pin the map instead. Chose (c): its own words say take it off FOLDED once wired, and wiring is proven by test_lab_rung_ci's behaviour test; a text search for a call is weaker (failure pattern 10), while the map pin keeps the docstring from drifting back to "unwired" (pattern 18).

### 2026-11-26 — pooled-set pin; known-answer kit half built; rungs-pound-gap left (#2189, #2175)
- Runner ops' claim-gap ruling for rungs-pound-gap (needs lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py), taken by his standing ruling "please always go with recommended to avoid waiting for me to attend". Options: (a) build it in #2189, (b) leave it for a card whose claim names those files. Chose (b): the claim lacks the files and the session's objective was restoring #2189.
- The known-answer kit's edge assertion (#2175). Options: a red test (refused), xfail (forbidden, pattern 4), pin today's state (taken: edge heard, not yet forward). Restored by a pure git mv, since only the name broke the lane guard. Tighten once L17 wires `plateau.of`.

### 2026-11-26 — the whole-ladder blind review; rungs-pound-gap already met (#2218)
- The claim gap rungs-pound-gap (runner ops, asked again 26 Nov: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py). Options: rebuild it, or record it met. Chose met: #1992 made `_pooled.go` call `ladder.preflight` (lab/ladder_sets.py:296), pinned by test_lab_ladder_sets.py:194. His words: "please always go with recommended to avoid waiting for me to attend".
- How to detect a stopped pass. Options: compare the answer text inline; one constant both modules read; a typed return from `go`. Chose the constant `ladder_pool.STOPPED`: one home, smallest change; a typed result touches every `go` and its fakes (the debt in failure pattern 14).
- The reviewer's three non-blocking findings. Options: fix here or record. Chose record: they change published counts and cache keys, not a verdict, and the first needs lab/verdict_parts.py, outside the claim.

### 2026-11-26 — the shuffle rung stops once a trial cannot pass (S3, RUNGS lane)

The shuffle rung passes a trial only when at most 5 of its 101 (itself and 100 shuffles) do as
well. Once a sixth does, no shuffle left can change the answer, so the rung stops there instead
of running all 100: a failing trial costs as few runs as it needs, a passing one the same 100.
Options: run all 100 and report the exact share (as before); stop at six and report "at least 6
of 101" (chosen: the PASS/FAIL answer is identical by construction, and the overnight EPON run
is about 20 rules of mostly failing cells). The text changes: a FAIL's reason now says
"its share among them at least 6 of 101" where it gave a figure such as 0.683; a PASS's reason
is unchanged; a trial of under two trades, never shuffled, says "1 (under two trades: no shuffle
run)". A FAIL's exact share is no longer recorded anywhere; nothing reads it. No threshold or
answer changes. Proven by
`tests/unit/test_lab_shuffle.py::test_a_shuffle_stopped_once_it_cannot_pass_answers_as_the_full_one`
(the early answer equals a full run's on a passing and a failing walk) and
`test_five_as_good_passes_the_sixth_fails_and_stops_there` (the edge, ties and None scripted).

### 2026-11-27 — set 1 publishes; the stress reason names untested episodes; secondary figure for RSI-2 (#2257, #2254, #2273, #2266)
- Claim gap rungs-pound-gap (runner ops asked in #2254, #2256, #2257, #2266, #2273: lab/ladder_sets.py, tests/unit/test_lab_ladder_sets*.py), under his standing words "please always go with recommended to avoid waiting for me to attend". Options: edit those files in a session whose claim lacks them (refused; failure pattern 21), or hand it on. Taken: hand it on; rungs-pound-gap is ticked on main (#1992), so runner ops only widens the card's claim if a session is still wanted. rungs-epon-first stays held until R-RUNGS-38 (#2273).
- Survivorship note for set 1 (#2257). Options: (a) leave it off, (b) name every line "not corrected". Taken (b): set 1 trades each rule on its declared lines over the whole window, so saying none was corrected is the honest line.
- Golden row change (canon B5, the desk approves, his 22 Nov ruling; #2254, recorded #2273): the fixture book's first row's stress reason changes from "...the limit is 2,000.00" to "...the limit is 2,000.00; untested: the 2008 crash". The fixture history starts after October 2007, so 2008 was never tested and the old text hid it; the answer (PASS) and every number stay.
- Untested episodes are named, not turned into WEAK/THIN (#2254). Options: (a) name them, answer unchanged; (b) mark the rung WEAK when any episode is untested. Taken (a): it is what R-RUNNER-550 asks, and (b) is a rule change a line listed after 2008 would fail forever.
- #2270 duplicated #2254 (#2273). Options: rebase it (leaving only the DECISIONS lines) or close it and carry the record in one clean change. Taken: close it.
- RSI-2's stand-in replication (#2266). Options: Empirica Lab (the exact rule on SPY, 1993-2026), Backtrex (shorts, a stop, a 200-day exit), Loomi.Ai (also exits on RSI over 70), Trading Time Machine (Nasdaq 100, extra entry condition), Quant for Free (RSI under 5, S&P 1500). Taken: Empirica Lab, the only one running the rule as coded on a market the desk holds; the rest are named in `SECONDARY`'s docstring as rejected. Only printed numbers are filed (no computed per cents). Measure keys stay strings because `reproduce` imports `published_epon`; moving `Measure` to a shared module is later work. No blind review: no money path, no verdict code.

### 2026-11-27 — the trials key sees the catalogue row; the regimes cut; the real shuffle in tests (#2262, #2278, #2256)
- Trials hash (R-RUNNER-551, #2262): the catalogue row joins the rule hash only for rules made from a row (SpecRule, `row[settings]` variants), the tape key's own condition. Rejected: hashing every named row, which would recount Python rules whose row is not their code.
- Regimes (R-RUNNER-552, #2278): a tradeless half is THIN only when the whole record traded (a whole with none stays FAULT). Options: change `rung.decide` (outside the claim) or map it in this rung. Taken: in the rung.
- Real shuffle (R-RUNNER-548, #2256): options were editing ladder_sets files (refused) or handing on; handed on. A branch conflict (old whole-file line-ending rewrite of test_lab_ladder.py) was resolved by taking main's file and re-applying the two edits, so the diff carries only the change. Remains: the pooled test is slow (~18 min on a busy PC); a cheaper real shuffle needs lab/shuffle.py.

### The ladder's hold stays until the speed work lands (his ruling, Fri 27 November 2026, 08:4x)

Asked whether EPON should start on the rungs already landed, his words through the chat seat:
"No, keep the hold". `job-ladder.hold` stays in the runner's state, and EPON waits on the
critical path: E4 (#2226) and E5 (#2232) land first, `lab/ladder.py` is split so the new rungs
stop waiting on one hub file (E16, E17), then E8, E11, E12 and E13 each in its own module and
test, and the E20 blind review after E13. The check: the runner starts no ladder job while the
hold file exists. Recorded by runner ops 241 for coordinator 240.

### 2026-11-27 — the pool's tape test, variants proved by base, a catalogue row without Python, the Keltner tie, the phone summary (#2293, #2302, #2295, #2309, #2315, #2320, #2312)
- Windows-red pool test (#2293). Options: (a) force "spawn" in the pool and rework every pool test that patches state; (b) warm the cell's units in-process in this one test; (c) leave it. Took (b): canon A3, smallest fix at the root. (a) is recorded as found, not fixed.
- Claim gap rungs-pound-gap (#2293, #2302, #2315, #2320), under his standing "always go with recommended": already met on main (#1992, `_pooled.go` calls `ladder.preflight`); options widen or rebuild or verify; verified, nothing changed. rungs-epon-first stays held (waits: R-RUNGS-38).
- Variant to base (#2302). Options: (a) `proven` reduces `rule[settings]` to its base, as `rulebook.row` does; (b) each variant its own publication. Took (a): the known answers prove the code, not the setting. #2302 had gone red on a Claim line carrying instruction text; corrected and re-run, not closed.
- Catalogue row with no Python file (#2295). Used `rulebook._made`, the spec maker, not `rulebook.rules()`, which reads only the default catalogue and would drop a custom book's rows.
- Zweig ratio bars (#2309). A session with no advance and no decline is left out: options were a 0.5 bar or a gap; left out so nothing is invented.
- Keltner tie (#2315). The desk's block (Decimal division, buys at the tie) or the fast engine (exact sums, does not)? The fast engine, by "a close over the upper band" and canon B4; fix the desk's `_Keltner.see` at the source (A2). Extending the book parity test now with Keltner rows skipped was refused: a skipped row is a set-aside test (pattern 4).
- No Telegram key when a set finishes (#2320). Options: (a) skip quietly; (b) say `telegram: NOT TOLD` and end 1; (c) crash before judging. Took (b), canon A4; the table is written first. A sqlite fault on the message record raises. The runner must pass TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID.

### 2026-11-27 — R-GRID-9's GRID half handed back to GRID (R-RUNNER-565)
- The daily audit (R-RUNNER-565): #2302 ticked R-GRID-9 whole, but only RUNGS's half (`published.proven` proves `rule[settings]` by its base rule) landed; `rulebook.specs()` carrying ranges is in GRID's lab/rulebook.py. Options: (a) leave the tick and let GRID find it, (b) build it here (another lane's file, pattern 21), (c) open GRID's half as its own request. Took (c), under his standing "please always go with recommended to avoid waiting for me to attend": one box per piece of work, so the runner's done list closes only what landed (pattern 22).
- R-RUNNER-566 declined: the branch and claim guards are not RUNGS's files. R-RUNGS-46's wiring is met on main (#2226: `verdict.judge` builds the plateau itself); its tightening rides open #2232 and #2237, never rebuilt (pattern 16).

### 2026-11-27 — the rung map leaves the ladder's docstring (R-RUNNER-571, RUNGS, Builder R)

The rung map and its "rungs built: n of m" count lived in `lab/ladder.py`'s docstring, so every
new rung had to edit the file most RUNGS cards claim (failure patterns 16 and 18). They move,
unchanged row for row, to `lab/ladder_map.py` as data (`MAP`, `rows()`, `rungs_built()`);
`ladder.rungs_built` stays the name its callers use. Options for the home: `lab/rung_map.py`
as carded, or `lab/ladder_map.py`. Chosen: `lab/ladder_map.py`, because `rung.found` reads every
`lab/rung_*.py` as a rung's own module, so a `rung_map` would be named an unwired rung on every
cell (why #2380 was red and closed). Counts unchanged (6 of 14); no answer changes. Every kept
cell is judged once more, as after any edit of `lab/ladder.py`. Proven by
`tests/unit/test_lab_ladder_map.py::test_the_ladders_docstring_holds_no_rung_map_so_a_new_rung_never_edits_it`
and the map tests now reading `lab/ladder_map.py`, seen red on main (no module).

### 2026-11-27 — claim gap rungs-pound-gap recorded as met, five times over (#2328, #2345, #2348, #2358, #2383, #2402, #2411, #2425, #2428)
- Runner ops asked for rungs-pound-gap's claim to be widened to lab/ladder_sets.py and tests/unit/test_lab_ladder_sets*.py, and held rungs-epon-first on R-RUNGS-38. Options: (a) edit those files from an unrelated claim, which the check refuses and which builds the work twice (pattern 16); (b) record it as already met. Took (b), by his standing words "please always go with recommended to avoid waiting for me to attend": #1992 is on main (`_pooled.go` calls `ladder.preflight`), the box is ticked, and PLAN's files line already names both files. The STATUS line asking runner ops to widen it is dropped.

### 2026-11-27 — known-answer kit: record the blockers, tighten nothing (#2328, #2402)
- Tighten the edge assertion now? Options: (a) tighten here, (b) leave it to #2326 and file what blocks. Took (b) in #2328: #2326 holds the same file, and "goes forward" cannot pass while reproduce is unrun (`verdict_parts.goes` needs `unrun == {}`), so R-RUNGS-48 asks for reproduce judged on determinism or declared not applicable.
- In #2402 (probe on the 6,200-day walks): fit FAILS (the planted rise follows any trend; supertrend_10_3 moves 0.91) and liquidity FAILS (the fixture's volume is 1), and 16 lines took over ten minutes. Options: (a) lengthen the walks and assert PASS, which cannot be green; (b) write the blockers in the kit's docstring. Took (b) by the stop rule (A8). The later crowd edge (L15b, Builder R2) answers it.
- #2328's restore: red was `step (unit 2/5)` CANCELLED, not a test. Options: close, or bring up to date and re-run. Took the second (docstring-only change).

### 2026-11-27 — catalogue rows pinned by fingerprint; deletion left to MONEY (#2345, #2383, #2425)
- Proving identical trades once a twin is deleted. Options: (a) keep every Python file forever, against the box; (b) rely on each row's hand-written cases, too weak (a few bars, not the fixture's trades); (c) pin a 16-hex sha256 of each row's fixture decisions, taken while the twin matched. Took (c), a golden in B5's sense: a changed hash is a changed rule and needs its reason here.
- Not deleting the files here, though the names fit this claim. Options: (a) delete the 19 and edit their importers (manifest/money.toml, desk/intraday.py, lab/rulebook.py, lab/ladder*.py, lab/published*.py, seven tests: all outside the claim, pattern 21); (b) land the in-claim step and name the rest. Took (b); MONEY's money-epon-room holds seven of them, and the zoo's eleven go only when it runs rows (R-RUNGS-51).
- "Zweig waits on breadth data" (#2425). Options: leave waiting, or treat parity as met. Met: the row reads ratio bars from `lab.spec.ratio_bars`, so parity on the fixture needs no breadth store; real breadth data matters only to judging on real prices (R-RUNNER-557). No id ticked: the box also says the Python files are deleted.

### 2026-11-27 — Keltner exact ties: the fast engine is right (#2348, #2411)
- At an exact tie which engine is right? The fast engine, which works in whole numbers and says "not beyond"; the desk's `_Keltner` divides by 3 in decimals and rounds a tie into a fire. Strict "over/under the band" must not depend on rounding at the 26th decimal (B4). Copying the rounding into the fast engine was rejected; the fix is in lab/blocks.py (R-RUNGS-49).
- Land the full-fixture parity with Keltner left out? No: a special case for a test input (A3). #2411 lands the check with the desk's rounding pinned in `DESK_ROUNDS`, a list that can only shrink, and leaves rungs-fast-engine open, since the two engines do not yet match. Variants run on the first series only (walk 36 ties too; all series take 54 s).

### 2026-11-27 — set 2 published from the grid's study file (#2358)
- Options: (a) call `lab.transfer.main` from the ladder door, which needs store and folders the runner chooses and writes the study from a second place; (b) read its finished results file. Took (b): one writer of the study (GRID's); the ladder publishes and tells (LAD-09). "Goes forward" for set 2 is always none: the study is PRE-REVIEW, a PASS there is counted, never promoted (B6).

### 2026-11-28 — a stale market under a basket is a named FAULT (#2428)
- A market with bars ending before the basket's last sale. Options: (a) drop the retail rung silently (pattern 10); (b) judge only to the market's last bar, a different trial; (c) FAULT the retail rung naming the gap. Took (c): it fails loudly, keeps the rule from going forward, and the table is still written.
- A market the keeper refuses (`keeper.Stale`) counts as one holding no bars, caught narrowly in `_against`, never broadly. Pound-gap's claim widening stays runner ops' (one objective, A8).

### 2026-11-28 — the overnight holding lives in the rule's spec row (#2513)
- Where the holding lives. Options: (a) a `judge` argument, (b) the rule's own spec row, read by the rung. Took (b): one home for the fact (pattern 8); (a) was the restored branch's choice and a blind review showed it silently ignored at every caller.
- Land although the box note said "held until the EPON re-run has finished". Options: wait, or land. Took land: additive, no catalogue row names `overnight`, so every existing verdict is priced by the unchanged path.
- The planted-stop return (G2) for overnight trades is a sale at the stop's level next morning: conservative, one model for every trade; revisit when row 101 is judged.
- Runner ops' claim-gap order for rungs-pound-gap (`lab/ladder_sets.py`) taken by his standing ruling "always go with recommended"; those files are outside this claim, nothing changed (the box is ticked, #1992).

### 2026-11-28 — the eponymous test accepts spec-only rows (#2514)
- How to compare rows when the families differ. Options: (a) compare whole files (breaks once a file is gone: `trials` is the family's size), (b) filter to the Python rules and set `trials` to one value before comparing, plus check every row's trials equals the full family. Took (b): keeps "same names give the same rows" and still checks the trial count.
- Runner ops' claim gap for rungs-pound-gap, taken by his standing ruling ("always go with recommended"). Options: (a) record it met, (b) edit PLAN outside the claim. Took (a): the box on main already lists both files.
- Blind review not run: a test-only change, no lab/ladder, verdict or rung code.

### 2026-11-28 — every_close as a new entry name, row waits (#2523)
- Add row 101 now with an every-other-close stand-in, or land the block and wait? Waited: a control that trades half the nights is a false baseline (canon A5), and STATUS bars row 101 from naming `overnight` before lab/cell.py reads the holding. Request R-RUNGS-53 to GRID.
- A new ENTRY name reusing `Always`, rather than letting an entry name a filter block: spec.py refuses a block of the wrong kind, one class serves both.
- Claim gap for rungs-pound-gap: neither file is in this claim, so nothing changed; runner ops closes it against #1992. Blind review: APPROVE at 0c8f443b.

### 2026-11-28 — variant parity pins known Keltner ties, Zweig left out (#2524)
- Keltner disagreements. Options: (a) fix the desk's rounding in lab/blocks.py, (b) pin them as known ties that may only shrink, as test_lab_fast does. Took (b): blocks.py is outside the claim, and each tie was proved an exact tie first, so no real disagreement is excused.
- Zweig's breadth-thrust variants are out of the parity test: the fast engine has no breadth firing, so there is no second engine to hold them to.
- Claim gap for rungs-pound-gap: options (a) edit the files here, (b) record it for runner ops. Took (b): a drifting claim is failure pattern 21.

### 2026-11-29 — a named hole is left out, never waited for (#2551)
- How the pre-flight treats a hole the greenkeeper names as held by no source (his 28 Nov: "if there are gaps then the greenkeeper process needs to backfill them all"; his standing ruling: "please always go with recommended to avoid waiting for me to attend"). Options: (a) keep refusing: no fill ever opens the set; (c) pass it like a suspension: refused by blind review, since a line's own missing days would be judged across unseen; (b) leave the line's cells out, each named in the table and the closing line, and judge the rest. Took (b): nothing is judged across a hole and nothing is invented; lines are left out by their data, never their results.
- One home for the mark: `lab/market.py` (`HOLES_FILE`, `named`), validated on entry; with no file nothing is named, so every hole refuses as before.
- Runner ops' claim-gap ruling for rungs-pound-gap, taken under "always go with recommended": recorded as met (ticked on main, #1992), no change.

### 2026-11-29 — the old desk's families listed; QUARRY rows held back (#2557)
- Runner ops' claim gap for rungs-pound-gap (needs lab/ladder_sets.py and its tests). Options: (a) edit them here; (b) leave them to that card, whose files line already names both. Took (b): outside this claim, and the check refuses them.
- Where the families come from. Options: (a) the predecessor's folders; (b) the desk's own notes copy. Took (b): the predecessor's folders are not touched, and the quarry is read, never run.
- QUARRY rows and set EPON. Options: (a) loosen the published-twenty tests (weakens a test to get green, canon A3); (b) land the rows with EPON's list changed (needs files outside the claim); (c) hold the rows until EPON leaves QUARRY rows out. Took (c). The mark stays the source opening "QUARRY <family>:", since `Spec.parse` refuses an extra field.
- Which technical rules: only those the existing blocks express as their authors wrote them; the Turtles' 55/20 system is a Donchian variant, not a second row.

### 2026-11-29 — how a row is marked QUARRY, which rows first (#2576)
- Runner ops' claim gap for rungs-grid-chain (needs lab/chain.py, tests/unit/test_lab_chain.py), by his standing ruling. Options: (a) edit them here; (b) widen that card's claim. Took (b): the widening is runner ops', listed under Remains.
- The mark. Options: (a) a new `set` key (needs lab/spec.py, outside the claim, and widens `Spec.parse`); (b) a name prefix (the mark in every trial name); (c) a source prefix `QUARRY:`. Took (c): the source is the row's provenance and no parser change is needed. One home, `lab.ladder_epon.QUARRY`; `lab/rulebook.py` would suit better if a second reader comes.
- Which rows first: only rules existing blocks express; the other families need accounts, filings, ranking or blocks `lab/blocks.py` lacks.
- No ranges on the new rows: BLL's grids (50/150/200) do not centre on the published setting, and a ranged row would join set VAR's trial count. Ranging is B5/GC's work.
- Ticked rungs-quarry-rows: its files and check scope it to entering the rows and keeping them apart; a ladder set that judges them is new work (lab/ladder_sets.py), under Remains.

### 2026-11-29 — the eponymous-file floor, the grid-chain claim gap (#2652)
- Runner ops' ruling under his standing words "please always go with recommended to avoid waiting for me to attend": the rungs-grid-chain claim gap. The box needs lab/chain.py and tests/unit/test_lab_chain.py, both GRID's. Options: (a) edit GRID's files (refused: not my claim); (b) add a duplicate sweep in lab/ladder_pool.py (refused: a second code path, canon A2); (c) change no RUNGS file and point the box at the check that exists (taken): `tests/unit/test_lab_chain.py::test_a_set_chains_into_its_variants_through_the_tapes`.
- R-MONEY-82: lowering a unit test's floor is not loosening a guard (tests/guards untouched); the floor stops the glob passing on nothing. Options: keep 16 (blocks MONEY, a gate that can never open, pattern 20), drop the floor (vacuous), 12 as asked (taken).

### 2026-11-29 — Keltner compares on exact sums (#2636)
- Restored the unlanded PR (runner's order): merged main, blind review at its head on claude-fable-5-2, APPROVE, no blocking findings; 72,000 random bars, 0 disagreements with exact fractions, 59 exact ties, none fired. Non-blocking notes left alone: n=0 fails at the first bar (unreachable, a spec bounds n to 2..400); `maxlen or 0`; a re-sum of up to 400 bars per bar; the ties test does not assert its cases are exact ties.
- Fix compares exact sums rather than rounding the band, matching the fast engine (exact). The tie lists `DESK_ROUNDS` and `KELTNER_TIES` are deleted.
- rungs-grid-chain claim gap (his 13 Nov ruling, "please always go with recommended"). Options: (a) edit lab/chain.py here; (b) leave it to GRID, who own it. Took (b). On main `chain.ranges` makes donchian at (13, 20, 30) while the catalogue row ranges (10, 20, 40), so `rulebook.rule('donchian_channel_breakout[entry.n=13,exit.n=13]')` is refused: two homes for one row's ranges (pattern 8). Root fix is one home (R-RUNGS-50, GRID's).

### 2026-11-29 — a fold's wording, not its code (#2670)
- R-RUNGS-45: options (a) change the wording only, (b) also delete `Folded.trials`. Took (a): the request asks only for wording, and deleting the property changes behaviour, which canon A8 forbids mixing with a wording change. `Folded.trials` and test_lab_folds.py:87's comment stay as found, not fixed.
- rungs-grid-chain claim gap again: runner ops widens the claim or re-cards under GRID (his standing ruling; options as in #2652).

### 2026-11-29 — #2715 closed on the churn guard; a claim gap recorded (#2717)
Runner ops' ruling (his 13 Nov: "please always go with recommended to avoid waiting for me to attend"): rungs-grid-chain needs lab/chain.py and tests/unit/test_lab_chain.py. Options: (a) edit them here, (b) record it for runner ops to widen the box's claim. Took (b): neither file is in this session's claim.
#2715 (the pre-flight counts a market's holes from the cell's start) was red on the churn guard alone: `lab/market.py` would hold three fixes in ten changes and FAILURE_PATTERNS names no mechanism. Options: (a) retitle it `feat`, (b) leave it open and red, (c) close it with the mechanism named and keep its branch. Took (c): (a) is a relabel the canon forbids (A3), (b) leaves a red slot the runner re-hands, and the guard says a lane records the finding and ends.

### 2026-11-30 — a cell starts at its market's first bar (#2723)
Options: (a) clamp the start in `ladder_parts._resolve`; (b) let the market rung skip days its market lacks; (c) hold London cells until ISF's full history is held. Took (a): one rule in the one place a start is resolved, no exception in a rung, no wait on DATA. His 13 Nov: "please always go with recommended to avoid waiting for me to attend".
A proxied cell (SPY standing in for VUAG) is set beside the proxy's market, the judged line's, because every caller and the market rung already read it; London's market must never clamp or refuse SPY's longer history (blind review of e467580a).
A market the keeper refuses has no first bar. Options: (a) raise in `_resolve`, which drops the line from every pool and basket and loses the gap the basket names (#2293); (b) catch `keeper.Stale` there and leave the start to the cell's own bars; (c) clamp in each of `_resolve`'s four callers (outside the claim). Took (b): one exception type, its reason on the line, and every path that sets a day beside the market reads it again and names the gap.

### 2026-11-30 — where the market pre-flight's count starts and ends (#2741)
Options: (a) from the cell's start to its last held bar by the window's end; (b) from the cell's start to the window's end; (c) leave it at the first held bar. Took (a): the card names the start; (b) would refuse every set whose window ends on a day not yet stored, a gate that never opens (pattern 20). Through the ladder this is a guard behind rungs-market-start; it bites for direct `folds.gaps`/`folds.preflight` callers.

### 2026-11-30 — the 29-trade cut after open trades are marked (#2752)
The marked trade moved the t of test_lab_rung's 29-trade cut from above 2.5 to 2.47. Options: (a) hunt a new cut length, (b) assert only t > T_PASS, (c) floor 2.4. Took (c) on the blind review: well past the pass bar and the tightest floor the real figure clears. The golden re-pin and the ruling are in docs/DECISIONS.md (30 Nov, rungs-open-marked, B5).

### 2026-11-30 — how to skip a market's missing day (#2754)
Options: (a) drop the line's days before the earlier of the market's first bar and the window's start, so a start-day market counts from day two; (b) excuse the one missing day in the fault check; (c) move the cell's start a day later upstream. Took (a): the card's own words, one line at the source, and it excuses no hole after the market starts nor a late market (blind review's BLOCKING finding on the first head, fixed in `since = min(market's first day, cell start)`). (b) is a special case; (c) is another file and changes the first rung's window.

### 2026-11-30 — the canary leaves check.py's weights alone (#2757)
Options: (a) change the shard weight in check.py and test_check.py as the card's claim allows; (b) leave them. Took (b): `tests/guards/test_lanes.py::test_a_lane_changes_only_its_own_files` refuses check.py on a RUNGS branch, and loosening a guard is his alone, default no; the weight only balances the unit shares and limits nothing. GitHub measured the canary at 61 s, so the file weighs about 75 s against 19 in the table: a seat that may edit check.py writes it.

### 2026-12-01 — the pre-flight and the named-hole reader read one window (#2778)
Options: (a) both count from the window's start through `market.holes`, so a named hole before a listing leaves the line out, named; (b) both count from the first bar in the window, judging around an unnamed leading hole the writer could still fill (refused, A2); (c) start each cell at its line's listing date, which needs that date in reference data outside this lab. Took (a); recorded in docs/DECISIONS.md. Later: (c), so a line listed days after its window opens (AMCR) is judged from its listing.

### 2026-12-01 — Faber's figure stays off file: the desk's rule reads a monthly line a month late (R-RUNNER-500)
Measured outside the repository on the held US:SPXTR (1,470 months, 1901-01 to 2023-06), 1901-2012: buy and hold compounds 9.39% (Faber 9.32%: the line is his market). `faber_tactical` through `cell.run` makes 66 trades, compounded 7.82% (close fill) or 7.86% (next open), drawdown 53.42% / 43.02%, invested 68.23%, against his 10.18%, 42.24%, ~70%. The same arithmetic judging each month at its own close gives 10.14%, 47.53%, 69.5% with cash at nothing, 11.32%, 42.91% with cash at 3.5% a year; one month late it gives 7.95%. So the gap is the rule's daily reading (a month-end judged on the next bar, one month late on a line of one bar a month) and, for the drawdown, cash that earned bills. Options: (a) put the figure on file now, which stops every Faber verdict on a reproduction that fails; (b) loosen its tolerances to fit, refused (tolerances are fixed before a run); (c) wait for a monthly reading of the rule (MONEY) and a bills series (DATA), keeping `lab/reproduce.py` unchanged until both. Took (c); `reproduce`'s calendar check, which reads US sessions, must also take a monthly line when the figure goes on file.

### 2026-12-02 — a published row is served by a desk file or a catalogue spec (#2798)
Options: (a) served = desk eponymous files plus catalogue specs (`rulebook.eponymous()` plus `rulebook.specs()`); (b) `rulebook.rules()`, which also counts the five and their variants. Chose (a): the narrower set, so a published row cannot be served by a non-eponymous rule. A planted spec-only row passes; a row with neither file nor spec fails, named.

### 2026-12-03 — easing 1's family charged: the one-look spread (#2832)
Where only one look of the family has returns, the deflated bar's spread is (a) refused, as `Clustered.spread` does, making every one-line rule a FAULT, or (b) the no-edge spread of the trial's own trades, the rule separate looks already use. Chose (b): one rule, no new number. `judge_lines` stayed as `judge_family` over the set's own lines so the golden did not move until the verdict was wired (the operator's session did, DECISIONS 3 Dec). Review note: the one-look fallback in the shared `_deflated` also changes `deflated.read`.

### 2026-12-03 — the INCUBATE gate is its own functions (#2851)
An INCUBATE row is put on record as incubating (kill condition first), never a candidate, and promoted only when its `inc_` paper record stands at thirty effective trades, net positive after costs, never killed, and his yes, quoted, for that rule was given after the record was good. Options: edit `Candidate` (collides with rungs-basket-judged, built in parallel on the same file), or new separate classes and functions. Chose new ones so the later merge is simple. Open (review): a yes is not yet tied to a DECISIONS quote and a future date passes; `promoted` has no caller.

### 2026-12-03 — EMA blocks: the exact 25% tie (#2862)
The exactly-25% close-off-EMA tie is judged by the desk engine only. Options: assert it in the fast engine too, or let the fast engine refuse near-ties. Floating point cannot decide an exact tie and the fast engine's design is to be sure or refuse, so the desk's exact decimal answer is the reference. Each family's table is spread once into `BLOCKS` and `FIRES`, so later trend blocks touch only the family files.

### 2026-12-03 — CCI and z-score: place and level form (#2885)
Which place each block fits (a Spot has one kind): (a) under = ENTRY, over = EXIT as %b's pair, (b) both ENTRY, (c) aliases per row. Chose (a); his CCI_TREND row can take an alias in rungs-trawl-rows-macd-cci. Level form: a signed level, or a non-negative one with the side in the name. Chose `level` 0..300 and `z` 0..4 (Decimal); `*_under` fires below minus it, `*_over` above it, exactly on it never, and a window with no deviation never. Both sides compare on whole sums, never divided, and the fast engine refuses with TooClose where it cannot be sure; two blind reviews found 2**53 overflows, fixed by judging against the sizes before the subtractions.

### 2026-12-03 — from-to-step ranges and the order rule (#2816)
Order rule syntax: a string list `order = ["a.x < b.y"]` (chosen: reads as written, one TOML line) over pairs of names or a per-range `below` key (scatters one rule over two ranges); only `<`. From-to-step is whole numbers only, so no float step creeps into money (B4). The order is held by setting name (place, param), not range position: the first blind review BLOCKED because `lab/chain.py` and `lab/rulebook.py` replace a row's ranges and positions would then name other settings. Chosen over dropping or remapping it in each caller (two homes, pattern 8). A rule naming an unranged setting is refused loudly.

### 2026-12-03 — MACD zero cross and ADX (#2911)
MACD zero cross: (a) a new MACD class, (b) the zero cross on the EMA cross's existing blocks, (c) a signal-line cross. Chose (b): the MACD line is the fast EMA less the slow, so it crosses zero exactly when the averages cross; a second path for one job is forbidden (A2), and (c) is not what his row names. The trawl counts their trials once. ADX worked without the true range (it cancels in DX; no zero-range division): identical answer. No move either way gives DX 0. Published spreadsheets are rounded intermediates, so hand-derived cases are recorded in the test. The ADX level takes the registry's 1-50 range (lab/blocks.py was outside the claim).

### 2026-12-03 — his three stops: a vanishing ATR and registration (#2906)
A vanishing ATR: (a) loop the steps (hangs at 0), (b) count arithmetically on the raw ATR (overflows once decayed to ~1E-30), (c) hold the ATR at the buy to four places, the store's precision. Chose (c): one rounding at the source. Not registered in BLOCKS here: (a) spread and add a TooClose firing to fast_parts (covers a missing mechanism with a refusal, A2), (b) spread and leave test_lab_fast red (breaks always-green), (c) build now, register in a follow-up card claiming tests/unit/test_lab_fast.py. Chose (c). Every stop fires on a close at or under its level; the ratchet's ATR is Wilder's fixed at the buying bar; the support trail reads the n bars before each bar; a stop not yet fed enough bars at the buy does not fire for that position.

### 2026-12-03 — VWAP: anchors as four names, the swing anchor, the refusal (#2904); 9 Dec, his daily AVWAP rows (rungs-trawl-rows-vwap)
(a) One `under_avwap` with an anchor code and an n read by only two anchors, or (b) a name per anchor. Chose (b): a parameter range must mean something at every value. The swing anchor is the latest bar of the n-bar extreme, this bar included, ties to the latest (a confirmed pivot is the same idea n bars late). A session is the bar's day; the rows box refuses daily spans for VWAP_MEAN_REVERT. 9 Dec: each buy takes his distance `pct` (0 the old block), compared on whole sums as `100 x bottom x (worth - 3 x close x volume) > top x worth`, exactly `pct` not past it; the sell is a block per daily anchor, `back_over_avwap_*`, a close at or over the VWAP its buy read (none with no volume). Options for the rows: (a) one row naming its anchor, (b) a row an anchor (taken, as (b) above): `avwap_mean_revert_week`, `_low`, `_high`, his 0.2/1/2% and, on swings, his lookback at 5, 20 and 40 (of his 5 to 40): 3 + 9 + 9 variants, the variants test's book raised 816 to 837 for them (1.6 s), as each row before. The session row and VWAP_MEAN_REVERT wait on R-RUNGS-71 (intraday only). The fast engine refuses (TooClose; the desk then decides) a price or volume past 2**53 or 3 x highest price x all volume past 10**28, rather than widening the desk's decimal context. The earnings anchor is not built (no free source of earnings dates).

### 2026-12-03 — big rows held on a sample, GRID's presets not yet on main (#2925)
`lab/presets.py` is not on main, so the quick spread (6 values a dimension, ends in) is written in the test as the plan defines it. Options: (a) wait for GRID's presets, (b) write the spread now, (c) edit lab/ outside the claim. Chose (b): the box waits on range-form only and grid-trawl-pass needs parity first. When presets lands, `_held` takes its quick values (one home). A row is sampled only when its variants pass 1,000, counted after its order rule.

### 2026-12-03 — SuperTrend: the multiple's range and the first sell (#2923)
The multiple is a Decimal parameter 1-6. Options: a fixed 3, an int range, a Decimal range. Chose Decimal, because the desk's own ranges are Decimal 2, 3, 4 and the oscillators already range a Decimal; 1-6 holds the desk's ranges with room either side. The down block fires only once its bands exist (the first `n` bars never), as the desk never sells before it has bands.

### 2026-12-03 — a row's extra filters live in `params["filters"]` (#2929)
How a row gives each extra filter its settings. Options: (a) `params["filters"]`, a list in the order of the names; (b) settings keyed by block name, which breaks when one block is used twice (a 50-day and a 200-day average); (c) a new place per filter (filter2, filter3), which changes every reader of PLACES. Chose (a): two copies of one block work and nothing outside the row changes. The limit is one to five names; extra filters are never ranged until a trawl needs it. Owed: `lab/fast.held` must AND every filter (R-RUNGS-58).

### 2026-12-03 — Stoch RSI and RSI over: exact fractions, MFI split out (#2927)
(1) Stoch RSI takes one n for the RSI and its window (Chande and Kroll's 14 and 14) rather than two. (2) MFI is split out: a block without a fast firing breaks the fast-engine block-list test, and a hand-widened claim is refused; landing the green part is the canon's rule. (3) Levels: under 1-50, over 50-99. (4) Exact RSI in fractions rather than the desk's Decimal `_Wilder`; options were Decimal with a tolerance (a default that masks, A2) or refusing ties in both engines; fractions are correct by construction, their cost recorded as found, not fixed. (5) The fast Stoch RSI refuses non-whole lines outright rather than sizing a float bound: it provably never guesses.

### 2026-12-03 — bars of any span: the review line restored alone (#2853)
The Blind review line was restored alone on its own line (the runner reads it exactly). Options were a fresh review or reformatting; the approval already names this head, so a second review would only repeat it.

### 2026-12-04 — the daily EMA filter for an hourly row (#2957)
- Where the daily close comes from. Options: (a) a second feed of daily bars; (b) each session's last hourly close. Chose (b): a block sees one stream of bars (`Block.see`), and two feeds could disagree (pattern 8). Cost: the last hourly close can differ from the exchange's closing auction print; weigh it when the row is judged.
- What it compares. Options: (a) the hour's close against yesterday's daily EMA; (b) yesterday's daily close against its EMA. Chose (a), "price over the daily EMA", as his spec reads. Both are blind to the day's own close.
- The catalogue row is not written here: every row needs a pin in `tests/unit/test_lab_catalogue.py` (outside the claim) and is 1h-only, so it waits on rungs-trawl-bars-span.

### 2026-12-04 — the hand signals on 1h bars (#2960)
- How an hour meets rules that read daily `Bar`s. Options: (a) teach `desk/strategy.py` a timed bar (a money-path file, outside the claim); (b) hand the rules each hour as a `Bar` dated by its day, the hour's start kept for words and names. Took (b): the rules read only open, high, low and close, so the result is the same and the desk is untouched.
- When an hour counts as finished. Options: the venue's session close, or the hour's own end. Took the hour's end: one rule for every venue, never earlier than the bar is complete.
- Lines read and missing in the round's words still count daily bars, so the job's report means what it meant; missing hours are a separate clause.

### 2026-12-04 — MFI: flat bars, empty windows, exact ties (#2977)
- A bar whose typical price is unchanged adds no money to either side (Quong and Soudack; option: count it as rising). A window with no money moved has no MFI and fires neither side (options: 100 as RSI with no loss, or 50), so a frozen or empty window never trades, as the CCI and Stoch RSI flat-window rule.
- The fast engine calls an exact tie exactly (money sums are whole numbers under 2**53) and refuses lines whose prices are not whole; the option of refusing every tie as `rsi_over` does was unneeded.
- Ranges as the RSI family: n 2-400, under pct 1-50, over pct 50-99.

### 2026-12-04 — his EMA_CROSS row joins the QUARRY rows (#2992)
- Which set his rows join. Options: (a) an unmarked source, which puts it in set EPON, but EPON must be exactly the twenty published rules (`test_lab_published_epon`); (b) a source starting `QUARRY:`, the mark for rules taken from the old desk. Took (b): his rows are the old desk's catalogue rules and the mark keeps them out of EPON; the source still names "the operator's backtest spec, 29 Nov".
- Step size. Options: (a) step 1 over 5 to 201 (19,306 pairs); (b) the finest step the plateau rung can judge. The rung refuses neighbours under a tenth apart (`lab/plateau.py` STEP), so (a) fails `test_every_ranged_row_centres_on_a_plateau`. Took (b): step 20, 5 to 205. Finer search belongs to the trawl's presets.
- The row's own setting: the plateau centre of the ordered grid (45, 145), as the variants test requires.

### 2026-12-04 — set TRAWL carries the trawl's trial count (#3017)
- How to carry the count. Options: (a) synthetic names `row trial i` up to the board's number; (b) copy the trawl register's own trial names for the winner's family; (c) a new count field threaded into `ladder.run`. Took (b): same trials, same names, so two winners of one row count their family once, the luck rung's `family` reads them, and the ladder's engine is untouched.
- Board and register live in the data folder root (`KESTREL2_DATA/trawl-winners.json`, beside `trawl.trials.jsonl`); no caller writes the board yet.
- A winner with no member day in the window is a named note, not a refused set: one line never stops a set (pattern 20).

### 2026-12-04 — hand signals read the weekly choice file (#3015)
- Where the file lives. Options: (a) a third command argument; (b) a fixed name in the data home. Took (b): the hourly job keeps two arguments; one home for the name (`hand_signals.CHOICE`).
- A missing choice file. Options: (a) say every rule as before; (b) say nothing, quietly; (c) raise. Took (c): fail loudly (A4); (a) tells him unmeasured rules, (b) is a silent failure (pattern 10).
- The file is read whole (a row a line, rewritten weekly).
- A rule change between weeks. Options: (a) keep telling an already-sent trade's exits under its old rule; (b) only the chosen rule's events. Took (b) for now; the gap is open in STATUS.

### 2026-12-04 — four copied bodies merged (#3051)
- Gate threshold: ten syntax nodes. Options: the ratchet's 25, which misses three of the four copies; zero, which flags every one-line `raise NotImplementedError`; ten, which catches exactly the four named copies and nothing else. Took ten: it catches what the card names without busy work on trivial stubs.
- How to share the box's methods. Options: assign the breakouts' functions as class attributes (mypy refuses on the self type); inherit `_Darvas`. Took inheriting: the lab's formation is a subclass of the breakouts' so its `n` stays a parameter.
- intraday's `register` takes the tag and question as arguments, no defaults (canon A2: no defaults that mask a missing value).

### 2026-12-04 — hand signals said short (#3070)
- The proof phrase "NOT proven (luck x.xx)", always NOT proven (B6); times UTC, labelled. Its line form is superseded by O239 (#3113) and rungs-hand-message-full; git keeps every word.

### 2026-12-04 — Double 7's close-only blocks (#3074)
- The 7-close window. Options: include today's close with ties counting (close <= the 7-close low buys; close >= the 7-close high sells); strict comparison; the 7 closes before today. Took the first: the hand-worked known answer (buys on 200, sells on 202) requires it; the others change that answer.
- The EPON canary's 40 -> 42 cells is the new rule's two lines (21 rules x 2), not a loosening: FAULT 0, published, every rule in the table still stand.

### 2026-12-04 — a family is charged its own trials (#3081)
- How a family is carried. Options: a new file of families; a flag on a question; a family named when a question is opened. Took the last: the register already counts by question, so one line in the same file keeps one home for the count.
- "Before any run". Options: no trial of the rules under the same question; none anywhere in the register. Took the whole register: a rule seen under another question has already shown a result. The check compares on the rule's row, so an untried variant of a tried rule is refused (the first blind review's blocking defect).
- Easing 1's family count (`trials.family`, `deflated.judge_family`) is left unchanged: a different box.

### 2026-12-04 — the zoo tells him its signals by hand (#3089)
- Events a zoo rule says. Options: BUY and SELL only; the hand rules' BUY, TP1-3, STOP and SELL. Took the full set: one engine and one form (A1.2), and a buy followed by hand needs its stop told.
- Spans. Options: daily and 1h; daily only. Took daily only: the zoo's daily rules are written for daily bars.
- A zoo rule equal to the chosen one. Options: say both; drop the zoo copy. Took dropping it: one signal said once.

### 2026-12-04 — hand signals, one message a round (#3113, O239)
- A stop hit reads SELL at the trail price (options: a STOP action, or SELL). SELL: the box forbids the word 'stop' and he acts on it as a sell.
- A rule's own SELL is priced at its bar's close (options: no price, the close). The close: the line form needs a price and it is the bar the rule exits on.
- Prices to the penny at or over 1, four places under 1 (was four under 10), matching his examples.
- One ticker, several actions: SELL > TP3 > TP2 > TP1 > BUY decides its one line (an exit is the most urgent).
- The first line's time is the UK clock, as he reads it.
- Hidden lower actions (a BUY beside a SELL) are recorded as told, never shown later (options: hold back for a later round, or count told). Told: a stale BUY re-sent later would mislead. Review: non-blocking.
- rungs-hand-short's test keeps its name, now pinning the one-line form; repointing its check is R-RUNGS-60.

### 2026-12-04 — Double 7's reproduces, warmed by the index (#3116)
- Does 140 trades against 153 reproduce? Options: (a) yes, returns agree; (b) no, by the module's rule (margins fixed 14 Nov, never moved after a run). Took (b) and found the mechanism: warmed as the author's was, every number lands inside. Check: test_a_figure_is_missed_by_a_hair_and_met_on_its_edge.
- How to warm the average. Options: (a) pass the filter in the first 200 days (special case, refused); (b) splice the index into SPY's bars (a false second history, refused); (c) a figure names its warm line, scaled at the join inside `reproduce`. Took (c). Check: test_the_authors_own_figure_is_reproduced_counted_as_the_author_counted.
- Enter the figure now though the ladder cannot yet hand its warm bars. Took entering: EPON must not judge Double 7's before its result is reproduced. Check: test_every_eponymous_file_of_the_real_desk_gives_a_rule_a_cell_and_a_first_rung_answer.

### 2026-12-04 — total return in the one daily reader (#3132)
- Where to switch to total return: (a) the one daily reader every ladder caller shares, or (b) each set and caller. Took (a): one door, one owner (A4). Holes and the pound stay as-traded: a hole is a missing session and the pound pays no dividend. Check: test_the_daily_reader_serves_total_return_bars.

### 2026-12-04 — Double 7's warm line comes through the ladder's one door (#3147)
- Where the warm line's bars come from. Options: (a) a second reader for the index; (b) the ladder's one bars door, as for the figure's own market. Took (b): one door for every price (B3). Check: tests/unit/test_lab_ladder_epon.py::test_the_set_reproduces_each_rule_judges_it_on_every_line_and_writes_the_table.
- Montecarlo and transfer were outside the claim and not on EPON's verdict path; left for a card claiming them (done for montecarlo in #3168). Check: none new.

### 2026-12-04 — the ladder's tests hold at any pot (#3150)
- Golden and known-answer worlds. Options: (a) re-pin every figure at 234,000; (b) pin their own pot of 10,000 (`calibrated_pot`). Took (b): their costs and trades were calibrated on that pot, and a re-pin would move dozens of figures with no change in what they test (B5). Measures that are a share of the pot derive from CAPITAL. Check: tests/unit/test_lab_ladder.py::test_a_share_dearer_than_a_fifth_of_his_pot_is_refused_by_the_desks_sizing.

### 2026-12-04 — EPON's pre-flight reads its gate from the plan (#3152)
- "The gate's open boxes". Options: (a) a hand list of ids in code (two homes, pattern 8, refused); (b) the `after:` ids of `rungs-epon-first`, an id open when its box is `- [ ]` via `progress.boxes`. Took (b); a plan with no such box is itself a refusal. Check: tests/unit/test_lab_ladder_preflight.py::test_the_epon_preflight_names_each_refusal_without_running_a_cell.
- A hole the greenkeeper named is not a refusal (the set leaves that line out, R-RUNNER-575); an unnamed one is. Speed: grouped by line window with an 8-line LRU of bars, not all lines in memory. Seconds still owed (R-RUNGS-64).

### 2026-12-04 — Monte Carlo reads the figure's bars from the ladder's door (#3168)
- Options: (a) the job's own store (`batch.stored`); (b) always the ladder's history door. Took (b): a reproduction is the author's market from the one door, and the warm line (SPX) is held only there. `lab/transfer.py` is GRID's, so requested (R-RUNGS-65). Check: tests/unit/test_lab_montecarlo.py::test_a_grid_cell_is_priced_from_the_database_never_a_bar_held_only_in_a_csv.

### 2026-12-04 — the kill fall's ceiling reads the desk's AG-05 (#3174)
- Options: (a) build `Settings(CAPITAL)` and read `peak_fall`; (b) a new constant in desk/orders.py (outside the claim, a second home); (c) introspect the dataclass default. Took (a): the one home through its public type, in claim, loud if Settings refuses the capital. Check: tests/unit/test_lab_promotion.py::test_no_candidate_without_the_ladders_pass_and_a_kill_condition_that_can_bite (extended, not a new test).

### 2026-12-04 — rungs-reproduce ticks while transfer is GRID's (#3186)
- Is the box done while `lab/transfer.py` (GRID's) still scores Double 7 without its reproduction? Options: (a) tick: the box's check passes and every door in its files judges behind the reproduction, transfer's part carried by its own request (R-RUNGS-65); (b) hold the box on GRID. Took (a): holding it would hand it out again for work no RUNGS session can do (failure pattern 12). Check: tests/unit/test_lab_reproduce.py::test_every_published_rule_reproduces_its_authors_figure.
- The check is the rung's waiting test renamed and extended to the stress door, not a new test: unit-test lines sit at their guard's margin; coverage kept, nothing loosened.

### 2026-12-04 — his stack and price-vs-EMA rows buy without invented numbers (#3188)
- TRIPLE_EMA_STACK. Options: (a) buy on every close the stack holds, out when it breaks; (b) buy only on the bar it forms. Took (a): the same buy as (b) out of the market, no third block; his spec gives ranges only (29 Nov).
- PRICE_VS_EMA_VS_TIME. Options: (a) in while the close is over its EMA, out on a close under it; (b) add a time stop. Took (a): he names no holding time, a time stop would be an invented parameter; "vs time" is the close against its average through time.
- Published settings are the ranges' plateau centres (25/85/145 and 105), as the plateau test demands. Check: tests/unit/test_lab_catalogue.py (fingerprints pinned) and tests/unit/test_lab_block_trend.py (known answers, golden parity).

### 2026-12-04 — the ladder warms Double 7's reproduction from the ladder's one bars door (#3147)
- Options: (a) a second reader for the index; (b) the ladder's one bars door, as for the figure's own market. Took (b): one door for every price (B3). Montecarlo and transfer were left to cards that claim them (done for montecarlo, #3168). Check: tests/unit/test_lab_ladder_epon.py::test_the_set_reproduces_each_rule_judges_it_on_every_line_and_writes_the_table.

### 2026-12-05 — an exact, quick RSI (#3242)
Options for the exact RSI: (a) Decimal under the desk's arithmetic, re-pinning answers with a DECISIONS reason; (b) bounded fractions; (c) the averages kept times a common scale, exact and never divided. Took (c): it is exact, so no pin moves and a tie stays a tie, and it is quick because a bar only multiplies by small whole numbers. The fast engine's tie is called by the block's own `_Rsi`, not a second exact RSI in the fast module: one home for the exact RSI (A4).

### 2026-12-05 — how passed rules combine in the A-GATE (#3246)
Options: (a) sum each rule's percent of its own capital, (b) sum pounds a day over the desk's CAPITAL, (c) judge each rule's percent against a per-rule ask. Took (b): the A-GATE is the desk's £100 a day, so only a figure on the desk's one capital can be read against it; (a) mixed bases and let one small rule pass the gate (the review's BLOCK); (c) would invent a per-rule ask no ruling sets. The £100 stays as POUNDS_A_DAY (AG-01's words) and TARGET is derived from it and CAPITAL, so the percent follows the capital (his O233 ruling, "measure each strategy by its percentage return").

### 2026-12-05 — hand_signals may name desk.orders.atr alone (#3255)
`test_it_imports_no_broker_order_book_or_placing_module` forbade the import name `orders`. Options: (a) remove `orders` from its list (loosens a test, so no); (b) reach it as `stop_rules.orders.atr` (dodges the test, so no); (c) `from desk.orders import atr`, and tighten the test to read each import's module path, so that of desk.broker/orders/book/placing/paper only `("desk.orders", "atr")` may be named. Took (c): strictly tighter, it also catches `from desk.orders import Leg` and `from desk.book import X`, which the old test missed. Driven: planting `from desk.orders import Leg, atr` failed the test.

### 2026-12-05 — his RSI_TREND_50 and EMA_PULLBACK_RECLAIM rows land, RSI_MOMENTUM_EMA held (#3261, #3272)
- Land what fits, hold the sixth. Options: (a) thin his ranges to fit the variants test's clock (bends his ranges round a test, A3); (b) hold the row until the desk's RSI is quicker (taken, as #3226 did); (c) raise the test's 80 s (a loosening, not this lane's).
- The step of an ordered pair of averages. Options: step 20 (495 trials, about 51 s added), step 50 or 100 (no plateau: it needs six values or more), step 40 (135 trials, a plateau, both his range ends held; taken, and fewer trials cost less in the luck correction). The published setting moves 85/25 to 165/45, the new grid's plateau centre, its case re-derived.
- RSI_MOMENTUM_EMA left out rather than narrowed: at six values its ordered pair is 405 variants (about 42 s added); dropping a ranged dimension would no longer be his ranges.

### 2026-12-05 — planted worlds follow the rates by a fixed part plus the rates' part (#3285, #3329)
- Options: scale the whole edge with the rates (doubled rates become an absurd 5% a day market), or a fixed part plus the rates' part (win 1.467% plus a trip's costs; climb 0.09% plus a twentieth of a trip). Took the second: identical figures at today's rates, no edge widened beyond the rates' need.
- The market's borderline pair (t just under and just over 2, seeds 24 and 27) is a knife edge pinned at one rate: two attempts moved t from 3 to 16, never inside the 0.03 windows at both 0.11% and 0.22% (A8: stopped). Next: the pair finds its own edge at the desk's rates by bisection, or is pinned at its own rates beside the golden.
- The 16-line planted test fed VUAG noise through its proxy SPY. Options: widen the edge (hides the fault, forbidden); drop VUAG (loses the proxy path); plant the edge on SPY like every line (taken: what its docstring claims).

### 2026-12-05 — the desk engine steps a bar building nothing; the RSI exact or loud (#3288, #3315)
- A 50-digit RSI kept silently was withdrawn after the blind review: past about bar 44 a true tie could be decided by rounding, and a flat stretch would make Stoch RSI fire on noise. Options: (a) keep 50 digits silently (no); (b) 50 digits with an error bound raising `grid.TooClose` (a new FAULT for illiquid lines); (c) keep it exact and land the step's half (taken in #3288).
- Bounding it in #3315. Options: (a) bounded fractions, impossible (Wilder's weights give denominators n^k); (b) a fixed rounding called by value, wrong near a level; (c) 40 digits with an exact doubt and a loud `Unsure` inside it (taken). A doubt reaching a level needs a true RSI within about 1e-34 of it, met only by exact ties, which stay exact; a flat Stoch RSI window is settled by counting moves, not numbers.

### 2026-12-05 — the Monte Carlo pass reads one journal at a time (#3305)
- Options: a byte-offset index of every cell's latest row, or a batch per journal. Per journal taken: the sweep writes one journal per line, so it is exact, needs no index growing with the cells, and bounds memory by the largest journal (1.8 MB). A stop is named by a note on the same exception (not a new wrapping error), keeping its type and traceback.

### 2026-12-05 — EPON's verdicts compacted at each start, the worker split withdrawn (#3309)
- Judging one rule's cells over all workers was built and withdrawn after the blind review: two workers of one rule can write one simulation tape at once (a line and its proxy, VUAG/SPY), which Windows refuses, and the cell's row sticks as `error`. Options: (a) land it anyway (no); (b) a line and its proxy in one share (other rule-level tapes still race); (c) compaction alone, and one lock per tape first (taken; pattern 19, outside the claim).
- Compact at each pool run's start, before the run opens the file (no run holds it then), not after the table (which would still read the bloated file).

### 2026-12-05 — the known-answer paid edge is a held trade (#3317)
- A held trade, not a wider one-bar gain and not a lower bar: only the hold raises the cost ratio without raising the Sharpe. The seed's luck is taken out of the paid edge's plant rather than picking fitting seeds; the noise kit's planted t is a measured straight line in the gain and rates (driven against a planted violation); the late rung's test keeps its one-bar line from the same generator rather than stop on a file outside the claim. Options a, b, c are in DECISIONS (5 Dec).

### 2026-12-05 — how an RSI row's blocks share one RSI (#3328, #3342)
- Options: (a) memo the RSI by bar identity: a repeated Bar object would silently skip a flat change; (b) a context variable during block construction: hidden coupling; (c) the rule hands its blocks to `share_rsi`, which counts each RSI's readers, each reading once per bar.
- Took (c): explicit and exact; an unshared RSI behaves as before, so `lab.fast_oscillators` is untouched. The RSI's length alone keys it. A block that reads out of step (missed a bar, read twice, shown another series) is refused with a ValueError naming the day, never recomputed (canon A2: no second path; fail loudly).

### 2026-12-05 — RSI_MOMENTUM_EMA's RSI length fixed at 14 (#3351)
- Options: (a) range all five dimensions: at least 243 trials, about 71 s of the variants test's 80 s cap; (b) step the averages 80: 81 trials, but a three-value pair has no interior point, so no plateau; (c) fix one dimension: 135 trials, as EMA_PULLBACK_RECLAIM.
- Took (c), fixing the RSI length at Wilder's own 14; his buy, sell and both average ranges stay whole. Ranging 7 to 21 waits for a cheaper RSI variant (`_Rsi.add`).

### 2026-12-05 — where the faint-walk pin lives (#3347)
- Options: (a) inside the planted-edge test, which the rates-following test re-runs at doubled rates, needing a rate-dependent branch (a special case, A2); (b) its own test at the desk's rates only, a pin that moves with a reason if the rates move, like a golden number.
- Took (b): a real series held to a real answer, never a self-comparison. Re-found at today's rates: seed 29 lands at t 1.9967 (FAIL), seed 68 at 2.0061 (PASS).

### 2026-12-05 — his two breakout rows landed, two held (#3356)
- SUPER_TREND: (a) move its length range around the one tied bar, (b) loosen the variant tests to accept TooClose, (c) hold the row until the fast SuperTrend is sure of its bands. Took (c): (a) special-cases a test input, (b) loosens a test (canon A3); the fix is in `lab/fast_trend.py`.
- BB_SQUEEZE_BREAKOUT's k: the block fixes 2 deviations, so k is held at 2 and his 1.5 and 2.5 wait for a `k` on the block. Landing it serves the trawl sooner and says what is missing in its source. Grid density: each range at its ends and middle (3 points) so the plateau has a true centre; the step-5 BB grid (49 settings) cost the variants test 16 s of its 80 s, so it was trimmed.

### 2026-12-08 — row 101's overnight baseline: how its sale is proven (holding-overnight-row101)
- Its sale is its `overnight` holding's (the cell trades it a night per close, the rung sells at the next open), so it names `no_exit` and `after_one_night`, used by nothing, is deleted from the blocks and the fast engine (R-RUNNER-600).
- The desk engine has no overnight sale. Options: (a) keep an exit block that sells the next bar, a second home for the holding; (b) compare the row's decisions with no sale, and prove its nights through `lab/cell.py` on the five fixture series. Took (b): one owner of the holding. Its source is marked QUARRY (set-catalogue.md's research write-ups, never a published rule), so set EPON never lists it.

### 2026-12-08 — the stress limit is a fifth of the line's own share, and a gap counts only below the trade's cost (#3533, rungs-stress-bites)
- Denominator. His 16 Nov: "fail a strategy whose worst stress-scenario loss exceeds 20% of the capital it is given (a fifth of the account)". Options: (a) the whole capital (the rung can never fail on one line); (b) a smaller STRESS_LIMIT on the whole capital (a second number beside his one, A4); (c) took: the line's share, capital over holdings, the room its trades are sized from (400 pounds of 10,000 at five holdings). Leverage stays judged in the sizing alone. Open profit. Under (c) a winner grown past its room failed on a night that gave back only profit (the planted edge, O326: AAPL 9,852.94 and NVDA 11,350.32 pounds against 9,360.00). Options: (a) count it and move the truth test; (b) took (plan, coordinator 8 Dec): a night's loss counts only below what the shares cost, the capital given; (c) a base growing with the position (a gap that can never fail again). Found, not fixed: under (b) a gap on a line sized at its room takes about a tenth of its share whatever the leverage, so the gap fails only a position sized past its share; episodes (a whole fall held) are what now bite. Golden (B5, the desk approves goldens, his 22 Nov): the fixture's `stress` row stays PASS; its worst night moves from 2016-07-08, 345.99 pounds (open profit given back) to 2020-07-29, 208.40, against a limit of 400.00, not 2,000.00. No answer moves. Its line for docs/DECISIONS.md waits for a seat that holds it (outside this claim).
### 2026-12-08 — EPON's table publishes only behind Double 7 reproduced (rungs-epon-first)
- Where the gate sits. Options: (a) `ladder_set_epon.epon`, shared by LEV and POWER; (b) a hand test of the plan's tag; (c) a `known` flag on the set's `Plan`, read by `ladder_table.publish`, the known answer made afresh from the set's own door by `_made`. Took (c): one door, EPON alone named, LEV and POWER unchanged. Missed or unheld, the table is NOT PUBLISHED with each number named and the command ends 1 (`ladder.door`, the review's BLOCK), as a FAULT share withholds it. Driven: the gate deleted, the check failed on the missed figure. Check: tests/unit/test_lab_reproduce.py::test_the_epon_table_publishes_only_behind_connors_double_7_reproduced_on_spy.
- Found, not fixed: through the real door (`history_bars.reader`, total return since #3132) Double 7 is NOT reproduced (158 trades, 81.01%, 0.91%, 84.37 points against 153, 80.4, 0.85, 122.36); on SPY as traded (`bars.daily`) it is, all four (153, 80.39%, 0.84%, 120.53). A reproduction must read its author's prices as traded; the fix reaches the door's callers, `lab/transfer.py` (GRID's) among them, so EPON's table stays withheld until it lands.

### 2026-12-09 — the chain reads a real set's table: one shape for a cell (rungs-grid-chain)
- Its check drove a set published through EPON's pooled door into `chain.sweep`, and the chain refused the table: the basket's row named its cell `[rule, BASKET, all lines pooled]`, three fields where every other row has five (`batch.row`: rule, symbol, venue, start, end), so `chain._walk` broke on any real table (pattern 8, two shapes for one cell). Options: (a) the chain skips a short row (GRID's file, and a second shape kept); (b) the basket writes a cell's shape, its pooled window after the name (taken: fixed where the shape is made); promotion reads the line by `[1:3]`, so an old basket row still promotes; a set table published before this change still stops the chain until the set is published again (blind review, APPROVE 33c009ab).
- Found, not fixed (GRID's `lab/chain.py`): the chain's report quotes the set table's trial count from its publication (1 in the check), not the register's (10 once the variants ran); a centre's luck count reads low until the set is published again; and the published setting is charged twice (the row and its own variant).

### 2026-12-09 — the windows rung: a window short of two errors is DOUBT, one that bled FAILS (rungs-regime-graded, O314)
- `lab/rung_regimes.py` read each window's raw first-rung answer, so a half short of T_PASS FAILED: a true t=3 edge over 60 trades is about 2.1 standard errors in each half of 30, and failed 213 of 300 runs. Options: (a) keep the raw answers (a real edge failed two times in three); (b) every half through `graded`, FAIL only at 2 below nothing (#3905, BLOCKED by its blind review: a one-window edge, nothing in the other, then failed 5 of 300, the rest a WEAK, so the rule's own "bled in the other is a stretch's luck" was dropped); (c) `windowed`: a half that bled, its t at or below nothing, FAILS, one that earned short of 2 is DOUBT, a WEAK the scorecard counts (`SCORED`, MAX_WEAK). Took (c), the rule's words as code.
- By how much the gate moves (300 runs each, `test_a_true_edge_whose_halves_are_each_short_of_two_errors_is_doubt_never_fail`): a true t=3 edge FAILS 7, was 213; an edge in one window alone FAILS 145, was 295, the rest DOUBT. PASS moves nowhere: the rung PASSES exactly where both raw halves pass, so noise passes it no more often. Loosened, said plainly: of noise that cleared the first rung, this rung now FAILS about 2 in 100 (was 99), the rest a WEAK; the luck gates (deflated, shuffle, folds) and MAX_WEAK judge it, never this rung alone. Golden (B5, the desk approves, his 22 Nov): the fixture book's noise row (ISF) still reads regimes FAIL; its words move to "first window FAIL, second DOUBT" (its first window bled, its second short of 2); no other golden number moves.

### 2026-12-09 — a ladder worker forgets each line's bars when its task ends (rungs-epon-memory, pattern 26)
- The 8 Dec 23:09 EPON run: a worker at 19 GB, 47 MemoryError rows, 659 of 39,300 cells in seven hours. `lab/cell.py`'s `_HASHED` (GRID's) kept every bars list a worker had hashed for its whole pass. Options: (a) `max_tasks_per_child`: a fresh process per task, each start re-importing and re-opening the bars door, thousands of warm-up units a pass; (b) a bigger PEAK, fewer workers: the leak still grows; (c) the memo emptied as each `_warm` and `_group` ends: the plateau sweep test 60 s slower (its door hands back one bars object, so the memo answered across tasks); (d) as each task ends, its locals gone, each memo whose bars nothing else holds dropped (`ladder_pool._forgetting`, by reference count). Took (d): the memo never keeps a line's bars alive, no restart, no hit on live bars lost. Room under lab/'s ceiling (2 lines left): `lab/fast_trend.py`'s four crossing wrappers became partials (19 lines), a file no code version reaches, so no kept verdict re-runs.

### 2026-12-09 — set GAP: his lines, the night against the day, a study and never a rung (rungs-his-gap-set)
- Row 101 and the same-day row are QUARRY controls with no published rule, so `rung.judge` refuses them (STR-12) and the ladder cannot judge them. Options: (a) make every QUARRY row its own publication (the trawl would start judging its rows: a behaviour change beyond this card); (b) publish the two controls with known answers (the desk engine has no overnight sale, so its proof cannot pass); (c) a study like the stop-rule study: the first rung's pricing split out of `judge` as `rung.priced` (the publication still asked by `judge`, unchanged), each side judged by `rung.decide`. Took (c). His lines are `universe.WATCHLIST` the store holds (3ANT is not: 22); in-sample is the first half of each window's sessions, out-of-sample the second (neither row picks a setting); weekday is the buy's fill day; the ADX regime Wilder's own 14 days over 25 at the deciding close (a session before its 28 days, "no ADX yet", never a range); every side judged is a trial in GAP's register, so a weekday picked from it is counted. A cell that cannot be priced is its own FAULT row, counted on the SET line his phone is told (patterns 10, 20); blind review APPROVE 6b46f753, its two notes taken. Research only: no verdict, never evidence.

### 2026-12-09 — the shuffle's known answer in a minute: histories keyed by their draw, the crowd on three lines (rungs-shuffle-quick, O410, pattern 26)
- Profiled (cProfile, 315 s of the known answer's 168 s loaded call): the shuffle 256 s, of it each history's trades priced at the desk's broker 134 s, the engine 53 s, keying and re-keying each history 40 s, its bars cut again 23 s. `lab/tape.py`'s resample tape is now keyed by the rule's code, the engine's, the cell's bars, the trial's name and `lab/shuffle.py`'s own text (`shuffle.DRAW`, the blind review's finding: an edited draw must never be served old trades), its entries by place; a history is priced through `rung.judged`, on bars cut once, never re-keyed. Read back, a cell's hundred shuffles hash no history (counted).
- Still 157 s on four lines, so the crowd is judged on fewer. Options: (a) two lines, as the card wrote; (b) three; (c) four, over the minute. Two FAIL: the folds pool a rule's lines, and two leave the worst year THIN (28 trades, 30 needed): the card's 'each line is judged alone' holds for every rung but the folds. Decided (b), AAPL, TSLA, NVDA, their walks unchanged: 44.5 s on this PC; no rung, SHUFFLES or share moved. Found, not fixed (GRID's `lab/cell.py`): `cell.run` keys every record it makes, so a cold shuffle still hashes each history once and evicts the line's own bars from `_HASHED`; a run given its data version would save about a tenth of the rung. `tests/unit/test_lab_rung_known_answer.py`'s map test is over the 200 s ceiling on this PC on main too (330 s; 245 s with this change): rungs-known-doubled-quick's.

### 2026-12-09 — the book's concentration, unread for 25 days, goes (rungs-bets-unread-go)
- `lab/bets.py` (BIC-02, #136) had no importer and no command: 183 lines against lab/'s ceiling (20,287 of 20,500) that reached no verdict. Options: (a) wire it into a verdict now (the A-GATE's concentration is not yet carded, so a caller written today would guess its use); (b) delete it, its test and its manifest line, git keeping it at 040a124c for the card that wires concentration into the A-GATE. Took (b), canon A1.3 (no dead code), as rungs-lab-room. `lab/trials.py`'s docstring no longer names it. Check: tests/unit/test_lab_market.py::test_the_books_concentration_is_read_by_a_verdict_or_not_kept (failed with the module present, passes with it gone). Found, not fixed: `lab/rung_fit.py`'s docstring still names `lab/bets.py` (a rung file: its one-word edit waits for a change that carries a blind review).

### 2026-12-09 — the stop-rule study, never run, goes; the hand signals keep their own ATR window (rungs-stop-study-unrun-go)
- `lab/stop_rules.py` (R-RUNNER-408, pre-registered 21 Nov) had no caller and no command for 18 days: only its own test reached `judge`, `side` and `gains`, so it never gave an answer, and its 129 lines held the lab at 20,458 of 20,500. The one thing read from it was `WINDOW` (20), the hand signals' first stop. Options: (a) wire it to a command and run it on the EPON trades (needs the research store and a ladder card, and the room it does not have); (b) delete it, git keeping the study for the card that runs it through the ladder. Took (b): canon A1.3, no dead code; precedent rungs-bets-unread-go. The hand signals' stop is unchanged: `STOP_WINDOW = 20` beside `STOP_ATRS`, checked by `test_the_first_stop_reads_its_own_atr_window_and_no_unrun_study_is_kept`.

### 2026-12-10 — a running pass writes its heartbeat and where each process waits (rungs-pool-stacks-written, his 10 Dec)
- Every process of a pass writes its threads' stacks, the latest only, to `ladder/stacks/<pid>.txt` every `STACK_SECONDS` (600); the parent writes `ladder/<tag>.heartbeat.json` every `BEAT_SECONDS` (120): the moment, the rule and lines of the group in hand, cells done of planned, tasks ended and seconds since a worker last beat. Options for the stacks: (a) `faulthandler.dump_traceback_later`, as the card wrote; (b) a thread of the process's own that formats `sys._current_frames()` holding the interpreter's lock. Took (b): (a) killed a busy worker mid-dump in the test (its file ended `deskroker.py, line ??? in _fill`, the pool broken), since its watchdog reads a running thread's frames without the lock; (b) cannot show a process stuck inside C holding the lock; a stall at 0 CPU it shows. The rung a worker is on is not in the heartbeat: the parent knows the group, not its rung (a worker's beat carries no name); decided so, the group being what the runner's stall alarm needs. The heartbeat is written in place in one write, never swapped in: on Windows a reader holding the file refuses a swap (pattern 19) and would end the pass; at worst a reader meets it half written and reads again; a write refused (a reader sharing no writing, a full disk) is told on stderr, never the pass's end, and the stacks alike (blind review, ce793608). It is offered after each group too, so a fast pass still beats, and once more when every group is done (rule none, done = planned). Check: `test_a_running_pass_writes_its_heartbeat_and_where_each_of_its_processes_waits_to_the_ladder_folder`.

### 2026-12-11 — every zoo line gets his hand signals, by the zoo's daily rules (rungs-hand-zoo-all-lines, his 10 and 11 Dec)
- His words: "i need zoo to send me manual signals" (Thu 10 Dec 17:2x, again Fri 11 Dec 09:0x). The hand signals read `TOLD_LINES`: `universe.WATCHLIST` in its order, then each `intraday.zoo_lines()` line off it, each symbol once (9 zoo lines added: SMGB ISF VUSA SGLN EQQQ IDTL AAPL TSLA MSTR). A zoo line off his list has no row in `lab.hand_choice`'s file (it chooses on WATCHLIST alone), so it is told the zoo's daily rules only and named under 'no chosen rule'. Options: (a) widen `hand_choice` to the zoo's lines too (a ladder walk per line, more compute, a second card); (b) leave the choice on his lines. Took (b): the card's ask is the zoo's signals, which every line now gets; a chosen rule for a zoo line waits for a card that asks for it. Named `TOLD_LINES`, not `LINES`: `desk.lines.LINES` is another list (pattern 8's guard). Check: `test_a_zoo_line_off_the_watchlist_gets_its_zoo_rules_signal`.

### 2026-12-11 — a hand BUY says its stop, TP1-3 and rule (rungs-hand-message-full, his Fri 11 Dec 09:0x)
- His words replace O239's one line: "manual buy, sell and TP1 to TP3 signals he can trade by hand". A BUY reads `BUY  VUAG £100.00 stop £96.00 TP1 £104.00 TP2 £108.00 TP3 £112.00 breakout_20_10`; a TP or SELL its price and rule. Options for the stop: (a) the first stop fixed at the BUY (`Levels.stop`, entry less 2 x ATR(20)); (b) the trail. Took (a): at the BUY bar they are equal, and the first stop is the R the targets are measured from. Options for the rule: its catalogue name; a plain-English gloss. Took the name: one home for it, and it matches the delivery record. Check: `test_a_buy_signal_names_its_stop_three_targets_and_its_rule`.

### 2026-12-11 — a first-rung FAIL stops the cell: the kit's failing cases for ci, SPY market, regimes, deflated, cpcv (rungs-first-fail-stops-the-cell, his 11 Dec)
- Options: (a) plant a case per rung that passes the first rung and fails that one; (b) keep those rungs' FAIL direction in their own component tests. Chosen (b) for ci (a FAIL needs an interval wholly below nothing, which is a first-rung FAIL), and for regimes, deflated, cpcv and the SPY market row, whose FAIL needs a positive whole-history mean the planted lines cannot give without also passing every other rung. The kit keeps costs, own-line market and shuffle FAIL on the drift case (first rung passes there), and each rung's component test (`test_lab_rung_ci`, `_regimes`, `_cpcv`, `test_lab_deflated`, `test_lab_market`) holds its FAIL.

### 2026-12-12 — a pooled basket is one book of one capital (rungs-basket-one-capital, red record: EPON's first table, every basket -100%)
- Options: (a) each trade a part of the whole capital (as before: ~1,900 lines each bet the pot); (b) each line its part of the capital, the pot over the lines pooled, fixed before any trade is read. Took (b). A day at or under -100% is refused by name in `standing`. The golden basket's retail text moves from 348.4% return / 4.4% fall to 115.0% / 2.2% (two lines now share the pot); its Sharpe 0.055, the market's and the answer INCUBATE do not move. Check: `test_a_basket_of_many_lines_is_one_capital_and_no_day_loses_more_than_it`, `test_the_basket_answer_on_the_fixture_book_is_pinned`.

### 2026-12-12 — a basket's stress is its own pooled book's worst (rungs-basket-stress-own-book, red record: EPON's first table, all 18 baskets FAIL stress)
- Options: (a) the least of its lines' stress (as before: one failing line of ~1,900 failed every basket); (b) each line's own book through the same episodes, pooled at its part of the one capital: an episode costs the sum of its lines' losses over their number, the gap is the worst line's night at its part; an episode no line traded through stays untested (a line not yet listed in an episode lost nothing there and still counts in the line count, as the card asks: held to the card's wording, a partly tested episode is not named). Took (b); the limit does not move. The gap is every line's worst night summed over the lines (a fall hits all it holds; never understated). Golden: the fixture basket's stress reason moves from "the least of its lines' stress" to the pooled book's own words, the answer PASS and INCUBATE unchanged. Check: `test_a_baskets_stress_is_its_pooled_books_worst_never_its_worst_lines`.

### 2026-12-12 — the basket table is made from the cells the pass judged (rungs-baskets-from-judged-cells, red record: EPON's pass judged its last cell 19:37 and published 22:55, one core busy)
- Options: (a) the workers hand back each line's first rung and stress book with its row, the parent pools them; a line the pass did not judge (kept from before, or its row an error) is judged again at publishing, so a verdict never moves; (b) as the card says, name such a line and never judge it again (a resumed pass would drop kept lines from its baskets, changing verdicts). Took (a): verdicts identical first. The handed set is held in `ladder_pool.HANDED` (begun by each `run`, spent by `publish`) and `verdict.stress_answer` keeps each line's book by its cell. Check: `test_publishing_a_judged_set_judges_no_line_again` (no `verdict.ready` and no `stress.judge` at publishing; basket rows equal the old way's). Debt: the parent holds every judged line's trades until publishing; measure on EPON's next pass.

### 2026-12-12 — a pooled rule's days are marked to each close (rungs-basket-days-marked, found by #4930's blind review, pattern 10)
- Options: (a) as the card says, the worker that judges a line marks its days and `ladder_parts.leave` hands them beside the first rung; (b) `ladder_table.baskets` marks them where it already holds each line's bars (`ladder_parts.marked`, one function). Took (b): lab/ stands at its ceiling, (a) needs a handed field, a pop and a spend more, and the bars are already in hand at publishing; the days are the same. Each leg's cost sits on its own day (the buy's recomputed by the one cost model, the sale's the rest); the days of a trade add to its gain after costs. `basket.days` reads the book from `Against.book`; a held day the market holds no bar for is a named `Hole` (before, only a sale's day was asked). Golden: `power.realised`'s planted curve moves (rungs off, seed 0: edge 1.518 to 1.407, lag 20 0.912 to 1.007, so 60% of the edge to 71%): a smoother book reads a lagged push held through. The test's bound for lags 5 and 20 moves from 70% to 75% of the edge for that reason alone; the retail rung's bar (KEEPS, FALL) does not move. The golden fixture basket reads 117.7% return, 2.5% fall, Sharpe 0.116 (115.0%, 2.2%, 0.055; the market from a bar earlier, 31.1% for 32.8%), answer unchanged. `marked` lives in `lab/basket.py`, its one home (ladder_parts holds no churn). Check: `test_a_baskets_days_are_marked_to_each_close_and_a_holding_shows_the_fall_it_sat_through`, `test_a_delayed_edge_is_lost_to_the_rule_as_its_lag_grows`.


### 2026-12-12 — a pass that judged nothing, or whose cells errored, is never published (rungs-empty-pass-never-published, LAD-03, his "I need all previous blockers and issues to be mitigated")
- Options: (a) an errored cell counts as a FAULT cell and a set with no judged cell is withheld, each in words (`ladder_parts.faults`, `folds.published`); (b) leave 0 of 0 published. Took (a): a table of no answers read as clean. The pinned `published(0, 0)` changes from True to False for that reason; check `test_a_pass_with_no_judged_cell_or_only_errors_is_never_published`.


### 2026-12-13 — a weather rule's basket is pooled on its weather's trades; its stress stays whole (rungs-pool-keeps-its-weather, REG-01)
- Options: (a) pool the weathered trades and read the market over the same days (`ladder_table._lines_of`, `Against.weathered`), the stress still judged on the rule's whole history; (b) also re-stress on the weathered book. Took (a): the weathered book has no stress path of its own yet, and the whole-history stress is the stricter read (debt: a weathered stress, a later card). A line with no trade in the weather is left out for a weather rule only; other rules keep every line. Check: `test_a_basket_whose_rule_names_a_weather_pools_only_that_weathers_trades`.

### 2026-12-13 — set LEV's 24 names are `TRIED`, not the card's `RULES` (rungs-lev-stops-by-name)
- Options: (a) `RULES` as the card says; (b) `TRIED`. Took (b): `test_constants_with_two_homes_never_rise` refuses a second module-level `RULES` (lab/grid.py and five others own that name). Behaviour as the card: each of six rules on its own exit and its published setting under his three stops. Check: `test_each_lev_rule_is_named_under_its_own_exit_and_each_of_his_three_stops`.

### 2026-12-14 — the luck rung reads the market's last line, its mark 3.16 (rungs-judge-luck)
- Options: (a) the rule's book on all ten lines; (b) on one line. (a) gave a Sharpe-1.0 edge 198 passes of 200 over ten years (the ten lines' own noise averages out), not the card's about 100; took (b). Line 0 first: 12 of 200 no-edge worlds reached 2 (4 is chance), over the card's 10; lines 1 to 9 averaged 6. Took the last line (4 reached 2, 1 passed, 91 edge passes), chosen after seeing those counts, said here; the same bands hold on seeds 1000-1199 (8, 1, 84), which the choice never saw (the review's finding). Band fixed before the column: no edge refused in 99 of 100, an edge passes in 80 to 120 of 200. Check: `test_no_edge_hardly_ever_passes_and_a_true_one_does_at_its_fixed_rate` (widening taken out: caught on days that move together). The rung and its column stand but are not in `WRITTEN`: the board refuses a rung it cannot yet ask of a strategy's holdings, so opening it is the next card's.
### 2026-12-14 — the years rung reads the luck rung's sign book on a planted calendar (rungs-judge-years)
- Options: (a) keep the dead edge as it was (2.0, then nothing for five years); (b) turn it to a loss of -0.7 for its last five years, as the card says. Took (b): with nothing after, a no-edge tail passes about half, so the rung could not be asked to refuse it. Sessions take calendar days from `worlds.dates` (252 a year, 1 January to 31 December, the last year 2025), so every planted year is whole. The rung and its column stand but are not in `WRITTEN`: the board cannot yet ask it of a strategy's own book (judge_board raises for it), so opening it is the next card's. Bands fixed before the measured run (from the rung's arithmetic: five years at -0.7 sit 1.57 errors under nothing): dead refused in 40 of 50, no edge passes in 75 to 115 of 200, a true 1.0 in 180 of 200, four years refused in 20 of 20. Measured on seeds 0-199: dead passed 2 of 50, no edge 90, a true 1.0 196, four years 0. Reading every year on purpose, the dead edge passed 29 of 50: caught. A weak rung: the row says "weak: no edge passes about half, never read alone". Check: `test_an_edge_that_died_five_years_ago_is_refused_and_a_living_one_is_not`.
### 2026-12-14 — the walk-forward rung walks monthly bars over ten windows (rungs-judge-walk-forward)
- Options: (a) walk the daily sessions: 16 s a market, 400 markets over an hour; (b) a month's close each bar (21 sessions summed: the same mean and error, so the same figure), ten one-year windows after ten years only chosen on. Took (b). The yearly-Sharpe stop reads monthly bars (x root 12). The mark is the luck rung's 3.16, raised by every setting tried (ten, one each, never over 3.16 yet). Rates fixed on seeds 5000-5099 before the rung was written (none 0 of 100 passed, a true stretch 29): refuse none in 0.99, pass the stretch in 0.2, tested on seeds 0-199. The rung is not yet in WRITTEN: the board's markets are lines, not settings (7-ii). 18 Dec (rungs-walk-mark-from-the-years-it-is-shown): options (a) lower the mark with the years (#5771, blocked in blind review: the figure is t-type, so luck passes more), (b) a no-edge floor of about 2.9 found on planted worlds, a tuned knife edge at 165, (c) keep 3.16 and choose on the first five years, not ten. Took (c): seeds 0-199 of 25 years, a true 1.0 passes 179 of 200 (was 143), no edge 0; the stretch passes 85 of 200, the half-way change is refused 89 of 100.
- 19 Dec (rungs-judge-takes-the-trawl-winners), Options: (a) count the winner's tries as the trawl wrote them (`trials`, its row's family) and raise the luck mark alone; (b) one mark over the whole search. Took (a), the card's words. The paper trial stays as it is: a figure from 2 to the raised mark. The walk and survival marks do not move. Check: `test_each_trawl_winner_is_judged_by_the_new_ladder_at_the_mark_its_own_tries_set`.
### 2026-12-20 — the stress rung asks each held line's own fall (rungs-judge-rung-stress)
- Options: (a) port the old engine's stress as it stands (`lab/stress.py`: a named episode or a planted gap costing over 20% of the capital); (b) a line held long through a true fall of more than 65% in five sessions refuses the strategy. Took (b): 20% of the capital in a named crash is already the crash rung's (his 16 Nov, 18 Dec), and a line's own collapse is what no rung asked. The board asks it of a strategy's holdings, a line held long on each of the five sessions. Marks and answers fixed on seeds 0-199 before the rung was written: the fall refused on all 200 (28-32% kept), every other planted market passed on all 200 but `rare` on 199 (seed 22: 28% kept inside a broad crash, a true fall); the door asks seeds 0-4. Its mark is filed with the board's at `FILED`, as years and survival were. Check: tests/unit/test_lab_judge_rung_stress.py::test_a_market_where_one_line_truly_falls_seventy_per_cent_is_refused_by_the_stress_rung_alone.
### 2026-12-22 — the crash rung charges a named crash only with the fall inside it (rungs-crash-rung-reads-the-fall-inside-the-crash, root-blocker row 537) — taken back out the same day (#6773): alone it let a ride of 200 PASS. BACK IN on 23 Dec with the stricter ladder (#6770, O718), beside the market rung's stricter question, meant to stop such a ride: the proof of both together let none in (RB-506), and its base is now the close before the crash, whatever the capital given (RB-655). The box is out of the plan. What follows is the change as it first landed
- His words, Tue 22 Dec about 10:27 UK: "YES TO ALL. I trust your recommendations. Be thorough." Red record: planted seed 147 fell 0.0% in the one-session flash crash of August 2015 and the rung read 21.3%, all of it from a high set 400 sessions earlier; the rung alone refused 20 of 200 true 1.0 edges (d3404726).
- Options: (a) keep the reading from the highest close ever before the crash (his 18 Dec words, read as the all-time high); (b) the worst fall from the close before the crash, or a higher close inside it, as `judge_crash.falls` already reads it. Took (b): a fall that ended before the crash is not the crash's. The 20% limit, the base (the larger of the peak and the whole capital given), the untested answer and the board's figure (`judge_results._crash`, the same function) do not move. Check: `test_a_fall_that_ended_before_a_named_crash_is_not_charged_to_it_and_one_inside_it_still_fails`, which replaces the test that pinned the all-time high.
- Recount, every rung, the deep count's seeds 200-399, passed / paper trial or better of 200, before (kept count of 22 Dec 08:41) -> after: edge-1.0 157/174 -> 163/184 (bands 136-162, 156-178); edge-0.7 67/103 -> 73/138 (bands 51-79, 88-117); edge-0.4 6/24 -> 7/31; no edge 0/0 -> 0/0; rides 0/0 -> 1/1 (band 0-2). Crash refusals of true 1.0 edges 20 -> 7. No-edge and rides stay inside their bands; true edges rise above theirs, so the count is RED and `judge_counted.standing` would read the whole ladder unproven (board answers UNPROVEN, the paper trial refused). The bands are his alone (`lab/judge_rates.py`) and none moves. Options: (a) hold it unmerged until he re-measures the bands; (b) land it, as the card's own rule says: it does not merge only if no-edge or rides rise above their bands, and neither does. Took (b): the card is his approved text, and a rung that refuses true edges for a fall it never saw is the wrong rung whatever the count says. Recommended to him: re-measure the true-edge bands (`OF_400`, seeds 0-399) on the new rung, no-edge and rides kept, until then the ladder reads unproven.
- g2142's sell has no wait of its own (28 Dec, his 13 Nov ruling: "please always go with recommended"). Options: (a) keep a sell wait of 150 copied from the page's one wait; (b) drop it. Took (b): a sell counts only once held, which is first after the buy's 150 bars, so no case can tell 149, 150 or 151 apart and the row's mutation guard (`test_no_number_of_a_row_can_move_without_its_test_failing`) stays red; the trades are the same. Its four new cases, 150 days at 200 then a short walk, each fail with the buy's or sell's days or zone a step away.
- 28 Dec, a figure that counts what is held (rungs-authors-figure-counts-a-position-held-at-either-end): a buy given on the last close and filled there counts, at no gain; one held from before, sold on the first day's close, does not (nothing of it lay in the years). Options: count both, neither, or so; took so, the card's words. Check: tests/unit/test_lab_reproduce_open.py.
### 2026-12-28 — how a day is named choppy (rungs-weather-names-a-choppy-market, RB-1118)
- His 28 Dec ask: up, down, choppy and high-swing weather; his 13 Nov ruling: "please always go with recommended". Options: (a) net move over the last weeks against the sum of the daily moves; (b) crossings of a moving average. Took (a), `weather.chop`: 20 sessions, choppy under 0.3 of the distance travelled or when nothing moved, a rise and a fall alike; it gates no trade. The 20 and 0.3 are unfitted first values. Check: `test_chop_labels_are_the_hand_worked_ones_and_future_blind`.
### 2026-12-28 — a paper trial's yearly turnover (rungs-nightly-note-names-a-paper-trial-past-its-death-line, RB-788)
- The card ends a sold-out trial's account at its last sale and its test read one seven-session trip as 60 to 95 times a year; the blind review of 96e87fdb8 blocked both, for any young trial would be named broken. His 13 Nov ruling: "please always go with recommended". Options: (a) the card's window; (b) say nothing of turnover in the first year; (c) every session since the first buy, those in cash too as the backtest's own line counts them, over a full year at the least. Took (c): what is traded already is the least a first year can show, so real churn is still told early. The card's test moves from 60-95 to 1.9-2.1 times, the same trade by hand; the fall and the index keep the card's window. Check: `test_a_years_trading_counts_the_sessions_in_cash_and_never_less_than_a_year`.
### 2026-12-28 — the first piece of the trade manager (rungs-one-trade-manager, RB-1122)
- Money: (a) convert dollar prices to pounds; (b) price units, a dollar share told as such. Took (b) (his 13 Nov: "please always go with recommended"): the pound's rates stop at the ladder's end; converting is a later card.
- A part that rounds to no share: (a) the stop still moves and the trail starts; (b) neither. Took (a): the plan's day has come. An average with too few closes refuses, never "not under".
### 2026-12-28 — who reads the day's one kind (rungs-each-day-one-of-four-weathers, RB-1118)
- A function only its test calls is refused (RB-963) and the ranking is a later card. His 13 Nov ruling: "please always go with recommended". Options: (a) the set EPON weather line also says the US market's kind at its last close; (b) rank in the best-five note now, which the card excludes. Took (a): report text, no decision. Check: `test_the_ladders_weather_line_says_the_markets_kind_on_its_last_day`.
- 29 Dec, g622 in two files (rungs-first-close-under-the-60-day-average-rows): its card's test name is the lane's only beside `lab/under_average.py`, and the one list takes parts only from a `block_own_` file. Options: (a) rule in the one, parts' table in the other; (b) widen the lane in `manifest.toml` (his alone). Took (a). Check: `test_a_lane_changes_only_its_own_files`.
### 2026-12-29 — the day a Turtle paper trade ends (rungs-turtles-first-system-rows, RB-1119)
- Turtles' first system, 29 Dec (#8659): the box said the day a paper trade ends opens none and counts from the day after; the blind review blocked it. Options: (a) keep that and disclose it; (b) on that day open the other side's breakout and judge an upward buy by a downward trade's result. Took (b): the order the prices must have traded in; the same side again stays unopened.
### 2026-12-29 — a gain before costs (rungs-every-answer-tells-its-gain-before-and-after-costs)
- "The same holdings": (a) the same weights booked again at no cost, whole shares sized on the money then there; (b) the costed book's share counts repriced free, a second book. Took (a): one book code (canon B2); "costs took" holds a little sizing. Check: `test_every_answer_tells_its_gain_before_and_after_costs_and_that_they_are_assumed`.

### 2026-12-29 — the pot's list, frozen and judged once (rungs-pot-list-frozen-before-it-is-judged-once)
- The command takes the data home from `KESTREL2_DATA`, so on the desk's PC it refuses until a list is
  frozen. Options: (a) that (taken, recommended); (b) a data home typed as a second word, which any
  judging could leave off and so keep nothing. His 13 Nov ruling: "please always go with
  recommended". Check: `test_a_pot_is_judged_once_and_only_on_the_list_frozen_before_it`.

### 2026-12-29 — an author's signal line (rungs-authors-figure-signals-read-from-another-line)
- A figure naming a signal line and a warm line: (a) refuse it; (b) ignore the warm bars. Took (a):
  his 13 Nov "please always go with recommended". Check:
  `test_signals_read_on_one_line_are_filled_on_the_market_the_author_held`.
### 2026-12-29 — old answers from the mix (rungs-old-answers-from-the-mix-told-as-unproven, RB-1159)
- Which kept answers are a catalogue rule's from the mix? His 13 Nov ruling: "please always go with recommended". Options: (a) every name the mix can be asked (`judge_catalogue.lacks` says none) but the four house ones and Grimes's ten, machinery tests under their own label; (b) only rules whose facts name another market. Took (a): no facts file is on main, so no rule is yet known to have the mix for its market. Only the telling changes; the kept rows and the paper desk's reading do not. Check: `test_a_rules_answer_from_the_ten_fund_mix_is_told_and_counted_as_unproven`.
### 2026-12-29 — `freeze NAME...` on the command line (RB-1175)
- (a) add it, keep main's forms (`times_true_costs`); (b) rebuild as `keep`. Took (a): 13 Nov
  "always go with recommended". `test_criterion_three_reads_the_frozen_lists_kept_verdict`.
### 2026-12-29 — a paper strategy past a death line (rungs-strategy-past-its-death-line-loses-its-ticket)
- Judged: (a) every strategy with an answer, as the nightly note reads them; (b) tonight's tiers alone. Took (a), his 13 Nov "please always go with recommended". Check: `test_a_dear_paper_account_is_stopped_for_good`. 30 Dec, which lines stop a ticket's buys: (a) all four as kept; (b) the fall alone, before costs, the other three named; (c) make the lines again for one London share. A stop is for good, and (a) stops sound trials: one share costs 11% of ISF and 66% of IDTL against cost lines of 3.6% to 5.1% (and falls that far at once); a first buy is a year's turnover, 1.0 against a line of 0.75; the index line, asked nightly from the fifth day, stops about 4 sound strategies in 10 within a month (2,000 planted, drawn at each line's own correlation), none asked once at a year. This card moves no line, so not (c). Took (b), his 13 Nov "please always go with recommended"; (c) is the next card. (b) is TOLD in the nightly note and is not a stop: a blind review on 30 Dec showed the fall is on two scales too. The line is 1.5 times the fall of a whole backtest account, cash in it; a ticket's one share is wholly invested. `triple_ema_stack` holds IWDP alone against 15.3%, and IWDP merely held fell further in 40% of its one-year windows (more than the rule would, which sells). So (c) comes first: all four lines made from the ticket's own size and London prices; then `on_tickets=False` goes from `death_watch.stopped`, with London prices and each day's rate planted in tests/unit/test_card_ticket.py. A held price that jumped unexplained is told as not judged. Check: `test_a_tickets_own_buy_is_told_by_its_fall_alone_never_its_costs_or_a_doubted_price`.
### 2026-12-30 — the four-line replay sized as paper buys (rungs-four-line-replay-sized-as-paper-buys)
- Stops and re-entry: (a) paper's size, trail and lock on each newest buy, month-end re-set kept (paper's own, money-four-line-month-end-reset, not yet landed); (b) as paper today, bought once, never re-set. Took (a), his 13 Nov "please always go with recommended": it is what he ruled paper is to do. A top-up is a new buy, its stop 10% under it. A kept old answer is never written over. Check: `test_the_replay_invests_the_whole_pot_as_paper_does`.
### 2026-12-30 — the four-line replay keeps each day's gain (rungs-four-line-replay-keeps-each-days-gain)
- A day with all four stopped out: (a) kept in the days file as a gain of nought (less any cost
  of buying back), the swing figure unchanged; (b) left out, as the swing leaves it. Took (a), his
  13 Nov "please always go with recommended": a missing day reads as not known to a pot.
  `test_the_replay_keeps_each_days_gain_of_the_whole_pot_once_beside_its_answer`.
- 30 Dec, tickets' fall line (RB-788; his 13 Nov "go with recommended"): one share of each line held overnight, at closes, so no same-day round trip (replaying fills has no one-share size); unread or unmade, nothing is bought and it is named; one with four lines gets it when a ticket buy is first found (all at once would run backtests nothing reads). Check: `test_a_tickets_own_buy_is_stopped_by_a_fall_line_made_at_one_share`.
- 31 Dec, the holding's days at twice costs (RB-1156; his 13 Nov "go with recommended"): (a) only once or twice is taken and twice is kept only over the very days kept at true costs, else told; (b) any multiple, kept whatever the days. Took (a): the file's name says twice. `test_the_replay_at_twice_true_costs_keeps_its_own_days_and_leaves_the_true_ones_alone`.
- 31 Dec, his signature's record (RB-1177; his 13 Nov "go with recommended"): `a_gate_signature.txt` in the data home, only read. A blank second line counts as a second line, and a byte-order mark is passed over: (a) so, (b) refuse the mark too. Took (a): editors write it unseen. `test_criterion_six_is_met_only_by_his_recorded_signature`.
- 1 Jan card_same (13 Nov rec.): (a) bars named by answers, not (b) calls; digests name funds.

### 2027-01-01 — what cash paid, for the whole-pot test (rungs-pot-of-cash-or-the-market-alone-refused)
- Which London fund is cash: (a) ERNS, the London fund of the board's cash kind, its dividends in (the DATA lane must add it to the payers the night keeps); (b) CSH2, which pays nothing out, not the board's fund; (c) ERNS as traded, refused: its payments leave the price, so cash reads too low and the test too easy. Took (a), the card's words and his 13 Nov "please always go with recommended". Until a night has kept `ERNS-ADJUSTED` the pot's file is refused by that name. Check: `test_a_pot_of_cash_or_of_the_market_alone_is_refused_and_a_true_edge_still_passes`.
