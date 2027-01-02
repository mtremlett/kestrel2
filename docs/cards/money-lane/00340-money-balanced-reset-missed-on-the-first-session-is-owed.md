- [ ] **A month-end re-set the month's first session could not make is made on the next session, not lost for a month** Root-blocker row RB-1263. The four-line holding's first re-set is Mon 1 Feb.
  Must be true: when the month's first session could not re-set the holding, each line then held is owed its re-set on the later sessions of that month: same aim, sales first, once. It holds for a round that never ran, a lost broker link and a line short of its last bar. Once one session has worked the re-set out, nothing is owed but what the order cap put off, as today.
  Left alone: the aims, the band, the order cap, the restart rule after a big fall, every limit, and a line the holding sold since the month end, which still waits for the next one. A line first bought in the month is owed nothing.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: on the second session neither the line over its aim is sold nor the one under it topped up, for each of the three causes.
  Done when: the named test finds both orders on the second session and none on the third, for each cause, and the older tests of the holding stay green.
  For the builder: the title starts with feat. Tried on main and green with the older tests: one small file in the desk's folder holds the month end last worked out, written once the aims are had, and the list of lines owed reads it.
  {id: money-balanced-reset-missed-on-the-first-session-is-owed; outcome: fl; goal: FL; files: desk/balanced.py, tests/unit/test_balanced_reset_missed.py; evidence: records-2027-01-01; check: tests/unit/test_balanced_reset_missed.py::test_a_re_set_the_months_first_session_could_not_make_is_made_once_on_the_next;
      row: RB-1263;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
