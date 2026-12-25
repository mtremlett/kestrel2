- [x] **The grid's daily pass builds no variants for the stopped old ladder; the variant maker stays only for the ladder sets and the tests that still use it**
      {id: grid-sweep-pass-calls-no-variant-maker; files: lab/sweep.py, tests/unit/test_lab_sweep.py; check: tests/unit/test_lab_sweep.py::test_a_grid_pass_calls_no_variant_maker_and_still_writes_its_count}
