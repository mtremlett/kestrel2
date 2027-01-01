- [ ] **After a big fall an incubating strategy buys nothing until his restart rule lets the desk buy again**
  Part of RB-1255. The plan page's MONEY piece 5, the limits that never run on the order path. His restart rule of 22 December is asked by the desk's own daily buys, the four-line holding and the tickets; an incubating strategy's buy goes past it. The row's other half, the cause he wrote kept in the backup and the rehearsal's copy, is in other lanes' files and stays on the row.
  Must be true: once the desk's own records have stood at or past the big-fall limit, an incubating strategy's buy is refused by name, in the same words the desk's other buyers are given, until the rule is met or he releases the fall. A cause that cannot be read refuses it too. A sale is never held, and a desk that never fell that far buys as today. The rule is worked out by the one home it has now, under the same pot as the desk's own buys, never a second copy.
  Seen failing: 1 Jan 2027, by test on main: a desk 40,000 pounds down, seven trading days after the fall and with no cause written, still fills an incubating strategy's buy.
  Done when: the test named in check: lives one morning of the desk's own trading day five ways. With a fall short of the limit the buy fills. With a fall past it the buy is refused in the restart rule's words, and again when the cause is written in a form that cannot be read. With his release it fills. The share bought then is sold the next day though the fall is back in force.
  {id: money-incubation-asks-the-restart-rule-after-a-big-fall; outcome: fl; goal: FL; files: desk/incubation.py, desk/day.py, tests/unit/test_incubation_restart.py; evidence: his-2026-12-22; check: tests/unit/test_incubation_restart.py::test_an_incubating_buy_waits_for_the_restart_rule_after_a_big_fall_and_its_sale_never_does;
      row: RB-1255;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
