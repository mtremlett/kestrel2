- [x] **A halt writer that finds the halt file's lock held stops at once, naming the file, and leaves the halts in force untouched**
      {id: money-halt-writer-takes-lock; files: desk/halt.py, tests/unit/test_halt.py; check: tests/unit/test_halt.py::test_a_writer_beside_a_held_lock_is_refused_naming_the_file_and_the_halts_stay_whole}
