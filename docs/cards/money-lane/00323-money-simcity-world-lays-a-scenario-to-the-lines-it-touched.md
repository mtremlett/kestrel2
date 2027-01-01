- [x] **URGENT A rehearsed day's scenario explains only the lines it touched, and a broker's fault only a difference it can make** Root-blocker row RB-1272, its last card.
  Why: on a day with a scenario, every line that differs is laid to the scenario, even stray shares on a line it never touched. And a line's own fault explains any difference on it, though a rejected order adds no shares. The night's verdict is what says the desk is safe to trade.
  Must be true:
  - a scenario explains a difference only on a line it touched: one whose bars, rate, shares or resting stop, on either side, are not at the start of the day's run what the morning left;
  - a fault of a line's own order explains it only while the book and the broker hold the same shares of it. The desk reads every fill before the two are compared, so no fault leaves the shares apart;
  - a line with neither, nor a cause still open from before, makes the day one that nobody planted, and the night is red, on a scenario's day as on a plain one.
  Unchanged: how faults and scenarios are dealt and counted, the days lived, every promise and limit, the words of each row, a day apart only for a stranger's shares, a cause carried while its line has no bar or its halt stands, and the test that compares nights of one dealing alone (RB-765).
  Seen failing: 1 January 2027 on main at 57051219f, by test: five shares nobody bought, on a line the scenario never touched, were laid to the scenario.
  For the builder: the title starts with feat. The patterns page names this file: leave it no longer than found. Tried: the morning keeps how each line lies as it ends, and the day compares before it runs. A fault left waiting is no touch: it is judged by the order that met it. One older test holds that stray shares on a scenario's day are the scenario's, though its scenario touched no line: it now holds that the day is nobody's; change nothing else in it. The lane's notes are full: fold an old entry when adding one.
  Done when: the named test lives such days: the scenario's own shares are its own, five more on another line are nobody's, and so are five on the very line whose order was rejected, filled in part, or lost with the desk.
  {id: money-simcity-world-lays-a-scenario-to-the-lines-it-touched; outcome: fl; goal: FL; files: desk/simcity_world.py, tests/unit/test_simcity_world_scenario_lines.py, tests/unit/test_simcity_world_cause_by_line.py; evidence: records-2027-01-01; check: tests/unit/test_simcity_world_scenario_lines.py::test_simcity_world_lays_a_difference_to_a_scenario_only_on_the_lines_it_touched;
      row: RB-1272;
      priority: urgent;
      risk: code;
      size: M;
      model: opus}
