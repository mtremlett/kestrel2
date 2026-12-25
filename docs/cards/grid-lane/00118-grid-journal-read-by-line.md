- [x] **A journal of finished cells is read a line at a time, so a pass over the held lines' 2.4 GB of journals never holds one whole beside its parsed rows**
      {id: grid-journal-read-by-line; files: lab/batch.py, lab/sweep.py, tests/unit/test_lab_batch.py; check: tests/unit/test_lab_batch.py::test_a_journal_is_resumed_and_counted_a_line_at_a_time_never_read_whole}
