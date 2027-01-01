- [ ] **That no Bank Rate is kept is told to him once, not again each trading day** Part of RB-1146. His words of 29 December: too many Telegram messages. The desk has no Bank Rate kept, so it says each trading day that it cannot tell the interest on idle cash. Nothing in that message changes from one day to the next and it asks nothing of him.
  Must be true: with no Bank Rate kept he is told so once, and not again on later days, a desk started again included. Once a rate is kept the interest is told each day in pounds as now. No rate is ever assumed, and the day's record of interest does not change.
  Seen failing: the desk's record of messages holds the same words on 28 December 2026 at 14:32 and on 29 December at 09:04.
  Done when: the test asks on three days running with no rate kept and finds one message, then keeps a rate and finds the interest told in pounds.
  {id: money-no-bank-rate-kept-is-told-once; outcome: fl; goal: enabler; files: desk/day_told.py, tests/unit/test_day_told_no_rate.py; evidence: his-2026-12-29; check: tests/unit/test_day_told_no_rate.py::test_that_no_bank_rate_is_kept_is_told_once_and_a_kept_rate_is_told_in_pounds;
      row: RB-1146;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
