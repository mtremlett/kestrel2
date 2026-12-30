- [ ] **The night's log says how long after its start the tickets' own lines were final**
      Part of RB-1215. The night now asks the tickets' lines first and says when they are final, but not how long that took, so no night's log can show whether they were ready within the first hour.
      Must be true: when the night calls the tickets' lines final, its log also says how many whole minutes after the start of the night that was.
      Seen failing: on 30 Dec 2026 the night had asked 3,597 lines for over five hours, and for an hour nobody could tell slow from stuck; the line that calls the tickets final still carries no time.
      Done when: the named test runs a night in which the tickets' lines take 42 minutes and the rest far longer, and the log says the tickets' lines were final after 42 minutes, before the rest were asked.
      Measured on main: 0 log lines giving that time at ed7afe78a
      {id: data-night-log-says-when-tickets-lines-were-final; outcome: fl; goal: FL; files: lab/universe_broker.py, tests/unit/test_lab_universe_night_log.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_night_log.py::test_the_nights_log_says_how_many_minutes_after_its_start_the_tickets_lines_were_final;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
