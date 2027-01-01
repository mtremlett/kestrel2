- [x] **The cards the engine cannot yet run are counted by the part it lacks, the commonest first** Part of RB-628. He asked that each read card become its own test, and that the part most often missing be built next.
  Called by: lab.card_missing, its own command.
  Must be true: given a folder of drafted rows, one command says how many the engine can run and, for the rest, each missing part with how many rows need it, the commonest first. It writes nothing and passes no row the engine refuses.
  Seen failing: 31 Dec 2026, read on main: a drafted row is refused one at a time by name, and nothing counts which missing part holds back the most cards.
  Done when: the named test plants one row the engine can run and three it cannot, two of them for the same part, runs the command, and reads that part first with two rows.
  goal: AG
  {id: grid-cards-the-engine-cannot-run-are-counted-by-missing-part; outcome: ag; goal: AG; files: lab/card_missing.py, manifest/grid.toml, tests/unit/test_lab_card_missing.py; evidence: his-2026-12-22; check: tests/unit/test_lab_card_missing.py::test_the_missing_parts_are_told_commonest_first;
      row: RB-628;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
