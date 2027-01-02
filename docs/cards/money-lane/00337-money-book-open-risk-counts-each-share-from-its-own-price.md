- [ ] **The open risk cap counts each held share from the price paid for it, not from the line's newest buy** root-blocker row 1278 (RB-1278). The plan page's MONEY piece 5, the limits on the order path: the cap is asked, but can be told too little.
  Why: a line's open risk is worked out as all its shares times the newest buy's price less that buy's stop. A later, cheaper buy of the same line, a stranger's shares or the desk's own second buy, makes the older shares look safer than they are, so the gate could let a buy past the cap. No breach has been seen.
  Must be true: each buy's shares count from their own price down to the stop kept for that buy, at that buy's own rate, and the line's count is the sum. Where some shares were sold and the book cannot say which, the dearest are taken as still held. Where today's count is the larger, today's stands: no line ever counts for less than it does now.
  Left alone: the cap and every other limit, the holding's own lines, left out as today, a line with no known rate, still named so and its buys refused, whose buys are counted, and every sale.
  What changes: on a line bought twice at falling prices the desk may be allowed fewer shares elsewhere. That is meant.
  Seen failing: 1 January 2027, on main at e02c68edf, by test: ten shares with 50 pounds at risk counted 12 pounds once two cheaper shares landed on the line.
  For the builder: the title starts with fix. Tried on main and green with the older tests of the book, the day, the risk and the orders, and with the test that holds the rehearsed night to the gate's count. Keep the function under its size cap: give the sum over a line's buys a small function of its own.
  Done when: the named test plants a cheaper stranger's buy, one with no stop, a dearer one, a second buy of the desk's own and a part sale, and finds the count never under what the older shares alone carried and never under today's.
  {id: money-book-open-risk-counts-each-share-from-its-own-price; outcome: fl; goal: FL; files: desk/book_parts2.py, tests/unit/test_book_risk_each_share.py; evidence: records-2027-01-01; check: tests/unit/test_book_risk_each_share.py::test_open_risk_counts_each_held_share_from_its_own_price;
      row: RB-1278;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
