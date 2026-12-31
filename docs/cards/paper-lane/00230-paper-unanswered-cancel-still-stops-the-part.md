- [ ] **A part-filled buy whose cancel gets no answer is left under a stop for the shares it got** Part of RB-249. Must be true: every share a buy has filled has a stop resting at the broker before the desk goes on, also when the broker does not answer the cancel of the rest. Seen failing: read on main 31 Dec, a stop is put under the filled part only when the broker refuses the cancel; when it gives no answer the desk reports a broken link and sends no stop for the shares already bought. Done when: the named test shows ten of the shares filled, the cancel unanswered, a stop for those ten sent and the broken link still reported. goal: FL
  {id: paper-unanswered-cancel-still-stops-the-part; outcome: fl; goal: FL; files: desk/placing.py, tests/unit/test_placing_part_unanswered.py; evidence: his-2026-12-19; check: tests/unit/test_placing_part_unanswered.py::test_a_part_filled_buy_whose_cancel_gets_no_answer_is_left_under_a_stop_for_the_shares_filled;
      row: RB-249;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
