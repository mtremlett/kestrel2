- [ ] **URGENT One command names every strategy row no second reader has read, and records a reading and a freeze without touching any other row**
  Root-blocker rows RB-1331 and RB-1273. Called by: the backtest's own list of refusals, and the seat that sends a reader.
  Why: 162 of the 171 strategies the library backtest refused on 2 January 2027 were refused for one cause: no second reader has found the sheet faithful to its source. No job or command writes those lines, so 165 of 200 rows wait for nobody, every row added since 26 December among them. Read behind that gate, 146 of the 162 have all their prices.
  Must be true: with no word after it, the command names each row with no reading, and each read but not frozen, in the order of their names with sheet and digest, and counts both. Told to confirm a name, it takes the digest the reader read and the reader's name, and writes that row's line only where the digest is the one the row carries. Told to freeze a name, it writes the row's mark as the ladder's freeze works it out, only for a row already confirmed. It never changes or removes a line that stands, writes nothing when it refuses, and says why. The reading stays a person's or a session's real reading against the source, never by the one that wrote the row, and the command says so each time.
  Left alone: how a mark is worked out, every line there today, the gate that refuses an unread row, the ladder and its hold of 1 January. It asks no rung and reads no result.
  Seen failing: 2 January 2027, on main at 0aef068b3: 200 rows, 35 confirmed, 35 frozen, and no command that adds one.
  Done when: on made-up rows the named test sees the unread ones listed, a wrong digest and an unread row's freeze refused with the file unchanged, and a confirmed and frozen row let through the gate with every other line as it was.
  {id: rungs-unread-rows-named-and-a-second-reading-recorded; outcome: ag; goal: AG; files: lab/card_readings.py, manifest/rungs.toml, tests/unit/test_lab_card_readings.py; evidence: job-library-backtest; check: tests/unit/test_lab_card_readings.py::test_an_unread_row_is_named_and_a_reading_and_a_freeze_are_recorded_for_it_alone;
      row: RB-1331;
      priority: urgent;
      risk: code;
      size: M;
      model: sonnet}
