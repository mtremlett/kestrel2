- [x] **A bars question ends within the time its caller has, so a job given 55 seconds is never killed inside the door's 120-second wait**
      {id: paper-bars-callers-deadline; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_bars_question_given_its_callers_limit_ends_within_it}
