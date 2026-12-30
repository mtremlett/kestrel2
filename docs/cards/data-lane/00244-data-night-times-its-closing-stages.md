- [ ] **The night says how long its source check and its noon rates and members took, so all of its closing time is measured** Part of RB-1215. URGENT: the row is urgent, and the tickets wait on a night that ran over five hours.
  Must be true: each of the night's two closing stages, the source check and the noon rates with the members, says in the log how many whole seconds it took. No price, check or order of work changes.
  Seen failing: on 30 Dec 2026 the night ran over five hours and on main these two stages are named as they begin but never timed, so their share of that time cannot be told. This was read from the night's program, not seen in a night's log.
  Done when: the named test runs a made-up night whose source check and noon rates with members each take a known time, and the log gives each stage that time.
  {id: data-night-times-its-closing-stages; outcome: fl; goal: enabler; files: lab/universe.py, tests/unit/test_lab_universe_closing_stages.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_closing_stages.py::test_the_night_says_how_long_its_source_check_and_its_noon_rates_and_members_took;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
