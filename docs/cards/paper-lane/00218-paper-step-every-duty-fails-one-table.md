- [x] **Whichever duty of the desk's step fails, the emergency halt is still called and every duty that does not need it is still made**
      {id: paper-step-every-duty-fails-one-table; files: desk/running.py, tests/unit/test_running_every_duty.py; check: tests/unit/test_running_every_duty.py::test_each_duty_of_a_step_failed_in_turn_leaves_the_halt_called_and_the_rest_made}
