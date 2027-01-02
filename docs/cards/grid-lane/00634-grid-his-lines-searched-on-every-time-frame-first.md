- [ ] **His own 23 lines are searched on all eight time frames before the research list is begun** His backtest order of 2 January 2027 (the whole specification is in the notes, his-backtest-spec-2027-01-02). Fourth of eleven; called by the grind job.
      Must be true: the walk takes his 23 watched lines through every family on each of his time frames (5, 15 and 30 minutes, 1, 2 and 4 hours, day, week) before any other line, then the research list the same way. Two-hour bars, held nowhere, and four-hour bars where none are held, are built from the finer bars held, by the desk's one builder of coarser bars. Each time frame is read only before the sealed last year, as now. The day line says for each time frame how many lines had bars, and names a time frame that has none, so an empty one is never read as searched.
      Seen failing: 2 January 2027: the search finishes every line's days before any other time frame, so hours and half hours have had three settings a line and nothing since 28 December. No two-hour bar is held for any line. Five minutes is left out by the walk, and no five-minute bar held is older than the sealed year; 15 minutes has 45 lines with older bars.
      Done when: on made-up bars, a watched line gets every time frame before a research line gets its days; the two-hour bars equal hand-built ones and never span a session's end; a time frame with nothing before the seal is named.
      {id: grid-his-lines-searched-on-every-time-frame-first; outcome: ag; goal: AG; files: lab/grid_frames.py, lab/grind.py, manifest/grid.toml, tests/unit/test_lab_grid_frames.py, tests/unit/test_lab_grind.py; after: grid-grind-slice-spends-its-time-searching; evidence: his-2027-01-02; check: tests/unit/test_lab_grid_frames.py::test_his_lines_are_walked_on_every_time_frame_before_any_other_line;
      row: RB-611;
      priority: high;
      risk: code;
      size: M;
      model: sonnet}
