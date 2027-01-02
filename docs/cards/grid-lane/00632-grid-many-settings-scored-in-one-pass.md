- [ ] **The search walks the stops and scores the results of many settings at once, at least twenty times faster** His backtest order of 2 January 2027 (the whole specification is in the notes, his-backtest-spec-2027-01-02). Second of eleven; called by the grind job.
      Must be true: for a block of settings the three stops are walked and the trades scored on whole arrays, all settings of the block together, one step a bar, with the packages the lab has today. Every trade, gain, fall and Sharpe equals the one-at-a-time answer, which stays in the tests as the reference. No setting reads a later bar: each buys and sells at the open after the bar that decided it. Memory for one block stays under 500 MB, and one core is used.
      Seen failing: 2 January 2027, measured on SPY's 8,256 daily bars: about 23 settings (69 tries) a second of processor; half the time goes on walking each stop bar by bar for one setting, 45 in 100 on scoring one setting, under 5 in 100 on the signals. A trial on 25 December with arrays of 4,096 settings reached 2,500 to 8,700 tries a second with the same trades.
      Done when: on made-up lines holding rises, falls, gaps and a trade still open at the end, the block answers equal the one-at-a-time answers for every stop, and the block calls no per-setting walk. The pull request tells the speed before and after on one real line.
      {id: grid-many-settings-scored-in-one-pass; outcome: ag; goal: AG; files: lab/grid_stops.py, lab/cell.py, lab/grid_search.py, manifest/grid.toml, tests/unit/test_lab_grid_stops.py, tests/unit/test_lab_grid_search.py, tests/unit/test_lab_cell.py; after: grid-kept-results-take-forty-bytes-a-try; evidence: his-2027-01-02; check: tests/unit/test_lab_grid_stops.py::test_a_block_of_settings_gets_the_same_trades_and_figures_as_one_at_a_time;
      row: RB-611;
      priority: high;
      risk: code;
      size: L;
      model: opus}
