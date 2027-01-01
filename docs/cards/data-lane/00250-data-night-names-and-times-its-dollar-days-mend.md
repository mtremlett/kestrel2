- [x] **URGENT The night names and times its mend of the dollar days, so its log never shows that work as the source check** Part of RB-1215. URGENT: the row is urgent, the tickets wait on a night that ran over five hours, and part of its closing time is logged under another step's name.
      Must be true: the night's log names the mend of the traded lines' dollar days as it begins and says how many seconds it took, and names the source check only when the source check really begins.
      Seen failing: on 31 Dec 2026, on the current code, the log announces the source check first and then runs the mend, which asks the broker, so a slow or stuck mend reads as a slow source check and its time is never said.
      Done when: the named test runs a night on a made-up clock and finds the mend named before it works, its seconds said when it ends, and the source check named only after that.
      {id: data-night-names-and-times-its-dollar-days-mend; outcome: ag; goal: enabler; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_dollars_stage.py; evidence: records-2026-12-31; check: tests/unit/test_lab_universe_dollars_stage.py::test_the_night_names_and_times_its_dollar_days_mend_before_its_source_check;
      row: RB-1215;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku}
