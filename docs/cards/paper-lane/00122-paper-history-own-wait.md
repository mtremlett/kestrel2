- [x] **A history question waits as long as IBKR's history farm answers, never the account read's 30 s**
      {id: paper-history-own-wait; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_question_answered_after_thirty_one_seconds_is_read_whole_and_an_account_read_still_times_out}
