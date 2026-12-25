- [x] **A line the broker never answers for does not keep the lines behind it without their stops**
      {id: paper-silent-lines-asked-last; after: paper-fills-unlisted-line-alone; files: desk/running_parts.py, desk/running_notes.py, tests/unit/test_running_parts.py; check: tests/unit/test_running_parts.py::test_two_lines_always_silent_never_keep_a_third_without_its_stop}
