- [x] **PLUMB 6, years: the last five whole years must together have earned, and none have lost badly**
      {id: rungs-judge-years; waits: 2026-12-14; after: grid-judge-years-read, rungs-judge-tries-and-stop; files: lab/judge.py, manifest/rungs.toml, tests/unit/test_lab_judge.py; check: tests/unit/test_lab_judge.py::test_an_edge_that_died_five_years_ago_is_refused_and_a_living_one_is_not}
