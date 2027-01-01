- [x] **A closed trade whose closing price arrives the next day still gets its one line of review** Part of RB-795. It takes the place of the set-aside paper-review-waits-past-midnight, whose run ended on the record of repeated failures, which this lane may not change; anything to be recorded there is left under found, not fixed in the pull request.
  Must be true: every closed paper trade is told its one line of review once, even when the closing price of the day of the sale is not held until the next day.
  Seen failing: read on main on 31 December 2026, a review is only tried on the day of the sale, so one that has to wait for the price is never told.
  Done when: the named test shows a trade sold on Monday, with no Monday price until Tuesday, not reviewed on Monday, reviewed once on Tuesday and not again.
  Free to build since 31 December: the failure patterns now name why the evening reviews module keeps breaking (pattern 10, #9376), so the churn guard that stopped the earlier builds passes. The lane's notes file stands at its line limit, so the builder folds an old entry when adding its own, written afresh on current main.
  {id: paper-review-is-told-when-its-price-comes-late; outcome: fl; goal: FL; files: desk/running_reviews.py, tests/unit/test_running_reviews_late.py; evidence: his-2026-12-25; check: tests/unit/test_running_reviews_late.py::test_a_review_whose_closing_price_comes_next_day_is_told_once;
      row: RB-795;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
