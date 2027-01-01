- [ ] **URGENT One command takes a day's short bars held in pence out of what is read, in both databases, when the same day's own prices in pounds show the unit**
  Root-blocker row RB-854. On 8 December 2026 eight London shares (AAL, ADM, BA, BBY, BMY, NXT, PRU, RKT) hold their one, two, five and ten minute bars in pence, while the broker's own fifteen and thirty minute bars and daily close of that day are in pounds. The repair step for daily prices never looks at them, so they are still read.
  Must be true: the withdrawal module, run as a program with the word PENCE, goes over every ungeared pound line the store holds and every span of thirty minutes or less. It names a day of one span when all its bars stand a hundredfold (80 to 125 times, either way) off that same day's held daily close and at least one other span of that day stands within three times of that close. Each line, day, span and count is said. With WRITE after it, those bars are marked withdrawn in both databases through the one writer, all or none; without it nothing is written. Every row is kept and no price is made up.
  What stays: a day with no daily close held, a day whose every span stands on one basis whatever the daily close says, a day with a recorded split, move or change of quote, a real large move and a geared line. 3CON from 23 December stays: it was consolidated and both sources give it. No limit or check is changed.
  Seen failing: on main at 14cd37d01 the named test runs the program told PENCE WRITE over a store held like AAL's, and all four spans are still read.
  Checked with the stores opened read only on 1 January 2027: over the short bars of 390 London lines from August 2025 on, this rule names those eight lines on that one day and nothing else.
  For the builder: give the writer's round one small way to mark moments of a span unread, and keep the judging in the withdrawal module. Title the change feat(data). The seat runs the command once by hand, told first and then written; no job is added.
  Not covered: a sound bar given later for a marked moment does not lift the mark. Put that in the lane's page.
  Done when: the named test finds the four spans unread and the two longer ones read, the marks in both databases, the rows kept, the four other lines untouched, and the nightly roll bringing nothing back.
  {id: data-short-bars-in-pence-withdrawn-by-one-command; outcome: fl; goal: FL; files: desk/store_withdraw.py, desk/bars.py, tests/unit/test_store_withdraw_pence_minutes.py; evidence: records-2026-12-30; check: tests/unit/test_store_withdraw_pence_minutes.py::test_a_day_of_short_bars_in_pence_is_withdrawn_in_both_databases_and_real_moves_stay;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
