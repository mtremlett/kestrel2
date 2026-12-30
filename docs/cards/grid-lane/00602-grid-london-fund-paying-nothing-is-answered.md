- [ ] **URGENT A London fund that pays nothing is answered on its own traded prices, and one with no word of its dividends is refused by name** Part of RB-1219. URGENT: no London strategy row can be answered while every London fund waits for a price with its dividends in, and a fund that pays nothing needs none: its traded price already is that price.
      Must be true: a London fund with a written word from its issuer that it pays nothing is given its traded prices as its prices with dividends. One with prices kept with dividends in is given those. One with neither is refused by name, never guessed. A London fund the desk itself trades counts here, though it is not on the research list. The written list holds at least the accumulating S&P 500 fund and the physical gold fund, each with the issuer's own words and the day they were read.
      Seen failing: 30 Dec 2026: of the 318 funds only London trades, none held prices with dividends, so each such row waits, a fund that pays nothing among them.
      Done when: the named test gives a made-up store and finds a fund that pays nothing answered on its traded prices, a paying fund answered on its kept prices with dividends, and a fund with neither refused by name.
      The builder reads each issuer's page and quotes it; a fund whose page cannot be read is left off the list. The list is lab/card_london.toml, one table a fund, with the keys word and read. The accumulating S&P 500 fund is a line of the desk's own (desk.lines.LINES), not of the research list. Fetching and keeping the paying funds' prices is not this box: the nightly keeper is another lane's file.
      {id: grid-london-fund-paying-nothing-is-answered; outcome: ag; goal: AG; files: lab/card_london.py, lab/card_london.toml, manifest/grid.toml, tests/unit/test_lab_card_london.py; evidence: his-2026-12-28; check: tests/unit/test_lab_card_london.py::test_a_london_fund_that_pays_nothing_is_answered_on_its_traded_prices;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku}
      Called by: grid-london-row-reads-the-paying-nothing-word
