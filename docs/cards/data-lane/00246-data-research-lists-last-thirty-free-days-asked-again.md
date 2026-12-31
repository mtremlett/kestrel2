- [x] **One command asks the broker again for the research list's last thirty days of free prices** Part of RB-1181. The command that asks again today covers only the lines the price keeper polls, so the thousands of shares the strategies are judged on keep their free-archive days even where the broker would now give them.
  Must be true: one command asks the broker for every line of the research list that holds a day of the last thirty from a free source. A day the broker gives takes the free one's place, a day it does not give keeps its row with the broker's reason, and a line already settled is not asked twice.
  Seen failing: on 29 Dec 2026 the count since 14 Dec was 43,831 US daily prices from the free archive against 170 from the broker, and no command asked the research list's days again.
  Done when: the test keeps free days for two unwatched American shares, runs the command against a pretended broker that gives one and refuses the other, and reads one day replaced, one kept with its reason, and nothing asked on a second run.
  {id: data-research-lists-last-thirty-free-days-asked-again; outcome: ag; goal: AG; files: desk/backfill.py, lab/source_audit.py, tests/unit/test_lab_source_audit_again.py; evidence: his-2026-12-29; check: tests/unit/test_lab_source_audit_again.py::test_the_research_lists_last_thirty_free_days_are_asked_of_the_broker_again;
      row: RB-1181;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
