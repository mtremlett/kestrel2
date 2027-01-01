- [ ] **URGENT The single-share trades are made on the breakout days the breakout module names**
  Row RB-989.
  Must be true: both ways of telling a share's trades, the plain one and the one sized and sold by a plan, take their breakout days from the one function written for them in the single-share triggers module, and hold no second copy of that test. The trades told are the same as now.
  Seen failing: 1 January 2027, that function has no caller outside its own test: the sale module repeats the comparison of a close with the highs before it, so with the function made to name no day the command still buys.
  For the builder: ask the function once for each run over the bars' highs and closes and keep its days in a set. Nothing else moves. A buy day that also reaches its stop is still sold at the stop that day, the worse case of the two, and the older tests that say so stay as they are; do not move the first sale to a later session. No strategy's recorded answer rests on this module. Title the change feat(rungs).
  Done when: the named test makes the triggers module name no day and finds that neither form of the command buys.
  {id: rungs-share-exits-takes-its-days-from-the-breakout-module; outcome: ag; goal: AG; files: lab/share_exits.py, tests/unit/test_lab_share_exits_breakouts.py; evidence: his-2026-12-22; check: tests/unit/test_lab_share_exits_breakouts.py::test_lab_share_exits_buys_on_the_days_the_breakouts_of_share_triggers_name;
      row: RB-989;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
