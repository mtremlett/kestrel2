- [x] **URGENT A history given whole, in one write, keeps none of its first days given in dollars**
  Root-blocker row RB-919. Every price is checked on entry, dollars against pounds first.
  Must be true: the days a single write gives are judged by the pound's stored rate against one another, not only against days already held. In a plain pound line's history given whole, a stretch standing apart from the rest by that day's pound rate, its first days included, whether one day or several together, is not kept and each such day is named with the pound. The unit kept is that of the more days; where as many stand in each, or it cannot be told, none of the days in doubt is kept. No price is worked out or smoothed and no check is loosened: a true move unlike the pound's rate is kept, and a recorded split, real move or change of quote, a geared fund's traded day, a line in another currency and the broker's own days are judged as now.
  Seen failing: on 1 January 2027, on main at 5995f245e, the named test gives a London fund's history in one write with its first two days in dollars, and both are kept.
  Done when: the named test passes and the other tests of the dollar-day judge still pass.
  The writer already hands its judge of a refused day every day of the write in date order, so the entry file itself needs no change. The failure patterns page needs no line.
  {id: data-history-given-whole-keeps-no-first-days-in-dollars; outcome: fl; goal: FL; files: desk/bars_pound.py, desk/bars_refused.py, tests/unit/test_bars_pound_first_days.py; evidence: records-2026-12-30; check: tests/unit/test_bars_pound_first_days.py::test_a_history_given_whole_keeps_none_of_its_first_days_in_dollars;
      row: RB-919;
      priority: urgent;
      risk: code;
      size: S;
      model: opus}
