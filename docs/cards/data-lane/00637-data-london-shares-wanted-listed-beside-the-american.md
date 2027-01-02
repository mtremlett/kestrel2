- [ ] **The command that lists the American shares wanted on paper lists the London ones too, as not yet asked** Root-blocker row RB-1128, his words of 28 December: a hundred tickers, fifty in London. Replaces data-american-lines-wanted-with-facts, whose American list is on main already by another card (#9761).
  Must be true: the same command prints a row for each London share wanted: market, ticker, money and the words not asked, for the paper broker has not been asked of them; the next card asks. With the London lines traded today they come to fifty or fewer. None is a line of the instrument master, so no order can name one.
  The shares, large companies of many trades, chosen with no strategy's result looked at: AZN SHEL HSBA ULVR BP. GSK RIO REL DGE BATS LSEG NG. LLOY BARC BA. RR. GLEN CPG AAL PRU VOD TSCO STAN NWG AHT EXPN SSE III IMB SGE SMT LGEN. Left alone: every line traded today, the American list and the store.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the command lists 43 American shares and no London one.
  Done when: the named test finds each London share once, in pounds, as not asked, none tradable, and the American rows unchanged.
  For the builder: the title starts with feat. Write no broker number for a London share: none is known.
  {id: data-london-shares-wanted-listed-beside-the-american; outcome: ag; goal: AG; files: desk/lines_wanted.py, tests/unit/test_lines_wanted_london.py; evidence: his-2027-01-02; check: tests/unit/test_lines_wanted_london.py::test_the_same_command_lists_the_london_shares_wanted_as_not_yet_asked_and_none_is_tradable;
      row: RB-1128;
      priority: normal;
      risk: code;
      size: S;
      model: haiku}
