- [ ] **URGENT A ladder row may name London funds and is answered on London's sessions** Part of RB-1032. Re-cut of the set-aside box grid-row-may-hold-london-funds, which gave no failing test; the pick that fails its own test is left for a later box. URGENT: 27 researched pages wait for London funds. Called by: lab.card_rows
  Must be true: a card row whose funds are all London funds of the desk's list is judged on London's sessions, its own prices kept as the store holds them. The market and the cash beside it are New York funds: on each London day they show their last New York close from an earlier day, never one not yet known, and their opens are placed the same way. A row of United States funds holds what it held. A row mixing the two markets still waits, saying it names two markets.
  Seen failing: 28 Dec 2026, read on main: the board lists only United States funds, so a London fund is told as no fund of the desk's list.
  Done when: the named test plants one London fund beside New York market and cash funds and finds London's days, the London fund's own closes, New York's earlier closes for the market and cash, and a row of both markets still waiting.
  {id: grid-row-may-hold-london-funds-recut; outcome: ag; goal: AG; files: lab/card_board.py, tests/unit/test_lab_card_board.py; evidence: his-2026-12-22; check: tests/unit/test_lab_card_board.py::test_a_row_of_london_funds_is_answered_on_london_sessions;
      row: RB-1032;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
