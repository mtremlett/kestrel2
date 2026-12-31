- [ ] **URGENT A London strategy row on a fund that pays nothing is answered through the London rule** Part of RB-1219. URGENT: no London strategy row can be answered while the board asks every fund for a separately kept price with dividends. Replaces grid-london-row-reads-the-paying-nothing-word.
  Must be true: the strategy board reads a London fund's prices with dividends through the London rule, a fund the desk itself trades included and judged on London's days, so a fund that pays nothing is answered and a fund with no word of its dividends waits, saying so. New York funds are read as before.
  Seen failing: 30 Dec 2026: the board asks every fund for a separately kept price with dividends, which no London fund holds.
  Done when: the named test asks the board for a London fund that pays nothing and gets its traded prices and London as its home, and for one with no word of its dividends and is told it waits for that word.
  It starts once the London rule and the London rows' own change to the board have landed.
  goal: AG
  {id: grid-london-board-asks-the-london-rule; outcome: ag; goal: AG; after: grid-london-fund-paying-nothing-is-answered; files: lab/card_board.py, tests/unit/test_lab_card_london.py, tests/unit/test_lab_card_london_row.py; evidence: his-2026-12-28; check: tests/unit/test_lab_card_london_row.py::test_the_board_reads_a_london_fund_through_the_london_rule;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku; waits: 2027-01-14}
