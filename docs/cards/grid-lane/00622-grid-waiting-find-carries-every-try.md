- [ ] **URGENT A find on the ladder's waiting list carries every try the search has made, not only its own file's** Part of RB-827. URGENT because the ladder judges luck by this count, so a lucky find can pass today.
      Must be true: each find on the waiting list carries the number of settings and stops tried in all the search's kept files, the same number the search's own count of tries gives. A find is listed once; when more has been searched, its count rises.
      Seen failing: 29 December, read on main: a find is listed with the tries of its own line and family alone, while the search counts the whole total and the ladder never reads it.
      Done when: with one made-up file a find carries 15 tries; once a second line has been searched, the same find is listed once with 30.
      goal: AG. One home for the count: share the search job's own count, never a second copy of it.
      {id: grid-waiting-find-carries-every-try; outcome: ag; goal: AG; files: lab/grid_queue.py, lab/grind.py, tests/unit/test_lab_grid_queue.py, tests/unit/test_lab_grid_queue_frames.py, tests/unit/test_lab_grid_queue_tries.py, tests/unit/test_lab_grind.py; after: grid-daily-line-never-calls-a-bare-gain-a-find; evidence: his-2026-12-25; check: tests/unit/test_lab_grid_queue_tries.py::test_a_listed_find_carries_every_try_of_the_search_and_its_count_rises;
      row: RB-827;
      priority: urgent;
      risk: money;
      size: M;
      model: sonnet}
