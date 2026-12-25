- [x] **How the broker lists a line is asked within the time its caller has, so a job given 55 seconds is never killed inside the listing's 150-second wait**
      {id: paper-listing-callers-deadline; files: desk/listing.py, tests/unit/test_listing.py; check: tests/unit/test_listing.py::test_a_listing_read_given_its_callers_limit_ends_within_it}
