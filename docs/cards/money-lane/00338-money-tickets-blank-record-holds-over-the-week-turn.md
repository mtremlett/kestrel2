- [x] **URGENT A last record with no profit figure for the tickets' side holds Monday's tickets as it does inside the week** root-blocker row 1295 (RB-1295), the rest of root-blocker row 1285 (RB-1285). The plan page's MONEY piece 5, the limits on the order path.
  Why: a judged strategy's ticket is not bought while the newest record has no profit figure for its side, but the round looks only at records of the same week. After a blank Friday, Monday's tickets are bought though Friday's loss is unknown. The desk's own buys were mended for this already; the tickets' own check was not.
  Must be true: while the last record kept before the day has no profit figure for the tickets' side, no ticket is bought, whatever the week, in the words used now, naming that day. A later record with the figure settles it. A record with the whole profit, or with the tickets' side alone, holds nothing, as today. No sale is ever held.
  Left alone: every limit, the pre-flight's check, the order of the reasons, and the paper account's own door.
  Seen failing: 2 January 2027, on main at 64ee44d63, by test: with Friday's record blank, Monday's ticket was bought.
  For the builder: the title starts with fix. Tried on main: with the week's comparison taken out of the one function that asks, the named test and every older test of the tickets are green. Correct that function's own description, which speaks of the week.
  Done when: the named test sees Monday's ticket refused after a blank Friday and the line no longer wanted sold, then a good Monday and Tuesday's ticket bought; and sees Monday's ticket bought after a good Friday, after a Friday with the tickets' side alone priced, and after a blank Thursday that a good Friday settled.
  {id: money-tickets-blank-record-holds-over-the-week-turn; outcome: fl; goal: FL; files: desk/ticket_answers.py, tests/unit/test_tickets_week_turn.py; evidence: records-2027-01-02; check: tests/unit/test_tickets_week_turn.py::test_a_blank_friday_holds_mondays_ticket_and_a_good_monday_lets_tuesdays_go;
      row: RB-1295;
      priority: urgent;
      risk: money;
      size: S;
      model: haiku}
