- [x] **A reader of the store never takes its write lock**
      {id: data-reader-never-writes; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_reader_opening_a_store_a_writer_holds_reads_at_once_and_writes_nothing}
