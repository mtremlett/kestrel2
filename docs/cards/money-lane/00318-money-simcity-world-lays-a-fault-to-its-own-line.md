- [ ] **URGENT A rehearsed day on which the book differs is put down to a broker's fault only on the line that met it** Root-blocker row RB-1272.
  Why: when any order meets a planted fault, the night names every difference of that day after the fault, whichever line differs. So a difference nobody planted is excused as a rejected order on another line, and the night stays green on it. On 31 December 2026 it also filed days under the wrong cause: a stop cancelled by hand on one line was told as a part fill on another.
  Must be true: a fault explains a difference only on the line whose order met it that day. On a day with a scenario, a difference no fault explains is the scenario's, as now. On a plain day every line that differs must have met a fault or carry a cause still open from before; if one does not, the day is told as one with no fault planted, which turns the night red. A day apart only for a stranger's shares is still the stranger's.
  Unchanged: how faults are dealt and counted, the days lived, every promise and limit, and the words of each row.
  Seen failing: 1 January 2027 on main at 7c9c25341, by test: five shares nobody bought, on a line with no order that day, were told as REJECT and as PARTIAL, for a fault on another line.
  Done when: the named test lives a day with such shares while another line's order is rejected, or part-filled: on a plain day it is nobody's, on a scenario's day the scenario's. A trial on main was green with the older morning tests.
  For the builder: this file has had many fixes in the patterns page's window, so leave it no longer than found; the trial was six lines over. Tried: the pretend broker counts each fault met by its line beside the total, and the day asks that count. The lane's notes are full: fold an old entry when adding one.
  {id: money-simcity-world-lays-a-fault-to-its-own-line; outcome: fl; goal: FL; files: desk/simcity_world.py, tests/unit/test_simcity_world_cause_by_line.py; evidence: records-2027-01-01; check: tests/unit/test_simcity_world_cause_by_line.py::test_a_fault_on_one_line_never_explains_a_book_that_differs_on_another;
      row: RB-1272;
      priority: urgent;
      risk: code;
      size: S;
      model: opus}
