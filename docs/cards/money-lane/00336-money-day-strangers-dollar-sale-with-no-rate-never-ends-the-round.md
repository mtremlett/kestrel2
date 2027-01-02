- [x] **A round sells a stranger's dollar shares on a day with no dollar rate, and goes on to the desk's own orders** Part of RB-1292. An urgent repair beside the plan page's MONEY piece 5, the limits that never run on the order path: here a limit runs on a sale it was never meant for.
  Why: shares the desk did not buy are taken into the book and sold at the market at once. The gap limit, which is for a stop's sale alone, is asked of that plain sale too, because the two go by one name. It needs the day's dollar rate, and with none kept the round ends there: none of the desk's own sales, buys or stops after it is reached. Nearly half the lines the desk trades are priced in dollars.
  Must be true: only a stop's sale is held to the gap limit, in both places that ask it. A stranger's shares in dollars are sold on a day with no dollar rate, the sale is in the book, the next stranger is sold too, and that day's later rounds and the next day's run. No halt is called for it.
  Left alone: a stop's own sale, judged as today; one whose rate is missing still waits for its rate before it is booked, as an older test holds, and that is why this is only a part of the row. The gap limit's size, every halt, every rate; no rate is ever assumed.
  Seen failing: 1 January 2027, on main at e02c68edf, by test: the day's round ended in words saying no dollar rate was kept, just after the stranger's shares were sold.
  For the builder: the title starts with fix. Tried on main and green with the older tests of the day, the book, the risk and the orders. A stop's sale is known by the end of its order's name. Add no second copy of that test where one home will do, and leave no file longer than found where you can fold. The rates reader and the day's send are named only because the failure passes through them: the trial changed neither.
  Done when: the named test sells two strangers' shares, one in dollars with no dollar rate and then one in pounds, runs a second round that day and one the next, and finds neither held in the book and nothing halted.
  {id: money-day-strangers-dollar-sale-with-no-rate-never-ends-the-round; outcome: fl; goal: FL; files: desk/book.py, desk/day.py, desk/book_parts.py, desk/day_send.py, tests/unit/test_day_stranger_no_rate.py; evidence: records-2027-01-01; check: tests/unit/test_day_stranger_no_rate.py::test_a_strangers_dollar_sale_with_no_dollar_rate_kept_never_ends_the_round;
      row: RB-1292;
      priority: normal;
      risk: money;
      size: L;
      model: sonnet}
