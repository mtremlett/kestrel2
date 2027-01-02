- [ ] **The week's closed profit is split by strategy and by line, and both add up to the same pounds** NORTH_STAR G5.
  Must be true: the week's message gives each strategy's pounds on the trades closed that week, after the costs of both legs, and each line's, largest first. Each split adds up to the same whole, to the penny, because both are made from the same trades. A trade whose cost or rate is not known is named and is in neither. Lines on the same index are told together as well, in one short list.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the message counts closed trades and splits no pounds.
  Done when: the named test closes three trades of two strategies on two lines and finds both splits after costs, adding up to the same sum.
  For the builder: the title starts with feat. The week's words are one function of the review, which the message hands on, so the message's own file is not touched. The two lists read by strategy: and by line:, each ended by a full stop.
  {id: paper-week-profit-is-split-by-strategy-and-by-line; outcome: fl; goal: FL; files: desk/trade_review.py, tests/unit/test_trade_review_week_split.py; after: paper-week-message-says-pounds-a-day-beside-the-market; evidence: his-2027-01-02; check: tests/unit/test_trade_review_week_split.py::test_the_weeks_closed_profit_is_split_by_strategy_and_by_line_and_adds_up;
      row: none;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
