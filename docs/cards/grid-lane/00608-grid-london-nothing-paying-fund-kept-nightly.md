- [ ] **URGENT The London gold fund is kept each night with its own traded prices as its full history, so a strategy row can be answered on it** Part of RB-1219. URGENT: no London strategy row can be answered while the strategy board finds no London fund held with its dividends in. This takes another road than the set-aside grid-london-board-asks-the-london-rule, which could not land: it changed the board itself, which the frozen strategies are marked against.
  Must be true: the search job keeps, before it searches, the traded prices of a London fund that has its issuer's written word that it pays nothing as that fund's prices with dividends in. The strategy board, unchanged, then answers the gold fund on London's days. A London fund with no such word gets nothing kept and still waits, named. A fund with no traded prices held is left alone. No frozen strategy is marked again. The board's own program is not part of this card. Called by: lab.grind, the search job's own command.
  Seen failing: 30 December 2026: the run of the set-aside box ended blocked on the frozen strategies' marks, and the board still finds no London gold fund held with dividends in.
  Done when: the named test runs the search job on a made-up store, then asks the unchanged board for the gold fund with dividends and gets its traded prices with London as its home, and asks for a London share fund with no such word and is told it waits.
  goal: AG
  {id: grid-london-nothing-paying-fund-kept-nightly; outcome: ag; goal: AG; files: lab/card_london.py, lab/grind.py, tests/unit/test_lab_card_london_kept.py; evidence: his-2026-12-28; check: tests/unit/test_lab_card_london_kept.py::test_the_search_job_keeps_the_gold_funds_traded_prices_as_its_full_history;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku}
