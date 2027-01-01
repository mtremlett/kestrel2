- [ ] **URGENT The night's data line says how many London funds answer** Part of RB-1219. The count exists today only as a command run by hand, so the night never says it.
  Must be true: the line the research refresh ends with says "N of M London funds answer", N and M being the very count the London funds command makes over every London fund of the desk's lists, read after the night's prices are in. No second way of counting, and no new broker or web call. When the count could not be made, the line says it could not tell and the night carries on.
  Seen failing: 1 January 2027, on main: a night over a store holding one London fund's prices ends its line with the refreshed, added and parked counts and says nothing of London funds.
  Done when: the named test plants one answering London fund, runs the night, and finds in its line the same two figures the command then gives.
  Build: use the London funds command as it stands and read its first line, changing nothing of it (its module is another lane's). Load that module by name inside the night, as the broad-kinds step does, never by an import line. Put the count ahead of the noon rates words, so the line still ends as it did. The night's function stands at the function line cap and its module close under the file cap: do this in a small function of its own and fold lines elsewhere in the same module as needed, raising no cap.
  goal: AG. The title of the pull request and each commit is a feature (feat), not a repair.
  {id: data-night-line-says-london-funds-answering; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe_london_count.py; evidence: his-2026-12-28; check: tests/unit/test_lab_universe_london_count.py::test_the_nights_data_line_says_how_many_london_funds_answer;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
