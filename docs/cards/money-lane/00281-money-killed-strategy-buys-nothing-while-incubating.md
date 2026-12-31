- [x] **A strategy the ladder has killed buys nothing while it incubates, and still sells**
  Root-blocker row RB-1233: a killed strategy still buys while incubating. Part of step 5 of the plan of 31 December: the limits that never run. The round reads the file of killed strategies and bars the desk's own rules named there. It does not tell the incubation's round, so an incubating rule named in the same file still buys, and nothing says so.
  Must be true: an incubating rule that the file of killed strategies names sends no buy. The morning's list names the order and says the rule met its kill condition. What the rule already holds is still sold when its own rule says so. An incubating rule the file does not name buys as today. The desk's own rules, the zoo and the judged strategies' tickets are left as they are. No limit, size or stop changes, and the gate is not touched.
  Seen failing: on main at 684b45a83 London's round with one incubating rule, named in the file of killed strategies, sent its buy to the pretend broker. Neither that file nor the incubation's is on the paper desk today, so no real order is known to have gone this way.
  Done when: the named test lives London's round on made-up prices: with another strategy killed the rule buys; with the rule killed nothing is sent and the morning's list says why; and a rule killed after it bought sells all it holds.
  {id: money-killed-strategy-buys-nothing-while-incubating; outcome: fl; goal: FL; files: desk/rounds.py, desk/incubation.py, tests/unit/test_rounds_killed_incubating.py; evidence: his-2026-12-31; check: tests/unit/test_rounds_killed_incubating.py::test_a_killed_strategy_buys_nothing_on_the_incubations_side_and_still_sells;
      row: RB-1233;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
  The builder's note: do not drop the killed rule from the rules the round hands on, or what it holds would never be sold. Mark it as killed where the round reads both files, and refuse its buy alone in the incubation's round. A trial of this, two files and about six lines, was green on the named test, ten neighbouring test files and the fast check.
