- [x] **A failed round of orders in one market never costs the other market its round**
      {id: paper-one-markets-failed-round-alone; files: desk/running.py, tests/unit/test_running_markets.py; check: tests/unit/test_running_markets.py::test_one_markets_failed_round_leaves_the_other_markets_made_and_a_lost_link_ends_the_step}
