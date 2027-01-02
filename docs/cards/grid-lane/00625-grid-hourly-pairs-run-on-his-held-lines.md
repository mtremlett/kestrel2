- [x] **The hourly pairs are searched on his held lines that are off the research list** Part of RB-829. The walk takes his held lines first and the hourly pairs refuse the ones off the research list, so nothing is searched on them.
  Must be true: the hourly pairs can be run on any line he holds, on the research list or not, over the same sealed bars and costs as any other line. A name that is neither is still refused by name.
  Seen failing: 29 December 2026, on main 17 of his 23 held lines are on no list this search reads, and it refuses each as not on the research list.
  Done when: the named test plants prices for a held line off the research list, runs the search, and finds every pair kept under each of his three stops.
  {id: grid-hourly-pairs-run-on-his-held-lines; outcome: ag; goal: AG; files: lab/grid_mtf_search.py, tests/unit/test_lab_grid_mtf_search_held.py; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_mtf_search_held.py::test_a_held_line_off_the_research_list_has_its_hourly_pairs_searched;
      row: RB-829;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
