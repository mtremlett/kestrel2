- [ ] **URGENT The repair command told ARCHIVE asks the free archive, so a day the broker gives in another unit can be put right**
  Root-blocker row RB-854. Six of the nine threefold moves the row names are the broker's days in MSTR, June 2000, October 2001 and June 2002, at a tenth of the archive's price for the same day. The command has a word for putting the archive's price back. Run as a program it fails twice over: it asks the broker even then, and gets the same wrong price; and it puts the days back one at a time, so a right price is refused for standing beside the wrong days not yet put back.
  Must be true: run as a program with ARCHIVE after the last day, the command asks the desk's free archive for the line, keeps only the days from the first to the last asked, and asks the broker nothing. Every broker's day there that stands in another unit than the archive's days either side takes the archive's price in one round, its old row kept, each judged against the sound days outside the stretch. A large move the archive gives too is left as held. Without WRITE the days are told and nothing is written. Without ARCHIVE the broker is asked as now. No limit or check is changed, and the broker giving its wrong days again does not undo the repair.
  Seen failing: on main at 374c93be8 the named test runs the program told ARCHIVE over eight such days and it refuses, naming the broker's price as the archive's.
  For the builder: a trial went green with the other repair tests by marking the stretch withdrawn and then writing the archive's days, both inside the one round, so the writer judges them by the sound days. The writer itself is not touched. Title the change feat(data).
  Done when: the named test finds the eight days at the archive's price after WRITE, nothing changed before it, and the real fourfold day untouched.
  {id: data-repair-told-archive-asks-the-archive; outcome: fl; goal: FL; files: desk/store_repair.py, tests/unit/test_store_repair_archive_word.py; evidence: records-2026-12-30; check: tests/unit/test_store_repair_archive_word.py::test_told_archive_the_program_asks_the_archive_and_puts_back_only_the_brokers_wrong_unit;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
