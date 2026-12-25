- [x] **Every read from the gateway under `paper.bars` has a deadline, so a gateway that accepts and then says nothing never holds a keeper**
      {id: paper-read-has-a-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_gateway_that_accepts_and_never_answers_ends_the_bars_question_at_its_deadline}
