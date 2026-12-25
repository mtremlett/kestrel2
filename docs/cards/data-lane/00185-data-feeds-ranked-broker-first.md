- [x] **A lower-ranked price feed never takes the place of the broker's own bar, at any bar size (root-blocker row 253)**
      {id: data-feeds-ranked-broker-first; files: desk/bars.py, desk/bars_form.py, desk/bars_schema.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_lower_ranked_feed_never_takes_the_place_of_the_brokers_bar}
