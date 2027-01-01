- [ ] **URGENT Every buy of the order test tells the gate how old its price is, and an old price is waited on, never traded on and never the loss of the day** Root-blocker row RB-888: a buy on a stale price is refused by name.
  Why: the order test and its soak buy one share on today's last stored five-minute price, however old, and never say its age, so the gate cannot refuse them.
  Must be true:
  - each buy of a run, at the account's broker and at the pretend one beside it, gives the gate the price it is sent on, that price's true age from the end of its bar, and the bar's length. A bar still forming is no price, as in the desk's rounds;
  - a price the gate would call stale is waited on before anything is sent: the store is read again every few seconds, for one short, fixed time in all, well inside the run's longest. The orders are then made on the fresh one, and the run's own start rules are asked again first, so a wait never carries it into a desk round or the close;
  - none comes: the line is left out as one with no price today is. No line left: nothing is sent, and the answer names the old price and ends as a run not made, a fault. It makes no tape, so it spends no try and the next round tries again. A counted paper day asks a clean order test: this is never called clean, excused or silent;
  - a later buy of the run reads the store again as it goes, out of the same waiting time. Still old, the gate refuses it and the run fails, named.
  Left alone: the gate and its limit, sales, stops, the one share, whose turn it is, the runs a day.
  Seen failing: 1 January 2027, on main at 3a73f40ea: with the newest price 35 minutes old, the day's order test and the soak's both bought at once and told no age.
  For the builder: the title starts with feat. Tried: the command's clock and wait are handed to the plan and to the side that sends; a plan asked with no moment, as the incident drills do, goes as today. The shared test store plants a bar that has not ended: make it end as the store is read, on a five-minute mark; drop no assertion. Fold an old entry of the lane's notes when adding one.
  Done when: the named test, through the command's own run on a made-up clock, sees each of these.
  {id: paper-order-test-buys-tell-how-old-their-price-is; outcome: fl; goal: FL; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance_price_age.py, tests/unit/test_conformance.py; evidence: records-2027-01-01; check: tests/unit/test_conformance_price_age.py::test_conformance_every_buy_tells_its_prices_age_and_an_old_price_is_waited_on;
      row: RB-888;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
