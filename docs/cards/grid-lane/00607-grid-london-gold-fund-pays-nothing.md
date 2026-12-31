- [ ] **URGENT A London row in the physical gold fund is answered, since that fund pays nothing and its traded prices already are its full gain** Part of RB-1219. URGENT: no London fund is held with its dividends, so no London strategy row can be answered; a fund that pays nothing needs no second set of prices.
      Must be true: a row that holds the London physical gold fund reads its traded prices as its prices with dividends, on the desk's written word that it pays no income, with where that word comes from. A London fund with no such word is still refused by name while its dividends are not held. Fetching the paying funds' dividends is not part of this card.
      Seen failing: 30 December 2026, the sealed daily door holds no London-only fund with dividends, so a row in the gold fund waits for data although there is no dividend to wait for.
      Done when: the named test answers a made-up row in the gold fund from traded prices alone, and a row in a London share fund with no such word still waits, naming it.
      {id: grid-london-gold-fund-pays-nothing; outcome: ag; goal: AG; files: lab/card_board.py, tests/unit/test_lab_card_board_pays_nothing.py; evidence: R-RUNGS-9; check: tests/unit/test_lab_card_board_pays_nothing.py::test_a_london_fund_that_pays_nothing_is_answered_from_its_traded_prices;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku; waits: 2027-01-14}
