- [x] **URGENT The measured cost of paper's fills counts for the A-GATE only when those fills reach into the sixty sessions, its failing test handed over with it**
  Part of RB-1176. Replaces rungs-fill-cost-counts-only-from-inside-the-sixty. The A-GATE's fourth demand asks that paper's measured costs over the sixty sessions stay within 1.25 times the model's. The kept record names the last day its fills reach, and the gate never reads that day: a verdict from fills made before the sixty began meets the demand months later. It can start now: no file it needs is held.
  Must be true: once the sixty have begun, the fourth demand counts the kept cost only when the last day of its fills is the first of the sixty sessions or later. For an earlier day, or a record that names no day, the demand is not met, the reason names the day the fills end where there is one, and the wanting line asks for a cost measured inside the sixty sessions. Before the first of the sixty there is nothing to compare with, and it says what it says today. All else it asks it still asks: a range for the frozen list written before, the sixty sessions, the gain inside the range, the verdict within. No mark or limit moves. The two older tests that keep a cost with no day give it a day inside their sessions, and lose no assertion.
  Past faults: the set-aside box was sound but was handed over with no failing test, so no builder was started on it.
  Seen failing: 31 December 2026, on main, with all else met, a cost whose fills end on 11 January meets the demand for sixty sessions that begin on 12 January. The record kept today says within on 17 fills that end on 29 December, before any of the sixty.
  Done when: the named test meets the demand with fills that end on the first session and on the last, and is refused with fills that end the day before the first, which it reads by name, and with a record that names no day.
  {id: rungs-fill-cost-must-reach-into-the-sixty; outcome: ag; goal: AG; files: lab/feasibility.py, tests/unit/test_lab_feasibility_fill_days.py, tests/unit/test_lab_feasibility_range.py, tests/unit/test_lab_feasibility.py; evidence: his-2026-12-29; check: tests/unit/test_lab_feasibility_fill_days.py::test_a_cost_verdict_counts_only_when_its_fills_reach_into_the_sixty_sessions;
      row: RB-1176;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
