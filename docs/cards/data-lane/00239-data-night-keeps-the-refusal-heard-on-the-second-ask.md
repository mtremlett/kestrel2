- [ ] **A refusal the broker gives on the night's second ask is kept, so the source check no longer says there is none** Part of RB-1181. URGENT: the row is the top ranked one, and the source check reads red over lines with no refusal on record.
  Must be true: when a line was not heard the first time and the broker refuses it on the second ask, its own words are kept against that day and the source check counts the line as explained. A line still not heard the second time is kept as before and never counted as refused. No price, pass mark or check changes.
  Seen failing: on 30 Dec 2026 the source check for 29 Dec read red, listing US shares with no refusal on record; the night's second ask keeps only the prices it is given and drops every refusal.
  Done when: the named test runs a night in which one line is not heard at first and refused on the second ask, and the night's words give the broker's refusal for it and name no line as having no refusal on record.
  {id: data-night-keeps-the-refusal-heard-on-the-second-ask; outcome: fl; goal: FL; after: data-night-final-words-cover-the-desks-own-lines; files: lab/universe_broker.py, tests/unit/test_lab_universe_retry_refusal.py; evidence: records-2026-12-29; check: tests/unit/test_lab_universe_retry_refusal.py::test_a_refusal_heard_on_the_second_ask_is_kept_and_explains_the_line;
      row: RB-1181;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
