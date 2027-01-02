# The library lane

The library lane's own decisions, each a dated `###` entry saying what was decided, the
options, why, and the evidence; newest last. Only this lane's scribe writes here, so no
other lane's pull request touches these lines.

## Decisions

### 2026-12-29 — a lane for every strategy library (O898)

**Decided.** The strategy libraries (Kaufman, QS, the Awesome list, the 2,007 and those added
later) go through one conveyor in a lane of their own: a whole sheet, a second reader's check
against the source, its data held, its rule in code, its ladder answer. This lane builds the
fourth step here: one strategy a card, each row from its sheet alone and proven by the sheet's
known-answer case.

**The choices, and why.** The lane owns only the rows named for those libraries
(`lab/cards/kaufman_*`, `QS-*`, `PWB*`, `luk_*`), their tests and the modules it adds. Rows of
the 2,007 (`g*`) stay with RUNGS while its open cards name them. The lane runs
one session (`BUDGET.json`). A sixth running lane asks `max_open_plan_boxes` for 108 (18 a lane)
where it stood at 90; it is raised on his words, "Raise cap of open cards as necessary" (O880).

## Kestner's untrended oscillator (2 Jan 2027): parts landed, the row waits

The row cannot land from this lane. Its entry reads `lab.block_trend.AdxOver`, and
`lab/card_freeze.py` (grid's) freezes a row without the block files its own parts import, so
`test_no_module_a_row_is_run_by_is_left_out_of_its_mark` goes red. Options: (a) grid has `held`
follow `lab.block_*` imports, after its present files; tried here, all 192 other marks stayed the
same and the freeze tests passed (recommended); (b) copy the index, which the box forbids; (c) a
lazy import through `lab.blocks`, which hides the part from the freeze. Taken: (a), asked of grid.
