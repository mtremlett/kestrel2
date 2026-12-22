# Decisions

Dated, with what was decided, why, and the evidence. Every change to a golden number and
every new dependency appears here. A decision contradicted by the tree is a defect.

---

## 2026-11-13 — start again, in a new repository

**Decided.** Build the desk afresh here rather than repair the predecessor in place.

**Why.** Measured on the predecessor the same day: 438,466 lines of product code in 460
files; 400,000 lines of test across 2,054 files, 1,218 of them named after the session
that wrote them; 2,221 tests set aside as known failures; 27,983 commits in thirty days
of which 14,387 were automatic checkpoints; 1,367 work cards created in six weeks against
10 of 64 requirements proven. Its daily trading run could reach 352,000 lines of code.

Its own clean core had already been tried in place: capped at 2,000 lines in September,
it was still 2,331 lines two months later — the cap held. It leaked in exactly one place,
when the code that ran it each day was put outside the capped folder on 29 October, and
that file was changed 54 times afterwards. **A hard limit worked; the failure was that
there was an outside.** Hence a repository where there is no outside.

**By.** The operator, in conversation, reversing his ruling of 8 November that nothing
would be rebuilt elsewhere.

---

## 2026-11-13 — the repository is public

**Decided.** Public, not private.

**Why.** The guards are only real if they are enforced somewhere a session cannot reach,
and GitHub's branch rules are not available on a free private repository. This was tested,
not assumed: creating the rule on the private repository returned "Upgrade to GitHub Pro
or make this repository public". The operator chose not to pay.

**The cost.** Anyone can read the code, strategy logic included. No price data, position,
account record or credential ever enters the repository, and a guard checks that on every
change.

---

## 2026-11-13 — twelve guards, each proven by breaking it

**Decided.** No guard counts until a deliberate violation has been shown to trip it.

**The evidence.** Twelve mistakes made on purpose. Eleven were caught. The one that was
missed was the guard against reaching live money: it excused any file containing the word
"never" anywhere, and the core package says it in ordinary prose, so the guard had been
passing green while doing nothing. A second guard had the same shape — a file containing
the words of its own escape hatch excused itself entirely.

Both were rewritten to judge one line at a time, and the words they search for are now
assembled from pieces so that a guard never flags its own source. Re-run: twelve of
twelve caught, the tree restored, the check green.

**Why it is recorded.** It is the reason A7 exists in the canon. Nothing in the reasoning
found this; driving it against a real mistake found it in ninety seconds.

---

## 2026-11-13 — the declared environment has one home

**Decided.** `requirements.txt` is the only list of dependencies. Three to begin with:
ruff, mypy, pytest.

---

## 2026-11-13 — the seven scenes are approved

**Decided.** The seven scenes in `docs/SCENES.md` are the scoreboard. They change only
with the operator's approval.

**His words.** In chat, Friday 13 November 2026, about 11:55 UK time, answering that the
seven scenes were waiting on his approval: "i approve all."

---

## 2026-11-13 — the scenes are a ratchet, not a known-failing list

**Decided.** `check.py` judges the scenes this way: each scene passes, or it stops at a
part of the desk that raises NotImplementedError because it is not built yet. Any other
failure is red. The number of passing scenes must equal the one `docs/PLAN.md`
publishes, so a passing scene that regresses is red, and so is a new pass nobody
recorded.

**Why.** The plan says to write the scenes as failing tests, the canon says the check is
always green, and a guard forbids marking any test as expected to fail. Without this
rule, seven honest failing scenes would turn main red until phase 2, and nothing could
merge. With it, a scene can only be "failing" in one way — the desk is not built yet —
and that list of unbuilt parts is kept by name in `docs/STATUS.md`.

**The cost.** It trusts the error's name: a test raising NotImplementedError itself would
count as unbuilt. Recorded in `docs/STATUS.md`. This change touches a guard
(`check.py`), so it merges only with the operator's approval.

---

## 2026-11-13 — the desk's shape is set by what the scenes call

**Decided.** Seven core modules, each owning one thing, registered in `manifest.toml`:
`lines` (the instrument master), `store` (the one price store and its writer),
`strategy` (the five frozen strategies, a decision for every line and day in one pass),
`orders` (sizing from the one capital number, the order and its stop, the pre-trade
gate), `broker` (the pretend broker with faults), `book` (the ledger under the broker's
ids, and the book built from the broker) and `day` (one day run, published, replayed).

**Why.** Writing the scenes as tests means writing the calls they make. The records are
real; every behaviour raises NotImplementedError until its phase. An order without a
stop cannot be constructed, and a day's costs cannot be recorded with a line missing:
both are made impossible by the types rather than checked afterwards. There is no
separate replay: replaying a day is running it again from the same saved data into a
fresh folder, and scene 7 requires the records to be identical.

**Reviewed.** A reviewer that never saw this reasoning read the scenes against
`docs/SCENES.md`. Its one blocking finding (scene 3's smaller capital could be legal for
a correct sizer) and the weak ones that let a wrong desk pass — the send path not
passing the gate, stops unchecked for size and level, profit not tied to the fill
prices, a replay that could read back its own record — were fixed before commit. What
it found and was not fixed is listed in `docs/STATUS.md`.

---

## 2026-11-13 — the size rule holds unit tests to the product, from the first line

**Decided.** The guard `test_tests_never_outgrow_the_product` compares the lines of
`tests/unit/` with the lines of `desk/` and `lab/`, with no exemption below 200 lines.
The guards and the scenes are no longer counted. The budget key is now
`unit_test_lines_may_not_exceed_product_lines`.

**Why.** Counting every test made the rule red the moment the scenes were written before
their code, as the canon requires: 502 test lines (282 of guards, 220 of scenes) against
303 of desk outline. What grows one test per bug is the unit tests. The guards and the
scenes are fixed in number and change only with his approval.

**By.** The operator. A session proposed it and was refused when it tried to make the
change itself: loosening a guard is his call. Asked in chat on Friday 13 November 2026
whether to count only the everyday tests (option A), his words: "Yes, option A".

**The evidence.** Driven in a throwaway copy: untouched, the guard passes; with 401
lines of unit test against 303 of product, it fails with "unit tests 401 lines > product
303 lines".

---

## 2026-11-13 — sessions merge their own pull requests when the check is green

**Decided.** A session merges its own pull request (`gh pr merge --squash`) when the
`check` job is green on the pull request's last commit. The operator is not asked to
approve merges. A pull request that LOOSENS a guard (`BUDGET.json`, `manifest.toml`,
`tests/guards/`, `check.py`, `.github/`) still waits for his plain-English yes in chat,
asked as a business question with options and a recommendation, never "review this".
Tightening a guard merges like any change.

**His words.** In chat, Friday 13 November 2026, about 12:46 UK time: "operator asks
that they are not required to approve merge requests. can the mentor do this for me? ...
i am not the expert, so how would i know if there was an error. there is no point in
asking me to check this and approve. you must do this via your guardrails and checks.
please confirm."

**Made a guard, not a promise.** GitHub's ruleset `main-guard` required a pull request
and a squash, but not a passing check, so a session could have merged red. Asked once
whether GitHub itself should refuse a merge whose check has not passed, his answer at
about 12:53: "Yes, add it (Recommended)". The ruleset now requires the `check` job
(GitHub Actions) to pass before any merge to main.

**Driven red.** Pull request #5 added an unused import, a deliberate lint failure. The
check failed on GitHub, GitHub reported the pull request BLOCKED, and `gh pr merge
--squash` was refused: "the base branch policy prohibits the merge". It was closed
unmerged. Not tried: whether the owner's account could force it through as an
administrator. Trying it risks merging red, and it is the reason a second, non-admin
account is recommended before unattended work.

---

## 2026-11-13 — the A-GATE test

**Decided.** The requirement, as written in `docs/PLAN.md` phase 5 (AG-01 to AG-06). A
strategy set passes A-GATE only when all of these hold:

| id | condition |
|---|---|
| AG-01 | It passed the ladder first: luck-corrected for every trial it was picked from, after costs, judged on its worst fold, over years of history, not weeks. |
| AG-02 | Sixty consecutive trading days on paper, through the one engine, average at least £100 a day net of every cost (commission, spread, slippage, currency, UK tax), priced under the broker it trades. |
| AG-03 | The paper result sits inside the range the history predicted for a sixty-day stretch. A paper run far below it fails, however it ended. |
| AG-04 | Its net profit over the sixty days is more than the same capital would have made simply holding the market over the same days. |
| AG-05 | The money never falls more than £1,500 below its highest point during the sixty days. |
| AG-06 | Every one of the sixty days reconciled with the broker, no safety rule overridden, no halt bypassed. |

**Why the luck correction sits on the history, not on the sixty days.** Sixty days is
too short to separate skill from luck on its own: proving it from paper days alone needs
a yearly Sharpe above 3, which the canon treats as a red flag. So the history proves the
edge after counting every trial, and the paper days prove the live desk earns what the
history said it would.

**Shortened to thirty days only if all of these hold, fixed now, before any result:**
an average of at least £150 a day net over the thirty days; the money never more than
£750 below its highest point; at least twenty completed trades; the best three days
together under a third of the profit; and AG-01, AG-03, AG-04 and AG-06 as above. Any one
missing and the run continues to sixty days. These numbers are not changed after a
result has been seen.

**His words.** In chat, Friday 13 November 2026, about 12:46 UK time, agreeing the
sixty-day test: "i agree. if we are working will and the P&L can reflect a good
framework and good strategies then we could tune this to 30days, but only if conditions
were excellent." Offered three definitions of "excellent" at about 12:53, he chose
"Strong (Recommended)"; offered three limits for the fall from the highest point, he
chose "£1,500 (Recommended)".

**Replaces.** "Ten consecutive £100 days", close to unreachable for an honest edge.

---

## 2026-11-13 — one Telegram line for each change that lands on main

Built 13 Nov. The hourly report has since taken its place; the entry's options and reasons are in git.

## 2026-11-13 — the twenty lines: ten in London, ten in the US

**Decided.** The twenty frozen lines are ten on the London venue and ten in the US,
all London lines priced in pounds and all US lines in dollars:

| London | US |
|---|---|
| 3LGO WisdomTree Gold 3x daily | AAPL Apple |
| 2MU Leverage Shares 2x Micron | TSLA Tesla |
| SMGB VanEck Semiconductor | NVDA Nvidia |
| IITU iShares S&P 500 Information Technology | SPCX SpaceX |
| VHYG Vanguard All-World High Dividend | MSTR Strategy |
| 5QQQ Leverage Shares 5x Nasdaq 100 | AMD Advanced Micro Devices |
| IB1T iShares Bitcoin | SPY S&P 500 |
| ISF iShares Core FTSE 100 | QQQ Nasdaq 100 |
| VUSA Vanguard S&P 500, in pounds | MU Micron |
| SGLN iShares Physical Gold | GLD Gold |

**How each was checked.** Each ticker in the free archive, 13 Nov; his answers chose AAPL, IB1T, 3LGO in pounds and the seven yardsticks (AG-04).

**Leverage, told to him before anything trades it.** 3LGO is three times gold's daily
move, 2MU twice Micron's, 5QQQ five times the Nasdaq's. They reset daily, so a 20% day
empties a 5x line and a choppy market bleeds them even when the index ends flat. Phase 2
asks him how they are sized.

**His words.** In chat, Friday 13 November 2026, about 13:24 UK time: "10 uk and 10 us.
uk includes 3lgo.l, 2mu.l, smgb.l, iitu.l, vhyg.l, 5qqq.l , 1b1t.l . us includes: aalp,
tsla, nvda, spcx, mstr, amd."

---

## 2026-11-13 — London's auction prices, and old bad days

**Found.** The ten US lines came in clean from 2010. All ten London lines were parked: on up
to a quarter of their days the free archive's open or close sat outside the day's range (likely
its auctions), and one old bad day parked a line for good.

**Decided, first.** An open or close no more than 3% outside the day's range is taken as
the official price, and the range is stretched to hold it; further out, the bar is still
refused. A stop is then judged as if the price reached that open or close, which errs
toward a stop being hit. The rule applies on both venues; the US lines have no such day.
Asked how to treat those days, with three options, he chose "Trust the close, small gaps
(Recommended)".

**Decided, second.** A bad day older than the last sixty trading days is removed and
listed in the line's record, and no longer parks it; anything wrong in the last sixty
sessions still does. A step in the price that the archive did not adjust parks the line
however old it is, because it makes every bar before it wrong. Asked, he chose "Drop old
bad days, hold back on recent ones (Recommended)". A run of up to twenty days a hundredfold out of
line with the days either side (pence among pounds) is bad days, not a step; any other fall
and recovery is kept and parks, since a leveraged line can lose 40% and win it back.

---

## 2026-11-13 — leveraged lines sized by what they control; phase 2 begins

**Decided, first.** When the desk sizes an order in a leveraged line, the money counts
times its leverage against every limit: £1,000 in 5QQQ (5x) counts as £5,000, in 3LGO
(3x) as £3,000, in 2MU (2x) as £2,000. Each line then puts the same real risk on the book,
and its stop sits correspondingly closer. Built with sizing in phase 2; the leverage of
each line becomes a fact in the instrument master, never read from its name.

**Decided, second.** Phase 1's data is done (sixteen of twenty lines clean, four parked
with named reasons) and the desk moves to phase 2: strategies, sizing and the pretend
broker, in simulation only. `BUDGET.json` names `2-money-sim`, whose ceilings - 7,000 lines
of desk code in 45 files, 1,500 of lab - were agreed before phase 0 began. This raises a
guard's ceiling, and his answer below is the plain yes it needs. The four parked lines are
brought back along the way.

**His words.** In chat, Friday 13 November 2026, about 14:00 UK time. Offered three ways
to size the leveraged lines, he chose "Size by what they control (Recommended)". Offered
phase 2 now or one more data session first, he chose "Move to phase 2 now (Recommended)".

---

## 2026-11-13 — the five frozen strategies: five textbook rules

**Decided.** The desk's five daily strategies are five published rules at their authors'
settings, long only, untuned (`desk/strategy.py`):

| name | the rule |
|---|---|
| `rsi2_pullback` | Connors (2008): buy when the close is above its 200-day average and the 2-day RSI is under 5; sell on a close above the 5-day average |
| `bollinger_pullback` | Bollinger, 20 days and 2 deviations: buy a close under the lower band; sell a close over the 20-day average |
| `breakout_20_10` | The Turtles' system 1 (Faith, 2007), on the close: buy a close over the highest high of the 20 days before; sell a close under the lowest low of the 10 days before |
| `trend_50_200` | Buy the day the 50-day average crosses above the 200-day; sell the day it no longer is |
| `supertrend_10_3` | Seban's Supertrend, 10 days and 3 average true ranges, as the common reference script carries its bands: buy a close over yesterday's upper band, sell one under yesterday's lower |

**Why.** At this stage they prove the machine, not an edge; whether any earns money is the
ladder's question (phase 4) before any money depends on it. Published settings leave
nothing tuned, so nothing was picked from trials, and each can later be checked against
its author's own published results.

**The template.** A rule is shown one bar at a time after its close and says whether it
wants to be in the market; it is never handed the series, so it cannot read a later bar.
The template turns each change of mind into a buy or a sell and every other day into a
hold. Each starts out of the market.

**The evidence.** Each rule buys and sells on the day worked out by hand in its contract
test, ties included: a close exactly on the Supertrend's band holds, and a pullback
exactly on the 200-day average does not buy. A second implementation, written by a
separate agent from the rules above without seeing the desk's code, found identical trade
days for all five on sixty 1,200-day walks, whose prices sit on a 25p tick and whose
open, high and low fall unevenly about the close, and on the hand-made series. Seven
series' days are pinned in `tests/unit/test_strategy.py`: walk 1, plus each walk or
short jumpy series that was the first to show a wrong rule the others let through.

Forty-five deliberate breaks were driven, each from a copy of the tree whose own tests
first passed: every window one day long or short, every "over" turned into "at or over",
the wrong deviation, band width, smoothing or its seed, true range, band carry or price
the bands sit on, too few digits, the caller's arithmetic leaking in, the 50/200 buying a
cross it never saw, selling what it did not hold, and the template peeking one bar ahead.
Forty-four are caught. The one that passes, an RSI "at or under 5" for "under 5", cannot
differ: in this arithmetic the RSI never comes out at exactly 5.

**Reviewed.** A blind reviewer found no look-ahead and no rule off its definition, but
showed wrong rules passing the first tests: the test walk's bars were symmetric about an
open equal to the close, so a window a day off, the close read for the middle of the
range, or a tie broken the wrong way could not show. The walk was rebuilt, the second
implementation re-run, and the series that catch each one pinned. One run of the breaks
was first read as all caught when its starting tests were themselves failing; the breaks
are now run only from a passing start. The reviewer's minor points were taken: the
Supertrend script is named, an impossible state raises instead of quietly holding, and
the rules run under one stated arithmetic whatever the caller has set. What it found for
later scenes is in `docs/STATUS.md`.

**His words.** In chat, Friday 13 November 2026, offered five textbook rules, the old
desk's four plus one, or his own five, he chose "Five textbook rules (Recommended)".

---

## 2026-11-13 — the scenes' rehearsal data is to be lengthened

**Found.** On the scenes' six weeks of made-up prices, none of the five rules ever buys:
they need 20 to 200 days of history first, then a breakout or a sharp dip, and the
rehearsal prices only drift gently. Scene 5 needs a complete buy and sell, so it cannot
pass on that data.

**Decided.** The rehearsal data becomes about fourteen months of made-up prices with a
steady rise, a sharp dip and a breakout, still tiny, fixed and identical on every
machine, so that all five rules can buy and sell. Every scene still passes or fails for
the same reasons it does today. It is done before scene 5 is attempted.

**His words.** In chat, Friday 13 November 2026, offered longer rehearsal data, one dip
in the six weeks, or deciding later, he chose "Longer rehearsal data (Recommended)".

---

## 2026-11-13 — auto-merge: a green pull request lands with no one present

**Decided.** GitHub's "allow auto-merge" is on for this repository. A session arms it when
it opens its pull request (`gh pr merge --squash --auto`), and GitHub merges the pull
request the moment the required `check` passes on its last commit. Nobody has to be
present for the merge.

**Why.** Until now a session had to stay until GitHub finished the check and then merge
by hand, and when it could not wait, the merge waited for him. His words, in chat on
Friday 13 November 2026, after #12 waited on him: "can we switch this on so you do not
need me to attend?"

**What does not change.** The ruleset `main-guard` still requires the `check` job, squash
merges only, and has no one who may bypass it; auto-merge waits on exactly that rule. A
pull request that loosens a guard is still not armed until his plain-English yes. The job
that names a touched guard on a pull request only warns; it never blocked a merge, by
hand or now.

**Driven red.** Pull request #13 added an unused import, a deliberate lint failure, and
had auto-merge armed. Both runs of `check` failed; GitHub held it BLOCKED and did not
merge it. It was closed unmerged and its branch deleted.

**The cost.** An armed pull request stays armed: anything a session pushes to that branch
afterwards merges too once it is green. Sessions push to their branch only what they mean
to land.

---

## 2026-11-13 — a fifth to each holding, and a stop where its market has fallen 10%

**Decided.** The desk sizes a buy from the one capital number (`orders.Settings.capital`):
at most five holdings, each costing at most a fifth of the capital, a leveraged line
counted at what it controls. Of £10,000, a plain line may take £2,000, 3LGO £666.67, 2MU
£1,000 and 5QQQ £400. The stop is set when the order is made, where the market under the
line has fallen 10%: 10% below the price on a plain line, 20% on 2MU, 30% on 3LGO, 50% on
5QQQ. So the most any one stop loses is about 2% of the capital, on every line alike. The
sizer takes the most whole shares whose full cost fits, and the pre-trade gate refuses an
order that costs more; both read the same number (`_room` in `desk/orders.py`).

This settles what the ruling above, "leveraged lines sized by what they control", left
open: its "stop correspondingly closer" holds in money, not in price. The stop sits at the
same fall of the market, so on a leveraged line's own price it is further away.

Leverage is now a fact written against every line in the instrument master, never read
from a name and never defaulted: a line cannot be made without it.

**The costs.** An order's cost is priced under Interactive Brokers UK's fixed pricing, read
from its published schedule on 13 November 2026 (`orders.BROKER`): London 0.05% of the
value, at least £3; US half a cent a share, at least a dollar, at most 1% of the value;
dollars bought by its automatic conversion, 0.03% on the rate, commission included. UK
stamp duty is not in an order's cost: the ten London lines are exchange-traded funds and
products, which normally pay none. That is to be confirmed line by line before the day's
record counts UK tax.

**The evidence.** The order tests were seen failing first. Thirty deliberate breaks
were driven from a passing copy: the leverage of one line, the five holdings, the 10%, the
stop's leverage, the room's leverage, the gate reading the whole capital, a cost exactly
equal to the room refused, one share fewer, each fee and its minimum and cap, the
conversion and what it is charged on, a pound line at a rate other than 1. The first run
missed three (a leverage of nought, a cost exactly equal to the room, a rate of nought) and
the second missed one (an exact fit of more than one share); each became a test. The
re-review's checks on entry added four more (a currency, a whole leverage, a capital that is
positive and finite). All thirty are now caught.

**Reviewed.** A blind reviewer found two blocking problems. A pound line accepted any
exchange rate, so an order worth £10,000 could cost "£100" and pass the gate: a pound line
now requires a rate of exactly 1. And "at most five holdings" is checked nowhere, because
the gate cannot see the book: it is recorded in `docs/STATUS.md`, to be built with the
book. Its minor findings were taken (conversion on the commission too, bad inputs refused
on entry, leverage required, the missing tests), or recorded. A second blind reviewer read
the repairs and found nothing blocking; its three minor findings, inputs that slipped past
a check on entry (a currency other than pounds or dollars, a leverage of 2.5, an infinite
capital), are each now refused and tested.

**His words.** In chat, Friday 13 November 2026, about 15:05 UK time. Offered a fifth each
with a 10% stop in the market's terms, a tenth each, the same 10% on every line's own
price, or a stop set from each line's own swings, he chose "Fifth each, 10% stop
(Recommended)".

---

## 2026-11-13 — the Telegram line is short: the phase and its step

**Asked** (13 Nov): "for the telegram messages, can you make each much shorter and to the point? just phase or
sub-phases?" Decided: one line under sixty characters, the phase's ticked steps and the scenes, read from
`docs/PLAN.md`'s phase checklists, proven then by eleven deliberate breaks. Its head is superseded on 10 Dec
(the two outcome numbers head every report); the full entry is in git history.

---

## 2026-11-13 — the week's usage on every Telegram line

**His choice.** In chat on 13 November, offered ways to see how much of his plan's weekly
allowance the desk's sessions use, he chose "Usage on each line, plus stop alerts
(Recommended)". This entry is the first half. The stop alerts are sent by the lane runner
from his PC, not by this line.

**How.** GitHub cannot see his plan's usage, so the figure travels in the pull request.
Each lane run writes one line in its pull request's description, exactly
`Weekly usage: 21%`. `announce.py` reads it from the merged pull request's description,
which comes back from the call to GitHub it already makes, and adds it to the line:

    kestrel2 · Phase 2 · step 3 of 6 done · scenes 4/7 · usage 21% (#16)

**Never a guess, never a red job.** A pull request made by hand has no such line, and its
Telegram line says `usage n/a`. So does a line that is not exactly of that form: words
before or after the figure, no percent sign, a fraction, digits in another script, or a
figure over 100. The figure is read only from a line of its own, so a sentence that
mentions weekly usage is not taken for it. Two such lines also give `n/a`: an example
quoted beside the real one, or a stale figure left in, could say different things, and
picking one would be a guess. A missing figure never stops the job; everything that stopped
it before still does.

**A snapshot.** The figure is the usage when the pull request was written, not when it
landed. A lane run merges within minutes, so the two are close; a hand-made pull request
has no figure at all.

**Longer than sixty characters.** The usage figure adds about twelve characters. The
length check on the live plan's line now allows 72. That is a change of requirement, his
choice of usage on each line, not a test loosened to pass.

**Proven.** Fourteen deliberate breaks were each caught by `tests/unit/test_announce.py`:
a figure over 100 let through; 100% refused; the figure found partway along a line; no
percent sign needed; words after the figure accepted; a Windows line ending refusing the
figure; only the description's first line read; a missing figure shown as 0%; 0% shown
as n/a; the usage left off; an empty description failing the job; the first of two lines
taken; digits in any script accepted; the figure taken from another pull request. The
earlier eleven breaks are still caught. The tests stay within the product's size: one
test was folded into another, and a duplicate case dropped, to fit.

**Reviewed.** A blind reviewer found nothing blocking. Its one medium finding was taken: a
description holding both an example line and the real one used to give the first figure,
and now gives `n/a`. So were two minor ones: digits only from 0 to 9, and a test for
spaces after the figure. Its point that a line naming two phases and the usage runs to
about ninety characters is accepted; such a merge is rare.

## 2026-11-13 — three lanes, each a chain of sessions, day and night on his PC

**Decided.** The desk is built by three lanes at once: MONEY (scenes 4 to 7), DATA (the
rehearsal data, the parked lines, the store's open findings) and LADDER (phase 4). Each
lane is a chain of Claude Code sessions, each starting as soon as the one before it ends,
each in its own fresh copy of main. A runner on his PC starts them, outside this
repository (canon A3: tooling lives outside the tree), launched by a Windows scheduled task
when he logs on. Each lane owns its files and its own sections of the shared documents
(`docs/PLAN.md`), so their pull requests never touch the same lines.

**His words**, in chat on Friday 13 November 2026: "i need each session chained onto the
next, to run 24x7, whilst watching token use". Asked where, he chose "On this PC"; how many
lanes, "Three lanes (Recommended)"; which account, "Start on my account now" (the second
GitHub account stays an open question); what sessions may do unasked, "Bypass all
checks"; and what they may spend, "Plan limits, never extra (Recommended)".

**What this means.** No session buys usage beyond what his plan includes: when the plan's
limit is reached, every lane waits until it resets and then carries on. A lane stops, and
leaves a note in the runner's report, after two sessions in a row that land nothing or end
red (canon A8). Sessions never dial the live port, never touch the predecessor's folders
or its scheduled tasks, and everything they do is paper.

**The cost.** Three lanes draw on one plan, so each moves at about a third of the pace one
lane would when the plan's limit binds. Parallel work can be green apart and red together;
the next decision closes that.

## 2026-11-13 — nobody is watching a lane, so it decides for itself

**Decided.** A lane session that meets a question of intended behaviour decides it itself,
as the desk's mentor, from the north star, the scenes and his past rulings. It writes the
options, its choice and the reasons in its lane's part of this file, and carries on. It
still stops for what is his alone: going live, credentials, spend, permissions, moving the
phase, and loosening a guard. Then it writes the question, with options and a
recommendation, in its STATUS section, and lands what it has.

**His words**, in chat on 13 November 2026: "i am not the expert. you know the north star
and goals and requirements, so, as the elite desk mentor, you can make the decisions.
remember this is all paper trading and not real money".

**The cost.** A decision he would have made differently can stand for a while. Each one
is in this file with its options, so he can overturn any of them in a sentence.

## 2026-11-13 — a branch must hold everything on main before it merges

**Decided.** The ruleset `main-guard` now requires a pull request's branch to be up to date
with main before it merges ("require branches to be up to date", GitHub's strict status
checks), on top of the green `check` it already required. A tightening, so it merged like
any change.

**Why.** Three lanes now open pull requests side by side. Two can each be green on their
own and red together: one lengthens the rehearsal data while another writes a scene that
assumes the old length, or both add unit tests that together pass the product's size.
Before this, GitHub would merge both and main would go red with no Telegram line to say so
(the line waits for a green check on main). Now the second waits until it holds the first,
and its check runs again on the combination. The runner brings a lane's branch up to date
with main, re-runs the check on the PC, and pushes, so GitHub checks it again before
auto-merge can land it.

**Driven red.** Pull request #16 was built on main as it stood before #15, with a harmless
one-line change. Its `check` passed and GitHub marked it BEHIND. `gh pr merge 16 --squash`
was refused: "the head branch is not up to date with the base branch". Armed for
auto-merge, it stayed BEHIND and did not merge. It was closed unmerged and its branch
deleted. The ruleset still lists no one who may bypass it.

**The cost.** Each lane's merge can make the other lanes' open pull requests wait for one
more check run, about two minutes each.

## 2026-11-13 — the lanes' models: quality first, then measure

**His ruling**, from options: "Quality first, then measure (Recommended)". Every lane run
is Claude Opus 5.5, at high effort on MONEY and medium on DATA and LADDER. Inside a run,
chores (rebasing, document lines, driving the deliberate breaks) go to helpers on Claude
Sonnet 5.5; blind reviews stay on Opus. The usage log keeps each run's model, effort and
tokens, and the runner's report gives tokens per landed pull request per lane, so after
three nights the choice can be compared and changed.

## 2026-11-13 — the runner's own Telegram lines, and the week's usage

**His ruling**, from options: "Usage on each line, plus stop alerts (Recommended)". Each
lane run's pull request carries `Weekly usage: N%` on a line of its own, the highest weekly
window. The session writes it, and the runner writes it again from the plan's figure when
the run ends. The runner sends its own line when a lane pauses at the cap, stops after two
failed runs, stops for any watch below, finishes its book, or stops for a decision that
is his alone. It reads the bot key and chat id from a file beside the runner on his PC,
which he copies there himself. The key never appears in a log or on a command line, and
sessions are walled off from that folder.

## 2026-11-13 — no nesting

**His ruling**, from options. A lane run never starts another session or another runner;
helpers inside a run are fine. That means three lanes, one process per lane at a time, and
nothing more. The runner holds a lock per lane and refuses a second process for a lane
that a live process holds. It refuses a second runner. Sessions are denied the commands
that start Claude or the runner.

**Driven.** A lane held by a live process was refused, a lock left by a dead process was
taken over, and the lock was released at the end.

## 2026-11-13 — mechanical guards against doom loops, sprawl and bloat

**Asked** by the operator before the lanes run unattended. Rules in a session's prompt are
not enough. Five guards, each driven against a deliberate violation (canon A7):

1. **A lane changes only its own files, enforced by the check.** A branch named
   `lane/<lane>-...` (the runner names them) may change only its lane's modules (under its
   heading in `manifest.toml`), their unit tests, the files the manifest's new `[lanes]`
   table gives it, and the shared documents. It may also add lines registering its own
   modules. Anything else fails `tests/guards/test_lanes.py`: another lane's code, a
   guard, CLAUDE.md, the workflow, or the ownership table itself. Seventeen cases were driven
   in a copy whose main held the guard, and each behaved as intended. The first drive found
   a defect: git's header lines were read as edits, so a lane registering its own module was
   refused. That is fixed. On GitHub, pull request #25 (branch `lane/data-probe`) added one
   comment line to `desk/orders.py`, the money lane's file. The check failed on both its
   push and its pull request: "the data lane may not change ['desk/orders.py']". It was
   closed unmerged.
2. **No change grows the product by more than 300 lines.** Any branch adding more than 300
   net lines to `desk/` and `lab/` together fails the same file's second test. Driven: 300
   passes, 301 fails, on a lane branch and on any other. The phase ceilings stand.
3. **No progress: halt.** A lane whose last three landed pull requests ticked no box in its
   book (for MONEY: and did not raise the scenes count) is halted, with a line to him.
   Driven: two such landings left it running, the third halted it; a ticked box, or for
   MONEY a scene passing, reset the count.
4. **A recurring fix: halt** (canon A2). A landed `fix` that touches a code file another
   `fix` of the same lane touched within its last ten landings halts the lane and names the
   file, so a session he starts records it in `docs/FAILURE_PATTERNS.md` with its guard.
   Driven: a second fix to the store halted the lane and named the file. These did not
   halt it: two fixes touching only documents, a fix after a feature, a fix more than ten
   landings later, and another lane's fix.
5. **A line at 07:00.** Every morning at 07:00 UK he gets one line: scenes passing, desk,
   lab and test lines, the share of fixes in the last 24 hours, the week's usage, and each
   lane's state. If he hears nothing at 07:00, something is wrong: the alarm on silence.
   Built from the live repository on 13 November, it read: "morning · scenes 4/7 · desk
   1,096 lines · lab 166 · tests 1,809 · fixes 2 of 21 in 24h · usage 13% · ...".

Guards 1 and 2 tighten the check, so they merge like any change. Guards 3 to 5 are in the
runner, outside this repository. A lane that finishes its book is halted too, with a line
asking for its next book.

**Gap, recorded.** Guard 1 judges a lane by whole files. It does not check that a lane writes
only in its own section of a shared document; the daily audit looks for that.

**Learned the hard way.** The runner's first stop for these guards ended its own process
and left one session running orphaned (it was ended, and nothing of it was pushed). The
runner now has "drain", which lets each lane finish the session it is in and then stops,
separate from "stop", which ends everything at once. Driven: a drain during a running
session let it finish and record its run. Its copy was tidied and the runner ended, with
no orphan left.

## 2026-11-13 — an independent audit every morning

**His ruling**, from options: "Yes, daily audit". At 05:30 UK the runner starts one fresh
session on Claude Opus 5.5 at medium effort, in a fresh copy of main. It may only read: it
has no tools to edit or write, and only git's and GitHub's reading commands. It reads
every change that landed in the last 24 hours against the canon, the lanes' ownership,
the failure patterns and the size rules. It reports each finding with its file, line,
severity and lane. The report is kept in the runner's logs and summarised after the 07:00
line as "audit: N findings (B blocking)". A blocking finding halts the lane it names until
a session he starts looks at it. It counts against the 80% cap, and is skipped and logged at it.

**Driven.** A copy of main was given one commit, as if from the data lane, with three
planted faults: a store test weakened to a bare truth check, the money lane's file edited,
and his 10% stop changed to 25%. The audit found all three, as blocking. It also found the
commit had skipped the lane's end-of-session record. It halted the data lane (in a scratch
copy of the runner's state) and wrote the line for him. It took 45 seconds; its tokens at
list price came to about $0.30, which the plan pays. Its real share of the week shows in
the usage log from its first morning.

## 2026-11-13 — five lanes, and phase 3 begins alongside phase 2

**His ruling**, chosen from options in chat at about 17:15 UK on 13 November: "Five lanes,
phase 3 now (Recommended)". He decides the phase, so phase 3's work starts now, alongside
phase 2. `BUDGET.json` keeps its phase; only the lab's ceiling moves (below).

- **MONEY** finishes scenes 5 to 7.
- **PAPER** (new) builds phase 3: the real paper-broker adapter behind the same interface
  as `broker.Pretend`, stops resting at the broker, recovery from a restart, then the
  morning and evening messages. Paper port 4002 only. The guard on 4001 stays, and
  sessions are now also refused any shell command that names 4001.
- **DATA** widens to the research universe (below), besides its book.
- **GRID** (from the ladder) builds the fast grid engine. Its parity test against the
  desk's engine on the golden data comes first (canon B2): it matches, or it is removed.
- **RUNGS** (from the ladder) builds the rungs: a planted edge caught and a non-edge
  rejected, luck correction counting every trial, in-sample and out-of-sample folds with
  the worst fold reported, and plateaus over peaks (canon B6).

No two lanes share a file. `manifest.toml` gives each lane its own heading over its
modules, and `tests/guards/test_lanes.py` refuses a lane's branch that changes another's.
The ladder's existing modules (`lab/cell.py`, `lab/batch.py`) go to GRID; RUNGS starts
with none. A branch naming a lane the manifest does not know fails the check, so the old
ladder's branch name cannot slip through unguarded. As the desk's mentor, the session set
PAPER's effort to high, like MONEY's: it is the code that speaks to a real broker. GRID,
RUNGS and DATA run at medium.

**Driven.** Fifteen cases, in a copy whose main held the change. These were refused: rungs
editing grid's module and its test, grid registering under rungs' heading, paper editing
money's broker, money editing the lab, and the old ladder's branch. Rungs and paper each
registering and writing their own module passed.

## 2026-11-13 — numpy, for the lab only

**His ruling**, from options: "Allow numpy, research only (Recommended)". `numpy==2.1.3` is
pinned in `requirements.txt`, and is the one third-party package `lab/` may import
(`manifest.toml`). `desk/` stays standard library, and the wall guard enforces it.

**What it replaces.** The grid runs every strategy's rule over about 1,500 lines, sixteen
years of daily bars and many parameter settings. In plain Python that is loops over every
bar of every cell: rolling windows, cumulative sums, crossings, drawdowns, written and
kept by us, and slower than a night allows. numpy does the same arithmetic on whole arrays,
in tested code we do not maintain. The grid must match the desk's own engine on the golden
data, or be removed (canon B2).

**Driven.** Within the same fifteen: the lab importing numpy passed; the desk importing
numpy and the lab importing pandas were each refused by the wall.

## 2026-11-13 — the research universe: about 1,500 tickers first

**His ruling**, from options: "About 1,500 first (Recommended)". The S&P 500, the Nasdaq
100, the FTSE 350 and about 200 of the most-traded ETFs, daily since 2010, from the free
archive, through the one store's checks. This is a research list, kept apart from the
twenty trading lines in the instrument master: nothing on it is traded. The full 5,000
and more comes after the grid's first pass works. It is DATA's lane objective now,
because the grid needs it.

## 2026-11-13 — the ladder lanes run on Fable's allowance

**His ruling**, from options: "Use them for the lanes (Recommended)". GRID and RUNGS run on
Claude Fable 5.2, which has its own allowance, up to half of the weekly limit. A Fable
reset gives back what Fable used of the weekly limit. He has two Fable resets (to 9 March
2027) and one weekly reset (to 10 December), and clicks them himself.

**How.** The runner reads Fable's window from the same rate-limit report the sessions
give for the week; the plan calls it `seven_day_overage_included`, and it appears only
in Fable sessions (seen 13 November: 2% while the week stood at 15%). The 80% pause stays on the all-models week alone. A session refused on
Fable's allowance pauses only the two Fable lanes. At 90% of Fable's allowance he gets one
line: "a Fable reset would help now". When every lane waits at 80% and the week's reset
is more than twelve hours away, he gets one line: "the weekly reset would help now".

**Driven.** Eighteen cases with the plan's report played back:
- With Fable at 95% and the week at 40%, no lane waited and the Fable line went out once.
- With the week at 82% and twelve hours or more to go, every lane waited, the reset line
  went out once, and the pause was logged.
- With the week at 85% and three hours to go, they waited without the reset line.
- A Fable refusal paused only the Fable lanes.

## 2026-11-13 — the old desk's tasks are all disabled

**His check**, as administrator in Task Scheduler on 13 November: '"Right-click any
KESTREL_ task".....all say "disabled"'. The eight a session could not disable earlier are
disabled too. The PAPER lane may use the shared paper account on that basis; the daily
read-only check of its positions and open orders stays, as the proof each day.

## 2026-11-13 — auto-tune, so the grid can never take the PC down

**His words**: "we need to use auto-tune to make sure we do not run out of cpu or memory.
in the first repo we ran a program called backtest with an argument of '123456'. this
sometimes ran out of memory and crashed the pc." It belongs to GRID, built before the
first big pass. A hard memory ceiling held by Windows itself, not only watched (a Job
Object on the worker processes, about 60% of the 64 GB). Workers sized to free cores: two
of the eight threads left free while markets are open (UK 08:00 to 21:00 on trading days)
for the paper desk and the lanes, one overnight and at weekends. Batches sized from
measured memory per cell, bars read per ticker, never the whole universe at once. Backing
off (fewer workers, smaller batches) under about 25% free memory or above about 85% CPU
sustained, and stepping back up with room. Peak memory and CPU logged for each pass. It is
proven when a deliberately memory-hungry cell is killed by the ceiling, the PC stays
responsive, and the batch carries on. The predecessor's backtest tool is a quarry only.

## 2026-11-13 — SimCity, small, after scene 7

**His question**: when will SimCity work? The old desk's SimCity ran hundreds of whole
trading lives over saved bars with the market shut, with a census so every part of the
desk had a scenario. It goes in MONEY's book right after scene 7, kept small: one command
runs the whole desk's day over all fourteen months of rehearsal data against the pretend
broker with its faults, every night, and writes one record; a census names every part of
the money path and turns red when one has no scenario.

## 2026-11-13 — conformance trades, UK and US, in phase 3

**His question**: which phase runs them? PAPER's, as phase 3's proof that the pretend broker
behaves like the real one. On paper only, on one London and one US line, in each market's
hours: a market buy at the open; the resting stop placed, triggered, and cancelled on a
sale; a partial fill if the paper broker gives one; a rejection. Each real result is
recorded beside the pretend broker's, and the pretend broker is fixed where they differ.
A small matrix, not the old desk's 48 cells.

## 2026-11-13 — Fable's figure is a share of Fable's own allowance: switch at 97%

**The evidence.** From 17:37 to 20:08 every lane ran on Fable. The Fable window the plan
reports (`seven_day_overage_included`) rose from 20% to 33%, 13 points, while the
all-models week rose from 25% to 33%, 8 points. Were Fable's figure a share of the week,
the week would have risen at least as much. So it is a share of Fable's own allowance
(about half the week), and 100% means Fable is full. Switching to Opus at 45% would have
thrown away more than half of the allowance his Fable resets give back.

**His ruling**, in his own chat at 20:12 UK: "Please use all fable tokens and then flip to
opus overnight. I can then reset fable in the morning around 8am". So:
- the lanes stay on Fable until 97% of Fable's own allowance, or until Fable refuses a
  session, then run on Opus;
- no request to press the Fable reset before bed or overnight: at 21:45 the runner only
  logs its forecast;
- "press the Fable reset now" is sent by day only (08:00 to 22:00) at 95% or more, with the
  week's reset more than 36 hours away; so a Fable that filled overnight is asked for at
  08:00. The Fable figure is read every 15 minutes, so the lanes return to Fable as soon as
  the reset shows;
- the weekly 80% pause reads only the all-models window, and stands as ruled, at all
  hours. Asked at 20:16 whether to run up to 95% of the week overnight instead, he answered
  "Keep 80": an option he considered and declined. He accepts that the lanes may pause at
  80% overnight until he presses the Fable reset at about 08:00.

**Driven** in a scratch home: the lanes on Fable at 33% and 96%, on Opus at 97%, and on
Fable when no figure is known; at 14:00, 94% asks nothing and 95% asks once; at 23:00 and
03:00, 99% asks nothing; at 08:00, 99% asks once; at 21:45, Fable at 60% rising four points
an hour and at 96% bring no request, only the forecast in the log.

## 2026-11-13 — the paper account is the old desk's

**His ruling**, from options: "The same paper account (Recommended)". The new desk connects
through port 4002 only, with its own client id. Before the PAPER lane sends its first
order, it must prove nothing else trades that account. Every day it checks the account's
positions and open orders, read-only, against the desk's own book, and flags a mismatch
(scene 6). The old desk's scheduled tasks were disabled, and he is checking the eight that
could not be seen without administrator rights. This is the first box of PAPER's book.

## 2026-11-13 — four gaps closed before the lanes run unattended

**Asked** by the session that set the lanes up, after a pre-mortem of five lanes running
overnight. Each gap is closed in the runner (outside this repository) or in a lane's book,
and each was driven.

1. **The Claude CLI is pinned.** An update overnight could change its flags under the lanes,
   as one version's refusal of Fable did on 13 November. The lanes run one version's own file
   (2.1.323), and their sessions have the auto-updater turned off. The version changes only
   when he runs the runner's update command. That updates the CLI, gives the new version
   one small Fable session, and pins it only if it passes. Driven: the current version
   passed and was pinned. A broken "new version" failed its trial in plain words, and the
   lanes kept the old one.
2. **Cross-lane requests are mechanical.** A lane that needs another lane's file changed
   writes a numbered request in its own STATUS section. The owner records it done or
   declined in its own (the rule is in `docs/PLAN.md`). The runner puts each lane's open
   requests at the top of its next session; a blocking one is the session's objective
   before its own book. The 07:00 line counts them, and one open over a day is sent to the
   operator once. Driven: open, ticked, done and declined requests told apart; a request
   wrapped over two lines read whole; each lane shown only what is asked of it; one line
   per request over a day, not repeated.
3. **IB Gateway is watched, read-only.** Every five minutes the runner knocks on port 4002.
   Every six hours it opens the API's handshake as its own client (917), reads the account
   and leaves. It sends nothing else and never an order. On 13 November the Gateway answered
   on 4002 only (4001 closed), every installation is set to paper, and the account it named
   is a paper one (its id starts DU). Fifteen minutes without an answer (longer than its
   daily restart) sends him one line saying a login may be his to do; its return sends
   another. Driven, with a dead port standing in for a logged-out Gateway: nothing at first,
   one line after fifteen minutes, no repeat, one line on its return. How the desk itself
   handles the daily restart and the weekly re-login is the first box of PAPER's book.
4. **The free archive is not hammered.** DATA's book now asks for slow, resumable fetching
   with backoff and cached raw answers, kept outside every worktree. While the archive
   refuses, the fetcher writes when that began to a file the runner reads; after six hours
   he gets one line, and the lane does other work rather than burn sessions retrying.
   Driven: two hours of refusal sent nothing; seven hours sent one line, once.

**Left with him.** A Windows Update restart overnight leaves the lanes stopped until he logs
in, because the runner starts at his logon. Starting it without a logon would need his
password stored in Task Scheduler, which is his to decide. He is pausing updates instead.

## 2026-11-13 — twelve sessions at once, held apart by claims

**Asked** by the operator at 18:25: "Up to 12 at once (Recommended)". Built by a session
started for it by the one that set the lanes up; the runner is outside this repository.

**How.** MONEY and DATA run three sessions each, PAPER, GRID and RUNGS two each. The runner,
not the session, picks the work: the first box of a lane's book whose note names its files,
whose `after` boxes are done, and whose files no running session holds. Those files are the
session's claim. A box with no note runs alone in its lane. The rule is in `docs/PLAN.md`
("The five lanes"); the claim is enforced in `tests/guards/test_lanes.py`, which reads it
from the pull request on GitHub (or from KESTREL_CLAIM on the PC) and refuses a lane's pull
request without one. The runner also refuses to land a pull request whose `Claim:` line is
not the claim it gave, and reads the worst of the two "check" runs (the push's and the pull
request's), since only the pull request's can read the claim.

**Driven (canon A7).** The guard: 26 cases in a scratch clone, each failing for its stated
reason, among them a change outside the claim, STATUS without claiming it, a pull request
with no claim or two, a claim in a bullet, duplicate ids, an `after` naming nothing or
waiting on itself through others, a note without files or id; and passing for a claim kept, a glob, `*`, a scribe's four documents,
a push run with no claim to read, and a note shown in prose. The runner, with a stand-in for
sessions in a scratch home: 61 cases, among them two boxes on one file never side by side,
a box waiting for its `after`, a carry's files held while its slot is idle, a blocking
request draining its lane first, the memory floor and the grid's cap holding starts, a wider
claim disarmed, a red pull-request run not hidden by a green push run, and twelve slots
working a book through with a peak of nine sessions and no two claims ever overlapping. The
older drives were re-run on the new code; the only misses were words changed on purpose.
On GitHub, once the guard was on main (#69, #70, closed unmerged): a money-lane pull
request claiming `desk/day.py` and changing `desk/orders.py` failed its pull-request check
on exactly that, and GitHub showed it BLOCKED although its push run was green; the same
claim changing only `desk/day.py` was green and CLEAN. A first attempt from the guard's own
branch was refused by the older lane guard, rightly, as a lane editing a guard.

**Reviewed blind.** An independent reviewer found one blocking fault and six major ones, all
fixed and driven: after a restart two slots could carry one pull request; two landings at
once could lose a tick; GitHub not answering could free a claim whose pull request was open;
two globs covering one file did not clash; a session arming its own merge could land before
the runner read its Claim line (the runner now arms it, only after); two slots could swap
pull request descriptions; a lane with nothing it may start sat idle untold.

**Found on the way.** Taking over a lock left by a dead runner held the log's lock and then
waited for it: every lane would have hung after a hard stop. Fixed (a re-entrant lock) and
driven.

## 2026-11-13 — his hours, the before-bed reset, and the keeper's rounds

**His words**, relayed 13 November evening: "operator will typically sleep from 10pm to 8am.
operator will have smartphone and can approve things when requested."

1. **His hours.** From 22:00 to 08:00 UK a change's Telegram line is not sent; GitHub's job
   records it instead (`announce.py`). The runner's own news lines (the runner back, an
   outage over, a drain, a request waiting a day) wait too. At 08:00 one message carries
   the morning line, the audit's line, every change that landed overnight and the held
   lines. The audit moves from 05:30 to 07:30 and the morning line from 07:00 to 08:00, so
   both arrive when he wakes. Anything that needs him goes at once, at any hour: a reset to
   press, a Gateway login, a decision, a lane halted, a crash, the keeper missing rounds.
2. **The before-bed reset.** At 21:45 the runner forecasts the night from the last three
   hours' rate. If the lanes would reach the 80% pause before 08:00, it asks for the weekly
   reset before he sleeps, when the week is at 25% or more, its reset is more than 36 hours
   away, and the weekly reset is unused and unexpired; once a night. So a night is not lost
   to a pause nobody could answer. Fable is never asked for before bed: his ruling at 20:12
   is to use all of Fable, run on Opus overnight, and reset Fable at about 08:00.
3. **The five-minute keeper.** Once DATA's `desk/keeper.py` is on main, the runner runs
   `python -m desk.keeper` from a copy of main every five minutes, 08:00 to 21:00 UK on
   weekdays (London opens at 08:00, New York closes at 21:00). The keeper reads the
   calendars itself and exits at once when no venue is open, so holidays need no second
   calendar in the runner. Plain code, no Claude session, no tokens. Two missed rounds in
   a row reach him at any hour. DATA's sessions are told this contract.

**Driven** in a scratch home, 25 cases: news held at night and sent by day, what needs him
sent at once at 23:10, the 08:00 message carrying the night and clearing what was held, the
night's idle hours 22:00 to 08:00; the forecast asking for each reset when the pace crosses
the line before 08:00 and not when it is too small to matter, too slow, within 36 hours of
the week's reset, already used, or with no readings, and once a night; the keeper not run
outside its hours, at a weekend or before it exists, a round done, failed or hung, two
misses told at once even at night, and its return held for the morning.

## 2026-11-13 — the runner restarts without a drain; the doctor takes the recommended option

**Why.** Four drains this evening each idled lanes for up to 45 minutes while the last
sessions finished: the opposite of the pace he asked for.

**How.** A restart ends the runner once nothing is half done; the next runner adopts each
recorded session and lands its pull request. Driven: 15 cases.

**His standing ruling**, via #90: "please always go with recommended to avoid waiting for me
to attend". When the doctor finds a halt is a decision for him, it takes the recommended
option, restarts the lane and tells him in one line why. Going live, credentials and spending
money still wait for him, as does a lane the doctor has already restarted twice that day.
Driven: 11 cases.

## 2026-11-14 — boxes that wait; requests the runner opens; the desk's jobs; the check's turns

**Why.** At 08:00 three lanes had halted overnight (DATA 21:37, GRID 01:51, RUNGS 07:19), only
5 of 12 sessions ran, and the check took nine minutes. One mechanism behind the halts: a box
blocked outside its lane (seven days of time, a book not bought, another lane's change) was
handed out again and again, because the plan could not say a box waits.

**Built (the runner, outside this repository).**
- *Boxes that wait.* A box's note may say `waits:` a request, a date or `operator` (the guard
  checks the value, #158). The runner also holds waits of its own: a session's `Waits:` line,
  or the doctor's finding after a halt (checked: a real box, a wait it can judge; never over
  a decision that is his or a recurring fix). A waiting box is never handed out; boxes after it
  that do not need it are freed; it is offered again when its request is done or its date
  comes. A wait on a request not yet numbered waits a day for it; `operator` waits are told to
  him and lifted by `runner.py unwait <box>`. Scribes write the held waits into the books.
- *Requests the runner opens.* Each major or blocking finding of the daily audit becomes a
  blocking request in the owning lane's list (R-RUNNER-n), closed for good once done. Request
  lines are now read however their date is written: most of the lanes' requests (R-MONEY-15,
  R-RUNGS-5, R-RUNGS-6) had been invisible to the runner, so blocking requests never reached
  their lanes.
- *The desk's jobs* (no Claude session): `desk.running` every five minutes on weekdays as the
  supervisor's stand-in, only after a passed dry rehearsal; `desk.keeper` every five minutes;
  a pre-flight at 07:15 and a deep run nightly, both in the 08:00 message; on Sunday at 18:00
  the dry rehearsal, then one go/no-go line naming each open blocker with its workaround. Each
  runs once its module has a command on main (requests R-RUNNER-6, -7 to PAPER and DATA).
- *The check's turns* (#161): at most four full checks at once on the PC.

**This morning.** GRID's seven-day box waits until 21 November and frees grid-declared;
RUNGS's indicators wait on R-RUNGS-6 (RSI-2 now from the best free replication, #157);
DATA's ISA swap waits on R-RUNNER-4 and -5 (its #85 asks of GRID and RUNGS, never in STATUS).
The three halts were lifted at 09:18 with each lane's redirect, by a restart that adopted
every running session.

**Driven.** In scratch homes: waits 36 cases, jobs 26, the turns 8 (four breaks and real
processes), the guard 29; the earlier drives re-run on the new code. A blind review found one
blocking and five major faults in the waits (live since 09:18), all fixed and driven, and
loaded with the jobs by a second restart.
Measured: CPU 100% on all 8 logical processors with six checks at once.

---

# The lanes' own decisions

Each lane's decisions are in its own file, `docs/lanes/<lane>.md` (from 14 November 2026),
so that parallel pull requests never touch the same lines. Each entry is a dated `###`
heading, and says what was decided, the options, why, and the evidence. The entries below
are the operator's sessions' decisions about the lanes.

## 2026-11-13 — every requirement of his spec has a home; 31 dropped, 11 added, 3 lines swapped

**Found.** His spec, `DESK_REQUIREMENTS_V2` (226 rows, ratified 31 October 2026 and
reconciled then against his 947-line tenets list), was never traced row by row into this
desk. The scenes and the plan cited 31 of its ids. An independent trace on 13 November read
every row against main: 65 delivered or standing, 71 half delivered, 50 with nothing
planned, 9 replaced by his rulings of 13 November, and 31 not worth building. The holes
that mattered first: no plan item built the kill switch the canon promises (B1), though
phase 3 sends paper orders; nothing counted dividends; the research list held only today's
index members; and too few trades failed a strategy instead of saying "not enough
evidence". The trace is kept outside the repository, in the notes folder beside it.

**Decided, first: every gap into the books, the kill switch first.** Each half-delivered or
missing row is now a step in a lane's book or a phase in `docs/PLAN.md`, its ids beside it.
The kill switch and its drill head the money lane's new steps, and the paper lane sends no
order until it is drilled. The 65 standing rows are listed under "The requirements" in the
plan. A guard, `tests/guards/test_requirements.py`, holds all 237 ids (the 226 and the 11
below) and fails the check when any id has no home: a step, the standing list, or this
entry. His words: "All gaps into the lanes, kill switch first (Recommended)".

**Decided, second: 31 rows dropped, each for its reason.** His words: "Drop them, each with
its reason (Recommended)". Any one can come back by his ruling.

| id | dropped because |
|---|---|
| NS-09 | goals.json and a rendered status file per row: the scene ratchet and this guard replace it |
| NS-13 | the ALPHAHAWK rename is a ceremony; the desk is kestrel2 |
| GOV-03 | five states per row: replaced by a passing scene, or NotImplementedError listed in STATUS |
| GOV-11 | the old names it retires never existed here |
| GOV-12 | DEV and PROD rule tags: every guard is always on, and GitHub enforces them |
| MIG-08 | PROD rules switched on at go-live: there is no DEV and PROD split |
| DAT-06 | a weekly bottleneck review: optimise only on a benchmark (canon A4) |
| DAT-09 | a hot store and an archive: one store, rebuilt from the archive, one writer |
| DQ-04 | an independent data checker: data is checked once, at the boundary, by the one writer |
| DQ-13 | a stored indicator database: indicators are recomputed from bars; a copy is a second home |
| UNI-03 | weekly review of curation rules: there is no curation filter |
| STR-11 | losers parked, never deleted: git is the archive, and the ladder's verdict record serves |
| STR-15 | straddles, gappers and pairs: intraday and pairs are a future release |
| LAD-14 | a progress dashboard with heatmaps: resume and the runner's halts cover stalls |
| LAD-15 | GPU sweeps: numpy on eight threads suffices for daily bars |
| REG-06 | satellite and sentiment feeds: no evidence they pay, and each is an adapter to keep |
| REG-10 | explain "Alpha Lab": no such module |
| REG-11 | a regime four times a day: a daily desk has nothing that would read it |
| FIL-02 | guardrails justified by replay: there are no filters, only his rulings |
| FIL-05 | a daily funnel with chokepoints: one gate and five rules; the refusal reason says it |
| STP-04 | TP1, TP2 and TP3 on every position: the rules carry their own exits |
| EMG-05 | a small tail hedge as research: no case for it before the edge exists |
| MSG-01 | HTML, forty characters a line, emoji: presentation, not behaviour |
| MSG-07 | bold and monospace blocks: presentation |
| MSG-05 | findings filed as rows: STATUS "found, not fixed" serves |
| MSG-10 | bug and strategy messages filed as rows: as MSG-05 |
| MSG-06 | a weekend card: no decision depends on it |
| MSG-12 | sentiment, news and forecast cards: no decision depends on them |
| OPS-06 | clock drift: daily bars and next-open orders do not care about a second |
| TST-15 | a coverage percentage: the deliberate breaks prove more |

**Replaced by his rulings of 13 November (9):** NS-02 and MIG-09 by the A-GATE terms (AG-01
to AG-06); GOV-08 by Fable first, then Opus, and the 80% pause; UNI-08 by the twenty lines
he chose; STR-10, TRD-14 and SIZ-07 by a fifth of one capital number each, a leveraged line
counted at what it controls; STP-01's method by the stop where the market has fallen 10%
(set at entry, as it asked); TST-18 by the scenes rule, which has no list of known reds.

**Decided, third: eleven best-in-class additions the spec never asked for.** His words:
"Add all 11 at their gates (Recommended)". Each sits in the plan at its gate.

| id | the requirement | gate |
|---|---|---|
| BIC-01 | the edge judged against the market risk it took (beta, or a leverage-matched benchmark) | AG |
| BIC-02 | concentration: the book's number of independent bets, A-GATE profit split by correlated cluster | AG |
| BIC-03 | idle cash earns interest in the profit, and every Sharpe uses the risk-free rate | AG |
| BIC-04 | currency gains and losses on dollar holdings reported apart from trading profit | AG |
| BIC-05 | a fall from the book's highest point: alerted on paper, new entries stopped live | AG, LIVE |
| BIC-06 | an earnings and events calendar, point-in-time, for rules and stops | P100 |
| BIC-07 | the ISA's yearly limit and real pot size; paper re-scored at the size live can reach | LIVE |
| BIC-08 | records kept for their statutory years, reconciled each year to the broker's statements | LIVE |
| BIC-09 | if he does not acknowledge for a set number of days, no new positions; a named second person can sell everything | LIVE |
| BIC-10 | each strategy's capacity: the size at which costs erase its edge | P1000 |
| BIC-11 | leveraged products watched for closure, compulsory redemption and ISA eligibility | AG |

**Decided, fourth: three lines swapped now, for lines an ISA can hold.** SPY, QQQ and GLD are
US-registered funds a UK retail ISA cannot normally buy. Asked whether to keep them for
paper or swap now, he chose "Swap them now". Asked for each replacement: SPY becomes VUAG,
Vanguard's S&P 500 in pounds ("VUAG"); QQQ becomes EQQQ, Invesco's Nasdaq 100 in London
("EQQQ (Recommended)"); GLD becomes IDTL, iShares' US Treasuries of 20 years and more,
in London, which takes the twenty off a third gold line ("A different market: IDTL
(Recommended)"). The twenty become thirteen on the London venue and seven in the US. The
swap heads the data lane's book, with an ISA and retail-buyable flag on every line and the
hold-the-market yardstick re-pointed.

**Merging.** He asked, the same evening, that merges never wait for his click: "i asked for
auto merge to be turned on permanently. you need to do this yourself." Every change is
armed to merge itself when its check is green. A change that loosens a guard still needs his
plain yes, as CLAUDE.md says; the session he gives it to, in its own chat, arms it. A yes
relayed from another session is refused by the sessions' own permission check, so a lane
that needs one asks him through its Telegram alert, and he answers the session he is
talking to. Pull requests #36 and #37 were armed that way at about 17:30 UK.

**Driven.** From a passing copy, each break alone: the kill switch's id removed from both
of its steps, a dropped id put back on a step, a dropped row's id lost, an id taken off the
standing list, an id the spec does not have, an addition's id removed, and the roster short
by one. All seven were caught. Removing the kill switch's id from one step only passes, as
it should: the paper lane's step still homes it.

**His words, together.** In chat, Friday 13 November 2026, about 17:45 to 17:55 UK time,
each chosen from options with a recommendation.

---

## 2026-11-13 — the weekend sprint: resets spent now, twelve sessions, and the A-GATE clock

**Why.** At 18:20 UK he judged the target dates far too long and asked for ten times the
pace. Building phases 2 to 4 is where the tokens go; once built, the desk trades paper as
plain code and costs almost none. And the A-GATE's dates are set by the calendar, not by
building, so only its terms could bring them forward.

**Decided, first: the free resets are spent this week.** Every lane runs on Fable while
Fable has room, then on Opus. The runner's Telegram line tells him when a Fable reset (two,
expiring 9 March 2027) and then the weekly reset (one, expiring 10 December) would help;
never within 36 hours of the weekly reset. The 80% pause stands. His words: "Spend them
now (Recommended)".

**Decided, second: up to twelve sessions at once.** Each lane runs two or three sessions
side by side on book items whose files do not overlap; a session claims its item and files
first, the runner starts nothing that overlaps a running claim, and the check fails a
change outside its claim. Items that must go in order stay in order. His words: "Up to 12
at once (Recommended)".

**Decided, third: the A-GATE clock (AG-02 to AG-06 amended, AG-01 kept).** A candidate's
paper days now count from the first clean FIRST-LIGHT day, or from the day it passed the
ladder if that is later; they no longer wait for FIRST-LIGHT's ten days to finish. Up to
ten candidates run side by side on the one paper account, each with its own capital number
and its own book, each named in `docs/PLAN.md` before its first paper day. Every one counts
as a trial in the luck test, and one dropped part-way still counts, so trying several
raises the bar rather than lowering it. His words: "Both (Recommended)", offered against
"Only the side-by-side candidates" and "Neither".

**The cost.** The resets give about two and a half weeks of allowance this week and none
in reserve until the weekly allowance renews. Twelve sessions mean more changes landing
on main at once; the check, the claims and the lane guards hold them apart. The FIRST-LIGHT
days now carry a candidate's money as well as the machine's proof, so a FIRST-LIGHT day
that is not clean is also a lost A-GATE day.

**His words, together.** In chat, Friday 13 November 2026, about 18:25 UK time, each
chosen from options with a recommendation.

---

## 2026-11-13 — deep and five-minute data, kept hot; trustworthy rungs; the eponymous strategies first

**His asks, about 18:35 UK.** A database of many years for backtesting, like the old Stooq
data; a hot store of a week of five-minute bars; a monitor that keeps all data fresh; the
eleven rungs made trustworthy, "the biggest issue in the previous repo"; and the eponymous
strategies through the ladder first.

**Decided by the mentor, as his rulings allow.** Daily history is carried back to 2000
where the archive has it. A five-minute store starts now, for the twenty lines: the free
archive keeps only about sixty days of five-minute bars, so every week not collected is lost
for good; the last week is kept hot and nothing is thrown away. The store's keeper runs on
every trading day after the US close and before the London open, with an alert for a stale
line or a missed run. The rungs lane makes each of the eleven rungs pass its own known-answer
test before any verdict counts: a planted edge passes, pure noise passes at about the stated
rate, a power curve, a broken rung caught, and every defect the old desk's rung audit of 20
October found kept as a failing case. The twenty-one eponymous strategies go through first,
each with its published figure written down so that reproduction can run.

**The old desk's "Yeager" speed-up** was computing an indicator once over a whole series
instead of again for every bar. The grid lane's numpy engine is that method, held to the
desk's engine by a parity test (canon B2); its old desk equivalent had parity tests that
were red on main.

---

## 2026-11-13 — hot every five minutes, a crash watch, and one fast store

**His words, about 18:55 UK:** "please confirm that it runs during the trading data every
5mins? we need hot data every 5mins. this is paramount. if a crash event happens then we need
5min price and indicator data to immediately flag a crash situation". And: "the data quality
monitor needs to make sure ticker price and all indicator data is always hot ... we need a
high performance way to reading and writing to a database." And: "any tickers with suspect
data issues are checked, but, then parked ... one ticker with bad data should not stop all
trading."

**Decided by the mentor, as his rulings allow.** During each venue's trading hours the
keeper takes every clean line's newest five-minute bar every five minutes, checks it on
entry, and updates every indicator the rules and the crash watch read. A late, missing or
out-of-line bar parks only its line, at once; the rest carry on, and a line that comes clean
returns by itself. A crash watch on those bars halts all buying the moment a fall crosses
the emergency thresholds, and alerts him at any hour. Hot and deep data share one store,
SQLite in WAL mode (standard library, one writer, many readers), held to benchmarks set in
advance. DAT-04, dropped earlier this evening for want of a benchmark, is restored: he has
now set the need, and the benchmarks are its test.

**The source.** He already pays for IBKR's market data and uses the free archive as a
second source (his words: "i already pay for ibkr market data and use yf.download as a second
source"). So the hot bars come first from the broker, read-only through the paper port, and
the free archive checks them. No new spending. The paper account must see his live data, not
the delayed kind; the data lane proves that first, read-only.

## 2026-11-14 — five answers: concentration shown first, no book yet, one account, updates paused

**His rulings**, in his own chat, from options with a recommendation each:
1. **Concentration is shown, not yet a condition.** "Show it first": the book's number of
   independent bets and its profit by correlated cluster go on every report; the A-GATE
   sets no mark on them until a few reports show what normal looks like. The option
   declined: a pass-or-fail mark now, chosen without evidence.
2. **No Connors book for now.** "Work around this for now." The first reproduction is
   Connors' Double 7's on SPY, whose figure is already read from its publication and
   written down (#141); RSI-2's reproduction waits until its figure is on file. The book
   ("Short Term Trading Strategies That Work", Connors and Alvarez, 2008) carries both;
   seen 14 November at about $23 to £48 used, no new price confirmed.
3. **No second GitHub account yet.** "No - leave for now." Sessions stay on his account;
   the question stays open, to be asked again before going live.
4. **The runner's Telegram key** he copies beside the runner himself, as ruled on
   13 November; he was given the steps.
5. **Windows updates stay paused.** "I agree": no password goes into Task Scheduler; a
   restart still stops the lanes until he logs in.

---

## 2026-11-14 — phase 3 begins: phase 2's scenes all pass

**Found.** 08:00 Sat 14 Nov, scenes 7 of 7: phase 2's goal is met; desk near its ceiling.

**Decided.** `BUDGET.json` names `3-money-paper`, whose ceilings (9,000 lines of desk code in
55 files) were agreed before phase 0 began. Its lab ceiling is set to 7,000, not the 1,500
written then: he raised the lab to 7,000 on 13 November for the ladder lanes that now run
alongside, and moving the phase must not take that back. Nothing else changes. This loosens
a ceiling and moves the phase, both his to decide. He has ruled that a question put to him
takes its recommended option without waiting (13 November, about 21:05), but a session's
permission check asks for his direct yes on these, so he was asked. His words, Saturday 14
November about 08:15 UK, offered "Yes, phase 3" (recommended) or "Not yet": "Yes, phase 3".
## 2026-11-13 — tests up to 1.5 times the product; the recommended option, always

**Found.** With ten sessions adding tests side by side, the rule "unit tests may not exceed
the product's lines" sat at exactly its limit (2,861 lines each), and at 20:57 a data-lane
change went red by eight lines once it held main. The work next in line - the kill switch,
the money invariants, the eleven rungs - properly needs more test than code.

**Decided, first.** Unit tests may reach 1.5 times the product's lines (`BUDGET.json`,
`unit_test_lines_per_product_line`). The guard still stops test-per-bug piles; 1.5 is a
ceiling, not a target. A loosening; his words below are its yes. Driven: tests at 1.2 times the
product fail at 1.0 and pass at 1.5, and tests grown past 1.5 times fail.

**Decided, second: the recommended option is taken without waiting.** A question put to him
with options and a recommendation no longer waits for his answer: the session takes the
recommended option, records it here, and tells him on Telegram. That includes loosening a
guard, moving the phase and permissions. He alone still decides going live, entering
credentials and spending money; no real money moves until he signs for going live. A
session whose own permission check will not arm a loosening on this standing ruling leaves
it armed-ready and named in its STATUS section, for the next session he talks to.

**His words.** Friday 13 November 2026, about 21:05 UK, offered "1.5" (recommended) or "keep
1": "1.5 . please always go with recommended to avoid waiting for me to attend."

---

## 2026-11-14 — no books bought; the old stores as a head start; the ladder in published sets

**His words, about 08:30 UK on 14 November.** "why do i need to buy a book. right now i
cannot afford it, so instead, research on the internet and find a best fit answer. when
ladder is working we can try variants to then test which is the favoured ones." And: the
fast and second stores "were already built in the kestrel repo. maybe you can copy the
contents?" And: "will you test in sets and then publish findings results as you iterate ...
what is the graduation process into paper trading?"

**Decided by the mentor, as his rulings allow.** No book is bought (that would be spending,
his alone, and he has said no). Where an author's table is not free, the best published
replication found on the internet stands in, labelled secondary, with its source written
down, and reproduction must land inside the range the sources give. This replaces "RSI-2
waits for the book" of this morning. The old desk's Stooq and IBKR stores and its matrices
are read in now as a head start, every bar re-checked on entry and the fresh bar winning
where they differ; their stored indicators are only a cross-check, never copied, since an
indicator kept in two places is the second-home failure. The ladder runs in sets, each
published as it finishes, and a strategy graduates to paper only through all eleven rungs
and the luck test, named in the plan before its first paper day.

---

## 2026-11-14 — Monday holds; one pre-flight and one deep night run; old data kept

**His words, about 09:20 UK.** "If something misses Monday, FIRST-LIGHT starts on Tuesday
instead....this is not acceptable. we must itentify blockers and work together to find
solutions. this is the elite desk way." He asked for daemons and monitors per lane, daily
known-answer tests "as if these are pre-flight checks", synthetic trades, simulations,
lifecycle and funnel tests, audits, smoke, integrity, canary and wiring scans. And whether to
delete the original stores after import.

**Decided by the mentor, as his rulings allow.**
- FIRST-LIGHT's first day is Monday 16 November, 08:00. It starts on every clean line,
  and later lines join without restarting the count. Each blocker has a workaround that keeps
  every safety rule (in `docs/PLAN.md`), and a dry rehearsal on Sunday at 18:00 ends in a
  go/no-go line to him.
- His test list becomes two runs, not many processes: one pre-flight each trading morning and
  one deep run each night (fuller at weekends), each writing one record into the morning
  line. The old desk had sixty scheduled tasks; one process with many checks keeps the
  checking without the sprawl. A "funnel" count was dropped on 13 November (FIL-05) because
  one gate has one step; a refusal's reason serves it.
- The old stores are consolidated into the one store on C: and verified; the originals are
  then deleted with his explicit yes, asked at that time. Never E:, which is his backup drive
  (his words: "E: drive is my automated backups drive. please do not use this"). `C:\mtt_cache` was kept back while his mark_the_trend programs
  might read it; asked, he answered "Retired", so it is treated like the other stores.
- The GPU is not used for now. The old desk measured no gain on it (its mentor's hand-over
  of 18 October: "GPU/in-memory: no gain"), it would add a library and a second engine needing
  its own parity test, and numpy on the CPU has not yet been shown to fall short. If a full
  pass over the research universe overruns a weekend, a benchmark decides.

---

## 2026-11-14 — self-contained now, a cloud server later

**His words, about 10:00 UK.** "as we build kestrel2, there should be no link to other
folders or repo. when kestrel2 is live we can remove all other older folders ... if we are
using another folder area, then please copy the contents to have zero dependencies. the
future idea is that all of this desk is packaged and migrated to a cloud server and cloud
database to avoid the single point of failure which is my current desktop pc."

**Decided.** The desk depends only on its own folders: the repository, its runner, its data
folder and its notes. The old desks are a quarry. Their code is ported under test, and their
stores are copied in through the one store's checks, never read in place at run time. Paths
come from one setting, and the database is named `market.db`, without the project's name,
behind the one store, so that a server database can replace it. A guard will hold this. Moving
to a cloud server is a phase 7 step, drilled before real money, and the Windows-only parts of
the runner sit behind one door so they can be swapped.

---

## 2026-11-14 — one merge train, and the check on GitHub split into parallel steps

**Why.** At 11:05 eleven pull requests sat behind main. main merges only a change that is up
to date, so each landing put every other one behind; the runner then re-ran the full check on
this PC for each (about 9 minutes, ten at once), and those checks timed out. Nine changes
landed between 08:00 and 11:00, against about six an hour before.

**Decided.** The runner keeps one merge train: the oldest armed pull request that is not red,
not in conflict and not being pushed to, brought up to date (main merged in, no local check),
landed by auto-merge on GitHub's own check, then the next. On GitHub the check's steps run side
by side, `python check.py --only <step>`, the unit tests in three shares, and the job named
`check`, the one main requires, is green only when every step passed. A run superseded by a
newer push to the same branch gives way, except on main. Nothing is loosened: every step of
the full check still runs on every change.

**The guard, driven.** `tests/guards/test_workflow.py` holds the workflow to `check.py`. Eight
planted breaks were each caught: a step dropped, a unit share dropped, `if: always()` dropped,
the success test weakened, `fail-fast` dropped, `needs: step` dropped, a share that loses one
file, and every share given the same files.

---

## 2026-11-14 — two databases, 1-minute hot data, and the reset kept for Monday

**His rulings, about 11:45 UK, each chosen from options.**
- **Tokens to Monday 08:00**: "Monday-critical first (Recommended)". Until FIRST-LIGHT's first
  morning only MONEY, PAPER and DATA run sessions, all at medium effort, at most six at once.
  GRID's and RUNGS' backtests keep running as plain code. The evidence: the paper and money
  lanes at high effort took about 63% of the spend, at $14 to $17 a landed change at list price.
- **Hot data**: "1-minute", over the 5-minute recommended. It is kept for the twenty lines and a
  watchlist of up to 100 within his IBKR line allowance.
- **Backups**: his automated backup covers `C:\Users\mtrem\PYTHON`. The desk writes one
  consistent snapshot each night for it to carry, and never writes to E: itself.
- **No dashboard page**: "No, Telegram is enough".

**Decided with them.** The desk keeps two databases, both owned by the one store: `market.db`,
long-term, and `market_hot.db`, live. Every useful store found on C: is consolidated into
`market.db`, so the old areas can be removed later, each only on his yes. Keeping these two
apart lets the minute-by-minute writes never contend with long reads of history, while the
one store stays their only writer.

---

## 2026-11-14 — data for 4,000+ tickers: tiers, SQLite now, a bounded ingest

**His ask, about 11:30 UK.** "ultimately we want to trade 4000+ tickers across hundreds of
strategies. can we rename the databases market_history and history_live? ensure both
databases ... can cope. ... will there be a queue growing problem? ... think of multiple
options, verify them, score them and then recommend them."

**Researched.** An independent study, with every key claim checked at its source, is kept in
the notes folder (`data_stack_2026-11-14.md`). IBKR cannot stream 4,000 tickers. Each needs a
market-data line; an account starts with 100, and boosters top out near 1,100 at $300 a
month. Small-bar history is capped at 60 requests per 10 minutes. The load itself is small:
about 1.8 million 1-minute rows a day at 4,000 tickers, one transaction a minute. Scored
options: for live data, tiers score 23 of 30 against 18 for IBKR alone; for storage, SQLite
in WAL mode scores 27, Parquet with DuckDB for sealed history 27, DuckDB alone 25, QuestDB
24, TimescaleDB 23 and ClickHouse 20.

**Decided, the recommended options.**
- The databases are `market_history.db` and `market_live.db` (his names).
- Data comes in three tiers: live from IBKR for held, signalled and watched names; a US vendor
  feed bought only after the A-GATE and only if a strategy needs it; and daily bars for all.
- SQLite stays (standard library, one writer).
- Months of intraday history are sealed into compressed files once a benchmark shows the need.
- The ingest is bounded by construction, not by watching.
- Nothing new is bought now. The vendor feed (about $99 a month), IBKR boosters ($30 a month
  per 100 names) and a London second source (about £30 a month) are spending, asked of him
  when a strategy needs them.

---

## 2026-11-14 — no new data spend: IBKR's real capacity, a free collector, weather recorded first

**His words, about 12:40 UK.** "derive a finite number of tickers (minus 10%) that can be
easily refreshed within these limits ... i do not want to pay for more data, not until this
desk can pay for itself." And: research the free tiers of the keys he already has, for
triangulation and for news and market regime, as the first mark_the_trend did. "does the
elite desk agree?"

**Researched**, sources cited, in the notes folder (`free_data_2026-11-14.md`). IBKR's own
historical-limits page says the hard 60-per-10-minutes rule is for bars of 30 seconds or less.
For 1 minute and longer it is "lifted" to a soft throttle, with no published number. The old
desk built eight regime feeds and a sentiment daemon. None was ever shown to predict out of
sample. Its regime map discarded about 74% of its winning cells, and its regime history was
overwritten in place.

**Decided by the mentor, as his rulings allow.**
- Within IBKR's free capacity, with 10% kept spare: 90 tickers live, a measured ramp for
  polled ones, and daily bars for all.
- A daily free collector starts now, so that history the free tiers drop is kept.
- Weather follows "record first, prove second, act last": realised-volatility sizing first,
  everything else recorded until it passes REG-07.
- News serves event awareness only.
- Nothing is bought. Databento's free credit needs a card, so it is his decision, not taken.
- The data-service keys move into the desk's own secrets file, outside the repository. His
  Trading 212 keys and his email passwords are never copied.

---

## 2026-11-14 — the whole check runs on GitHub; a session runs the fast check

**His ruling**, in the coordinator's chat, to options put with a recommendation: "yes...option A".
Measured first, from all 121 sessions that landed a change since 13 November 18:00: the whole
`python check.py` run on the PC took 46.5% of all session minutes. That is a median of 8.9
minutes a run, often several runs a session, with up to four checks at once on one PC. GitHub runs
the same check in parallel parts in about 2.3 minutes, and refuses any merge that is not green. A
session now runs `python check.py --fast` and the tests of what it changed, then pushes. The whole
check on GitHub is the gate. It runs the whole check on the PC only to chase a red. Nothing merges
red, as before. Expected: a typical session from about 22 minutes to about 12.

## 2026-11-14 — CLAUDE.md and CANON.md held to their limits by a guard

**Approved** in the after-first-light queue (item 5): a guard reading CLAUDE.md at most 80 lines
and CANON.md at most 200, the canon trimmed by merging rules, not deleting them. The canon said
"Limit: 200 lines, held by a guard" and stood at 225 with no guard: the promise in prose had
already been broken. `BUDGET.json` now holds both caps, so loosening one is announced as a guard
change; `test_the_rulebooks_stay_short` reads them. The canon went to 190 lines by merging rules
said twice (A1's stop rule into A8, A5's repeats of A3, A4 and A9 into one line, A9's
work-around rule into A1.3; A5's ban on proof scripts and second objectives left to A3 and A9,
which already say it) and dropping blank lines and separators. No rule was removed; a blind
review found "never declare done without the check's output" dropped, and it is back in A6.

**Driven.** A canon of 201 lines failed and one of exactly 200 passed; a CLAUDE.md of 81 lines
failed; a budget that forgot CLAUDE.md's cap failed; a cap of 150 under the canon
failed. Each named the file and its count.

## 2026-11-14 — the docstring ratchet: undocumented public definitions never rise

**Approved** in the after-first-light queue (item 9): undocumented public definitions may fall,
never rise. On main today 71 of the 437 public functions, classes and methods in `desk/` and
`lab/` have no docstring. `tests/guards/test_ratchets.py` counts them at main's commit the
change starts from and in the change itself, and fails if the count rises. No number is kept by
hand, so no lane needs to edit a guard file when it documents something, and the count can only
fall. A public definition is one whose name does not start with `_`, at a module's top level or
inside a public class.

**Driven.** An undocumented public function, async function, class, method of a public class,
and function in a new file each failed, as did removing an existing docstring. A documented new
function, a private undocumented one, a deleted product file, and documenting one while adding
one undocumented each passed.
A blind review found that a definition under a top-level `if`, `try` or `with` went uncounted;
it is counted now, and undocumented ones under an `if`, an `except` and a `match` case each
failed, while one nested inside a function passed. The count is of the total, as approved: a
change that documents one old definition may add one new undocumented one.

## 2026-11-14 — the churn guard: a third fix to one file waits for its mechanism

**His yes**, 14 November about 18:30 ("Yes, Tuesday", gate G-B): a file fixed three or more times
in its last ten changes fails the check until `docs/FAILURE_PATTERNS.md` names the mechanism.
Built now, in a session he did not start for it, because nothing trips it today: no product file
has three fixes in its last ten changes on main (`desk/store.py` and `lab/ladder.py` have two).
`tests/guards/test_churn.py` reads each product file the change touches, counts the changes
titled `fix` among its last ten on main, and counts the change itself as one more when its title
(its pull request's on GitHub, else its commits') starts `fix`. At three, the check fails until
FAILURE_PATTERNS names the file in backquotes. A lane cannot edit FAILURE_PATTERNS, so a lane
that meets it stops and writes the finding in its STATUS section; the runner already halts a lane
earlier, at a second fix, so this is the backstop the runner's halt lacked (pattern 11's debt).
Only `desk/` and `lab/` count: nearly every change edits the shared documents.

**Driven** in a throwaway clone with made-up histories on main. Failed: a third fix to
`desk/store.py`; a feat to a file whose last ten changes hold three fixes; a fix after two in the
last nine; two fix commits on one branch counted as one (three, not four); a pull request titled
`fix` over commits titled `feat`; a file named without backquotes. Passed: a feat after two
fixes; fixes eleven changes back; a title `fixed:`; a pull request titled `feat` over `fix`
commits; a change touching no product file; the file named in backquotes; nothing changed.
A blind review found that GitHub runs the check on a push and on the pull request, and the two
could disagree on one commit (commit subjects against the title that lands). A push run there
now leaves the fix judgement to the pull request's run, and `Fix:` counts as `fix:` does;
driven: a capital `Fix:` and a pull request titled `Fix(kill):` failed, the push run of the same
commit passed, a push run still failed a feat after three fixes, and `fixup!` passed. Known gap:
a pull request's title changed to `fix` after its check ran is not checked again.

## 2026-11-14 — each lane's decisions in its own file

**Approved** in the after-first-light queue (items 3 and 4): one file per lane, `docs/lanes/<lane>.md`;
13 of 14 clashes in 175 pull requests were the shared documents. Each lane's part of this file
(2,152 lines in all) moved verbatim to its own file; a check counted every line before and
after and found none lost. Only that lane may change its file (`tests/guards/test_lanes.py`), the
document set admits one per lane the manifest knows, and each is held to 800 lines
(`max_lines_per_lane_doc` in `BUDGET.json`; the largest is DATA's at 596), the size limit #46
proposed, rebuilt per lane. A stub under each lane's heading here keeps the runner's scribe
working until its prompt and claim name the lane's file. The lanes' STATUS sections stay in
`docs/STATUS.md` for now, because the runner reads each lane's requests from there.

**Driven** in a throwaway clone. Failed: a lane file of 801 lines; a lane file for a lane the
manifest lacks; a budget without the cap; the money lane changing the data lane's file; the
money lane changing its own file outside its claim; a lane branch the manifest does not know.
Passed: a lane file of exactly 800; the money lane changing its own file with claim `*` or a
claim naming it; the money lane still writing `docs/DECISIONS.md`, as the scribe does today.

## 2026-11-14 — failure pattern 13, the cleaner tuned on live lines (R-RUNNER-43)

The store-rules guard, `tests/unit/test_store_rules.py` (#225), is pattern 13's mechanism.
Its drive evidence, from the pull requests that drove it (each plant reverted):
- #225: a new fault site in `desk/store.py` failed the sites test; a new constant failed
  the constants test; `BLIP` 20 to 21 failed the constants test; a reworded "bad print"
  failed that rule's row.
- #227: `EXTRA = 1` added to the store failed
  `test_every_tuning_constant_of_the_store_is_pinned_to_its_value`; a new `Fault(...)`
  branch in `_once` failed `test_every_rule_in_the_store_is_pinned_by_a_row_that_fires_it`.
The pattern's text could not land from the DATA lane (the lane guard refuses
`docs/FAILURE_PATTERNS.md`); a non-lane session added it.

## 2026-11-15 — the ladder's folds are the last five whole years, pooled by rule (R-RUNNER-99)

By his ruling of 15 November ~07:50 ("A", relayed by the main coordinator; canon B5): the
numbers the spec moves are changed, each re-derived by hand. What changed: the ladder's folds
were two thirds of one line's history, judged on thirty trades in each; they are now the last
five whole calendar years (2021 to 2025 for a window ending 13 November 2026), the rule's trades
pooled over all its lines (`folds.pool`, #242), gains taken by the day, and the worst year
judged. One answer, with one reason, stands on every line of a rule. A line that cannot get
its own first rung (no bars, too young, a step of units, a day with no rate) is left out of the
pool, and the lines pooled are part of every cell's key. Years that cannot be had (under five
whole years of history among the lines) are a FAULT on the folds, with the reason, remembered
for the rule. A fold is not a trial. Set EPON now runs a rule's lines together, so only one
rule's bars are held at a time.
Both thresholds stay at "more than 20".

Pinned numbers moved, each by hand:
- Trials: a cell was itself and two folds, 3; it is itself, 1. Two cells: 6 became 2 (and
  `deflated.judge(..., count - 1)` 5 became 1); three cells: 9 became 3; the set EPON test's six
  cells: 18 became 6. `ladder.FOLDS` is 5 (was 2) and names the years, not trials.
- Keys: a cell is kept under its rule's lines' bars too, and under the rates when a line in
  dollars is among them, so a line joining a rule's set judges the rule's other cells again:
  "1 judged now, 2 kept" became "3 judged now" at the dollar line's arrival and at a dearer
  dollar; the noise cell is also judged again when the edge cell's bars arrive (its answer is
  the last row, no longer the edge's).
- Answers: the planted edge on two lines (VUSA edge, ISF noise) stays THIN on its folds, 6 or 7
  trades a year pooled, under thirty (hand-derived by `folds.pool`: 6, 6, 7, 7, 6 for 2021 to
  2025). The trend rule on the same two lines made no trade in 2022, a year with none is a
  FAULT by the spec, and its worst year is the verdict: THIN became FAULT in set EPON's test.
- The known answer, new: sixteen lines each with the edge planted, the five yearly folds
  PASS and the one answer is every line's, where per line the folds were THIN.

Scale, not solved here: pooled over every line of the research store (2,130 at this writing)
a rule's pool holds all its lines' bars and runs about twelve first-rung runs a line. That is the
ruling's design; if it proves too heavy for the PC, the pool's universe is the question to put.

Not done, left in the lane's book: a rule with an author's figure still has its folds unrun
(`NO_FOLDS`); `folds.pool` already takes the reproductions, and wiring them is the next step.

---

## MONEY

Each lane's decisions are in `docs/lanes/<lane>.md`; its scribe writes there (from 14 November
2026, 21:04) and moves there any entry that lands below. This lane's: `docs/lanes/money.md`.

## DATA

This lane's: `docs/lanes/data.md`.

## PAPER

This lane's: `docs/lanes/paper.md`.

## GRID

This lane's: `docs/lanes/grid.md`.

## RUNGS

This lane's: `docs/lanes/rungs.md`.

### R-RUNNER-107 — the master and the calendars agree (DATA, 15 November 2026)

`tests/unit/test_lines_worlds.py`: every line of `desk.lines` has a rule and a clock in
`desk.venues`, and every SimCity world (read as `simcity.run` deals them, with `_live`
replaced so none is lived) is dated only on trading days of its lines' venues. The test
reads the rehearsal data, which `desk.venues` itself dates, so it is green today; it is
the net for a line or world that drifts. A line on an unknown venue is already refused when
the `Line` is built (`__post_init__`), so the test's break is a venue that loses its
calendar. Each was driven against a planted break, then the break was removed:

- `CLOCKS["US"]` renamed "XX": "lines on a venue with no calendar in desk.venues (holidays
  and hours): ['AAPL', 'TSLA', 'NVDA', 'SPCX', 'MSTR', 'AMD', 'MU', 'SPY', 'QQQ']".
- `simcity._market` made to date its sixth bar 25 December: "world 0: L01 is dated
  2024-12-25, which is no LSE session" (and every line after it).

## 15 Nov - R-RUNNER-100: the author's figure is handed to the folds

A rule with an author's figure on file used to be given no folds ("the folds rung cannot yet
hand an author's result to its folds"), so its verdict could never be reached. `verdict.judge`
now runs the folds on every cell and `Pool.fold` hands the reproductions to `folds.pool`, which
already took them; a fold is not a trial (trials stay one a cell). His ruling of 15 Nov,
"A" (canon B5): the spec's reading, thresholds staying at "more than 20".

Pinned figure moved, re-derived by hand: `test_a_rule_with_a_figure_on_file_is_judged_only_behind_its_authors_result`
had "folds" unrun and "1 passed ... 1 of them behind an author's result". Its one line (ISF, a
planted edge) now has its folds judged: the worst of 5 yearly folds (2022) holds 2 trades pooled
over 1 line, under the 30 asked, so the folds rung and the verdict are THIN, the row passes not
every rung, and the summary counts 0 behind an author's result. THIN is the honest answer on
2 trades a year; no t, Sharpe, trial count or threshold in any other test was touched.

## 15 Nov — R-RUNNER-103: rare large losses (G2), one more trade at the rule's own stop

His ruling "A" of Sun 15 Nov ~07:50. Small wins and a rare loss at the stop, worth nothing
together, passed the four rungs read from a trial's own trades on 6 of 400 no-edge lines of
under forty trades (a line in fifty has not yet met its loss). Options: (a) plant the loss in
the first rung (chosen, the spec's G2); (b) a bar on skew in the deflated rung (a second rule
for a job the first has); (c) leave it, six false winners in 400. Chosen (a): `rung.planted`
adds to a verdict's gains one more, the least return any judged trade would have made had its
stop sold it, with a stop's costs (`Priced.stopped`). `Verdict.gains` is read by the standard
errors, the luck's chance and the deflated Sharpe's count, skew and kurtosis; `trades` and
every count of the 30 asked are untouched. Both thresholds stay at "more than 20", never 10.

Known answer: `tests/unit/test_lab_ladder_spec.py` (from #211's branch, shrunk to one world),
seen failing first with 6 of 400 passing, now 0.

Pinned figures moved, each re-derived by running the first rung on the same seeds:
- `test_a_planted_edge_passes_and_a_planted_non_edge_does_not`: the bar-straddling pair was
  seeds 1 and 16 at t 1.99 and 2.02; with the loss planted they read 1.76 and 1.72, so the
  pair is seeds 12 (1.979, fails) and 40 (2.021, passes), the same claim (the bar sits between
  them). Seed 0 cut at 29 trades read t above 2.8, now 2.52, so the pin is above 2.5; at 30
  trades it still passes (2.35) and at 29 is still THIN.
- No pinned figure in test_lab_luck, test_lab_deflated or test_lab_trials moved: their trades
  are built by hand without a stop, so `Priced.stopped` is left unset and plants nothing. The
  default is a cost of keeping to the claim (test_lab_folds and test_lab_plateau build
  `Priced` too and are another lane's files); the ask to make it required is under Remains.

## R-RUNNER-180 - the paper Gateway's wait, measured (Sun 15 Nov 2026, PAPER lane)

`paper.SECONDS` goes from 15 to 30, one constant for the knock and every conversation
(`desk/paper.py`, its reason beside it). Measured read-only on port 4002 only (the knock, and
the account read), with the Gateway already logged in and up:

| case | knock | account read |
|---|---|---|
| warm, PC at its usual load (36 Python processes), 3 knocks | 0.004-0.013 s | 0.10 s |
| under load: 24 busy processes (3 per core), 15 rounds | max 0.136 s | max 0.178 s |

No call failed or came near the limit. A truly cold Gateway (just restarted) could not be
timed without restarting his Gateway, which is his alone; the three step TimeoutErrors seen
(each beside SimCity or a build) were therefore not reproduced at 15 s. Options: (a) keep 15,
measured at under 1% of it; (b) 30, matching the Telegram door's 30 (`messenger.SECONDS`), a
hundredfold on the worst measure; (c) 60 or more. Chosen (b): it gives a stalled PC double the
time, and a dead Gateway is still called silent after 30 s, far inside one five-minute step,
with no retry and no sleep. Test: `test_a_slow_first_answer_is_waited_for_and_a_silent_one_is_called_silent`
(a stand-in answering at 20 s passes; one silent past 31 s is his).

## R-RUNNER-156 - the loss and order-rate limits of the pre-trade gate (Mon 16 Nov 2026, MONEY lane)

`orders.Settings` holds, beside the capital, the day-loss limit (2%), the week-loss limit (5%) and
the new lines a day (4); the colleague's range for new lines was 3-5, 4 is its middle. The gate
(`orders.gate`, given a `risk.Standing`) refuses a buy once a loss reaches a limit (naming it) and a
new line once four are entered that day. On paper `halt.drawdown` alerts and records "would have
halted" in `would_have_halted.csv`, beside `halts.csv`, and never halts. Options for the record: (a)
a row in `halts.csv`, which would read as a halt in force and stop the buying, or change the file's
columns under the existing record; (b) a file beside it. Chosen (b). Evidence the tests catch it:
the new-line test failed with the limit's `>=` made `>` (both `test_risk.py` tests red).

## R-RUNNER-225 - the ladder's easings, pre-registered and frozen (Mon 16 Nov 2026, RUNGS lane)

Why: his question of 18:5x ("can we trust the ladder test? ... I am a single retail trader"). SET EPON
judged 21,320 cells and passed 0: each cell was charged all 63,920 trials the register ever held,
each rule was judged line by line (30 trades needed on one line), and the first failed rung stopped
the line. Zero of twenty is as much a finding about the ladder as about the rules. His rulings, Mon
~19:15 "Yes, all four" and ~19:20 "YES TO ALL ... I trust your recommendations ... Do it with tests"
(approved: 1-6 and 8; later: 7 and 9; rejected: 10). The coordinator's conditions: pre-registered and
frozen before the re-run, per-family trials printed on each verdict, incubation paper only. Review and
scores: `kestrel2_notes/ladder-easing-16nov.md`. This entry changes no code; the golden verdict in
`tests/unit/test_lab_verdict.py` is unchanged by it.

THE PRE-REGISTRATION (fixed exactly; the easing numbers are those of the review):

1. **Trials per family.** A cell's luck and deflation count every variant of its rule's family ever
   run - the rule and its whole parameter grid, abandoned sets included - and not the whole register
   (63,920 today). The count is printed on each verdict beside the cell.
2. **The basket.** A rule is judged on all its lines pooled as one portfolio at the desk's sizing.
   Each line is still reported on its own, but the pooled basket is what is judged.
3. **Incubation.** A rule whose basket's after-cost mean is at least one standard error above nothing
   and whose stress stays within 20% is INCUBATE, never PASS: paper only, one fixed small size, its
   own book line, promoted only on its live paper record and his yes.
4. **The retail rung.** The basket beats simply holding its market on risk: its after-cost Sharpe is
   at least the market's, OR it keeps at least 80% of the market's return with at most 60% of its
   worst fall.
5. **The full history** in `market_history.db` (under way: tf-rollup, ibkr-history-pull,
   consolidate-stores) is what the rules are judged on.
6. **The scorecard.** The hard fails are only a negative after-cost mean, a failed reproduction, or
   stress over 20%. Every other rung is graded and reported, and none stops the line.
8. **Costs against real fills.** The cost model is checked against real paper fills (q2-costs,
   R-RUNNER-145); an overstated cost under-judges every rule.

Kept, unchanged: costs always in (every verdict names the broker whose schedule priced it), the worst
fold reported and judged on, reproduction, the planted stop trade, and his yes before any rule trades.
Later, by their own conditions: (7) a one-sided test, after (1) is measured; (9) weather, after
R-RUNNER-205. Rejected: (10) fewer trades a line - noise without the benefit of pooling.

THE FREEZE. This whole set - the easings above and the switch that turns them on - is FROZEN from this
entry until the re-run of EPON. A change to it after seeing results is itself a counted trial, and is
recorded here with its count. The re-run's verdicts are read against this entry and no other.

Options considered for the register-wide trial count: (a) keep 63,920 for every cell - a bar that rises
forever as research grows; (b) count per family, abandoned variants included (chosen, as the review
scored it 9.5 and the coordinator required the abandoned sets be counted); (c) count only the variants
of the set at hand, which would let a family hide its failed grids. Chosen (b).

## The underlying cap: 40% of the capital (R-RUNNER-158, step 1)

`Settings.underlying` (0.40) is the one home of the cap; `risk.underlying_limit` judges it and the
pre-trade gate refuses a buy that would take one underlying market past it, counting a leveraged
line at its exposure (3x counts three times its value). Source: the coordinator's card of Sun 15 Nov
from the colleague-desk extraction, "Card items 1 to 6 for after Monday". Options: (a) cap in the
gate only; (b) cap in Settings beside the other limits (chosen: one config, one owner).
The gate takes the book's exposure per underlying as data, like the standing; the send path does
not yet give it (None checks nothing), so wiring it in is the remaining step. A line with no
recorded underlying counts as its own market.

## 16 Nov - main-guard allows rebase merges beside squash, for the merge train's batches, by his ruling

The ruleset `main-guard` (GitHub, id 27193932) changes in one parameter: the pull-request
rule's `allowed_merge_methods` goes from `["squash"]` to `["squash", "rebase"]`. The required
`check` job, the up-to-date rule (`strict_required_status_checks_policy: true`), the bans on
deletion and force-push, and the empty bypass list are unchanged. Applied by the coordinator
at 21:12 UK and read back from the API.

Why: the merge train merged one pull request at a time, about 8 to 15 an hour, and that was
the ceiling on building all day (one to three of twelve sessions at work). The runner's
batching (fix-plan F4, his answer "B", no move to an organization) builds one branch from
several pull requests that touch different files, with ONE COMMIT PER PULL REQUEST (its title,
its number, its Ticks line, its co-authors), and merges it with `--rebase`, so the check runs
once on main plus every member, and main still has one commit per change, each revertable on
its own (canon A6, A8). A squash would have put several changes in one commit. Only the
runner's batch step asks for `--rebase`; every other merge it sends is `--squash`, which a
drive in the runner proves.

What this loosens, said plainly: a pull request may now be merged with its own commits kept.
A lane's pull request with work-in-progress commits could put them on main if merged that
way. Guard against it: the runner arms lane pull requests with `--squash` only, and a batch
branch is built by the runner from squashed members.

His ruling, Mon 16 Nov 2026, in chat with the coordinator, answering the question put with
options ((a) allow rebase for the batches only, recommended; (b) keep squash only, a batch
becomes one commit; (c) no batching): "i trust your recommendations." The batching is
switched on (state\train-batch.on) only after the evening's rehearsal is GO.

## 2026-12-20: phase 3's product-line ceiling 30,000 -> 30,700 for his T212 tracker, its live read and its watch

His words, Sun 20 Dec 2026: "build the T212 tracker with stops and TP1/2/3"; on a ceiling the same day: "grow this if necessary. we are still in development phase."; and Thu 17 Dec: "if it is justified you can auto-increase the limit." `product_lines` for `3-money-paper` rises by 200 for `desk/t212_track.py` (227 lines): desk/ stood 41 lines under 30,000. His words, Sun 20 Dec 2026, on reading his live account: "i approve you copying this over. you need to be able to use the api to check the fills and the prices every 5mins." So `desk/t212.py`, the read-only client #2951 deleted, returns (GET only, four fixed paths), and `product_lines` rises to 30,500. This lifts canon B1's 'never connects to a real account' for this one read of his own account; no order path exists. The file-ceiling entries of 17 and 19 Nov are cut to make room: `product_files` is no longer a key. His words, Sun 20 Dec 2026, on the watch: "i need the t212 account checked ever few minutes ... i need a token free tracker to monitor the account and live fills." and "i need you to monitor the RSI values for each fill ... also add CCI metrics too." So `desk/t212_watch.py` (199 lines) is added and `product_lines` rises to 30,700.
Check: tests/guards/test_guards.py::test_the_tree_is_inside_this_phases_ceiling

## 2026-11-21: stop-rule rung pre-registered (R-RUNNER-408, `lab/rung_stops.py`)

Written before the rung was run. His word, Fri 20 Nov about 18:2x via the coordinator: "ok, go with
the ATR stop test". Research only: no live stop changes until a winner passes the ladder.

- **Rivals (4):** today's fixed stop (10% under the market's fall, 30% on a 3x line); ATR(20) stop
  at k = 2; ATR(20) stop at k = 3 (both set at the fill, from the ATR at the signal close); a
  chandelier trail (ATR(20), k = 3: the stop rises to the highest close less 3 ATRs, never falls).
- **Sizing:** shares = risk budget / stop distance, capped at the desk's room; the budget is what
  today's stop risks (10% times the line's leverage), so the fixed rule is sized as it is today.
- **Judging:** the EPON ladder's trades, after the desk's one cost model, in-sample and
  out-of-sample side by side (`lab/folds.py` cuts); the worst fold's answer is the one judged on,
  by the first rung's bar (30 trades, t >= 2). The same trades judge every rival.
- **Trials:** 4 rules (`rung_stops.TRIALS`) per line and fold, named for the luck correction. A
  rival is promoted only if it beats the fixed rule on its worst fold, from the centre of a plateau.

## 2026-11-20: the ladder's golden verdict, re-pinned under R-225, and the eased tests restored (R-RUNNER-396, RUNGS lane)

B5: `tests/unit/test_lab_rung_golden.py` was re-pinned by 5ebe658 (#993) under R-RUNNER-225's
easings. In plain English: with the easings on, a line is graded on every rung (a weak rung is
WEAK, no longer a fail), is charged only its rule's own family of trials, and a hard fail on
the first rung stops that line there; so the fixture's two lines now read THIN and FAIL where
the old table read otherwise. His 16 Nov "YES TO ALL" is the approval.
Two loosenings that change followed are undone here: the registry test again asserts that
every line not stopped by a hard fail is judged on first, market and folds, and the blanket
autouse switch-off in the ladder, retail and tape tests is gone: a test pins the easing off
only by name, with its reason beside it.

## 2026-11-21: whole-file reads may fall and never rise (failure pattern 26), his ask in chat

His words, Sat 21 Nov ~10:40: "can we mechanically never forget this? do not just write this
down, please build it and then verify." EPON's 1.2 GB results file, read and parsed whole on
every start, held 12.8 GB and judged nothing for nine hours. A new ratchet in
`tests/guards/test_ratchets.py` counts `read_bytes()`, `read_text()`, `readlines()` and a bare
`read()` in `desk/` and `lab/` against main: 37 today, and the count may only fall. A read of
a file that cannot grow is not counted when its own line says why (`# bounded: <why>`, words
required). Driven (A7) by appending one line to `desk/command.py` and running the ratchet:
`Path("big.jsonl").read_text()` FAILED (37 -> 38); `open("big.jsonl").read()` FAILED;
`read_text()  # bounded:` with no reason FAILED; `read_text()  # bounded: one-line marker
file` passed; a line-at-a-time loop over the file passed. After a blind review it counts
calls, not lines, and a mark on any line of a call that spans lines counts; driven again on
main at 39: a new `p.read_text()` in `desk/__init__.py` FAILED (39 -> 40); the same call
split over two lines with the mark on its second passed. A tightening: it adds a guard and
loosens none.

## 21 Nov - a file may hold 800 lines, not 400, by his own words

His words, to the coordinator in chat, Sat 21 Nov ~09:10, verbatim: "whilst we are in
development then relax these rules to allow natural file growth. but please monitor doom
loops." The coordinator recorded them (kestrel2_notes after-first-light.md, "Sat 21 Nov
09:3x HIS WORDS") and ruled them his plain-English yes to loosen one guard:
`max_lines_per_file` in `BUDGET.json` rises from 400 to 800 (order S). Unchanged: functions
stay under 50 lines, and the desk and lab package ceilings stay as they are.

Why: sessions were splitting files only to stay under 400 (simcity, store, orders), each
split a pull request that moved lines without adding behaviour. The package ceilings still
bound growth; the doom-loop watch is the stall monitor and the recurring-fix rule (A2).

Guard proven (A7): an 801-line file under `desk/` made `test_no_file_is_a_monolith` fail
("over 800 lines"); an 800-line file passed; both removed.

## 21 Nov - the lab may hold 20,000 lines, not 12,000, by his own words

His words, to the coordinator in chat, Sat 21 Nov ~11:2x (clock-checked 11:32), verbatim:
"raise the Experimental-code area ceiling to 20,000. we can iteratively refactor in the
future." The coordinator recorded them (kestrel2_notes HANDOVER-coordinator.md, "HIS WORDS
11:2x") and ordered this change (order A). `lab_lines` in `BUDGET.json` rises from 12,000
to 20,000 in phases 3 and 4, as his 15 Nov ruling raised both to 12,000. Unchanged: the
desk ceilings, the file and function limits.

Why: research cards stood still "waiting for room" with lab/ at 11,951 of 12,000 and more
riding; building had fallen to 0 of 12. The cleanup he named is a later refactor, not a
precondition.

Guard proven (A7): lab/ padded to 20,001 lines made `test_the_tree_is_inside_this_phases_ceiling`
fail ("ceiling 20000"); at 20,000 it passed; the padding removed.

## 21 Nov - a '*' session's own check holds it to the files it named in .claim

A session holding '*' (a serial run, or a box noted `files: *`) now names its files in
`.claim` at its worktree's top before any edit, and the runner holds only those, so the
rest of its lane can run beside it (runner item 7, coordinator 40, Sat 19:5x). Until now its
local check still read '*' and allowed any file of the lane. `tests/guards/test_lanes.py`
now reads `.claim` when the claim it is given holds '*', so the session's check and the
runner's hold read one claim. This narrows what a session may change: a tightening. A pull
request's own Claim line on GitHub is read as before.

Guard proven (A7): in a scratch clone, on a `lane/money-...` branch changing
`desk/orders.py` with `KESTREL_CLAIM='*'`: no `.claim` passed; `.claim` naming
`desk/day.py` made `test_a_lane_changes_only_what_it_claimed` fail; `.claim` naming
`desk/orders.py` passed. On main's guard all three passed (the hole).

## 22 Nov - the rulebooks rewritten so seats, cards and memory are rules with checks, and the failure patterns capped

His order in chat (Sun 22 Nov ~12:00): an independent (Fable) review of CLAUDE.md, CANON.md and the
notes' LESSONS.md, then best-in-class versions that stop doom loops, bloat and sprawl and keep work as
code, not prose. The review found the canon governed lanes only while every recent failure was in the
seats; four progress numbers (scenes, cards, boxes, commits); CLAUDE.md's false "a guard is owed";
self-approved loosening of guards against his hard lines; and FAILURE_PATTERNS.md imported into every
session with no cap. Changes: CANON.md gains Part C (seats, cards and memory: every rule names its check
or is marked OWED), A6 Ready holds a card to ten minutes with its exact files and failing test, A8 decides
by rule and absorbs A9; CLAUDE.md names one outcome number (plan boxes ticked on main per 24 h), the seats,
the 70% handover, IBKR first for prices, and makes loosening a guard his alone, default no.

The failure patterns are capped at today's 221 lines, down-only (a tightening). Guard proven (A7):
with the cap at 220, `test_the_rulebooks_stay_short` failed; at 221 it passed.

## 22 Nov - the zoo trades on paper as a MACHINERY TEST while the ladder runs, by his own words

His ruling in chat (Sun 22 Nov 14:1x): "CANON B6 is correct, but, when the ladder testing is taking so
long then we need to revise this ruling... run these strategies to test the desk whilst we wait for the
ladder to finish." Options: (a) wait, the intraday path
untested on paper for days; (b) the rules at the desk's size, read as evidence and risking its book;
(c) DECIDED: a machinery test inside the existing safety design. CANON B6 gains one line.

What (c) is, and the check that fails on each breach (`tests/unit/test_running_intraday.py`,
`test_the_zoo_is_off_by_default_and_trades_one_share_labelled_only_behind_its_switch`):
- OFF by default: `Desk.zoo` is False, and `command._desk` turns it on only when the file `zoo-on-paper`
  (`running.ZOO_ON`) is in the desk's root. The rehearsal's root is its own folder, so it never trades it.
- PAPER only: the step's one broker is the paper Gateway's (`running._paper`); nothing new dials anything.
- TINY: each zoo buy is one share; the one gate (`day._send`: loss, rate, exposure, kill switch) is unchanged.
- ITS OWN ORDER IDS: `<day>-zoo_<rule>-<line>-<HHMM><B|S>`; `strategy_of` reads `zoo_<rule>`, so its
  fills stand apart in the ledger and a zoo rule sells only what it bought. A buy of a line held already
  (by any rule), parked by hand, or no ISA can hold sends nothing, through the daily buy's own
  refusals now in one home (`day.refusal`, R-RUNNER-436), so a zoo sale never sells the desk's shares.
- LABELLED: every zoo order's line in the record says "MACHINERY TEST, NOT EVIDENCE OF AN EDGE".
- NOT ON HIS PHONE AT EACH BAR (coordinator 78): zoo notes are kept as `zoo <venue> <HHMM>`, never sent
  one by one; his hourly message carries one line of the zoo's last hour (`running.zoo_hour`).
- ITS OWN ALLOWANCE (coordinator 78): zoo orders meet the gate with `running.ZOO_ROOM` (£1,000: 2% a day,
  5% a week, 10 new lines a day) and the zoo's own standing; the desk's standing (`day.standing`, also
  the drawdown halt) leaves out the zoo's lines and its round trips' pounds, so the zoo never spends the
  desk's four new lines or its loss limits (`test_day_standing.py`, driven red both ways). The gate also
  counts a buy's holdings and room by side (`book.side`), so the zoo's holdings never fill the desk's five;
  a sale meets the whole book, so go flat (the second kill level) still sells every zoo share.
BLIND REVIEW (A6 step 6): two BLOCKING, both fixed in `book.side`, tests seen red: the zoo and the desk shared
the gate's five holdings; go flat could not sell zoo shares. Also fixed: two rules stacking a line in a bar, zoo
sizing, the day's rates first. Accepted (pence a share): zoo pounds dated by the round trip's close; the hourly
line counts a refusal's '; ' as an order.
- NEVER A-GATE, NEVER PROMOTED: zoo names are never in `STRATEGIES` or `intraday.RULES`
  (`test_intraday_zoo.py`), and promotion reads only its candidates' own fills (`lab/promotion.py`).
Scope for Mon 23 Nov: the seven day-trading rules (5- and 15-minute bars); later the thirteen daily rules
(need `desk/day.py`) and the Grimes AG catalogue. Guard proven (A7): red with `zoo`
on by default, and with the one-share cap removed (23 shares bought, not 1).

## 22 Nov - Grimes's ten setups join the zoo as a paper MACHINERY TEST (his "both now")

His words in chat (Sun 22 Nov 15:3x, via the coordinator): "both now": build the ten AG strategies now, beside
the ladder, to trade on paper as a test of the desk; the ladder stays the only gate for edge and money (CANON
B6, his 22 Nov ruling on zoo machinery above, PR #1682). Decided, with options:
- WHERE: desk/ may never import lab/, so rules the desk runs live in desk/; an `eponymous_*` file would put them
  in the ladder's rule book and its published-figure checks, so they get their own `desk/grimes.py`; desk/ held
  100 of 100 files, so `desk/simcity_parts2.py` was folded into `simcity_parts.py` first (#1691, a pure move).
- WHAT: the catalogue (kestrel2_research/grimes/catalogue.md v3, review 9.8) at its defaults, long only, on the
  daily bar (the intraday round shows a rule one session, under the 60-bar warm-up the blocks need), one share.
  Left to the ladder: sweeps, sizing by risk, shorts through inverse ETFs, the weekly (HTF) contexts, the MGMT
  study. A resting order becomes a bar trading through its level, filled at the next open (the engine's fill).
- HOW IT TRADES: as daily zoo machines `zoo_ag01_...` to `zoo_ag10_...` in `desk/intraday.py` ZOO, so the zoo's
  switch, its own allowance, its one-share cap and its MACHINERY TEST label apply; they trade only when the
  zoo's daily round (zoo-daily) reads ZOO's daily machines, behind the `zoo-on-paper` file. Never in STRATEGIES,
  never A-GATE (`test_intraday_zoo.py`).
Guard proven (A7): the tests were written after the code, so each was driven red by a planted mutation of the
condition it names, 13 of 13 caught: AG-01 shared high not needed, AG-02 close back over the boundary dropped,
AG-03 CD/AB band widened, AG-04 reaction limit 50% to 80%, AG-05 spring's close inside dropped, AG-06 context
always true, AG-07 retrace 62% to 80%, AG-08 pierce of K by any bar, AG-09 weak thrust under 2x mean, AG-10 top
third to two thirds, MGMT breakeven dropped, MGMT parabolic stop dropped, SW confirming at a third of z. The drive
first found three near-misses blocked by a second condition (AG-01, AG-02, AG-08) and a swing test passing on a
tie; each was rebuilt until the named condition alone decided it.

## 22 Nov - a lane may fold away its own module (R-RUNGS-29), by his own words

**His words** (chat seat 44, Sun 22 Nov ~18:1x), asked whether lanes may remove their own
modules' lines from the manifest so the ladder's eight owed rungs can be wired and merged:
"Yes / I trust your recommendations / Do what is required to speed up". Loosening a guard
is his alone (CLAUDE.md); this is that yes.

**What changed.** `tests/guards/test_lanes.py`: a lane branch may now also *remove* the
manifest line of a module it owned on main (the merge-base manifest), and change that
module's files and tests while folding it away. Nothing else moves: removing or adding
another lane's line, editing any non-module line, and touching another lane's files are
refused as before. Before, `rungs-each-rung` waited on this since 19 Nov (R-RUNGS-29:
five of the eight owed rungs fold into another module), and MONEY rightly declined it
(#1417): a guard no lane owns.

**Driven (A7)**, on scratch clones whose main held the guard, each scenario on a
`lane/rungs-...` branch, `test_a_lane_changes_only_its_own_files`:

| scenario | old guard | new guard |
|---|---|---|
| fold own: remove `lab/rung_ci.py`'s line, delete it and its tests | FAIL | pass |
| remove MONEY's `desk/orders.py` line | FAIL | FAIL |
| add a planted `desk/zzz.py` line under MONEY's heading | FAIL | FAIL |
| edit a non-module line (MONEY's heading) | FAIL | FAIL |
| delete MONEY's `desk/orders.py` | FAIL | FAIL |

## 22 Nov - the zoo's thirteen daily rules join the morning round, and the zoo yields every line to the desk

His order (Sun 22 Nov 15:3x, "both now") under the same 14:1x ruling and conditions as above. Options for
where the daily zoo trades: (a) a second daily engine beside `day.trade`, which B2 forbids; (b) the zoo's
rules added to `strategy.STRATEGIES`, which would make them A-GATE candidates and change the desk's goldens;
(c) DECIDED: one more step at the end of the same morning round (`day._zoo`), after the desk's own orders,
on the same bars, the same send path and gate, behind the same switch (`Desk.zoo`, the file `zoo-on-paper`).
Options for the book: a separate book file cannot work (the paper account holds one position per line, and
the stop follows the line's newest buy, `restop`), so ONE OWNER PER LINE stands, and the desk comes first:
- THE ZOO YIELDS (`day._yields`): a line one of the desk's rules buys today that a zoo rule (daily or
  intraday) holds is sold out of the zoo first, under the zoo rule's id; the desk's "sold this morning"
  reads only the desk's own sales, so its buy goes as if the zoo were not there.
- THE GATE SEES ONE SIDE (`book.side`): a zoo order's gate counts the zoo's lines alone, a desk order's
  the desk's, so zoo lines fill none of the desk's five holdings, room or correlation cap. Not split: the
  pounds per underlying (`day_money.exposure`) still count the zoo's single shares (a few pounds against
  a 40% cap), recorded rather than built.
- ONE SHARE, ITS OWN ALLOWANCE: a daily zoo buy is one share on `orders.ZOO_ROOM` (moved from running.py,
  one home) and the zoo's own standing; refused as the desk's own (`day.refusal`, sold this morning).
- NEWS HOURLY: the morning round's zoo answers are kept as a `zoo <venue>` note, labelled MACHINERY TEST,
  NOT EVIDENCE OF AN EDGE, told only in his hourly line (`running.zoo_hour`), never in the round's message.
- Goldens unchanged: with no zoo fills every new path is a no-op (`_yields` sends nothing, `_side` is the
  whole book), and SimCity and replays never set the switch.
Check: `tests/unit/test_day_standing.py::test_the_daily_zoo_buys_one_share_a_rule_only_when_on_and_yields_the_desks_lines`.
Guard proven (A7): it failed first (no `intraday.ZOO_DAILY`); then with the gate given the whole book
("1 holdings already, at most 1"), with no yield (1 share, not more), and with the desk's "sold this
morning" reading the zoo's sales too (no VUAG bought).
Blind review (CANON A6.6) found one blocking fault, fixed: the zoo's sales were dated today, and the
paper door refuses an order not dated the session before (`placing.py`; the pretend broker never checks,
failure pattern 15), so no zoo sale would ever have filled. Now dated as the desk's own; the test records
every placed order's session and failed (dated Wednesday) before the fix.

## 22 Nov - the one-price-door guard, the last condition on the price-one-door hold

His ruling (~10:00, "paramount"): every price is read from market_history.db or market_live.db.
The hold on the ladder and grid jobs (runner ops 69) asked for all five doors AND
`tests/guards/test_one_price_door.py`; the five doors are on main (#1672, #1674, #1683, #1697,
money-door-slippage), but no card ever built the guard, so the hold could never lift (pattern 20).
The guard: outside seven writers named in the manifest as letting outside prices in, no line in
desk/ or lab/ asks the archive or reads a price file. Driven (A7) on a scratch worktree: green on
main; red naming `lab/ladder.py:354` for a planted `archive.fetch`, and `desk/day.py:525` for a
planted `read_csv`; green again with both removed.

## 22 Nov - a wait names a real request (guard), and four waits that could never lift

`tests/guards/test_waits.py`: every request an open box waits on is a request line in STATUS.
Driven (A7): red on main naming R-MONEY-31, R-RUNGS-14, R-RUNGS-7, R-RUNGS-9; green after.
R-RUNGS-9 (#544, #889) and R-RUNGS-14 (#508) were done but never lines: now `- [x]`, which
frees rungs-reproduce of them. R-RUNGS-7 is written as the open MONEY request it is.
money-restop waited on R-MONEY-31, never a line: its text ("the day's list message includes its
lost-stop entries") is the open R-MONEY-53, so the wait names that.

## 22 Nov - every desk rule is reached by the rulebook or the zoo (guard, G27)

Coordinator 96 (G27): desk/grimes.py landed (#1693, #1694) and nothing in desk/ or lab/ reaches
it, so its rules can never trade, even as the machinery test he ordered (zoo plus AG on paper).
`tests/guards/test_zoo_reach.py`: a desk module importing the rule declaration is named
eponymous_* (lab/rulebook.py globs those) or is imported by desk/intraday.py, the zoo's path.
Driven (A7) on a scratch worktree: red on main 10004db0 naming desk/grimes.py; green with #1696's
desk/intraday.py (the ten AG setups join the zoo). Rejected: "imported by any module" (the
rungs and eponymous rules are found by glob and would all read as orphans). It lands after #1696.

## 23 Nov - every open request has its own box (guard), and 30 run-on lines split
Runner ops 113, coordinator 107/110's H1: the runner reads one request per `- [ ]` line in STATUS, so a
request written inside another's line was never offered or was read as met (data-survivorship's re-offer
loop, R-DATA-68, 01:36). `tests/guards/test_lanes.py::test_every_open_request_has_its_own_box` refuses any
`R-X-n (later` or `(blocking` not at the head of its own checkbox line. Driven: RED on main's STATUS
(a63c9bf2 era, 26 run-on requests, R-MONEY-8 first), GREEN after this change splits all 30 run-on lines
mechanically, each request on its own line with its own words. A split request keeps its line's box
unless its own words say it is done (`[x]` before it, `(done ...`, `done in #n`, `Met by #n`): 15 such.
Tightening only; nothing is loosened.

## 23 Nov - one cap at one place over the whole round; the golden run moves (R-RUNNER-456)
Coordinator 140's ruling 13:1x(b), after two NO-GOs (#2036, #2055: a carried order had no intent and
no chain): the cap acts at ONE place, `day._send`, the one door every order of the round passes after
`book.intend` and before `book.chain`. It reads the round's answers so far; once `paper.MAX_ORDERS` (7,
paper's step time) asked the broker, the order is answered `Blocker.CARRIED`, chained and on the
morning's list. Order: stranger sales, desk sales, zoo yields, desk buys, then the zoo. Options: the
cap at each call site (rejected twice: no chain, four copies) or in the send door (taken). N2 decided:
an answer takes a slot only if the broker was asked (filled, or the broker's own BROKER answer); one
the gate, a halt, the kill switch, the book or a held line stopped takes none (test plants 16 killed
buys and the zoo still gets all 7). Golden run (canon B5, the desk approves goldens, his 22 Nov):
Mon 11 Aug 2025 decides 17 orders on Friday's bars; 7 go, 9 desk buys are carried (L07, L09, L11, L12,
L13, L16, L17, L20, VUAG), 1 is held. Carried buys are not re-sent (R-RUNNER-456 leaves the re-send
open), so the desk buys L12, L15, L16 on 13 Aug instead of L07, L09 on the 11th; two of them stop out
on 14-15 Aug. Fills (64), trips (32) and days (310) stand; costs move from 353.78 to 351.96 and
profit from 61.86 to -154.51. Before, the round sent every order whatever the step's time, which the 900 s step cannot hold
at 120 s a fill (failure pattern 24).

## 23 Nov - six operator waits that were not his hard lines, decided by the desk
Coordinator 140's ORDER 13:2x, carried out by runner ops 144. His 22 Nov ruling: "nothing parks on him but
hard lines" (live, credentials, spend, deleting data, loosening a guard). Six PLAN boxes carried
`waits: operator` with none of those behind them; four only needed runner ops to widen a claim.
Options: leave them parked (lanes idle for want of a card), or decide each by rule. Decided by rule:
data-members builds from the free page revisions and names every source with no free feed UNMEASURED (no
paid data before profit); rungs-each-rung widens to lab/rung.py and its calibration test (sample into rung
1); rungs-plateau-wired already names its four files and is held by its after: link alone; rungs-blocks
widens to lab/spec.py, its test and the manifest; rungs-fast-engine and rungs-eponymous are held by their
after: links alone, and real money stays his. data-disk-rolloff keeps its wait: deleting data is his.
Check: `tests/guards/test_lanes.py` still reads every remaining wait; the runner's READY gate holds each box
behind its after: link.

## 23 Nov - four RUNGS waits lifted; the known-answer kit before the fast engine
Coordinator 158's ruling 19:3x, carried out by runner ops 159. His words: 22 Nov "nothing parks on him but hard
lines", and 23 Nov 19:2x "allow the ladder to run 24x7". Options: keep `waits: operator` on four RUNGS boxes
(the ladder chain idles behind them) or let each be held by its after: links alone. Decided by rule: the waits
leave rungs-plateau-wired, rungs-eponymous, rungs-indicators (ticked) and rungs-fast-engine, none of them a hard
line; real money stays his. A new box, rungs-known-answer-kit, follows the blind review, and the fast engine
waits on it (a parity test first, canon B2). data-disk-rolloff keeps its wait: deleting data is his, and his
yes of 23 Nov 19:3x named five folders once, not a standing rule.
Check: `tests/guards/test_lanes.py` reads every wait and after: link; the runner's READY gate holds each box
behind its after: links.

## 24 Nov - the block bootstrap is wired into the ci rung (R-RUNNER-503, RUNGS lane)

`Rung.judge` now takes the first rung's verdict, the bars and the day's rates; the ci rung's
answer is its interval's, held to the block bootstrap (`rung_ci.bootstrap`): an interval PASS
whose redrawn runs of days made nothing or lost more than 2.5% of the time is DOUBT. Options for
that case: FAIL (the bootstrap gates, as its module says), DOUBT, or leave it a PASS. Decided
DOUBT, by canon LAD-08: FAIL is for an interval wholly below nothing; a PASS the days' runs do
not bear out is a doubt about the rule, never proof of a loss. Too few days to draw (THIN) leaves
the PASS standing (LAD-06). Golden verdicts moved: none (the ladder's golden and the registry
tests pass unchanged); calibration worlds now carry daily bars, as the bootstrap reads them.

## 24 Nov - the zoo's room loosened: 20 lines, 20 new a day, 5,000 pounds (R-RUNNER-506, MONEY lane)

His words, 24 Nov 11:4x: "Yes zoo cap to 20", and 11:5x: "this is a test environment that paper trades so you can
loosen the number of trades and portfolio sizes as required". Options: raise the desk's own five holdings too
(no: his 13 Nov ruling stands), or loosen the zoo alone. Decided the zoo alone, in `desk/orders.py`'s ZOO_ROOM:
at most 20 zoo lines (new `Settings.lines`, the gate's cap, 5 for the desk), 20 new zoo lines a day (was 10), zoo
capital 5,000 pounds (was 1,000, so one share of MU, NVDA or MSTR fits). The zoo stays one share an order (B6, his
22 Nov); the desk's rules, the risk gate and the kill switch are unchanged. Golden numbers moved: none.
Check: `tests/unit/test_orders.py` (the zoo refused at its 21st line, the desk still at its 6th, each setting
pinned), seen red on main first; `tests/unit/test_day_standing.py`'s zoo-total test now prices at the new capital.
The zoo's loss limits stay 2% a day and 5% a week of its capital, so they rise with it, to 100 and 250 pounds
(was 20 and 50): decided by his "loosen ... portfolio sizes as required"; paper only, the desk's own are unchanged.

## 26 Nov - the desk's ceiling raised from 18,000 to 30,000 lines (his ruling)

**His words.** In chat, Thursday 26 November 2026, about 13:45 UK, offered 20,000 (recommended),
22,000 or 18,000 kept, he chose "Raise to 22,000".

**His words, about 14:00 the same day.** "if we need to add more code to build the desk then this is ok. go to a limit that is sensible. what we need to be careful about is doon loops, bloat and sprawl. if we can monitor those things closely then line limits can grow as they are needed to ... if we need 50,000 lines to build the desk then this is fine as long as we know there is no doon loops, bloat and sprawl."

**Decided.** `BUDGET.json`'s phase 3 `product_lines` goes from 18,000 to 30,000, sized for the
money features and the five lane books; it rises again, by his words above, when the desk needs
it and the doom-loop (`tests/guards/test_churn.py`), bloat and sprawl checks are green. The guard
stays and still fails one line past the new ceiling; files stay under 800 lines each.

**Why.** The desk stood at 18,000 of 18,000, so every money feature had first to delete as
much as it added; his rulings of the same hour (risk-based sizing, trend and market filters,
TP1/TP2/TP3 take-profits: R-RUNNER-543 to 545) and the money fixes need room to land.

## 26 Nov - doom loops, bloat and sprawl held by code, not prose (his ruling)

**His words.** In chat, Thursday 26 November 2026, about 14:10 UK: "we have updated the claude.md
file and other md files to watch for doom loops, bloat and sprawl. it is clear that this is just
prose. i want you to add code wherever is needed to control doom loops, bloat and sprawl. this is
a must."

**What already held each.** Doom loops: `tests/guards/test_churn.py` and the runner's halt on a
second `fix` to the same file. Sprawl: the file and function size guards, the manifest's register
and wall, the versioned-copy and document-set guards. Bloat: the undocumented and whole-file-read
ratchets and the 300-line change cap.

**Added** (three ratchets in `tests/guards/test_ratchets.py`, each may fall and never rise against
main): duplicate function bodies in `desk/` and `lab/` (5 on main), top-level definitions that
nothing in `desk/`, `lab/`, `tests/` or `check.py` uses (0 on main), and constant names assigned
in two or more modules, every extra home counted (168 on main: failure pattern 8, whose debt this
closes; `CAPITAL` in `desk/command.py` and `lab/stop_rules.py` among them).

**Driven (A7).** On a copy of main whose ratchets passed, `desk/halt.py` was given a copy of
`desk/strategy.py`'s `_run`, an unused `planted_dead_function` and `CAPITAL = 3`: duplicates rose
5 to 6, unused 0 to 2, both failing; the two-homes test, first written to count names, did NOT
fail (CAPITAL already had two homes), so it was rewritten to count every extra home and driven
again: 168 to 169, failing. With the plants removed all pass.

## 26 Nov - the manifest split into one file per lane (guard restructured, stricter)

**His words** (Thu 26 Nov 17:5x, to chat seat 215): "check if you still agree that this fix is
the best one and them implement now. no more prose. build it." and "yes to all. now implement and
build and wire." The fix is the one recommended on 15 Nov (`kestrel2_notes/after-first-light.md`
:222 and :232): "manifest -> one fragment per lane", "split by lane, joined at read time by the one
loader, never rejoined on disk". Why now: on 26 Nov the runner's cards name `manifest.toml` 56
times, and one file is held by one lane at a time, so every card that registers a module waited
behind every other lane's (the governor's 'claims N').

**Shape.** `manifest.toml` keeps `[packages.*]`, `[lanes]` and the two package markers;
`manifest/<lane>.toml` holds each lane's `[modules]`, exactly the lines once under its heading
(174 modules: data 36, money 49, paper 25, grid 8, rungs 54; checked equal before and after).
One loader, `manifest()` in `tests/guards/test_guards.py`, merges them for every reader
(`test_guards.py`, `test_lanes.py`); `check.py`, `test_one_price_door.py` and `test_ratchets.py`
only name the manifest in prose, so they needed no change.

**Every rule as strict or stricter.** A module's lane is the file it sits in, not a comment
heading. The loader fails on a module listed twice, a file in `manifest/` not named for a lane, a
lane without its file, a fragment holding anything but `[modules]`, and a lane module in
`manifest.toml` (all new refusals). A lane branch may change only its own fragment, and there only
module lines (as before); `manifest.toml` itself, once open to a lane's module lines, is now
refused to every lane branch, and the claim test excuses only the lane's own fragment where it
excused all of `manifest.toml`. The guard-change warning on GitHub names `manifest/` too.

**Driven (A7)**, on a clone whose main was this change, each plant alone on a `lane/money-` branch:
1. `desk/book.py` also listed in `manifest/paper.toml`: "manifest/paper.toml lists ['desk/book.py'],
   listed already: one home each".
2. the money branch edits `manifest/paper.toml`: "the money lane may not change
   ['manifest/paper.toml']".
3. the money branch edits `manifest.toml`: "the money lane may not change ['manifest.toml']".
4. `desk/zzdrive.py` with no line: "not in the manifest: ['desk/zzdrive.py']".
5. a comment added to `manifest/money.toml`: "may only register or fold away modules: ['+# a note']".
6. `manifest/zoo.toml`: "manifest/ holds [... 'zoo.toml']; exactly one file per lane".
7. a lane module in `manifest.toml`: "manifest.toml lists lane modules ['desk/zzdrive.py']".
Control: the money branch registering `desk/zzdrive.py` in `manifest/money.toml` passes both tests.
Open pull requests that edit `manifest.toml` (#2107) rebase onto their lane's fragment; the
runner's card claims are renamed by runner ops after this lands.

## 26 Nov - the one progress number has one function, `lab/progress.py` (his order, ~20:1x)

CANON Part C marked it OWED: the Telegram counted ticked boxes in the runner's own code and
STATUS and SCOREBOARD by hand. `lab/progress.py` is now the one count: boxes `- [x]` in
`docs/PLAN.md` at a window's end that were not ticked at its start (main's last first-parent
commit before each moment), per lane book and OTHER; `python -m lab.progress` prints it as one
JSON line. Decided by rule, with the options:
- **Where.** `desk/` holds 100 files, its ceiling (`BUDGET.json`), and the count is not the
  trading core; `lab/` had about 6,100 lines of room. So `lab/`.
- **Whose.** Every lane and the runner read it, but `manifest.toml` refuses any module that is
  not a package marker (the 26 Nov split), and widening that is loosening a guard. So a lane
  holds it: RUNGS, which already keeps the other outcome count beside it in CLAUDE.md
  (strategies through the ladder), registered in `manifest/rungs.toml`.
- **One parser.** None existed in `desk/` or `lab/`; the only ones are the guards' note reader
  (`tests/guards/test_lanes.py`) and the runner's `slots.boxes`, outside the repository. The
  runner reads this module instead of counting (runner ops wires it); the guards' reader is
  left as found, not fixed.
- **Which boxes.** Every box counts, umbrellas and boxes outside the books too, as CLAUDE.md
  says "plan boxes"; a box is known by its note's id, else its words, so a box without an id
  whose words change as it is ticked counts once, and one whose words change while already
  ticked would count again (none seen; boxes with work carry ids).
Checked: `tests/unit/test_progress.py`, seen red (no module) then green; on main at ba666d4b it
printed 3 for 24 h, the three DATA boxes the plan's own diff shows ticked.

## 26 Nov - a WEAK fit with the book is graded, not held back (RUNGS)

Ruled by chat seat 215, asked by the fit rung's session (#2233): the fit rung is a soft rung, so its
WEAK is a scorecard mark like the regime rung's and its FAIL still holds a cell back. `verdict.GRADED`
names "fit" (`rung_fit.RUNG.name` once #2233 lands). Seen red first: a WEAK fit held a cell back in
`test_lab_verdict.py`'s scorecard test.

## 26 Nov - two rungs before EPON: liquidity and capacity, and fit with the book (his order)

**His order** (Thu 26 Nov 20:2x, through chat seat 215): two new rungs on the ladder before the
overnight EPON run, each able to fail a rule, their bars written here before any EPON result.
Written before either rung's code, and before any EPON row exists.

**Both read the first rung and only lower its PASS** (as the costs rung does): a cell the first
rung did not pass keeps its answer, so noise passes them at the first rung's rate and nothing is
computed for it. THIN and FAULT stay THIN and FAULT (LAD-06).

**Liquidity (`lab/rung_liquidity.py`).** Each judged trade's shares, as the first rung sized them
by the desk's one sizing home (`orders.size`, from the one capital), set against the line's volume
on the day each leg filled. FAIL when any leg is more than `orders.LIQUIDITY` (1%) of its day's
volume. *A day of no volume recorded* is not read: the history database holds such days on 634
of its 2,063 lines (85,559 of 11.0 million bars; WPP, a FTSE 100 company, on 3,277), so a zero is
the record's gap, not a market that did not trade; failing on it would fail a line on its data
(pattern 10). Each such leg is counted in the reason; with no leg read the rule is THIN. Found by
the blind review of #2230, before any EPON result. *Why 1%:* it is already the desk's
number (SIZ-10: no position above 1% of a line's traded value), so it keeps one home (pattern 8);
under 1% of a day's volume is the usual retail participation bar, below which a market order's
impact is small (Almgren, Thum, Hauptmann and Li 2005, square-root impact). The desk holds it to
20 days' value; the rung asks the stricter question his order named, the trade's own day, and the
worst leg, as the worst fold is judged on. *Options not taken:* 5% or 10% of volume (an
institution's participation, not a family's market order); the median leg (a thin day would hide).
**Capacity**, in its reason: the largest pot at which the worst leg is still at 1%, the capital
times 1% over the worst leg's share, since shares grow with the pot.

**Fit (`lab/rung_fit.py`).** The cell's daily returns on its own line against those of each rule
already trading on paper on that line: the desk's five (`strategy.STRATEGIES`), less the cell's
own rule's family (the rule, or the one a variant moves a setting of), and later any rule the ladder promotes (none yet). NOT the zoo (decided by chat
seat 215, 26 Nov, by canon B6): the zoo trades only as a paper MACHINERY TEST, one share, never
evidence, and a rule must never be graded down for resembling a machinery test. A day's return is the line's
close-to-close move when the rule held after the close before, else nothing, the same formula for
both, so costs (a level, not a co-movement) do not enter. Pearson over the cell's window; a rule
that never held there says nothing and is passed over. WEAK (`Answer.DOUBT`) above 0.70; FAIL above
0.90. *Why 0.90:* it is the desk's own correlation gate (`Settings.correlation`): a buy that moves
past 0.90 with a line held is refused, so such a rule could not be traded beside the other; one
home. *Why 0.70:* a correlation of 0.70 shares about half (0.49) of its day-to-day swings with a
rule already running, so half its risk is not new; the rung's own number, homed in the module.
*Options not taken:* one bar (no grade between new and copied); across lines (the desk's
correlation gate and `lab/bets.py` own the book's lines together). `lab/verdict.py`'s
`GRADED` names `fit` (#2239), so a WEAK is the scorecard's and only a FAIL holds a cell back.
*Golden (B5, the desk approves goldens, his 22 Nov):* no answer moves. The ladder's fixture book
(`tests/unit/test_lab_ladder.py`) traded one share a day, which the liquidity rung rightly FAILS;
its two lines now trade a million shares a day, so the planted edge still passes every rung, and
`tests/unit/test_lab_rung_golden.py` gains one `liquidity` row a cell: PASS, its worst leg 0.0213%
of its day, a capacity of 469,484 pounds; and the noise kept at the first rung's FAIL.

## 2026-11-27 — the stress rung's reason names every untested episode (R-RUNNER-550, #2254)

The stress rung's judged reason named only the worst scenario, so a line untested for 2008 or
2020 showed PASS with no word that the episode went untested (failure pattern 10, silent). The
reason now ends `; untested: <episode names>` whenever any episode was not shown (landed in
#2254; this entry is its record, which #2254 left out and the duplicate #2270 carried). Options:
change the answer to THIN for any untested episode (rejected: untested is not survived, but the
tested scenarios still count, and `Stressed.judged` already gives THIN when nothing was tested),
or say it in the reason only (taken). Proven by `tests/unit/test_lab_stress.py`.

*Golden (B5, the desk approves goldens, his 22 Nov):* the fixture book's `stress` row in
`tests/unit/test_lab_rung_golden.py`, a PASS, gains `; untested: the 2008 crash` (the fixture
history begins after 2008); no answer moves.
*Fit's golden (B5):* no answer moves; each cell of the fixture book gains a `fit` row. The planted
edge FAILS it: a breakout on one line rising for years is held on the same days by the desk's
own trend rules, and moves 0.91 with `supertrend_10_3`, one of the five (so dropping the zoo does
not move it). On EPON, expect trend rules on a trending line to meet the same bar beside the
desk's trend rules; that is the rung working, not a fault.

## 27 Nov - a ticked box that says what remains may not rise (coordinator 221, 01:18 (4))

`money-simcity-withdrawn-day` was ticked on 26 Nov while its note said "Remains: read the next
deep run's verdict"; both deep runs since timed out at 7200 s with no verdict, so the tick
counted progress its check had not earned (failure pattern 3). It is unticked, and
`test_ticked_boxes_that_say_remains_never_rise` (tests/guards/test_ratchets.py) holds the count
of ticked boxes whose note says `Remains:` to main's: it may fall, never rise. A refusal of all
of them would have turned main red on 26 standing boxes, so it is a ratchet, like the two-homes one.
*Driven (A7):* planted on this branch, `money-simcity-withdrawn-day` ticked again and `data-tiers`
ticked with "Remains: planted": FAILED, "rise from 26 on main to 27; new: ['data-tiers']";
restored, it passes.

## 27 Nov - the check runs the pinned tools (coordinator 221, 01:3x (8))

A lane's "types clean" passed on the PC while GitHub's types step failed (#2233,
lab/rung_fit.py): `check.py` runs each tool under the python that started it, and the PC's own
python has mypy 2.3.0 and numpy 2.3.5 where requirements.txt pins 1.14.1 and 2.1.3. Sessions the
runner starts get .venv first on PATH (checked 27 Nov in Git Bash and PowerShell, profile or
not); a session started any other way may not. `test_the_check_runs_the_pinned_tools`
(tests/guards/test_pinned_tools.py) fails when any pinned package runs at another version, so
the check refuses to call such a run green. Failure pattern 5's twin, folded into its lines.
*Driven (A7):* run with the PC's own python (Python311), it FAILED: "mypy: pinned 1.14.1,
running 2.3.0; pytest: pinned 8.3.4, running 9.0.2; numpy: pinned 2.1.3, running 2.3.5"; with
.venv's python it passes.

## 26 Nov - plateau is judged on every cell (L17, RUNGS)

**Why.** Nothing could go forward: `verdict_parts.goes` asks that no rung be unrun, and plateau was
always unrun, as the ladder hands `verdict.judge` no surface (`lab/ladder.py`, claimed by RUNGS-s4).
Chat seat 215's order (26 Nov): the verdict builds the plateau itself, the one home of the answer.

**Options.** (a) the ladder builds the surface (its file is claimed; two homes for one rung);
(b) `verdict.judge` builds it when handed none (chosen). Its parameter goes dead: dropping it is a
RUNGS follow-up once RUNGS-s4 frees `lab/ladder.py`.

**What it does.** A rule with no ranges is FIXED: NOT APPLICABLE, a PASS (decision a). A ranged
rule's own setting that failed its first rung is 0 deep whatever its neighbours, so it FAILs with
no variant run. Only a cell whose own setting passed has its row's variants (3 to 27) run on its
own line, window and bars. Found on the way: `published.proven` refused every variant (no
publication under a variant's name), so a variant could never be judged. A variant is its row's
code at other settings, so it is held to its row's publication; a variant of a row with none is
still refused (`test_a_variant_is_held_to_its_rows_publication_and_refused_without_one`). A basket
keeps its own unrun line, so its pass is still no pass of the whole ladder.

**The golden moves (B5).** `test_lab_rung_golden.py`'s edge row gains a plateau rung, PASS as NOT
APPLICABLE (the breakout has no settings); no answer and no other rung changes. The noise row
stops at its hard fail before plateau, so it is unchanged.

**Cost, measured** on a 2,400-bar walk: 0.4 s a variant, about 3.6 s for a passing cell (9
variants on average). EPON's ~21,000 cells: at most ~21 CPU hours were every cell to pass, under
four hours on the pool's six workers; in practice only passing cells pay, a small share.

## 26 Nov - reproduce, with no author's figure, is judged on determinism (RUNGS)

**Ruled by chat seat 215** (26 Nov, 18:5x). A rule with no author's figure on file stayed UNRUN
for ever (`verdict.NO_FIGURE`), and `goes()` lets nothing forward with a rung unrun. No figure
is on file (`reproduce.FIGURES` is empty), so no rule could ever go forward.

**Options.** (a) keep it UNRUN until figures are read: requiring a figure that does not exist
forbids every unpublished rule for ever and tests nothing of the rule; (b) excuse it: a rung
that cannot fail; (c) judge it by determinism as PLUMB LINE v2 defines reproduce, "identical
verdict on a re-run with the same seed and data" (chosen). The determinism test can fail, so it
is a real rung (A7).

**What it does.** With no figure, the cell and its first rung are run again on the same bars
and code; PASS only on the identical verdict (every priced trade, the t and the answer), and a
FAIL is a hard fail that stops the line. Its reason names the form: "no author's figure: judged
on determinism". A rule with a figure keeps the author's-figure test, whose reason begins
"reproduced:". The shuffle is not run twice: it is seeded by the trial's name. Cost: one more
first-rung run a cell, about 0.4 s.

**Driven (A7).** A planted coin (the cell drops its last trade on every other run) FAILs the
rung; the breakout on a walk PASSes
(`test_a_rule_with_no_figure_is_judged_on_determinism_and_a_planted_coin_fails_it`).

**The golden moves (B5).** `test_lab_rung_golden.py`'s edge row gains a reproduce rung, PASS on
determinism; no answer and no other rung changes. Its noise row stops at its hard fail first.

**Blind review (26 Nov, Fable, CANON A6 step 6): one blocking finding, fixed.** Determinism stood in
for every rule with no figure, Faber's too, whose author's test binds (`published_epon.TESTED`,
`candidate`): his printed figure would never have been asked, and `promotion.Candidate` would have
let him onto paper unreproduced. Now determinism judges only a rule no author's test binds; one
that binds keeps reproduce UNRUN (`NO_FIGURE`) until its figure is on file and reproduced. Seen red
first: `test_a_rule_whose_authors_test_binds_waits_for_its_figure_never_for_determinism`.

## 27 Nov - every open lane box names its `check:` (the box is the card, item 3; his "Yes, all of it")
Asked "adopt Fable's design in full, including retiring the desk/ 100-file count", he answered
"Yes, all of it" (Fri 27 Nov). Its first repository piece: a PLAN box is the only unit of work, and
the runner runs its `check:` on main before it spends a session (green ticks it, never a hand-out).
Format: one more key in the box's note, `check: tests/<file>.py::test_<name>[, ...]`, a pytest node
id whose file one of the box's own `files:` matches, so its session can write it. Required on every
open non-umbrella box under `### The <lane> lane's book`, read as the runner's `slots.boxes` reads it.
All 47 open boxes carry one (48 before rungs-plateau-wired was ticked on main). 46 name the new test the box will write (none exists on main, so
each fails until built); `rungs-each-rung`, whose text says "Remains: none", names the registry test
already on main, so the runner's pre-flight ticks it. Boxes whose remains are time or a run (grid-week,
paper-supervised, the windows task) name the fixture test their evidence will need; options weighed:
an existing passing test (rejected: the runner would tick unfinished work), a command instead of a
test id (rejected: one kind of check, one runner path), no check for such boxes (rejected: the hole
patterns 12 and 22 come through).
Check: `tests/guards/test_lanes.py::test_every_open_box_names_its_check`, and `_notes` refuses a
malformed check. Driven RED on main before the checks were added: all 48 boxes named
("data: data-isa-twins", ... "rungs: rungs-leveraged"); planted `::A_line_moves...` (not a test id):
"a check is a test id"; planted `data-tiers` checking `tests/unit/test_day.py` (outside its files):
named with the file. Each plant reverted; the guard green with the 48 checks.
## 27 Nov - the desk/ 100-file count retired for ownership and naming guards (his words)
Asked "adopt Fable's design in full, including retiring the desk/ 100-file count", the operator
answered **"Yes, all of it"** (Fri 27 Nov, recorded in the after-first-light queue). This loosens a
guard, so it is his alone; his words are quoted here before the commit that changes `BUDGET.json`.
Why: the count contradicts the 800-line file cap and the hub splits (a split needs a file; at 100
of 100 none fits), it blocked DATA six times today (stooq-into-desk), and 25 desk/ files under 70
lines are `_parts` fragments made to dodge it. Kept hard: desk/ 30,000 and lab/ 20,000 lines, 800
per file, 50 per function. In its place, two guards (`tests/guards/test_guards.py`): every desk/
module is a row of its lane's manifest file with one owner and the one thing it owns; and no
`_parts`, `_parts2` (or like fragment) name may be added in desk/ or lab/, the existing ones only
falling (failure pattern 6 extended).
Driven RED before the file count was removed: a planted `desk/book_parts3.py`, registered,
"fragment names added: ['desk/book_parts3.py']"; a planted `desk/plantowner.py` whose row says
`" "`, "desk/ modules with no lane or no stated job: ['desk/plantowner.py']". Both reverted; both
green on main's 100 desk/ files (14 desk/ and 6 lab/ fragments stand and may only fall).
## 2026-11-27 — MONEY: the desk's files read once until written (deep SimCity 7200 s)

**What.** The deep run timed out every run on 27 Nov. It was never stuck: since #2187/#2287 a
world lives every session from VUAG's first bar (about 1,600 days), and a day's work grew with
the days behind it (one world of the saved lines: 220k Python calls a day at day 50, 1.12M at day
1,500; 0.3 s to 1.3 s). `book_parts.read_once` keeps one reading per file kind under the file's
stamp, dropped by `keep`; the ledger's split, the rates and the records read through it;
`book.interest` finds a day's earning once per run of idle days and adds it per day (the same
sum). After: 200k at day 50, 707k at day 1,500 (-37%), still growing.

**Test changed, not weakened.** `test_a_round_trip_pairs_each_sale...` counted calls of
`rates_kept`; `pounds_per` no longer calls it, so the count moved to opens of `rates.csv` after a
fresh write: still exactly one read for all the trips. Seen red first:
`test_a_day_reads_the_desks_files_no_more_often_however_many_days_lie_behind_it` (rates 4 reads
for 1 write each day on the old code). Blind review (27 Nov): nothing blocking; its one note, a
rewrite in place keeps the stamp, is said on `read_once`.

**Left.** The record still re-prices the whole ledger and rewrites every row, and even flat the
20 worlds x ~1,600 days at 0.3 s is about 2.8 h > 7200 s: a bounded world span, parallel worlds,
or a LIMIT sized to the night is the next card's choice (open orders O54).

## 2026-11-27 — MONEY: a SimCity day's work is flat however many days lie behind it

**What.** After #2400 a day still grew with the days behind it (real store, one world: 267k calls
at day 100, 531k at 800, 684k at 1,500). Every source fixed where the work is made, no result
changed: `book_parts.add` appends a record's new rows (still written whole and swapped in) and
grows its `Rows` reading by them, so the records, the rates and the ledger are never parsed whole
again after the desk's own write; `publish` adds one row, `record_rates` the day's new rates, the
ledger its new fills (a correction still rewrites it); `Charges.amounts` reads the five lines off
(astuple deep-copied them: a third of a day); `round_trips` and `interest` are carried on from the
last asking over the fills since (`book._summed`, the same additions in the same order, afresh on
any other ledger); `standing` reads the week back from the last record; bars are sliced by
bisection (`store_parts.upto`). After, same store: 114k at day 100, 154k at 800, 156k at 1,500
(the rise to 800 is lines begun, not days lived).

**Seen red first.** `test_a_days_work_does_not_grow_with_the_days_the_desk_has_lived` (a market
whose months are alike: day 280's calls within 1.1x of day 200's): 87,780 -> 126,288 on main.
`test_the_round_trips_and_interest_carried_on_each_day_are_those_summed_afresh` driven red by a
planted 1E-20 in the carried interest; the unended-file case of
`test_a_record_added_to_is_read_as_if_read_whole...` red with the newline check taken out.

**Tests changed, not weakened.** The ledger is opened once, not twice, after the desk's own fill
(its reading grown): the count tightened 2 -> 1, another writer's rewrite still exactly one read.
The round trips' "one read of the rates" now follows a rewrite by another hand: re-keeping a day's
kept rates writes nothing. The reads-per-day sanity line "the rates are read daily" became "the
rates and records are written every day and read whole at most twice in the world".

**Blind review (27 Nov).** Nothing blocking; a fuzz of 12 seeds x 60 days (late fills,
corrections, earlier days asked) against the old code found 0 differences. Fixed: `add` refused a
file whose last row is unended (it would run on into it), and a rates file of another hand is
written whole again rather than refused. Minor, kept: bars must run in day order (they do, the
day already reads `bars[-1]`); a parse error now names its file.

**Found, not fixed.** `Pretend.fills()` gives every fill since the world began, so `collect`
scans them all (the Broker contract, IBKR gives the day's); `simcity._market` rebuilds a line's
tuple per bar (quadratic in a world's making, not its days); a few cheap per-fill scans remain
(`positions`, `side`, `_holders`), about 9% over 90 days in the test world.

## 26 Nov - the rest of the answer key (PLUMB LINE v2 step 2, RUNGS)

Seat 215's order, the rest of the key, every rung real (no rung's own result stubbed):
- **The drift-rider** (`Dart`, in or out with a chance of a tenth a day by the day's own seed) on four
  US lines rising 0.1% a day, run EASED as EPON runs: the real shuffle FAILs it on every line
  (shares 0.23 to 0.91) and the market rung FAILs it beyond its own line's moves; on NVDA its first
  rung PASSes (2.45), so the key shows the first rung fooled and the later rungs catching it.
x- **Planted edges at a true t of 1, 2, 3 and 4** (the churner on the kit's paid line): stated first-rung pass rates 0.16, 0.50, 0.84, 0.98, found 0.20, 0.65, 0.95, 1.00 on 20 lines each. The blind review judged the calibration FAIL: every mean t ran about 0.3 high and the tolerances hid it. **Fixed (R-RUNNER-553, 27 Nov):** the tilt measured at each t on 200 unused seeds and fitted (B -0.00158 -> -0.00132, SD 0.0541 -> 0.0532): mean t 1.02, 1.99, 3.08, 4.03 (within 0.25), pass rates within 0.15 and rising. Seen red first with the old B and SD.
- **A delisted line** (AMD cut at 2023-06-30 among 16): judged, FAIL, never an error; the 2025 fold
  pooled over the 15 lines still trading. Its regimes rung FAULTed when this was written; #2278
  fixed that on main.
- **L17's gate met:** the kit's paid edge went forward on every line deep enough to take its trades,
  until rung 15 (#2414, below).

**Driven (A7)**, each against a planted fault from a plugin outside the tree: the shuffle replaced
by a constant pass (main's fake proof) turns the drift-rider's shuffle row red; a ladder that
passes everything turns the noise test red (9 of 160 went forward); a first rung passing any t
above nothing turns the planted-edge rates red. The paid-edge test was red on the plateau branch
alone, reproduce still UNRUN.

**Shard weights.** `check.py` SECONDS weighs the two key files as measured on the PC (WEIGHTS), so
the sharder does not weigh them by size as near nothing. A weight loosens nothing.

**Merged with the liquidity rung (#2230).** The paid edge's lines traded one share a day, which
the liquidity rung rightly FAILS, so the paid edge stopped going forward.

**Blind review (27 Nov, CANON A6 step 6): BLOCK, three findings, each fixed (after #2237 landed, here).**
- *L17 ticked with no planted edge going forward.* The kit's paid lines now trade a million shares a
  day, and `test_the_paid_edge_goes_forward_on_every_line_and_no_settings_block_it` asserts `goes`
  on every one; the same four lines at one share a day keep liquidity's FAIL row, the one rung
  holding them back (one line alone pools its folds over one line, DOUBT, so it is four).
- *The noise test measured liquidity, not the ladder.* Its walks traded one share a day, so liquidity
  refused any noise the gains-judging rungs let through. The walks are deep now. Driven, with every gate
  but liquidity leaking (the first rung passing any t, `verdict.judge`'s rungs read as passed, of
  the declared rungs only liquidity read): the deep test goes red (148 of 160 went forward); on the
  old one-share walks the same leak stays green (0), the gap the review found.
- *The planted-edge tolerances hid the t + 0.3 bias.* Fixed by R-RUNNER-553 (above), measured at
  the tilt. Driven: the old B turns the test red (mean t 1.27, 2.26, 3.37, 4.33).
Notes taken: a missing t is asserted, never read as 0; the rates must rise strictly. The two files take 438 s and 380 s on the PC; `check.py` SECONDS and `test_check.py`'s MEASURED stay as on main (GitHub's own durations set them).
**Merged with rung 15 (#2414, 28 Nov).** Its whole gain is the next open's jump, so the late rung
FAILs the paid edge on every line: on the deep lines late is the one rung holding it back, on the
one-share lines liquidity and late. The crowd is the planted edge that goes forward (#2414).

## 27 Nov - the rulebooks name the box as the unit of work (design appendix (a), his "Yes, all of it")
Replacements only; `test_the_rulebooks_stay_short` holds the caps (CANON 198 to 197 lines). CANON C
"Work in progress is capped" becomes "A box is the only unit of work" (pre-flight, typed endings,
two endings without a tick set it aside), its runner drives marked OWED until they land. CANON C's
"the deny hook is OWED" was stale: the hook is `hooks/guard.py` in the notes, built 22 Nov.
FAILURE_PATTERNS 3's progress number is plan boxes ticked on main per 24 hours, as CLAUDE.md says,
no longer scenes passing out of seven.

## 27 Nov - a box opened already met is refused (the box is the card; his "Yes, all of it")
A box whose `check:` already passes on main when it is opened is busy work: pre-flight ticks it
at once, or a session finds nothing to do. `tests/guards/test_lanes.py::test_a_box_opened_here_fails_its_check_on_main`
reads every check this change gives an open lane box, new or changed against main, and refuses
one that passes on main: a test not yet written there passes this guard at once; one that exists
is run in a scratch worktree of main's commit. The runner may call it on any branch that opens
boxes. Driven RED on its first run, on #2388's branch before it landed: `rungs-each-rung` ("Remains: none")
names `test_lab_rung_registry.py::test_every_rung_module_is_on_the_ladders_path_and_the_map_names_none_unwired`,
green on main, "boxes opened already met on main". Green once #2388 is main (no check new).
`_git` there now decodes as UTF-8: Windows' codepage dropped `git show` of PLAN.md to None.
Driven again on main after #2388: `rungs-sets` given an existing passing test of its file
(`test_a_line_is_traded_only_while_a_member_and_a_london_line_says_it_is_not_corrected`), RED,
"boxes opened already met on main"; given a test not yet written, green. Both reverted.

## 27 Nov - the rung map leaves the ladder's docstring (R-RUNNER-571, RUNGS, Builder R)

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
## 27 Nov - the known-answer kit's planted edge is a crowd (L15b, Builder R2)
The breakout's planted rise cannot go forward (#2402): any trend rule hears it (fit 0.91), so it is
no edge of its own. Options weighed: (a) deepen and lengthen the breakout walks: fit still FAILS by
design; (b) the rung kit's paid churner: a next-open jump that a one-bar-late rung (E13) must FAIL,
so it cannot be the edge that goes forward on every rung; (c) an edge only its rule hears that
lasts. Chose (c), test data only, no rung touched: `Crowd` is in while the day's volume is crowded
(2,000,000 shares against 1,000,000); crowded spells of about 8 days rise 0.4% a day, quiet spells
of about 16 give half of it back, so the line goes nowhere, under 1.5% of noise, on the four US
lines beside SPY. Why 17 years: an honest edge sits under the yearly Sharpe flag of 2 (canon B6),
and on 2,400 days a Sharpe that size was too thin for both regime windows to pass apart (t 1.1 to
2.9, regimes FAIL on every line, probed). Over 6,200 days at a rise of 0.4%: t 4.9 to 6.3, yearly
Sharpe 1.19 to 1.54, fit 0.43 to 0.55, costs 5.7 to 7.3 times, both windows PASS, every rung run and
passed on all four lines (`goes`). A rise of 0.3% left every line short; 0.5% also passes, nearer the
flag (1.49 to 1.79). The noise twin, the same spells with no rise, FAILS at the first rung after
costs on every line (t -2.57 to -0.61), so liquidity is not what refuses it.
`test_a_planted_edge_reads_pass_through_the_whole_ladder` was red first (on 2,400 days, regimes),
green after. job-ladder.hold is the coordinator's to lift (E21), not this change's.

## 27 Nov - rung 15, one bar late (E13, R-RUNNER-572, Builder R2), before any EPON result
A rule whose edge sits in the one open after its signal is paid on a fill the desk cannot rely on
(a missed order, a restart, a slow broker), and is often a bar-timing fault in the test itself.
`lab/rung_late.py` makes every trade the first rung judged one bar later, buy and sale alike, and
prices them by the first rung's own pricing (`rung.judge`: the desk's sizing, the pretend broker's
fills and stop, the broker's costs, each leg at its own day's rate), so no second pricing path.
THE BAR, options weighed: (a) FAIL only when the late mean gain after costs is below nothing; (b)
the first rung's own rule on the late trades (MIN_TRADES, T_PASS); (c) a share of the on-time
mean kept. Chose (b): one rule, already calibrated, no new number; (a) passes an edge that is
noise a bar late, (c) is a number with no home. Its answer is that rule's (PASS, FAIL, THIN or
FAULT); it only lowers a PASS, as liquidity does, and it is a hard rung (not GRADED): its FAIL
stops a cell going forward. The reason names both sides: trades, mean gain after costs, t.
Known answers: the kit's churner on its paid line (the whole gain is the next open's jump) PASSES
on time and FAILS a bar late; the kit's crowd PASSES a bar late and still goes forward through the
whole ladder; the fixture breakout's trend edge keeps most of it (12.62% to 11.41% a trade, t 5.09
to 4.70, golden row pinned); a cell the first rung did not pass is not priced again. The rung
kit's paid edge is now held by liquidity and late (its L17 test names both). `tests/unit/test_lab_rung_late.py` was red first (no rung_late module), then green. Edges, from
its blind review: a late trade is sized at its own close, so its stop is its own and may sell it
on the on-time sale's day; a pass on exactly 30 trades whose last falls off the bars is THIN late
and does not go forward (too few to say), recorded rather than special-cased.
## 27 Nov - every limit has one home (design item 7, Builder 3b)
A limit copied out of `BUDGET.json` stays behind when the file changes, and the copy is what a
session reads (pattern 8; the runner's own pin of its budget did this today). Options weighed: (a)
search every file for every number in `BUDGET.json`: 50 and 20,000 also mean seconds and bytes in
`check.py`, so it cries wolf; (b) search where a limit is restated, the guards that enforce limits
and the three rulebooks, for any number past a day of the month or any fraction: chosen. A guard
reads the figure from `BUDGET.json`; a rulebook names the file. `test_each_limit_has_one_home` was
RED on main with four copies (CANON.md:4 200, CANON.md:74 50 and 800, test_guards.py:192 1.5), and
RED again on a planted `PLANTED_CAP = 8914 + 30000` in a guard (30000 named, 8914 rightly not: it is
the runner's figure, and its drive is the runner's). The two CANON lines now name `BUDGET.json` in
place of the figures, same rule, same line count; the comment lost its copy. Green after.
## 27 Nov - file replaces may fall, never rise (design L16, Builder 3b)
Windows refuses to swap a file another process holds open (pattern 19), so every `path.replace`
in `desk/` and `lab/` is a place a live job can fail. Options weighed: (a) build the one locked
writer first: right, but it touches every lane's writers at once; (b) a ratchet now, so the count
can only fall while the writer is built: chosen, as for whole-file reads. A replace is a call of
`replace` or `rename` with one argument and no names (a text's replace takes two, a time's takes
names) or `os.replace`/`os.rename`: 19 on main, each checked by hand against a grep.
`test_file_replaces_never_rise` was RED on a planted `tmp.replace(path)` in desk/quality.py
("rise from 19 on main to 20"), green with it removed.

## 27 Nov - book.send's fault matrix (design L8, pattern 23, Builder 3b)
The send path learnt each broker behaviour from a live fault (#373, #860, #1008, #1014, #1031). One
table now crosses the six moments a send asks the broker's door something (report, holdings,
stops, before and after place, fills) with four answers in place of the one asked (Disconnected,
Crash, a timeout, an unknown word): 24 rows, each judged by two rules, through the pretend broker
with a door that breaks once. An order the broker received is never forgotten (its fills booked,
its note kept, or the kill switch on), and the next send never buys it twice nor leaves the book
apart from the broker. `tests/unit/test_book_matrix.py`: green on main; RED on a planted
`going.unlink()` on a disconnect after the send (the 20 Nov fault, "the broker holds o-1, the book
forgot it"), and on a send that never asks the broker first (6 rows). Tests only, no desk change.
Left of pattern 23's debt: which of these four answers each real gateway message becomes
(desk/paper.py's table), and the same rows in SimCity (R-RUNNER-392).
## 27 Nov - an open box names only files its own lane may change (design item 3, Builder 3b)
The box is the card: the runner reads each open box's id, files, after:, waits: and check: (every
one already guarded at any depth). A lane branch may never change another lane's file
(`test_a_lane_changes_only_its_own_files`; no claim overrides it), so a box naming one is handed
out, built and refused, or drifts outside its claim (patterns 12, 21; #2350, #2375, #2383 each
ended 'outside this claim'). Options weighed: (a) let the runner grant two-lane claims: the repo
refuses them whatever the runner grants; (b) refuse such a box in the book: chosen. Work another
lane must do is that lane's box, and this one goes `after:` it; work that cannot be split is a
builder's, not a lane box. `test_an_open_box_names_only_files_its_lane_may_change` was RED on main
with 13 files in 6 boxes (money-epon-room, zoo-own-side, money-connors7, money-door-pound,
money-round-cap: RUNGS's or PAPER's files; rungs-rows-as-rules: MONEY's). Lead 271 ruled the strip
mine, `files:` fields only: each foreign file leaves its box (a session ends BLOCKED on it, never
outside its claim), and so do manifest.toml and manifest/money.toml (item 4). money-round-cap moves
whole to PAPER's book: MONEY's half landed (#2084), and what remains, running's CARRIED resend, and
its check are desk/running.py's (as paper-step-time was split from it, 23 Nov). Green after.

## 27 Nov - no file in more open boxes than its lane has slots; no hub in any box (design item 4, G30)
Two sessions never hold one file, so a file named by more of a lane's open boxes than the lane has
slots leaves slots idle behind it (claims-wait idle on 15, 21, 22 and 26 Nov; manifest.toml in 56
cards on 26 Nov; his 26 Nov "can we mechanically never forget? add in code?"). The slot counts had
one home, the runner's `slots.SLOTS`, which GitHub cannot read (pattern 5), so they move to
`BUDGET.json` `slots_per_lane` at the runner's values (money 10, data 3, paper 2, grid 2, rungs 8)
and the runner reads them there (Builder 1). Raising a lane's slots now loosens this guard, so it
is his, as each raise was before. Hubs are in no box at all: a lane never changes manifest.toml,
its own manifest file is its own outside any claim (that is the registry modules ride with), and
the train folds STATUS and PLAN. `test_no_file_is_named_by_more_open_boxes_than_its_lane_has_slots`
was RED on main with 16 hub entries in 15 boxes; with the hubs stripped it was green, and RED again
on the 10 SimCity incident boxes planted in MONEY's book on desk/simcity.py,
desk/simcity_incidents.py and tests/unit/test_simcity_incidents.py (15, 15 and 16 boxes against
10 slots). A file named by a glob counts once per box for every tracked file it matches.

## 28 Nov - rungs-rows-as-rules ticked; deleting the twins stays R-RUNNER-127 (coordinator 281)
B4 asked for the rows proven identical, then the 19 `desk/eponymous_*.py` files deleted. Its check
passes on main, but the files are still there: they are MONEY's, the zoo's daily rules import 11 of them,
and the ladder's EPON set, promotion and the rulebook find their rules by them (1,623 lines, 925 of tests).
Sessions handed the box ended empty (patterns 12, 22). Options: (a) widen the claim to the 19 files:
refused by the 27 Nov ruling above (a lane box names only its lane's files) and still short of their
readers; (b) carve one deletion box: the same refusal, plus a claim of hub files (G30); (c) tick B4
for the half its lane can do, and leave the deletion to the builder's request R-RUNNER-127 that
STATUS already names: chosen. Deleting code is not deleting data (git keeps it), so no hard line
waits; it waits on the readers moving to the rows, after EPON's re-run.

## 28 Nov - desk/running.py split along its rounds (his 07:4x (g) and 15:1x "do it now", O79)
MONEY ended money-small and money-time-gaps BLOCKED on PAPER's step file and its tests (15:10), and
money-round-cap, R-MONEY-76 (zoo-own-side) and the resend all live in the step's rounds. Options: (a)
widen MONEY's claims into PAPER's files: refused by the lane wall (27 Nov, a box names only its lane's
files); (b) move the boxes to PAPER's book: PAPER has 2 slots and MONEY 10, and the rounds are the
money path; (c) split the file along its seams, pure restructuring, logic unchanged: chosen. The Desk
and its notes record go to `desk/running_notes.py` (PAPER); each venue's daily round and the round owed
again to `desk/rounds.py` (MONEY); the intraday and zoo rounds to `desk/bar_rounds.py` (MONEY); the
step, the check, the drill and his messages stay in `desk/running.py` (PAPER, 571 to 257 lines). Their
tests moved by file (`test_rounds_again.py`, `test_rounds_restop.py`, `test_bar_rounds.py`), bodies
unchanged but for the module each name now lives in. The halves of money-small and money-time-gaps
still in PAPER's files become PAPER boxes (paper-running-move, paper-collect-callers), the MONEY boxes
`after:` them (the wall's own rule); money-round-cap returns to MONEY's book on `desk/rounds.py`.

## 28 Nov - one owner of the desk's schedule: its own supervisor (coordinator 320, O112(c))
Two things run the desk's jobs today: the runner's `daily.py` JOBS, written as "the supervisor's
stand-in (#159)", steps the desk every five minutes; and `desk/supervisor.py`, which would run the same
jobs with receipts, health and the operator ledger once Windows starts it at boot. Two schedulers of one
desk is pattern 8. Options: (a) the runner owns the schedule and the supervisor's install is retired:
the desk's daily running then lives outside the wall in a build tool (pattern 2), and paper-supervised's
seven days cannot be counted, since its check reads the supervisor's own receipts and ledger; (b) the
supervisor owns it and the runner's stand-in is retired: chosen. Evidence from tonight: the runner hung
for 12 minutes (18:04 to 18:16, a git fetch under its GIT lock during a GitHub outage, O115) and the
desk's step stopped with it; a build tool's fault should never stop the desk. Order of change, so that
the desk always has exactly one scheduler: he runs `python -m desk.supervisor install ROOT` once from
an administrator console (his hand, not his answer: no session elevates or enters his password, his
hard line on credentials); the install receipt (`test_the_install_receipt_proves_both_tasks_started_at_boot`)
ticks paper-supervisor-windows; only then the runner's JOBS step is retired, as a runner order. Until
then the runner's stand-in stays the one scheduler and the supervisor is not started by hand.
## 28 Nov - the runner lane's book (design item 8, O113; Fable design builder A10, O89 L7)
His aim, 28 Nov: the build runs on its own. Seats cannot start builders without his typed turn, so the
runner's own remaining work becomes boxes the runner hands out itself. Options: (a) keep runner work in
open-orders.md and seat-started builders: not autonomous, and two homes for work (pattern 8); (b) runner
boxes in a separate file the runner reads: an eleventh document (the set is fixed); (c) a sixth book in
PLAN, `### The runner lane's book`: chosen. A RUNNER box names only `runner:` and `drives:` files and a
`drives:` drive as its check, which the runner runs on master (this repository cannot); every other
lane's box names none of them, and its check stays a test. `manifest.toml` gains `runner = []` with an
empty `manifest/runner.toml`, and `BUDGET.json` one RUNNER slot, so the hub-crowding rule holds it to
one open box per file. The guard is tightened, not loosened: no box that failed before passes now (a
drive check outside the RUNNER book fails the new test as it failed the old pattern). Driven:
`test_a_runner_box_changes_only_the_runner_and_a_box_elsewhere_never_does` RED on a RUNNER box naming
`desk/day.py`, on a RUNNER box with no check (with `test_every_open_box_names_its_check`), and on a
RUNGS box planted with a `drives:` check; green on the book as written.

## 28 Nov - a ticked box's check is a test this tree defines (coordinator 324, chat 326's finding)
Five ticked boxes named a `check:` test that no file on main defines: data-tiers, data-collector,
money-deep-stack, paper-collect-callers (#2498) and paper-running-move (#2502). money-time-gaps and
money-small wait on the last two, so they would start on 29 Nov on work nobody proved (failure
pattern 3). Options: leave them and trust the PRs (no: a tick is its check, his 27 Nov "the box is the
card"); have each lane write the test (yes, by unticking: the runner hands an open box out again with
its named check); a guard for every ticked box (yes: the root, since nothing read a ticked box's
check). Tightened, not loosened: `test_every_ticked_box_names_a_test_that_exists` RED on main 3a59883d
listing exactly those five, green with them unticked; `_open_work` reads ticked boxes by its new mark
argument, so the books are parsed once.

## 28 Nov - a line with a hole no source holds is left out, named, never waited for (R-RUNNER-575, RUNGS lane)
The ladder's pre-flight refused EPON on 19,093 holes while the greenkeeper's own file
(`greenkeeper-holes.json` in the data folder) names 22,252 holes on 424 lines (164 with any) that it
asked every source for and none holds: no fill will ever open the set (pattern 20). His 28 Nov: "if
there are gaps then the greenkeeper process needs to backfill them all"; the north star wants
strategies through the ladder. Options: (a) keep refusing on every hole: the set never runs; (c) passing a named hole was refused by the blind review; (b) the cells of a line whose window holds a
named hole are left out of the set, each line named in the table's notes with how many sessions and
the first, counted in the set's closing survivorship line, and the rest judged: chosen, honest (nothing judged across a hole, nothing invented) and
the set runs. One home for the named mark: `lab/market.py` (`HOLES_FILE`, `named`), its one reader,
validated on entry (a bad shape or date names the file); no file names none, so every hole refuses as
before. A hole no one named, and any hole in a market line, still refuses the set (a line with a
named hole is left out whole, its unnamed holes with it). Lines are left out by their data, never
their results, so no luck is chosen, and each note says which lines and why. The greenkeeper
keeps filling: a named day later filled is held, and the next run judges the line again.
Check: `tests/unit/test_lab_ladder_sets.py::test_a_named_hole_never_refuses_the_set_and_an_unnamed_one_does`.
## 28 Nov - a London line is asked under the broker's own spelling (greenkeeper builder 4, O75)
After #2492 the greenkeeper's holes fell from 26,470 to 2,520 and stopped; twelve research lines
stayed "no unit": the broker said it had no security definition for RR, BA, NG, AV, UU, TW, QQ, JD,
BT-A, IHG, JMGI or IAD. Asked of paper 4002 (client 241, questions only, 21:2x), it listed nine of
them under its own spelling, RR. BA. NG. AV. UU. TW. QQ. JD. and BT.A, each on LSE in pence; IHG,
JMGI and IAD it lists under neither spelling. Options: (a) a broker name per line in the research
list, nine hand entries beside the archive's name (two names to drift, and the next two-letter member
fails again); (b) one rule at the broker door, `desk/listing.name`: a class after a dot, a name of
one or two letters closed by a dot, as the broker spells every London share; chosen. The listing
and the history ask both read it, so a line is asked and recognised by one spelling; a contract of
any other name, kind, currency or exchange is still another thing. Trading lines are unchanged
(none is under three letters or has a class). IHG, JMGI and IAD stay named "no unit" until their
reference data (the broker's name, or an ISIN) is recorded: DATA's.
## 29 Nov - files with Windows line endings never rise (coordinator 335, #2542's blind review)
#2542 read +908/-857 for a change of +56/-5: a commit turned desk/simcity.py,
desk/simcity_incidents.py and their test to CRLF, burying the real lines and their history. Its
format, lint and check jobs all passed. It is the fourth such rewrite (one session's override
rewrote 400 files on 3 PRs). Options: renormalise main and add `eol=lf` to .gitattributes (no, not
tonight: 19 files on main hold a CR, PLAN and STATUS among them, so every open PR would conflict, and
the attribute shows phantom changes in every worktree); a ratchet (yes, this desk's pattern: a
change may turn a file back to LF and may not add one). Tightened, not loosened:
`test_files_with_windows_line_endings_never_rise` is green on main (19). It was driven RED with
desk/simcity.py staged as CRLF ("rise from 19 on main to 20; new: ['desk/simcity.py']") and green
again once it was restored.
## 29 Nov - three American lines retired, the broker naming none (greenkeeper builder 6, O75)
His 11:3x: is every line the sets read held? EPON's list held no daily bar for BLFS or CWEN-A, and
TCBI's four bars (23-27 Nov) sit after the window, so EPON left all three out and said nothing
(pattern 10). Asked of paper 4002 (client 241, questions only, 12:0x), the broker answers "No
security definition" for BLFS, TCBI and CWEN-A; CWEN-A as "CWEN A" or "CWEN.A" too, while CWEN
(Clearway's class C, already a line) is listed. Options: (a) leave them in and name the drop in
EPON's note (the set still reads lines no one can fill, every run); (b) retire them in
`lab/universe.py`'s RETIRED with the reason, as IAD and JMGI were (#2605); chosen. Nothing held is
deleted. A line returns when its broker name is recorded. Check:
`test_a_line_the_broker_cannot_name_is_corrected_or_retired_with_its_reason` (RETIRED meets no line
of the list). Not done here, and why: the pound's 25 "holes" are American bank holidays (FRED
publishes no noon rate on them) and the rates' own rule carries the last rate over them, so no set
lacks a rate (0 unrated days in EPON's window); and five-minute bars are held for the desk's 22 lines
only, which is the INTRADAY set as written (every line the store holds them for). Widening it to the
research list is a research choice, and it would cost about 52,000 asks at IBKR's half year.

## 29 Nov - the basket's verdict on the fixture is pinned beside the cells' (O95 I6, RUNGS lane)
Pattern 14's last debt was "a golden verdict per rung on the fixture" (B5). Read on main: the
cells' golden (`test_lab_rung_golden.py`, #919, re-pinned #993) already pins all eighteen rung
names a cell row carries, answer and reason, on the edge line; every rung of the map also has a
known-answer row (`test_every_rung_of_the_map_has_a_known_answer_row_that_passes`). Rung 12, the
basket (`ladder_sets.baskets`, easing 2), had its known answers (the kit's paid and noise baskets,
pass and fail; `test_lab_basket.py` on hand-made lines) but no golden of its figures and reasons on
the fixture book: a drift that kept each answer would pass every test.

**The new golden (B5, the desk approves, his 22 Nov).** `BASKET`: the fixture book's one rule
(breakout_20_10) with its edge and noise lines pooled is a PASS on 157 trades, 4.46 standard errors
above nothing, a yearly Sharpe of 1.09, its retail rung 345.7% against the market's 22.1%. These are
today's numbers from the unchanged code; no answer moves. Options weighed: (a) pin the basket's
row beside the cells' (taken: the smallest test that fails on a drift in rung 12); (b) pin the whole
published table (rejected: it also carries the date-free survivorship and author lines, which other
tests own); (c) leave the known answers alone (rejected: they pin PASS or FAIL, never the figures behind it).

**Driven (A7).** The test with one planted wrong figure (yearly Sharpe 1.10) failed with the diff
naming the basket's rungs; with the true figure, green.
## 29 Nov - his ten London lines are studied in the master, never traded (greenkeeper builder 7, O159)
His 12:4x: "update all and ensure greenkeeper works on them to green them all", for 22 lines, ten of
them (AI3 3SMH SOX4 MUSK 3NVD 3AMD ICDU IUSU ICSU IESU) on no list. Paper 4002 (client 241) lists
each on LSE in pounds and gives its ISIN; the issuers' pages (leverageshares.com, BlackRock's) give
each leverage and underlying. Options: (a) into LINES (no: the desk would size, rank and trade them,
against the frozen lines of 13 Nov); (b) as research-list entries (no: those carry no ISIN or
underlying, and the facts would have a second home); (c) `desk/lines.STUDIED`, the master's own
lines, never traded, as WATCHED is; chosen. `lab/universe.WATCHLIST` holds his 22 in his order,
each the master's or the list's own line, outside UNIVERSE so no study widens. Noted: BlackRock's
UK page says one line of the Consumer Discretionary fund delists on 15 Dec 2026, not which (ICDU?).

## 29 Nov - the unit tests in eight measured shares (TEST SPEED builder 1, his 13:2x "making the tests take seconds")
**Why:** GitHub's whole check waited on its heaviest unit share: on run 46270255699 the five shares held
124, 243, 241, 183 and 346 s of tests (each job adds ~15 s), because the 27 Nov table had gone stale (the
pool's 459 s was 124 s, the noise kit's 340 s was 110 s). **Change:** `check.SECONDS` and the test's
`MEASURED` re-measured from that run (draft #2668, `--durations=0`, every file at 10 s or more), and eight
shares instead of five; runners cost no tokens. The balance test (no share over 1.25x the mean) is kept as
it was and now judges eight shares; it was seen red on the old table (share 6 at 201 s, mean 134 s).
**Seconds (predicted from the run):** heaviest share 346 s -> 159 s (`test_lab_ladder.py` alone; seven at
134 s). **Measured** on this PR's run 46273234024: whole check 486 s -> 263 s wall (heaviest share
259 s; runners vary ~1.5x on one file). The noise kit's seeds stay as they are (his order's item 3: fewer only
if a test proves its power unchanged): at 110 s it sits under `test_lab_ladder.py`'s 159 s, so fewer seeds
would save GitHub no time and would put its two-in-a-hundred false-pass bound at risk for nothing.

## 29 Nov - the plateau rung's variants are no trial (RUNGS builder 6, O95 I8)
The box asked for the plateau's variants to be entered as trials before they run. Read first: all 20
EPON rules have ranges, so each cell's plateau rung runs its row's other settings (about eight) on the
cell's own line and window, and the register counts the cell alone (`ladder.names`). Options: (a)
enter every variant cell, as `plateau.py`'s docstring put on the caller: EPON's register would grow
about nine times (90,444 lines, 15 MB, to some 800,000) and every cell's luck bar would rise for
looks that chose nothing; (b) count them none, as a fold is counted none; chosen. B6's count is of
the trials a winner was picked from, and the rung picks nothing: the cell's setting is its author's,
written before any result, and its neighbours can only fail it, never lift it, so they cannot make
a lucky pass more likely. A caller that does pick a setting by its plateau (`plateau.choose`) still
enters every setting of its grid; the docstring now says which. Check:
`test_the_plateau_rung_picks_nothing_so_its_variants_cost_no_trial_and_a_lone_peak_fails`, driven
RED twice: a cell costing a variant trial in `ladder.names`, and the rung passing at one step deep
(a lone peak PASSed); green on the true code.

## 29 Nov - the ratchets read main's tree once (TEST SPEED builder 1, his 13:2x "making the tests take seconds")
**Why:** the guards took 510 s on the PC (13:4x), 490 s of it six ratchets in `tests/guards/test_ratchets.py`,
each running `git show` once per Python file at main's commit (436 files, six times; a process start is
cheap on GitHub's Linux, 27 s there, and slow on Windows). **Change:** one `_sources` reads a commit's files
through a single `git cat-file --batch`, cached for all six; nothing they count or judge changed.
**Proof:** a script outside the tree compared the old and new readers on main and on the working tree
(desk+lab 214 files, with tests 436): identical text and identical counts for every measure; one read
33.5 s -> 0.8 s. Driven (A7): a planted undocumented, unused, duplicated function with a whole-file read,
a replace and a second `SOURCE` in `desk/audit.py` failed all six ratchets with their own messages; removed,
all pass. **Seconds:** `pytest tests/guards` 510 s -> 16 s on the PC.

## 29 Nov - high CPU and memory never stop the work; the work adapts (his ruling)

His words, Sun 29 Nov 14:0x, relayed by the operator seat: "cpu and mem will always be high. we need to keep going and
live with this environment. do not stop progression based on high cpu or mem. ok?" He also confirmed his antivirus
already leaves the whole project folder alone, so that request is dropped.

Options: (a) keep the memory and CPU holds and wait for a quiet PC; (b) remove every hold and let the work adapt to the
PC it has. Decided (b), his ruling. No long job (the EPON ladder included) and no build session waits on a CPU or memory
figure. Instead the ladder sizes its worker count to the memory free when it starts and between batches, down to one;
long jobs run at below-normal priority, so the desk's trading rounds keep the processor; the desk's own rounds are never
held. The runner's three holds that his words retire, and their replacement, are carded to the runner (open order O166),
with a drive that fails first on a planted nearly-full PC.

## 29 Nov - two tests that leaned on the order they ran in (TEST SPEED builder 1, found running the suite in parallel)
Running the unit tests across cores (draft #2679) found two tests whose answer depended on what ran before them in
the same process; neither assertion is changed. (1) `test_lab_tape.py`'s settings test counted two simulations when
run alone: `published.proven` simulates each rule once per process and caches it, so its simulation fell to whichever
test ran first. The file's `sims` fixture now proves the rules before it counts. Seen red alone, green alone and in
the file. (2) `test_keeper.py`'s rules-version test reloaded `desk.keeper`, which swaps `keeper.Stale` for every later
test while `lab/ladder_parts.FAILED` holds the first: the pool's stale-market test then crashed (red when the old test
ran first, green with the fix). The version is now read from a private copy of the module, so nothing it touches is
shared. The version test was driven red with an empty planted change.

## 29 Nov - a ladder cell's key names numpy and keeps its trials (O95 I10, RUNGS builder 7)
I10 asked two things of a cell's key in `lab/ladder.py`: hold no register count, so a growing
register re-judges nothing, and hold the numpy version. Read on main: the count is the luck rung's
(`verdict.judge` corrects every answer for the trials of its question, B6), and it grows only when
new cells enter the set's register (`trials.enter`). A key without it would keep, under the old
count, answers whose luck correction is now wrong. The ladder's own test already pins the intended
behaviour (`test_a_run_skips_what_is_kept_and_judges_again_only_what_has_changed`: "the set grown
by a dollar line ... three trials now, so all are judged again"). Options: (a) drop the count
(rejected: stale luck answers, B6); (b) key the dear rungs without it and redo only the luck rung
when it grows (rejected for now: a restructure of the one judging module, pattern 14, for a cost met
only when a set grows, never on EPON's first run); (c) keep the count, add numpy (taken). The
bootstrap rung (`rung_ci`) draws with numpy, so another numpy is other draws: the key now
carries `numpy <version>`. The box moves to RUNGS's book as rungs-cell-key (its file is RUNGS's).
Driven: the new test failed with both cells kept under a planted numpy 0.0.0; green with the fix.
`rung_ci.bootstrap_key` (numpy in it, called by its test alone) stays: deleting it is its own change.
## 29 Nov - the tests run on every core; two new pinned tools (TEST SPEED builder 1; his words 15:5x: "yes approve both")
Asked "Approve the two new test tools, pytest-xdist and tzdata?", he answered "yes approve both" (Sun 29 Nov 15:5x,
through the operator seat). **pytest-xdist 3.6.1** (with **execnet 2.1.1**, its one dependency) runs the unit and
scenes steps across every core (`-n auto`): it replaces a parallel runner we would otherwise write and keep inside
check.py, the only other way to use the cores GitHub's runners and the PC already have. **tzdata 2024.2** is the
time-zone database that Windows lacks: `zoneinfo` found no "UTC" or "Europe/London" on the PC, so
`test_lab_headstart.py` was red there (never on GitHub's Linux) and a drive run under the desk's .venv failed the
same way; it replaces nothing but the PC's missing system files. **Measured:** draft #2679 green three times in
a row on one commit, whole check 192, 230 and 164 s wall (263 s on eight shares alone, 486 s this morning). No
test is skipped, retried or made serial; the two tests that leaned on run order are fixed at their root (above).
`test_the_check_runs_the_pinned_tools` holds the PC's .venv to these pins.
Check: tests/guards/test_pinned_tools.py::test_the_check_runs_the_pinned_tools

## 29 Nov - TRAWL: his backtest suite carded onto the machinery we have (backtest architect 1, his 18:3x ask)
He asked for "a full suite backtesting environment" and "a backtesting lane that can run 24x7 alongside the
ladder". The operator seat named the stream TRAWL. Its cards wait for 2026-12-03, after Thursday's weekly reset.
The gap map is `kestrel2_notes/backtest-gap-map.md`: of 27 items, 6 exist, 11 are partial and 10 are missing.
Decided by rule, with no question to him:
(1) **One engine, no second backtester** (B2, pattern 8). The old desk's `mark_the_trend/backtest.py --mode
123456` (an untested 8,791-line engine; its last full run crashed on 26 Apr with 0 winners) is a quarry. Only
its presets idea is ported (6, 10 and 20 values per dimension, then every value) and its 100,000 combo
budget. His rules become rows of the spec book, run by the fast engine already held to the desk's.
(2) **Every setting is a trial, entered before the run** (B6). With millions of trials the luck bar rises,
so a winner is a plateau's centre, judged on its worst fold and its deflated Sharpe. A daily Sharpe over 2 is
flagged, never a winner.
(3) **Rows over 1,000 variants are held to the desk's engine on their corners, published setting and quick
sample.** The alternative, every one of 19,306 EMA_CROSS pairs, would break the test's 20 s. Rows on main
keep every variant held.
(4) **No GPU card.** LAD-15 stays dropped. The trawl's measured ETA (grid-trawl-eta) is the benchmark A4 asks
for, and a GPU card is written only if exhaustive needs more than a weekend on the CPU.
(5) **The memory ceiling rises to 95%** (his ask). Load shrinks the workers and never stops them (his 29 Nov
ruling). `lab/tune.py` is no guard, so this loosens nothing of his.
(6) **AVWAP's earnings anchor is not carded.** There is no free source of earnings dates, and paid data waits
for profit.
(7) **New modules are registered by the box that writes them.** `test_every_module_is_registered_in_the__manifest`
refuses a registered module that is absent, and a lane may add its own module lines.

## 29 Nov - a ladder cell starts no earlier than its market's first bar (RUNGS lane, rungs-market-start)

A cell already started no earlier than its own line's first bar (`lab/ladder_parts._resolve`). Its market
(`MARKETS`: SPY in New York, ISF in London) could begin later: ISF is held from 2 Jan 2009, and 253 of EPON's
346 London lines are older, so their early years were judged with no market beside them and 29 of 1,040
sampled cells FAULTed at the market rung (EPON canary premortem). Options: (a) start the cell at the later of
its own first bar and its market's; (b) let the market rung skip the days its market lacks; (c) hold every
London cell until ISF's history to its listing (28 Apr 2000) is held. Chosen (a): one rule, in the one place
a cell's start is resolved, so no day is judged without its market and no rung grows an exception (b would be
a second rule in a rung; c parks the lane on DATA). The market is the judged line's: a proxy is set beside its
own (SPY for VUAG beside SPY, as the market rung reads it; blind review). ISF's older history stays DATA's (IBKR first); once
held, the same rule starts the London cells earlier with no code change. Taken by his standing ruling: "please
always go with recommended to avoid waiting for me to attend" (13 Nov). Seen red first:
`tests/unit/test_lab_ladder.py::test_a_line_older_than_its_market_is_judged_from_the_markets_first_bar` (the
cell began 2010-01-01, before its market's first bar); the proxy test, London's market absent (a Stale error row).
Open: the pool reads a market that is no cell of its rule through `ladder_preflight._priced` over the rule's
widest window, so an unrated market day before a line's own start drops that line from the folds.

The same run's runner-ops ruling (rungs-eponymous held on R-RUNGS-40; claim gap: rungs-grid-chain needs
`lab/chain.py` and `tests/unit/test_lab_chain.py`) is outside this claim: left to runner ops to add those files
to rungs-grid-chain's claim, by his standing ruling above.

## 30 Nov - his ten London lines join the zoo (coordinator 423; cards data-ibkr-capacity, money-zoo-his-ten)

His words, Mon 30 Nov 09:5x, through the operator chat seat, after he was shown that the zoo's 19 lines are all
polled and hot while the ten studied ones are neither: "Please add the other ten into the zoo please". This
supersedes his 29 Nov 12:4x "studied ... never traded" for AI3, 3SMH, SOX4, MUSK, 3NVD, 3AMD, ICDU, IUSU, ICSU and
IESU. Paper only, one share each, a machinery test (B6). The master records each line's ISA status from a
cited source; a line whose status cannot be shown stays out and is named. Their bars come from the same polled
rounds, whose floors are derived from the polled list rather than kept by hand. Nothing of his hard lines moves.

## 30 Nov - EPON waits on every approved easing, and over the cap at most 2 points (coordinator 427, O193)

His words, 10:2x: "To be clear, all rungs work must be completely done including the relaxed logic that the fable
review highlighted. Once all rungs work is done then start epon"; and 10:3x: "If more than one or two percentage
points then wait for Thu as the token use is at 90 now. Can we get rungs done with minimal token use?" The review is
the 16 Nov ladder easing (ten ways, his yes to 1, 2, 3, 4, 5, 6 and 8; R-RUNNER-225 above). Audited on main 30 Nov:
4 done on the basket row; 1, 2, 3, 5, 6 and 8 partly. Each unmet part is now a box (rungs-family-register,
rungs-basket-judged, rungs-incubation-promoted, rungs-scorecard-registered, money-incubation-wired,
money-costs-calibrated), with 5's existing rungs-trawl-bars-span and stooq-into-desk, all in rungs-epon-first's
after: so the gate holds EPON until every one ticks. Options: (a) build them now over the cap, (b) only
rungs-open-marked and rungs-canary-faults now, the rest from Thu 03 Dec 08:00. Decided (b) by his 10:3x rule: easing
5 waits on 3 Dec by date, so EPON cannot start before Thursday whatever is spent now, and the six boxes are more than
two points. The 2-point budget is mechanical: one-start's ceiling 92 (runner 32d3028, drive_oneoff). No threshold is
loosened: each box makes the code meet what was registered, or records the narrowing as a counted trial.

## 30 Nov - a trade still open at a window's end is judged, marked at its last close (RUNGS lane, rungs-open-marked)

His 29 Nov (c): a trade still held at a rung's window's end, or sold by its rule on the last bar with no next
open to fill the sale, was dropped, so a winner riding at the end was never counted. Options: (a) drop it, as
before; (c) sell it at the window's last close with a sale's every cost (commission, spread, slipping, the
day's currency rate) unless its resting stop sold it first; (d) price it at the next open outside the window
(look-ahead). Chosen (c), his ruling, in `lab/rung._price`, the one place a trade is priced; `Verdict.marked`
counts them. Only a trade decided on the window's last close, its buy unfilled, stays unjudged. Golden re-pinned
(B5, the desk approves, his 22 Nov): each fixture verdict gains exactly its one open trade (the basket of VUSA
and ISF: 157 to 158 trades, 4.46 to 4.48 standard errors, luck 7.7e-06 to 7.1e-06, return 345.7% to 348.4%,
its market held to the end 22.1% to 32.8%; VUSA's 2022 fold 6 to 7 trades, -0.57 to 0.01, before it 8.59 to
8.69; ISF 96 to 97 trades, -0.10 to -0.03, its interval -0.0097..0.0088 to -0.0093..0.0091, its CPCV 91 to 92
trades, overfitting 0.78 to 0.67; the noise set's 2025 fold 82 to 86 trades; the author fold 2 to 3). Seen red first:
`tests/unit/test_lab_rung.py::test_a_trade_open_at_the_windows_end_is_priced_at_the_last_close_with_its_exit_costs`.
Blind review APPROVE 34ddf9f4. Open: the verdict's reason does not yet print the marked count (`lab/verdict.py`).

## 30 Nov - conformance's settle sells its own leftover, never strips its stop (PAPER lane, paper-conformance-stop-kept)
Seen: `settle` (R-RUNNER-569) cancelled the resting stop of conformance's own held shares, so the shares stood bare and the held leftover barred every run. Options: (a) keep the stop while the shares are held (safe, but the leftover still bars every run for ever); (b) settle sells the leftover its own book holds, the desk's sale cancelling the line's stop only as it sells and putting it back if it fails. Taken (b), by his standing "always go with recommended": the run's own book is its own to close, no line is named. A sale the gate refuses is said in the settled lines, the line stays held and stopped, and the run's own check still bars it, naming the holding. Seen red first: `test_settle_never_leaves_its_own_held_line_without_a_stop`.

## 1 Dec - conformance's settling sale cannot be cleared from inside conformance (PAPER lane, paper-settle-before-check)
Seen (read, not yet reproduced): `settle` sells through `placing.Paper._cleared`, which calls `clearance.require`; conformance runs no check before `settle`, so the sale is refused "not checked today". A check run first does not help: `clearance.differences` names every line held without the desk's own stop (`paper.named`, 33 SMGB held, no stop), so the newest check is never clean while the line is held, and the sale that would clean it needs a clean check (pattern 20). Options: (a) check before settle in `trade`: only changes the refusal's words, and adds a second `clearance.check` that `test_conformance.py`'s `apart == [frozenset()]` counts; (b) settle sells outside `placing`: loosens B1's one gate, refused; (c) the check treats the conformance's own held-and-sold-next line as settling (a rule in `desk/clearance.py`, with the conformance door only, desk orders untouched), then check, settle, check. Chosen (c), not built: it needs `desk/clearance.py` and `tests/unit/test_clearance*.py`, outside this card's claim. Request: re-card with that claim.

## 1 Dec - the check lets the conformance door's own held line be settling (PAPER lane, paper-settle-before-check, step 1)
Built option (c) of the entry above, in `desk/clearance.py` alone: for the conformance door a held line of its own book with no stop at all is not named as unstopped (`differences(settling=)`); a wrong-sized stop, any holding difference and any other order are still named, and the desk's door is unchanged (driven: `test_a_line_the_conformance_door_will_sell_next_is_no_unstopped_difference_for_it_alone`). Open: the step that uses it, a check before `settle` in `conformance.trade`, makes `tests/unit/test_conformance.py::test_a_holding_of_the_runs_own_is_read_as_its_own_and_one_both_hold_is_named` count two checks (`apart == [frozenset(), frozenset()]`), a file outside this card's claim. Request: re-card with that test in the claim.

## 1 Dec - conformance checks, settles, then checks (PAPER lane, paper-settle-before-check, step 2)
`conformance.trade` runs `clearance.check` before `settle`, so the settling sale of its own held line (which the check, since #2773, counts as settling for the conformance door alone) finds a clean newest check today and is no longer refused "not checked today"; the check after settle is kept and finds the account quiet. Options: the three of 1 Dec above; chosen (c) complete. The desk's own gate is unchanged and no line is special-cased. `tests/unit/test_conformance.py::test_a_holding_of_the_runs_own_is_read_as_its_own_and_one_both_hold_is_named` now counts the two checks. Open: a real London run to see 33 SMGB sold.

## 1 Dec - every gap in EPON's inputs answered by its kind (RUNGS lane, rungs-epon-gaps)
Seen: the 30 Nov rehearsal refused at its pre-flight, '16784 gaps ... first AMCR has no bar on 2019-06-07'. Sampled on today's store: the 16,784 are all holes the greenkeeper asked every source for and none holds, on 137 lines, so the set now leaves those lines' cells out, each named (R-RUNNER-575). One gap was left: AMCR (Amcor's NYSE listing, 11 June 2019, after its index entry of 7 June; thin pre-listing bars back to 2012): its 7 and 10 June were named, yet the set still refused, because the named-hole reader counted from the line's first bar in the window and the pre-flight from the window's start: two homes for one window (pattern 14's debt). Options: (a) both from the window's start, one function (`market.holes`), so a named hole before a listing leaves the line out, named; (b) both from the first bar in the window, which would judge around an unnamed leading hole the writer could fill (refused, A2); (c) start each cell at its line's listing, which needs a listing date in reference data outside this lab. Chosen (a). The store's set now passes its pre-flight, 2,740 cells of 137 lines left out, each named, AMCR among them ('2 sessions no source holds, the first 2019-06-07'). Seen red first: `tests/unit/test_lab_folds.py::test_each_kind_of_gap_in_a_sets_inputs_is_answered_by_its_rule`. Open: (c), so a line listed days after its window starts is judged from its listing instead of left out.

## 1 Dec - conformance cannot trade beside the zoo from desk/conformance.py alone (PAPER lane, paper-conformance-beside-zoo)

The run drops every plain line the desk holds (`_plain`), so a zoo holding all seven US lines leaves it none (19:42, 19:57 Tue 1 Dec). Options: (a) trade beside the desk holding, its shares taken from the run door's view (a `Beside` apart) - built and driven, then REJECTED by a blind review (Fable, 631a5785) with two blocking faults outside this claim (`reports.ours` reads any order on a held symbol as another desk's, so the run's own fill is never booked and a share is orphaned at the broker; `tape.share` names an overlap and returns BARRED before settle) and the zoo's stops under client 224 are unseen by `busy`. (b) a line the zoo never takes, carded to its owner (the zoo's lane): a run needs one line of each market kept free of the zoo. (c) fix reports.ours and tape.share to take the desk's share as shares, not as a symbol, and see zoo stops by client 224. Chosen: (a) is not landed (nothing changed in desk/); the box ends BLOCKED. Recommended route: (c), carded; (b) is the fallback.

## 2 Dec - the loss limits loosened to 4% a day and 10% a week, paper only (his ruling, a loosening)
His words in chat, Wed 2 Dec 18:3x: "remember we are paper trading and using the zoo strategies just to soak test the desk. loosen the limit to allow trading tomorrow." and "should we increase the limit to 400 to allow trading to take place?" Seen: the desk's own TSLA buys refused 'no buy past the day-loss limit', the zoo's one-share soak trades counted in that loss (money-zoo-costs-apart, still open after its blind review's BLOCK). Options: (a) the day limit to 4% (£400) alone; (b) 4% a day and the week raised too; (c) exempt the zoo by hand (rejected: a second path past the one gate, B1). Chosen: (b). `Settings.day_loss` 0.02 to 0.04 and `week_loss` 0.05 to 0.10, because the week limit must stay at or above the day's (`Settings.__post_init__`) and the week already stood near £500 (Tue -£328, Wed about -£100). Every order still passes the one gate; the zoo's own loss stays apart as money-zoo-costs-apart will make it. Tests now read the limits from `Settings` where they named the old pounds, and plant losses past the new ones; no test removed or weakened. Owed after the Thursday reset (his words): a full review of the zoo strategies and their stops, why they lose so much with stops in place. The golden run (`test_golden_run_replays_the_fourteen_months_to_the_penny`) moved with it, re-pinned here as canon B5 asks. Why: two buys the 2% day limit refused in the fourteen months now pass under 4% and ride a later rise. The figure is the fixture's, never evidence of an edge.
Check: tests/scenes/test_scenes.py::test_golden_run_replays_the_fourteen_months_to_the_penny

## 3 Dec - the fees measured at the paper account: the model's London fee is the plan's (MONEY lane, money-fees-measured)

His 3 Dec: "question the fee/charges logic, as it seems to be very high". Measured once from outside the repository
(read-only questions at 4002 as client 222: the day's executions and IBKR's commission report for each).
48 fills on 3 Dec, 10:03 to 13:08. **47 London fills in pounds were each charged exactly 3.00 GBP**, from 1 share
(IITU 34.91 pounds) to 437 (IB1T), values 4 to 1,990 pounds: `orders_parts.FEES["LSE"]` (0.05% of value, at least 3
pounds) prices every one exactly, so the account is on IBKR UK's FIXED plan and the model is right. The fee is high
because the plan's minimum is: a one-share zoo trade pays 6 pounds a round trip. No quiet change: FEES stays.
**Not measured:** a US fill (none today), and the 0.05% above 6,000 pounds (no fill that large).
**Found, not fixed:** the one London line quoted in dollars (IDTL, 1 share at 3.0235) was charged 4.00 USD, the
3-pound minimum in dollars (about 0.75 pounds a dollar); `orders.charges` takes the minimum as 3 of the line's currency,
so it prices that leg at about 2.25 pounds, a quarter short. The fix is in desk/orders.py, outside this claim.
Options for the lowness of cost: (a) keep the fixed plan (recommended: it is what the account is on; the zoo is a
machinery test, B6); (b) ask IBKR for the tiered plan, which is spending and his alone, so default no.
Test: `test_the_fee_schedule_is_the_plan_the_paper_account_charges`.

## 3 Dec - easing 1's family counted from the registers, wiring owed (RUNGS lane, rungs-family-register)
R-RUNNER-225 easing 1 (his 16 Nov 19:20 yes): a cell's luck and deflation count every variant of its rule's
family ever run. Built: `trials.family(registers, rule)`, every trial of the rule in every register handed, under
any question (the rule at any code hash, each grid variant `rule[...]`, abandoned sets included; `rule_x` is no
kin of `rule`), and `deflated.judge_family(verdicts, family)`: the luck rung counts the whole family (printed on the
verdict as "times N trials"), and the deflated bar counts each family trial outside the set as a look of its own.
Options where only one look has returns: (a) refuse, as `Clustered.spread` does (every one-line rule a FAULT);
(b) the no-edge spread of its own trades, the rule separate looks already use (chosen: one rule, no new number).
Golden unchanged: `judge_lines` is `judge_family` over the set's own lines (option (c)) until `verdict.Pool` hands
the family (its box: `lab/verdict.py`, `lab/ladder.py`), and then the golden is re-pinned with that reason (B5).
Seen red first: `test_a_cells_luck_counts_every_variant_its_family_ever_ran_abandoned_sets_included`.
## 3 Dec - easing 1 wired: the family reaches the verdict (operator's session; lab/ladder.py is a hub, G34)
R-RUNNER-225 easing 1, the half #2832 left owed. `ladder_parts.Shared` now carries the folder of registers, named
by each run (`home/ladder` in `ladder.run`, and in `ladder_pool`'s task for each worker; never guessed, pattern
27); `_pool` reads the rule's family from every `*.trials.jsonl` there (`trials.family`) and hands it to
`verdict.Pool`, whose `among` charges it (`deflated.judge_family`). The verdict's luck reason prints it ("times N
trials of the <rule> family"), and the cell's key carries the family's count, so a kept row is judged again when
its family grows. `judge_lines` (option (c), rejected) is deleted. Decided, with the options:
- One trial, two names. A line is entered as asked (from the set's start) and judged from its first bar or on its
  proxy. (a) add the judged name to the family: one trial counted twice; (b) the pool holds each line's entered
  name and swaps it for the judged one (chosen: the count is the register's own); a line never entered is refused.
- A line the sizing refuses, or that cannot be read, was entered, so it is a look of the family (before: left out).
- A proxy's second line (VUAG judged on SPY) stays a trial of its own: towards more looks, never fewer. The swap
  is made only when the judged name is new to the family; one already a trial (the proxy's own line, a set that
  asked the line from its first bar) leaves the asked name in. Blind review BLOCKED the first cut, which
  swapped always: VUAG before SPY printed 1 trial of 2, SPY before VUAG 2. Pinned in both orders by
  `test_a_proxied_line_and_its_proxy_are_two_trials_of_the_family_in_either_order` (red on 84dcd97a).
- A variant's family is its row's (`trials.family` reads the name before `[`).
- The baskets (`ladder_table.baskets`) judge no family, so they build no `Shared`: they keep the reproductions alone.
Golden (B5): NO FIGURE MOVED. The fixture's register holds its two lines and nothing else, so its family is those
two: `tests/unit/test_lab_rung_golden.py` still reads "its chance of 1.8e-06, times 2 trials of the breakout_20_10
family, is 3.6e-06" and a deflated Sharpe of 1.00, and the basket's "times 1 trials"; nothing was re-pinned. On the
real registers every EPON verdict will move, by design: each rule charged its own family, not the set's lines.
Seen red first: the card's check (`Pool` charged 2 trials where the registers held 5; a variant's family was not its
row's) and `tests/unit/test_lab_ladder.py::test_a_cells_verdict_counts_its_rules_whole_family_and_is_judged_again_when_it_grows`
('times 2 trials' where an abandoned set's two variants made 4); the pooled worker's task refused a folder.
## 3 Dec - G34 and G30 checked: no card claims lab/ladder.py, and no file waits behind more cards than its lane's slots (chat 498)

His Thu 3 Dec 15:1x: "build the 19 owed checks first". G34 (his 27 Nov "do now": a new rung is its own file found by
the rung registry, so no rung card claims `lab/ladder.py`) is now one more name in `tests/guards/test_lanes.py`'s
`HUBS`, the files no open box may name. Driven (A7): a planted `lab/ladder.py` in rungs-trawl-range-form's files
passed the old guard and failed the new one ('open boxes name hub files ... rungs-trawl-range-form: lab/ladder.py');
the book as on main passes. No open box names it today. G30 (no file claimed by more open cards than its lane has
slots) is met by `test_no_file_is_named_by_more_open_boxes_than_its_lane_has_slots`, seen failing live on 3 Dec at
13:3x on a real card-writing change: money-fees-measured's broker half named `desk/paper.py`, then `desk/reports.py`,
each already in PAPER's two open boxes ('paper: desk/paper.py in 3 boxes'); the card was re-scoped (#2809).

## 3 Dec - easing 6 as registered: only the three hard fails fail a rule, the rest is graded (RUNGS lane, rungs-scorecard-registered)

His ruling, 16 Nov 19:20, R-RUNNER-225 easing 6, frozen: "The hard fails are only a negative after-cost mean, a failed
reproduction, or stress over 20%. Every other rung is graded and reported, and none stops the line." Audited (O193,
30 Nov): the ladder also failed a rule's basket when its deflated Sharpe, or a graded rung (the retail rung), was
short (PLAN L19 "decision c", built #1803, #1869, #1942, never entered here). Options: (a) the code meets the
registration; (b) keep the stricter rule and enter it as a counted trial. This session first chose (b) and was
overruled by the coordinator on his recorded ruling, which settles intended behaviour (CLAUDE.md): (a).
Built, in `lab/verdict.py` alone. What stops a line is written once: `verdict.HARD_FAILS` (first, reproduce, stress)
read by `verdict.stops`, the first rung's FAIL only on a negative after-cost mean; every other rung is run, graded
and printed with its reason. What is judged is the basket (easing 2), by `verdict.basket_answer`: a PASS is still
only the full card (every gate passed, no graded FAIL, at most two WEAK); a basket short of it with no hard fail,
its after-cost mean at least one standard error above nothing and its stress within the limit (easing 3's own bar,
unchanged) is INCUBATE, never PASS, whatever its deflated Sharpe or retail rung say. Still said as they are: a
negative or sub-one-standard-error mean and stress over the limit (FAIL), too few trades (THIN), a fault in a test
(FAULT) and a yearly Sharpe over 2 (STOP, canon B6). A line's own answer is its grade, as before: it promotes nothing
(easing 2). No threshold moved. No live risk: INCUBATE is paper only, one small size, promoted only on its paper
record and his yes (easing 3). Seen red first: `tests/unit/test_lab_verdict.py::test_the_scorecard_hard_fails_only_as_registered`
('FAIL' == 'INCUBATE' on a basket at 2.5 standard errors with a failed deflated Sharpe). Driven (A7): with folds
planted among the stops the same test fails.

## 3 Dec - easing 2 as registered: the basket's row decides, asked every rung a line is asked (RUNGS lane, rungs-basket-judged)

Registered 16 Nov (R-RUNNER-225, easing 2, his yes): "the pooled basket is what is judged". Audited (O193): the
basket was published, but its row said one word unrun ("ladder"), and promotion took any line's row. Easing 2 changes
WHAT is judged, never WHICH rungs. #2854 tried this three times and was stopped (A8): its basket was asked a list of
rungs kept by hand (pattern 18), which missed the plateau rung and the seven rung modules' (`ladder_parts._declared`).
Options: (a) a list of the basket's rungs kept in `lab/basket.py`; (b) the ladder hands the basket each rung it ran
and the basket asks whatever it is given; (c) the basket is asked what a line is asked, read from where each rung is
declared, and lists unrun each it is not handed. Chosen (c): (a) is #2854's fault; under (b) a rung not handed is
passed in silence. `basket.asked()` reads `deflated.OWN`, `verdict.HARD`, `SCORED` (the retail rung among them),
`HARD_FAILS`, the plateau (named as `verdict.judge` names it) and `rung.found`; a test pins it to a judged line's
rungs, plus retail, so a rung added to the ladder is asked of the basket or the check is red. The basket reads its
own (first, luck, deflated, yearly) from its pooled trades and retail from its market; the rest (`basket.handed()`)
the ladder hands as a frozen `basket.LadderRungs`, which refuses any other name and a name twice. A hard fail is the
one rule's (`verdict.stops`, then `verdict.answered(stop=True)`, as a line's `_stopped`). `promotion.Candidate` takes
only a basket's row, every rung of `basket.asked()` said, none unrun. Consequence, said plainly (pattern 20):
`lab/ladder_table.baskets` hands no rung yet (O215, its own box), so every basket lists the ladder's rungs unrun and
none is promoted: stricter than before, never looser. No threshold moved; the golden basket's answer and rungs are
unchanged (only its unrun list grew, which no golden pins). Seen red first:
`tests/unit/test_lab_promotion.py::test_the_pooled_basket_is_what_is_judged_and_a_line_alone_promotes_nothing`
(`module 'lab.basket' has no attribute 'asked'`). Driven (A7): the plateau dropped from `asked` turns it and
`test_a_basket_is_asked_every_rung_a_line_is_asked_and_its_retail_rung` red; the hard-fail stop removed, a basket
whose reproduction failed read PASS and the check went red.

## 3 Dec - the paper ledger's slippage set beside the cost model (MONEY lane, money-costs-calibrated)
Easing 8 (O193). The model, ASSUMED in `desk/orders_parts.py`: HALF_SPREAD 0.05% and SLIPPAGE 0.05% of each leg's value, both times the line's leverage, a stop's slippage times STOP_SLIPS (3). `lab.slippage` was run on the paper ledger (`kestrel2_data/desk/ledger.csv`, 159 fills, 16 Nov to 3 Dec) from outside the tree on 3 Dec 16:12, the store opened read-only. Its last two lines, quoted:
`slippage: 150 fills on 20 lines, 9 waiting` and `all lines: measured 0.2721% model 0.1340% gap +0.1381%`.
Beside it, from the same run (scaffolding, per fill): the gap's spread 1.9455%, its standard error 0.1588%, its median -0.0675%. The lines that cost most over the model: MSTR +0.95% (16 fills), 2MU +0.91% (7), IB1T +0.88% (2), IITU +0.67% (4), SPCX +0.64% (11), 3LGO +4.33% (1); under it: 5QQQ -0.73% (9), AMD -0.67% (7), MU -0.31% (9).
Read: the all-lines figure is a mean over fills, each line weighed by its count of fills, not by value. The mean fill cost 0.14% of value more than the model charges, about one standard error, and the median fill cost less than the model. The measure is each fill against its session's close, so a day's move after the fill (spread near 2%) swamps the tenth of one per cent being measured: the ledger keeps a fill's day, not its moment. Options: (a) raise the charges to the measured 0.27% now; (b) leave the charges and measure each fill against the price at its own moment; (c) leave both. Chosen (b): the gap is over the model, so it is named, never a quiet change to the charges (the card's rule), and a change of the charges waits on a measure that can see 0.1%. Named MONEY box: `money-slippage-at-the-fill` - each fill set against the market's price at its moment (its five-minute bar, or the order's own reference price), the ledger keeping the moment; then the charges kept or changed by that figure, with a golden re-pin if they move. The charges are unchanged here. Seen red first: `tests/unit/test_lab_slippage.py::test_the_ledgers_measured_slippage_is_set_beside_the_cost_model` (the report had no 'all lines' figure).

## 3 Dec - local Stooq reaches the desk with desk/ on the standard library (DATA lane, stooq-into-desk)
The box as first written (his Sat 21 Nov 08:2x "Yes, allow it") moved `stooq_rows` into a new `desk/daily_local.py`
and let desk/ import the pinned parquet library. #2852 built it another way, and its blind reviewer found the box
as written unmet. Options: (a) the box as written: pyarrow into desk/, `manifest.toml` widened by his 21 Nov
ruling; (b) the parquet read stays in `lab/headstart_days.py`, which hands a line's OK rows, scaled from pence to
pounds by the days held, to a stdlib `desk/daily_local.py` that answers backfill's ask of one day. Chosen (b): it
does the same job with no guard loosened (desk/ keeps its standard-library wall, so the ruling's allowance stays
unused, never spent), one reader of the parquet stays where it already lives, and the pence rule `_unit` keeps one
home. What (a) gave that (b) must still give, carded in the box: the source used every night, by
`python -m lab.headstart_days gaps`, the quality monitor's gap fill with the local source, its output line and
exit code the quality job's, so runner ops repoint that job and a day the broker lacks comes from Stooq before Yahoo.

## 3 Dec - the gap's spread and standard error computed by lab.slippage (MONEY lane, money-slippage-at-the-fill, part)
The 3 Dec figures (spread 1.9455%, standard error 0.1588%) came from scaffolding; `lab.slippage` now says them itself: its report gains `gap spread X% standard error Y% over N fills` (sample deviation of each fill's slip less its own charge; none under two fills), seen red first in `test_the_ledgers_measured_slippage_is_set_beside_the_cost_model`. Not done: setting each fill against the price at its moment. The ledger (`desk/book_parts2.py`) keeps a fill's day only, so no moment exists to read; options: (a) guess a bar from the day (no, it is the close's flaw again); (b) the ledger keeps the fill's time, then a five-minute bar is read through `bars.five` (needs `desk/broker.py`, `desk/book_parts2.py` outside this claim). Taken (b), left as the remainder. Charges unchanged: the gap is one standard error, and a change waits on a measure that sees 0.1%.

## 3 Dec - with no one to tell, a disagreement pulls the switch only when its line may not be as found (MONEY/PAPER, money-unprotected-line-found, paper-conformance-progress)
His Thu 3 Dec: "how can we mechanically ensure conformance trades always progress and proceed". At 15:25 conformance's
1-share MSTR buy filled and its stop sold at once (71.79); the account read 0 -> 0, `placing.Paper.place` raised
Unprotected, and `book._disagreed`, given no `tell`, pulled conformance's kill switch (switch.csv 15:25:41); its last
step then found the account as found ("nothing to put back; held: none; stops: none"), yet every UK and US run since
was NOT BEGUN. Options: (a) conformance passes a `tell` - the send path then halts its buying until he lifts it, the
same stop by another name; (b) a flag on `book.send` for conformance - its one caller is `conformance_parts._send`,
claimed by paper-conformance-stale-stop today; (c) the send path reads the line once more before it pulls the switch.
Chosen (c): with no one to tell, a line the book is the broker's on, every share under its stop or none held, raises
the Unprotected for its caller to name (conformance: the run's FAULT, in the broker's words, then the account put back
and checked by its last step); a line not so, or any other failed place (an order the broker may hold, pattern 23),
pulls the switch as before. The desk's own path (tell given: buying halted, he is told) is unchanged; `goflat` (no
tell) now meets the raised Unprotected on a protected line, where it met the switch's Alarm. The goal as a number: each
market's clean runs in a row, read from the soak ledger by `conformance_tape.streaks`, said in his hourly with the last
fault; a market open two rounds (the runner's every=900) with no run begun is said as a FAULT line. Seen red first:
`test_with_no_one_to_tell_a_line_found_under_its_stop_raises_and_the_switch_stays_off` (Alarm, the switch on). The
switch pulled at 15:25 stays on until released; the code never releases it for itself.

---

## 2026-12-03 — conformance beside the zoo: route (c) built in the claim, BLOCKED by blind review; route (b) is the way (R-PAPER-50)

**Options.** (c) as carded: the run's door sees the desk's holding as shares (a `Share` apart that subtracts the
desk's shares and drops the desk's and zoo's orders), a held line is traded beside it, a desk or zoo order that is
no stop bars only its own line. Built and green (the run traded VUAG beside a desk holding it; a contract test through
`placing.on`, `paper.read` and `clearance.differences` saw only the run's 18 of 23 shares). (b) a line the zoo never takes,
carded to its owner.

**Decided: (c) is not landed; (b) is the route** (his "always go with recommended"; blind review, Fable, of 0e4b5e0e, BLOCK):
1. A run that fails on a held line leaves the broker at desk + run shares against the run's own book: `tape.share` names
   an overlap and bars every later run in both markets, the leftover never sold (the old rule was safe only because an
   unheld line's 18 matched the book's 18).
2. The desk's share is read once; a desk or zoo stop firing mid-run makes the door under-read the run's shares
   (18 reads as 13), so the run's stop rests for the wrong shares and its last sale is refused.
3. The run's own stop is an open order on the line: `placing.Paper._before` (the desk's door) refuses any desk or zoo
   sale of that line while it rests, exactly where exits happen. That needs a change in `desk/placing.py`, outside this claim.
4. A desk or zoo buy or stop move mid-run sizes its stop from the whole account (23, not 5): a stop over shares the desk
   does not hold, which, fired, takes the account short and stops the day (pattern 20). `desk/placing.py` and
   `desk/placing_parts.py` again.
So the desk's shares and stops cannot be kept untouched from inside `conformance.py`, `conformance_tape.py` and
`reports.py`: both sides of one line share one account, one stop sizing and one open-order rule that live in
`placing`. Nothing landed.

**Next.** Route (b): the run trades a line the zoo never takes. Card for the zoo's owner (MONEY): the zoo's lines as one
typed list the run reads, never a hand list in conformance (pattern 8); until it exists a market whose every plain line
the zoo holds ends the run NOTHING-DONE with that reason in words, never a failed run.

## 2026-12-04 - MONEY: the zoo's stops measured (money-zoo-stops, step 1)

His Thu 3 Dec: "check the zoo strategy stops logic, as we are losing a lot of paper money". Measured first (A2) from
`ledger.csv` since 30 Nov, read-only: 148 zoo fills over four days (37, 40, 50, 21), five rules, 66 round trips, 11 buys
still open.
- **Exits by kind: its rule's sale 66, its stop 0** (no `-stop` fill in the ledger for any order since 30 Nov). The 10%
  stop never fired, so the stop's level is not what lost the money.
- **Prices, one share a trade, in each line's own currency before costs:** vwap_reversion_5m +45.36 (23 trips, 7 losers),
  opening_range_15m +11.26 (25, 13), rsi2_scalp_5m +9.27 (1), micro_pullback_5m -4.20 (13, 8 losers), ema_cross_5m -0.52
  (4, 4 losers): about +61 in all.
- **Costs, from `records.csv`:** commission 73.36, 138.65, 106.01 and 33.66 on 30 Nov, 1, 2 and 3 Dec (351.68 in all, the
  desk's own orders in it) beside the zoo's prices of about +61. The loss is the fee floor on one-share trades (a
  London leg at least 3 pounds, `orders_parts.FEES`), not the stops: a 5-minute rule's round trip of a 35-pound share
  pays 6 pounds for a move of pence.

**Decided** (his "always go with recommended"): options (a) build per-rule ATR(14) stops, chandelier trails and session
flats now; (b) land the measure and hold the build. **(b).** An ATR stop sits closer than 10%, so on this evidence it
would only fire more often, each stop sale paying a fee floor and stop slippage (`STOP_SLIPS`) on one-share trades, and
no loss it would have saved is in the ledger. The stop is also set where this claim cannot reach: `orders.stop_under`
(sizing), `restop.move` (re-derives 10% under each fill, so a per-order level is overwritten) and `book`. No stop is
loosened. **Remains:** the build (a per-rule level carried on the order and kept by `restop`, claim `desk/orders.py`,
`desk/restop.py`, `desk/book.py`), worth doing only once `money-fees-measured` and the tiered fee plan show the costs
smaller than a rule's edge; the zoo stays a machinery test (B6).

## 2026-12-04 - MONEY: the zoo's per-rule stop, what stands in its way (money-zoo-stops, step 2)
His "always go with recommended" (13 Nov), taken on the runner-ops order that zoo-own-side's gap needs `desk/broker.py`
and PAPER's files. Read on main: the broker already moves and cancels one side's stop (`Restopping.restop(symbol, level,
zoo=False)`), so that gap is met; what is not: `restop.move` never passes `zoo`, so for a zoo-held line it would move the
desk's stop (or raise), and `book.levels` keys a level by order id alone. A per-rule level on the zoo's order therefore
needs, in order: `restop.move` side-aware (by `orders.is_zoo`), then `Order` carrying the rule's level, then each rule in
`desk/intraday.py` declaring one. Options: (a) all in one pull request; (b) land nothing, hold; (c) record the order of
work and land each in its own card. **(c).** (a) breaks the ten-minute card and mixes a restructure with a behaviour
change (A8); (b) leaves the next session to re-derive this. Nothing is loosened: 10% stays the floor, and step 1's
measure (0 of 66 exits by a stop) still says the build waits on `money-fees-measured`.
Remains: side-aware `restop.move` first (test: a zoo-held line's stop moves, the desk's on the same ticker untouched).
Check: gate: money-zoo-stops

## 2026-12-04 - EPON waits for every rungs box that judges it (RUNGS, chat 500)
His words (3 Dec, repeated 4 Dec 08:3x): "i told you not to start epon until all cards were done." The ladder
started EPON at 03:21 because `rungs-epon-first`'s `after:` named 19 boxes, not every open rungs box. Options:
(a) every open rungs box in `after:`: deadlocks, since rungs-eponymous, rungs-promotion and rungs-feasibility
need EPON's verdicts, and the trawl, gap, leveraged and holding sets judge other rows, not EPON's; (b) the open
boxes that change or prove how an EPON cell is judged: rungs-faults-not-answers (6,788 market FAULTs), rungs-reproduce
(the engine reproduces a published figure) and rungs-copied-bodies (the judge's own code). Chosen (b): the runner's
gate (jobrun.unproven) refuses the ladder until each is ticked, so the rule is a check, not a memory (Part C).
Amended the same day (coordinator 539, 09:5x): (b) deadlocked on rungs-faults-not-answers, whose code is all built
(#1865, #2551) and which ticks only on an EPON run under 1% FAULT, so a gate waiting for it never opens (pattern 20).
Its input gaps are mended: EPON's pre-flight passes on the real store (0 unnamed gaps, 137 lines left out named), so
R-RUNGS-40 is closed. The gate keeps rungs-reproduce and rungs-copied-bodies (ticked); rungs-faults-not-answers ticks
on the first EPON table after them, and job-ladder.hold lifts on rungs-reproduce, so his rule stands: no EPON before
the boxes that judge it.
Check: gate: rungs-epon-first

## 2026-12-04 - G10: a ruling names its check (coordinator builder)
His agreement G10: every register row names the check that fails on its breach. 100 sections here cited his
ruling and 99 named no check that exists. `test_every_new_ruling_names_its_check` judges each `## ` section
alone: one citing his ruling must carry `Check: tests/<file>.py::test_<name>` (file and function must exist),
`Check: gate: <box-id>` (a docs/PLAN.md box) or `Check: drive: <name>`; those on main without one may fall,
never rise, and any Check naming what does not exist fails. Driven (A7): a planted section "the zoo trades on
Sundays (his ruling)" with no Check failed "rulings with no named check: 99 on main, 96 now; new: [the plant]"; with
`Check: tests/unit/test_day.py::test_the_zoo_trades_on_sundays` it failed "defines no
test_the_zoo_trades_on_sundays"; with `Check: gate: zoo-sundays`, "is no box of docs/PLAN.md"; removed, green.
Four rulings given their checks (EPON's wait, the pinned tools, the loss limits, the named hole): 95 owed.
A blind review found a dated ruling matched only November and December: a planted "his 5 Jan" ruling with no
Check passed. Every month now counts; the plant failed "new: ['## 2099-01-05 - plant']", removed, green. Debt:
`Check: drive: <name>` is taken by name, the drives being outside the repository.
Check: tests/guards/test_ratchets.py::test_every_new_ruling_names_its_check

## 2026-12-04 - a rule exists only as something that fails; one session takes a box to landed
His words (4 Dec, 10:1x): "everything ends up being a test or a gate or a hook. can we add this to an md file as i
think we will forget this", and on removing hand-offs: "yes...do this now". CANON Part C's first and fourth rules are
rewritten in place (the rulebook is at its cap): a rule is a test, a runner gate or a denying hook, never a sentence;
one lane session takes its box to landed and ticks it in its own PR, a box handed twice with no new green test is set
aside, and READY is read from the plan's boxes with their files free. The runner's half (no carry or scribe sessions,
the set-aside, READY from the plan, an approval carried across a merge of main by git) is ordered to the coordinator.
Check: tests/guards/test_ratchets.py::test_every_new_ruling_names_its_check

## 4 Dec 2026: Double 7's is a catalogue row in RUNGS, not a desk file in MONEY (coordinator 541)
money-connors7 waited on R-RUNGS-10, the request it itself answered, so it was never handed out for three weeks, and
rungs-reproduce (EPON's gate) waited on it. Options: (a) one cross-lane session folding the rule into
desk/eponymous_connors.py plus RUNGS' list (tried by the coordinator: every desk rule also needs a catalogue row with
two new closes-only blocks, so it spans both lanes' hubs); (b) raise the desk/ file cap (a guard, his alone); (c) the
rule as a catalogue row only, which the ladder already reads as a rule (lab.ladder_epon.eponymous) and which R-RUNGS-51
names as the rules' one home. Chosen (c): all its files are RUNGS', no guard moves, and no desk twin is added only to
be deleted. money-connors7 and R-MONEY-67 are dropped; rungs-reproduce is after: rungs-double-7.
Check: gate: rungs-double-7

## 2026-12-04 - MONEY: restop moves the zoo's stop on the zoo's side (money-zoo-stops, step 3)
First of step 2's order of work. `restop.move` now sends `zoo=True` for a buy whose id is a zoo rule's (`orders.is_zoo`), so a
zoo-held line's stop moves on the zoo side and the desk's stop on the same ticker is untouched (the broker already keeps the
two apart). Options: (a) pass `zoo` always (breaks `test_rounds_restop`, outside this claim); (b) pass it only for the zoo.
**(b)**, behaviour for desk lines unchanged. Still 10% under each fill: no stop is loosened.
Remains: `Order` carrying the rule's level, then each rule in `desk/intraday.py` declaring one; held for `money-fees-measured`.
Check: gate: money-zoo-stops

## 2026-12-04 - MONEY: the zoo's per-rule stop, step 4 stopped under A8 (money-zoo-stops)
His "always go with recommended" (13 Nov). Read on main before editing: `Order.stop` is a level, but nothing carries the
rule's distance past the send. `orders.stop_under(line, price)` is asked in ten places (`restop.move`, `day._stand_down`,
`book` gap judging, `orders.size`, `simcity_night`, `simcity_checks`), each re-deriving 10% under a buy's price from its
fill, so a per-rule fall carried only on `Order` is overwritten by restop and misjudged by every gap check. Options: (a) thread a
`fall` through all ten (SimCity's files are outside this claim, A8 growth); (b) carry it on the order and keep it beside
`book.levels` (a new stored figure, `desk/book.py` plus both gap judges); (c) hold. **(c)** for this card: no green step
is useful alone (an `Order.fall` with no reader is dead code, A3), and step 1's measure (0 of 66 exits by a stop; the loss is
the fee floor) still says tighter stops would only add stop sales. Nothing loosened: 10% stays the floor.
Remains: one card whose claim names the ten callers, first making `stop_under` read the order's own fall from one stored
place (`book.levels`), then each rule in `desk/intraday.py` declaring its level.
Check: gate: money-zoo-stops

## 2026-12-04 - A-GATE judged in percent on his pot of 234,000 pounds; a 15% fall from the high stops new entries (his ruling, O233)
His words (4 Dec 11:5x, via chat 501): "measure each strategy by its percentage return, and set the paper capital to the
money you actually plan to trade.... i agree." / "i have £234,000 in my pot right now." / "It should also be a percentage,
such as at most 15% below the high....ok. i need to ensure we limit drawdown with excellent use of stops." Decided:
AG-02 is an average net return over sixty paper days of at least 100 pounds a day on 234,000 (about 10.7% a year after
every cost); AG-05 is never more than 15% below the high (35,100 pounds on 234,000), replacing the fixed 1,500 pounds.
Paper capital becomes 234,000 (PAPER: desk/command.py is PAPER's, not MONEY's as O233 wrote; its box waits for a
command.py slot, paper-preflight-names-all and paper-preflight-red-deep holding PAPER's two, G30); the
fall from the high refuses every new desk entry instead of only being told (MONEY, money-drawdown-stop). Live capital
stays his hard line. His fourth point, the zoo's losses kept apart from the desk's with a limit of its own, is met on
main: the zoo is gated on its own standing (desk/day_zoo.py, orders.ZOO_DAY) and
tests/unit/test_day_standing.py::test_the_zoo_stands_apart_so_neither_spends_the_others_losses_or_new_lines holds it.
Not carded yet: lab/promotion.py's DEEPEST (1,500 pounds, the kill fall's ceiling) is RUNGS's and moves to 15% of the
capital in a RUNGS box; DATA's R-RUNGS-21 (a Line states its leverage and inverse, the factor from the broker's record,
ported from the predecessor's leverage list, O234) waits for a desk/lines.py slot: data-isa-twins, data-stamp-duty and
data-ibkr-capacity hold DATA's three (G30). The leveraged set's decay and stops, and the A/B/C grade sizing, come after
EPON's run.
Check: gate: money-drawdown-stop
## 2026-12-04 - PAPER: conformance beside the zoo, route (c) by each side's stops: built, BLOCKED by blind review (paper-conformance-beside-zoo)

**Options.** (c) as carded: read each side's shares live from its own resting stops (`reports.covered`), the run's door
taking the desk's and zoo's stop shares off each holding, `placing.on` taking the run's off for the desk's and zoo's
doors, `Paper._before` ignoring the run's stop, `tape.share` as broker less the run's book, `_plain` barring only a
working order that is no stop. Built green (f16c023a: fast check, mypy, the four #2912 findings as tests). (b) is
closed (the zoo holds all seven US lines).
**Decided: not landed** (his "always go with recommended"; blind review, Fable, of f16c023a: BLOCK). Why:
1. A leftover whose stop sold on a line the desk or zoo holds fewer shares of than the run's book bars every later run:
   the book is collected only after the overlap return, so it stays stale (`conformance.trade`, `tape.share`).
2. `_raised` sizes its above-market stop from the account remainder, not the run's book: while the zoo's own sale has
   its stop cancelled and its market order working (up to 120 s), the run reads the zoo's share as its own and rests a
   stop over it, which sells it: the account goes short and the desk's agreement test halts buying.
3. A side's stops are its shares only while it holds exactly one held stop: with the run's buy part-filled, two run
   stops during a swap, or its stop cancelled for its sale, `placing.on` misreads the desk's shares (5 read as -13 or
   23); `Paper.restop` then rests a desk stop over shares it does not hold until the desk's next send.
The broker lists one holding per line, so two sides cannot be told apart from the account alone. The fix needs the run's
shares from its own fills (collected before every read), no line a neighbour has an order on mid-run, and one place
sizing stops from a book, not the account (pattern 20): `desk/book.py`, `desk/restop.py`, `desk/conformance_parts.py`
and `desk/day.py` as well as this claim. **Next.** Re-card with those files claimed; until then a market whose every
plain line the zoo holds is a failed run, as before.
Check: gate: money-zoo-stands-down (his Thu 10 Dec ruling: the zoo leaves the paper account, so conformance beside it waits until the zoo returns)

## 2026-12-04 - rungs-reproduce claims the EPON test its run needed; EPON stays behind every rungs box (his ruling)
His words (4 Dec 13:4x, via chat 501): "fix the issue now and at source"; then (14:0x): "please ensure there are no more
cards that need to be built and landed that will nullify any results from epon and require epon to be re-run... rungs
must be best in class and all ready before we start ladder testing with the epon set." Decided: rungs-reproduce claims
tests/unit/test_lab_ladder_epon.py, on which its 12:42 run ended BLOCKED (failure pattern 21), and its met wait
R-RUNGS-13 (#3069) is dropped; it stays in rungs-epon-first's after: list, so EPON waits for it as his 08:3x ruling
says. Its finding, Connors' Double 7's at 140 trades on real SPY 1993-2007 against the book's 153 (margin 5) with every
return figure inside its margin, is judged by that box, never by loosening a margin (a guard is his).
EPON's gate (rungs-epon-first's after:) also names every open box an Opus review (chat 501, 14:1x, main d02b9898)
found would change a verdict, because the ladder prices every trade through the desk's own sizing, stop and costs
(lab/rung.py:227, :256 orders.size; :293 orders.charges): rungs-double-7, rungs-family-own-trials,
paper-capital-234k, money-atr-stop-risk-size, money-drawdown-stop, money-slippage-at-the-fill,
money-cost-not-below-measured, data-inverse-lines, data-stamp-duty, money-stop-ratchet and money-take-profit-thirds
(the desk's stops and exits, so the ladder never judges a stop the desk no longer trades, canon B2). holding-same-day,
an engine change, waits for EPON's run (after: rungs-epon-first). Unboxed and owed before EPON (to be carded and added
here): Tiered fees (desk/orders_parts.py:33 says fixed pricing), R-MONEY-84 (a dollar-quoted London line charged the
3-pound minimum as 3 of its own currency), the risk-free rate in the lab's Sharpe (R-MONEY-65), total return in the
ladder (bars.total_return unused in lab), and the lab's SPY read from lines.REFERENCE before data-isa-twins moves it.
Check: gate: rungs-epon-first

## 2026-12-04 - EPON's stalled gate boxes claim the files their runs needed (his ruling)
His words (4 Dec 13:4x, via chat 501): "what needs to happen to accelerate this?" and (14:0x) "rungs must be best in
class and all ready before we start ladder testing with the epon set." Decided, from each box's last run (runs.jsonl):
money-drawdown-stop claims tests/scenes/test_scenes.py and docs/DECISIONS.md, because its gate moves the pinned golden
run (68 trades to 30) and a golden changes only with its plain-English reason (B5); money-cost-not-below-measured claims
tests/unit/test_lab_slippage.py and docs/DECISIONS.md, whose test pins the old 0.05% figures in a DECISIONS quote.
money-slippage-at-the-fill leaves EPON's gate: it needs each fill's time in the ledger (desk/broker.py,
desk/book_parts2.py), a measurement only, while the figure EPON prices with is set by money-cost-not-below-measured,
which stays in the gate (failure pattern 21: a claim too narrow from the start).
Check: gate: rungs-epon-first

## 2026-12-04 - A fall of 15% from the high refuses every new desk entry; the golden run re-pinned (his ruling)
His words (4 Dec 11:5x, AG-05 as amended): "at most 15% below the high", "limit drawdown with excellent use of stops". The one
pre-trade gate (`orders.gate`, `_within_standing`) refuses a buy while the book's pounds below its high (`Standing.fall`) are at or
past `Settings.peak_fall` of the capital (15%); sales and stops pass, the zoo keeps its own standing. The golden run
(`test_golden_run_replays_the_fourteen_months_to_the_penny`) moved, re-pinned as canon B5 asks: fills 68 to 30, round trips 34 to 15,
the run's profit 1204.66 to 294.30 pounds, its costs 368.55 to 168.08; the market yardstick 783.73 unchanged. Why: the fixture's
book falls past 15% of its capital below its high and then takes no new entry, so half its trades are never made. The figure is the
fixture's, never evidence of an edge. The 1,500-pound told alert (`day_told.PEAK_FALL`) is retired: he is told by the gate's own figure and limit, 'DRAWDOWN HALT'. Blind review found the gate has no release once the book is flat; options: a window on the high or a reset when flat (both rejected: each frees a book still falling by a slow bleed, the very thing his words forbid), or the halt stays until he lifts it (chosen: safe, and his words give no reset; a release he can give is the next box, never a guess). He is told the halt is permanent.
Check: tests/unit/test_risk.py::test_a_book_15_percent_below_its_high_has_reached_the_fall_limit_and_a_pound_less_has_not

## 2026-12-04 - EPON's last verdict-changers carded; three met boxes ticked; stamp duty never waits on the ISA swap (his ruling)
His words (4 Dec 14:0x, via chat 501): "can write all cards we need for epon? can we tick all cards for epon?" and
"remember this is a uk ISA." Decided: rungs-double-7, rungs-family-own-trials and data-inverse-lines are ticked, their
checks passing on main 19c09f11. Carded and added to EPON's gate: money-fees-tiered (his 3 Dec Tiered switch and
R-MONEY-84's dollar minimum), rungs-cash-hurdle (a trade clears the bills rate, R-MONEY-65) and rungs-total-return
(the lab reads total-return bars). An ISA does not exempt a UK share from stamp duty (0.5%; funds and exchange-traded
products pay nil), so data-stamp-duty no longer waits on data-isa-twins. data-isa-twins moves SPY out of LINES, which
lab/ladder.py reads (ladder.py:205; a hub no card may claim, G34), so it waits for EPON's run instead of a lab card.
Check: gate: rungs-epon-first

## 2026-12-04 - The runner lane runs three sessions at once (his ruling, a loosened guard)
His words (4 Dec 17:3x, to chat 504, answering "how many runner sessions may run at once?"): "3 at once (Recommended)".
BUDGET.json slots_per_lane runner 1 -> 3, so the speed-up boxes (runner-epon-watch, runner-train-no-wait,
runner-stacked-no-carry, runner-review-seconds, runner-card-steps) are built beside EPON's gate tonight, not one at a time.
Two sessions never hold one file: no file is named by more open runner boxes than the lane has slots (G30), and each
RUNNER session lands on the runner's master only through its drives under the runner's git lock. The runner keeps its
11,000-line ceiling (10,006 on 4 Dec), so each box still subtracts before it adds.
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session (superseded 8 Dec by the one-card setup: three became one, and its first check, test_no_file_is_named_by_more_open_boxes_than_its_lane_has_slots, was removed on his go)
## 2026-12-04 - No card waits between its steps (his ruling)
His words (4 Dec 17:0x-17:3x, to chat 504): "chain them all. no prose....not waiting from now on. verify this when done" and "we have to remove the waiting and chain all the steps". Decided: the train merges back to back with no cool-down and a named PR next; a chained box starts on its predecessor's green branch; no carry or scribe session starts (O255-O261). Loaded at every session start as agreement G46.
Check: gate: runner-train-no-wait

## 2026-12-04 - A card is prepared so it is never reworked (his ruling)
His words (4 Dec 17:3x, to chat 504): "can we prep the work ahead of time to ensure we never ever have to rework anything?". Decided: a box is READY only when its files hold every caller it changes (main's import graph, seconds, no model), leave room under the file cap, its check test is absent on main, and it names its model tier, haiku for docs, ticks and splits, sonnet for routine code, opus for the money path, the ladder and reviews ("be careful with tokens and models: haiku -> sonnet -> opus"); a session runs GitHub's own check on its changed tests and rebases on main before it pushes (O261; 4 Dec: 36 red, 9 conflicts, 43 closed unmerged). Agreement G47.
Check: gate: runner-ready-from-plan

## 2026-12-04 - Forty-five minutes a card, measured each hour (his ruling)
His words (4 Dec 17:2x-17:3x, to chat 504): "make every step chained and each test take seconds, so the longest step is naturally the one where the model is writing new code" and "can we be more aggressive". 4 Dec, 72 boxes: READY to landed 3.5 h, the model writing 25 min. Target 45 min: a start inside one pass, read-in under a minute, the check under 3 min, a mechanical review in seconds (a model review only for the money path and the ladder, beside the check), a merge under 3 min, the tick in its own PR. Each step is timed from the runner's logs every hour and the slowest is carded first (O260, runner-card-steps). Agreement G48.
Check: gate: runner-review-seconds

## 2026-12-04 - The runner may grow to build the speed-ups (his ruling, a loosened ceiling)
His words (4 Dec 17:4x, to chat 504): "if we need to relax this limit to add these extra features and functionality then yes please do it." The runner stood at 10,006 of RUNNER_BUDGET 11,000 with nine runner boxes to build (the train, the chain, the EPON watch, the step table, the callers check, the review, the seat scale). Decided: RUNNER_BUDGET 11,000 -> 12,500, the ruling line copied into the runner's tracked hooks/budget_rulings.txt as the ratchet requires; down again only by his word. Runner ops makes the change in kestrel2_runner_build, never the live runner.
Check: gate: runner-stacked-no-carry

## 2026-12-04 - The zoo rests 2 ATR(14) under its price, 10% stays the floor (money-zoo-stops, his ruling taken)
His words (3 Dec): "correlate to ATR instead of blind 10%? chandelier stops?"; coordinator 579 ruled `stop_under` unchanged. Options: (a) change `stop_under` for all; (b) a new `orders.zoo_level`, floor `stop_under`, called only by the zoo's daily buy. **(b).** A zoo buy rests 2 x ATR(14) of its own daily bars under the decision price, never under the 10% figure (no stop is loosened, B6); a line short of 15 bars keeps 10%. `restop.move` keeps a zoo buy's tighter kept level while it is under the fill (the kept level is the one the send wrote). Not yet built, left under Remains: the zoo's five-minute rules' own span and session flat, the chandelier trail (money-stop-ratchet).
Check: tests/unit/test_orders.py::test_a_zoo_rules_stop_is_two_atrs_under_the_price_and_never_under_the_ten_percent_floor

## 2026-12-04 - A US hour is rolled from five-minute bars, never pulled (data-monitor, his standing ruling taken)
His words (13 Nov): "please always go with recommended to avoid waiting for me to attend". Options: (a) ask the archive for a US 1h cell; (b) roll it from the held five-minute bars. **(b).** The archive starts a US hour at :30 and the store marks the UTC hour, so an archive hour is refused in its words (`tests/unit/test_archive.py`) and would be wrong if written; `quality.fill_cells` therefore never asks a pull for a US 1h cell, and the monitor's roll (`history_write.roll`, 5m to 30m to 1h) fills it. London hours stay pulled.
Check: tests/unit/test_quality.py::test_a_us_hour_cell_is_rolled_from_its_five_minute_bars_never_asked_of_the_archive

## 2026-12-05 - The known-answer paid edge is a held trade, so it holds at any cost rates (rungs-paid-edge-any-cost)
The kit's paid edge traded every bar: each trade paid a whole round trip for one bar's 0.75% gain, so it held to 2.7 times its costs at 0.05% and to 1.7 at doubled rates (the gate, seen red: costs FAIL on AAPL), and widening the gain to clear the dearer costs pushed its yearly Sharpe over the flag of 2 (2.09 to 2.62, the third run, BLOCKED under A8). Options: (a) widen the one-bar gain: refused, the flag is right; (b) lower the bar of the costs rung or the flag for the kit: refused, a loosened figure; (c) a held trade: the kit's new `Holder` is in ten bars of every twenty by the calendar, its line gains 0.68% on each held bar and gives the trade's whole gain back on the bar after the sale. **(c).** One round trip's costs are set against ten bars' gain, so the cost ratio grows with the hold while the Sharpe, gain over noise, does not. Through the real ladder, on all four lines: every known answer of the paid edge and of the cost churner at 1, 2, 4 and 5 times the rates of 5 Dec (run outside the tree at 4 and 5; #3263's measured 0.11% doubled is 4.4 times). A bar late it misses the first gain and takes the give-back, so the late rung's FAIL stays its known answer (a bar late, -1.3 to 1.1 standard errors at both rates). The one-bar line stays in the same generator at a hold of one bar: the late rung's own test (`test_lab_rung_late.py`, outside this claim) reads it, and GitHub's check was red on it until it did.
Two more choices. The seed's luck: a yearly Sharpe measured on 13 years has a spread of 0.28 a line, so four lines between "passes every rung" and "under 2" stood on their seeds (prototype, seeds 1 to 4: 1.00 to 1.88, one line refused at 4.4 times). Options: pick seeds that fit (refused: a relabel); take the luck out of the plant: the noise of each 400 bars' held days is made to sum to nothing, so each line holds the edge planted. Taken; the noise kit's planted-t lines leave the luck in, as their pass rates are the luck's. The churner's rows: checked by the ladder's answers (costs FAIL, deflated FAIL, a gross edge from nothing to under its costs), no longer by "0.1 times" and "0.00", figures printed at one day's rates. No figure is loosened: the costs rung's 2, the flag of 2, OFF 0.25 and NEAR 0.15 stand.
The noise kit's planted t follows the same line and the desk's rates: the first rung's mean t on it is a straight line, 1.280 + 744.7 x the gain a bar - 262.2 x (half the spread + the slippage), measured outside the tree on 200 seeds the test never uses (5000 to 5199) at each of 20 points (gains of -0.2% to 0.5% a bar at 1, 2 and 4.4 times the rates), fitted to within 0.08 of every point; the test plants t of 1 to 4 from it at the desk's rates and at twice them. Driven (A7): the gain worked with half the rates' term at doubled rates is caught (`not the t planted`, the t of 4 found 3.58).
Check: tests/unit/test_lab_rung_known_answer.py::test_the_known_answers_hold_at_doubled_cost_rates

## 2026-12-05 - The cost model rises to the measured paper cost (MONEY lane, money-cost-not-below-measured)
His standing words (13 Nov, "always go with recommended") and canon B4 (no result without its costs). The paper ledger measured 0.2721% a fill against a model charging 0.1340% (3 Dec entry above). Options: (a) raise the rates so the model is never below the measure; (b) wait for the per-fill-moment measure; (c) leave. Chosen (a), as the plan's box and O231 (3) order: HALF_SPREAD 0.11% and SLIPPAGE 0.11% (from 0.05% each), so the same fills are charged 0.1340% x 2.2 = 0.2948%, above 0.2721%. The stop's three times slip, the leverage factor and the fee schedule are unchanged. Effect: every leg of a backtest, the ladder and the golden run costs more; the golden run is re-pinned below. Never a loosening: a cost went up.
Check: tests/unit/test_orders.py::test_the_cost_model_is_never_below_the_measured_paper_cost
Golden run re-pinned (canon B5, the desk approves, his 22 Nov): same 30 fills and 15 round trips, the run's profit 294.30 to 212.42 pounds, its costs 168.08 to 249.97; the market yardstick 783.73 unchanged. Why: each leg now pays 0.22% of its value times the line's leverage in spread and slippage instead of 0.10%, so the same trades keep 82 pounds less. The fixture's figure, never evidence of an edge.

## 2026-12-05 - A calibrated world is judged at the rates its figures were worked at (rungs-tests-follow-rates)
Chat 504 (5 Dec 10:0x) gave #3334, the cost model's pull request, this box too, as one writer: at the measured 0.11% a side three tests in its files stayed red, each a world whose figures were pinned at 0.05%: the ladder's golden verdict on the fixture book (two tests, dozens of figures from one world) and the market rung's borderline pair (t's of 1.97 to 2.05 either side of the bar of 2). Options: (a) re-pin them at 0.11%: refused, the next rate change breaks them again and nothing says why (pattern 14); (b) derive each figure from the rates: no formula carries a whole ladder verdict, and the pair's 0.03 window is narrower than any fit (rungs-paid-edge-any-cost's line fitted to 0.08); (c) as POT already is (`calibrated_pot`), judge such a world at the rate it was worked at: `test_lab_ladder.CALIBRATED_RATE`, 0.05%, set by the `calibrated_rates` fixture in the one place the orders read it. **(c).** A pinned verdict exists to show a drift in the JUDGE, which it still does; the desk's own rates are held by the tests that run at them and at twice them. No figure is loosened or re-pinned.
Check: tests/unit/test_lab_ladder.py::test_the_planted_edges_hold_at_doubled_cost_rates

## 2026-12-05 - EPON reads the lines it was judged ready on, never the grid's (rungs-epon-lines)
His question (5 Dec 10:0x, to chat 504): "do we need many tickers ... epon is testing if a strategy has edge" (O291). #3158 added `universe.RUSSELL`, 1,481 Russell 1000/2000 lines meant for the grid, to the research list; SET EPON read every line the store holds, so overnight its pre-flight went from passing on 41,200 cells (4 Dec, #2778) to refusing 42,855 unnamed holes on 109 RUSSELL lines (e04a7741). By rule rungs-epon-first runs "before any grid exploration" and data-full-universe widens study "once the grid's first pass works". Options: (a) let EPON wait until the greenkeeper fills every RUSSELL hole: refused, EPON waits on the grid's data; (b) name or skip the holed lines one by one: refused, a hole judged around and a hand list (pattern 18); (c) EPON's lines are the held lines less `universe.RUSSELL`, one named home (`ladder_set_epon.GRID`), read by `store` and so by the pre-flight and every set that reads its lines. **(c).** The greenkeeper keeps filling the RUSSELL lines for the grid (O290); the grid's first pass (grid-trawl-pass) lifts `GRID` in its own change, its TRAWL refusal the signal.
Check: tests/unit/test_lab_ladder_epon.py::test_a_line_only_the_russell_list_holds_is_never_an_epon_cell
## 2026-12-05 - London is priced on IBKR UK Tiered, its venue fees in pounds (MONEY lane, money-fees-tiered)
His switch (Thu 3 Dec 14:1x, IBKR Client Portal, 'Stocks (ETFs, Warrants) - Tiered', from Fri 4 Dec) and R-MONEY-84. IBKR UK's published schedule, read on interactivebrokers.co.uk on 5 Dec 2026 (stocks, Europe, United Kingdom; the LSE's fee page), first tier (under 40 million pounds a month): a pound-quoted London line pays 0.05% of the value, at least 1.00 pound, no most; a dollar-quoted one 0.05%, at least 1.70 and at most 39.00 dollars (Fixed: 4.00 dollars, which is what IDTL was charged on 3 Dec; the desk charged 3 of its currency). Tiered adds the third-party fees: the LSE's exchange fee, 0.0045% of the value, at least 0.11 pounds a trade ('All Other'; ETFs 0.10), and 0.06 pounds clearing, defined in pounds whatever the quote. Options for the gate's "minimum in pounds": (a) a dollar line's commission minimum as 3 pounds (the box's wording, written under Fixed): refused, IBKR publishes a dollar minimum for dollar lines; (b) each quote's own published minimum, and the pound-defined venue fees charged as pounds at the day's rate. **(b).** The ETF's 0.10 is not used: the desk does not know a line's product group, and 0.11 is never below (canon B4). The US row keeps the Fixed figures (half a cent a share, at least a dollar): Tiered's 0.35 cents and 0.02 cents clearing a share are below it, and the US exchange fees, which differ by venue, are unread; never below until they are. Not measured: a Tiered fill's commission report (the 3 Dec measure was Fixed, 3.00 pounds each); the next paper fills' reports are the measure. Effect: a London order of up to 2,000 pounds costs 1.17 pounds in fees instead of 3.00.
The tests that priced a London order at 3 pounds (chat 504, 5 Dec 10:3x: make them follow the schedule; the box's files widened to them): where a test's figure is a cost, it now reads each leg's fee from `orders.charges` (the rung's `_charged`, the spec's `_win`, the hourly report's `_cost`, the book's round trips, the conformance cost); where a world was worked by hand at 3 pounds and its sizing moves with the fee (the day's records in test_day.py, the ladder's golden verdict, the market rung's borderline pair), it is judged at `test_orders.FIXED`, IBKR's fixed plan, as POT and the 0.05% rates already are; the costs-eat-the-edge test sizes its room from the least fee. No figure is loosened.
Golden run re-pinned (canon B5, the desk approves, his 22 Nov): the same 310 days, 30 fills and 15 round trips; the run's profit 212.42 to 255.52 pounds, its costs 249.97 to 206.88; the market yardstick 783.73 unchanged. Why: each London order pays the Tiered fee (about 1.17 to 1.35 pounds on its 2,000-odd pounds) instead of the fixed 3, so the same trades keep 43.09 pounds more, a penny's rounding apart. The fixture's figure, never evidence of an edge.
Check: tests/unit/test_orders.py::test_the_fee_schedule_is_ibkr_uk_tiered_with_its_minimum_in_pounds

## 2026-12-05 - The rounds take each holding's thirds; the fills replay reads the first stop; the backtest's day waits (money-take-profit-thirds)
His ruling (26 Nov 13:30, R-RUNNER-545, "TP1/TP2/TP3 take-profits") was built in `desk/restop.py` and run by no caller. The daily
round and the intraday round now hand `restop.move` the bars they decided on, the room, the step's answers (the one order cap)
and that session; each third is dated it as `placing.Paper` asks and goes by `day_send._send` with the round's tell. Handing
`day.run` (the backtest) the same moved the golden run (30 to 54 fills, profit 294.30 to -141.77: the ratchet alone 40 and
264.23) and turned SimCity red: its world's promises pin the old fills. The paper desk's own nightly replay (`fills-replay`,
`python -m desk.simcity_fills`) read a buy's `-stop` as the stop it was bought with, and the rounds now raise it (trail, buy
price): so the replay now reads a raised stop's first as the fill less its R (`<id>-risk`), and names one with no R kept
(blind review, claim widened to its two files). Options for the backtest: wire it here with SimCity's promises (refused:
outside the claim, pattern 21, canon A8), or land the rounds, which are what the paper desk trades, and card the backtest's
day (chosen: money-thirds-backtest). Until it lands the backtest's day sells no third: it is not the paper desk's (B2 owed).
Check: tests/unit/test_rounds_restop.py::test_a_round_sells_a_third_of_a_desk_holding_at_1r_and_tells_a_refused_one

## 2026-12-05 - Git merges the append-only docs by union and commits LF; CR judged per line; unit shares measured, not split (chat 505 review, rows 11, 12, 16)
Row 11, PRs DIRTY on two appends to DECISIONS: `.gitattributes` gives docs/DECISIONS.md and docs/SCOREBOARD.md git's own
`merge=union`, so every merge keeps both sides, the train's local merge included; the runner's hand-written `batch.keep_both`
can go. Never docs/PLAN.md: its boxes are edited in place, and a union keeps the old line beside the new. Shown outside the
tree (%TEMP%\union-proof-505): two branches each appending a section merge clean; the same merge without the line conflicts.
Row 12, CRLF in PLAN commits: `* text=auto eol=lf` makes git store LF whatever the editor wrote (a CRLF file added there read
i/lf). A file committed CRLF stays so when edited, never a surprise whole-file rewrite; 14 still are (six under desk/, left
while EPON runs; `git add --renormalize <path>` sets each to LF). The carriage-return ratchet counted files, so a CR line
added to a file already CRLF passed; it now judges every tracked text file a line at a time, names file and line, and builds
the byte from its code (pattern 1). Seen red: a CR line planted in PLAN.md's index ("docs/PLAN.md 0 on main, 1 now, lines
[4]"); one more CR line in tests/unit/test_archive.py, which main's guard passed. The union guard, seen red with PLAN.md
added and DECISIONS dropped, and with the LF line gone.
Row 16, merges waiting on the slowest unit share (main: 115 to 220 s a share): the 29 Nov seconds were stale (the
incidents' 101 s is 437 s, the ladder's 159 s 565 to 700), so shares summed 103 to 535 test-seconds; and xdist's `load`
queue ran a 103 s, an 82 s and a 28 s test on one worker while three idled (share 4: 80% done in 14 s, 223 s in all).
Built and run on GitHub (#3358, run 47522557035): a file heavier than a share's mean split into its tests, the table
re-measured, `--dist worksteal`. Every share fell to 119-174 s, but `test_lab_variants.py`'s "every variant, quicker than 80
s" read 80.1 s and went red. Why: `lab/ladder_pool.workers` sizes a pool to the machine's cores less two, so each ladder test
inside a four-worker share starts two more processes (the slowest ladder test took 38 s beside other files, 91-127 s beside its own); spread
across shares, they slow the timed tests beside them, which already read 34-70 s on main. Options: land it (a red test),
widen its budget (loosening a test, never), keep pool tests apart by name (a special case, A2), or first size the pools
to the cores the test run leaves free. That is lab/, held while EPON runs, so the split waits for it (RUNGS); landed
now: each unit share prints every test over 1 s, so any main run re-measures the table with no draft.
Check: tests/guards/test_ratchets.py::test_no_file_gains_a_line_with_a_carriage_return
Check: tests/guards/test_ratchets.py::test_git_commits_lf_and_unions_only_the_append_only_docs

## 2026-12-05 - Four lane sessions at once until Thursday 13:00 (his ruling)
His words (5 Dec 17:5x, to chat 505): "Yes, cut to 4", answering: cut lane sessions from 8 at once to 4 until Thursday 10 Dec 13:00, his token reset, with tokens at 80% of the week. Decided: the runner's slots.MAX_SESSIONS 8 -> 4 (runner ops 724, fb4840b in kestrel2_runner_build; its comment names the date), back to 8 on Thu 10 Dec 13:00 by the coordinator's order to runner ops. Not a guard: a capacity setting, tightened. Live when runner.log says 'up to 4 sessions at once' (O306).
Check: drive: drive_hold

## 2026-12-05 - The 80-second parity test is made quick at its cause, never tiered first (coordinator 725, O308)
Asked by chat 505 (18:5x): the engine parity test (every variant, under 80 s) reddens pull requests that never touch it (#3358, #3359, #3377, #3386, #3387). Options: (a) tier it, pull requests running only the rows they touch and the night running all; (b) fix the cost where it is produced, rungs-score-quick (`lab/blocks_parts.py` keeps rolling sums, the same digits as the desk's score); (c) widen the 80 s. Decided (b) first: A2, fix where the wrong value is produced; A3, never weaken a test to get green; (a) moves per-change coverage to the night to buy green, and (c) loosens a guard, his alone (default no).
Replaced 13 Dec: one engine (B2). Check: tests/unit/test_lab_blocks.py::test_no_module_of_the_lab_is_a_second_engine_for_the_spec_rows

## 2026-12-05 - A heading inside a lane's book hides its boxes; a guard now refuses it (coordinator 735, O314)
Found 23:0x: the 12 RUNGS boxes of chat 506's rung audit (#3396) sat under a `####` heading inside the rungs lane's book. The runner (`slots.boxes`) and `test_lanes` both end a book at its next line starting `##`, so neither saw them: RUNGS said 'nothing in its book it may start' from 22:07 and the EPON rerun's hold waited on boxes nobody could be handed. Options: (a) change the runner's and the guard's end-of-book rule to `^##?#? ` levels only (runner code, the builder's, and two readers changed in step); (b) write the audit's title as a bold line, no heading, and a guard that fails whenever an open box with a note sits outside every lane's book. Decided (b): the plan is the card's home and the coordinator's to fix; the guard catches any future cut-off whatever its cause. A tightening (a new guard), not a loosening.
Driven red (A7): against main daf52eee's PLAN it fails naming all 12 audit boxes; green with the bold line.
Check: tests/guards/test_lanes.py::test_no_open_box_hides_outside_its_lanes_book

## 2026-12-06 - A narrow memory gate: background jobs never start beside a running ladder under swap (his words, chat 506)
His words: 5 Dec 21:5x, to chat 505/506, "progress all speed-ups cards and token wastage cards", the list naming the greenkeeper memory gate (heavy jobs never start beside a ladder under swap); 6 Dec 08:5x, "the memory gate ... please clarify. do this." His 29 Nov ruling (O166, "do not stop progression based on high cpu or mem") stands for what it covers: lane sessions, cards and merges are never held by memory or CPU. Options: (a) no gate (builder 728's 5 Dec decline: EPON ran at ~89% swap and the greenkeeper and montecarlo timed out); (b) hold all work under memory pressure (refused: O166); (c) chosen: the greenkeeper and montecarlo jobs, background jobs only, are not started while a ladder run is going and memory is over its bar, and start as soon as it is not. The newer, narrower words govern that gate; O166 is unchanged for everything else.
Check: drive: drive_memgate

## 2026-12-06 - Set POWER: the ladder's power curve and its retail bars, pre-registered before the first run (RUNGS, O335)
His words (6 Dec 17:5x, chat 506): "inject an edge into real prices at several strengths and read the pass rate off ... i am one small retail trader ... make sure the tests reflect this and are not too strict ... do it right, with tests", under "I trust your recommendations". RETAIL BARS, fixed here before any run on the store: an edge calibrated to a pooled after-cost annual Sharpe of 1.2 goes forward (INCUBATE or PASS) on at least 80% of its 20 seeds; 0.8 on at least 50%; 0.5 and 1.8 are reported with no bar (a retail history cannot see 0.5); each delayed copy of 1.2 (lag 1, 5, 20) must go forward less often than 1.2 itself; noise goes forward on at most 5% of its 100 seeds. A control with any FAULT has its bar withheld, never met. A bar that fails names the gates that held it back and becomes a RUNGS box fixed at that rung's source, test first; never a threshold moved to meet the table (A2, B6: the noise bar is what stops a loosened rung).
How the edge was injected: planted in the prices, each year's real moves shuffled by the seed, never by an instrument that reads ahead. The tool is deleted (PLUMB 1a, 13 Dec); git keeps the detail.
Driven (A7): with the push planted out the calibration refuses the control; with FAIL counted as going forward the noise bar fails; a fixture whose folds years held no trades gave FAULT, now counted on every record line, withholding its bar.
Replaced 13 Dec: PLUMB plants these strengths (1c, 10b). Check: tests/unit/test_lab_ladder_sets.py::test_the_old_power_curve_is_no_set_the_ladder_offers

## 2026-12-07 - The two-windows rung is SCORED: its WEAK is counted on the scorecard like the weather rung's (RUNGS, O314)
Found by #3477's blind review: `lab/verdict.py` kept the declared two-windows rung ("regimes") in `GRADED` but not in `SCORED`, so `gates` left its WEAK to a scorecard that never read it, and a basket with two WEAK soft rungs and a regimes WEAK still answered PASS. Options: (a) leave it uncounted (a rung that holds nothing back unless it FAILs); (b) make its WEAK a hard hold (stricter than every other soft rung, two rules for one kind of rung); (c) chosen: name it in `SCORED`, so `answered` counts its WEAK under MAX_WEAK and promotion's READ asks for it, as the weather rung. No golden number moves. Grading its halves (rungs-regime-graded's other half) waits: `lab/rung_regimes.py` would take its third fix in ten changes, and the churn guard holds it until a failure pattern names the file.
Check: tests/unit/test_lab_verdict.py::test_a_one_window_edge_is_a_weak_the_scorecard_counts_never_one_counted_nowhere

## 2026-12-08 - The backtest's day sells the thirds and trails as the rounds do; the golden re-pinned (MONEY, money-thirds-backtest)
Canon B2: `day.run` now hands `restop.move` what the rounds hand it: the bars before the day (the rounds' saved bars), the room, the day's one list of answers (the order cap) and the session decided on, so a desk holding sells a third at +1R and +2R, its rest's stop raised to the buy price, and its stop trails the chandelier, in the backtest as on paper. As each venue's round does (`bar_rounds._fit`), the day hands restop each venue's lines whose last bar is its session before the day (`day_parts._due`), dated that venue's own session: a line with no bar of that session sells no third on an old close (blind review). Each third's answer goes on the day's morning list (`day_send._answer`), so a third the broker refuses is named that day, as SimCity promises of every order; the rounds do not yet (found, not fixed: `restop.move` does not know the trading day). Three things the wiring met, each fixed at its source: (1) the trail is the high less 3 x ATR(22)/22, a 28-digit figure the pretend broker filled at, so a round trip's kept gross rounded apart from its parts; paper floors a moved stop onto its tick (`placing_parts.moved`), so `restop.chandelier` now floors the trail onto the store's one price grid (`bars_form.PLACES`, a ten-thousandth, downwards: never a looser stop by more than that). (2) SimCity's census pinned `put_stop_back` to the hand-cancelled stop by seed luck: world 7's one such stop drew the one-in-eight "forgotten" branch once the thirds moved its draws. Chosen: a world's first stop cancelled by hand is always put back (if its shares are still held), so every world that loses a stop lives its putting back; one in FORGOTTEN after that is still forgotten, the draws unchanged. (3) The fills replay's tests restated on what the ledger now holds: every buy's stop is raised, so the planted wrong stop is judged against its first (fill less R).
Golden run re-pinned (canon B5, the desk approves, his 22 Nov): the same 310 days; fills 30 to 52, round trips 15 to 31, profit 255.52 to -98.60 pounds, costs 206.88 to 330.23, the market's 783.73 unchanged. Why: the thirds sell 3 of every 9 shares at +1R and +2R and the trail and breakeven stop sell the rest sooner, so each holding is more trades and more fees, and the big winners that paid the fixture's months are cut short (measured outside the tree: the trail alone 40 fills and 193.37; the thirds alone 40 fills and 69.48). The fixture's figure, never evidence of an edge; it says the thirds and trail as built lose on these months, which is the ladder's to judge, not this box's.
Check: tests/unit/test_day.py::test_a_backtest_day_sells_a_third_at_1r_as_the_round_does
## 2026-12-08 - The build's best setup is four FLOW numbers and six working rules, written into the rulebooks (his words, chat 507, O377)
His words (Tue 8 Dec 07:2x, to chat 507): "resolve all the recurring issues we have with the builds and lanes and runners ... design a best in class environment. You must then update the relevant md files to remember this optimal setup and process." Earlier: "fix at root, never patch; avoid doom loops, sprawl and bloat" and "yes to all your recommendations". Found overnight (O357-O376): lanes short of startable cards (2 READY in six lanes, 67 held), slots idle behind one claim, 15 runner restarts in 12 h (7 for notes alone) throwing away a third of the blind reviews, returned PRs waiting 7 and 11 h, 11 holds written by hand, orders lost with seats that fill in an hour.
Options: (a) a new flow document or a runner flow module (refused: pattern 9, and O377's pre-mortem, a second home for the numbers); (b) more rules added to the rulebooks (refused: their caps, A1.7); (c) chosen: the facts in CLAUDE.md ('Who works here': the four FLOW numbers, each an alarm in the runner's hourly outcome; 'A lane session': a returned PR comes first, the commands: `check.py --ship`, its inner loop `--changed`), the how in CANON Part C (an order lives only as an open-orders line; no 'Remains:' part-landing, a box and its claim cut to one session; nothing waits on a person: a wait lives only on its card, no hold by date or by hand, a returned PR never parked, every landed desk/ or lab/ change blind reviewed; exactly four alarms, a fifth replaces one), and two failure patterns given their twins (17: the order lost with its seat; 20: the returned PR and the hand hold). Each line was added to a clause already there (his 07:3x: "Please do not overwrite the md files ... in case we accidentally remove other clauses that are valuable"); no clause was dropped, no cap raised, no guard loosened. Two CANON paragraphs outside Part C (A2 'Not acceptable as fixes', A5 'Fake implementations') were re-wrapped, every word kept, to make the room.
Built checks: the rulebook caps and one home per limit (below); the runner's drive_fastcheck (no brief says 'Remains:'), drive_k1 (a claim narrower than its box's words is not handed out), drive_widen, drive_reviewcarry (a blocked PR goes back with a session). OWED, in O377's build order, runner ops: drive_flow (each of the four breaches planted RED then GREEN, and the keys exactly four), the notes-only restart case of drive_eventrestart, the hand-hold and lost-review drives (O375, O373); and a check that an order is an open-orders line. Until drive_flow is green on the live runner the four numbers are targets read by the coordinator, never a gate.
Check: tests/guards/test_guards.py::test_the_rulebooks_stay_short
Check: tests/guards/test_guards.py::test_each_limit_has_one_home
Check: drive: drive_flow
## 2026-12-08 - Not enough cards: an open box never gains a prose remainder (ops, his 06:4x)
His words (8 Dec 06:4x): "we keep having the issue of not enough cards. Fix this at root"; 07:0x: "fix at root and not patch or workaround ... avoid doom loops and sprawl and bloat." Measured (the runner's ready.json, 06:10): 74 boxes open, 0 READY in all six lanes, 69 named unstartable. PLAN alone calls 40 of them free: the holds live in the runner, where no card changes. Options: (a) a floor on each lane's free boxes in the check: refused, it turns the runner's own tick pull requests red when a lane runs low (pattern 20); (b) every open box's check must fail in the tree: refused, a session cannot tick in its own claim, so every landing would go red; (c) chosen, the part this repository produces: the runner hands a box out only while its check fails and ticks it only when its note says nothing remains, so work written as `Remains:` in a box is no card: once the box's check passes it is neither handed out nor ticked (money-time-gaps, 163 set-aside lines; rungs-faults-not-answers shut since 28 Nov with two boxes after it). The plan holds 82 such remainders today (23 open boxes say one); the count over the whole plan may fall, never rise, so a box may still be unticked with its remainder: what remains is its own box with its own failing check, which is a card. The runner's part is O371: its briefs told sessions to write `Remains:`, which this guard refuses on a new line, and a set-aside box that named its own lane's file waits for a seat instead of being widened.
Driven (A7): `Remains: the measured ramp` planted in the open box data-ibkr-streams: "rise from 82 on main to 83", the planted line named; removed, green (a first draft whose pattern was mistyped stayed green on the plant, and was caught by it). Unticking the ticked money-loss-words (it says Remains:) stays green; a second `Remains:` in a box already saying one is red.
Check: tests/guards/test_ratchets.py::test_the_plans_prose_remainders_never_rise

## 2026-12-08 - CPCV reports stretch consistency, never a probability of overfitting (RUNGS, rungs-cpcv-honest)
The cross-validation rung judges one rule and chooses among none, so its "probability of overfitting" was blind to selection (O314: 52% of noise cells picked as first-rung passes passed it); the luck and deflated rungs already correct for selection (B6). Options: (a) keep the name with a caveat; (b) the same share, lost of chosen, under a new name; (c) chosen: the share of the splits it was chosen in that it also earned in out-of-sample, `Crossed.consistency`, named stretch consistency, so a higher figure reads better, one claim fewer. The pass rule, the splits and every count are unchanged. Golden reasons re-pinned (canon B5, the desk approves, his 22 Nov): the same figure from its other side. The manifest's line for the module (manifest/rungs.toml) still says "probability", outside this claim: it waits for its hub. The purge per split landed in #3428.
Check: tests/unit/test_lab_rung_cpcv.py::test_cpcv_names_stretch_consistency_never_a_probability_of_overfitting
## 2026-12-08 - Each paper fill measured at its own moment: the charges kept (MONEY lane, money-slippage-at-the-fill)
`lab.slippage` sets each fill against the open of the store's five-minute bar holding its first fill time (never the day's close, the bar's close or its middle: each is after the fill). A fill with no kept moment is named and left out.
Read 8 Dec, its report: `gap spread 0.5440% standard error 0.0389% over 196 fills` and `all lines: measured 0.0500% model 0.2829% gap -0.2329%`. Kept, not lowered: paper fills are a simulator's, kinder than a live market's, and a cost lowered on them makes every verdict rosier (canon B4).
Check: tests/unit/test_lab_slippage.py::test_each_fill_is_measured_at_its_own_moment
## 2026-12-08 — the one-card setup (his go)
His words (Tue 8 Dec 18:2x, to chat 507). Chat 507 wrote: 'Item 3 removes the per-card file list, which loosens a guard. That is one of your hard lines, so it needs your own words. Reply "go"'. He replied: "i reply go....but also i need you to go back and review what you have written ... you should be more exacting and precise with the changes. i need the updates to be good enough to allow the setup to build the desk and be ready for trading." Earlier the same day: "Please do not overwrite the md files. Please take the existing contents and update in case we accidentally remove other clauses that are valuable. Please also remember the optimal sizing for the md files."; "if it means doing one card at a time then that is ok, I do not want any more problems."; "fix at root and not patch or workaround. Always avoid doom loops and sprawl and bloat."
Three mechanisms measured on 8 Dec: the file list of a card is a guess made before the work is read, so a correct session stops on it; every lane PR edits the same three documents, so every landing makes every other PR stale; and each fault was met with a seat or a runner change, so the machinery that builds the desk grew faster than the desk.
Options, the ten setups weighed:
(1) today's 12 parallel sessions with a custom train and relay seats: refused, it is what was measured above.
(2) more reviews: refused, a review finds a fault after the tokens are spent and ends in new cards (canon Part C, subtract first); none of the three mechanisms is a missing review.
(3) a /loop per card: refused, it retries a session against the same guessed file list and the same queue (A8: never retry unchanged).
(4) a /goal per lane: refused, a lane-wide goal has no one box and no one check, so nothing says when it is done (failure pattern 3).
(5) direct pushes to main: refused, main refuses them by design; it removes the queue by removing the gate (A1.4, always green).
(6) GitHub's merge queue now: refused for now, it replaces the train but not the cause, PRs that all edit one file still conflict in any queue; to revisit once lane PRs are code-only.
(7) planner-writes-tests: refused, a second session per box and a hand-off between them, when 1 session in 3 lands (Part C: one session takes one box to landed).
(8) builder and reviewer in one session: refused, the review is blind only if it never saw the reasoning (A6 step 6).
(9) one card at a time desk-wide: nothing to collide with, nothing queued, every fault has one cause; slow, and that is accepted ("if it means doing one card at a time then that is ok").
(10) one card per lane with code-only PRs: the lanes' files are walled apart by the manifest and no lane PR touches a shared document, so up to one landing per lane can run side by side without a claim or a stale branch.
**Chosen: 9 as the proof, then 10.** The guards below hold 10's ceiling (one session per lane); the runner runs 9 (one session desk-wide) first, and widens to one per lane on chat 507's order when 9 has landed boxes one after another unattended. The widening is the runner's setting under this ceiling, never a guard change.
The rules, each with what fails on its breach:
- A lane session may change any file its lane owns (`manifest/<lane>.toml`), with no per-card file list: the lane wall, `test_a_lane_changes_only_its_own_files`, which stays. THE LOOSENING his go covers: `test_a_lane_changes_only_what_it_claimed`, `test_an_open_box_names_only_files_its_lane_may_change` and `test_no_file_is_named_by_more_open_boxes_than_its_lane_has_slots` are removed. With one session per lane no two sessions share a lane's files, which is what the claim was for. A box's note still names `files:` and its `check:` (the runner and `test_every_open_box_names_its_check` read them); the list says where the work starts, it is no gate on where it ends.
- A lane's PR holds code and tests only, with a `Ticks:` line in its description; the runner ticks the box when its check passes on main, and alone writes docs/PLAN.md, docs/STATUS.md and docs/SCOREBOARD.md (a tightening). A lane's decisions stay its own to write (docs/DECISIONS.md, docs/lanes/<lane>.md); what it found and did not fix is a line in its PR's description.
- One session per lane, the next box only when the last is on main: BUDGET.json `slots_per_lane` 1 for every lane, never rising against main (a tightening; raising it is loosening a guard, his alone).
- A finding made while building is one line under found, not fixed, never a new card; a new card only for an uncarded requirement or a fault that stops trading: `max_open_plan_boxes` lowered 171 -> 128, main's open boxes at this change (130 when measured that morning), and it only falls (a tightening).
- No standing seats: the runner is the loop; a chat seat answers him and starts one runner session a day, so the runner changes once a day, in one batch. Its check is the runner's (outside this repository): OWED with the runner's matching change, drive_flow's restart alarm at one a day; until then this line is a target, never a gate.
- The rulebooks were edited in place inside their caps, each replaced clause listed word for word in the pull request.
This change lands only after the runner's matching change is live (chat 507 adds the train label): landed first, lane PRs that still tick their own boxes would all be refused.
Check: tests/guards/test_lanes.py::test_a_lane_changes_only_its_own_files
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls
Check: tests/guards/test_guards.py::test_the_rulebooks_stay_short
Check: drive: drive_tickcheck
Check: drive: drive_flow
Driven (A7), the two new guards, each red on its planted violation and green without it. (a) `test_a_lane_pull_request_changes_no_plan_status_or_scoreboard`: one line added to docs/PLAN.md on a branch named lane/money-plant: "the lane branch lane/money-plant changes ['docs/PLAN.md']: the runner alone writes them"; the same for docs/STATUS.md and for docs/SCOREBOARD.md, each named; the same planted line on coord/plant, ops/plant and runner/tick-plant: green; the line removed on lane/money-plant: green. (b) `test_each_lane_runs_one_session`: written first and red on main's own BUDGET.json ("{'money': 10, 'data': 3, 'paper': 2, 'grid': 2, 'rungs': 8, 'runner': 3}"); with every lane at 1, green; money planted at 2: "each lane runs one session, one card at a time (BUDGET.json): {'money': 2}"; rungs planted at 11: "a lane's slots rose against main (main, now): {'rungs': (8, 11)}"; the runner lane's entry deleted: red, the missing lane named; restored: green. The rise is judged before the count, so each of its two refusals was seen. The 4 Dec ruling (three runner sessions) named a removed test as its check; its Check line now names (b), which supersedes it.
Check: tests/guards/test_lanes.py::test_a_lane_pull_request_changes_no_plan_status_or_scoreboard
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session

## His ruling, Wed 9 Dec 07:1x: open up the lanes, raise the ceiling (chat 508, O406)

His words in chat: "Open up lanes to work on these cards" (06:4x), then, asked whether to raise sessions per lane from 1 to 3 and loosen the one-session guard: "Raise ceiling now. Stop stalling". Two guards loosened on his words: (1) `slots_per_lane` 1 -> 3 for MONEY, DATA, PAPER, GRID and RUNGS (the runner lane stays 1); each session holds its own card, and the runner refuses a card whose files meet one in flight (claimfile.IN_FLIGHT, runner c26c133, drive_wipone 12/12). (2) the lab ceiling of phase 3-money-paper 20,000 -> 20,500: lab/ stood at 19,998, so every RUNGS and GRID card adding a block (the ratio rows +41, Faber's figure +55) went red at the train; a deletion PR runs beside it (canon A1.3). Options were: keep one session and 20,000 (lanes idle behind the train, 1 of 12 allowed sessions building at 06:46); raise. Driven (A7): `slots_per_lane` rungs set to 4 fails `test_each_lane_runs_one_session` ("each lane runs one to three sessions"), 3 passes.
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session

## 2026-12-09 — O231's register and the byte ceilings (operator seat, his 4 Dec 11:4x)

His words (Fri 4 Dec 11:4x, O232 (a)): "i agree to all of these recommendations. how can we make sure we act on all? can we add them into code? a gate?" Two guards, both tightening. (1) `tests/guards/test_o231_register.py` lists O231's build-speed items (a) to (i), each beside what carries it: a PLAN box id, a test of this repository, an agreements G-row or a runner drive; a row with none, a PLAN id no box has, or a test no file defines fails. (2) BUDGET.json `max_bytes_per_doc` puts docs/PLAN.md, docs/STATUS.md and docs/DECISIONS.md each under a byte ceiling, set at their size on 9 Dec plus 2%; a document over it fails, and so does a ceiling that rises against main.
Ticked boxes stay in PLAN for now. Options: delete them (82% of PLAN's bytes, 512 boxes), or keep them. Kept: the runner reads an `after:` naming an id no longer in PLAN as unmet (`governor.box_why`: done is the ids ticked in PLAN plus pending), 27 open boxes wait on ticked ids, and `outcome.box_done` reads a deleted box as not done, so its carry rides again (pattern 22). The runner first needs a done list of ticked ids that outlives PLAN. Until then the room is made by cutting a ticked box to its title and note (its id kept).
Driven (A7), each red on its planted violation and green without it: (c) with an empty carrier ("names no box id, test, G-row or drive"); (g) naming `runner-no-such-box` ("is no PLAN box id nor a defined test"); PLAN's ceiling one byte under its size ("over their byte ceilings"); STATUS's ceiling raised one byte against main, in a scratch clone whose main held the ceilings ("byte ceilings rose against main").
Check: tests/guards/test_o231_register.py::test_every_o231_item_names_its_box_or_g_row
Check: tests/guards/test_ratchets.py::test_the_big_documents_stay_under_their_byte_ceilings_and_the_ceilings_only_fall

## Faber's figure on free data: kept to its fixed tolerances, never blocking EPON (coordinator 508, Wed 9 Dec 14:1x; his "I am not the expert. I need you to answer this ... a best in class set of rungs and ladder test")

On the free month-end line Faber's tactical rule meets his compounded return (10.46 vs 10.18, within 0.5) and his drawdown (44.33 vs 42.24, within 3) but not his time invested (62.7-64.5% vs about 70, outside 5): his figure was made on Global Financial Data's paid month-end series. Options: (a) widen the invested tolerance to pass, refused: the tolerances were fixed before any run, and widening one after seeing the miss fakes a reproduction (canon A3, B6); (b) buy the data, refused for now by his ruling, paid data after profit; (c) keep the gate as written, its box open with its wait, and let EPON run on its first reproduction, Connors' double 7 (rungs-epon-first, landed #3888), with Faber's row marked not reproduced so the ladder judges it but promotion never takes it. Chosen: (c). Lifted when the paid series is bought after the desk earns, or a free month-end total-return series to 1901 is found.
Check: tests/unit/test_lab_reproduce.py::test_fabers_figure_is_on_file_word_for_word_and_a_planted_month_line_meets_it

## 2026-12-10 — Only the bottleneck gets work: two outcome numbers, cards only from a red record (his "Yes, build it")
His words, Thu 10 Dec in chat, asked whether seven of his rulings may be replaced: "Yes, build it"; then a token cap, raised 13 Dec. Ten setups were pre-mortemed. Chosen: Theory of Constraints, with outcome-test-first as the card source and "a rule is a check that fails". Replaced: boxes per 24 h as the one number (now FIRST-LIGHT n of 10, A-GATE n of 3); five cards ahead per lane and the runner's card writer; five lanes busy and builders equal to the allowance (now MONEY, PAPER, RUNGS one session each, DATA, GRID, RUNNER stood down at 0); the token line (its figure: 13 Dec); the zoo on the paper account (money-zoo-stands-down, back on at FIRST-LIGHT 10 of 10); growth if justified for the runner. 88 off-path boxes left the plan (git keeps them); their requirements are listed as deferred in PLAN's standing list. If EPON reads under 3 of 3, the next candidates are LEV's run and the transfer study's first-rung passes, taken through every rung, before any TRAWL.
Widened the same day on his question ("we are still building the desk so there will naturally be net new pieces of code"): a card may also name a requirement of his spec the next outcome step needs, or his own words by date, never only a failure; `evidence:` must have one of those forms (driven red with `evidence: XX`).
Driven (A7), each red on its planted mistake and green without it: a model import planted in desk/lines.py ("trading or research code reaches a model: desk\lines.py:385"); money-short-buyback's outcome removed ("open boxes serving neither FIRST-LIGHT nor the A-GATE"); the new zoo box's evidence removed ("new boxes with no `evidence:`"); the ceiling at 40 over 31 open ("stands 9 over the 31 open boxes"); grid at 3 sessions ("a lane runs at most one session"); a promise planted in CANON ("rulebooks keep checks still owed"), which was also red on main's own rulebooks before this change.
Check: tests/guards/test_lanes.py::test_every_open_box_names_its_outcome_and_a_new_one_its_evidence
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session
Check: tests/guards/test_guards.py::test_no_trading_code_calls_a_model
Check: tests/guards/test_guards.py::test_every_rule_names_a_check_that_exists

## 2026-12-10 — The data lane back at one session, for FIRST-LIGHT's data faults only (his "DATA lane back")
His asks, Thu 10 Dec 16:2x in chat, relayed by the coordinator's hand-over line in after-first-light.md: "DATA lane back". With data at 0 no lane could fix a data fault that breaks a paper day (the keeper's stale-line MISSED ran all day, 10 Dec), since DATA alone owns the data-quality code. Options: keep 0 and route data faults to PAPER (its wall refuses the files); 1 for every data card (the off-path work the 10 Dec ruling stood down); 1 for `outcome: fl` cards only. Chosen: the last; a data box still names `outcome: fl` and its red record like any other.
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session

## 2026-12-10 — Nothing waits on him but his hard lines (his "you must run unattended")
His words, Thu 10 Dec ~16:40: "remove this requirement. i am not the expert. i cannot attend 24x7. you must run unattended." A `waits: operator` stands only beside its hard line (going-live, credentials, spend, delete, loosen), in a note, a PLAN line or an open STATUS request; desk/ and lab/ lines asking him to act with no hard line stay at most 5 (carded: paper-alerts-say-what-was-done). paper-supervisor-windows waits on credentials; four waits lifted; R-DATA-59 to DATA. Driven (A7): 6 real waits red; a planted bare `waits: operator;` red in both; a planted ask red at 6 (first missed after an escaped newline, fixed); one naming a password green.
Check: tests/guards/test_waits.py::test_a_wait_on_him_names_his_hard_line
Check: tests/guards/test_waits.py::test_the_desk_and_the_lab_never_ask_him_to_act
Check: tests/guards/test_lanes.py::test_the_books_notes_can_be_handed_out

## 2026-12-10 — A card names only files its lane may change, before a session is spent (4-week review; his "convert these rules ... to code, to gates")
His words, Thu 10 Dec ~16:40: "we must convert these rules/checks/lessons to code, to gates, to goals, to loops, to whatever is required to never forget that lesson". The 4-week review measured 147 of 174 lane runs with no pull request, 3-10 Dec, ending BLOCKED on a file outside the lane (pattern 21): the lane wall refused the change only after the session was spent. Now an open box naming a file its lane does not own fails on main, before it is handed out; a file not yet made is allowed only where the box, or the box it comes after, names its lane's manifest file. Options weighed: a runner refusal at hand-out (a second home for the wall's list) or this guard reading the same `_owned` as the wall (chosen, one home).
Driven (A7): `desk/book.py` (MONEY's) planted in paper-check-reads-conformance-orders-as-its-own's files: "paper: paper-check-reads-conformance-orders-as-its-own names desk/book.py"; green without it.
Check: tests/guards/test_lanes.py::test_every_open_box_names_only_files_its_lane_may_change

## 2026-12-10 — The zoo stood down sends him signals; the boot-supervisor box removed
His words, Thu 10 Dec 17:2x: "The zoo stands down ... i need zoo to send me manual signals"; and "you must run unattended". Carded money-zoo-signals-to-him, folded 11 Dec into rungs-hand-zoo-all-lines (his hand signals, every zoo line). Paid for by removing paper-supervisor-windows (an administrator console): runner and watchdog already start at boot.
Check: tests/guards/test_waits.py::test_a_wait_on_him_names_his_hard_line

## 2026-12-10 — The 4-week review lands as checks, never notes (his "mechanically never forget")
His words, Thu 10 Dec: "For each listed item, provide elite desk recommendations, that have already been pre-mortemed, to mitigate each item via updating code, gates, goals, loops, or whatever is required to mechanically never forget." The review (26 issues, 12 Nov-10 Dec) found six earlier reviews ended as notes and fifteen recommendations were made three to seven times each (R11). So this review's rulebook edits land with three tightened guards, each a check that fails; nothing is loosened. (a) A BUDGET.json number higher than main's needs, in the same change, a DECISIONS line quoting his words that names its key (R26: lab/'s ceiling rose nine times; sessions one to three and back in a day). (b) The rulebooks carry no check still owed in any case: the old match saw capitals only, and five lower-case promises stood in CANON and FAILURE_PATTERNS (R11); each is now a named check or a *Debt:*. (c) STATUS and SCOREBOARD open with FIRST-LIGHT and the A-GATE and where each is read (R21: STATUS opened "Last updated: 14 November 2026 ... Five lanes"). CANON Part C and CLAUDE.md now say what the runner does (restarts one an hour and four a day, `drive_restart`; the card-writer session, `drive_cardsupply`; an alarm starts a session) instead of what it no longer does.
Driven (A7), each red on its mistake and green without it: (a) `slots_per_lane.grid` planted 0 -> 1: "BUDGET.json limits rose against main with no quote of his: ['slots_per_lane:grid']"; green with a planted 'His words ... grid' line; green on the clean tree. (b) on main's own rulebooks before the edit: "rulebooks keep checks still owed ...: {'CANON.md': [175], 'docs/FAILURE_PATTERNS.md': [57, 103, 155, 204]}". (c) on main's STATUS and SCOREBOARD before the edit: "documents not opening with the outcome numbers: {'docs/STATUS.md': ['FIRST-LIGHT', 'A-GATE', ...]}".
Check: tests/guards/test_ratchets.py::test_a_budget_limit_rises_only_beside_his_quoted_words
Check: tests/guards/test_guards.py::test_every_rule_names_a_check_that_exists
Check: tests/guards/test_guards.py::test_status_and_scoreboard_open_with_the_two_outcome_numbers
(d) Every open box names `evidence:` and its id starts with its book's lane: red on main's PLAN (seven MONEY boxes with none, filled from their own text) and on a planted paper- id in MONEY's book.
Check: tests/guards/test_lanes.py::test_every_open_box_names_its_outcome_and_a_new_one_its_evidence

## 2026-12-11 — No trade on a line is THIN; no trade anywhere stays FAULT (RUNGS; his "Yes, unless never trades")
Asked: no trades on a line, THIN or FAULT (ruling #112, 13 Nov: FAULT)? He chose the middle: THIN per line, FAULT when the rule trades on no line.
Check: gate: rungs-no-trade-is-thin

## 2026-12-11 — Every new debt names its actor (his "every old failure")
Driven (A7): "*Debt:* a planted hole nobody acts on." in pattern 27: 19 unnamed became 20, red; naming paper-zoo-stop-is-the-zoos-own, green. 19 name none on 11 Dec.
Check: tests/guards/test_ratchets.py::test_debts_that_name_no_card_or_check_never_rise

## 2026-12-11 — The root blockers carded; the open-box ceiling rises beside his words (seat #853)
His words, Fri 11 Dec 2026 11:5x in chat: "as a rule, raise it when it is justified. in this case it is correctly justified to raise. remember this. if a card is justified and enables us to reach our goals and north star then always add." max_open_plan_boxes 23 -> 33 (32 open once main's new boxes merged, one of the slack; 32 itself is a figure another guarded file holds), for the root blockers he called "top priority" (11:47). Ten boxes: data-hover-gateway-down-red (row 15), money-loss-carries-its-date (11), money-simcity-gap-reads-types (18), money-gap-owed-named (19), money-faults-after-part-fill (17), money-halt-one-lock (29), paper-one-uncovered-sum (12), paper-gateway-answer-table (16), rungs-basket-one-calendar (20), rungs-trials-register-streamed (28). Boxes say "root-blocker row n": an RB id reads as an unknown spec id to test_every_id_the_plan_names_is_known. Rows 30, 31, 33, 37 are no lane's files (hooks, tests/guards): coordinator orders. Rows 12 and 16 go to PAPER, 20 and 28 to RUNGS, 29 to MONEY: the lanes that own the files. The ceiling test now lets the ceiling rise only beside such a line. Driven (A7): ceiling 31 with no quote, both ceiling tests red; with this line, green.
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls

## 2026-12-11 — His four recommendations: OPS-11 and TST-11 now, STR-05 and REG-02 after FIRST-LIGHT
His words, Fri 11 Dec 11:47: "yes, take all four recommendations". OPS-11: a secret scan in the check, every tracked file, one line at a time, naming file, line and kind, never the secret. No lane owns tests/guards, so this seat built it. Driven (A7): a private key and AWS, GitHub, model, Slack, Telegram and Google keys planted in README.md, red naming 7 lines; removed, green. TST-11: standing, met by the duplicate-body and unused-definition ratchets. STR-05 and REG-02 return after FIRST-LIGHT 10 of 10, not the A-GATE.
Check: tests/guards/test_guards.py::test_no_secret_is_committed

## 2026-12-17 — Plan-only changes run only their docs' unit readers (his words)
His words, Thu 17 Dec: "Plan-only changes skip the unit tests on GitHub, guarded so no unit test reads the docs." Main runs all.
Check: tests/guards/test_workflow.py::test_a_changed_doc_runs_every_unit_test_that_reads_it

## 2026-12-11 — The runner restarts as soon as new code is swept green (his "Drop the daily cap")
His words, Fri 11 Dec, to seat #859: "Drop the daily cap", then "why keep the once-an-hour spacing? i told you to chain work to avoid any unecessary pauses." Why: in the build-out each runner fix waited for midnight once four restarts were spent (11 Dec, the hourly rebuild 4ce603c). Kept, none of them a time: a restart only onto new code whose full sweep is green, never twice onto one commit, never with a step half done. Built in the runner by #858, rounds.refuse_restart.
Check: drive: drive_restart

## 2026-12-12 — Seven carding notes of 11 and 12 Dec, in one
His words, Fri 11 Dec 11:5x: "as a rule, raise it when it is justified"; 16:5x, to "I'd do 1-3 first" (the ladder's speed cards): "yes"; 17:4x: "elite desk recommendations to fix in code, in gates, in goals, in loops". Each raised max_open_plan_boxes for a red record (eight on 11 Dec; the ceiling is 20 since 17 Dec); and, 12 Dec, 19 -> 23: two ladder cards read as "plainly over one session" cut in three each.
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls

## 2026-12-12 — the lab's room rises, and the Monte Carlo rung stays
His words, Sat 12 Dec 2026 08:4x, of lab/ standing 10 lines under its 20,500: "increase the limit." lab_lines 20,500 -> 22,500 in
3-money-paper: room for the Monte Carlo rung, EPON's speed cards and his ladder review's outcome. Of the card that would have
deleted `lab/montecarlo.py` to make that room: "do not remove the monte carlo testing rungs". rungs-delete-montecarlo is cut unbuilt.
Check: tests/guards/test_guards.py::test_the_tree_is_inside_this_phases_ceiling, tests/unit/test_lab_montecarlo.py::test_the_command_resamples_each_cell_once_and_again_only_a_changed_one

## 2026-12-12 — The ladder is five checks and a paper trial, judged on a rule's pooled book
His words, Sat 12 Dec 2026, asked to replace today's ladder with the five checks and a paper trial: "Yes, five checks"; of speed: "10x the speed of the ladder testing".
Frozen before EPON's third pass publishes; its 11 Dec table had been read, so the bars come from planted worlds. A rule's lines are one book, marked daily, after costs:
1. Costs: the edge holds at twice the stated costs.
2. Luck: its mean day at least 3.16 standard errors above nothing, or the figure that leaves a 5% chance over every rule ever tried, if higher.
3. The last five whole years: together above nothing, none 2 or more standard errors below (B6's worst fold).
4. The market: 2 standard errors beyond its share of the market's moves, and beyond its own lines held equally (they are survivors).
5. Survival: the named crashes cost at most 20% of its capital (his 16 Nov); Monte Carlo's 95th-percentile worst fall over ten years at most AG-05's 15% of the account, for a book of five lines in a fifth of it. It may trade no larger than that.
PASS is all five. PAPER TRIAL is all five with luck from 2 to its bar: small, never counted until thirty effective paper trades are net positive and he says yes (easing 3). A weather is named before judging. Every other rung is information; a fault, too few trades, a re-run that differs and a yearly Sharpe above 2 never pass.
Measured, 100 worlds a point, 25 (15) years, all but the crashes: a yearly Sharpe of 1 passes 95% (72%); 0.7 reaches the trial or better 62% (36%); 0.5 under 2%; none 0%. Options: today's ladder (none can pass); seven gates (overlap).
Replaces PLUMB LINE v2's rule over the rungs. Later: Monte Carlo on the passed rules together.
Check: gate: rungs-five-checks
## 2026-12-12 — An intraday trade pays its line's own quoted spread; a daily one pays what it pays now
His words, Sat 12 Dec: "we must test strategies that require 1min, 5min, 10m, 15m 30m data for scalping strategies"; Fri 11 Dec 11:5x: "if a card is justified and enables us to reach our goals and north star then always add": max_open_plan_boxes 22 -> 27, five cards.
Why: every leg is charged 0.11% half spread and 0.11% slippage, so a US round trip costs 0.52% and check 1 asks twice that. Options: (a) keep it: no rule made and closed in a day can pass, whatever it earns; (b) lower it for all on the paper fills: refused, a simulator's fills are kind (8 Dec); (c) chosen: an intraday trade pays the half spread IBKR QUOTED for that line, and as much again for slippage, still doubled by check 1.
Measured 12 Dec, 13 weeks from March 2021 to now, five-minute mean bid and ask, the dearer of the widest week and the first half hours, each its nine-in-ten figure, a leg: AAPL 0.0112%, MSFT 0.0207%, TSLA 0.0358%, MU 0.0359%, NVDA 0.0402%, AMD 0.0449%, ISF 0.0484%. A round trip becomes 0.12% to 0.30%. MSTR (0.37%) is dearer than the daily charge and is left out.
Risk: verdicts of intraday rules get rosier; a five-minute mean hides a spike, and a live fill may slip more than it. So the dearest figure is used, never the median, and a line unmeasured is refused. The paper trial's fills are set against it before any real use.
Check: gate: money-quoted-spread-intraday

## 2026-12-12 — The full grid runs on every ticker, each setting under three stops
His words, 12 Dec: "put three tests on all of the full grid backtests, not just leveraged tickers, all tickers" and "i also want to focus on the full grid back test (backtest 123456) to then highlight potential winners into ladder testing". `max_open_plan_boxes` 23 to 28 for its four cards (the stops, every ticker, every timeframe, his six missing strategies) (11 Dec: a justified card that serves the goals is added, the ceiling raised in the same change).
The three are his own of 29 Nov, already built as blocks (`lab/block_stops.py`): fixed, support trail, ATR ratchet; a setting's own exit stays beside them as the fourth. A setting is judged on all its tickers pooled, never on its best one: among millions of tries the best single ticker is luck.
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls

## 2026-12-12 — His ten video strategies, for L5 after EPON
His words, 12 Dec: "add all 10 cards and run them through L5 when you are happy to do this. probably after epon.": max_open_plan_boxes 22 -> 28, five cards (`rungs-ten-*`) for the ten rules, the video's own settings, long only, one set of their own.
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls

## 2026-12-12 — The stalls of 11 and 12 December, cut into ten-minute cards
His words, 12 Dec: "I need all previous blockers and issues to be mitigated. we need to build and land all remaining cards and we need to have card duration times below 10 minutes.": max_open_plan_boxes 27 -> 31, each stall and each card set aside as too big cut to one concern. The shuffled search is information, never a gate.
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls
## 2026-12-12 — Six rulings changed on his yes
His words, 12 Dec, to seat #883's list: "yes to all your rulings recommendations." The bottleneck gets work first, not only: stall causes, written cards, then the put-off requirements. Fresh prices: traded lines and the ladder's first. A seat hands over later (`relay.py`). No closing paste box. His hours are no build rule. No Fable for reviews. A session ends at its push; a red check is its lane's next session ("you are the expert. i trust your recommendations").
Check: drive: drive_relay, drive_handoff

## 2026-12-13 — RUNGS: a basket's folds read the one pooled daily book
Not each line's own marks: one book, as the retail rung reads it (LAD-01). No threshold moves. Fixture basket: WEAK 2022 stays; mean day -0.48 to -0.46, history 8.71 to 8.74. Check: `test_a_baskets_folds_are_read_from_the_one_pooled_daily_book`.

## 2026-12-13 — Every lane has cards ahead of it: the ceiling counts what a lane may start, five a lane
His words, Sun 13 Dec, typed to seat #885 on "Are cards written ahead for each lane?": "this is urgent now. we keep having this issue" and "fix in code, in gates, in goals, in loops"; on the saved cards: "write them up in the correct format so they can be implemented". max_open_plan_boxes 21 -> 25, five for each of the five lanes that run, with five saved cards.
His words, 17 Dec: "raise the limit to 30": max_open_plan_boxes 20 -> 30.
His words, 17 Dec: "list everything these top firms do and card each one", "yes card the shadow run too": max_open_plan_boxes 30 -> 38.
Why: the ceiling counted goals and cards waiting for a date (11 of 20) and stood within two of the count, so five lanes shared two places and GRID and PAPER stood idle. Options: (a) raise it card by card, as on 11, 12 and 13 Dec; (b) count only what a lane may start, at most five a lane: chosen. A card still needs its outcome and its evidence.
Merged here, each beside his 11 Dec "if a card is justified and enables us to reach our goals and north star then always add": the rises of 12 and 13 Dec for the set-of-ten, audit and desk cards, and one refusal for every buy.
Driven (A7): a ceiling of 26 is red; a card given `waits:` takes no place; 26 cards a lane may start are red.
His words, 17 Dec: "card all of these enhancements so we do not forget" and "please do not forget to card all of them to land ultimately in code, in gates, in goals, in loops": max_open_plan_boxes 27 -> 39, twelve cards (the methods the ladder lacks, two intraday strategies, the register of all 28 and the two the new ladder does not tell); 22 ticked DATA boxes cut for their room.
Check: tests/guards/test_ratchets.py::test_open_boxes_stay_under_their_ceiling_and_the_ceiling_only_falls

## 2026-12-13 — No third patch
His words: "fix at root not patch". A third fix to a file in two days shortens it, or its replacement is carded.
Check: tests/guards/test_churn.py::test_a_third_fix_makes_its_file_shorter_or_its_replacement_is_carded

## 2026-12-13 — A new ladder, built one rung at a time on planted worlds, replaces EPON's pass
His words, 13 Dec: "stop epon now. fix the L5 rungs now"; "build a best in class ladder test for a single person small retail quant desk. give me strategies to use"; "Build a ladder test that works. Build it one rung at a time so we can test each run very well. Or, use a simulator to test it. Do it right and do it properly."; "I need all previous blockers and issues to be mitigated"; "can we ensure that any L5 test can stop and resume from where it left off and not have to start again?".
Why: measured 13 Dec, survival refused a true yearly Sharpe of 3 (worst fall 28.5%), the checks judged three different books, and no test ran the five on a known answer. Options, an independent review's scores of ten:

| setup | score | setup | score |
|---|---|---|---|
| 1 repair L5, rerun 39,300 cells | 5.0 | 6 zipline or backtrader | 3.0 |
| **2 small calibrated ladder: chosen** | **8.5** | 7 vectorbt as a cross-check | 5.5 |
| 3 walk-forward only | 4.5 | 8 wide share ranking | 3.5 |
| 4 published premia, then paper | 7.0 | 9 forward paper only | 4.0 |
| 5 LEAN | 3.5 | 10 random-rule tournament | 5.0 |

2 beats 4: it tells a broken sum from a weak strategy. Decided:
1. EPON's pass is not restarted. The simulator comes first, then a rung a card, none begun before the last is ticked, its rates fixed before it is written. No real set is judged until every planted world is right in the final table.
Check: gate: rungs-judge-answer-table
2. All five checks read one daily account book; luck's error is widened, never narrowed, for linked days.
Check: gate: grid-judge-one-daily-book
3. The 15% and 20% limits stay. Survival is asked at the size the desk would trade: the largest whose fall stays inside 15%, the average gain halved first, earning at least 1% of the account a year. No smaller size rescues a crash failure. The size goes with the pass; paper trades no larger (the 12 Dec record: "It may trade no larger than that"). This reads check 5 anew: the operator was told 13 Dec, and an objection stops it.
Check: gate: rungs-judge-survival
4. No new grade. The 12 Dec paper trial stands as ruled; only full marks count for the A-GATE. Before a pass a listed strategy is on paper only as canon B6's one-share machinery test.
Check: gate: grid-judge-eight-closed-list
5. One answer is kept a rung, so a stopped pass resumes.
Check: gate: rungs-judge-whole-ladder
6. Its name is PLUMB, after the plumb line that shows whether a wall is true. His words, 13 Dec: "Will the new ladder test include backtesting , walk forward testing and Monte Carlo?" All three: the daily book is the backtest, survival is the Monte Carlo, and walk-forward, which the plan lacked, is a rung of its own after years.
7. Both desks' ladder faults, 196 rows read 13 Dec, are 76 by cause, each owed a test: `test_every_past_fault_of_a_ladder_test_is_named_by_a_test_of_the_step_that_catches_it`.
Check: gate: rungs-judge-walk-forward

## 2026-12-17 — The week rationed by the day; GRID stood down; guards on every core (the Thursday review)
His words, Thu 17 Dec in chat: "revert to the default token use profile, where we add caps for mon/tues/weds to ensure we do not run out of tokens too soon", then "YES TO ALL. I trust your recommendations." Last week: weekend 47 points, Mon-Wed 17, 100% by Wed 23:50. Options: one line to Monday (ran out), an even line, day caps (chosen): 80, 86, 92, 96% at Mon-Thu 08:00, 97% at the reset; replaces 13 Dec's 90% and 15 Dec's 98%.
Check: drive: drive_ration
GRID 0 that morning; open-box ceiling 25 -> 20. RUNGS 1 from 12 Dec (#5030).
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session
His words, Thu 17 Dec 14:45: "GRID back to one session after PLUMB 12b, for the eight strategies and the trawl fix." slots_per_lane grid 0 -> 1. Then: "can we allow all lanes to be open to work at best speed?" GRID runs now; the eight before 12a, which needs them (after 12b, a loop). Options: now, after 12b, 0.
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session
His words, Sat 19 Dec 10:56: "give RUNGS a third slot until the ladder runs" (O532). slots_per_lane rungs 2 -> 3; rungs returns to 2 once job-ladder first runs lab.judge.
Check: tests/guards/test_lanes.py::test_each_lane_runs_one_session
The fast check runs its guards on every core: near a minute to 25 s.
Check: tests/guards/test_workflow.py::test_the_fast_check_runs_its_guards_on_every_core

## 13 and 14 Dec - lab/'s ceiling rises for PLUMB, the new ladder: 22,500 to 24,000, then 25,200 (#899; runner seat #897)
His words, Sun 13 Dec 21:20, told that 472 lines were left and would not hold the whole ladder: "If plumb needs more lines then this is ok". They cover `lab_lines` for PLUMB alone; the second rise is made on those same words, not on new ones.
14 Dec 20:30: lab/ held 23,996, so no PLUMB card could land. Options: delete the old ladder first (lab/promotion.py still read its held-out rung); raise (chosen); more (refused). The old modules go as PLUMB's rungs replace them, and the ceiling falls with them.
Check: tests/guards/test_ratchets.py::test_a_budget_limit_rises_only_beside_his_quoted_words

## 2026-12-15 - The survival rung names a size
Options: name the size (chosen).
Check: tests/unit/test_lab_judge.py::test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on
## 2026-12-15 - lab/'s ceiling rises for the build-out: 25,200 to 27,000 (#902)
His words, Tue 15 Dec ~08:50 in chat: "we keep agreeing to increase it during this time of build-out. in this period of development, i agree to these increases, so keep increasing it as necessary. increase now to 27,000." They cover `lab_lines` for PLUMB and the build-out, and later rises while it lasts; each is still recorded here with his words. Options: raise (chosen, his word).
Check: tests/guards/test_ratchets.py::test_a_budget_limit_rises_only_beside_his_quoted_words
- His words, Fri 18 Dec 08:4x: "yes to a second RUNGS session for cards 3 and 5". slots_per_lane rungs 2, files apart from cards 1 and 2; back to 1 once both land. Check: test_each_lane_runs_one_session.

## 2026-12-18 - Deep SimCity re-runs by day after its fix; a stale record is not DESK DOWN
His words, Fri 18 Dec 08:24: "elite desk recommendations ? if it means we can build the desk sooner then yes. yes to all your root fixes register recommendations."
(a) Once a fix to its watched files lands on main, a red deep SimCity run starts again by day: BELOW_NORMAL, 01:30-23:00 UK, never in the London 08:00-08:30 or US 14:30-15:00 opens; one run per fix; a green run ends them; the night run unchanged (runner 5f2bb41, canon A3).
Check: drive: drive_deepbyday
(b) The stop gate and pages tell trading stopped (a halt, the kill switch, a failed desk-day or conformance run: DESK DOWN) from a stale control record (pre-flight NOT READY, no halt: paged and its lane's session started, never DESK DOWN).
Check: drive: drive_stalecontrol
- 18 Dec, His words: "re-measure the marks on the full seven-rung ladder, using planted markets only, before any real price is seen ... i agree" (O460: card 4 re-measured, three corrections; no edge 0 of 200); "raise the cap to 50" (max_open_plan_boxes 50, AHEAD 10 a lane; restored after a card PR cut it to 39; 12:05 "yes to the guard lock": test_ratchets floor); "let us fix this and be faithful to the strategy logic" and, of the index filter, "i agree" (the five trade their published rules whole: no stop, thirds, trail or index gate of the desk's; the gate and kill switches stand). Check: test_lab_judge_rates, test_ratchets, test_orders.
- His words, Fri 18 Dec 18:56:59: "yes: MONEY and PAPER get 2 slots". slots_per_lane money 2, paper 2. Check: test_each_lane_runs_one_session.

## 2026-12-19 - Never wait on a timer or a human: the 7 design updates (O523) and the audit-halt carve-out (O521)
His words, Sat 19 Dec ~10:0x UK, to #929: "can we review how we avoid having to wait for things to finish? can we chain and gate everything? how would a top desk track and monitor work to observe stalls?" and, of the RUNGS deadlock, "elite desk recommendations to fix in code, in gates, in goals, in loops, in whatever form necessary so we do not forget." Then ~10:1x: "Chain on events, not timers ... yes i agree." / "Every gate has a key.....yes i agree." / "Never sit idle waiting....yes i agree." / "How top desks watch for stalls ... YES TO ALL. I trust your recommendations. Be thorough. Do it so well that the operator is genuinely impressed" / "How we stop waiting for things to finish....YES TO ALL." and, of the card template, "the card always has a certain status advertised so that it is read easily and quickly. so when the runner sweeps all cards, it will take seconds to do this."
In force (each a drive red then green, a blind review; R24): (1) one work graph derived each tick (state/workgraph.json), nothing hand-kept. (2) Every gate has a machine key; a human exit only for his hard lines (going live, the live port, credentials, spending, deleting data, loosening a guard), named as his; any other wait with no machine exit is DEADLOCK at once; a key's owner is never the waiter; a row edit is a key event; a hold lifted and re-set over twice in an hour is a FLAP. (3) A finish wakes its dependents within 60 s, never at the next timed pass. (4) A builder stacks its next disjoint card on the open PR, and the train takes the next batch speculatively while the last batch's check runs (a batch still merges only on a green check of what merges). (5) The hourly leads with the 5 oldest waiting nodes; a node over its stage's p85 age is a STALL with one owner and an escalation. (6) An hourly flow page for him. (7) The card line stays its SPEC; its STATUS is state/cards/<id>.json and the index state/cards.json, written only by the runner, never by hand.
O521, #929's ruling under his Sat 19 Dec ~09:3x "focus on ... (2) the cards to allow plumb to start": a lane halted by the daily audit builds ONLY the card naming its halt's own root-blocker row, within the halted files; its build check shows no frozen-rate sample count falls (200, 20, the full walk-forward); the full check is green; a blind review is mandatory; every other card stays halted; the halt lifts only on the audit's own clean re-read, never by hand.
Sat 19 Dec ~10:5x, chat seat #946 ruling: the ladder and grid-held holds listed rungs-judge-held-out-rung-removed and rungs-judge-held-out-rung-out-of-the-ladder, cut unticked by the tick PR #5658 (17 Dec). Both change the retired lab.ladder engine (O495), so they are removed from the lifts. PLUMB's readiness is gated by the lab.judge ids alone; nothing on lab.judge loosened. rungs-judge-long-history, real unbuilt work, is re-carded (row 255).
Check: drive: drive_stackchain
Check: gate: rungs-judge-rates-on-their-full-samples
Open debt: the other drives (R24) are not yet built.

His words, 20 Dec 2026: "raise to 30,000 lines in this time of development." (O584, BUDGET.json lab_lines 27,000 -> 30,000)

## 2026-12-21 - A paper trial by a strategy's own merit gets a one-share ticket (RB-382)
His words, 21 Dec 2026, typed to the runner seat #987: "yes, loosen the luck rung to the per-strategy mark with a paper trial tier, as in RB-382". RB-382's terms: a strategy whose luck figure clears its own mark (3.16) and fails only the mark raised by how many rules were tried trades one share a line, a machinery test like the zoo, never one survival or the walk refused.
Options: every PAPER TRIAL (from a figure of 2, the walk's and survival's near misses with it), or luck's alone from its own mark. The second is what he approved. No mark or verdict moves; a trial is no graduate and counts for no A-GATE. A pass and a trial alike now need an answer of the ladder as it is, counted, and neither gets a ticket under a halt or a NO-GO pre-flight.
Check: tests/unit/test_lab_judge_trial.py::test_any_other_answer_gets_no_ticket

## 2026-12-21 - A judged strategy's ticket goes down the desk's own order path (RB-388)
His words, 21 Dec 2026, typed to the runner seat #987: "i expect a list of strategies that i can paper trade by tomorrow morning". Options: a new sender (a second road to the broker, refused), the desk's own side at its full size, or the incubation's side and limits (two lines open, 250 pounds each). The third is built, one share a line even for a pass; the desk buys the London twin of each US fund, on lines it trades already. The 1% liquidity limit, asked until now only when a buy was sized, is asked of every trading round's buy at the gate.
Check: tests/unit/test_tickets_door.py::test_a_ticket_reaches_the_paper_account_whole_as_one_share_under_its_stop
## 2026-12-21 - The size limits rise by the need: desk/ 30,700 to 32,301, lab/ 30,000 to 31,928, a file 800 to 876
His words, Mon 21 Dec 2026, typed to chat seat #992: "whilst we are in this phase of development you can relax all file limits with justified reasons and rationale." They cover size only: `product_lines` and `lab_lines` for `3-money-paper`, and `max_lines_per_file`. Beside them, Thu 17 Dec 2026: "if it is justified you can auto-increase the limit."; Sun 20 Dec 2026: "grow this if necessary. we are still in development phase."; Mon 21 Dec 2026: "drain all the cards".
Measured (main 729590b0, overlaps counted once, not rounded): desk/ 30,687 + 614 in unmerged branches; lab/ 28,541 + 1,974; the longest file on them 876 (`tests/unit/test_command.py`, RB-352's).
Allowance, not measured, on the same words of 21 Dec, "you can relax all file limits with justified reasons and rationale": lab/ 413, what is left of the 700 estimated for the nine frozen strategies once `desk/search-door`'s 287 are counted; and 1,000 each for the next ranked cards. desk/: RB-366a, RB-366b with L1181 and EMG-06, RB-364 with L1713, RB-210, RB-396, REG-04, FIL-01 with STR-01 and STR-04, BIC-08, L151, RB-206, tenet 214 with RB-249, STP-05 with STP-06 and L2990, tenet 110, MIG-02 to 05 with BIC-09. lab/: older prices (K4), extra funds' prices (K5), L2814, the regime label (REG-02, 08, 09, tenet 078), BIC-10, RB-372, RB-240, the universe (UNI-01, tenets 143, 144, 424).
Unused allowance comes back out: when the listed cards have landed, the limits fall to what the tree then holds.
Options: delete first (holds finished work); raise by the need (chosen); no limit (refused). The 50-line function limit stays.
Check: tests/guards/test_guards.py::test_the_tree_is_inside_this_phases_ceiling
Check: tests/guards/test_ratchets.py::test_a_budget_limit_rises_only_beside_his_quoted_words
## 2026-12-21 - The best five of each market weather go on paper trial (RB-384)
His words, 21 Dec 2026, typed to the runner seat #987: "yes, build RB-384, five per regime into the paper trial." RB-384's terms: ranked by each one's own luck figure, one share a line, even when luck is under its mark; survival, crash and costs never waived; planted no-edge strategies stay 0 of 200.
Measured on seeds 200-399: with those three stops alone, no strategy of no skill gets in (0 of 200), but 145 of 200 that only ride the market do. With the market rung a fourth stop, 0 of 200 of each. Options: the three as written, which breaks his 0 of 200, or the fourth beside them, which lets in fewer than his words allow. The second is built: stricter than the row. The runner seat reports he was told, and that he typed at 20:27 UTC the same day: "week reset: open all lanes at the runner's normal cap, use Fable for design and review, pace three days, plan as in RB-391", whose plan names the top five.
The weather is `lab.weather.trend`, up or down, the one layer the desk's verdicts read. No place is filled for its own sake, and a figure at or under nothing takes none.
Check: tests/unit/test_lab_judge_top.py::test_a_planted_strategy_that_only_rides_the_market_is_kept_out_by_the_market_rung

## 2026-12-21 - A ticket reads fresh prices (RB-389)
`ladder.END` is frozen on purpose (#198). Options: move it (uncounted trials); a ticket alone reads on: built.
Check: tests/unit/test_lab_judge_fresh.py::test_the_ticket_reads_on_the_board_stays_frozen

## 2026-12-22 - The board's book trades when the rule does, and trims drift only past a published band (RB-457)
Written before the code, and before any figure was read on the changed book. Until now the book bought and sold every line back to its share of the account at every close, paying a fee for each penny of drift.
The rule: a line trades at the close its strategy's own ask of it changes (at its market's next sitting if shut). Between changes it trades only when its part of the account is away from its ask by more than 5 points of the account, or a quarter of the ask, whichever is less; then once, back to the ask. A line that asks nothing is sold whole. When a change cannot be paid for because other lines have grown, the whole account goes back to its asks, as before. One rule for every strategy, simply holding, planted markets, doubled costs and the tenth-size probe, in dollars and in pounds.
Source: Larry Swedroe's 5/25 rule, "Think, Act, and Invest Like Warren Buffett": "greater than either an absolute 5 or 25 percent of the original target allocation, whichever is less". SECOND-HAND: read in Ben Carlson's post of 29 March 2014 (awealthofcommonsense.com/2014/03/larry-swedroe-525-rebalancing-rule), not in the book. Beside it, opened: Jaconetti, Kinniry and Zilbering of Vanguard, "Best Practices for Portfolio Rebalancing" (aaii.com): 5% thresholds, watched once or twice a year, are a reasonable balance of risk and cost, and no threshold is best. Both watch less often than daily; the book looks at every close, which trims more, never less.
Not a tuned number: both figures are the author's, no other band was tried, and no strategy's result chose it or was looked at. It is never moved to help a pass.
Options: 5 points alone (a tenth-size line could grow by half untrimmed, and the probe's would never trim); 5/25 (chosen, it fits lines of every size); trimming to the band's edge (more small fees, not the source's rule).
With it, idle money earns the cash fund's gain on no more than the account truly has idle, since a line may now stand over its ask.
Check: tests/unit/test_lab_judge_book.py::test_a_small_drift_is_never_traded_and_one_past_the_band_is_trimmed_once
Check: tests/unit/test_lab_judge_book.py::test_simply_holding_is_banded_as_any_strategy_in_dollars_and_in_pounds
