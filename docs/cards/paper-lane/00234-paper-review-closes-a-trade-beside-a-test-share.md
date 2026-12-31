- [ ] **A closed trade still gets its review when a test trade holds the same line** Part of RB-795.
  Must be true: the desk's own trade on a line is counted closed once its own shares are sold, whatever the test trades still hold of that line, and it gets its line of review and its place in the week's count; a sale of more than the desk's own shares still takes the rest from the test trades.
  Seen failing: 31 Dec 2026, on main a desk trade sold while a test share of the same line is held is never taken as closed, so it gets no review and the week says no trade closed.
  Done when: the test buys a line for the desk, buys one test share of it, sells the desk's shares and finds the desk's trade counted once in the week.
  {id: paper-review-closes-a-trade-beside-a-test-share; outcome: fl; goal: enabler; files: desk/trade_review.py, tests/unit/test_trade_review_sides.py; evidence: his-2026-12-25; check: tests/unit/test_trade_review_sides.py::test_a_desk_trade_sold_while_a_test_share_is_held_is_still_reviewed;
      row: RB-795;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
