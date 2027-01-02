- [ ] **The week's message says how many different bets paper holds and what going live still lacks** NORTH_STAR G5 and M11; root-blocker row RB-1329: the answer on going live was ordered (his words of 22 December), built, and is asked by nothing.
  Must be true: the week's message gives the count of truly different bets the lab keeps each night, of how many strategies, and in a crash; a count over a week old says its day; none kept says not counted. It then gives the built answer on going live, from the desk's own records: the run of counted days, the six gates where a record of them is kept, and what else is asked. What has no record reads as short, never as met. It is told and decides nothing: going live stays his alone.
  The count is paper_bets.json in the desk's folder, with the keys day, strategies, today and crash. Left alone: the answer's own rules, and every live setting, which it never reads.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: neither is in the message.
  Done when: the named test finds the count, an old count dated, a missing one said, and a no on going live naming the counted days and the gate with no record.
  For the builder: the title starts with feat. The file is near its line limit: fold as you add.
  {id: paper-week-message-says-different-bets-and-what-going-live-lacks; outcome: ag; goal: AG; files: desk/messenger.py, tests/unit/test_messenger_week_bets.py; after: paper-week-message-says-pounds-a-day-beside-the-market; evidence: his-2027-01-02; check: tests/unit/test_messenger_week_bets.py::test_the_weeks_message_counts_papers_different_bets_and_says_what_going_live_lacks;
      row: RB-1329;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
