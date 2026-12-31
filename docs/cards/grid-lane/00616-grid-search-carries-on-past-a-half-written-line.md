- [ ] **URGENT A search ended in the middle of a write carries on next time and loses only the setting it was writing** Its row RB-1239: a search ended while writing leaves half a line in its kept file, which the next call cannot read. Must be true: a kept file whose last line was cut short is read up to the last whole line, the lost setting is tried again, the finished file says the same as one never interrupted, and judging reads it too. Seen failing: the search job was ended by hand 12 times in 24 hours, read 31 December, and on main a file with a cut last line is refused as unreadable. Done when: the named test cuts a kept file part way through its last line, judges it, searches again and gets the same rows as an unbroken run.
      {id: grid-search-carries-on-past-a-half-written-line; outcome: ag; goal: AG; files: lab/grid_search.py, lab/grid_judge.py, tests/unit/test_lab_grid_search_cut.py; evidence: job-grind; check: tests/unit/test_lab_grid_search_cut.py::test_a_file_cut_in_its_last_line_is_judged_and_carried_on_as_if_never_cut;
      row: RB-1239;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku}
