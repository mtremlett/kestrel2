- [x] **URGENT: each rehearsed stall of a paper order says what the desk stopped, its halts and the lines it parked, and the 15 Dec scene is recorded as seen red with its mend taken out**
  Part of RB-903. Two of the row's must-be-true points are not met: no stall scene asserts what the desk stopped, and nothing records that the 15 Dec scene goes red without the mend of #5754.
  Must be true: the rehearsal's result carries, beside the halts it already carries, what the desk told him in the stretch about lines it parked, in the desk's own words, none when it parked none; it is read from what the desk said and changes nothing the desk does. Every stall scene, the part fill among them, then asserts both: the halts in force (none, in every scene today) and the parked words, naming the lines parked where there are any and asserting none where there are none. No stop, limit, check or order path is changed, and no existing assert is eased.
  The record: a dated section in the decisions page saying that the 15 Dec scenes were run with the mend of #5754 taken out of the order tests' booking step (a scratch copy, never committed: shares with no sell stop over them are skipped even when the run's own fills account for them) and went red, quoting these lines seen on 1 January 2027 on main at 9db474178: both tests of the timed-out buy failed, "AssertionError: assert {} == {'AAPL': 486}" and "AssertionError: assert {} == {'NVDA': 486}", the order tests' own book left empty. With the mend in, both pass. The builder repeats that run before recording it. The section ends with a Check: line naming the test of the timed-out buy that holds the NVDA shares.
  Size: small, about fifteen minutes: one field, one line or two in each scene, one short dated section.
  Seen failing: 1 January 2027, on main at 9db474178: the rehearsal's result has no account of the lines the desk parked.
  Done when: the named test lives a buy accepted and never filled, and finds no halt and the result's parked words equal to what the desk told him of the lines it parked.
  {id: money-stall-scenes-say-what-the-desk-stopped; outcome: fl; goal: FL; files: desk/rehearse.py, tests/unit/test_rehearse_stalls.py, tests/unit/test_rehearse_stalls_parked.py, docs/DECISIONS.md; evidence: records-2027-01-01; check: tests/unit/test_rehearse_stalls_parked.py::test_a_stall_scenes_rehearsal_says_which_lines_the_desk_parked_and_that_it_halted_nothing;
      row: RB-903;
      priority: urgent;
      risk: money;
      size: S;
      model: sonnet}
