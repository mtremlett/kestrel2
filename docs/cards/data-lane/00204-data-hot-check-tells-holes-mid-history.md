- [x] **The store's hot check counts the short timeframes with sessions missing in their middle, and names the first missing day**
      {id: data-hot-check-tells-holes-mid-history; files: lab/store_hot.py, tests/unit/test_lab_store_hot.py; check: tests/unit/test_lab_store_hot.py::test_a_span_with_a_week_missing_in_its_middle_is_counted_and_named_by_its_first_missing_session}
