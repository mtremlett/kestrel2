- [ ] **A rehearsed day that enters more new lines than the desk's daily limit is told as broken** Part of RB-795. Piece 5 of the plan page, the limits that never run on the order path: its next step for this lane, limits judged in the rehearsal.
  Must be true: at the end of every rehearsed day the desk's own ledger is counted against the most new lines it may enter in a day, apart from the gate that refuses the buy, so a gate that lets one too many through turns the night red by name. Shares added to a line held since an earlier day, the zoo's own test buys and a stranger's shares taken in are no new line. No order, limit or figure of the desk moves.
  Seen failing: 31 December 2026, on main a rehearsed day that bought two new lines under a limit of one broke no promise; the rehearsal counts the lines held, never the lines entered that day.
  Done when: the named test lives a day of two new lines and finds it broken under a limit of one and kept under a limit of two, and kept under one when a line was held already or both buys are the zoo's.
  {id: money-rehearsed-day-kept-to-its-new-lines-limit; outcome: fl; goal: FL; files: desk/simcity_world.py, tests/unit/test_simcity_new_lines.py; evidence: his-2026-12-25; check: tests/unit/test_simcity_new_lines.py::test_a_rehearsed_day_with_more_new_lines_than_the_limit_breaks_a_promise;
      row: RB-795;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
