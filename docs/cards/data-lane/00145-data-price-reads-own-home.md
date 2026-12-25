- [x] **The price store's reads and their time limit have a home of their own, apart from the one writer**
      {id: data-price-reads-own-home; after: data-judge-held-days-one-unit; files: desk/bars.py, desk/bars_read.py, manifest/data.toml, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_the_prices_reads_have_a_home_of_their_own_and_the_writer_only_writes}
