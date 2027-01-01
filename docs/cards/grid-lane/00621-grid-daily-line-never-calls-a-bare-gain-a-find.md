- [ ] **The search's daily line stops calling a setting that merely made money a find** Part of RB-829. A find is a setting with good neighbours that earns again on later days; the daily line gives that name to any line where one setting ended above nothing. Called by: lab.grind, the search job's own command.
      Must be true: the daily line says how many lines have a setting earning above nothing after costs, and never calls them finds.
      Seen failing: 29 December, on one made-up line the daily line counts finds from a bare gain, with no neighbours and no later days looked at.
      Done when: on one made-up rising line the daily line counts 1 line with a setting above nothing and does not use the word finds for it.
      goal: enabler. The words are "N lines with a setting earning above nothing after costs". The old words are asserted once in the grind's own tests, which change with it.
      {id: grid-daily-line-never-calls-a-bare-gain-a-find; outcome: ag; goal: enabler; files: lab/grind.py, tests/unit/test_lab_grind.py, tests/unit/test_lab_grind_day_words.py; evidence: his-2026-12-28; check: tests/unit/test_lab_grind_day_words.py::test_the_daily_line_never_calls_a_bare_gain_a_find;
      row: RB-829;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
