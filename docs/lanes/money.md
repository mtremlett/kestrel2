# The money lane

The money lane's own decisions, each a dated `###` entry saying what was decided, the
options, why, and the evidence; newest last. Only this lane's scribe writes here, so no
other lane's pull request touches these lines. Held to a size a session reads whole
(`BUDGET.json`, `max_lines_per_lane_doc`): when it is full, the scribe folds the oldest
settled entries into one short summary entry; git keeps every word.

## Decisions

### 2026-11-13 — summary of the first five decisions; the book is the broker's behind the send path (folded 17 and 23 November; git keeps every word)
- Pretend broker: behaves as the paper one will, with its five faults. Send path: ask the broker first, gate second, a fill written once. Book: the ledger's fills, read by the gate. Day run: whose position, which day, which rate. Reconciliation: shares and stops checked before every order; scenes 6 and 7 together.
- One rule decides whether the book is the broker's, for every broker, and the send path, ledger and day run know a broker by five questions, each asked once (R-PAPER-2). Decided by the lane as the desk's mentor.
### 2026-11-13 — summary: the kill switch first, files err wide, each strategy declares itself (folded 27 November; git keeps every word)
- The kill switch refuses on the send path (`desk/kill.py`, `desk/broker.py`), the gate staying a pure rule; costs wait for it; file lists err wide so a session is never stranded; each strategy declares what it is (#76, #92). Decided by the lane as the desk's mentor. Folded 29 November: the kill switch keeps stops, refuses buys and sales, goes on record before the broker is asked and is read by the send path itself (#95); costs are always modelled whole (#101). Git keeps every word.
### 2026-11-14 — summary: the three emergencies in numbers; the day's record; the first money book's decisions (folded 1 and 3 December; git keeps every word)
The emergencies (#108) are set on the series the desk reads (one line down 10% in a day, a crash 4% a day or 12% below the month's high, a black swan 10% or 30%), unread is never calm. The day's record (#114, #124) names a mismatch and withholds its profit, else shows profit after every cost beside the market's; no order for a day whose record is made.
Invariants are seeded with the standard library's random numbers, not a new dependency, and equity is tested through the day's published record (37 breaks, 36 caught, #132). SimCity measures coverage by the profiler over six modules, lives one life, lands RED and pins it rather than mend outside its claim (#134); a hundred seeded worlds deal each line's months in an order of its own, faults drawn at the broker's door (#150). Halts are enforced at the send path, stop buys only, never expire, and err toward not counting the day (#148). A dead desk's working order is cancelled at the start of every send, not counted (#163). The crash watch runs in the desk's step, one halt per emergency, blind calls none and tells him once an hour (#172). The golden run waits until fills and limits stop moving (#130).
### 2026-11-14 — summary: the runner's notes, the public RSI and band, the lost stop, SimCity's night, the sixth rule, the pound's rate (folded 5 December; git keeps every word)
- Notes (#176): a box adding a public function needs SimCity's files; SimCity's file was split by the first box needing room. RSI and lower band: two plain functions the rules read (#185), proven by a test that moves the number. A lost stop is told the same day from the day record's reading, the level kept at each buy, only for lines held exactly as the book has them (#191). SimCity is a plain-code night: 20 worlds, `--full` for 100, a missing store a named error (#200).
- The sixth frozen rule is a WIRING strategy, plain-average EMA seed, never an A-GATE candidate (#207). The pound's rate: carried at most 3 US sessions over a UK-only holiday (#208); `carry.pounds_per_dollar` from the closes, stale when no shared session lies between (#224). SimCity worlds start each line at its own first bar; days before the yardstick's are skipped, never invented (#231).
### 2026-11-15 — summary: Donchian's breakout, Connors' RSI-2, the pound's shared gap, the weekly reversal, Connors %b and the fade, Zanger, Clenow (folded 9 and 28 December; git keeps every word)
- Donchian's four-week breakout (#246) exits at his own 20-day low, unlike breakout_20_10; Connors' RSI-2 (#247) enters under 10, the book's main, since 5 is the frozen rsi2_pullback. Neither published figure was found; none claimed. One missing shared session is fresh, two stale (`carry.SHARED_MISSING`, #257). The weekly reversal (#248) took Lehmann's five sessions, long only. A flat 20-day window has no %b (#256): it resets the run of low days and forces no exit.
- Donchian fade in chop (#258): buy at the 20-session low of a channel under 10% wide, sell at its midpoint, source not found. Zanger (#265, deleted 3 Dec): the 50-day base and 1.5x volume are the port's own numbers. Clenow (#267): one line cannot be ranked, so the top fifth becomes a positive score.
- Folded 29 December. Darvas (#251, `desk/eponymous_breakouts.py`): read on closes, so a break that closes inside the box is no buy; a box is complete when its lowest low since the top has stood 3 sessions; its ladder wiring is another box. Connors' three-day high/low (#261): buys at the close, not the next open, as its sibling does. Kell (#269, deleted 3 Dec): base 20 sessions, 10-day trail, from 10-30 and 10 or 20. Mansfield (#271, deleted 3 Dec): SPY is taken from the bars given, a loud error without it, not a price-only proxy; the zero-line cross only. Faber (#264): judged on the first bar of the next month, one session late, since the last weekday breaks on holidays.
- Folded 31 December. Williams' %R (#273, `desk/eponymous_williams_r.py`): the book's 10 days and -90/-10 (chosen over the common 14 days, -80/-20, recorded as range); a zero-range window keeps the position, %R being undefined.

### 2026-11-15 — Zweig's breadth thrust (#275, R-RUNNER-80)
- `desk/eponymous_zweig_breadth_thrust.py`; takes breadth as an argument and fails loudly on a missing day.
- Decided: Zweig gives no sale. Options: (a) hold 230 sessions (the book's horizon; chosen), (b) sell when the average falls under 0.40, (c) none. Figures 24.6%, 14 signals are secondary.
- Remains: A breadth series from DATA (R-MONEY-35).

### 2026-11-15 — Bollinger's squeeze (#262, R-RUNNER-66)
- `desk/eponymous_bollinger_squeeze.py`.
- Decided: Exit on the middle band (options: middle, lower band, fixed days). Squeeze judged on the previous day, ties counted, so a bar cannot confirm its own squeeze.

### 2026-11-15 — Weinstein stage analysis (#277, R-RUNNER-79)
- `desk/eponymous_weinstein_stage.py` (deleted 3 Dec, served by its catalogue row).
- Decided: "Rising" is the average above its value 5 sessions earlier; options flat-or-rising or a longer slope; took the strict book reading.

### 2026-11-15 — Raschke's Turtle Soup (#276, R-RUNNER-77)
- `desk/eponymous_raschke_swing.py`.
- Decided: Which Street Smarts setup? Options: 80-20 reversal, Holy Grail, Turtle Soup; chose Turtle Soup, the best-defined. Exit: the stop alone (a close under the buying day's low), no mechanical profit rule being published.
- Remains: A later session can swap the setup if the old desk's reading differs.

### 2026-11-15 — Minervini's breakout (#266, R-RUNNER-69)
- `desk/eponymous_minervini_breakout.py` (deleted 3 Dec, served by its catalogue row).
- Decided: Relative-strength rank left out (a one-line rule cannot see the market; options stand-in or omit). Exit the 50-day average, not a 7-8% stop, since the template carries no entry price.

### 2026-11-15 — Antonacci dual momentum (#250, R-RUNNER-72)
- `desk/eponymous_momentum.py` `DualMomentum`.
- Decided: The absolute-momentum leg alone with the bill return taken as zero (option (b): refuse until the template offers a second line). The call lags the month-end by one session. The 17.4% figure is from memory, unchecked.
- Remains: The relative leg and bond fallback need a template change after Monday 21:30; a bill-rate series.

### 2026-11-15 — Keltner's channel trend (#272, R-RUNNER-65)
- `desk/eponymous_keltner_channel_trend.py`.
- Decided: Window includes the judged day; exit at the lower band (the book's) rather than the centre line; long only.

### 2026-11-15 — every eponymous module declares EPONYMOUS (#280, R-RUNNER-88)
- 16 modules gained `EPONYMOUS: Mapping[str, type[Rule]]`; a registry test sits in `tests/unit/test_eponymous_connors.py` (the lane guard lets MONEY own only tests named after a module).
- Decided: The nameless momentum rule is named `dual_momentum` (alternative `antonacci_dual_momentum`), the name its test uses.
- Blocked 27 Nov (money-epon-room): deleting the seven twinned rule files turns `tests/unit/test_lab_ladder_epon.py` red (`both == python`: every catalogue row has a Python twin), a RUNGS test outside this card's claim. Nothing deleted.
- Remains: `lab/cell.py`, `ladder.py`, `trials.py` still accept only STRATEGIES (R-RUNNER-89, R-RUNNER-87).

### 2026-11-15 — Broker.stops names the desk's own stops (#282, R-PAPER-9)
- Docstring only.
- Decided: (a) the desk's own stops (chosen) or (b) every stop at the broker. The kill switch and conformance compare only the desk's orders; the old-desk account is shared on port 4002.

### 2026-11-15 — DeMark's TD Sequential (#274, R-RUNNER-78)
- `desk/eponymous_demark_sequential.py` (deleted 3 Dec, served by its catalogue row).
- Decided: Published figure left unwritten rather than quoted from memory; countdown compare = close at or below the low two bars back (the book reading), the close compare noted as range.
- Remains: The countdown's cancel by a sell setup is coded but untested.

### 2026-11-15 — unknown place error pulls the kill switch (#285, R-PAPER-10)
- An error from `place` other than Disconnected, Refused or Crash turns the kill switch on, cancels the desk's working orders (stops for held shares stay) and raises `book.Alarm`.
- Decided: (1) `book.Alarm` carries the message (options: post from book, which lacks a clock and messenger; or a typed error for the caller). (2) Crash passes through unchanged. (3) The switch's time is `datetime.now(UTC)`, as `send` has no clock argument. The blind review found the test did not prove the cancel; fixed and seen failing without it.
- Remains: The Telegram line: R-MONEY-36 to PAPER.

### 2026-11-15 — Broker.place allows a two-step stop change after a sale (#289, R-PAPER-12)
- Docstring and contract wording only.
- Decided: (a) allow two steps, as the real broker does (chosen), or (b) force the pretend broker to two steps. The existing test asserts the end state, holdings equal stops after a sale, so it holds for either.

### 2026-11-15 — a corrected fill is one fill (#288, R-PAPER-5)
- `book._record` keys a fill by its id without the last numeric part and replaces on a higher version; a stale earlier version is ignored.
- Decided: A correction replaces in place (keeps FIFO order), versus append-and-supersede; replace keeps position = sum of fills with no extra state. Left: `reports.fills` still raises on a fill and its correction in one reading (R-MONEY-38).

### 2026-11-15 — a place that disagrees halts buying and tells him (#290, R-PAPER-11)
- `book.send` takes an optional `tell`; on a disagreement it halts buying (his alone to lift, kill switch not pulled), writes the fills, sends one message, never re-sends the order.
- Decided: (1) Detect it with a lazy import of `desk.placing` (claim allowed only book.py; a new module or moving Unprotected were the options). (2) With no `tell` the kill-switch alarm stands (the blind review's blocking finding). (3) The halt is his alone to lift. Remains: `running.py` passes `tell` (R-MONEY-39).

### 2026-11-15 — summary: a repeated order id, the soak's seeds (folded 1 January 2027; git keeps every word)
- Pretend.place takes a repeated id, as IBKR does (#297); each `--soak` lives the next unused 100 seeds from 100, logged in `seeds.jsonl` (#332).

### 2026-11-16 — SimCity reads bars before today (#375, R-RUNNER-181)
- Worlds are built through `keeper.saved`, not the dead `desk/store` folder.
- Decided: Before today (as the desk's round does; never Stale on a night run) versus through today (as the ladder; would raise Stale before the evening refresh). Chose the first; a stale venue fails loudly.

### 2026-11-16 — R-RUNNER-127 held until every rule is a spec row (#383, #388, #465, #468, #554)
- Retiring `desk/eponymous_*.py` was declined by seven sessions; 15 of 21 rules are not catalogue rows and ladder, rulebook, blocks and published still read the files.
- Decided: Delete now (loses 15 rules, canon A3/B6) or hold (chosen, per PLAN). Its own ops note moves the deletion to the coordinator's non-lane branch (a lane cannot remove manifest lines). Requests R-MONEY-45, -46.

### 2026-11-15 — the five rules take settings as arguments (#240, R-GRID-1)
- `strategy.decide(bars, settings)` and `today` take {rule: {argument: value}}; unknown names or windows under 1 day are refused.
- Decided: Constructor arguments with the published defaults (one home per number) versus a separate settings table. A rule keeps its published name at other settings; the grid keys cells by settings. `lower_band` gained a width. No blind review (small change).

### 2026-11-16 — the gate's loss and order-rate limits (#467, R-RUNNER-156)
- Settings hold day_loss 2%, week_loss 5%, new_lines 4; `desk/risk.py` holds `Standing` and `loss_limit`; `halt.drawdown` records "would have halted" without halting.
- Decided: New lines 4 (middle of the colleague's 3-5); the would-have-halted record is its own file, since a row in halts.csv would read as a halt in force. Remains: `book.send` builds the Standing and the messenger sends the alert (R-MONEY-42).

### 2026-11-16 — summary: heat, slippage per fill, one stress replay (folded 29 December; git keeps every word)
- Heat (#472) is each line's loss at its stop or, if worse, its worst overnight gap since its newest buy, blank when a stop is unknown; old records stay readable.
- `python -m lab.slippage` (#466) weighs each fill alike. Stress (#474) is one replay of real history telling its five worst days, no reshuffled windows, no made-up rate (R-MONEY-43).

### 2026-11-14 — nothing is bought on a line recorded no-ISA (#278, R-DATA-12 part)
- `day._buy` refuses a line whose `isa` is recorded no, on the morning's list.
- Decided: (a) refuse anything not yes (reds scenes 5 and 7 until fixtures carry isa=True), (b) refuse only recorded no (chosen), (c) edit the fixtures outside the claim. End state (a) waits on R-MONEY-44.

### 2026-11-15 — book.keep keeps the `_write` alias (#301, R-PAPER-7 first half)
- `book._write` became public `book.keep`; a contract test shows a death mid-write leaves the old file.
- Decided: Keep `_write = keep` (chosen) or break callers in other lanes' files (outside the claim). Remains: move the callers, delete the alias, add a guard.

### 2026-11-16 — correlation and sizing take their limits as arguments (#478, R-RUNNER-147 step)
- `desk/risk.py` gains volatility, correlation, correlated_with and shares_for_risk; no drawdown refusal (money-limits owns it).
- Decided: Limits as arguments (chosen) versus Settings fields, which needs `orders.py` next session.

### 2026-11-16 — the gap loss limit is 5% of capital (#506, R-RUNGS-11)
- `orders.GAP_LOSS`, one home for STP-10, pinned above the stop's own 2% risk; enforced nowhere yet (money-time-gaps).
- Decided: 3%, 5% or 10%. Chose 5%: above the stop's risk, equal to the week-loss limit, so one gap cannot lose more than a bad week.

### 2026-11-16 — a retail-closed line is refused in the day run (#516, R-PAPER-14)
- `day.buy` refuses a line with `retail` False beside the ISA rule; the broker is not asked.
- Decided: The day run, one place beside the ISA rule (chosen), versus the gate, which would need Line on every order path.

### 2026-11-16 — a killed strategy's buys are barred, its sales are not (#519, R-RUNGS-7 desk side)
- `day.trade` takes `killed` (names), answers "not sent" under the GATE blocker.
- Decided: Bar both or buys only; buys only, since a bar on sales strands a holding with no exit. Passed as data because desk may not import lab (R-MONEY-47).

### 2026-11-16 — conformance cost is a private kind in the book (#534, R-RUNNER-214)
- `book._conformance_cost`: what a conformance ledger moved on the shared account, less costs.
- Decided: Underscored because the SimCity census demands a scenario for every public money-path name; public with a new scenario was outside the claim. Wiring is the remains.

### 2026-11-16 — the intraday bar is rollup.Candle (#557, R-RUNNER-199 step)
- `desk/intraday.py`: Span, IntradayRule, `run` and `latest`, in parity and future-blind.
- Decided: Reuse `rollup.Candle` and `strategy.Action` (one home each) versus widening Bar with a timestamp (touches every daily rule; rejected). A bar counts only if it begins in continuous trading and ends by the close.

### 2026-11-16 — the stop under a price has one home (#573, R-RUNNER-220 step)
- `orders.stop_under(line, price)` is 10% fall times leverage; sizing uses it on the close, a fill's stop on the fill price.
- Decided: Wait for the broker door and change nothing, or land the pure rule now (chosen) so the door change is small. Resting stops IB1T and MSTR are unchanged; the door is R-MONEY-30.

### 2026-11-16 — book.py split into book.py and book_parts.py (#576, R-RUNNER-233)
- Switch record, `keep` and the currency rates moved out; re-exported through `__all__`; the `_write` alias stays.
- Decided: Re-export (one line, chosen) versus touching every caller (outside the claim).

### 2026-11-16 — the underlying cap sits in Settings (#564, #592, R-RUNNER-158 step)
- The gate refuses a buy taking one underlying over 40% of capital (leverage counted); `risk.underlying_limit` judges it; a line with no underlying is its own market.
- Decided: Settings beside the other limits (chosen) versus the gate alone; exposure passed as data like the Standing. Not live: `book.send` passes none (R-MONEY-42, needs a book.py claim).

### 2026-11-17 — only the SimCity census split landed (#590)
- `desk/simcity_census.py` (simcity 400 to about 350); the book split was dropped.
- Decided: Widen the claim (not allowed in session), move the comparison into a claimed file (wrong owner), or drop the book split (chosen; book.py was at, not over, the cap). By #617 book.py is 345 and simcity 359.

### 2026-11-17 — money-restop lands nothing and waits (#617, R-MONEY-30)
- Putting back a stop needs a way to rest one on a line that has none in `placing.moved`, `Broker` and `Pretend`, all PAPER's.
- Decided: (a) a duck-typed call around the Broker protocol from day.py (breaks the one-contract rule, A4), (b) widen the claim to PAPER's files, (c) land nothing and wait on the open request (chosen). Box waits: R-MONEY-30.

### 2026-11-17 - the stop from the fill is wired into day.run, not day.trade (#611, R-RUNNER-220 step)
- (a) call restop in `trade`, which makes test_running (PAPER's file) need extra scripted gateway conversations; (b) call it in `run` and have running.py call `restop.move` after `day.trade`.
- Decided: (b); (a) leaves the PR red or out of claim. A held line with no stop is skipped, left to the "holding with no stop" list. Kill switch on: nothing moved. Live wiring remains (R-MONEY-49).

### 2026-11-17 - intraday decisions get their own `today` (#649, R-RUNNER-199 step)
- (a) wire into `strategy.today` (grows strategy.py at 330 lines and mixes day and intraday decisions); (b) a parallel `intraday.today` in the new module.
- Decided: (b), one engine, daily rules untouched; the registry is empty until a rule passes the ladder.

### 2026-11-17 - the drawdown alert is sent before the day's buys (#661, money-limits)
- Options: alert after the buys, or before. Chosen before, since the gate then refuses them; told once per call, recorded once. Exposure is counted at the last close, not the fill price.

### 2026-11-17 - a stranger is adopted at the last close and sold (#683, money-stranger)
- (1) Ledger price: (a) the line's last close, (b) refuse and sell blind. Chose (a): the broker gives no price and the sale needs the book to equal the broker.
- (2) The stranger's day: (a) clean, (b) mismatch and profit withheld. Chose (b): scene 6 requires it.
- (3) Unreached signals sit under the BROKER blocker, not a new one, which would change every list's shape. Ruling: his "please always go with recommended".


### 2026-11-17 - correlation cap 0.90 at the gate; volatility sizing not wired (#698, #720, money-limits)
- (1) Correlation cap: (a) 0.80 (refuses more), (b) 0.90, (c) 0.95 (rarely bites). Chose (b): stops twin lines such as a 3x and a 1x of one index, leaves ordinary same-sector pairs; his 13 November ruling, recommended option. A line with under 20 shared days (of the last 60) or a flat price is not judged.
- (2) Volatility sizing in `orders.size`: (a) replace the fifth-of-capital room with risk-based sizing now (moves every size and golden number; needs a risk-per-trade number only he owns), (b) wait for the weather box and the golden run. Chose (b): his 16 Nov ruling "record first, prove second, act last" (REG-07); (a) changes what the desk buys. Standing ruling: recommended option taken.

### 2026-11-17 - money-restop's message half stays with PAPER (#717, R-MONEY-18/31)
- Options: (a) widen the claim to `desk/messenger.py`, (b) a duck-typed hook in `day.py`, (c) land nothing and ask PAPER. Chose (c): one owner per concept (canon A4). Box waits: R-MONEY-18, R-MONEY-31.

### 2026-11-17 - a new Pretend door, `put_stop_back`, not a widened `restop` (#758, R-RUNNER-292)
- `put_stop_back(symbol, level)` rests a stop at the kept level for all shares held when none rests (error if one rests or none are held); SimCity's by-hand cancel uses it.
- Options: (a) widen `restop`, which errors on a bare line by contract; (b) a new method. Chose (b) so a move and a put-back stay distinct.

### 2026-11-17 - book.conformance_cost is public, with a SimCity promise (#763, R-PAPER-29)
- Options: (a) make `book.conformance_cost(root, lines)` public with a SimCity "round trips are told" promise that it equals the ledger's cash less its costs (chosen); (b) a new ledger file kind inside the desk's own root, which would put conformance fills beside the desk's and risk its profit and reconcile. The separate conformance root (client 223) already keeps trading P&L clean, so no new kind is needed.
- PAPER feeds it from `desk/conformance.py`, reporting it beside, not inside, the trading profit.

### 2026-11-17 - desk/simcity.py split: the pure parts move (#796, R-RUNNER-287)
Options: (a) move the broker and life classes too; (b) move only the pure parts, `Night`, `_market`, `Archive`, `MONTH`, to `desk/simcity_parts.py`. Chose (b): tests patch names on `desk.simcity` (`FAULTY`) that the broker and life classes read, so moving them would break callers or tests. `desk/simcity.py` re-exports what moved (`__all__`); 400 -> 334 lines, no behaviour change.

### 2026-11-19 - shares beside the book: prove it by the scenario red without the handling (#834, R-RUNNER-247)
- The desk already handled the 16 November case on main, so the proof is the SimCity scenario `beside` red with the handling removed (`book.adopt` made to do nothing) and green with it, the request's own alternative.
- The promise is "taken into the book" rather than "sold same day", as a seeded broker fault may refuse the sale.

### 2026-11-19 - time stop in the one replay, gap loss as a pure test (#845, STP-11, STP-10)
- Options: (a) the time stop in `strategy._run`, the one replay backtest and today share (chosen); (b) in `day.py`, a second path, which canon B2 forbids.
- Live age comes from the replay's own buy, not the fill date. A gap breach is a pure test (`orders.gapped`) first; acting on it needs the stop fill from book/broker, outside this claim.
- Choosing each rule's hold limit moves golden days, so it needs his approval (canon B5); the five declare none today.

### 2026-11-19 - halt cancels working buys (#871, R-RUNNER-337)
- Options: (a) the halt is recorded before the broker is asked, in a new `halt.stop` (chosen); (b) `halt.call` itself cancels (rejected: it has no broker, and halt.py cannot import book without a cycle).
- Why: a broker that cannot answer still leaves the desk halted (error raised), the same order as the kill switch. Resting stops stay. Callers still use `halt.call` (R-MONEY-54).

### 2026-11-19 - the watch's blindness stays about the market line (#880, R-RUNNER-338)
- Options: (a) blind is about the market line (VUAG) and venue-wide hearing, 15 minutes (chosen); (b) per-line staleness, rejected: a thin held line legitimately has no bars for 15 minutes and would cry blind all day.

### 2026-11-19 - cost model moves, not the gate's helpers (#881, R-RUNNER-345)
- Options: (a) move the cost model to `desk/orders_parts.py` (chosen: one coherent part, no dependence on the sizer or gate); (b) move the gate's helpers, rejected: it splits one rule across files. Charges stays in `orders.py` because SimCity's census names it by module.

### 2026-11-19 - SimCity cancelled-unfilled scenario (#884, R-RUNNER-323)
- Options: (a) the desk's own handling of an unfilled cancelled buy, naming it on the morning's list (chosen); (b) copying the conformance harness's sale step into the desk, rejected: it is the harness's job. A line another rule's order then fills is rightly off the list.

### 2026-11-19 - SimCity halted and outside-ISA scenarios (#895, R-RUNNER-335)
- On the merge conflict main's cancelled scenario (#884) stays, since other tests pin it; only halted and outside are added.

### 2026-11-19 - sweeps one setting at a time (#904, R-GRID-1)
- Options: (a) one setting at a time, three values each (published and its neighbours) so cell counts stay small (chosen); (b) a cross product, rejected as too many cells. The published value is the plain rule name, not a variant; rsi2's `length` is 2, 3, 4.

### 2026-11-20 - intraday.session reads the store (#916, R-RUNNER-199)
- Candle.source is "store" because the store read does not return a bar's source. Options: (a) look the source up per bar (extra reads); (b) a fixed name (chosen, no extra reads).

### 2026-11-20 - SimCity phase limit of two hours (#936, R-RUNNER-328)
- Each of SimCity's three phases (store read, worlds, stress replay) runs under `LIMIT` in desk/simcitycmd.py. Options: 1 h, 2 h (chosen), none. Monday's full run took 17 min and the hang 6 h, so 2 h is far above normal and well below the kill.

### 2026-11-20 - SimCity "unheard market" scenario kept out of one test's list (#924, R-RUNNER-248)
- An eighth scenario reshuffles the seeded order and starved test_a_promise_the_desk_breaks... of its first scenario. Options: (a) more worlds; (b) leave the new scenario out of that test's list (chosen: it uses EVENTS[first:-1], so its worlds are as before; the new scenario has its own test). The manifest line of desk/simcity_incidents.py was not reworded (a lane may only register modules).

### 2026-11-20 - a bar-less line in SimCity's gap is a FAULT (#945, R-RUNNER-377)
- Options: skip the line silently (hides data holes); a default price (masks); name it and go red (chosen: canon "fail loudly"). That line's gap order is left out, the others unchanged.
- Note: a real archive with a late-starting line makes any night that draws the gap on it red until that line is handled. The IndexError did not by itself explain R-328's six-hour hang (not proven).

### 2026-11-20 - cause of "job:keeper:failed" taken as a stale venue store (#955, R-RUNNER-314)
- The request does not give the cause. Options: (a) stale venue store; (b) five-minute delay; (c) archive refusal. Took (a): the only miss the quoted output does not show, and the one the door (keeper.saved) refuses on. If the real cause was other, a follow-up scenario is owed.

### 2026-11-20 - parked-yardstick scenario pins the existing refusal (#972, R-RUNNER-315)
- The right behaviour is the desk's existing refusal (a record needs the yardstick's close for every session since the last record), so the scenario pins it rather than adding handling. Option: also trade the other lines through the gap; rejected, the record would be wrong.
- An eighth event changed the seeded order and broke two seed-picked tests in tests/unit/test_simcity.py; their worlds (0, 1) became (2, 3). After merging main (ten events) the fourteen-month world moved from seed 4 to seed 6, the first seed meeting every part of the money path (0-5 left parts bare). Nothing loosened.

### 2026-11-20 - send-path halt goes through halt.stop; goflat left alone (#1031, R-MONEY-54)
- The disagreement halt in desk/book.py now cancels working buys (stops stay). desk/goflat.py is not a MONEY file, so it is left alone and asked of PAPER (R-MONEY-55); desk/watch.py still needs a broker passed in or a cancel after its look.

### 2026-11-20 - unheld one-minute bars scenario; test world seed 1 (#1000, R-RUNNER-316)
- The desk already behaved rightly (#727), so the scenario is red with that starting removed and green with it. The fourteen-month world moved from seed 6 to seed 1, the smallest seed meeting every scenario (the eleventh scenario changed the draw order). The seed is a fixture, not a threshold.

### 2026-11-20 - fault matrix: one cell per farm code (#1035, R-RUNNER-392)
- Farm news 2103 to 2158 is one class per code (56); a hang-up is its own class. Options: group the farm codes (fewer cells) or one per code. Chose one per code: each cell is a separately countable promise. 305 cells, 2 built.

### 2026-11-20 - conformance plan skips a line with no bar (#1028, R-RUNNER-318)
- Options: (a) keep refusing the whole run when one line lacks a bar (the incident repeats daily until the archive fills); (b) leave that line out and plan from the rest. Chose (b): the run needs only the most-traded line, one gap should not stop it. Asked of PAPER (R-MONEY-56); scenario held as a patch until then.

### 2026-11-20 - R-MONEY-54 reverted, not widened (#1046)
- The change needs desk/running.py and desk/goflat.py, both PAPER's; the lane guard refused the edit. Options: widen MONEY's claim (loosens a guard), or ask PAPER. Chose to revert the code and ask PAPER (R-MONEY-57); the guard settles it.

### 2026-11-20 - unbarred scenario keeps the refusal (#1052, R-RUNNER-318)
- Options: (a) keep the refusal when a line has no session bar, (b) leave the line out as the day's rounds do. Chose (a): it is the desk's loud refusal (canon A4), the scenes call for no change, and (b) needs desk/conformance_parts.py, outside the claim.

### 2026-11-20 - park one line by hand reuses GATE, not a new blocker (#1117, R-RUNNER-397)
- Options: (a) a new Blocker for a hand-parked line (touches the SimCity census and its tests), (b) reuse the existing GATE blocker. Chose (b): the operator's list is a separate file (`parked.csv`, desk/handpark.py), not `store.Parked`, which means a data fault, and no new enum is added. Sales and stops are untouched; deleting the row buys the line next round.

### 2026-11-21 - refuse a buy at or under its stop in the gate (#1255, R-RUNNER-407 part)
- Options: (a) the refusal in orders.gate, the one pre-trade gate, with Order.market optional so no caller breaks; (b) a check in day.py, a second path. Chose (a). Nothing sets Order.market yet; wiring it and resting the first stop from the fill are PAPER's files (R-MONEY-60).

### 2026-11-21 - a whole market is not stale (#1022, R-RUNNER-317)
- The incident log gives no cause and desk/keeper_live.py is outside the claim. Options: (a) pin the right behaviour (a whole venue answering one-minute bars is not stale) and show it red with the grace made negative; (b) guess a cause and change keeper_live. Chose (a). Fourteen-month fixture moved from seed 6 to seed 7 (first green; 11 and 8 left gap parts bare, 12 stopped on a holiday). The real cause of the 17 November stale lines is unreproduced: a thin line with no trade in two minutes, or a venue's first minutes.

### 2026-11-21 - rehearsal fills are found, not traded (#1272, R-RUNNER-414)
- The one id prefix the desk never makes is "rehearsal-" (desk/handpark.py); book.found() returns those fills, book.fills() does not, and nothing is deleted. Ledger rows 6-7 carry old unprefixed ids and stay counted until a hand marks them (his hard line on deleting data).

### 2026-11-21 - locked live store is refused loudly (#1245, R-RUNNER-319)
- Options: (a) fail loudly (NoRound naming the store) and run again next minute; (b) swallow it as a "missed" line in desk/keeper.py. Chose (a), canon fail loudly; (b) needs keeper files outside the claim. The seed-picked worlds moved again (world 4 to 1) when the scenario's extra draw shifted the rest. Nothing loosened.

### 2026-11-21 - replay of real paper fills compares partial fills (#1279, R-RUNNER-409)
- Options: skip partial fills, or compare them as a size difference. Chose compare: the desk should size the same whatever the broker filled. Own entry point `python -m desk.simcity_fills` because simcitycmd.py is outside the claim.

### 2026-11-21 - silent broker scenario sits at the order send (#1319, R-RUNNER-324)
- Options: the incident's log names no call site, so put the silence at (a) the account read or (b) the order send. Chose (b): a bare timeout reaches the day only there, and the desk's rule (never guess, kill switch) matters most there. Pinned world moved 6 to 7 (precedent #1022). Nothing loosened.

### 2026-11-21 - gateway-silent-at-the-stop scenario renamed, not replaced (#1302, R-RUNNER-321)
- Options: (a) replace main's own `silent` scenario (R-RUNNER-324) with the new one; (b) rename the new one (`gateway_silent`, STOP_SILENT) and register both. The first try clobbered main's scenario and failed unit 3/5 (census). Chose (b): keeps both promises. Nothing loosened.

### 2026-11-21 - simcity split keeps `_unstopped` in place (#1357, R-RUNNER-426)
- Options: (a) move `_unstopped` with `_behind`, `_gapped`, `_killed` to `desk/simcity_parts2.py`; (b) leave it. Chose (b): tests patch `simcity.FORGOTTEN`, which it reads, so moving it would break them or need test edits. No behaviour change.

### 2026-11-21 - SimCity coverage by a fixed, draw-free scenario (#1067, R-RUNNER-391)
- Options: (a) another seed, (b) reordered draws, (c) a new scenario "a stop is moved and a sale is weighed against the gap limit" (Pretend.restop, orders.gap_loss, orders.gapped once per world on the first fit day, no random draws). (a) and (b) were refused by the request. Chose (c): no change in the draws can lose it. Nothing loosened. `desk/simcity.py` is 397 lines, near the 400 cap; the next change there splits it.

### 2026-11-21 - the watch's broker door is optional (#1405, R-MONEY-54)
- Options: (a) `watch.look` takes an optional door (`Callable[[], Broker]`), the old call still works; (b) a required door, which breaks PAPER's caller in `desk/running.py` in the same change. Chose (a): the broker there is built in `_work`, after the look, so PAPER's side needs a lazily built Paper broker; asked of PAPER as R-MONEY-61.

### 2026-11-21 - day.py's small steps join day_parts, not a new file (#1417, R-RUNNER-418)
- Options: (1) the requested new `desk/day_steps.py` (desk/ is at its 100-file ceiling, so BUDGET.json's guard goes red at 101); (2) fold into `desk/day_parts.py`, chosen; (3) raise the ceiling, a guard loosening and not needed. A pure move, day.py re-exports so callers and tests are unchanged. R-RUNGS-29 declined: it changes `tests/guards/test_lanes.py`, outside MONEY's claim, a loosening for the runner/coordinator.

### 2026-11-21 - SimCity gap size and where the code lives (#1442, R-RUNNER-252)
- Options for the gap under a resting stop: 5%, 10%, 25%. Chose 10%: inside the gap limit's 25% and well past the stop. New file vs existing: kept in `desk/simcity.py` because desk/ is at its 100-file ceiling. Nothing loosened.

### 2026-11-21 - "a gap down past the stop" is a fixed promise, not a random event (#1448, R-RUNNER-407)
- Options: (a) a promise in the once-per-world `_stops` part; (b) a new random event in `simcity_parts2`, which may not run in every world. Chose (a): no seed decides whether it runs.

### 2026-11-21 - Costs beside the fill price, not inside it (#1457, TRD-09)
- Options: charge spread and slippage inside the fill price (double counts; every report shifts) or beside it from `orders.charges` (one model, no golden change). Chose beside, per B4 and his standing "go with recommended". Scene 5 pins it.

### 2026-11-21 - Time stop and hold limits (#1449, STP-11)
- A held line with no known fill date is aged 0 on its last bar, rather than the replay's carried count. Each rule's hold limit moves golden days and needs his approval (B5): left open; money-time-gaps is held (waits: operator).

### 2026-11-21 - Trade story lives in desk/book.py (#1468, TRD-11)
- Options: raise desk/'s 100-file ceiling, merge a module, or put it in `desk/book.py` (under 800 lines). Took the last: grows nothing, loosens no guard. The gap stand-down stays carded separately per his "always go with recommended".

### 2026-11-21 - SimCity halt scenario built directly (#1455, R-RUNNER-335)
- Options: wire `dropped` into `simcity.EVENTS` now (simcity.py is outside the claim) or test it directly beside `halted` and wire later. Chose direct; wiring remains.

### 2026-11-21 - Golden run pinned (#1465, TST-21)
- No new decision. Any later change to a golden figure needs a DECISIONS explanation and his approval (B5).

### 2026-11-22 - Raschke swing kept to the book's rule (#1471, R-RUNNER-333)
- Options: (a) loosen the rule (close need not be back above, gap 3) to force trades; (b) keep the book's rule and prove it fires. Chose (b): a rule changed to make trades appear is fitting, not fixing. The 239 no-trade lines are most likely short histories.

### 2026-11-22 - Trade story and id chain live in desk/book.py (#1486, #1509)
- Options: ask for desk/'s 100-file ceiling to rise, or place `told` and `chain` in book.py. Chose book.py (a separate desk/story.py was refused at 101 files): less code, no guard loosened. `chain` keeps one line per decision in story.csv at decision time.

### 2026-11-22 - Gapped stop halts buying (#1504, STP-10)
- His ruling (Sat 21 Nov 21:33): "Each rule's limit would come from how that rule already decides to sell, not from one number for all five.....i agree to this." Taken as given.
- Options for the stand-down: (a) halt buying until he lifts it, (b) kill switch, (c) tell only. Chose (a): sales and stops go on; a halt is already the desk's tool. Read in `day._stand_down`, told once per sale. Per-rule hold limits are in strategy files outside the claim, so carded (#1486, #1509, #1516 chose the same: land the piece, card the gap work).

### 2026-11-22 - Peak-fall alert is a constant, alert only (#1516, BIC-05)
- His words: "a £1,500 (Recommended)". `PEAK_FALL = 1500` in day.py from AG-05; told once per day's orders; buys still go; no WOULD-record in the halt file.


### 2026-11-22 - Hold limit per rule, not one number (#1542, money-time-gaps)
- His words: "Each rule's limit would come from how that rule already decides to sell, not from one number for all five.....i agree to this."
- Options: (a) one hold limit for all five rules (declined by him); (b) a limit per rule from its own sell logic (taken).
- Not done in #1542: it needs the strategy files, outside that claim; carded as R-MONEY-64. Golden days may move (B5): explain in DECISIONS.
- Currency split (BIC-04) is measured at the sale's price, so trading profit is valued at the buy's rate.

### 2026-11-22 - Interest at 4%, currency told beside profit (#1560, #1569, #1584, #1596, BIC-03, BIC-04)
- Risk-free rate options: 3%, 4%, or a per-day Bank Rate series. Took 4% as one constant `day.RISK_FREE` (his "always go with recommended"); a series needs a data owner. `book.interest` takes the rate as an argument, so no number is fixed in the book.
- Interest and currency are told beside the day's profit, not in it, so golden days do not move (B5); moving them needs his words in DECISIONS.
- Open-holding currency is told only when every currency's rate for the day is kept; carrying the last rate was rejected as a silent default.
- Currency on paper is a tell, not a new record column: the record's shape lives in `desk/day_parts.py`, outside the claim (R-MONEY-66).
- money-time-gaps: released by his "i agree to this" (each rule's own hold limit from its own sell logic), taken as ruled; the work is in strategy files outside these claims, carded as R-MONEY-62, R-MONEY-63, R-MONEY-64.

### 2026-11-22 - Slippage reads the daily database (#1641, money-door-slippage)
- The card named `keeper.HOT`; the daily bars live in the long database `bars.files` names beside it (`market_history.db`), so that is read: `bars.files` is the one owner of that rule.
- Options: (a) read `keeper.HOT` as carded (it holds no daily bars); (b) read the long database through `bars.files` (taken).
- money-connors7 held off MONEY and handed to RUNGS as a re-carded box (his "always go with recommended"); MONEY goes on with money-saved-fx and money-time-gaps.

### 2026-11-22 - Currency and interest as record columns (#1628, R-MONEY-66)
- Options: a second file for currency and interest, or columns appended after heat in records.csv. Took columns: one record per day. Older files (before heat, before these) read with blanks as None.
- Currency is stored as pennies: closed-trade gain plus open-holding gain. Interest is idle-cash interest at RISK_FREE since the first fill. Each is None when no fill traded or a day's rate was never kept. Profit and golden days are unchanged.
- money-connors7 held off MONEY and goes to RUNGS (his "always go with recommended"); MONEY goes to money-time-gaps.

### 2026-11-22 - Liquidity cap landed alone (#1690, money-small)
- Options: widen the claim (runner ops only) so the day feed and the five tests that build bars with volume 1 could land together; or land the sizer alone (taken, his "always go with recommended"). The cap is `None` until fed, so no desk path changes.
- The day feed was taken out because it turned test_restop, test_running and test_running_tell red outside the claim; it returns with a card claiming them.
- money-connors7 is held off MONEY and handed to RUNGS per the runner's ruling (R-MONEY-68).

### 2026-11-22 - Decision chain written before the send (#1716, money-story)
- Options: rewrite the chain file in place after the answer; wrap the send in a try/except (refused by canon A2); write a pending row first and append a second row on the answer (taken). `book.chains` gives the last row per order id.
- money-connors7 held off MONEY and handed to RUNGS per his standing "always go with recommended"; no file of this change touched it.

### 2026-11-22 - The chain file gains an `asked` column (#1777, money-story)
- Options: tolerate old 8-column story.csv rows with a fallback (refused by canon A2); read only new files (taken). The chain file is per desk run and nothing live reads it but SimCity.

### 2026-11-22 - Gate cap landed before its feed; Double 7's re-carded (#1796, money-small)
- Options: feed `orders.gate` from `day._buy` now, which turns test_restop, test_running and test_running_tell red (their bars have volume 1; outside the claim); or land the gate cap alone (taken, the largest green step).
- money-connors7: wait for R-RUNGS-10, or re-card in the RUNGS book (taken on his "always go with recommended", the runner's ruling); re-card keeps both lanes moving.

### 2026-11-22 - Profit table scene is SimCity's trips scenario (#1805, money-story)
- Options: a new unit scene file (adds test lines, and main has no margin); extend SimCity's existing trips scenario, which already runs every money-path part in order (taken). The census requires `book.attributed` to be run by it.

### 2026-11-23 - Zoo round cap kept in day.py; connors7 off MONEY (#1823, #1833, #1861)
- Round cap (#1823): STEP_SECONDS, STEP_MARGIN and MAX_ORDERS sit in desk/day.py, not desk/paper.py, because the lane guard refuses MONEY any edit to PAPER's file and loosening a guard is his alone. The file move is left to PAPER (R-MONEY-69). Carried orders use Blocker.BROKER, as desk/halt.py has no CARRIED blocker yet.
- Liquidity cap (#1833): options were to widen the claim to test_running, test_running_tell and test_restop and feed `day._buy` at once, or split. Split chosen: only the green step (fixtures with volume 10**7) landed, because feeding the cap would turn those three tests red.
- Interest (#1861): options were inside the day's profit (rewrite the reconciliation and golden days) or beside it as its own record column and daily line. Beside chosen, recommended, since profit must equal the ledger (day_parts reconcile, simcity). His words: "please always go with recommended".
- Double 7's (money-connors7) is held off MONEY on his "always go with recommended" (13 Nov): desk/ is at its file ceiling and lab/published_epon.py is RUNGS's. It goes to RUNGS, re-carded to claim desk/eponymous_connors.py, its unit test, lab/published_epon.py and its test (R-MONEY-68); it waits on R-RUNGS-10.

### 2026-11-23 - The TRD-10 flag flags, never skips (#1891, money-small)
- Options: skip a trade whose expected gain is under twice the round trip's every charge, or flag it. Flag chosen: the box says "flagged", and `orders.thin(order, gain)` rounds nothing. It is pure and tested at the boundary, not yet called, because a Decision carries no expected gain.
- The 1% liquidity-cap feed (`day._buy` passing `traded_value`) was tried and not landed: it turns test_restop, test_running and test_running_tell red (their bars have volume 1) and those files are outside the claim. Left to a card claiming them.
- Double 7's (money-connors7) stays off MONEY on his "always go with recommended"; it waits on R-RUNGS-10 (RUNGS re-card, R-MONEY-68).

### 2026-11-23 - No FAULT for lines before their first bar (#1909, money-simcity-firstbar)
- Options: keep the per-line FAULT promise for a line with no bar before the day; skip such lines in the scenarios. Skip chosen: the night already names them under "Left out until their first bar" and the trading day is unaffected. `_Life.begun(on)` now feeds the gateway-silent, unbarred and gap scenarios.
- Double 7's (money-connors7) stays off MONEY on his standing "always go with recommended"; the lane goes to money-saved-fx and money-time-gaps; Double 7's goes to RUNGS.

### 2026-11-23 - The 1% cap fed from the day's buy (#1918, money-small)
- Options: leave the cap unfed until a card claims the three restop and running tests, or feed it now with the claim widened to test_restop. Fed now: `day._buy` passes the line's bars to `orders.size`, and test_restop fixtures carry volume 10**7 so they stay green; the two running tests passed unchanged.
- The TRD-10 expected-gain flag stays unwired: `orders.thin` exists but a Decision carries no expected gain, which is not on main.
- Double 7's (money-connors7) stays off MONEY on his standing "always go with recommended"; it goes to RUNGS (needs a re-carded box).

### 2026-11-23 - Double 7's handed to RUNGS (#1941, money-small)
- Options: keep money-connors7 on MONEY and raise the desk/ ceiling, or hand it to RUNGS. Handed over: MONEY's branch cannot edit the RUNGS files (lab/published_epon.py and its test) and desk/ is full, so it waits on R-RUNGS-10 and is re-carded there, per his standing "always go with recommended".
- The TRD-10 expected-gain flag stays uncalled: a Decision has no expected gain, so calling `orders.thin` would invent one. A strategy-side source needs a design decision first.

### 2026-11-23 - Step cap read from paper; alias kept (#1973)
- Options: edit desk/simcity_incidents.py (held, not MONEY's; refused) so `day.STEP_SECONDS` can go at once, or keep `day.STEP_SECONDS` as an alias of `paper.STEP_SECONDS` until PAPER's file reads paper's. Alias kept; day.py's own STEP_MARGIN and MAX_ORDERS are deleted (one home each, in paper). R-MONEY-70 asks PAPER to change the reader, then the alias goes.

### 2026-11-23 - Census pins book.chains; Double 7's re-carded (#1983, money-census-book)
- Options: build a new scenario for the four book parts, or pin the existing ones. Pinned: the night's trips scenario already ran book.attributed, chains, conformance_cost and told; the census test now names book.chains beside the other three, so a part losing its scenario fails.
- Double 7's (money-connors7): wait on R-RUNGS-10, or move the box. Moved to RUNGS as a re-carded box (his standing "always go with recommended"), as it blocks nothing else; this lane went to money-saved-fx and money-time-gaps.

### 2026-11-23 - Halt writes its own record (#1991, money-door-writer)
- Options for halt's record writer: reuse `store._write` (barred by the gate, which forbids the store's CSV half in these files) or a 4-line part-file-then-swap writer in `desk/halt.py`. Own writer taken: no other shared writer exists for it. Scenes 1 and 2 read through `store.judge`.
- Double 7's (money-connors7) stays held off MONEY on his standing "always go with recommended"; re-carded to RUNGS (R-MONEY-68), waits on R-RUNGS-10.

### 2026-11-23 - The loss limit says which session (#2009, money-loss-words)
- Options: add the session's date to the words (widen `Standing` so a caller passes it; behaviour change, rejected) or say "lost in the last session" without a date. Date left out because no caller passes one. Week limit reads "lost this week". `Standing.day_loss` comment and `day_parts.standing` docstring say "the last published session's loss".
- Double 7's (money-connors7) stays held off MONEY on his standing "always go with recommended"; re-card to RUNGS asked as R-MONEY-71, waits on R-RUNGS-10.

### 2026-11-23 - Step time one home; carried orders named (#2008, money-round-cap)
- Options for the orders past the zoo's cap: reuse `Blocker.BROKER` (rejected: it hides the cap behind broker faults) or a new `Blocker.CARRIED`, placed last in the enum. Taken: the morning list names them apart. `desk/day.py` keeps no `STEP_SECONDS` of its own; paper's is the one home.
- Double 7's (money-connors7) stays held off MONEY on his standing "always go with recommended"; the re-card to RUNGS is R-MONEY-71, waits on R-RUNGS-10.

### 2026-11-23 - Daily buy refusals have one tested home (#2012, R-RUNNER-445)
- `day.refusal` already landed in #1682; only its direct test was missing. Options: leave it covered through `day._buy`, or pin it directly. Pinned: PAPER's R-RUNNER-436 will call it. No product change.

### 2026-11-23 - Orders past the round's cap are listed, not resent (#2036, R-RUNNER-456)
- Options: resend the CARRIED ids in `running._again` now, or list them honestly under `halt.morning` and resend later. Chosen: list them, with words saying "not sent today". The churn guard bars a third fix to `desk/running.py` until FAILURE_PATTERNS names the file, which a lane cannot write. His words: "always go with recommended".
- The cap has one count, `day._room`. Carried ids equal the morning list's (tested).
- Reverted 23 Nov (coordinator 140): #2036 landed over its A6 NO-GO (B1: carried orders dropped for the day) and moved the golden; R-RUNNER-456 is rebuilt from main with a real carry.

### 2026-11-23 - A day's loss never crosses into a new week; golden re-pinned (#2039, R-RUNNER-455)
London refused every buy on Mon 23 Nov 08:13 for "386.17 pounds lost this day", which was
Friday's loss: `day_parts.standing` took the last record whatever its week, while the week's
loss already reset on Monday. His words, Mon 23 Nov 09:05: "Reset the loss value asap".
Decided: the day's loss is the last record of the day's own ISO week, so a Monday opens free
of Friday and a lost day still stands against the next within the week. Options: (a) only a
record dated today (coordinator 128), rejected: it turns three tested within-week refusals
red and loosens the gate (canon A3); (b) the week's last record, chosen (#2005, brought here
by R-RUNNER-455). Test: `test_a_monday_opens_free_of_fridays_loss_and_a_record_of_today_still_counts`,
red on main 0f495ec6, green with the fix. The golden run moves (canon B5, the desk approves,
his 22 Nov ruling): fills 68 -> 64, round trips 34 -> 32, profit over the fixture 1098.41 ->
61.86, costs 368.78 -> 353.78, market 783.73 unchanged. Why: a week's first day after a losing week is
no longer barred from buying, so which lines are held, and so every later buy and stop, differs
from there on; net, four fewer fills (not traced fill by fill). The new figures are the rule's
true result on the fixture, not a tuning target.

- Stopped at the churn guard (third `fix` to `desk/day_parts.py` in ten changes, no failure pattern names it); retitling to dodge it is forbidden, so no retry. It waits on one line in pattern 20 naming the file, recorded outside the lanes.
- Golden run now (310, 64, 32, 61.86, 353.78, 783.73), matching runner ops 132. Found, not fixed: `desk/risk.py` `day_loss` comment and its "in the last session" text still describe the old rule.

### 2026-11-23 - money-connors7 waits on R-RUNGS-10 (#2052)
- Options: raise the desk/ ceiling (100 of 100 files; his alone), or hand the box to RUNGS. Chosen: re-card it in the RUNGS book with Double 7 folded into `desk/eponymous_connors.py` (reusing commit 35158bb6) and drop R-MONEY-67. MONEY goes on to money-saved-fx (R-MONEY-66) and money-time-gaps (R-MONEY-62/64). By his "always go with recommended".

### 2026-11-23 - One cap at one door; carried orders are intended and chained (#2084, R-RUNNER-456)
- Churn guard red: options (a) close this change, (b) retitle it `feat`/`refactor`, (c) keep it open, write the finding where the guard says, and wait. Took (c): (b) is a relabel the canon forbids (A3), (a) throws away a reviewed GO fix whose only red is a missing pattern line.
- Blind review NO-GO on the yield: options (a) land as is and list it, (b) fix it here. Took (b): the same defect as the two earlier NO-GOs, a three-line fix inside the claim.
- Where the cap acts: (a) a check at each call site, as #2036 and #2055 did and both got NO-GO; (b) inside `_send`, the one door, after the intent is recorded. Took (b), per coordinator 140 (A2: fix at the source).
- What takes a slot: (a) every send attempt, as on main; (b) only an answer for which the broker was asked (filled, or blocker BROKER). Took (b). An order the gate would refuse inside `book.send` after the cap is reached is answered CARRIED, not GATE; it still sends nothing.
- Golden re-pinned (his 22 Nov: the desk approves goldens): on Mon 11 Aug 2025, 17 orders decided, 7 sent, 9 desk buys carried, 1 held; profit 61.86 -> -154.51, costs 353.78 -> 351.96; days 310, fills 64, trips 32 stand.
- money-connors7 held off MONEY (waits R-RUNGS-10); Double 7's goes to RUNGS, re-carded by runner ops.

### 2026-11-24 - The zoo's "held already" stays on the whole book; its pounds are the zoo's own (#2137, #2152)
- Held already for a zoo buy: (a) read only the zoo's side, as the ruling says, (b) keep reading the whole book. Took (b): line ownership is the last buyer per line, not per share, so a zoo buy of a desk-held line would flip the line to the zoo and a zoo sale would sell the desk's shares. The ruling is met safely only with per-side share counts in desk/book.py; #2152 pins the refusal as a test.
- Total bound for the daily zoo: (a) cap lines by count only, (b) cap pounds at each line's last buy and the day's rate. Took (b): a line's room is the zoo's whole 1,000 pounds (`ZOO_DAY`) and the zoo's total stays within it.
- money-connors7 held off MONEY (waits R-RUNGS-10); Double 7's is re-carded to RUNGS, claiming desk/eponymous_connors.py, lab/published_epon.py and their tests. His standing ruling "always go with recommended".
- The 36 evening refusals' words are in no file of the repo; the test replays their cause with the refusal's words.

### 2026-11-26 - Currency maths takes its rate source; connors7 to RUNGS (#2149)
- money-connors7: keep on MONEY, or hand to RUNGS. Took RUNGS, following the runner's ruling (his "always go with recommended"); claim desk/eponymous_connors.py, its unit test, lab/published_epon.py, tests/unit/test_lab_published_epon.py. This session worked money-door-pound alone.

### 2026-11-26 - A stops row for a line sold to 0 stays as history (#2181, R-RUNNER-512)
- Options: prune sold lines' rows, or keep stops.csv as a history. Kept: pruning would lose the level behind "stop rests at" and a restart's put-back; the guard against a short is the held-lines-only walk in restop.move, now tested.

### 2026-11-26 - The Donchian fade declares no hold for now (#2184, R-RUNNER-537)
- Fade hold 20 sessions vs none: none for now, because the catalogue spec in lab/ decides without a time stop and the rule must match it (unit 3/5 and 5/5 went red); the 20 stays the recommended end state, needing rule and spec changed together.

### 2026-11-26 - A withdrawn session is a still day in a SimCity world (#2187)
- Options: (a) fill the world's withdrawn session as a still day at the close before; (b) change the world loop in desk/simcity.py to refuse (outside the claim); (c) drop the day from all lines (tried: the desk then refuses the next session as having no record). Took (a): smallest, inside the claim, and the refusal itself stays proved by the HOLE and PARKED scenarios. Per his 13 Nov "always go with recommended".

### 2026-11-26 - R-RUNNER-533 kept at book level, no book.py change (#2210)
- Options: pin the contract through `book.reconcile` (taken: the book code already meets it) or adopt stranger shares in book.py (rejected: it would hide the broker door's fault). The loss is upstream in `broker.fills()` / `desk/reports.py`, outside the claim.

### 2026-11-27 - A fill by an undecided rule is a named mismatch (#2212)
- Options: (a) a named "rule" mismatch for that fill, the replay goes on (taken, his gate wording); (b) skip zoo fills silently (rejected: hides them). Replaying zoo fills through a zoo rule is a separate box.

### 2026-11-27 - Four eponymous rules declare no holding period (#2224, R-RUNNER-538)
- Options: invent a limit (say 10 days) or declare none with its reason. Took none: no source on hand gives a day limit for connors, three-day high-low, dan_zanger or demark_sequential, and a guess is worse (his 21 Nov ruling: each limit from its own sell logic, or none with reason). No golden day moves.

### 2026-11-27 - The zoo drops only lines the master marks isa=no (#2248, R-RUNNER-481)
- Options: drop unrecorded isa (None) too (removes nothing today, hides unrecorded lines) or keep them. Took keep: the card says "marks isa=no". IB1T, SPY, QQQ leave; the count test moved 10/9 to 9/7.

### 2026-11-27 - Gap-up sizing uses the dearer of signal and live price (#2275, R-RUNNER-535)
- Options: overwrite `order.price` with the live price (rejected: the order's id and stop contract stays) or size at max(signal close, live price) and leave `order.price` the signal price (taken). The stop still rests 10% under min(price, market). The binary search moved to `_most()` to hold the complexity cap.

### 2026-11-27 - Eponymous rules declare no holding period (#2276, #2288, R-RUNNER-539, R-RUNNER-540)
- Options: invent a limit per rule or declare none with its reason. Took none for faber_tactical, kell_breakout, keltner_channel_trend, mansfield_rs_momentum, minervini_breakout, momentum and raschke_swing: no published sell logic gives a day limit (his 21 Nov ruling: each limit from its own sell logic). swing keeps five sessions (Jegadeesh/Lehmann week). No golden day moves.

### 2026-11-27 - A line owed its close is refused by name, the rest trade (#2168, R-RUNNER-488)
- The refusal rides the record's mismatches with one wording constant (`day_money.CloseOwed`). Options: a new Record field (rejected: changes the comma file's columns, outside the claim); a raise (rejected: that is the fault). The day's profit is withheld, never priced by an older bar, and the record is published.
- A held yardstick owed its close still gives no record, since its close is every record's yardstick. Options: publish without a market figure, or refuse; chose refuse, unchanged.

### 2026-11-27 - A buy in the replay day is sized with the live price (#2300, R-RUNNER-514)
- Options: refuse a buy through its stop, or rest the stop under the market. The sizer already does both, so it is used as is. `live` stays optional until the live round (`desk/running.py`, PAPER's, R-MONEY-74) passes it, then becomes required.


### 2026-11-27 - Shares under the desk's own broker stop are no stranger (#2298, money-stranger-stopped)
- Options: (a) leave stop-covered shares out of the stranger list (taken: the minimal safe step inside the claim); (b) adopt them and keep the stop (needs desk/day.py, outside the claim).
- The stop covers the book's own shares first; only the broker's shares beyond max(book, stop) are strangers, several stop entries on one name summed. A blind review found a first version subtracting the stop twice; fixed. SimCity's scenario `beside` now promises stopped strangers are left under their stop and unsold. Open: booking them with the stop.

### 2026-11-27 - Three rules declare their holding period (#2324, R-RUNNER-541)
- Options: invent a time limit for weinstein_stage and williams_r, or none. Took none: their published sells are price-only (his 21 Nov ruling: from its own sell logic). zweig_breadth_thrust keeps 230 sessions, the port's reading of the book's eleven-month horizon, now declared so the template's time stop sells it in place of its private counter.

### 2026-11-27 - money-small's claim widened to desk/strategy.py (#2330)
- Options: widen the claim to MONEY files (taken, his 13 Nov "always go with recommended") or ask RUNGS. R-RUNNER-504 and R-RUNNER-509 declined: #2168 is closed; #2325 and #2324 carry the follow-ups.

### 2026-11-27 - A book differing on one line refuses that line only (#2333, R-RUNNER-534)
- Options: a stranger holding in a line the day has no order for (Z) blocks every buy as before, or blocks only that line. Took the second, from the request: Z is said on the morning list and blocks no one. The kill switch stays the desk-wide stop.

### 2026-11-27 - Broker fault matrix, five more cells (#2354, R-RUNNER-510)
- Options: play the hang-up as a ConnectionError from the door (needs desk/paper.py, outside the claim: rejected), or as Fault.CRASH as the request orders (taken). The next order's refusal counts as trading not resumed. The matrix counts 7 of 325 (65 classes x 5 moments), not the request's 330. PAPER request R-MONEY-75 records the real door's gap.

### 2026-11-27 - collect's gap check takes optional arguments (#2363, R-RUNNER-542)
- Options: a new function, or required arguments breaking other lanes' callers. Took optional arguments, so every caller keeps working until the callers pass lines.

### 2026-11-28 - money-epon-room blocked; zoo-own-side reverted; money-small claim gap (#2368, #2379, #2440)
- money-epon-room (#2368): options were edit RUNGS's `tests/unit/test_lab_ladder_epon.py` outside the claim (refused, pattern 21) or stop. Stopped: the seven-file deletion turns `both == python` red; asked RUNGS to compare spec-only rows (R-MONEY-77). Remains: that test changed, then delete the seven files, their tests and manifest rows; claim needs test_lab_ladder_epon.py and manifest/money.toml.
- zoo-own-side (#2379): per-side share counts were built and reverted after the blind review found three blockers: one broker stop per line under the newest buy's id, `day._holders` as "last buyer", and zoo share counts that go negative. Options: land it (unsafe) or keep a zoo buy of a desk-held line refused (chosen, paper only). Per-side stops and holders come first (money-side-stops); intraday refusal in desk/running.py is PAPER's (R-MONEY-76).
- money-small claim gap (#2368, #2379, #2440): its work needs desk/strategy.py and tests/unit/test_strategy*.py, outside each card's claim. By his "always go with recommended" each session left it under Remains; runner ops widens the claim. SimCity's stack dump (#2440) is written by SimCity itself, since its limit fires before the runner's.
### 2026-11-28 - incubation, thin-trade gain, SimCity incident split (#2386, #2447, #2454)
- incubation (#2386): the line is the strategy-name prefix `inc_` (options: a separate ledger file, or a prefix as the zoo does); chose the prefix: one book, no new store. The two-open cap lives in `desk/incubation.py` because `orders.gate`'s HOLDINGS is fixed at five. No ceiling raised: desk/ has 101 of 100 files and loosening a guard is his alone, so it did not land.
- thin trade (#2447): no rule forecasts a gain, so the expected gain is the line's mean daily move over 20 bars (options: the stop distance; a rule's historic trade average; the mean move). Chosen the mean move: point-in-time, one home, no new data. Wiring the flag would break two tests outside the claim, so only `orders.expected_gain` landed.
- SimCity incidents (#2454): tests import from the new `desk/incidents/` modules (options: a re-export hub, which defeats the split; edit imports, chosen). The registry is named DRAWN/LONE, as EVENTS/ONCE would raise the two-homes constant ratchet.
### 2026-11-28 - SimCity scenario placement, stops by side, a per-world allowance (#2464, #2479, #2474)
- records before the FX columns (#2464, R-RUNNER-482): where to place the scenario. Options: `desk/incidents/records.py` (the registry, outside the claim) or the card's `desk/simcity_incidents.py`. Took the card's file, inside the claim; moving it into the registry is a later card with that claim.
- stops by side (#2479, money-side-stops): the desk's stops stay in `_stops` (test_day reads it) and a zoo dict is added, over re-keying by (ticker, side), to stay inside the claim. The Broker and Restopping Protocols are unchanged: paper has no side methods yet, so PAPER's contract case follows.
- SimCity's worlds phase (#2474, R-RUNNER-438): options (a) a per-world allowance, (b) speed up worlds, (c) raise LIMIT. Took (a): 20 x 360 = 7200 s keeps the night as it was and --full gets 360 s a world. (b) needs profiling on a real store, which the session lacked; (c) refused (pattern 24), a real hang must still be caught.

### 2026-11-28 — the zoo's room loosened, the desk's five left alone (#2177, R-RUNNER-506)
Options: raise the desk's own five holdings too (no: his 13 Nov ruling stands), or loosen the zoo alone. Decided the zoo alone: 20 lines, 20 new a day, 5,000 pounds, still one share an order. The zoo's loss limits scale with its capital (100 and 250 pounds). His words and the full entry: docs/DECISIONS.md, 24 Nov.

### 2026-11-28 - the zoo-cap box met by renaming its test (#2527, money-zoo-cap-20)
Options: call the box MET with no change (it could then never be ticked, its named check missing) or rename the existing test to the name the box checks. Took the rename: same body (zoo settings, 21st line refused, desk's 6th refused), no product code changed.

### 2026-11-29 — the step's one order cap: strangers append into the caller's list (#2547)
- Options: (a) `_strangers` keeps its own local list, which lets strangers exceed the step cap; (b) it appends into the caller's list, so every send of a step counts against paper.MAX_ORDERS.
- Decided (b): one cap for every send. Unhanded, a round keeps its own list as before.
- Remains: PAPER's paper-step-one-cap hands the one list from running.py (R-MONEY-79).

### 2026-11-29 — SimCity `link_lost` joins simcity_incidents.py (#2549)
- Options: (a) a new module in desk/incidents/ (needs a claim outside this card); (b) join the existing desk/simcity_incidents.py, desk/ being at its file ceiling. Decided (b). tests/unit/test_simcity.py slices EVENTS[first:-8] now one more event sits at the end.
- Remains: moving both scenarios into desk/incidents/ (optional, another claim).

### 2026-11-29 — day._stand_down's body kept as backstop (#2555)
- Options: delete now (running_parts.py and conformance callers still collect without settings, so their sales go unjudged); keep until those callers pass settings. Decided keep.

### 2026-11-29 — held-back note on zoo-own-side; carried marker (#2569)
- zoo-own-side needs desk/broker.py, test_broker*, desk/paper.py: outside the claim, left as is ("always go with recommended", his 13 Nov). The marker name `again, carried` was chosen over skipping the note, so he is still told what happened.

### 2026-11-29 — SimCity's four data faults: the roll window, not the nightly judge (#2566)
- Options for "keeper window cutting full history": (a) the roll window never starting mid-week (`history_write.recent`, the code that cuts); (b) also the nightly whole-history judge. Decided (a).
- The scenario is green on the desk as it is and red for each fault when its door is removed; not yet drawn by the night's census (wiring in desk/simcity.py is outside the claim: R-MONEY-81 to PAPER).

### 2026-11-29 — SimCity sums trip cuts at 60 digits; only an undefined line is exempt from MISSED (#2542)
- The 'each trade is told' promise judges attribution, not 28-digit rounding: world 7's days-held cut differed from the total by 1E-24. Options: a tolerance (loosens the promise, rejected); sum at 60 digits (chosen). Remains: round trip profit once at its source in desk/book.py (B4), its own card.
- Options: call a line the broker cannot define and a line with no bar both untradeable (rejected: a silent market is a real fault); only the undefined line is exempt from MISSED (chosen).

### 2026-11-29 — the thin-gain flag takes its gain from `orders.expected_gain` (#2591)
- Options: a gain field on Decision (invents a forecast no rule makes); the line's mean daily move, already on main (chosen). strategy.py untouched. TRD-10: it flags and still sends.

### 2026-11-29 — his three trend rules head the zoo (money-zoo-his-trend)
- The daily zoo gives a line to the first rule that buys it. Options: add them last (they would get only lines 23 earlier rules left, maybe none on Monday); first (chosen: he asked for them to trade Monday). One share, one switch, as every zoo rule.
- money-epon-room blocked again, 29 Nov: with the seven files gone, `tests/unit/test_lab_published_wiring.py` fails (it reads `rulebook.eponymous()`, Python rules only), a file outside the claim. Nothing landed. Remains: that test compares against `rulebook.specs()`, then redo the deletion.

### 2026-11-29 — SimCity `never_refreshed` joins simcity_incidents.py (#2607)
Options: A, add a sibling to the existing stale scenario in `desk/simcity_incidents.py` (chosen); B, change `desk/incidents/stale.py` (outside the claim). Why A: stale.py covers only a venue a session short, not one with no record at all (24 Nov desk-day, "AAPL: no US bars ... never refreshed"). Red proof is by masking the door's refusal, not by checking out the 24 Nov revision, since the desk already refuses rightly. Non-blocking review notes: the scenario's fresh records are unread (the bare venue is hit first); its body nearly repeats stale.py, so one helper could serve both.

### 2026-11-29 — SimCity `slow_reason`: red by swapping the TimeoutError name (#2659)
Options: edit product code inside the test, or make the module's `TimeoutError` name another class (chosen). Why: it removes the round's handling in the test and touches no product code.

### 2026-12-01 — trend and market filters refuse a new buy (R-RUNNER-544, #2728, #2732)
- A line or index with under 200 closes, or an index absent from the archive, is not judged and does not refuse. Options: refuse (breaks every young line and the short test archives) or not judge (chosen, his "this is all paper"). Blocker GATE, no new one; the filter runs before `_buy`'s own refusals, so a held line under its average shows the trend words. #2732 passes the zoo's daily buys through the same `desk.trend.refusal`; intraday zoo buys remain.

### 2026-12-01 — the Broker interface names a stop's side (money-side-protocol step 1, #2738)
- Took the largest safe step: the Protocol gains `restop(..., zoo=False)` and `cancel_stop(..., zoo=False)`; `desk/restop.py` keeps the desk's side until paper-zoo-stop-rests lands (option rejected: switching it now, red on paper, pattern 20). R-RUNNER-576 was already met (#2563).

### 2026-12-01 — rounds hand the day live prices; zoo-own-side's claim gap (#2735)
- `rounds._round` passes each line's latest five-minute close as `live=` (R-MONEY-74 step 1). zoo-own-side's files lie outside this claim, so it is left to its own card (recommended option, runner ops ruling).

### 2026-12-01 — SimCity lives the shut-market rehearsal wait (R-RUNNER-442, #2733)
- Options: rewind to the 22 Nov revision (heavy, needs a second checkout) or remove the handling in the test and see it red (chosen), lived against main's 3 s shut wait.

### 2026-12-01 — the day's record leaves conformance's shares out (money-day-beside, #2767)
- The conformance folder name is taken from `desk.clearance.BESIDE` in day.py (option rejected: a copy in book.py; clearance imports book and holds the one constant).

### 2026-12-03 - SimCity's gap promises judged by the book's own rules (#2788, #2790, #2799)
- #2799: "a gap down to the low leaves a stop's loss inside the gap limit" judged a line held from before the gap by the close before it against its old buy price. Options: change the desk's stop, or the promise's judging. Chose the promise: STP-10 already measures against the buy price; now `_past_the_limit` judges each held line as the book does.
- #2790: "an order cancelled unfilled is named that day" broke in worlds 5, 9, 16, 19, 22, 23 on the fixture: the desk named each order, but under the gate's blocker and, for a re-send, under `-r1`. Options: list a gate-refused retry under the broker's blocker (desk change), or fix the incident to read every blocker and both ids. Chose the incident: the promise is "named that day", and his standing ruling is "always go with recommended".
- #2788: no decision beyond the plan; SimCity's gap scenario now promises a stop sold past the loss limit halts buying and the same sale inside it does not.
- #2710: money-epon-room stopped, not worked around: editing RUNGS's `test_lab_published_wiring.py` is outside the claim (pattern 21). The blocker was cleared by RUNGS in #2798.

### 2026-12-03 - SimCity's rehearsal-timeout scenario raises a plain TimeoutError (R-RUNNER-443, #2825)
- Options: a fake socket for `paper.dial` (rejected: heavier, no network in tests); a plain `TimeoutError` raised at step one of the real `command._live` loop (chosen). Why: the promise is that the rehearsal names the failed step and runs the next, which the plain error proves.

### 2026-12-03 - when the watch's park comes off (money-emergency-parks, #2836)
- Options: (a) the next UTC day (first built); (b) once the line is read to have ended a day of its own clear of an emergency, as `emergency.Response.PARK` tells him; (c) an expiry column read by `desk/day_send.py`, outside the claim. Took (b). Under (a) a line closing 30% down was buyable at the next open, and nothing parked it again because the next fall is measured from that low close. An unread end keeps the park (unread is never calm); a thin line with no bar in its last five minutes stays parked, the safe side, and his own row can still be deleted by hand.

### 2026-12-03 - the fixed plan kept, the London fee proved (money-fees-measured, #2829)
- Options: keep IBKR's fixed plan, which the 47 London fills of 3 Dec prove FEES["LSE"] prices exactly (3.00 GBP each; recommended; the zoo is a machinery test); or ask IBKR for the tiered plan (spending, his alone, default no). Kept. FEES unchanged, its comment names the measurement, a test pins five measured fills. Not measured: a US fill, the 0.05% above 6,000 pounds. Full record in docs/DECISIONS.md. Found, not fixed: a London line quoted in dollars is charged the minimum as 3 of its currency (R-MONEY-84).

### 2026-12-03 - the ledger must keep the fill's time (money-slippage-at-the-fill, part, #2898)
- Options: (a) guess the moment from the day; (b) the ledger keeps each fill's time and lab.slippage reads the five-minute bar at it. Chosen (b); charges unchanged until that figure is read (R-MONEY-85 to PAPER). Full record in docs/DECISIONS.md.

### 2026-12-03 - one gate over every rule's hold limit (money-hold-limits, STP-11, #2931)
- Options: (A) one gate over the whole registry, taken; (B) per-file tests again (more lines, unit tests are at the balance cap). Zweig's 230 sessions is the lone limit; all others sell on signal or stop (his 21 Nov ruling); no behaviour change, no golden day moves. The Donchian fade's 20-session hold waits on its catalogue spec (R-MONEY-62).

### 2026-12-04 - the day's record keeps the desk's and the zoo's profit apart (money-zoo-costs-apart, O209, #2896, #2953)
- #2896: the record carried one zoo column; blind reviews found a go-flat sale leaving a phantom zoo holding (a sale now answers to the owner of the shares it closes, FIFO), a shared sale charging the zoo a whole minimum fee (now priced by shares), and a withheld day counting zoo trips twice (now counts nothing for the zoo).
- #2953 options: (1) a third INCUBATION side, or two sides (desk incl. INCUBATE, zoo). Taken two: incubation.py and orders.py are outside the claim, and counting incubation on the desk is the conservative side for the limit (his "always go with recommended"). (2) Record only the zoo's part and derive the desk's as whole minus zoo, or record both. Taken both (columns own, zoo, own_worth, zoo_worth), so a zoo-only refused close cannot withhold the desk's loss (the BLOCK of #2819). (3) A side whose opening cannot be priced is None, withheld and carried by its next record, rather than stopping the day.
- The side is typed (`book.Side`) and decided once in `book.holders`: a buy that opens a line sets it; sales and adopted shares follow the holder. The 200-pound limit is not raised. Old record files migrate by blank columns; `_zoo_made` serves them until the week rolls.

### 2026-12-04 - SimCity pins conformance-us's "no plain line" stop (R-RUNNER-585, #2942)
- Options: (a) change conformance to say "nothing done" when no line is plain; (b) pin the existing handling, a named row in the soak's ledger. Taken (b): (a) is a behaviour change in desk/conformance*.py, outside the claim, and the fault staying visible in the streak is right when the whole market has no line. The scenario NO_LINE is red with the ledger write removed, green with it.

### 2026-12-04 - `_stand_down` stays until every collecting path judges gaps (#2971)
- Options for `book._compare`: (a) make lines and settings required on `collect` and thread them through `reconcile` and its callers (files outside the claim); (b) keep `_stand_down`'s loop. Taken (b) for now: deleting it before every path judges would leave a gapped sale unjudged. Owed: the named check, and PAPER's `conformance_parts` passing lines, settings and tell (R-MONEY-86).

### 2026-12-04 - incubation is its own side of the book (money-incubation-side, #2978, #2997)
- Options for where INC lives: `desk/book.py`, re-exported from `desk/incubation.py` (taken: the book cannot import incubation without a cycle), or `orders.py` (outside the claim).
- Options for incubation's loss limit: zero standing (rejected by blind review: a gate that cannot fail); the desk's standing (spends the desk's loss); its own closed trips' loss on the last closing day this week and the week's (taken). Open marks are not counted: exposure is bounded by two 250-pound positions under stops. #2978 first kept the desk's loss standing, the stricter option, until the record carried an inc part; #2997 gave inc its own standing.
- The record's columns stay own and zoo: incubation pounds sit in the day record's whole-book profit only (B6, never evidence). The inc profit part in `day_money` waits (R-MONEY-87).

### 2026-12-04 - the zoo-side's third column not built (money-zoo-costs-apart, #2987)
- Options: a third typed side with its own record column, or incubation on the desk's side. Taken the desk's then, the fail-safe (the limit counts it in the desk's loss, never lowering it), on his 13 Nov "always go with recommended"; #2997 later made incubation its own side, so this is settled.

### 2026-12-04 - the zoo's stops: measure, then hold the build (money-zoo-stops, #2999)
- Options: build ATR and chandelier stops now (a), or land the measure and hold (b). Taken (b), his "always go with recommended"; the evidence is in DECISIONS (66 exits by the rule's own sale, 0 by a stop). The zoo-own-side box (desk/broker.py, paper.py) is unchanged.

### 2026-12-04 - a gapped line is left out of a conformance plan (R-RUNNER-589, #2976)
- Options: a scenario red on the 3 Dec code, or red with the handling removed. Taken the latter, as the request directs: main already refuses a line under the stop of its close, and the scenario is red with `orders._above_stop` removed.

### 2026-12-04 - a monthly line is a lone bar a month, 20+ days apart (money-faber-month-end, #3040)
- Options: read the line's declared cadence (the rule's interface lacks it), or recognise a monthly line point-in-time as a lone bar in its month with a gap of 20+ days from the previous bar. Taken the latter: no interface change. A daily series with a 20+ day hole after a one-bar month would be misread; judged negligible. Nit: a holed daily line's first bar back is judged tentatively as a month-end.

### 2026-12-04 - the Donchian rules derive from a non-book `_Channel` (money-copied-bodies, #3042)
- Options: inherit the book rule `_Breakout`; composition; a private template. Taken the template: the first review showed inheriting the book rule made the fit rung skip breakout_20_10 and shrank the fade's tape key.
- The eponymous_breakouts pair is the kept original; its copy is lab/block_box.py (RUNGS, R-MONEY-88). Tape keys of rules reaching desk/strategy.py change once, so held tapes recompute.

### 2026-12-04 - the zoo's per-rule stop: record the order, land each step in its own card (money-zoo-stops, #3067)
- Options: (a) all in one PR; (b) hold; (c) record the order and land each step in its own card. Taken (c), his "always go with recommended": (a) breaks the ten-minute card and mixes restructuring with behaviour.
- Order: side-aware `restop.move` (the broker already moves one side's stop; `restop.move` never passes the side), then `Order` carrying the rule's level, then each rule in `desk/intraday.py` declaring one. Still behind money-fees-measured.

### 2026-12-04 - small calls from seven landed cards (#3076, #3080, #3079, #3093, #3095, #3096)
- Deep line (#3076): a weekday Breaks line says "not due", since the box asks for breaks on a weekend only; always "not built" was rejected as misleading.
- Unreconciled limit (#3080): 5% of lived days (options 1%, 5%, 10%); the planted 10% must be red and the measured 29% is far over. His "always go with recommended".
- Restop (#3079): `zoo` is passed only for zoo buys; always passing it breaks test_rounds_restop outside the claim.
- Fall from the high (#3093): the refusal is "at or past" 15% (his "at most 15% below the high"). For the golden: re-pin it with the reason (recommended, the plain effect of his ruling) or exempt the backtest (refused: B2 one engine). The old 1,500 pound PEAK_FALL stays as an early warning until step 2 retires it.
- US index (#3095): trend.py left unchanged since it already has no LINES dependency; deriving INDEX from REFERENCE would add code and change nothing.
- Zoo per-rule stop step 4 (#3096): held, option (c), over (a) threading a fall through all ten `stop_under` callers and (b) storing it beside book.levels. Next: one card naming the ten callers.

### 2026-12-04 - orders.size takes a zoo rule's stop level, never loosening (money-zoo-stops step 3, #3106)
- Options: refuse a level looser than the 10% floor; ignore it; or let it win. Taken: ignore it, so the stop rests at the tighter of the level and the floor (B6: no stop is loosened). A level at or below 0, or at or above the price, raises ValueError (a first review found both; the emergency now judges the stop carried).
- The ruling on the zoo's own side was taken as no code needed: side-aware restop.move is already on main (#3079), so the claim gap in desk/broker.py and paper.py is met. His standing "always go with recommended".
- Open: whether a bad level should be a per-line refusal rather than ValueError is decided when a caller passes one.

### 2026-12-04 - an unpriced line is a named Fault under UNREAD, not a new blocker (money-one-line-fault, #3136)
- Options: a new Blocker (needs desk/halt.py, outside the claim); list it as Blocker.UNREAD, "a line not read" (no new file). Taken: UNREAD. The fault is a typed `day.Fault(symbol, why)`, named once on the morning's list, and every other line trades.
- Not blind-reviewed (desk/day.py is outside the review list); the box asks for an Opus review, left for the next step.

### 2026-12-04 - the 15% halt has no release but his own (money-drawdown-stop, #3130)
- The gate sits in orders.py `_within_standing`, the one pre-trade gate. The alert reads the gate's limit; the fixed 1,500 pounds is retired.
- A first blind review found no release once the book is flat. Options: a window on the high (tried; a slow bleed of 24 pounds a record still bought at 60% down); a reset when flat (frees a book still falling); the halt stays until he lifts it (chosen: safe, his words give no reset). The alert says so.
- Golden re-pinned with its reason in docs/DECISIONS.md: fills 68 to 30, trips 34 to 15, profit 1204.66 to 294.30, costs 368.55 to 168.08. test_simcity's flat-work run uses peak_fall=1 so it still measures work per day.

### 2026-12-04 - one-line prices incident lands unregistered (money-incident-one-line-prices, #3159)
- Options: (A) land the module and test unregistered, the largest green step (taken); (B) register it and lower EVENTFUL in desk/simcity.py or change a seed (refused: outside the claim, a relabel is forbidden).
- Why: registering with the 13 drawn leaves four scenarios "never happened" in the 14-month world (seed 7, one in EVENTFUL=8 mornings). Asked as R-MONEY-89.

### 2026-12-05 - the zoo's daily buy rests 2 ATR(14), the 10% a floor (money-zoo-stops step 4, #3190)
- Options: (a) change `stop_under` for all callers; (b) a zoo-only `orders.zoo_level` whose floor is `stop_under`. Taken (b), his 3 Dec "correlate to ATR instead of blind 10%?" and coordinator 579: the RUNGS stop study never moves.
- A first blind review blocked on a misreading (book._place writes order.stop to stops.csv at send, so restop keeps the zoo level on its first call); the test now runs from the send. Final review APPROVE.
- Open: the five-minute rules' own span and session flat; the chandelier (money-stop-ratchet).

### 2026-12-05 - world 6's gap-through not guessed at (money-simcity-gap-stops, #3196)
- Options: (a) guess a fix for "a gap through a stop sells at the open below it"; (b) pin the half that reproduces and record the rest. Taken (b) under A2 and A8: 20 fixture worlds broke nothing, so the cause is unproven. Next: reproduce on the deep run's 14-month market.

### 2026-12-05 - the desk's one ATR lives in orders; zoo-own-side stays with runner ops (money-atr-home, #3235)
- Options: (a) widen this card to desk/broker.py, test_broker*, desk/paper.py for the standing zoo-own-side ruling; (b) leave it, as it is runner ops' claim gap. Taken (b), his "always go with recommended": outside the claim, nothing edited.
- `orders.atr` is the one body; `zoo_level` reads it (no copy). The lab study's atr folds onto it in rungs-stop-rules-desk-atr.
- Non-blocking review note: a window of 0 fails with a Decimal error, not a named refusal; the only caller passes 14.

### 2026-12-05 - one line's bad price is a third drawn night, registration held (money-incident-one-line-prices, #3230)
- Options: (a) register it in incidents.DRAWN at EVENTFUL 8, 7 or 6 (R-MONEY-89 asks 6/7); (b) keep it unregistered, EVENTFUL 8. Taken (b): every registration turned a desk.book promise test red and 6 or 7 turned four seeded tests in tests/unit/test_simcity.py red, a file outside the claim.
- desk/day.py's per-line Fault for a bad price (`_priced`) was already on main, so no change there. Review BLOCK fixed: the hurt line must have a bar dated the day itself, so a price is never planted on another bar; the test's red half makes the desk trade a bad price and asserts NO_PRICE broken. The money-epon-room box stays held on R-MONEY-77.

### 2026-12-05 - no registration on a red tree (money-incident-one-line-prices, #3256)
- Options: (a) re-pin the four seeded tests in the same change (needs tests/unit/test_simcity.py in the claim); (b) place the night outside the sampled list. Neither taken: A8, two attempts and stop; the manifest line says three nights and the box stays open. Next: a card whose claim adds that test file.

### 2026-12-05 - a position above its stop counts zero open risk (money-heat-cap, #3278)
- Options: (a) net a locked-in gain off the book's open risk, so it makes room for others; (b) floor each holding's risk at zero, and the entry's own too. Taken (b): a gain on one line is not a loss limit on another, and the safe error is a refusal. Blind review's block answered: the entry's own negative risk no longer makes room; each floor is pinned by inputs it alone decides.

### 2026-12-05 - EVENTFUL stays 8 (money-incident-one-line-prices, #3298)
- Options: (a) lower to 7, keeping each event's share; (b) leave it at 8. At 7 the full world test went red in world 7 on "a gap through a stop sells at the open below it", the known bug of money-simcity-gap-stops. Taken (b); lowering waits for that fix (landed #3293).

### 2026-12-05 - gap-through scenario picks only lines with a bar (money-simcity-gap-stops, #3293)
- Options: (a) a special case per world (refused, A2); (b) fix the scenario's choice of stop: the first resting stop's line had no bar on a bank holiday, so no open to gap under. Taken (b): `_trading` picks stops of lines with a bar that day.

### 2026-12-05 - the zoo's stop level is passed by bar_rounds._order, never sized twice (#3303); thirds trigger on the prior close, fill at the next open (money-take-profit-thirds, #3313)
- Options: (a) in-session high at the 1R/2R level; (b) prior close, market sale at the next open. Taken (b): the engine fills market sales at the open, no look-ahead. Wiring withheld rather than re-pinning the golden run (30 to 54 fills) outside the claim (A8).

### 2026-12-05 - his release lifts the fall halt as a one-date file (money-fall-release, #3325)
- Options: (a) a halt-ledger entry (needs halt.py, outside the claim); (b) a settings field (needs a deploy to lift); (c) a one-date file `fall_release.txt` in the records folder. Taken (c): he can write it with no deploy (his standing ruling 13 Nov, "please always go with recommended"). The date is read stripped, a bad date raises naming the file, a release dated after the day lifts nothing (no look-ahead). The zoo's standing keeps a fall of 0. Remains: reading the live fall (about 966 of 1,500) before the first trading day; wiring into halt.py is optional.

### 2026-12-05 - one line's order fault is chosen by its symbol, registration held back (money-incident-one-line-orders, #3332)
- Options for the night: (a) keyed by date (never met a buy, rounds buy on very few dates); (b) three buys faulted on one night; (c) chosen by the faulted line's symbol (crc32). Taken (c). A suspended order is cancelled by the broker at once (a day order lapsing). Registration in incidents.DRAWN is held back rather than tuning seeds or the test's event slice (a special case, A2): registering reshuffles the draw and world 3's sound night breaks on one_line_prices ("no USD rate kept for 2024-11-11"). Box stays open.

### 2026-12-05 - a missing rate is named per line, never a stopped day (money-no-rate-held)
- His 5 Dec "fix this at root"; O302; pattern 20: a HELD dollar line on SimCity's no-rate night raised in `day_money.exposure`, then `day_money.worth` ("a missing rate still stops the day"), killing worlds 2 and 10. Options: (a) the last kept rate (a default: refused, A2); (b) leave it out of the totals (understates risk: refused); (c) its market's exposure is a typed `risk.Unrated`, a buy there refused by name, the zoo's total alike; the record names the line (`NO_RATE_OWED`) and withholds that day's profit and heat. Taken (c). Check: tests/unit/test_day.py::test_a_held_line_with_no_rate_refuses_only_the_buys_its_market_cannot_count.

### 2026-12-08 - held back: money-epon-room (waits on R-MONEY-77), zoo-own-side (the Broker's side methods first, paper.py outside the wall, pattern 21; lifted 9 Dec); the event-day gate blocked (money-no-entry-into-event)
- money-no-entry-into-event, restored from its 8 Dec 00:44 branch: a buy entering on its venue's decision day is refused naming it; a buy with no session, or in a year the calendar lacks (now 2023, since 2027 landed), is refused by name, never passed. Options for an unknown year: (a) let it through (a silent default, A2: refused); (b) refuse the buy. Taken (b). Its blind review blocked the card's own day: a daily buy is dated its signal's day and enters the next session, so `order.session` let a buy decided on 8 Dec enter on FOMC 9 Dec and refused one decided on 9 Dec entering on plain 10 Dec. Options: (a) judge both days (refuses plain days: refused); (b) the wall clock in the gate (pure core, and SimCity's days: refused); (c) `risk.Standing.session`, the session the book stands at, set by `day_parts.standing` and `incubation.standing`, the day a buy sent under it enters. Taken (c). Blind review APPROVE f0efc7e7. BLOCKED all the same, nothing landed: SimCity lives every session of the archive after the yardstick's first (2019 on) and its test markets trade 2020-21, years `venues.events` raises for, so every buy there is refused (`test_a_days_work_does_not_grow...`: 0 trips in 329 days); the golden run moves by its event days (-95.63 to -98.60). Options: (a) an unknown year passes as eventless (a silent default, A2: refused); (b) re-date SimCity's test markets (the nightly run on the real archive would still trade nothing before 2024: refused); (c) DATA's desk/venues.py and tests/unit/test_venues.py name every year's FOMC and BoE days from 2019 to 2023, then this lands with the golden re-pinned. Taken (c); the work waits on branch lane/money-1208-004204-s4.

### 2026-12-09 - the zoo buys beside the desk; each side reads its own holder, opening day and shares (zoo-own-side)
- 'Held already' for a zoo buy reads the zoo's own shares. Then every reader of a line's last buyer (`day_send._holders`, the day's and the intraday round's holders, the rules' opened day, incubation.held) every rule's sale (`day._orders`, `bar_rounds`, incubation) and the stop mover (`restop._newest`, each side's newest buy: its trail and thirds) read their own side (`book.own`), or the desk's rule would lose its line to the zoo's later buy and its sale sell the zoo's share (shown by the check: 11 sold of the desk's 10). Options: (a) flip the refusal alone (the desk's sale sells the zoo's share: refused); (b) every side's reading apart, one door. Taken (b). A desk rule's buy of a line the desk holds never makes the zoo yield (blind review: the buy is refused as held, the zoo's sale wasted; zoo-own-side-sale's yield row flipped to it); a line both the zoo and the incubation hold yields the zoo's share alone. `test_a_zoo_buy_of_a_line_the_desk_holds_stays_refused_until_shares_have_owners` is removed: it pinned the refusal only until this box. Check: tests/unit/test_day_zoo.py::test_a_zoo_buy_of_a_line_the_desk_holds_is_judged_on_the_zoos_own_holding.

### 2026-12-09 - the desk reads the strategies the ladder killed (money-rounds-read-killed)
- `rounds._trade` hands `day.trade` the names of `KILLED` (`rounds.KILLED_ON`, one strategy a line, beside INCUBATE; lab.promotion writes it and may import desk, so the name has one home). No file: none killed. A file it cannot read, or a line of two words: told by name each round, and the day's buys go on with none held back. A name no rule of the desk's bears (`incubation.rules`, as INCUBATE's) is told by name and the rest still held back (blind review: a misspelt name kept a killed rule buying unseen). Found, not fixed: `killed` bars only the desk's own buys; an INC line of a killed rule still buys. Options: (a) every strategy held back (a file locked mid-write, pattern 19, would stop every buy of the day: pattern 20 refuses it); (b) the day goes on, told (the kill is paper research discipline, his message names it at once). Taken (b), his 13 Nov "always go with recommended". Check: tests/unit/test_rounds_killed.py::test_a_round_hands_the_day_the_strategies_the_killed_file_names.
### 2026-12-10 - a US crash after London shuts halts buying (money-watch-us-after-london)
- While London is shut and New York trades, `watch._raised` reads New York's index line (`trend.INDEX["US"]`, SPY, when the look is given its daily bars) at every ended bar of its session through `_grave`. Its fall is judged as the market's (`emergency.Fall.market`), on the yardstick's crash and black-swan numbers: those were set on the S&P 500 in pounds, not New York's own series. Options: (a) SPY's own numbers (not measured: a study, no card); (b) the yardstick's numbers, an S&P 500 fall of 4% is one in dollars too; (c) SPY judged as one line (a 10% emergency: no crash ever halts). Taken (b), his 13 Nov "always go with recommended". Go flat still needs the yardstick read twice; SPY is no longer parked as one line's emergency. London's day, ended clear before the US fell, lifts nothing while SPY raises (else the halt was lifted and called again every five minutes). Found, not fixed (blind review, APPROVE d123d0d1): the US halt's own lift; once New York shuts, London's last clear end, from before the fall, lifts it at the next look; and an unread SPY after London shuts (absent, stale, closes not whole) is told to no one, `Look.blind` reads the yardstick alone. Check: tests/unit/test_watch.py::test_a_us_crash_read_after_london_shuts_halts_buying.
### 2026-12-10 - money-short-buyback restored onto main (its first run BLOCKED on PAPER's clearance caller)
- Restored the 8 Dec kept branch onto main (both PAPER boxes landed: #3930, #4268) and added its third finding: `book_fills._hold` lets a buy first repay a side held below none, so the zoo's -1 is credited back (test: no side left apart). Fast check green but for this lint fix; units green. Blind review BLOCK on 21445a78: (1) MONEY, `book_fills.round_trips` books the buy-back as a fresh open lot (the short's loss never a trip; later trips shifted); (2) PAPER, `desk/clearance.py` `check` still hands `differences` `book.positions` (long only), so #4268's signed compare never sees the ledger's -1 and `require` refuses the buy-back on the real account (read, confirmed); (3) MONEY, `desk/simcity_fills.py` replays a buyback fill as a rule with no decision (a Mismatch for good). Options: (a) edit clearance.py from MONEY (outside the wall, pattern 21: refused); (b) land the Pretend-only path (proven on the pretend broker alone, a partial landing: refused); (c) hold for PAPER's caller fix, then land with (1) and (3) in MONEY's files. Taken (c); the work waits on branch lane/money-1210-034433-s2.
- Landed (10 Dec, second restore): PAPER's caller fix is on main (#4372, `clearance.check` hands every line's signed shares), so (2) is met; (1) and (3) are fixed in MONEY's files. (1) `book_fills.round_trips` keeps shares sold past every buy as a short lot, and a later buy closes it oldest first: the buy-back's trip is the short's sale, and no fresh long lot shifts later trips. (3) `simcity_fills.replay` replays a buy-back (`orders.BUYBACK`, the one name of the strategy) as a buy that must leave its line flat, a Mismatch of its size otherwise, never 'no decision'. Options for (3): skip it as a stranger (unreplayed, a desk order with no check); a rule of its own in `strategy` (a second path beside `day._buy_back`); its one invariant, flat after it (taken). Check: tests/unit/test_day.py::test_a_line_found_short_is_bought_back_once_through_the_risk_gate (its trip and replay asserts seen red first).
### 2026-12-11 - the send path refuses a desk buy past 3% open risk; the golden re-pinned (money-heat-cap)
- `book.send` hands the gate each desk line's pounds at risk (`book_parts2.at_risk`: shares x buy price less its kept stop, at the buy's own rate; `rest` keeps the stop and rate as the order goes); the zoo's and incubation's buys, sales and buy-backs meet no cap. Golden re-pinned (310, 52, 31, -98.60, 330.23, 783.73) to (310, 63, 39, 1316.58, 377.58, 783.73): with 3% open risk held, the Feb-Jun 2025 fall left 8 losers, under the fall halt (fewer stopped-out buys, so more days traded); a plain change of what the desk buys, not a measuring change. Found, not fixed: unfilled working buys are not counted; a desk line with no kept stop counts its whole value; simcity_fills replays the gate without at_risk. Check: tests/unit/test_book.py::test_a_buy_past_three_percent_open_risk_never_reaches_the_broker.
### 2026-12-12 - a round whose index line has no fresh bars buys nothing, naming it (money-trend-index-absent)
- The round hands its buyers the index as empty when `_fit` left it out (`rounds._market`); `trend.refusal` refuses the buy naming the index; sells and stops go on. Reverses R-MONEY-83 (every buy passes with no index). Options: refuse inside `trend.refusal` on a missing key (broke about 90 day.trade tests); the round decides (taken, his 26 Nov ruling). Found, not fixed: intraday rounds (`bar_rounds._order`) still read a parked index on its stale bars. Check: tests/unit/test_rounds_index.py::test_a_round_with_its_index_line_parked_refuses_its_buys_naming_the_index_and_still_sells.
- 12 Dec money-quoted-spread-intraday (`orders.charges(quoted=True)`): `orders_parts.QUOTED` holds seven lines' half spreads; True charges it as spread and again as slippage (a stop's three times), no leverage multiplier on top (the figure is the share's own quote), a line without one refused by name. Nothing asks for it yet, so daily verdicts and the golden stay. Options: keep the leverage multiplier (double-counts a quoted leveraged share); a daily-charge fallback for a missing line (banned, A2). Check: tests/unit/test_orders.py::test_an_intraday_trade_pays_its_lines_own_quoted_spread_and_a_line_without_one_is_refused.
- money-stop-locks-the-gain (STP-03): a desk buy's stop also takes the level holding half the open gain once the last close (after its entry) is 5% over the buy, three quarters at 10%, never lowered (`restop.locked`, marked `-trail`). Golden re-pinned (310, 63, 39, 1316.58, 377.58, 783.73) to (310, 65, 40, 1407.12, 375.38, 783.73): the locked stops sell two more holdings out on a fall, a plain change of what the desk keeps, not evidence of an edge. Check: tests/unit/test_restop.py::test_a_stop_locks_half_the_gain_at_five_per_cent_up_and_three_quarters_at_ten_and_never_falls.
- money-trend-in-the-one-refusal (13 Dec): `day_send.refusal` asks, in one order, the ISA and retail gates, the hand park, 'held already', then `trend.refusal` on the line's bars and the bars by symbol; the daily round, the zoo, the incubation and the five-minute round each ask it once and drop their own ask. Options: filters first (the old daily order: a line under its average was told 'closed under its average' even when held); hand gates first (taken, the card's order: the answer names the first true cause). Sells and stops never pass here; no check dropped. Check: tests/unit/test_day_send.py::test_the_one_refusal_refuses_a_buy_against_the_trend_or_market_filter.
- 18 Dec money-gate-refuses-a-price-far-from-market: refused only when the sized price is over a tenth ABOVE the broker's latest; a live price above it stays allowed (size counts the dearer, R-RUNNER-535). Options: two-sided (breaks that gap-up rule). Taken: one-sided.

### 2026-12-19 - each buy sent keeps how its size was worked out (money-order-size-breakdown-kept)
- `book_parts2.keep_size` writes a buy's shares, price, rate, stop, cost and pounds at risk to `sizes.csv` as it goes to the broker, one row an order id; an id sent again after never arriving has its row replaced by the figures that went. Buys only: a sale's shares are the book's, never sized from price and stop. Options: keep the first figures (stale after a resend); write after the answer (lost if the desk dies mid-send). Check: tests/unit/test_book.py::test_each_order_sent_keeps_once_how_its_size_came_to_be.

### 2026-12-19 - last week's blocked signals are told on a week's first trading day (money-weekly-blocked-signals-told)
- A "rule" here is the blocker that stopped the signal (row 252 asks how tight the guard rails are), so a missing price (UNREAD) is counted apart from a risk limit (GATE); a signal partly filled is not counted as stopped. Options: count by strategy (says which signals, not which guard rail); count partial fills too (mixes trimmed with stopped). Counted once a morning, so one signal stopped on two mornings counts twice. Told only, nothing loosened. Check: tests/unit/test_day_told.py::test_the_weeks_blocked_signals_are_told_by_the_rule_that_stopped_them.
- money-five-buys-no-added-trend-gate (22 Dec, his 18 Dec): the five's buys pass no index or 200-day gate their rules do not name; the zoo keeps both. Golden re-pinned (310, 65, 40, 1407.12, 375.38, 783.73) to (310, 68, 42, 1217.04, 394.21, 783.73): the five now buy under a falling index, three fills and two round trips more, less profit and more costs on the fixture's fall; a plain change of what the desk does, not evidence of an edge. Check: tests/unit/test_trend.py::test_a_buy_by_the_five_under_a_falling_index_is_sent.
- money-simcity-trails-on-a-rule-outside-the-five (28 Dec): the fill tests' months trade the five's
  rules under names outside the five (`twin_<rule>`), so their trail and thirds are lived on
  holdings no change to the five's own exits touches. Options: the wiring rule `ema_9_21` alone (it
  never holds three lines at once and moves L04's trailed buy, so two tests would need weakening or
  re-pinning); new rules written for the test (more code than the change). Scene 7 and the nightly
  worlds still trade the five: they run in child processes or share the golden run, a step of their
  own. Check: tests/unit/test_simcity_fills.py::test_a_trailed_world_trails_a_rule_outside_the_five.

### 2026-12-28 - the weekly line tells the gate's stopped signals limit by limit (money-weekly-line-says-what-each-limit-saved-or-cost)
- A limit is the refusal's words without the order's name, its line's symbol and its numbers (a number naming a thing, as 200-day, stays). A mean of exactly nothing gets neither word. The gate's one mean over all limits is gone, its count stays. Options: keep the line's symbol (one limit then splits by line). Told only, no limit moves. Check: tests/unit/test_day_told_each_limit.py::test_each_limits_stopped_signals_are_told_apart_with_what_they_saved_or_cost.
- 29 Dec, RB-943: world files. Options: all of `desk/`, or SimCity's own that deal, live, plant. Taken: the second, and all of `desk/incidents/`; the census only measures, so is left out.

### 2026-12-29 - the night's measure says what each strategy and line earned (RB-1141)
- A trade belongs to the strategy of its buy order; every side of the book is counted (desk, zoo, incubation). Options: the desk's own side only (leaves most closed trades unsaid). A fill owed its day's rate is named as left out. Check: tests/unit/test_lab_slippage_earned.py.
- 29 Dec, RB-903: 3, 8, 14, 16, 18 counted as lived. Options: also a part mocked, half a fault or a look-alike; taken: none. Check: tests/unit/test_rehearse_december.py.
- 29 Dec, RB-666 desk mark: all of desk/, not only world files. tests/unit/test_simcity_night_beside_which.py

### 2026-12-29 - buys too small for their costs (RB-1143): tests/unit/test_day_told_small_buys.py
- Part fill: shares filled (not ordered). Line gone from the archive: counted, said not judged.

### 2026-12-29 - the night's measure says what each stop sale cost (RB-794)
- A stop should get its kept level, or the day's first saved price if lower and bought earlier. One stop's parts in a day are one sale, at their mean price by shares. The incubation's sales are counted with the machinery test's, as unjudged rules (options: a third count; with the desk's own). A sale with no recorded buy waits, its night held unknown. Told only. Check: tests/unit/test_lab_stop_cost.py::test_the_nightly_command_measures_each_stop_sale_against_its_level_or_a_lower_open.
- RB-1147, a take-profit needs a named price (29 Dec). A kept count with none is worked out again from the price now and the bars since the buy (after a later buy, the price now alone), and a sale it rested on is withdrawn in words (options: withdraw silently; keep it). With no plan read it cannot be told, so it waits for one. Check: tests/unit/test_t212_one_reached.py. The shares it was reckoned on are kept, so a level proved again never asks for a third he has sold already (options: ask again; forget the sale).
- RB-1148 `t212_watch COMPARE`: take-profits at their level; each mean beside the middle holding. Options: the mean alone (a few holdings of a tiny R move it). Neither way is shown better yet.
- BALANCED twins: trials pass; room from unused re-exports (else: a higher ceiling, his).
### 2026-12-30 - the day's buys ask the restart rule after a big fall (RB-1014, money-days-buys-ask-the-restart-rule-in-either-market)
- The S&P 500 is SPY where a round has it fresh with 200 closes, else VUAG (options: refuse every London buy; taken: the pound fund). A stale or short fund is not read; neither read refuses.
- One fall lasts until the book is back at its highest or clear of the limit for the whole wait, when buying may have begun again (options: a new fall at each dip past the limit; a new high alone). Its cause serves if dated on a day of it.
- The rule ends when one of the five buys after the wait, for that buy passed it (options: end it at a new high, which could skip the wait, the index or the cause; hold for ever, a standing index filter).
- Twenty days are whole London sessions: today's own is not counted (options: count it, a day less). Found: a London round made again is handed neither fund, so its buy is refused (rounds.py).
- 1 January 2027: the four-line holding's two buyers, the daily buy and the month-end top-up, ask the same rule, read once a round from its saved bars (options: its caller hands it in; taken: worked out inside, the caller untouched). Its own buys never end the rule: only one of the five's does. Each buy tells its close's age in missed sessions of its venue (`day_parts.closed_age`, RB-789).
- His `fall_release.txt` ends the restart rule too (no wait, index or cause asked): his word outranks it (options: ask the rule after his release as well). A cause that cannot be read refuses the buys in words, never stops the day: sales and stops go on.
- 1 January 2027, a past session's record owed: every buy that asks the rule is refused, the sessions named, until the record is made; his release does not lift it, for it speaks of a fall that is known (options: refuse only after a fall, which an unmade record hides; make the record before the round, which reorders the step). Either market's sessions count, from the last record or the ledger's first fill (`day_parts.recorded_to`, read by the making of a record too); today's is not owed. After a late start the round before the record buys nothing; the four lines buy in a round after it. Check: tests/unit/test_day_parts_unrecorded.py.
- 1 January 2027, a second big fall inside twelve months (RB-1014, RB-1162): he signs by `fall_signed.txt` in the records folder, one ISO date on or after the later fall and not after today; no code writes it, and one that cannot be read refuses every buy that asks the rule. The falls are counted over every record: his release begins the sum afresh but wipes none (options: count since his release alone, which would hide the first fall). An earlier fall is dated by its last day, the newest by its first (options: first days both, which lets a long fall off). His release after both ends the rule, as before. His standing ruling, 13 Nov. Check: tests/unit/test_day_parts_second_fall.py. Not done here: the half size after a restart by the rule itself. 31 December, after his release a line takes half its room (risk.restart_size): the pot is the desk's own records summed, never the zoo's, over the capital, at the release day's opening and now (options: capital plus that sum, needing the settings; holdings' worth, which leaves out cash). Days are whole London sessions since the release, today's not counted; the desk sizes its own daily buys to that part and the gate refuses any bigger one (options: refuse only, which would stop every full-size buy). Check: tests/unit/test_day_half_size.py.
- Found, in other lanes' files: the backup (records_kept.py) and the rehearsal copy (lab/rehearse_buys.py) list `fall_release.txt` but not `fall_cause.txt` or `fall_signed.txt`.
- 30 December (RB-1146). A look's RSI and CCI are one message: over Telegram's length, whole holding lines go on to a second message (options: one message, cut: readings lost yet counted as told). An unread span stays its own message. Check: tests/unit/test_t212_watch_one_message.py.
- 30 December (RB-1034). A close buyer's ticket is now sent marked for the close. The paper account (`desk/placing.py`, the paper lane's) still sends every order without a limit at the market, at once, so `desk/tickets.py` sends a close ticket to the pretend broker alone and refuses it elsewhere by name, until the account can send for the close and wait for it. Options: send it at the market (rejected: another strategy than the one judged); refuse it (taken).
- 30 December (RB-1208). Connors' three low days rule is the catalogue row alone (options: both copies, two of one rule; drop the row, the searches are built on rows). Effect: a catalogue rule is not in `promotion.RULES` or `hand_choice`'s candidates; the judge's board still has it. Check: tests/unit/test_eponymous_connors_low_days.py.
- 31 December (RB-1231). A Trading 212 stop is told with the loss from the price and the sum against what he paid (chosen over also holding a stop at the price paid after a gap up, which is his row). A price under the stop sells at the price, so the sum against paid uses the lower of the two. Check: tests/unit/test_t212_words_against_paid.py.
- 31 December (RB-577). Five-times funds held are counted at the price paid, working buys with them; a held line not listed refuses a five-times buy (options: count it as none). Check: tests/unit/test_book_five_times.py. (RB-789). A live price's age is counted at the round's start, from the end of its bar, and rides on the order beside the price it ages (options: a new argument through the day's send, a file another session holds; the order, taken). A judged ticket's buy is sized on the same live price and does not hand its age yet: found, not fixed (`desk/tickets.py`). (RB-753). A published notice stops every buy a rule decides, never the buy-back of a line the ledger holds short, which only closes a wrong position (options: stop that too). Held lines are told before the round's sales, so one sold whole that morning is still named. A symbol is read in capitals. Check: tests/unit/test_day_send_closing_line.py.
- 31 December (RB-1176). Once a session after FIRST-LIGHT has counted, the pot's kept fill cost is within only when every fill and the sixty sessions' own fills both are; the sixty's verdict is kept unless it alone is within (options: the sixty's fills alone, which would let off dear fills made before them; both, taken). Under five fills inside the sixty is unjudged, never a pass. A stop's sale counts by its own day. Check: tests/unit/test_lab_slippage_sixty.py.
- 1 January 2027 (RB-1236). The second-login rehearsal stands beside the three A-GATE drills (`drills.NOT_GATE`). It runs the paper account's own send up to its first reading after clearing, then the pretend broker takes the buy. Options: a public clearing on the paper account (the file was held by a running session); the whole paper send stood in (far more stand-ins); a copy of the rule (refused). Check: tests/unit/test_drills_second_login.py. (RB-1240). A top five buy is clean when any run of the best five read at its order's close, made by the fill's day, gave it a place in that close's weather (options: the last such run alone, which would blame a buy made before a later run dropped it; any, taken). The desk reads the ranking's kept file and reason, never a copy of its rule. Check: tests/unit/test_simcity_fills_board.py.
- 31 December (RB-795). SimCity judges each desk buy's room and open risk once, as it comes to the gate (RB-1271, 1 January 2027; options: at the world's end, which a stop raised since made blind), at the order's own price, stop and rate (options: the fill's price, which a gap would call broken). Open risk is the buy's own plus every held line's, each at the larger of the pounds the gate was handed and the night's own sum. A buy past the gate and still working counts too, by the shares it then got (options: all it asked, which would name a buy beside one that never filled). A filled buy that never met the gate, or met it beside a line with no count, breaks its own promise. Check: tests/unit/test_simcity_room_and_risk.py. (1 January 2027, RB-1271.) A held line's risk runs from the desk's newest buy's price down to the stop now kept for the line, a stranger's id included, over every share held, a stranger's too (options: the gate's own sum alone, which would forgive a gate that is wrong; refused). Check: tests/unit/test_simcity_risk_after_a_stranger.py, test_simcity_cap_as_the_gate_counts.py. (RB-1272, 1 January 2027.) A SimCity fault explains a day apart only on the line whose order met it. A scenario's day with one line on a fault and another on none is still told by the fault alone (options: both names, a new row that would turn the night red for its words; the fault, taken), and the other line's open record is the scenario's. On a plain day each line needs its own fault or an open record, else the day is nobody's. Check: tests/unit/test_simcity_world_cause_by_line.py. (1 January 2027, RB-1272.) SimCity judges each line apart by itself: where its shares differ, or a stranger's were taken in that day, only a scenario that changed its shares before the day ran explains it; else any touch, or its own order's fault. A cause carried from before still covers a line taken in later, its shares even (options: refuse it, which could call a planted holding taken in a day late nobody's; kept, as the card says). Check: tests/unit/test_simcity_world_stray_shares.py.

### 2027-01-01 - a desk buy that does not say how old its price is, is refused (RB-789, money-book-refuses-a-buy-whose-price-age-is-not-given)
- A daily buy with no live price gives the age of the bar its price was read from (options: the decision's date, which would call an old bar fresh); with no bar at all it gives none and is refused. An intraday buy's age runs to the moment its rule was judged, as the bar was chosen at. Not counted: a wait behind the round's earlier orders (the blind review; it matters only past two bars). His standing ruling, 13 Nov. (RB-888, money-rounds-tell-a-sale-on-a-stale-price.) A sale that went on a live price over two bars old is told once a day, after the send, by the gate's own rule, whichever seller sent it. The sale's age is read from the store once the round is over, at the round's moment (options: hand every seller the ages, six files for the same words; its cost: a bar that lands during the round can make an old price read fresh). A re-asked order is not told again: only the send that put it at the broker carries its sale. A fault in the telling is a note of its own and never fails the round. Check: tests/unit/test_rounds_stale_sale.py.
- 2027-01-01, the tickets' half (money-tickets-buy-gives-the-gate-every-input). A judged strategy's ticket gives the gate all five inputs, and the one send refuses it by name without one. Its one-market cap is a share of the desk's capital (options: of the 250 pounds it is sized in, which refuses lawful tickets; taken: the desk's, `Settings.market_capital`, set by tickets alone). While the four-line holding is on, a ticket now stands apart from its lines too, as the desk's own buys do (the blind review). His standing ruling, 13 Nov. Check: tests/unit/test_tickets_gate_inputs.py. 2 January 2027 (money-book-refuses-any-sides-buy-with-an-input-missing): no side is exempt any more, the zoo's and an incubating rule's buys are refused by name too. The order test's buys at the account's broker are asked their price's age alone (options: all five; taken: the age, since it buys one share at a time in its own book and its day's third buy of a line is the run's last, so the limit of buys a line a day would refuse a second try, and a counted paper day asks one clean run). A drill at the pretend broker is asked nothing. His standing ruling, 13 Nov. Check: tests/unit/test_book_every_side_gives_every_input.py.
- 2027-01-01 RB-1253: owed = held at month end, CARRIED, no share done since (_owed). A top-up with no cash for one share while a sale of its own re-set was put off that day is CARRIED too, so the same list owes it; one that another rule refuses, a parked line say, is refused for that and not owed (options: owe every top-up with no cash, which would chase cash no sale will bring). His standing ruling, 13 Nov. Check: tests/unit/test_balanced_carried_sale.py. (RB-1014, blank record.) The four-line holding buys nothing while the newest record has neither a profit nor the desk's side; a top-up refused for that, or by a restart rule that could not be answered, is read back by RULE_UNANSWERED on the month's first list and stays owed; a known fall's wait owes nothing. The holding alone (seat #1164, 1 Jan); his standing ruling, 13 Nov. Check: tests/unit/test_balanced_blank_record.py. (RB-1014, five-minute buys.) A desk rule's five-minute buy asks the daily buys' restart rule at each buy, a parked line's saved closes left out as the daily round leaves them (options: read them, looser than the daily buys). The zoo's share and every sale never ask. With the rule unread, a buy the broker already has is still asked after by the one send, so its shares are booked; its one re-send (`-r1`) is a new buy and is refused (options: pass every order the broker has seen, which would let that re-send past the rule). Check: tests/unit/test_bar_rounds_restart.py.
### 2027-01-01 - his release of the fall halt that cannot be read holds the buys alone (RB-1286)
- It is read past a byte mark, as his cause and signature are. One that cannot be read lifts nothing: the fall counts as if he gave none, and every buy that asks the restart rule is refused naming the file, whether or not the book fell (options: only after a fall, which would leave a mistyped file unsaid); no sale or stop is held. An owed record is still said first. Check: tests/unit/test_day_parts_release_file.py. RB-1296, 2 January 2027: only the whole-book sale's question then counts from the last release the desk did read, kept in `fall_release_read.txt` (options: ask no sale at all while unread, which would leave a new quarter lost unsold; taken). No release, an emptied one or one dated ahead empties what was kept. The gate's fall stays as it was. He is told each such day, beside the loss alert. His standing ruling, 13 Nov. Check: tests/unit/test_day_told_release_unread.py.
- 2027-01-01 RB-1287: while buying is new after a big fall, a buy of the four-line holding takes its line to the smaller of half its own aim and the gate's room at half size (`balanced._after_fall`, reading `restart_size` and `room` as the gate does). Cut where one line's buy is sized, so sales still go to the whole aim (options: halve the aims, which would sell lines down to the half). The half is of the whole aim, not of the cash left for a top-up, and the cash not spent stays cash. A half that buys no whole share is refused in words (the blind review: it would have stopped the round). His 22 Dec ruling; his standing ruling, 13 Nov. Check: tests/unit/test_balanced_half_size.py. RB-1134 (2 January): the same half holds when the restart rule itself lets buying begin again, with no release on or after the fall's last day. The count runs from the first buy of the five or of the holding once the wait was served, today while there is none (options: from the end of the wait, which would spend the sixty days with nothing bought). Where an older release still asks for half, the smaller of the two stands, so a later fall never loosens it (options: the fall's alone). After a second fall the newest one's count alone is asked, being where the desk last restarted (options: each earlier fall's too). A five-minute buy of the desk's is now sized to the half, not only refused over it. His standing ruling, 13 Nov. Check: tests/unit/test_day_parts_half_size.py.
- 2027-01-01 RB-1278: a line's open risk sums its buys since it last held nothing, each from its own price at its own rate down to the one stop that rests for the whole line, the newest buy's, trailed or not (options: each buy's own first stop, which no longer rests: a stop trailed past the price paid still counted as risk and shut out every other line's buy, test_simcity_risk_after_a_stranger.py), and never under the newest buy's count. Which shares were sold is not known, so those with the most pounds at risk are taken as held (options: the highest price, which can count less). A still-open buy with no known rate names the line unrated (options: count it at another buy's rate, a guess). His standing ruling, 13 Nov. Check: tests/unit/test_book_risk_each_share.py.
- 2027-01-02 money-day-zoo-and-incubation-buys-tell-the-gate-everything: The zoo's daily buy, an incubating buy and the five-minute zoo buy now give the gate what the desk's buys give it. Decided: (1) the one-market cap is the desk's capital's share, `replace(pot, market_capital=capital)` as tickets do, the pot's other limits unchanged; (2) the pounds its market controls and the moves are read by `day_parts._watch` at each buy, asked afresh; (3) the price age is the daily close's age (`day_parts.closed_age`) or, five-minute, the time since its bar ended. Options: a copied exposure (rejected: a copy drifts), a stand-in None (rejected: it is the bug). Recommendation taken as written. Check: tests/unit/test_day_zoo_gate_inputs.py.
- 2027-01-02 money-no-bank-rate-kept-is-told-once (RB-1146): that no Bank Rate is kept is told once, marked in the root's no-rate-told only after the telling returns, so a desk started again stays quiet. A kept rate clears the mark, so a rate lost later is told once more (options: never again, which would hide a lost rate). His words of 29 December: too many Telegram messages. Check: tests/unit/test_day_told_no_rate.py.
