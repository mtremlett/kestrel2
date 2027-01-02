- [ ] **The American shares wanted on paper are listed with their broker facts, and none can be traded from the list**
      This is owed piece D3-1 of the paper list of fifty London and fifty American lines. Part of RB-1128. It is the cut again of the set-aside box data-american-lines-wanted-with-facts, which named nothing that ran it: this list is itself a command.
      Must be true: one command prints each American share wanted on paper with its broker number, its money and where that fact was proven (the paper broker's answers of 28 December), at most fifty of them, and no order path can trade a line because it is on this list.
      Seen failing: on 1 January 2027 the paper broker had accepted fifty American lines on 28 December, forty-three of them are on no list in the program, and no command names them.
      Done when: the test shows the command names all forty-three with their broker numbers, money and proof date, and that none of them is a line the desk can trade.
      Called by: desk.lines_wanted, its own command.
      {id: data-american-shares-wanted-listed-by-one-command; outcome: ag; goal: enabler; files: desk/lines_wanted.py, manifest/data.toml, tests/unit/test_lines_wanted_us.py; evidence: his-2026-12-28; check: tests/unit/test_lines_wanted_us.py::test_one_command_lists_the_american_shares_wanted_with_their_facts_and_none_is_tradable;
      row: RB-1128;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
