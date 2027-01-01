- [ ] **URGENT Every buy of the order test tells the gate how old its price is, and an old price is waited on, never traded on and never the loss of the day** Root-blocker row RB-888: a buy on a stale price is refused by name, a sale never.
  Why: the order test and its soak buy one share on today's last stored five-minute price, however old, and never say its age, so the gate cannot refuse them. They are the only buys switched on today that tell no age.
  Must be true:
  - each buy of a run, at the account's broker and at the pretend one beside it, goes to the gate with the price it is sent on and that price's true age, counted from the end of its bar, and the bar's length. A bar still forming is no price, as in the desk's own rounds;
  - a price the gate would call stale is waited on before anything is sent: the store is read again every few seconds, for one short, fixed time in all, well inside the run's own longest time. A fresh one comes: the orders are made on it, whole. Before the first order the run asks its own start rules again, so a wait never carries it into a desk round or too near the close;
  - none comes: the line is left out as one with no price of today is. No line left: nothing is sent, and the answer names the old price and ends as a run not made, a fault. It makes no tape, so it spends none of the day's tries and the next round tries again. A counted paper day asks a clean order test, so this is never called clean, never excused and never silent;
  - a later buy of the same run reads the store again as it goes, out of the same waiting time, since a slow step may have aged the first price. Still old then, the gate refuses it in its own words and the run fails, named.
  Left alone: the gate and its limit, every sale, the stops, the size of one share, which line's turn it is, how many runs a day may have, and the other sides' buys (an incubating rule's and the zoo's: switched off, in another lane's files).
  Seen failing: 1 January 2027, on main at 3a73f40ea: with the newest stored price 35 minutes old, the day's order test and the soak's both bought at once and told no age.
  For the builder: the title starts with feat. Tried: the clock and the wait the command already has are handed to the plan and to the side that sends; a plan asked with no moment, as the incident drills ask it, goes as today. The older tests plant a bar that starts at the run's own moment, so it has not ended: start it one bar earlier, and where a test runs at a later hour plant one of that hour; drop no assertion. The lane's notes are at their line limit: fold an old entry when adding one.
  Done when: the named test, through the command's own run on a made-up clock, sees a fresh price waited for and every buy's age true, a run with none send nothing and the day still owed one, and a price grown old in mid-run read again.
  {id: paper-order-test-buys-tell-how-old-their-price-is; outcome: fl; goal: FL; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance_price_age.py, tests/unit/test_conformance.py; evidence: records-2027-01-01; check: tests/unit/test_conformance_price_age.py::test_conformance_every_buy_tells_its_prices_age_and_an_old_price_is_waited_on;
      row: RB-888;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
