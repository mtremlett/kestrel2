- [ ] **The best strategies for each kind of weather are written where the desk can read them, with the kinds short of five named**
  Part of RB-1118. The plan page's checked gaps of 1 January, goal S6, its fourth step. Why: the ranking by weather is kept in the ladder's own record and printed in a note. The desk may not read the ladder's code, so no round can write down which strategies the weather would have chosen, which is the step that waits for this one.
  Must be true: each run of the ranking also writes one small file in the desk's own folder, whole and swapped in, so a reader never meets half of it. It holds the session it was read at, the weather then, the placed strategies of each of the four kinds in their order, how many places each kind short of five still needs, and whether the ladder that gave the answers is proved. A kind with nobody has an empty list and needs five; it is never filled. The next run replaces it. A run that fails leaves the file before it as it was, with its own day.
  Left alone: who is ranked, who is placed, who may trade, every ticket and every mark. Nothing reads the file yet and no order moves by it. No file of the ladder's mark changes. The attack run does cover the ranking's file, so the command that tries the attacks is run once after this lands.
  Seen failing: 2 January 2027, on main at cc5a3959b: after a run on made-up prices no such file is in the desk's folder.
  Done when: the named test ranks one made-up strategy on a rising market, and finds the file with that day, the weather up, the strategy in its place, four places still needed there and five in any kind with nobody, and the ladder told as not proved. A second run on a falling end replaces the day and the weather.
  {id: rungs-best-by-weather-written-for-the-desk; outcome: ag; goal: AG; files: lab/judge_top.py, tests/unit/test_lab_judge_top_choice.py; evidence: his-2026-12-28; check: tests/unit/test_lab_judge_top_choice.py::test_each_kinds_best_and_the_places_it_lacks_are_written_for_the_desk;
      row: RB-1118;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
