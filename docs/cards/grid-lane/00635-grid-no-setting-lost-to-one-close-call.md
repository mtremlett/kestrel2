- [ ] **A setting is never thrown away because one bar was too close to call** His backtest order of 2 January 2027 (the whole specification is in the notes, his-backtest-spec-2027-01-02). Fifth of eleven; called by the grind job.
      Must be true: where floating point cannot call one comparison, that bar alone is settled in exact figures, as the desk's own slow rule settles it, and the setting gets its answer. The average-range stop works on lines whose adjusted prices have many decimal places: its range is rounded as the desk rounds it, in exact figures at the buying bar. A setting is refused only for missing data. Results refused before are tried again and counted once.
      Seen failing: 2 January 2027, read from six of his lines: 3,395 of 4,410 squeeze breakout tries (77 in 100) were refused, nearly all for one comparison too close to call. About 28 in 100 tries of five other families were refused because the average-range stop will not work on long prices, so on those lines his third stop has never been tried.
      Done when: on a made-up line with two equal band widths, and on one with long adjusted prices, every setting under every stop gets an answer equal to the slow rule's, and none is refused.
      {id: grid-no-setting-lost-to-one-close-call; outcome: ag; goal: AG; files: lab/grid.py, lab/grid_stops.py, lab/cell.py, manifest/grid.toml, tests/unit/test_lab_grid.py, tests/unit/test_lab_grid_close_calls.py, tests/unit/test_lab_grid_channels.py; after: grid-many-settings-scored-in-one-pass; evidence: his-2027-01-02; check: tests/unit/test_lab_grid_close_calls.py::test_one_close_bar_is_settled_exactly_and_no_setting_is_refused;
      row: RB-611;
      priority: high;
      risk: code;
      size: L;
      model: opus}
