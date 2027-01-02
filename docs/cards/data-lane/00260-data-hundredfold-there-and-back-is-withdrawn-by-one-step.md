- [x] **URGENT One step withdraws every short hundredfold that leaves and comes back in a pound line, and counts the other jumps for a person**
  Root-blocker row RB-854. The daily history holds days of pence kept as pounds, and pounds kept as pence, among sound days. The repair command withdraws only a line and stretch somebody types, so they are still read.
  Must be true: one word of the repair command, run with no price source asked, goes over every line the store holds. In a pound line it withdraws a stretch of at most five days that stands a hundredfold (80 to 125 times) off the days either side, comes back, and stands further from the line's middle close than they do. Rows are kept, and each line and day is said. Nothing is written unless told to write. A day with a recorded split, move or change of quote, or the day after the stretch with one, is not touched. A dollar line, a longer stretch, a step that stays, a smaller jump and a hundredfold whose own days stand nearer the line's middle are left as they are. The run ends by saying how many moves over three times are still read, and on how many lines. No price is made up or smoothed, and no check of a price is loosened.
  Do not run the command's whole-line withdrawal over every line: on 1 January 2027 it would have taken thousands of days, real penny-share days and years of history among them.
  Seen failing: on main at 236019c3b the named test gives the command the word and gets its usage refusal.
  Done when: the named test withdraws the three days in pence and nothing else, and counts the moves left.
  Use the repair module's own finder of stretches in another unit, with no second finder. The night's job for it is the runner's to add.
  {id: data-hundredfold-there-and-back-is-withdrawn-by-one-step; outcome: fl; goal: FL; files: desk/store_repair.py, tests/unit/test_store_repair_hundredfold.py; evidence: records-2026-12-30; check: tests/unit/test_store_repair_hundredfold.py::test_the_step_withdraws_only_a_hundredfold_there_and_back_and_counts_the_rest;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
