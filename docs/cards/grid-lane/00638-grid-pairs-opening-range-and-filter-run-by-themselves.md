- [ ] **His 42 hourly pairs, the opening range, the combinations and the trend-strength filter are run by the search itself** His backtest order of 2 January 2027 (the whole specification is in the notes, his-backtest-spec-2027-01-02). Eighth of eleven; called by the grind job.
      Must be true: each slice of the search gives a set share of its time to the next line not yet walked through the 42 hourly pairs, the opening-range breakout, the combinations and the trend-strength filter over each trend family, his 23 lines first, carrying on where it stopped. The hourly pairs read exponential averages, as he wrote: days of 9, 21 and 50, hours of 21 and 50, each begun from the plain mean of its first closes.
      Seen failing: 2 January 2027: all four searches are built and tested, but no job calls them and their results folder does not exist, so none has run on a real line. The hourly pairs use plain averages, not the exponential ones he asked for.
      Done when: one call on made-up bars gives a watched line all four searches and the next call the next line; the pairs' trades equal those of exponential averages worked out by hand and differ from the plain ones.
      {id: grid-pairs-opening-range-and-filter-run-by-themselves; outcome: ag; goal: AG; files: lab/grid_walk.py, lab/grind.py, lab/grid_mtf.py, lab/grid_adx_search.py, tests/unit/test_lab_grid_walk.py, tests/unit/test_lab_grid_walk_by_itself.py, tests/unit/test_lab_grid_mtf.py, tests/unit/test_lab_grid_mtf_search.py, tests/unit/test_lab_grind.py, manifest/grid.toml; after: grid-his-lines-searched-on-every-time-frame-first; evidence: his-2027-01-02; check: tests/unit/test_lab_grid_walk_by_itself.py::test_the_grind_walks_the_four_other_searches_and_the_pairs_read_exponential_averages;
      row: RB-611;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
