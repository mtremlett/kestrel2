- [ ] **The night's source count says how many daily bars of the last thirty trading days are still free with no refusal from the broker on record** Part of RB-1181. URGENT: the row is urgent and ranked first, and it asks for the last thirty days to be asked again; today the night counts only the last day, so nobody can see how much is left to ask.
  Must be true: beside what it says today, the night's source count says for each venue how many daily bars of its last thirty trading days are not the broker's and have no refusal from the broker on record, and on how many lines. A broker that was not heard is no refusal, and the copies with dividends in are not counted. It only counts: what makes the night green or red is unchanged, and no price is asked or written.
  Seen failing: 30 Dec 2026, read from the price store: 29,395 American daily bars on 3,216 lines and 3,816 London daily bars on 357 lines were free with no refusal on record over the last thirty trading days, and the night's count said nothing of it.
  Done when: the named test keeps a line with one unexplained free day, a line with a refused free day and a line with an unexplained free day older than thirty trading days, and the count says one bar on one line.
  Measured on main: 29395 US and 3816 LSE bars at 36ff836b6
  {id: data-source-count-says-free-days-over-thirty-sessions; outcome: fl; goal: FL; files: lab/source_audit.py, tests/unit/test_lab_source_audit_thirty.py; evidence: his-2026-12-29; check: tests/unit/test_lab_source_audit_thirty.py::test_the_count_says_the_free_bars_of_the_last_thirty_sessions_with_no_refusal;
      row: RB-1181;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
