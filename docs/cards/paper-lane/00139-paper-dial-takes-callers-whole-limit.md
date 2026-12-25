- [x] **A conversation the caller means to hold open (the resident US stream) runs to the caller's own time limit, never the door's 150 seconds**
      {id: paper-dial-takes-callers-whole-limit; files: desk/paper.py, tests/unit/test_paper_door.py; check: tests/unit/test_paper_door.py::test_a_talk_given_its_callers_overall_limit_reads_on_past_the_doors_default}
