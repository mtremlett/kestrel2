- [x] **A gateway blip while the round first reads the broker's fills sends nothing that round and names it, never ending the paper day**
      {id: money-round-start-blip-sends-none; files: desk/day.py, tests/unit/test_day_send.py; check: tests/unit/test_day_send.py::test_a_link_lost_reading_the_fills_at_the_rounds_start_sends_nothing_and_lists_each_signal_under_the_broker}
