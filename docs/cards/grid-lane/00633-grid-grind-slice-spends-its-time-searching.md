- [ ] **Four fifths of each slice of the search goes on trying settings, not on reading what is done** His backtest order of 2 January 2027 (the whole specification is in the notes, his-backtest-spec-2027-01-02). Third of eleven; called by the grind job.
      Must be true: a slice starts at the line and family where the last one stopped, without opening finished lines again. The count of all tries is kept as a running total that always equals a full count. New and changed results are judged, at most once an hour, so the closing judgement does not follow every five minutes of work. A changed price still sends its line back to the search. At least four fifths of a slice's time is spent trying settings, and the day line says the share.
      Seen failing: 31 December 2026 to 2 January 2027: about 132,000 settings in some 8 hours of slices, 4.4 a second, while the search itself reports about 40 a second as it works. So about nine tenths of each slice goes on opening some 80,000 kept files, counting tries and judging again.
      Done when: on made-up results for many finished lines, a second call opens none of them, goes straight to the first line with work left, gives the same count of tries as a full count, and judges nothing twice within the hour.
      {id: grid-grind-slice-spends-its-time-searching; outcome: ag; goal: AG; files: lab/grind.py, lab/grid_queue.py, tests/unit/test_lab_grind.py, tests/unit/test_lab_grid_queue.py, tests/unit/test_lab_grind_place.py, manifest/grid.toml; after: grid-kept-results-take-forty-bytes-a-try; evidence: his-2027-01-02; check: tests/unit/test_lab_grind_place.py::test_a_slice_starts_where_the_last_one_stopped_and_opens_no_finished_line;
      row: RB-611;
      priority: high;
      risk: code;
      size: M;
      model: sonnet}
