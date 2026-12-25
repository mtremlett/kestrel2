- [x] **The greenkeeper's quality line ends with the run's own time, green or red, so a pass that died days ago never reads as today's green** (GOV-13 OPS-04)
      {id: data-quality-monitor-says-when; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_every_line_the_quality_monitor_prints_ends_with_the_runs_own_time_green_or_red}
