- [x] **A last record with no profit figure holds its side's buys on Monday as it does inside the week** Root-blocker row RB-1285. The plan page's MONEY piece 5, the limits on the order path.
  Why: when the last record has no profit figure for the side that buys, the paper account's own door refuses that side's buys, but only inside the same week. A big fall on a Friday whose record is blank is then hidden from the restart rule, and Monday's buys go. 18 December 2026 was such a Friday.
  Must be true: while the last record kept has no profit figure for the side that buys, no buy of that side goes to the paper account, whatever the week, in the words used now, naming that day. A later record with the figure settles it. Each side is judged by its own figure: one side's blank holds nothing of another's. A desk with no record yet buys as today. No sale is ever held.
  Measured on the real records, 16 November to 31 December 2026: two mornings would be held that are not today, Mon 30 November and Mon 21 December, each after a truly blank record. The desk's own side bought nothing on either, so none of its buys would have been lost; on the first the machinery test's buys would have waited a day.
  This takes the place, for the week's turn alone, of two earlier choices: the door's own, that a week's blank never holds the next week, made when it served the week's loss limit only; and seat #1164's of 1 January, that a blank record holds the holding alone. The holding's own refusal stays as it is.
  Seen failing: 1 January 2027, on main at cfff2f173: with Friday's record blank, Monday's buy is cleared to go.
  Done when: the named test asks the paper account's own door on a Monday after a blank Friday, for the desk's side and the machinery test's, each by its own figure, and sees the buy refused and the sale go; then a good Monday, and Tuesday's buy goes.
  For the builder: the title starts with feat. A trial on main was green with the week's comparison taken out. The day asked is then read by nothing there: drop it from both functions and their one caller. One older test of the door expects Friday's blank to let Monday buy: it now expects the refusal. Fold an old entry of the lane's notes when adding one.
  {id: paper-buy-hold-blank-record-holds-over-the-week-turn; outcome: fl; goal: FL; files: desk/buy_hold.py, desk/placing.py, tests/unit/test_buy_hold_week_turn.py, tests/unit/test_placing_fresh.py; evidence: records-2027-01-01; check: tests/unit/test_buy_hold_week_turn.py::test_a_blank_friday_holds_mondays_buy_and_a_good_monday_lets_tuesdays_go;
      row: RB-1285;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
