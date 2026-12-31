- [ ] **The night's refresh asks the broker again about a traded line's day that nobody traded and that stands in dollars, and stops the desk reading it where the broker has no price for it** Part of RB-1108. URGENT: a fund the desk trades still holds such a day, and every backtest over that month reads a price no market made.
      Must be true: each night the broker is asked about every such day of the desk's own pound lines. A price it gives takes the day's place. A day it has no price for, while it answers for the line, is no longer read. If it refuses or is not heard, nothing changes and the night names the line. The old price is kept in every case, and a day on which shares changed hands is never asked.
      Seen failing: on 30 Dec 2026 the price store still held the five times Nasdaq fund at 2.047 on 24 October 2025, with no shares traded, between 1.44 and 1.65. The command that mends such a day is built, but it runs only when somebody types it.
      Done when: the named test runs a night in which the day is replaced by the broker's price, one in which the broker has no price for it and it is no longer read, and one in which the broker refuses, where it stays and the line is named.
      {id: data-night-mends-the-traded-lines-days-nobody-traded; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_doubtful_days.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_doubtful_days.py::test_the_night_mends_a_traded_lines_dollar_day_that_nobody_traded;
      row: RB-1108;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet; waits: 2027-01-14}
