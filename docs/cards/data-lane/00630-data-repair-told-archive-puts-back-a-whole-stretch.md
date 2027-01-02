- [x] **URGENT The repair command, told to use the free archive, asks the archive and puts a whole wrong stretch right in one go**
  Part of RB-854. URGENT because wrong stored prices stand in a series that the backtest and the ladder read. Re-cut of the set-aside box data-repair-told-archive-asks-the-archive, whose run ended on a timing test that this change does not reach. Replaces data-repair-told-archive-asks-the-archive.
  Must be true: run as a program, the command told to use the archive asks the free archive for the line, keeps only the days from the first to the last asked, and asks the broker nothing. Every broker's day there that stands in another unit than the archive's days either side takes the archive's price in one round, its old row kept. A large move the archive gives too is left as held. Unless told to write, the days are told and nothing is written. Without the archive word the broker is asked as now. No limit or check is changed.
  Seen failing: on 30 Dec 2026 six of the row's threefold moves were the broker's days in one share at a tenth of the archive's price, and on 1 Jan 2027 the program told to use the archive still asks the broker.
  Done when: the named test finds the eight wrong days at the archive's price after writing, nothing changed before it, the real fourfold day untouched and the broker never asked.
  For the builder: the earlier run reported a timing test of the price store failing under load. This change needs neither that test nor the price writer: prove it with the new test and the other repair tests, as the ship command selects them, and do not edit or run that other test by hand. A trial went green by marking the stretch withdrawn and then writing the archive's days inside the one round. Title the change feat(data). goal: FL.
  {id: data-repair-told-archive-puts-back-a-whole-stretch; outcome: fl; goal: FL; files: desk/store_repair.py, tests/unit/test_store_repair_archive_word.py; evidence: records-2026-12-30; check: tests/unit/test_store_repair_archive_word.py::test_told_archive_the_program_asks_the_archive_and_puts_back_only_the_brokers_wrong_unit;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
