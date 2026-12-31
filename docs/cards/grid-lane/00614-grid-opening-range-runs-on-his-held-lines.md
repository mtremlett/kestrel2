- [ ] **URGENT The opening-range breakout is searched on his held lines that are off the research list** Part of RB-1114. URGENT: the walk takes his held lines first, and this search refuses the ones off the research list.
  Must be true: the opening-range search finds a typed name the way the other one-line searches do, so a held line off the research list has its ranges searched and kept under its own name. A name that no list holds is still refused by name.
  Seen failing: 30 Dec 2026, read on main: this search looks only along the research list and refuses a held line off it.
  Done when: the named test plants quarter hours for a held line off the research list, runs the search, finds its tries kept in that line's own file, and sees a made-up name refused.
  goal: AG
  {id: grid-opening-range-runs-on-his-held-lines; outcome: ag; goal: AG; files: lab/grid_orb_search.py, tests/unit/test_lab_grid_orb_search_held.py; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_orb_search_held.py::test_a_held_line_off_the_research_list_has_its_opening_ranges_searched;
      row: RB-1114;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
