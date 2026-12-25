- [x] TRAWL, a cell names its timeframe (#2961; remains: reading intraday bars through `history_bars.reader` into `run` belongs to grid-trawl-pass): `Cell` carries its span, read through the one door, and its key
      differs per span, so a 1h result is never mistaken for a daily one (LAD-13, BT-04). Gate: two cells
      {id: grid-trawl-cell-span; files: lab/cell.py, tests/unit/test_lab_cell.py; after: rungs-trawl-bars-span; waits: 2026-12-03; check: tests/unit/test_lab_cell.py::test_a_cells_key_names_its_span}
