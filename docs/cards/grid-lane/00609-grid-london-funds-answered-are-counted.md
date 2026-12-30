- [ ] **URGENT One command says how many London funds answer with their dividends in, and names each that does not and why** Part of RB-1219. Re-cuts the set-aside box grid-london-paying-funds-kept-from-own-prices to the part this lane can do: keeping new prices belongs to the data lane, so this box keeps none and only reads what is held.
  Must be true: asked for London funds by name, or for none and so for every London fund of the desk's lists, the desk says how many have prices with dividends in, and names each of the others with its reason. A fund with no word of its dividends and no such prices is never counted. It writes nothing.
  Seen failing: 30 December 2026: the row found no paying London fund's prices with dividends in among those looked at, and there is no command that says which London funds are answered, so the row's own success figure cannot be read.
  Done when: the named test plants made-up prices for a fund that pays nothing, a fund kept with its dividends in and a fund with traded prices alone, and the command counts two of the three, names the third and why, and leaves what is held unchanged.
  goal: AG. The title of the pull request and each commit is a feature (feat), not a repair.
  {id: grid-london-funds-answered-are-counted; outcome: ag; goal: AG; files: lab/card_london.py, tests/unit/test_lab_card_london_count.py; evidence: his-2026-12-28; check: tests/unit/test_lab_card_london_count.py::test_the_command_counts_the_london_funds_that_answer_and_names_the_rest;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
