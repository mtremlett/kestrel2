- [x] **The one book can set each line to a stated share on a decision day and leave it alone on every other day** Part of RB-657. Must be true: told which days are decision days, the book brings every line to its stated share of the account on those days, however small the drift, and trades nothing on the other days, however large; a strategy that says nothing is booked as before and no band or mark moves. Seen failing: read 22 December, rules that rebalance monthly or buy once at a share cannot be judged, because the book ignores drift under 5 points and trims larger drift on any day. Done when: the named test books two lines through a small drift on a decision day and a large one on an ordinary day and finds the shares held exactly as stated.
      {id: grid-book-sets-stated-shares-on-decision-days-only; outcome: ag; goal: AG; files: lab/judge_book.py, tests/unit/test_lab_judge_book_stated.py; evidence: his-2026-12-22; check: tests/unit/test_lab_judge_book_stated.py::test_a_stated_share_is_set_on_a_decision_day_and_left_alone_on_every_other;
      row: RB-657;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
