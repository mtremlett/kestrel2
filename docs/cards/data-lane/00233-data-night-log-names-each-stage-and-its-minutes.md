- [x] **The night's price refresh log says which stage it is in, how far it has got and where its time went** URGENT, Part of RB-1215: a slow night can be told from a stuck one, and the slowest part is measured before it is cut.
      Must be true: the night's log names each stage as it begins; while the lines are refreshed it says how many of how many are done at least every ten minutes; when they end it says how many minutes they took and how many of those went on asking the free archive. No price asked, check or kept bar changes.
      Seen failing: on 30 December the night asked 3,597 lines for over five hours, its log named no stage, and for an hour nobody could tell slow from stuck.
      Done when: the named test runs a night of three lines, each six minutes at the archive, and reads each stage's name, the count of lines done before the third is asked, and at the end the minutes taken and the minutes spent asking the archive.
      {id: data-night-log-names-each-stage-and-its-minutes; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_night_log.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_night_log.py::test_the_nights_log_names_each_stage_how_far_it_is_and_where_the_time_went;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
