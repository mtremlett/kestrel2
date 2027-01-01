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
Settled: a refused day is withdrawn only when the stored bar is the refused bar (#2088); unmeasured member sources are named UNMEASURED, never bought (#2098); only held-but-behind spans are stale, a missing old bar is named, the live-day copy silent (#2201-#2208); the keeper receipt is append-only, a torn line skipped and said again, never lost (#2587). Git keeps every word.

## LADDER (until 13 November; since then GRID and RUNGS)

Its entries (13 Nov, the ladder's unit of work, batch, keyed results and first rung) are settled and
built, and the ladder is GRID's and RUNGS' since; folded into this line, git keeps every word (the
file before this fold: `git log -p docs/lanes/data.md`).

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

### 2026-12-27 — #7831 restored; the minute run names each line's age and a stale feed once
#7831: a lambda through `list.extend` failed mypy, so the helper is named. The minute run's
feed line comes from one helper (`_fed`: one home; a second watch refused). Checks:
`test_no_archive_bar_of_a_session_still_open_enters_the_live_store_and_a_closed_ones_does`,
`test_the_minute_run_says_each_traded_lines_age_and_a_stopped_feed_once`.

### 2026-12-27 — a no-trade hour counts fresh in the table and the light (RB-987)
(data-no-trade-cell-counts-fresh-in-table-and-light) Options: count a no-trade cell fresh and say how many (chosen: the card's words, none hidden), or drop it from the count (it would hide the cell).
One test, `_red`, decides for the table's rows, its golden list and the light; a traded line's stale cell and the newest-bar age that guards a buy are untouched. Check:
`test_a_no_trade_cell_counts_fresh_in_the_table_and_the_light_and_a_stale_one_a_fault`.

### 2026-12-27 — the greenkeeper's deep pull stops at a desk round (RB-988)
(data-greenkeeper-pass-stops-at-a-desk-round) Each page asked at start plus time gone (chosen), not
at the start's moment (refused: the bug); broker-silence box as above. Check:
`test_a_greenkeeper_pass_that_runs_into_a_desk_round_asks_no_page_in_it`.

### 2026-12-27 — each source is asked its first day before any fetch (RB-1035)
(data-each-sources-first-day-asked-before-any-fetch) Options: ask each source once per series and
span and keep the answers with the day asked (chosen), or keep fixed guesses of days back (refused:
never asked). A series no source answers is unanswered, never short. A year counts whole from 1 Jan.
Broker-silence box (data-quality-broker-silence): his "always go with recommended"; the coordinator
writes the pattern-15 twin line naming `desk/backfill.py`, and the box then takes desk/backfill.py
and tests/unit/test_backfill.py. Check:
`test_each_sources_first_day_is_asked_and_a_series_short_of_the_rungs_years_named`.

### 2026-12-27 — old "not held" notes read again against the series kept (RB-857, part 2)
`python -m lab.universe landed <old> <new>` frees only notes it knows word for word (chosen; an
unknown note is left as it was, guessing refused); the VIX page goes UNSURE, its rest unread. No
store raises, never "not held". Broker-silence, by his "always go with recommended": the
coordinator writes pattern 15's twin; the box reopens from 1b68873b on desk/backfill.py.
Check: `test_a_page_whose_series_is_now_kept_stops_waiting_and_a_half_landed_one_does_not`.
Dividend twins (RB-857, his "always go with recommended"): every held Nasdaq 100/MidCap 400 share added.

- 27 Dec: `lab/longrun_kinds.py` is deleted: no words of his asked for it and nothing filled or read it; `lab/longrun.py` stays (reasons in `docs/lanes/grid.md`, 27 Dec).

### 2026-12-28 — a cell no trade could fill is no trade (RB-947)
(data-cell-no-trade-could-fill-is-not-stale) Options: trust only the broker's own daily bar of volume
nought (chosen; an archive's bar proves nothing, golden lines never) or ask sources. An hour is owed
only where both half hours of a whole hour are held. Broker-silence box: his "always go with
recommended"; the coordinator writes pattern 15's twin, the box reopens on desk/backfill.py.
Check: `test_a_day_with_no_share_traded_and_an_hour_no_two_halves_make_are_not_stale`.

- 28 Dec, RB-1108 (his standing "always go with recommended"): a pound line's untraded day whose
  close stands off the mean of its two neighbours by the day's pound rate, within 2 in 100, is asked
  of the broker alone (`store_repair.mend_doubtful`); an empty answer withdraws it, a refusal changes
  nothing. Options: ask traded days too (refused: a trade is evidence). The pattern-15 twin line
  naming `desk/backfill.py` is the coordinator's.
- 28 Dec, the store check (RB-603): a span it never judges is counted, not read. The held
  broker-silence ruling, under his "always go with recommended", needs no build: pattern 15's twin
  line names `desk/backfill.py` on main and
  `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it` passes there.

## 28 Dec: the dollar stretches made pounds by one command
`python -m desk.store_dollars [WRITE]`. Options for a pound day the broker does not answer in the
few sessions either side: (a) withdraw it, as a typed repair does; (b) leave it as it stands.
Took (b): no day is lost. A dollar day neither answered nor turned leaves its whole fund untouched.
When it is run: never on bars of 24 December or earlier between Monday 28 December 15:00 and
Tuesday 29 December 01:00 UK (a SimCity night is judged on them). Not run by this change.

## 28 Dec: company figures from the listed service (RB-1087)
`accounts.read_reported` reads one company's as-reported answer. The regulator's own names lose the
`us-gaap` prefix; a company's own names keep theirs, so neither is taken for the other. The service
gives no company name, so the symbol stands there. Options for one spoiled value: refuse the whole
answer by the figure's name (the box's words), or drop that figure. Took the refusal.
The reader of the regulator's own file is removed (its site is not a listed address) and
`accounts_store` keeps what `read_reported` gives: one reader for one job.

## 28 Dec: a stretch in another unit withdrawn (RB-854)
`python -m desk.store_repair SYMBOL FIRST LAST WITHDRAW [WRITE]`. A stretch is days over 3 times
off the read day before and the one after it, the stretch itself within FIRST to LAST. Options
for a stretch with no day on one side (the start of a history): (a) judge it by one side;
(b) refuse. Took (b): one side cannot tell a stray from a split. After the review block: levels
that come and go together are judged by the days outside them all, and refused unless those agree
and outnumber the strays (options: judge each by its neighbours, which withdrew sound days; or
refuse every such group, which left plain strays in). The held broker-silence ruling
needs no build (entry above).

### 2026-12-28 — a company's filings asked of the listed free service (RB-1087)
(data-company-figures-asked-through-the-store-that-calls-it) Options: a company with no filing of
either kind is named and owed (chosen: "could not tell" is not "none"), or kept as having no figures.
A refusal other than "slow down" names that company and asks the next. A page keeps the service's
symbol, and an answer for another company number is refused rather than relabelled.
Broker-silence (data-quality-broker-silence), his "always go with recommended": the pattern-15 twin
line naming `desk/backfill.py` is now on main; the reopened fix is that box's, not this change's.

## 28 Dec: a geared fund's untraded dollar day refused on entry (RB-1108)
Options: judge every geared day (refused: a geared fund can truly move by a third) or only a day
with no volume (taken, the box's words). Broker-silence, his "always go with recommended": the
pattern-15 twin line naming `desk/backfill.py` is on main; nothing to change here.
Also here: the nightly gap test asked the quality job about every polled line, 422 s on this busy
PC in the run that hit the ship check's 90 s cut; it now asks about its two lines (8 to 183 s, by
the PC's load), every assertion kept. Options: that, or a longer cut in `check.py` (refused: a
guard, and the slow test was the cause measured).

## 28 Dec: the price fill keeps the broker's speed (data-store-fill-batch-record-tells-pages-a-minute)
Decided on his standing ruling ("always go with recommended"). A page counts as answered unless
its refusal begins "no answer" or "the broker was not asked"; a page answered but not written
(the batch had ended) counts. No page answered, or no time passed: the record holds neither the
seconds nor the speed. Batches are still sized as before. Check:
`test_a_batchs_record_tells_the_seconds_its_pages_took_and_the_pages_a_minute`.
Also his ruling on data-quality-broker-silence (held on operator): already met on main, nothing
built. The pattern-15 twin line names `desk/backfill.py` in FAILURE_PATTERNS.md, its card is
ticked and `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it` passes.

## 28 Dec: the fill's time runs to the last page given up (data-history-fill-keeps-the-brokers-true-speed)
Most of the box was on main (#8549); it stopped the clock at the last page answered, so a last
page left unanswered, or a fetch cut at its time, was not timed. A batch whose pages all went
unanswered now reads 0 pages a minute (asked, none answered: a measured nought); one that asked
no page still has no speed. Options: that, or no speed for it (hides a silent broker). Taken on
his "always go with recommended". Broker-silence: already on main (entries above).

## 28 Dec: a held day re-answered off-unit (data-held-day-reanswered-off-unit-noted-not-fault)
A doubted re-answer, noted on stderr and never FAULT, is one archive answer off the held days
either side, for a day whose held close agrees with every day held beside it, and with no day of
the same answer beside it in its unit. Still a FAULT: a held day off either neighbour, none beside
it to judge it by, or a whole stretch answered in another unit (the store may be the wrong one, or
a split unrecorded). Options: that; either neighbour enough (refused by the blind review: two bad
days vouch for each other); or doubt every held day (hides a bad store). Taken on his "always go
with recommended". Broker-silence: already on main (entry below).

## 28 Dec: old rows with false opens are replaced first (data-old-rows-with-false-opens-replaced-first)
A false open is an old day whose open, against its close, is further from the adjusted twin's than
the board's `OPENS_AGREE`; a line with no twin held cannot be told and keeps its place. Options:
import the board's limit (taken: one home) or call the board's `_opens` (refused: it refuses for
other causes too). Ruling under his "please always go with recommended to avoid waiting for me to
attend" on data-quality-broker-silence: already met on main (the pattern-15 line names
`desk/backfill.py`); nothing built for it here.

## 28 Dec: past company earnings (data-past-earnings-asked-by-the-evening-collection)
Options: ask all seven companies each evening (rejected: nine calls in a few seconds of a free
tier) or one a weekday in turn (taken: each company every seven weekdays). Companies are the US
lines whose `underlying` is themselves. Its facts are kind `quarter`, never `earnings`.

## 28 Dec: the broker-silence wait (data-quality-broker-silence)
Taken for the operator by his standing ruling ("always go with recommended"): "runner ops: claim
gap data-quality-broker-silence lists docs/FAILURE_PATTERNS.md, which no lane may change; the
coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then the box's
files become desk/backfill.py, tests/unit/test_backfill.py and the fix is reopened from
1b68873b". Main already holds that line (the entry above): nothing left to build here.

## 29 Dec: past dividends asked by the evening collection
Options: every company each evening (refused: the free tier's calls are few), or the one company
whose turn it is for its past earnings (taken). An empty list is kept as "has paid none"; a
rate-limit note is loud. A declaration after the ex-dividend day, or an amount that is no payment,
refuses that company's whole answer by name. His ruling on data-quality-broker-silence ("always
go with recommended"): already met on main, nothing changed.

## 29 Dec: the public figures waiting strategies name (data-waited-public-figures-asked-by-the-evening-collection)
Thirteen are asked as first published, the rest as plain series. The first-print ask now names the
whole real-time period: the service's own window is today alone, which by its documentation would
date each old month's release today. Options: keep the default window (rejected: a first print
could not be read back before the collection day) or the whole period (taken). Not tried against
the live service: this run holds no key. Watch the first evening for `fred-first` in its words.
His ruling on data-quality-broker-silence ("always go with recommended"): already met on main
(the pattern-15 line names `desk/backfill.py`), nothing changed.

## 29 Dec: a notice of a limit is owed (data-free-notice-owed-and-asked-first-next-evening)
Decided on his standing ruling ("always go with recommended"). A notice is Alpha Vantage's
"Information" or "Note" alone, or status 429 from any free service. Options: also read other
services' "error" words as a notice (rejected: a bad question would be owed for ever). Owed
questions are asked at the next run, oldest day first, and are not asked twice in that run.

## 29 Dec: the London bond, gilt and cash funds (data-london-hedged-bond-gilt-and-cash-funds...)
AGBP, VAGP, IGLS, IGLT, INXG and CSH2 are on the research list in pounds, studied, never traded.
The first night's fetch is the proof the archive names each; a refusal is named in its words.
His ruling on data-quality-broker-silence ("always go with recommended"): already recorded above
as met on main, nothing changed.

## 29 Dec: the scan names one-day jumps (data-repair-scan-names-a-jump-that-comes-straight-back)
"More than a quarter" is strict, above the higher or below the lower of the two days either side;
those two count as within a quarter measured from the earlier. `SCAN` is told as the one word it
was, so the spike days print after the dollar days. A first or last held day is not judged.
His ruling on data-quality-broker-silence ("always go with recommended"): already met on main,
nothing changed.

## 29 Dec: US listing status kept each evening (data-us-listing-status-kept-each-evening-...)
Decided on his standing ruling ("always go with recommended"). Options: (a) judge each state's answer
alone; (b) know no symbol until both the listed and the left list have been had. Took (b): half a list
would read a leaver as never there. Both come from one run: a later run with only one list leaves
the last complete pair standing (blind review of #8754). A ticker both left and listed again reads
as listed; one left twice takes the later day; a left one told with no day, or in a row cut short
before it, stays in the raw answer only.
His ruling, "always go with recommended", on data-quality-broker-silence, handed again as
"runner ops: claim gap ... the fix is reopened from 1b68873b": the pattern-15 line naming
`desk/backfill.py` is on main, the box is ticked and its check is on main: nothing to reopen.

**29 Dec, data-audit-names-untraded-days-between-traded-days:** Decided on his standing ruling ("always go with recommended"). "The broker's" means IBKR paper and the old desk's two ibkr_store sources; every other source is free. "Day before and after" are the held days either side. A run of two or more untraded days is not named (the box asks both sides traded). Also the ruling handed over for data-quality-broker-silence: nothing to build, the pattern-15 twin line naming `desk/backfill.py` and `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it` are on main. Check: `test_the_audit_names_a_free_sources_untraded_day_between_two_traded_days`.

## 29 Dec: a quiet line the broker has no data for (data-broker-no-data-for-a-quiet-line-is-no-trade)
Only the one-minute price job names it as no trade and drops it from the owed list. The intraday and
polled rounds still say it was not given: they need its bars to decide. "Other lines gave bars"
means at least one line of the same round answered with a bar. His ruling on
data-quality-broker-silence ("always go with recommended"): already met on main, nothing changed.
## 29 Dec: WITHDRAW of a day about double is built but cannot land

Box data-repair-withdraws-a-day-about-double-both-sides stays open. Its fix is the third to
`desk/store_repair.py` in two days, so `tests/guards/test_churn.py` is red until
`docs/FAILURE_PATTERNS.md` names the file (no lane may write it) and the file does not grow, or
an open box other than this one names the file in its `files:`. Retitling it `feat` was refused.

Found, not fixed (for the coordinator to record): `desk/store_repair.py` keeps breaking because
each shape of bad price has its own judge and threshold (splice, dollar day, spike, doubtful
day, other unit); each new shape found in the store needs another. Replacement to card: one
judge of a close against the days either side, the thresholds its only difference.

To rebuild: WITHDRAW takes a day or short run at least 1.8 times above or below the days either
side, those agreeing within a quarter; ARCHIVE keeps 3 times. It passed the repair tests.

Ruling taken for the operator by his standing ruling ("always go with recommended"), on
data-quality-broker-silence, held back as waiting on the operator: "runner ops: claim gap
data-quality-broker-silence lists docs/FAILURE_PATTERNS.md, which no lane may change; the
coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then the box's
files become desk/backfill.py, tests/unit/test_backfill.py and the fix is reopened from 1b68873b".
Options: a lane edits the patterns file (it may not); the coordinator writes the line (taken).
No code is written for it here: the twin line comes first, and it is the coordinator's.

The nightly audit's broker-first count (RB-1181): "free" is any source but the broker's three, the
old desk's free stores among them; left out are the dividend twins, SPY and QQQ and the pound.
The other option, the archive's two names alone, would pass an old store's free price.

## 29 Dec: a free five-minute price far off the held ones (data-free-five-minute-price-far-off-held-refused)
Decided on his standing ruling ("always go with recommended"). "Far off" is a high or low over
three times above, or under a third of, the middle of the broker's closes held for that UTC day, or with
none the newest daily close held before the day: a free bar never sets what free bars are
judged by, so a bad first one cannot refuse the true ones after it. The broker's own bars and
the two-minute and ten-minute fold of them are not judged; with neither close held the day
cannot be judged and is kept. It is judged where answers enter (`bars.keep`). Options: judge every
five-minute write (rejected: the old desk import and the broker's writers go round `keep`, and
the store's own contract writes such values); judge against the day's held free bars (rejected by the
blind review: one bad bar arriving first would lock the true ones out); judge against any one
held bar (rejected: one bad bar held would let the next in).

## 29 Dec: a withdrawn day the archive only repeats stays withdrawn (RB-919)
Decided on his standing ruling ("always go with recommended"). A source other than the broker's
lifts a mark only with prices or volume other than the row held, whichever source gave that row.
Options: compare only with the archive's own rows (rejected: an old store's same wrong price
would be brought back by the archive's copy of it). The broker's bar and `restored` lift it as
before. The ruling handed to this session on data-quality-broker-silence ("always go with
recommended"): already met on main (recorded 12 Dec above), so nothing was built for it.

## 29 Dec: the unwatched share was already priced (data-broker-unit-looked-up-for-every-line-asked)
The behaviour landed with #8847; only the box's named check was missing, so it was moved out of
`test_history_broker_first.py` under that name, with no product change. His ruling "always go with
recommended" on "data-quality-broker-silence waits on operator": unchanged from the 12 Dec entry,
the claim gap on FAILURE_PATTERNS.md is the coordinator's and this session holds nothing of it.

## 29 Dec: a hole search out of its time (data-store-batch-goes-on-when-its-hole-search-runs-out)
Decided on his standing ruling ("always go with recommended"). Options: (a) save the known holes
re-checked this pass; (b) leave the kept notes exactly as they were. Took (b): a hole filled since
moves the search back, and saving without searching would lose that. Also the runner's first order
(data-quality-broker-silence): settled 12 Dec above, nothing left to build.

## 29 Dec: the overnight rate and the curve points come from FRED (RB-517)
Decided on his standing ruling ("always go with recommended"). Options: the Bank of England's
own download (a new source and reader); FRED's IUDSOIA beside DGS6MO, DGS20 and DGS30 (no new
code). Took FRED. His ruling on "data-quality-broker-silence waits on operator", handed here
again: met on main already (the 12 Dec entries above), so nothing of it is built here.
30 Dec: #9037 came back red because the whole-list test in `test_collector.py` still counted 58
series; it now counts 62, none named twice, as each earlier addition raised it (#8708).

## 30 Dec: the store check counts free days with no trade (RB-1108)
The count is of every line's daily bars, held day beside held day, a source in `audit.BROKERS`
never counted; told only. His standing ruling ("always go with recommended") was handed over again
on "data-quality-broker-silence waits on operator": settled 12 Dec above, the FAILURE_PATTERNS.md
line is the coordinator's, and this session changes nothing for it.

## 29 Dec: a quiet share asked alone is no trade (data-quiet-line-alone-in-its-minute-is-no-trade-while-the-market-answers)
Decided on his standing ruling ("always go with recommended"). Options: (a) read every line of the market from the price store each minute; (b) note each market's newest minute in `traded_minutes.json` beside the store. Took (b): a call may hold only the quiet line. A line with no data is no trade only while its own market gave a minute that ended 2 minutes ago or less; another market's prices, or an older minute from a call-mate, no longer excuse it. The ruling on data-quality-broker-silence handed to this session ("always go with recommended"): already recorded above, nothing changed.

## 30 Dec: broker silence is already on main (data-quality-broker-silence)
Ruled for him on "always go with recommended": reopen the fix from 1b68873b once the pattern-15
twin line names `desk/backfill.py`. Found: the line is on main, and so is the fix
(`backfill._broker` takes a silent gateway, an OSError, as that day's refusal; `test_backfill.py`
pins it). Options: (a) port the old commit over it; (b) build nothing. Took (b): nothing is owed.

## 30 Dec: the night does the tickets' lines first (data-night-does-the-tickets-lines-first)
On "always go with recommended". Options: (a) sort the one pass; (b) ask, keep and check the desk's own, studied and broad-fund lines whole, then ask the rest, both within the one hour of asking. Took (b): under (a) nothing is kept until every line is asked. Final means its last session is held and it is not parked; one that is not is named. Check: `test_the_night_asks_the_tickets_own_lines_first_and_says_they_are_final`.

## 30 Dec: a day about double both its neighbours is withdrawn (data-withdraw-a-day-about-double-both-sides)
Decided on his standing ruling ("always go with recommended"). "A short run" is up to five days; the days either side must be within 1.25 of each other; a run holding, or followed by, a split, real move or requote on record stays; it is tried only where the three times unit rule finds nothing. The ruling handed to this session on data-quality-broker-silence ("runner ops: claim gap ... lists docs/FAILURE_PATTERNS.md, which no lane may change; the coordinator writes the pattern-15 twin line"): that line and the reopening are the coordinator's; this session changes nothing for it.

## 30 Dec: the night log's stages, and the broker-silence ruling handed to this run
Handed: "held back: data-quality-broker-silence waits on operator. Do: runner ops: claim gap ... the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on main, then the box's files become desk/backfill.py, tests/unit/test_backfill.py and the fix is reopened from 1b68873b", under his "always go with recommended". Both are already on main (the twin line in pattern 15, and `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it`, as recorded on 12 Dec), so nothing was left to build. Night log: every counted stage is worded `night: <stage> begins`, `: N of M lines done`, `took S s`; the archive's minutes stay. A stage the archive refuses outright ends with its count short of its total. Check: `test_the_night_names_each_stage_counts_its_lines_and_says_how_long_it_took`.

## 30 Dec: a line the broker gave in full is not asked of the archive (data-night-no-archive-ask-for-brokers-days)
On "always go with recommended". Options: (a) skip on any full answer, so a bad broker bar is never
filled; (b) skip only when the closes agree on scale and, judged with the kept bars, no session of
the last 100 days is missing and nothing parks. Took (b).

## 30 Dec: the last month's free days, asked of the broker again (RB-1181)
`python -m desk.backfill AGAIN`, decided on his standing ruling ("always go with recommended").
Free means any source not in `audit.BROKERS`. A day the broker refuses or answers with no bar is
kept as settled; a gateway away or silent, pacing, an unreadable answer, or a broker bar the store
refuses is named and asked again next run (the other option, settling those too, would lose days
for a passing fault). The broker-silence ruling handed to this run: already on main, nothing built.

**30 Dec, the held data-quality-broker-silence box:** decided on his standing ruling ("always go
with recommended"). Options: (a) a lane reopens the fix now, though its claim gap lists
docs/FAILURE_PATTERNS.md; (b) runner ops: the coordinator writes the pattern-15 twin line naming
`desk/backfill.py` on main, then the box's files become desk/backfill.py and
tests/unit/test_backfill.py and the fix is reopened from 1b68873b. Took (b): nothing reopened here.

**30 Dec, data-night-tickets-copies-with-dividends-first:** the copies of the night's ticket lines
are asked after those lines are kept and before they are called final; a line whose copy was
refused or not kept is named "not final". A ticket fund that is not a line of the night keeps its
copy in the later stage. Options: ask it early too (rejected: the final count is of night lines).
The London funds' judging moved to lab/universe_london.py (lab/universe.py had its third fix in two
days, so it had to get shorter); the archive is still asked only from lab/universe.py, the writer.

## 30 Dec: the night counts what of the last thirty sessions is still to be asked (RB-1181)
"The broker's" means `audit.BROKERS`, as `backfill AGAIN` reads it, so the count and the asking
agree (the other option, live IBKR only, would count the old desk's broker bars as free). It only
says: green and red are unchanged. The broker-silence ruling handed again, under his "always go
with recommended": already on main (pattern 15's twin line, its test), so nothing was built.

## 30 Dec: data-quality-broker-silence needs no rebuild; the night's final words
His standing ruling: "please always go with recommended to avoid waiting for me to attend". Options: (a) rebuild from 1b68873b in desk/backfill.py; (b) record it met: #3053 built it and pattern 15's twin line naming desk/backfill.py is on main. Took (b); no code changed for it.
Final words (data-night-final-words-have-their-own-home): a desk line the night does not list is judged from the live store alone, named after the night's own, and left out of the count "X of N lines of the night". No price is asked for it.

## 31 Dec: tickets' lines the broker missed (data-night-tickets-lines-missed-are-asked-again-before-final)
Decided on his standing ruling ("always go with recommended"). Options: (a) wait for the end-of-night
retry alone; (b) ask the tickets' and desk rules' missed lines once more straight after the first pass
over them, inside the night's asking seconds, the end-of-night retry unchanged. Took (b).
data-quality-broker-silence (the runner's ruling line, "held back ... waits on operator"): nothing to
build. The pattern-15 twin naming `desk/backfill.py` is on main, and so is the fix (#3053, 0aa80ac5f),
so 1b68873b (a doc-line branch commit) is not reopened.

## 31 Dec: the tickets' lines carry their source check when they are said final (RB-1215)
It counts the night's own tickets' lines, the ones the night asks for, with the whole night's
check unchanged at the end. A desk line the night does not list is named in the final words but
not counted here: the night never asks for it (the other option, counting it, would read red for
a line nobody asked). The check is said before the broker's late re-ask, so it can read red and
the night's end green. It is said even on a night with no broker, where it reads red.
The held data-quality-broker-silence ruling was handed again, under his "always go with
recommended": already recorded on 30 Dec as needing no rebuild, so nothing was built.

## 31 Dec: the research list's free days are asked again (RB-1181)
`python -m lab.source_audit AGAIN` is `backfill.again` over the research list; the copies with
dividends in are left to the archive (the other option, asking them too, would ask for a price the
broker does not give in that form). The broker-silence ruling handed again, under his "always go
with recommended": already on main, so nothing was built.

## 31 Dec: the night asks again about a traded line's dollar day nobody traded (RB-1108)
"In dollars" is: not traded, not the broker's, and over the traded days either side by more than
half the pound's rate (the other option, the audit's whole-rate test, leaves out leveraged lines,
the five times Nasdaq fund among them). A day is stopped only when the broker's answer starts
before it and lacks it. The ruling handed with this card, under his "always go with recommended"
("held back: data-quality-broker-silence waits on operator"): its claim gap is the runner's and
coordinator's to close (a `docs/FAILURE_PATTERNS.md` twin line naming `desk/backfill.py`, then
`desk/backfill.py` and `tests/unit/test_backfill.py`, the fix reopened from 1b68873b); nothing of
it is in this change.

## 31 Dec: the daily price check stops at its own time (data-daily-price-check-stops-at-its-time)
It asks for 600 s (`quality.RECORD_SECONDS`), then names every line not asked and reads red. Options:
the monitor's whole 1500 s (leaves the hourly job too little beside the monitor); 600 s (27 s a line
for 22 lines). Took 600 s, on his standing ruling "always go with recommended". An ask already begun
is not cut short.
The ruling handed again on data-quality-broker-silence ("held back: data-quality-broker-silence waits
on operator"; "always go with recommended"): already on main (pattern 15's twin line names
`desk/backfill.py`), so nothing is reopened.

## 31 Dec: the night says how far a London copy's day moved (data-night-says-how-far-a-london-dividend-price-moved)
Each day named for a copy not kept carries its move less the broker's, in parts of a hundred, two
places, signed. The limit and which copies are kept are unchanged. The ruling handed again, under his
standing ruling "always go with recommended" ("held back: data-quality-broker-silence waits on
operator"): already met on main (pattern 15's line names `desk/backfill.py`); nothing reopened.

## 31 Dec: a paying London fund's copy is the desk's own price (data-paying-london-fund-kept-at-own-price-with-dividends)
`lab/universe_payers.py`: each day's four figures of the desk's own price, times the archive's close
with dividends in over its plain close. The desk's price is every kept bar, not the broker's alone
(the card: "the desk's own price of each day"); the check still compares with the broker's only. The
plain ask is outside the night's count. The ruling handed again, under his standing ruling "always
go with recommended" ("held back: data-quality-broker-silence waits on operator"): already met on
main (pattern 15's line names `desk/backfill.py`); nothing reopened.

## 31 Dec: newest bars before older history (data-store-fill-newest-bars-before-older-history)
Ruled on his standing words, "always go with recommended". Options: sort what is owed (chosen:
newest first, so a batch also takes them first) or only the chosen batch's asks (refused: the
newest asks would still miss the batch). The data-quality-broker-silence line handed to this run:
"claim gap ... the coordinator writes the pattern-15 twin line naming `desk/backfill.py` on
main": already on main (pattern 15 names it, test_backfill.py pins it); nothing built.
The card's test file name held `_new`, which the sprawl guard refuses, so the train went red. Options:
the test under the same name in `tests/unit/test_store_fill_batches.py` (chosen) or loosen the guard
(refused: his alone). The box's `check:` needs repointing there by a seat.

## 31 Dec: the night names and times its dollar days' mend (data-night-names-and-times-its-dollar-days-mend)
`lab/universe.py`'s `_timed` now names each closing stage as well as timing it, so the source audit
is named when it starts and not after the lines the broker missed.
The ruling handed again, under his standing ruling "always go with recommended" ("held back:
data-quality-broker-silence waits on operator"): already met on main (pattern 15's line names
`desk/backfill.py`); nothing reopened.

## 31 Dec: the hourly table names a recorded move not held (data-hourly-table-names-a-recorded-move-not-held)
A recorded move whose day holds no bar cannot be compared. Options: leave it out of the row, or
count it beside the row as "not known" (chosen: a short database must not read as agreeing).
The ruling handed again under his standing ruling "always go with recommended" (the broker-silence
gap): already met on main, pattern 15 names `desk/backfill.py`; nothing reopened.

## 31 Dec: the dollar days' repair counts its lines (data-night-names-the-dollar-day-repair-as-its-own-stage)
#9313 had already named and timed the repair; the count of lines was still missing. It is now a
counted stage "dollar days" inside the mend; #9313's named stage and test stay (its box names it).
The ruling handed again, under his standing ruling "always go with recommended" ("held back:
data-quality-broker-silence waits on operator"): met on main already (pattern 15 names
`desk/backfill.py`); nothing reopened.

## 31 Dec: a batch sized at 400 pages a minute (data-store-fill-batch-sized-at-the-pace)
Options: keep 60, or 400, below every full batch of 30-31 Dec (chosen). No guard moves. The
broker-silence ruling handed again, his "always go with recommended": already met on main.

## 31 Dec: an archive day about double or half (data-archive-double-day-judged-in-its-own-home)
Judged in `desk/bars_double.py`: at least 1.8 times, or under, both held days, which agree within a
quarter; an archive day, a line not geared, no split or move on record, no day given beside it near
it. A day held soundly and answered so again is a note, not a fault (chosen over a fault each
round). The old test's 3x fund's worst day now uses a geared line: on a plain one it is refused.
The ruling handed again under his standing ruling "always go with recommended" (the broker-silence
gap): already met on main, pattern 15 names `desk/backfill.py`; nothing reopened.

## 31 Dec: a tickets' copy a session short is asked again (data-night-asks-again-for-a-short-dividend-price)
The archive's first answer is kept on disk and read back, so a plain second ask would return the
same short copy. Options: delete the kept answer (refused: raw data stays), or keep the second in a
folder of its own, `archive/again/<moment>` (chosen). A copy refused at the first ask and holding
no last session is asked once more too. The ruling handed again under his standing ruling "always
go with recommended" ("held back: data-quality-broker-silence waits on operator"): already met on
main (pattern 15 names `desk/backfill.py`); nothing reopened.

## 1 Jan: an ask the broker never heard is no refusal (data-audit-takes-an-unheard-ask-for-no-refusal)
The store audit reads the kept words: "not asked" or "not heard" clears no day; a true refusal kept
for the same day, before or since, still does. Left out: copies with dividends in (the desk's own
tag) and the reference series. Options for the series: read the archive's names for them, as the
card says (refused on the train: UNI-06, a fact is never read from a ticker's name); import the
research list (refused: desk/ may not import lab/); record them in the master,
`lines.ARCHIVE_SERIES` (chosen). Found, not fixed: `lab/universe.py` still types the same list; a
test holds the two equal until it reads the master's (the file was held by another session).
The ruling handed again under his standing ruling "always go with recommended" ("held back:
data-quality-broker-silence waits on operator"): already met on main (pattern 15 names
`desk/backfill.py`); nothing reopened.

## 1 Jan: every free day the broker was asked for keeps its words (data-night-keeps-the-refusal-for-every-day-the-archive-fills)
The night kept the broker's words for the last session only, though it asks thirty days back
(`history.RECENT`). Now each earlier day of that ask held from a free source keeps them, under the
source it is held from; a broker not asked or not heard explains no earlier day. Options for a
pacing or unreadable answer: no words, or its own words (chosen: it was heard, the last session
already has them, and `desk.backfill.again` still asks those days again). The ruling handed again
under his standing ruling "always go with recommended" ("held back: data-quality-broker-silence
waits on operator"): already met on main (pattern 15 names `desk/backfill.py`); nothing reopened.

## 1 Jan: the London gilt fund is kept with its dividends in (data-london-gilt-fund-dividends-kept)
IGLT joins `LONDON_ADJUSTED`, through the same checks. The ruling handed again under his standing
ruling "always go with recommended" ("held back: data-quality-broker-silence waits on operator"):
already met on main (pattern 15 names `desk/backfill.py`); nothing reopened.

## data-night-leaves-out-first-days-kept-in-dollars (RB-919)

Ruling by his standing rule "always go with recommended" (13 Nov), taken for the operator. Options:
(a) widen the traded-line pass to every plain pound line, rule unchanged; (b) a further pass after
it over every plain pound line the store holds that the repair module's judge
(`store_repair.dollar_stretches`) finds kept in dollars, with an unpriced day withdrawn. Chosen (b):
the card says the traded-line rule keeps its own, and the judge that names ICDU's first days is the
repair module's, not `_in_dollars` (which needs traded neighbours, so it names none here).
Consequence: a day the broker answers without a price, by an empty answer or a refusal that is not
a failure to reach it, is withdrawn (row kept); an unreached refusal leaves it and it is named.
Seen failing: the named test red on main at 5995f245e (ICDU 20 and 23 Nov 2015 still read) and red
again with the withdrawal rule switched off; green with it. Sibling night-stage tests still green.

## 1 Jan: the desk's two London funds on the research list; data-quality-broker-silence closed
Ruling on his words "please always go with recommended to avoid waiting for me to attend". The
held claim gap of data-quality-broker-silence needs nothing more: on main the pattern-15 twin line
already names `desk/backfill.py`, its test stands in `tests/unit/test_backfill.py` and PLAN has the
box ticked, so no code is reopened from 1b68873b. VUAG and EQQQ join `BROADS` as the master's own
lines (RB-1219). Options: a list of their own, or beside the other London funds; took the latter.

## 1 Jan: a refused line keeps the words for every free day (data-keeper-keeps-the-refusal-for-every-day-the-archive-fills)
A refusal now explains every day of the archive's answer held from a free source. A broker that
answered with bars explains the newest day only, as before. Options for that second case: every
older day too, or the newest alone (chosen: the card names a refusal). The ruling handed again
under his standing ruling "always go with recommended" ("held back: data-quality-broker-silence
waits on operator"): already met on main (pattern 15 names `desk/backfill.py`); nothing reopened.

## RB-854: a stretch given whole that leaves and comes back over three times (data-stretch-given-whole-that-comes-back-is-refused)
Ruling taken under his standing ruling "always go with recommended". Options: refuse every
day of such a stretch (chosen), or keep the stretch and name it as a fault. Refused, because the
store must not hold a price in the wrong unit; the stretch is named as a fault, nothing is made up.
Rule (`desk/bars_parts.py`, `over_given` and `Written.stretched`): a run of days in one unit (each within
three times of the next) in one write is refused when it is over three times off the day before
it, comes back to within three times of that day, has an excused day (split, move, requote) on
neither end, and has fewer days than the rest of the write. Excused days and closes of zero or
less end a run. A lone bad day is judged as before. Seen failing at 5cda29b26: the nine-day
stretch kept all nine (`test_a_stretch_given_whole_that_leaves_and_comes_back_over_three_times_is_never_kept`,
case `nine`). Not covered, left to the row: a stretch at the very start of a line, and days
already held.
The runs are found once per write (`Written.stretched`): judging each day by walking its run again
was quadratic, and the deep store test took 538 s on this PC against a 200 s ceiling.

## 1 Jan: data-quality-broker-silence, handed again
Decided on his standing ruling ("always go with recommended"). The pattern-15 twin line naming
`desk/backfill.py` is on main and `test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it`
passes, so the reopening from 1b68873b has nothing left to build.

## 1 Jan: one word withdraws the hundredfold days in pounds (data-hundredfold-there-and-back-is-withdrawn-by-one-step, RB-854)
`store_repair.py HUNDREDFOLD [WRITE]` reads every line the store holds, asks no source, and withdraws
from each pound line the stretches of at most five days that stand 80 to 125 times off both sides,
which agree, and are not on a recorded split, move or quote change, or the day after one. Written
only when told WRITE; each day told, the rows kept. It ends by saying how many moves over three times
are still read, and on how many lines. Options and choices: the finder is `store_withdraw.strays`,
now given its gap, side agreement and run length as parameters (its old defaults unchanged), so no
second finder; a dollar line is not withdrawn; a geared line is counted but not withdrawn; a dry run
counts the moves as they would stand after the step. Not yet covered by a test: the day-after-move
exclusion and the rule that a stretch stands further from the line's middle close than its sides
(no store the test fixture builds reaches it); both stay in the code as the box states them. His
words, the box: "One step withdraws every short hundredfold that leaves and comes back in a pound
line, and counts the other jumps for a person".

## 1 Jan: the hourly table names every impossible jump (data-hourly-table-names-every-jump-on-a-watched-line)
"Watched" is read as every line the table is given (the polled lines, traded ones among them), not only
`lines.WATCHED`, which would leave out the traded lines the box is about. Options: cap the row at a few
names (rejected: the box says every day); the row now grows with the count. Same session, the ruling on
data-quality-broker-silence ("always go with recommended"): the pattern-15 twin line naming
`desk/backfill.py` is on main and the 12 Dec note found nothing left to build from 1b68873b, so no
file of it changed.

## 1 Jan: the night asks how far back the free prices go (RB-1035)
The night asks when depth.json is absent, unreadable or over 30 days old. A kept answer in which
the broker told no first day at all is asked again the next night and said in the night's words.
Options: keep it 30 days (a gateway down one night would mark pages short for a month) or ask
again; took the second, by his words "please always go with recommended to avoid waiting for me
to attend". The gap of data-quality-broker-silence is already recorded closed above.

The night calls `lab.depth`'s command through `lab/depth_due.py`, loaded by name as `stand` does:
an import line put the ladder's folds under the research list and lost every rung (unit red on
#9490). Options: move the folds' YEARS (another lane's file) or load by name; took the second,
same standing words.

## 1 Jan: a history given whole, its first dollar days (data-history-given-whole-first-days-refused)
By his standing words "please always go with recommended to avoid waiting for me to attend". Taken
over from 02b77497d, whose read-only trial on the store's 369 plain pound lines showed that "the
unit of the more days" with no limit refuses 409,526 of 2,006,027 days (one true fall the size of
the pound's rate, ADM 14 July 2022, drops a whole side). Options: no limit; a stretch of at most
`BLIP` (20) days is refused and a longer one shows the line's unit; 5 days. Took `BLIP`: 2,192 days
refused on a first fill. Cost: a longer dollar stretch is kept, as before. The judging is in
`bars_pound.in_dollars`; the writer words its own refusal, so `bars_refused.py` is unchanged. The
older checks plant dollar days as rows held from before the check (`planted`, one home in
`test_store_repair.py`). The data-quality-broker-silence ruling in the brief is already closed above.

## 1 Jan: the night's data line says how many London funds answer (RB-1219)
The count is the London funds command's own first line, run inside the night on the same store; a
refusal or a store it cannot read says "could not tell" with why, and the night carries on. To stay
under the file cap, `_held` was folded into its three callers and some docstrings shortened. The
data-quality-broker-silence ruling under his words "always go with recommended" was handed again:
the pattern-15 twin line is on main and the 12 Dec note left nothing to build, so nothing changed.

## 1 Jan 2027: the owed rolls are made before the fetch (data-store-fill-builds-every-owed-roll)
Decided on his standing ruling ("always go with recommended"). The owed rolls ask the broker
nothing, so they are outside the page cut and made first, in at most half the batch's time; those
not reached are tried again after the fetch. A slow one rests its line and the asking goes on,
but no roll follows it that batch (the writer was held), as before.
The data-quality-broker-silence ruling (reopen from 1b68873b in `desk/backfill.py`) needs no change:
main already refuses a silent gateway's day (`backfill._broker` catches `OSError`, which holds
`TimeoutError`; `test_backfill.py` drives it), and the box is no longer in the plan.

## 1 Jan 2027: dollar days held first give way to the pound days (data-held-dollar-days-give-way-to-more-pound-days)
Decided on his standing ruling ("always go with recommended"), the card's own rule: where the days
one write gives agree among themselves and outnumber the held days standing apart from them by the
pound's rate, and those held days are not the broker's, the held days are withdrawn and named
("FAULT ... in dollars, outnumbered by the N pound days given beside it: withdrawn, still stored"),
their rows kept. The judgement is desk/bars_outnumbered.py, the writer's withdrawal runs in the
round before the given days are judged (desk/bars.py `_in_unit`).
Choices taken: the held days read are the nearest 21 either side, not withdrawn (BLIP + 1), read
with their held flag cleared, so a run shows its unit only by its length, as the judge already
does for a run over BLIP; a tie withdraws nothing; a recorded split, move or change of quote on
either side, a geared or other-currency line, the broker's held days, and no stored pound rate are
judged as now. A write split into two writes (an archive write over the broker's days) is judged
per write: a known limit, not yet seen in the store.
Blind reviews (BLOCK on ccde4b3, then 87204f4): held days inside a write's span are read too.
Count alone picked the side, so a longer dollar write withdrew true pound days. Decided on his
standing ruling: a held day is withdrawn only where its close is above the nearest given close (a
pound buys more than one dollar, so dollar figures are the higher); else judged as before.

A store read cut at its time (`desk/store_fill.py`, 1 Jan 27): said by name as a FAULT, what was held before stands, a kept hole stays owed; the first look cut asks nothing. Options: end the pass with the error (rejected: the batch landed is lost); taken: name and go on. His words: "always go with recommended".
