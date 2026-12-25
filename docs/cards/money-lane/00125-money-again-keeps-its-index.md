- [x] **A round made again keeps its market filter: the index line's bars are handed to it, and the index line itself is never
      traded by it** (first half of set-aside money-trend-index-absent; found live in `desk/rounds.py` by its run of 9 Dec 02:31): when
      `trend.refusal` passes every re-sent buy. Root: the round hands the filter its venue's index bars beside the lines it may
      {id: money-again-keeps-its-index; files: desk/rounds.py, tests/unit/test_rounds_index.py, tests/unit/test_rounds_again.py; check: tests/unit/test_rounds_index.py::test_a_round_made_again_still_refuses_a_buy_under_its_venues_index_and_never_trades_the_index}
