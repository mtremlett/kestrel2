- [ ] **The search reads share names with a hyphen whole, and a kept result for old prices waits for a new search instead of turning the run red** This mends the grind step of the plan's order of work; root-blocker row 1299 (RB-1299).
      Must be true: a share or fund whose name holds a hyphen is judged on its own bars, by day and within the day. A kept result written for earlier prices of its line is kept, set by for a new search, still counted as tried, and does not turn the run red. A result refused for any other reason still does.
      Seen failing: on 2 January 2027 at 05:56 the search ended red after all its waves, with eight results refused, six for a hyphen in the name and two written for an earlier form; two such ends in a row halt it.
      Done when: the named test shows two hyphen names judged and listed, a result for earlier prices passed over with nothing lost from the count of tries, and a name on no line and a damaged result still refused.
      {id: grid-hyphen-names-read-whole-and-old-results-set-by; outcome: ag; goal: AG; files: lab/search_waves.py, lab/grid_queue.py, tests/unit/test_lab_grid_queue.py; evidence: job-grind; check: tests/unit/test_lab_grid_queue.py::test_hyphen_names_are_judged_whole_and_a_result_for_earlier_prices_is_no_red;
      row: RB-1299;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
