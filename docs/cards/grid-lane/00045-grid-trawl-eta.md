- [x] TRAWL, progress and ETA: (#3001; remains: runner ops restart the grid week job, outside the claim) each pass logs cells done, cells per second, and the hours left for each
      only if exhaustive needs more than a weekend on the CPU (LAD-10). Gate: a fixture pass
      {id: grid-trawl-eta; files: lab/trawl.py, tests/unit/test_lab_trawl.py; after: grid-trawl-pass; waits: 2026-12-03}
