- [ ] **The grind's judging reads share names that hold a hyphen, and sets an out-of-date kept file by instead of ending red** (root-blocker row 1299 (RB-1299)) The plan page's grind piece: a whole slice of the search must end green, and two failed runs in a row halt it. Must be true: a share whose name holds a hyphen is judged on its own daily and intraday prices; a kept file written for an earlier form of its search is kept aside for a new search and does not turn the run red; a file refused for any other reason still ends red. Seen failing: on 2 Jan 2027 the grind ended red with eight files refused, six for hyphen names read wrongly and two written for an earlier form. Done when: the named test shows two hyphen names judged, the out-of-date file kept aside with its old rows, and a name that is no held line still refused.
      {id: grid-grind-judges-hyphen-names-and-sets-old-files-by; outcome: ag; goal: AG; files: lab/grid_queue.py, lab/search_waves.py, lab/grind.py, tests/unit/test_lab_grid_queue.py; evidence: job-grind; check: tests/unit/test_lab_grid_queue.py::test_hyphen_names_are_judged_and_an_earlier_forms_file_is_set_by_not_red;
      row: RB-1299;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
