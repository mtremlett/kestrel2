- [ ] **The century study of the ten-month average that no program calls is deleted**
  Root-blocker row RB-1238. Plan of 31 December, piece 8. The review of 31 December found the module of that study (97 lines) used by its own test alone, and says drop it. It is a command run by hand; no program of the desk or the runner runs it.
  Must be true: the module, its own test and its manifest line are gone, no file imports it, and nothing else changes. No money or truth test of another module is removed.
  Seen failing: on main at 47d007dcc the module is there.
  Done when: the named test finds no such file, no manifest line and no import of it.
  {id: rungs-judge-long-deleted; outcome: ag; goal: enabler; files: lab/judge_long.py, tests/unit/test_lab_judge_long.py, manifest/rungs.toml, tests/unit/test_lab_judge_long_absent.py; evidence: his-2026-12-31; check: tests/unit/test_lab_judge_long_absent.py::test_the_module_and_its_manifest_line_are_absent_and_nothing_imports_it;
      row: RB-1238;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
