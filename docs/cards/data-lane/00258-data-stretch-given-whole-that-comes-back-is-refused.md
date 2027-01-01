- [ ] **URGENT A stretch of days in another unit that arrives whole in one write is refused when the price leaps over three times away and back**
  Root-blocker row RB-854. One day over three times off its neighbours is refused as it enters the store, but two or more such days given together excuse each other and are all kept. MSTR's days of June 2000 are held like that.
  Must be true: days in one write that leave the day before by over three times, and come back by over three times to within three times of it, are refused and named, when they are fewer than the days around them and no split, move or change of quote is recorded at either end. A step that stays, a recorded split, a geared fund's real fall and a lone bad day are judged as now. No check is loosened and no price is made up. A held stretch that the archive answers in another unit stays a fault.
  Seen failing: on main at 5cda29b26 the named test fills a line with nine days at a sixteenth of the days either side, as one reference fill, and all nine are kept.
  Done when: the named test keeps none of the nine, nor of two such days, and keeps the split, the step that stays and the geared fall.
  The rule for a day against the days given beside it is the one place to change. A trial change there alone turned the named test green with the store's unit and writer tests still passing.
  Not covered, and left to the row: such a stretch at the very start of a line, and the days already held.
  {id: data-stretch-given-whole-that-comes-back-is-refused; outcome: fl; goal: FL; files: desk/bars_parts.py, tests/unit/test_bars_parts_stretch.py; evidence: records-2026-12-30; check: tests/unit/test_bars_parts_stretch.py::test_a_stretch_given_whole_that_leaves_and_comes_back_over_three_times_is_never_kept;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
