- [x] **The command that asks how far back prices go also says, for each line already held, its first day, who gave it, and how many days are missing** Part of RB-742. Must be true: beside what each source could give, the command names for every line with daily prices kept its first day held, the source of that day and the number of trading days missing since. Seen failing: 29 Dec 2026, the command tells only what the sources answer, so nobody can read how long each line's kept history is or where it came from, which the longer price history he was shown on 24 Dec needs first. Done when: the test keeps one line with a day left out and reads its first day, its source and 1 day missing from the command's own print.
  {id: data-depth-command-tells-each-held-lines-first-day-and-source; outcome: ag; goal: AG; files: lab/depth.py, tests/unit/test_lab_depth_held.py; evidence: his-2026-12-24; check: tests/unit/test_lab_depth_held.py::test_the_depth_command_tells_each_held_lines_first_day_source_and_missing_days;
      row: RB-742;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
