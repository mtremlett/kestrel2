- [x] **The morning pre-flight reads the nightly price-quality result where that job writes it, so a red quality night stops buying**
      {id: paper-preflight-reads-quality-where-written; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_the_preflight_reads_the_quality_record_where_the_nightly_job_writes_it_and_a_red_one_halts_buying}
