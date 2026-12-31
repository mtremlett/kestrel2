- [x] **URGENT The desk starts the rungs' known answers itself each evening, so the morning pre-flight has a run to read** Part of RB-067. Mends the red pre-flight job: nothing on main ever starts that run, so the pre-flight can only say it was never made.
  Must be true: the first round from 21:05 on a UK clock each day, weekends too, starts the known answers once, on their own, without the round waiting for them; a morning or afternoon round starts nothing, and a second evening round starts no second run. A start that fails is noted and the round goes on. No order, halt or pass mark moves, and a missing or old run is still named not ready.
  Seen failing: on 31 December 2026 the pre-flight was not ready twice because no known-answers run was kept at all.
  Done when: the named test runs the desk's rounds at nine in the morning and twice in the evening and finds exactly one start of the known answers, made in the evening.
  {id: paper-evening-starts-the-known-answers; outcome: fl; goal: FL; files: desk/answers_start.py, desk/running_say.py, manifest/paper.toml, tests/unit/test_answers_start.py, tests/unit/test_command.py; evidence: job-preflight-red2-2127018853; check: tests/unit/test_answers_start.py::test_the_first_evening_round_starts_the_known_answers_once_and_a_morning_round_never;
      priority: urgent;
      size: M;
      row: RB-067;
      risk: money;
      model: haiku}
  Called by: desk.running_say. The new module is desk.answers_start, which keeps the day it last started in the desk's records and starts lab.known_answers detached with no window, handing on the environment, and every existing test that runs an evening round plays this start.
