- [x] **A long rule is cut fine, so no worker idles while its lines wait**
      {id: rungs-long-rule-in-small-slices; outcome: ag; evidence: his-2026-12-12; after: rungs-worker-keeps-its-rules-pool; files: lab/ladder_pool.py, tests/unit/test_lab_ladder_pool.py; check: tests/unit/test_lab_ladder_pool.py::test_a_rule_with_one_slow_line_leaves_no_worker_idle_while_lines_wait}
