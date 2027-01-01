- [ ] **URGENT Two paper-desk readings that nothing runs are cut, and the older proofs that leaned on them now prove what the desk does run** Part of RB-1209.
  Deletes: no test
  Must be true: the unused builder of a reviewed trade from a round trip and the unused reading of when an order test last finished clean are gone; no behaviour, guard or message changes and no ceiling is raised.
  Seen failing: 1 January 2027, both are still there and a search of the desk, the lab and the runner finds them called by tests only.
  Done when: the named test finds both readings gone and the review and clean-run readings the desk runs still there.
  {id: paper-two-uncalled-readings-cut-proofs-kept; outcome: fl; goal: enabler; files: desk/trade_review.py, desk/conformance_tape.py, tests/unit/test_trade_review.py, tests/unit/test_conformance_tape_clean.py, tests/unit/test_trade_review_uncalled.py; evidence: his-2026-12-20; check: tests/unit/test_trade_review_uncalled.py::test_the_two_readings_nothing_runs_are_gone_and_what_the_desk_runs_stays;
      priority: urgent;
      risk: code;
      size: S;
      row: RB-1209;
      model: sonnet}
  Finished cards name two older tests, so both keep their names and are rewritten. Keep the name test_a_round_trip_is_reviewed_against_the_buy_and_sale_it_came_from, now proving that the review the desk runs judges a closed trade on the ledger against the buy and the sale it came from. Keep the name test_the_ledger_says_when_an_order_test_last_finished_clean_and_a_failed_one_never_counts, now proving that the lines the ledger reads as proven come from clean runs only, never a failed, part, barred, shut or stopped one.
