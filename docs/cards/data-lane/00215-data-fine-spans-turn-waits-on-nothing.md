- [x] **A line's stale one-minute bars are asked for in the store fill's first round of each timeframe, never only after every coarser ask of every line**
      {id: data-fine-spans-turn-waits-on-nothing; files: desk/store_fill.py, tests/unit/test_store_fill.py; check: tests/unit/test_store_fill.py::test_a_stale_one_minute_span_is_owed_among_the_first_four_of_forty_one_asks_of_one_tier}
