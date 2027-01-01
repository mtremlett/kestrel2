- [ ] **URGENT A grid module the search's table leaves out is named, with why**
  Row RB-956.
  Must be true: every grid module of the fast engine is either imported by the cell, or stands with its reason on one list kept in the search's module. A module added later and put in neither place turns the test red and is named. The list names nothing the cell imports and nothing that is gone.
  Seen failing: 1 January 2027, the test beside the table compares family names alone, so the daily rule shown to hourly bars, the hourly pairing, the opening-range breakout and the ADX filter go unnamed, with the searches, the judging and the search's own module.
  For the builder: one mapping named ELSEWHERE in the search's module, module name to one plain sentence read from that module's own opening words. Say truly where each is searched instead, or that it is a filter or a helper and no family; if one turns out to be a family the cell should answer, stop and say so in the pull request, and do not write a reason for it. No range, family or search moves. Title the change feat(grid).
  Done when: the named test finds every grid module imported by the cell or listed with its reason, and names a planted one.
  {id: grid-search-every-grid-module-is-answered-or-named; outcome: ag; goal: AG; files: lab/grid_search.py, tests/unit/test_lab_grid_search_unnamed.py; evidence: his-2026-12-22; check: tests/unit/test_lab_grid_search_unnamed.py::test_lab_grid_search_names_every_grid_module_the_cell_does_not_answer;
      row: RB-956;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
