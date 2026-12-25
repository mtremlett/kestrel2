- [x] **The roll holds the long database only while it writes, so headstart's round begins beside it**
      {id: data-roll-reads-before-its-lock; after: data-locked-store-names-holder; files: desk/keeper_live.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_keeper_roll.py::test_a_writer_on_the_long_database_begins_its_round_while_the_roll_still_reads}
