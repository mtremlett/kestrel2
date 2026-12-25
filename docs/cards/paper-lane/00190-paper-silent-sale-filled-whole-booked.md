- [x] **A sale that filled in full but got no answer from the broker is booked as filled, and the desk keeps trading**
      {id: paper-silent-sale-filled-whole-booked; files: desk/placing.py, desk/paper.py, desk/placing_parts.py, tests/unit/test_placing_silent_sale.py; check: tests/unit/test_placing_silent_sale.py::test_a_sale_the_broker_never_answers_but_filled_whole_is_told_as_filled}
