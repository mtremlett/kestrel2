- [x] **A halt is never lost to a crash or to another job's read: the halt file is swapped in whole while one lock is held, and a held lock names its file**
      {id: money-halt-swap-under-lock; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_the_halt_file_is_swapped_in_whole_under_its_lock_and_a_held_lock_is_named}
