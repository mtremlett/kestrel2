- [ ] **The night's price refresh says which stage it is in, how many lines are done of how many and how long each stage took, so slow is told from stuck** Part of RB-1215, URGENT: on 30 December the refresh ran for over five hours before the morning's tickets could follow, and nobody could tell slow from stuck. The lines the tickets read already go first and the broker's asking already counts its lines; this is the rest of the night.
  Must be true: the night's log names each stage as it begins, says how many of that stage's lines are done of how many at least every ten minutes while lines finish and once more at its last line, and says how long the stage took, for the price refresh, the funds and shares with dividends in (one count), and the reference series.
  Seen failing: on 30 December the log of a night of 3,597 lines named no stage for an hour. Measured on main: no line of the log counts anything after the broker's asking, at f15ff7c69.
  Done when: a night of a few lines on a slow clock prints each stage's name before its first ask, a count after each line, and the seconds each stage took, with the same lines kept as before. The exact words are the ones the test reads.
  {id: data-night-log-names-each-stage-and-its-count; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_night_stages.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_night_stages.py::test_the_night_names_each_stage_counts_its_lines_and_says_how_long_it_took;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
