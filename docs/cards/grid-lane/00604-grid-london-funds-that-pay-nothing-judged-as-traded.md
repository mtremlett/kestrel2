- [ ] **URGENT A London fund that pays nothing is judged on its traded prices** Part of RB-1219. URGENT: no London fund is held with dividends in, so a strategy row naming one that pays none waits for data that will never exist.
  Must be true: the card board reads the traded prices of a London fund that pays no dividend, for the gold fund SGLN and the accumulating S and P 500 fund VUAG, each with its issuer's word written beside it (physical gold pays no income; an accumulating share class pays none out). A fund the builder cannot confirm so from the issuer stays off. A London fund with no such word, held with no dividends, is still refused by name. The dividends of the funds that do pay are not part of this card.
  Seen failing: 30 Dec 2026, read on the sealed daily prices: none of the London-only funds is held with dividends in, and the board asks for that form of every fund it holds. Done when: the named test gives the board made-up traded prices for both funds and gets them back as their gains, and a paying fund held only as traded is refused by name.
  goal: AG
  {id: grid-london-funds-that-pay-nothing-judged-as-traded; outcome: ag; goal: AG; files: lab/card_board.py, tests/unit/test_lab_card_board_london_payers.py; evidence: his-2026-12-27; check: tests/unit/test_lab_card_board_london_payers.py::test_a_london_fund_that_pays_nothing_is_judged_on_its_traded_prices;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku; waits: 2027-01-14}
