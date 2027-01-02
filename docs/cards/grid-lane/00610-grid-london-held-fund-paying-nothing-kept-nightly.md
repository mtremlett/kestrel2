- [x] **URGENT The held London S and P 500 fund, which pays nothing, is kept with its full prices each night** Part of RB-1219. URGENT: no London strategy row can be answered without a price with dividends, and this fund is skipped. Re-cuts the set-aside grid-london-funds-that-pay-nothing-judged-as-traded and grid-london-board-asks-the-london-rule without touching the strategy board, whose frozen marks a lane may not rewrite.
  Must be true: the search job keeps the full price history of every held London fund that pays nothing, whether it is on the research list or only on the desk's own list. A day withdrawn from the traded prices is withdrawn from the full ones too.
  Seen failing: 30 Dec 2026, read on main: the job looks only along the research list, and the S and P 500 fund he holds is not on it, so it never gets a full history.
  Done when: the named test runs the search job on made-up traded prices for that fund, reads the same prices back as its full history, and sees a withdrawn day leave both.
  goal: AG
  {id: grid-london-held-fund-paying-nothing-kept-nightly; outcome: ag; goal: AG; files: lab/card_london.py, tests/unit/test_lab_card_london_held.py; evidence: his-2026-12-27; check: tests/unit/test_lab_card_london_held.py::test_the_search_job_keeps_a_held_fund_off_the_research_list_that_pays_nothing;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
