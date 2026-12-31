- [ ] **The hourly table names each recorded big move whose price a database does not hold as recorded** Part of RB-1120.
  Must be true: for each of the two price databases, the table counts the recorded moves whose held closing price on that day differs from the recorded one, and names the first with its day. A move held as recorded is not counted. No price and no record is changed.
  Seen failing: on 31 Dec 2026 on main the table checks recorded splits against the prices and never recorded moves, so a database can disagree with a recorded move and nobody is told.
  Done when: the test records a move at a price the database does not hold and reads it named for that line and day, then records the held price and reads none.
  {id: data-hourly-table-names-a-recorded-move-not-held; outcome: ag; goal: AG; files: desk/quality_twins.py, tests/unit/test_quality_moves.py; evidence: records-2026-12-31; check: tests/unit/test_quality_moves.py::test_the_hourly_table_names_a_recorded_move_a_database_does_not_hold;
      row: RB-1120;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
