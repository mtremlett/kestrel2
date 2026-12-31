- [x] **A search stopped in the middle of writing a result carries on, instead of refusing that line's file for good** Part of RB-829. The search is stopped whenever the ladder needs the PC, so a stop can cut a result in half.
  Must be true: a kept results file whose last result is cut short is carried on from the last whole result. The cut one is tried again, and the file ends holding what an unbroken search holds.
  Seen failing: 31 Dec 2026: the search job was ended by hand again and again in 24 hours; read on main, a half-written last result makes every later call on that file fail.
  Done when: the named test cuts the end off a kept results file, searches again, and reads the same results as an unbroken search, then reads them once more without a fault.
  goal: AG
  {id: grid-search-carries-on-past-a-half-written-result; outcome: ag; goal: AG; files: lab/grid_search.py, tests/unit/test_lab_grid_search_cut_short.py; evidence: job-grind; check: tests/unit/test_lab_grid_search_cut_short.py::test_a_result_cut_short_by_a_stop_is_tried_again_and_the_file_reads_whole;
      row: RB-829;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
