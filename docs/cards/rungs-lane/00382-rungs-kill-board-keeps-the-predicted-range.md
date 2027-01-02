- [x] **At the hand-off the range of results a strategy's own history predicts is written beside its stop lines, once** Root-blocker row RB-1277.
  Why: a strategy handed to paper has its stop lines kept, made from its own backtest, but nothing says what result to expect, so one doing far better or worse than its history is not seen until it breaks a line.
  Must be true: when a strategy's lines are written its range is written beside them: over every stretch of sixty sessions of the same sealed backtest the lines are made from, the gain or loss under which one stretch in twenty falls and the one above which one in twenty rises, with the number of sessions and the day. Once written it is never made again. A history too short for it, or a fault in making it, is named, and the lines are kept all the same.
  Not covered: a strategy whose lines were kept before there were ranges. Its range would need its backtest run again, and no run on real strategies is allowed while the ladder is being proved.
  Left alone: every stop line, its figure and its day, every pass mark, and who gets a ticket. The range is told and stops nothing: no ticket waits for it.
  The ladder: these files lie outside its mark, which a trial of this change left the same on main at 984689e57; no answer moves.
  Seen failing: 1 January 2027, on main at 984689e57: no predicted range is written beside the lines.
  Done when: the named test, through the hand-off's own command, finds the range its own sum gives from the same backtest, and the file unchanged when the night runs again.
  For the builder: the title starts with feat.
  {id: rungs-kill-board-keeps-the-predicted-range; outcome: ag; goal: AG; files: lab/kill_board.py, lab/judge_handoff.py, tests/unit/test_lab_kill_board_range.py; after: rungs-cost-line-marked-one-share-and-an-old-one-replaced-once, rungs-answer-over-three-months-old-asked-again; evidence: records-2027-01-01; check: tests/unit/test_lab_kill_board_range.py::test_a_strategy_handed_to_paper_has_its_predicted_range_written_once_beside_its_stop_lines;
      row: RB-1277;
      priority: normal;
      risk: money;
      size: M;
      model: opus}
