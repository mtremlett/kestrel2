- [x] **The nightly fills replay calls every buy of the four-line holding wrong, and never says how many buys it judged**
  Root-blocker row RB-1234. Plan of 31 December, item 3, first step: the replay that ties the tested rules to the paper day.
  Must be true: a buy of the holding is decided again by the holding's own rule, in the replay as at the desk: the pot's cash that was free before that day's buys, shared by one over each line's swing to the last month end, in whole shares at that month end's close. The rule's sums keep their one home in the holding's own file. A buy within one share of it is right, as a fee may take one; any other is named by fill, with the shares kept and the shares the rule gives. Its stop, once raised, is held to the desk's stop rule as every desk buy's is. The replay also says how many of the ledger's buys it judged, a buy it could not judge in full left out of the first figure, and the shares of a stranger or a buy-back, which no rule decided, left out of both: "4 of 4 buys judged". That is the last line when nothing differs; when something does, the differing fill stays last, as the job's record keeps the last line as the fault. Every other buy is judged as today. The replay reads only; no order, size, stop or limit changes.
  Seen failing: on main at 0fc92e584, four buys made by the holding's own code on made-up prices: all four named, "rule recorded balanced, replayed no decision from today()", and the command ended 1.
  Done when: the named test lives the holding's first morning, sees the replay end 0 with 4 of 4 judged, then adds a twentieth to each line's kept shares in turn and sees that fill named by its size.
  {id: money-fills-replay-decides-the-holdings-buys; outcome: fl; goal: FL; files: desk/simcity_fills.py, tests/unit/test_simcity_fills_holding.py; evidence: his-2026-12-31; check: tests/unit/test_simcity_fills_holding.py::test_the_holdings_buys_are_judged_by_its_own_rule_and_the_last_line_counts_them;
      row: RB-1234;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
