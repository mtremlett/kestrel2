- [x] **The holding's research replay sets the shares it aims at beside the shares paper really bought**
  Root-blocker row RB-1234. Plan of 31 December, item 3, second step. The range paper must end in is drawn from this replay's days, so paper must be holding what the replay holds. Nothing compares the two.
  Must be true: the replay's own command, given the data folder and the word paper, reads the desk's ledger, the desk's kept daily bars and the pound rate kept for the day. For each of the four lines it takes the first day paper bought it and tells one line: its name, that day, paper's shares and the replay's own aim for the month end before, at the desk's capital. A line whose two figures differ by more than the re-set's own band (its one home, 2 in 100 of the capital) is off. The last line says how many of the lines agree and names each that is off; one off ends the command 1, none ends it 0. With no buy of the holding on the ledger it says so, ends 0, and never says that anything agrees. It keeps no file, judges no edge and moves no mark. Asked with nothing, 1 or 2, the command does what it does today.
  Seen failing: on main at 0fc92e584 the command refuses the word: "costs are charged once (1) or twice (2), not paper".
  Done when: the named test asks before any buy, then after the desk's own first morning finds four lines and 4 of 4 agreeing, then halves each line's kept shares in turn and finds that line named, and no file made.
  {id: rungs-holding-replay-beside-papers-shares; outcome: ag; goal: AG; files: lab/balanced_replay.py, tests/unit/test_lab_balanced_replay_paper.py; evidence: his-2026-12-31; check: tests/unit/test_lab_balanced_replay_paper.py::test_papers_real_buys_are_set_beside_the_replays_own_aim_line_by_line;
      row: RB-1234;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
