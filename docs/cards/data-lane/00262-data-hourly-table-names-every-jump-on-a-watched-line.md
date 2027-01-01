- [x] **The hourly table names every impossible price jump on a line the desk watches, not only the first** Part of RB-854. The jumps still left need a person to read them, and the table gives a count and one example, so nobody can tell which other days of a traded line are doubtful.
  Must be true: every day on a watched line that stands over three times, or under a third of, both days beside it with no recorded split is named on the hourly table by line and day.
  Seen failing: 1 Jan 2027, a sorting by hand found six such moves on one traded share and two on another, while the table's row names one day.
  Done when: the test plants two such days on one watched line and reads both days, by line and date, in the table's row.
  {id: data-hourly-table-names-every-jump-on-a-watched-line; outcome: ag; goal: AG; files: desk/quality.py, tests/unit/test_quality_every_jump.py; evidence: his-2026-12-25; check: tests/unit/test_quality_every_jump.py::test_the_table_names_every_jump_on_a_watched_line_not_only_the_first;
      row: RB-854;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
