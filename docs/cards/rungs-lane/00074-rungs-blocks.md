- [x] **STRATEGIES AS DATA (his goal: 1,000+ strategies over 1,000+ tickers):**
      {id: rungs-blocks; files: lab/block_base.py, lab/blocks.py, lab/spec.py, tests/unit/test_lab_blocks.py, tests/unit/test_lab_spec.py, manifest.toml}
      {id: rungs-spec; files: lab/spec.py, tests/unit/test_lab_spec.py}
      {id: rungs-rows-as-rules; files: lab/catalogue.toml, tests/unit/test_lab_catalogue*.py; after: rungs-spec; check: tests/unit/test_lab_catalogue.py::test_zweig_breadth_thrust_row_trades_as_its_python_twin}
      {id: rungs-b5; files: lab/spec.py, lab/variants.py, lab/catalogue.toml, tests/unit/test_lab_variants.py; check: tests/unit/test_lab_variants.py::test_twelve_variants_all_counted_and_the_pick_is_the_plateau_centre}
      {id: rungs-quarry-rows; files: lab/catalogue.toml, tests/unit/test_lab_catalogue*.py, lab/ladder_epon.py, tests/unit/test_lab_ladder_epon*.py; check: tests/unit/test_lab_catalogue.py::test_quarry_rows_carry_hand_derived_cases}
      {id: rungs-grid-chain; files: lab/plateau.py, tests/unit/test_lab_plateau.py; check: tests/unit/test_lab_plateau.py::test_the_centre_of_a_plateau_is_promoted_and_the_lone_peak_is_not}
