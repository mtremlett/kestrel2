- [x] **When the live five-minute database is locked, a refused round always names the round holding it, never "holder unknown"**
      {id: data-holder-note-outlives-the-hold; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_rounds_holder_note_is_cleared_only_after_its_hold_is_released}
