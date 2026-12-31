- [ ] **A second login at the broker is named to him as that, not as a dropped link** Part of RB-1236.
  Must be true: when the broker says another login has taken the session, the desk sends nothing on that answer, as now, and an evening with no record of the day says another login took the broker session.
  Seen failing: 31 Dec 2026, on main that answer from the broker is told to him as a dropped or silent link, so he is not told to close the other login.
  Done when: the test gives the desk the broker's second-login answer and finds the evening's words naming another login, and no word of a dropped link.
  {id: paper-second-login-is-named-in-plain-words; outcome: fl; goal: FL; files: desk/paper.py, desk/running_say.py, tests/unit/test_running_say_second_login.py; evidence: his-2026-12-31; check: tests/unit/test_running_say_second_login.py::test_a_second_login_is_told_as_that_and_not_as_a_dropped_link;
      row: RB-1236;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
