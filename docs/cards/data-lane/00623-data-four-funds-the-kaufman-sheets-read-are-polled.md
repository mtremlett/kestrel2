- [x] **Four funds the Kaufman strategies read, DIA, GLD, HYG and JNK, have live prices in the short database, watched and never traded** Part of RB-1171. He ordered the Kaufman strategies coded and tested, and their sheets read these four beside SPY and QQQ. The seventh series they name, the VIX, is already kept in the long database under the name ^VIX. It waits for the open change #8152, which holds the desk's list of lines.
  Must be true: the four stand among the lines the price keeper asks for at every round, each with its dollar currency, its ISIN and the issuer's page it was read from, watched like the five shares already watched so. No rule, ticket, rehearsal or order test may buy one: they are on no list of traded lines. The keeper's least rate of asking follows the count of lines, as now, and its ceiling is not moved.
  Seen failing: 29 Dec 2026, the short database held none of the four, and the goal for the Kaufman data was missed on them.
  Done when: the test finds the four among the lines asked for, each with its ISIN and source, on neither list of traded lines, and the keeper's least rate equal to the count of lines.
  {id: data-four-funds-the-kaufman-sheets-read-are-polled; outcome: ag; goal: AG; files: desk/lines.py, tests/unit/test_lines.py, tests/unit/test_lines_kaufman_four.py; evidence: his-2026-12-29; check: tests/unit/test_lines_kaufman_four.py::test_the_four_funds_the_kaufman_sheets_read_are_polled_and_never_traded;
      row: RB-1171;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
