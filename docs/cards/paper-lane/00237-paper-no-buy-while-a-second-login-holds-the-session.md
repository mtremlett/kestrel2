- [x] **No buy goes to the broker while it is refusing prices because another login holds the session** Part of RB-1236. It takes the part of the set-aside paper-second-login-is-rehearsed that this lane may change; the evening's drill itself belongs to the money lane and is left to it.
  Must be true: once the broker has refused a price because another login holds the session, the desk sends no buy on that connection's word, and it sends again once a price is answered.
  Seen failing: on 31 December 2026 a trial on the pretend broker found the desk sending its buy while every price question was refused for a second login.
  Done when: the named test refuses a price for a second login and finds no buy sent, then answers a price and finds the buy sent.
  {id: paper-no-buy-while-a-second-login-holds-the-session; outcome: fl; goal: FL; files: desk/paper.py, desk/placing.py, tests/unit/test_placing_second_login.py; evidence: records-2026-12-31; check: tests/unit/test_placing_second_login.py::test_no_buy_is_sent_while_a_price_is_refused_for_a_second_login;
      row: RB-1236;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
