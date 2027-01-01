- [x] **URGENT Dollar days held first give way to the true pound days that outnumber them** Part of RB-919, piece 1 of the DATA plan (root-blocker row 919 (RB-919)'s third). Re-cuts the set-aside data-pound-days-outnumbering-held-dollar-days-are-kept, which named no running program to call its new module. A pound fund whose first write came in dollars refuses every true pound day that follows.
  Must be true: where the days a write gives agree among themselves, outnumber the held days standing apart from them by the pound's rate, and those held days are not the broker's, the given days are kept and the held ones withdrawn and named with the pound, never deleted or repriced. Otherwise nothing more is kept or withdrawn than under today's rule.
  Seen failing: on 1 January 2027, on main, a London fund's first three days are held in dollars, a later write gives its seven pound days, and all seven are refused.
  Done when: the named test shows the seven pound days kept and the three dollar days withdrawn, named and still stored, while fewer pound days than dollar days, or dollar days that came from the broker, change nothing.
  Called by: desk.bars, the one writer of every price.
  Build: put the judgement of the held days in a new module of its own, using the dollar-day judge's own way of telling which days stand apart, and have the writer withdraw them before it judges the days given, inside the same round, so a write that fails leaves them as they were. A recorded split, real move or change of quote, a geared fund's traded day, a line in another currency and a held stretch too long for the judge to call apart are judged as now. The writer's module has been mended twice in two days and the churn guard refuses a third mend that lengthens it: fold or cut inside it so that it ends no longer than it was found. Register the added module in the data lane's manifest. goal: FL
  {id: data-held-dollar-days-give-way-to-more-pound-days; outcome: fl; goal: FL; files: desk/bars.py, desk/bars_outnumbered.py, manifest/data.toml, tests/unit/test_bars_outnumbered.py; evidence: records-2026-12-30; check: tests/unit/test_bars_outnumbered.py::test_bars_outnumbered_dollar_days_give_way_to_pound_days;
      row: RB-919;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku}
