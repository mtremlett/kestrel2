- [ ] **URGENT A frozen strategy that now trades at another time, price or sum is told as moved, and a swap of fund never stops the others being compared** Row RB-984, its clauses 2 and 3.
  Why: the record kept of each strategy digests its days, its funds and their weights alone. A change of fill time, of fixed sum or of warm-up therefore reads as the same, and a reader would mark it again as no new try.
  Must be true:
  - the digest of each session also holds how the strategy trades it: at that close or not, the price its trades are filled at, its closes, whether it trades a fixed sum, which days it may trade where its rule says so, and whether it has warmed up by then. A change of any of them reads as moved from its first session that differs, a new try, for that row alone;
  - the record names each series of bars read, by its venue and symbol, as traded or with dividends, with a digest of its own. Two records are refused, naming the series, where one that both read differs. A series only one of them read refuses nothing: a row swapped to a fund no other row reads is told as moved and the rest as the same. Two records with no series in common are refused;
  - a row nothing changed reads the same.
  Left alone: the board's own module, which every frozen mark covers, so a line changed there makes them all stale. The digest is made here, from what the board already hands back. No mark, row or rung changes, and no return, rung or verdict is worked out or read.
  Seen failing: 1 January 2027, on main at 3a73f40ea, through the command on three made-up rows: changes of the fill time, the sum, the warm-up and one session's price all read the same, and a swap to a fund no other row reads refused all three.
  For the builder: the older tests hand in stand-in rows with no prices or fills and one name for all bars: give them both, and loosen nothing they check. The lane's notes are at their line limit: fold an old entry when adding one. About fifteen of the builder's minutes.
  Done when: the named test, through the command and the board's real reading of made-up rows, changes one row five ways and each time finds it moved and the other two the same, then changes one bar that both records read and finds them refused.
  {id: rungs-card-same-tells-a-change-of-fill-sum-or-price; outcome: ag; goal: AG; files: lab/card_same.py, tests/unit/test_lab_card_same_price_and_time.py, tests/unit/test_lab_card_same.py, tests/unit/test_lab_card_same_command.py; evidence: records-2027-01-01; check: tests/unit/test_lab_card_same_price_and_time.py::test_lab_card_same_price_and_time_a_row_is_told_as_moved_alone_and_other_bars_are_refused;
      row: RB-984;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
