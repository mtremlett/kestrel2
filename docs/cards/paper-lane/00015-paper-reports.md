- [x] The fills and the orders the broker reports, read-only: each fill under the broker's
      id with its price back in the line's currency, and the desk's own orders and stops
      told from anyone else's (`desk/reports.py`, #86; real gateway 13 November: 21 fills,
      none the desk's, no order open; before real fills are written, the broker's later
      corrections of a fill, R-PAPER-5; the true shape of an open order is seen on the first
      real one) {id: paper-reports; files: desk/reports.py, desk/paper.py,
      tests/unit/test_reports.py, tests/unit/test_paper.py, manifest.toml}
