- [x] **A slow history farm costs a polled round one wait, never one wait per line**
      {id: data-polled-round-side-by-side; files: desk/live.py, desk/keeper.py, desk/keeper_live.py, tests/unit/test_keeper_live.py, tests/unit/test_keeper_pace.py; check: tests/unit/test_keeper_live.py::test_a_polled_round_whose_lines_answer_slowly_ends_within_one_wait_per_client_and_keeps_every_line}
