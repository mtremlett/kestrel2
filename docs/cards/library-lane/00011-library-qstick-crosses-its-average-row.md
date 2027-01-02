- [x] **SPY bought when its average day's body crosses over its own average, and sold when it crosses back under, becomes a ladder row** Part of RB-1267, his order O949; the plan page's order of work, item 4, library rows, coded and unit-tested only. It can start now. Called by: lab.card_rows
  Must be true: Chande's Qstick as Kaufman prints it, page 150 of the PDF. A day's body is its close less its open; Qstick is the average body of 8 days; its signal is the average of Qstick over 8 days. "Buy when Qt crosses above AvgQt. Sell when Qt crosses below AvgQt." Today is in both. Two that are equal have not crossed, and one already over when both are first known is no crossing. Ours, and the row says so: SPY, for the page names no market; the next open; long or cash; prices as traded; no stop but the exit. Both lengths are the ones he says are suggested. One setting, one counted try.
  The sheet kaufman/kaufman_qstick_cross.toml, its digest be704f90a18e23d634a868ebe2e4daf1f89f7187d8713ac504b6bac3127cc13d, read against its page on 2 Jan 2027 and found faithful. It is outside this repository, so all a builder needs is here. On main: no_stop, no_filter. New, in one file of parts found by itself once registered: the entry and the exit, each with lengths 8 and 8. Compare whole sums, never divided ones, so that equal stays equal. Tried that way on 2 Jan, the named test passes.
  The row lands with its known-answer cases. Its ladder answer waits for the hold of O953 to be lifted and a seat to freeze the row. The builder starts no ladder run, reads no result, and changes no rung, mark or ladder rule.
  Seen failing: 2 Jan 2027, on main: no row of this sheet exists, so the named test fails saying so.
  Measured on main: 0 of its rows stand at 76969d05e.
  Done when: the test works these by hand, every close being 100: after sixteen falling bodies of 1, the first rising one buys; the row stays in through twenty rising ones, though the two become equal, and the first falling one sells; twenty falling ones buy nothing; fifteen then a rise buys, and fourteen then a rise does not.
  {id: library-qstick-crosses-its-average-row; outcome: ag; goal: AG; files: lab/block_own_qstick.py, lab/cards/kaufman_qstick_cross.toml, manifest/library.toml, tests/unit/test_lab_row_library_qstick.py; evidence: his-2027-01-01; check: tests/unit/test_lab_row_library_qstick.py::test_spy_is_bought_as_qstick_crosses_over_its_average_and_sold_as_it_crosses_under;
      row: RB-1267;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
