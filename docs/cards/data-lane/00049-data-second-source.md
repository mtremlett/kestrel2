- [x] A second source: a gap filled and a failing feed replaced from a ranked second
      checked against the broker's price of record each day once PAPER connects (DQ-03,
      DAT-07, DAT-01, DAT-02)
      {id: data-second-source; files: desk/archive.py, tests/unit/test_archive*.py, desk/quality.py, tests/unit/test_quality*.py; after: data-polite; check: tests/unit/test_quality.py::test_a_failing_feed_is_replaced_from_the_ranked_second_source}
