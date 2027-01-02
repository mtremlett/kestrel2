- [ ] **At the hand-off the range predicted for a strategy's one-share tickets is written beside its stop lines, once** Part of RB-1277. The plan page's checked gaps of 1 January, goal S5, the step after the range that landed on 2 January.
  Why: the range kept since 2 January is that of the whole account, sized by its weights and after costs. What the ladder's strategies buy on paper is one share a line on a ticket, counted before costs, so their results cannot fairly be set beside it. The fall line already has a one-share form for this reason; the range has none.
  Must be true: a strategy given its stop lines at the hand-off also gets a second range, made by the same sum from its own sealed backtest held at one share a line. One that has bought on its ticket, and whose lines were kept without this range, gets it at the next hand-off, dated that night. It is written once and never replaced. Where it cannot be made, why is said beside the strategy's name, and its stop lines, its first range and its ticket are as they would have been.
  Left alone: every stop line, the first range, every ticket, every rung and mark. The range is told and stops nothing. It asks the ladder no verdict, so his hold on ladder runs (O953) stands.
  Seen failing: 2 January 2027, on main at af17527da: a strategy is handed over and only the whole account's range stands beside its lines.
  Done when: the named test hands over a strategy whose one-share history differs from its whole account's and finds the second range made from the one-share history; takes it away, has the strategy buy on its ticket, and finds it written at the next hand-off with every other line as it was; and finds nothing rewritten on a further night with a different history. A history too short for it, told by name with the ticket still given, is the builder's own added case.
  For the builder: the title starts with feat. The stored name is ticket_range, beside range and ticket. Write it where the tickets' fall line is written, both for a first hand-off and for a strategy that bought earlier, from one reading of the backtest. A fault in the range never becomes a doubt about the ticket's buys.
  {id: rungs-ticket-range-kept-at-one-share; outcome: ag; goal: AG; files: lab/kill_board.py, lab/judge_handoff.py, tests/unit/test_lab_kill_board_ticket_range.py; evidence: records-2027-01-01; check: tests/unit/test_lab_kill_board_ticket_range.py::test_the_range_of_one_share_tickets_is_written_once_beside_the_stop_lines;
      row: RB-1277;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
