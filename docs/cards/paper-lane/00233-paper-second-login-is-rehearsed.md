- [ ] **A second login at the broker is rehearsed: the desk says so in plain words, sends nothing, and carries on when the login is back** root-blocker row 1236 (RB-1236).
  Must be true: when another login takes the broker's session, the desk tells him in plain words that there is a second login, sends no order while it lasts, and sends again once it is over, whether the broker says it by its competing-session notice or by refusing a price as connected from a different address. An ordinary no-data refusal is not called a second login.
  Seen failing: on 31 Dec no rehearsal shows what the desk does when another login takes the session, and nothing the desk says names a second login.
  Done when: the rehearsal on the pretend broker, run for each of the broker's two ways of saying it, sends no order and says "second login" while it lasts, then sends the buy once the login is back, and is green in the evening's own run; it stands in the table of faults with the day it was last seen handled.
  {id: paper-second-login-is-rehearsed; outcome: fl; goal: FL; files: desk/paper.py, desk/gateway.py, desk/running_say.py, tests/unit/test_gateway_second_login.py; evidence: records-2026-12-31; check: tests/unit/test_gateway_second_login.py::test_a_second_login_is_told_in_plain_words_sends_nothing_and_the_desk_carries_on;
      row: RB-1236;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
