- [ ] **URGENT The old-row replacer takes named funds, back to their own first day, and a day no source gives is no longer read**
  Root-blocker row RB-1281. Read on the store on 1 January 2027, the row's wrong days are the other way round. UUP's closes of 15 March 2007 and 17 February 2011 are true: 24.96 is inside the range the fund's own yearly report gives for that quarter, and 22.41 is the broker's. The false rows are the 4,950 around them, 20 February 2007 to 23 October 2026, which the old desk's store held with dividends taken out. XLK's eight sessions of 21 to 31 December 1999 are false in the same way.
  Why: the replacer already puts such rows right, but it takes the research list in its own order, asks the free archive from January 2000 on, and leaves a day the archive lacks as it stands. So XLK's eight can never be put right, and UUP's first seven sessions, older than the archive's first, would stand as a false jump beside true prices.
  Must be true: the replacer's word for old rows takes fund names after it. Each is asked of the archive once, from the first old day the fund holds. Every old day the archive gives takes its price as traded, the old row kept. An old day it lacks is withdrawn, its row kept and its date said, when the nearest old day it does give shows the old rows on another basis; where that day agrees, the lacking day stands and is said. No price is worked out or guessed. Without WRITE as the last word the counts are told and nothing is written. A price the writer refuses is said by its day. A refused answer or an unknown name writes nothing for any fund and ends red. With a number, or no word, it runs as now.
  Left alone: days from the broker, rows already as traded, and every limit and check of the one writer.
  Seen failing: on main at 99915a7b0 the named test runs the program told two such funds and a third whose old prices are right, and it ends refusing the first name as no number.
  For the builder: a trial of about fifty lines went green. All answers are in hand before the first write, and each fund is one round of the writer. Title the change feat(data).
  The seat then runs it by hand for UUP and XLK, told first. Expected, from a trial on a scratch copy of the two funds with the archive's answers of 1 January: UUP 4,943 replaced and 7 withdrawn, XLK 8 replaced and none withdrawn; after it the two series of each fund part only on days a dividend was paid.
  Not covered: some thousand other lines still hold such rows; the nightly run that row RB-761 asks for takes those.
  Done when: the named test finds both funds on one basis, the two days nobody gives unread, the third fund's lone day standing, every old row kept, nothing written when only told, and a second run changing nothing.
  {id: data-named-funds-old-rows-replaced-from-their-first-day; outcome: ag; goal: AG; files: lab/headstart_days.py, tests/unit/test_lab_headstart_days_named.py; evidence: his-2027-01-01; check: tests/unit/test_lab_headstart_days_named.py::test_named_lines_old_days_are_told_then_replaced_and_a_day_no_source_gives_is_not_read;
      row: RB-1281;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
