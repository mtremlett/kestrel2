- [ ] **The night's log names the repair of traded lines' dollar days as its own stage, counted and timed, before it names the source check** Part of RB-1215. The night asks the broker about traded lines' dollar days after the log has already said the source check began, so a slow or stuck repair reads as a slow source check.
  Must be true: the repair of dollar days is named as a stage of its own, says how many lines are done of how many and how many seconds it took, and the source check is named only when it really starts.
  Seen failing: on 30 Dec the night ran for over five hours and its log could not tell slow from stuck; on main on 31 Dec the repair still runs under the source check's name, with no count and no time of its own.
  Done when: the test shows the repair named before its first line, every line counted, its time said, and the source check named only afterwards.
  {id: data-night-names-the-dollar-day-repair-as-its-own-stage; outcome: fl; goal: enabler; files: lab/universe.py, lab/universe_broker.py, lab/universe_dollars.py, tests/unit/test_lab_universe_dollar_days_stage.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_dollar_days_stage.py::test_the_dollar_day_repair_is_named_counted_and_timed_before_the_source_check_is_named;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
