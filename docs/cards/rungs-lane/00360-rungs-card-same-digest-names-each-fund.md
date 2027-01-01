- [x] **URGENT A frozen strategy switched to another fund at the same weight is told as moved, not as the same** Row RB-984, its clause 2.
  Must be true: the digest kept for each session of a row holds, for every column of its weights, the name of the fund that column is, beside the weight. So a row switched from one fund to another at the same weight reads as moved from its first session that differs, a new try, and a row nothing changed reads the same. Where the names and the columns are not as many, the command stops with a plain error and writes no record. Two records made on different bars are refused as now.
  Seen failing: 1 January 2027, on main at 55cc19c96, three made-up rows were kept twice, the third switched from a gold fund to a bond fund in between, with both funds read each time. The command said all three were the same.
  For the builder: do not touch the board's own module. It is part of what every frozen mark covers, so one line changed there makes every frozen strategy's mark stale. Take the funds from the row itself, read the way the board reads it, in the board's own order: the market first, the row's other funds, cash last. The older tests of this module plant holdings with no fund names and rows that have no file: give them names and made-up rows, and loosen nothing they check. Change no mark and no row, and work out no return, rung or verdict. The lane's notes are at their line limit: fold an old entry when adding one. Small, about ten of the builder's minutes.
  Done when: the named test, through the command itself and the board's real reading of made-up rows, finds the switched row moved and the other two the same.
  {id: rungs-card-same-digest-names-each-fund; outcome: ag; goal: AG; files: lab/card_same.py, tests/unit/test_lab_card_same_funds.py, tests/unit/test_lab_card_same.py, tests/unit/test_lab_card_same_command.py; evidence: records-2027-01-01; check: tests/unit/test_lab_card_same_funds.py::test_lab_card_same_funds_a_row_switched_to_another_fund_at_one_weight_has_moved;
      row: RB-984;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
