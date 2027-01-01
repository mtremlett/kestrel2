- [ ] **A London trade's review sent while New York is still open raises no false alarm** root-blocker row 1001 (RB-1001). Must be true: when a London trade closes and its review is sent before New York has shut, the review reaches him with no alarm about New York's prices and no trouble put on the record, and a market that really lacks the prices for today is still told. Seen failing: on 1 January 2027, on main, the review asked for prices to the next day, New York was not ready for that day, and the desk wrote a trouble note dated tomorrow, which is sent to him as an alarm and can hide tomorrow's real one. Done when: the test named in check: shows, on the desk's real price door at seven in the evening UK with New York not yet settled, the London trade's review sent once, no trouble on the record and no alarm to him.
      {id: paper-review-between-the-shuts-raises-no-false-trouble; outcome: fl; goal: FL; files: desk/command.py, desk/running_reviews.py, tests/unit/test_command_review_between_shuts.py; evidence: his-2027-01-01; check: tests/unit/test_command_review_between_shuts.py::test_a_london_review_sent_while_new_york_is_open_raises_no_false_trouble;
      row: RB-1001;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
