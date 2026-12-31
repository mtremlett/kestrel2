- [ ] **URGENT The desk asks the rungs' known answers each trading morning, on last night's prices, so the pre-flight can say READY on a Monday too**
  Root-blocker row RB-1241. Plan of 31 December, piece 1(b). It moves the start that #9252 put at 21:05.
  Must be true: the first round from 06:00 on a UK clock each day starts the known answers once, on their own, without the round waiting for them, so a run of some fourteen minutes is kept before the 07:15 pre-flight; a round before 06:00, or from 08:00 on, starts none, and a second morning round starts no second run. A start that fails is noted, the round goes on, and the next round before 08:00 tries again. A rehearsal and a pretend day start none, as now. No check of the pre-flight, no age it allows, no order, halt or pass mark moves: a missing, old or faulty run is still named not ready, and prices the night did not bring still make the run say so.
  Seen failing: on main at c001bb559, a made-up week of the desk's own rounds: on Friday and on Tuesday the pre-flight says no paper ticket can be made, the prices ending a session early, as the run was made at 21:05 before the night's refresh; on Monday it says the known answers were not run in the last day, as the desk has no weekend rounds.
  Done when: the named test lives a Thursday to a Tuesday and each of the three mornings' pre-flights reads a run of the last day with every planted answer right.
  Not enough alone: this card does not give a READY morning while the other cause stands, the night leaving the tickets' United States dividend prices a session short (RB-1215, DATA); until that is mended the run rightly says no paper ticket can be made.
  {id: paper-known-answers-asked-before-the-mornings-check; outcome: fl; goal: FL; files: desk/answers_start.py, manifest/paper.toml, tests/unit/test_answers_start.py, tests/unit/test_answers_start_morning.py; evidence: his-2026-12-31; check: tests/unit/test_answers_start_morning.py::test_every_mornings_preflight_finds_a_run_of_the_last_day_on_the_last_sessions_prices;
      row: RB-1241;
      priority: urgent;
      risk: money;
      size: S;
      model: sonnet}
  Called by: desk/running_say.py, which this card does not touch, so the function the rounds call keeps its name. The settled test in tests/unit/test_answers_start.py says evening and moves with this card to the morning's hours, keeping each thing it asks: one start a day, a failed start tried again, none in a daytime round, none in a rehearsal. The manifest's line says evening too.
