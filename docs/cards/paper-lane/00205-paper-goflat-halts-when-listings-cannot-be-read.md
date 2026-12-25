- [x] **Go flat halts buying and cancels the working buys even on a step whose broker listings cannot be read**
      {id: paper-goflat-halts-when-listings-cannot-be-read; files: desk/running.py, tests/unit/test_running_goflat.py; check: tests/unit/test_running_goflat.py::test_go_flat_halts_buying_on_a_step_whose_listings_cannot_be_read_and_sells_nothing_on_it}
