- [x] **The four-line holding's replay keeps its daily gains at twice the true costs too, the first book the whole-pot test needs**
  Part of RB-1156, first step of the file of books the whole-pot test reads. The A-GATE's third demand is a pot that passes at twice true costs. The replay keeps its days at true costs only, so no honest file can be made from them.
  Must be true: asked for twice the costs, the replay charges every trade twice what the judge's one cost table says, changes nothing else, and keeps the whole pot's gain of each session, by day, in a file of its own whose words say the costs are twice the true ones. That file is written once and never written over; a later run that differs is told and not kept. Its days are the same days as those kept at true costs. The answer and the days at true costs, and a run not asked for twice, stay exactly as they are. Costs under the true ones, or not a number, are refused. No list is frozen and nothing is judged here; joining these days to the market's in one file is the next card.
  Seen failing: read on main on 31 December 2026: the replay charges the table once, with no way to ask for more, and the judge's folder holds no book for the pot at any costs.
  Done when: the named test replays made-up lines at both levels and finds the same days in each file, the costs paid at twice near double, the end worth less, the true-costs files unchanged to the byte, and a second, different run refused a place.
  {id: rungs-four-line-replay-kept-at-twice-costs; outcome: ag; goal: AG; files: lab/balanced_replay.py, tests/unit/test_lab_balanced_replay_twice.py; evidence: his-2026-12-31; check: tests/unit/test_lab_balanced_replay_twice.py::test_the_replay_at_twice_true_costs_keeps_its_own_days_and_leaves_the_true_ones_alone;
      row: RB-1156;
      priority: high;
      risk: money;
      size: S;
      model: sonnet}
