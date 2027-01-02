- [ ] **SimCity sheds the night kept by hand, which every night sets aside** Root-blocker row RB-1202. Replaces money-delete-simcity-kept-night-and-undrawn-scenarios, whose two undrawn scenarios and plain-English list have gone already; this is what is left of it.
  Must be true: no night reads or keeps a file by hand, and the code that wrote it, read it and judged it fit is gone. A night is judged beside the same earlier nights as today and turns red for the same rows. A night set beside others on other prices, or whose worlds were dealt another way, still says so, and a red row still names the night it rose beside.
  Left alone: every alarm, limit, halt and saved record, the nights kept by themselves, and the file in the data folder. Measured on main: 455 lines at 0aef068b3.
  Deletes: test_seeds_with_no_night_are_set_beside_their_own_baseline_on_the_same_bars_alone, test_a_baseline_is_set_aside_once_a_file_that_makes_its_worlds_has_changed, test_a_baseline_kept_under_code_he_did_not_approve_is_set_aside_by_name, test_a_night_of_the_same_seeds_on_other_prices_gives_way_to_their_baseline, test_seeds_with_a_baseline_of_their_own_carry_no_other_worlds_red_night
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the code for that file is still there, in two files of 455 lines together.
  Done when: the named test finds no such file read or kept and the two files at least forty-five lines shorter together; every night test that stays is green unchanged.
  For the builder: the title starts with refactor. Where one of the five tests also shows a night judged beside kept nights, keep that half. No line is squeezed to pass.
  {id: money-simcity-judges-no-night-beside-a-file-kept-by-hand; outcome: fl; goal: enabler; files: desk/simcity_night.py, desk/simcity_baseline.py, manifest/money.toml, tests/unit/test_simcity_night.py, tests/unit/test_simcity_night_no_kept_file.py; evidence: his-2027-01-02; check: tests/unit/test_simcity_night_no_kept_file.py::test_no_night_reads_or_keeps_a_file_by_hand_and_the_two_files_are_shorter;
      row: RB-1202;
      priority: high;
      risk: money;
      size: M;
      model: sonnet}
