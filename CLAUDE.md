@CANON.md
# KESTREL2 — the facts a session needs

The canon above is HOW work is done; this file is WHAT this desk is. Both are capped by
`BUDGET.json` (`test_the_rulebooks_stay_short`): a new line replaces one, or becomes a check.

## The north star, and the one number

**Every requirement lives in `docs/NORTH_STAR.md` and nowhere else** (`test_no_requirement_list_lives_outside_the_book`): read
the part above its map. FIRST-LIGHT (the machine runs) → A-GATE (its line G2: six criteria and his signature) → £100/day → £1,000/day.
Urgency is spent on scope, never on how well the remaining thing is measured.
**Progress is two numbers: FIRST-LIGHT, live paper days counted of 10 (`desk/streak.py`), and
the A-GATE's criteria met, of 6** (`lab.feasibility`), the week's tokens against
its line beneath. Boxes, cards, commits, sessions and PRs are activity, never progress (pattern 3). A goal or a session-starting loop is written to the runner's `GOALS_AND_LOOPS.md` (`drive_goalterms`, `drive_loopends`).

## Who works here

**The bottleneck gets work first, then every card left** (his 12 Dec, over his 10 Dec "only"): the stall causes, the written cards, the put-off requirements. **A card is timed phase by phase** (his 17 Dec): hand-out to merged, a median under 10 minutes, made faster at its slowest phase, never cut smaller to pass: one `--ship` a card (`drive_fastcheck`), a lane over 10 told (`drive_slowlane`); a merged card frees the next at once, never on a tick or a clock (`drive_flow`). Lanes build: MONEY and
PAPER (DATA for its faults) for FIRST-LIGHT, RUNGS for the A-GATE, each at its places in `BUDGET.json`, RUNNER 0
(`test_each_lane_runs_one_session`). A runner on his PC starts each on one card of its lane's book in
`docs/PLAN.md`, any file its lane owns (`manifest/<lane>.toml`), and lands PRs through one merge train. A lane's
returned PR is its next session, before any new box. No standing seats; a chat seat answers him, changes the
runner in one batch, hands over at its line (`relay.py`) and ends. **A card names why it exists:** a requirement the next
step to FIRST-LIGHT or the A-GATE needs (`LAD-03`), his own words (`his-2026-12-10`), or a red record (a day that
did not count, a failed job, a blocked ladder run, red main). Every open box names `outcome: fl|ag`, a new one its
`evidence:`; the runner's code writes none and starts no card writer: a seat writes a card only for a piece of the plan in work (`drive_cardsupply`, pattern 43); the open-box ceiling stands within two of the open count
(`test_every_open_box_names_its_outcome_and_a_new_one_its_evidence`). **Tokens** (his 17 Dec day caps): the week from
Thursday 13:00 reaches eighty per cent by Monday 08:00, 86, 92 and 96% by Tuesday, Wednesday and Thursday 08:00, 97% at the reset; the line is
said, and each day's cap stops a start, so Monday to Wednesday always have tokens (`drive_ration`; said again 24 Dec, over the 20 Dec rises to 88 and 95%). Trading never spends one (`test_no_trading_code_calls_a_model`). A token stop he types lasts to that week's reset: its hold says `lifts: <date>`, and one without is a FAULT (`drive_cardsupply`).

## A lane session

1. **Start.** A returned PR of your lane comes first. Read your lane's sections of `docs/STATUS.md`
   and `docs/PLAN.md`. Run `python check.py --fast`. If main is red, restoring green IS the objective.
2. **During.** Your one card only, test first, inside your lane's files. Stop rules: canon A8.
3. **End.** Push, open the PR: code and tests only, never PLAN, STATUS or SCOREBOARD; its description
   holds a `Ticks:` line. The train lands it; the runner ticks the box when its check passes on main.

**No one watches a lane.** A question of intended behaviour is decided from the north star, the scenes and his
rulings, written with its options and reason on a `Decided:` line of its pull request (his own stay in
`docs/DECISIONS.md`); only his hard lines wait.

## The commands

    python check.py              everything (the gate for a merge, run by GitHub)
    python check.py --fast       format, lint and guards on every core (about 25 s), before every push
    python check.py --scenes     the scenes alone, in plain English
    python check.py --ship       --fast and the change's own tests, then commit, push, open the PR

## How code reaches main

Branch, push, open a PR. Only the merge train arms and merges: a `train` label queues a PR, the train brings it up to date, and GitHub merges it when `check` is green on its last commit. The operator does not approve merges. Main refuses a direct push, a force-push, a red merge and a stale branch; each was driven to prove it.

**A guard** (`BUDGET.json`, `manifest.toml`, `manifest/`, `tests/guards/`, `check.py`, `.github/`) may be tightened like any change. Loosening one is his alone: it waits for his words in chat, quoted in `docs/DECISIONS.md` in the same change (`test_a_budget_limit_rises_only_beside_his_quoted_words`).

## The operator, and his hard lines

He is not an engineer and does not read code or diffs. Write to him in plain English,
business behaviour and risk, numbers that prove the claim. Whatever a rule, a guard or his
ruling settles is decided, not asked (`test_a_wait_on_him_names_his_hard_line`). **His alone, default no:** going
live, credentials, spending money, deleting data, loosening a guard. All of it is paper.

## External systems

The broker: the pretend one (`desk/broker.py`) and the paper one on IB Gateway, port 4002.
The live port 4001 this desk NEVER dials; a guard reads every line of `desk/` and `lab/`.
Prices: IBKR first for every bar; free archives fill gaps only, through the one writer.
Messages: the runner's hourly report to his Telegram.

## The predecessor, and the failure patterns

The first desk is a private repository, stood down: a quarry, never a foundation; proven logic is ported piece by piece under its own test, and its numbers are not trusted. Its failure patterns and ours are in `docs/FAILURE_PATTERNS.md`, each with the check that catches it. It is not loaded, because its checks work unread and it is long: before a fix, grep it for the file or the fault and read the patterns that match. A new recurring failure is added there with its check, or it is not finished.

## How the desk is built (his 20 Dec review: "we fixed symptoms and never measured causes")

1. **The page first.** The plan is one page (the notes' review of 31 Dec, its build plan): work that is no step of a piece in work, and mends no day that did not count, waits; the runner changes only to delete, or to mend a stopped trading day or red main (pattern 33).
2. **Measure, then fix.** A stall, a red or a slow step is timed and its cause shown before a fix is filed; a fix that names no measured cause is a patch (pattern 33). A fix carries one number, its target, a reading date and the rule that takes it out if the number has not moved. Ask how a top desk does the step, unasked (his O574).
3. **Small tests, proofs once.** A unit test is small: one process, a tiny known-answer series, seconds. A statistical proof is large: run once per hash of the code it proves, its verdict read by every other test (pattern 34).
4. **A box is buildable before it is offered:** its check names a test on main or one its own files add, no other open box of its lane holds its files, its room under the ceilings is there, and a box that failed fast waits for its cause to change (patterns 12, 20 and 37).
5. **A change to the check, conftest or CI is watched to its first card PR green** by the session that made it; a fix to a broken card path goes direct, never as a card through it (pattern 38).
