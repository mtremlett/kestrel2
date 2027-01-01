- [ ] **A combination of indicators is kept only when it still gains after the cost of every buy and sale** Part of RB-1114. Today a combination that trades often can be kept on gains its dealing costs would eat.
  Must be true: a combination is kept only when every part earns, as now, and the combination held on the later years gains after every buy and every sale is charged at the cost the search already charges a single rule. The kept file no longer says its kept combinations are judged before costs.
  Seen failing: 29 Dec 2026, on main a planted combination that deals every few days, whose gains are far smaller than its costs, is kept.
  Done when: the test finds that dealing combination dropped, and a slow one with large gains still kept.
  {id: grid-combination-kept-only-after-costs; outcome: ag; goal: AG; files: lab/grid_combo_search.py, tests/unit/test_lab_grid_combo_search_costs.py, tests/unit/test_lab_grid_combo_search.py, tests/unit/test_lab_grid_combo_search_command.py; evidence: his-2026-12-28; check: tests/unit/test_lab_grid_combo_search_costs.py::test_a_combination_its_dealing_costs_would_eat_is_not_kept;
      row: RB-1114;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
