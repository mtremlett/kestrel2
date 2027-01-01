- [ ] **The walk of his lines searches combinations on every time frame, and tells each time frame's results apart** Part of RB-1114. He asked for results across all time frames and for each ticker's own combinations.
  Must be true: one walk call searches each line's combinations on the days and on each of his other time frames; a line already walked on the days alone gets its time frames once, without its days again; a time frame with no prices is named and the walk goes on. The read-back tells each time frame's kept combinations under that time frame.
  Seen failing: 29 Dec 2026, on main the walk asks for combinations on the days alone, and the read-back says time frame searches are not counted.
  Done when: the test walks one new line and one line done before, finds every time frame asked for, and finds a planted four-hour result told under its time frame.
  {id: grid-walk-searches-combinations-on-every-time-frame; outcome: ag; goal: AG; files: lab/grid_walk.py, tests/unit/test_lab_grid_walk.py, tests/unit/test_lab_grid_walk_told.py, tests/unit/test_lab_grid_walk_frames.py; evidence: his-2026-12-28; check: tests/unit/test_lab_grid_walk_frames.py::test_the_walk_searches_every_time_frame_and_tells_each_apart;
      row: RB-1114;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
