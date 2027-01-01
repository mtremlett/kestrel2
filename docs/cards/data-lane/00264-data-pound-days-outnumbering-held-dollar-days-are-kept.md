- [ ] **URGENT Dollar days written first no longer shut out the true pound days** Root-blocker row RB-919. A pound fund whose first write came in dollars refuses every true pound day that follows.
  Must be true: where the days a write gives agree among themselves, outnumber the held days standing apart from them by the pound's rate, and those held days are not the broker's, the given days are kept and the held ones withdrawn and named with the pound, never deleted or repriced, their rows staying in the store. Otherwise nothing is kept or withdrawn beyond today's rule: a held stretch too long for the dollar-day judge ever to call it apart, a recorded split, real move or change of quote, a geared fund's traded day, a line in another currency and the broker's own held days are judged as now.
  Seen failing: on 1 January 2027, on main at dc52628c8, a London fund's first three days are held in dollars, a later write gives its seven pound days, and all seven are refused.
  Done when: the named test passes and the other tests of the dollar-day judge still pass.
  Build: put the judgement of the held days in a module of its own, using the dollar-day judge's own way of telling which days stand apart, and have the writer withdraw them before it judges the days given, inside the same round, so a write that fails leaves them as they were. The dollar-day judge's module and the refusal module need no change. The writer's module has been mended twice in two days and the churn guard refuses a third mend that lengthens it: fold or cut inside it so that it ends no longer than it was found. Register the added module in the data lane's manifest.
  {id: data-pound-days-outnumbering-held-dollar-days-are-kept; outcome: fl; goal: FL; files: desk/bars.py, desk/bars_outnumbered.py, manifest/data.toml, tests/unit/test_bars_outnumbered.py; evidence: records-2026-12-30; check: tests/unit/test_bars_outnumbered.py::test_bars_outnumbered_dollar_days_give_way_to_pound_days;
      row: RB-919;
      priority: urgent;
      risk: code;
      size: S;
      model: opus}
