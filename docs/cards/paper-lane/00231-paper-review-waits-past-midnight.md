- [ ] **A closed trade whose closing price arrives the next day still gets its review line** Part of RB-795. Must be true: every closed paper trade is told its one line of review once, even when the day's closing price is not held until after midnight. Seen failing: read on main 31 Dec, a review is only tried on the day of the sale, so one that has to wait for the price is never told. Done when: the named test shows a trade sold on Monday, with no Monday price until Tuesday, reviewed once on Tuesday and not again. goal: FL
  {id: paper-review-waits-past-midnight; outcome: fl; goal: FL; files: desk/running_reviews.py, tests/unit/test_running_reviews_late.py; evidence: his-2026-12-25; check: tests/unit/test_running_reviews_late.py::test_a_review_whose_closing_price_comes_next_day_is_told_once;
      row: RB-795;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
