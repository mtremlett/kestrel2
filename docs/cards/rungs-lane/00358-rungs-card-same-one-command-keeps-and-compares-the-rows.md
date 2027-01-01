- [ ] **URGENT One command keeps the frozen strategies' positions to a file and compares two such files**
  Row RB-984.
  Must be true: the comparing module has its own command with two forms. "keep FILE" reads every row named in the frozen batch through the board's own reading of that row, from the sealed daily prices, and writes the record of each row's positions on every session up to the last sealed one and never after it, named with one digest of all the bars served. "compare BEFORE AFTER" reads two such files and says for each row: the same, moved from its first differing session (a new try), or in one file alone. Two files made on different bars are refused and the command ends as a failure.
  Seen failing: 1 January 2027, the module holds the two inner steps alone: it has no command, reads no row, writes no file and nothing calls it.
  For the builder: the command takes its price door as an optional second argument, as the single-share sale command does, and otherwise opens the sealed daily door from the data folder setting, wrapped as the board wraps it so a London fund is read as the judge reads it. Do not ask the board's gate: after an engine change every mark is stale, which is when this is needed. Where the board keeps a whole history beside the judged years, keep the whole. A row that waits for data is named with its reason and left out of the file. Read the frozen batch only: write no mark, change no row, work out or print no return, rung or verdict, and never open the last year. Add the usual entry point so the module runs as a command.
  Size: about fifteen minutes.
  Done when: the named test keeps planted rows before and after one row moves on one session, reads that row and session as moved and the other as the same, finds no session after the seal in the file, and sees other bars refused.
  {id: rungs-card-same-one-command-keeps-and-compares-the-rows; outcome: ag; goal: AG; files: lab/card_same.py, tests/unit/test_lab_card_same_command.py; evidence: his-2026-12-22; check: tests/unit/test_lab_card_same_command.py::test_lab_card_same_command_keeps_the_frozen_rows_and_compares_two_files;
      row: RB-984;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
