- [x] **A gateway answer that arrives a few bytes at a time still ends at the conversation's one time limit, so a slow bars answer never holds a keeper job past its 55 seconds**
      {id: paper-one-message-one-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_answer_trickled_byte_by_byte_ends_at_its_one_deadline}
